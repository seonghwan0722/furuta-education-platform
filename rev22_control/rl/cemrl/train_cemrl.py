"""CEM-RL (Pourchot & Sigaud, ICLR 2019) on the rev22 Furuta plant.

Same plant, domain randomization, reward, start mix and evaluation as train_rev22.py (SAC_Py / PPO), so results compare directly.
  * CEM distribution over the actor weights (5-64-64-1 tanh, deterministic, same shape as the SAC/PPO actors)
  * shared TD3 twin critic (privileged 9-dim input + action, as the SAC critic) with a replay buffer
  * each generation: sample POP actors; half of them get TD3 actor-gradient steps against the critic;
    every actor runs NE envs for ROLL steps (common random starts) -> fitness = mean return; transitions go to the buffer;
    critic trained; CEM mean/variance updated from the top half (log-weighted, old mean, decaying damping).
  * the CEM mean actor is the policy: evaluated every EVAL_EVERY generations with train_rev22.evaluate (16 starts, 25 s, d1/d2)
    and saved as ck/<RUN>/ck_<gen>.npz in the same MatlabPolicyNP format.
usage: python train_cemrl.py <seed>     env: GENS POP NE_ENV ROLL QUPD VAR0 INIT(sac24|scratch) EVAL_EVERY NT
"""
import os, sys, json, math, time, csv, copy
import numpy as np
import torch, torch.nn as nn
import train_rev22 as R
from train_rev22 import Env, drcfg, evaluate, load_lin, Critic, SC, OUT, HERE, tb, WSTAT


if os.environ.get("HWID"):   # real-rig identified model (same values as the CEM-MPC 'hw' design): arm Coulomb 0.30 etc.
    _p = R.C0["p"]          # same dict object as tb.P0 -> training env and evaluate() both use it
    _p.update(alpha=0.0240, gam=0.643 * _p["beta2"], eta_phi=0.155, eta_theta=0.122 * _p["beta2"], coulomb=0.30)
    print("HWID plant:", {k: round(v, 6) for k, v in _p.items()}, flush=True)


def arm_max_hanging(policy):
    """max |arm rate| [rad/s] from hanging starts (10 s, the evaluate() PiEnv) at d1 / d2 -> rig speed-limit proxy."""
    st = np.radians([180, 178, -178, 176, -176, 174, -174, 172]); n = len(st)
    x0 = np.stack([np.zeros(n), st, np.zeros(n), np.zeros(n)]); out = []
    for frac in (0.0, 1.0):
        env = R.PiEnv(R.AnalyticPlant(R.C0["p"]), R.C0, delay=1, frac=frac); env.reset(x0); m = 0.0
        for k in range(1000):
            env.step(policy(env.observe())); m = max(m, float(np.abs(env.plant.state()[2]).max()))
        out.append(m)
    return out


def flat(net):
    return torch.cat([p.data.view(-1) for p in net.parameters()]).clone()


def setflat(net, v):
    i = 0
    for p in net.parameters():
        n = p.numel(); p.data.copy_(v[i:i + n].view_as(p)); i += n


def main():
    seedOff = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    G = int(os.environ.get("GENS", "60")); POP = int(os.environ.get("POP", "10")); NE = int(os.environ.get("NE_ENV", "8"))
    T = int(os.environ.get("ROLL", "300")); QUPD = int(os.environ.get("QUPD", "1000")); EVAL_EVERY = int(os.environ.get("EVAL_EVERY", "5"))
    VAR0 = float(os.environ.get("VAR0", "1e-4")); INIT = os.environ.get("INIT", "sac24"); WARM = int(os.environ.get("WARM", "8000"))
    torch.set_num_threads(int(os.environ.get("NT", "2")))
    I = json.load(open(os.path.join(HERE, "init_sac.json"))); cfg = I["cfg"]; bank = np.array(I["bank"])
    seed = 500 + seedOff; torch.manual_seed(seed); rng = np.random.default_rng(seed)
    TAG = os.environ.get("TAG", ""); RUN = f"py_cemrl_{INIT}{'_' + TAG if TAG else ''}_s{seedOff}"; R.RUN = RUN
    actor = nn.Sequential(tb.mlp([5, 64, 64, 1], nn.Tanh), nn.Tanh())
    mix = cfg["mix"]
    if INIT == "sac24":   # same starting actor as SAC_Py (rev11 sac24_rev11_armrate2 ck_0200 mean network)
        E = json.load(open(os.path.join(HERE, "matlab_export", "sac24_rev11_armrate2__ck_0200.json")))
        load_lin(actor[0][0], E["fc1_Weights"], E["fc1_Bias"]); load_lin(actor[0][2], E["fc2_Weights"], E["fc2_Bias"])
        load_lin(actor[0][4], np.array(E["fc3_Weights"]).reshape(1, -1), [E["fc3_Bias"]])
    elif os.environ.get("INIT_NPZ"):   # continue from an existing CEM-RL/SAC checkpoint (MatlabPolicyNP npz, same shape)
        Z = np.load(os.path.join(OUT, os.environ["INIT_NPZ"]))
        for i, l in zip((0, 2, 4), ("1", "2", "3")): load_lin(actor[0][i], Z["W" + l], Z["b" + l])
    else:
        mix = [0.30, 0.30, 0.0, 0.25, 0.15]          # scratch: no expert bank (as SAC scratch)
        VAR0 = float(os.environ.get("VAR0", "1e-2"))
    actor_t = copy.deepcopy(actor)
    mu = flat(actor); D = mu.numel(); var = torch.full((D,), VAR0); damp = VAR0; damp_lim = VAR0 * 1e-2
    ne = POP // 2; wts = torch.tensor([math.log(1 + ne) - math.log(1 + i) for i in range(ne)]); wts /= wts.sum()

    q = Critic(10, True); qt = copy.deepcopy(q); oq = torch.optim.Adam(q.parameters(), cfg["lrQ"])
    gamma, tau = cfg["gamma"], cfg["tau"]; rw = dict(cfg["rw"]); dr = drcfg(cfg["dr"])
    if os.environ.get("COUL_DR"): dr["coul"] = float(os.environ["COUL_DR"])   # +-fraction of the arm Coulomb randomization
    print("DR coul +-%.2f -> arm Coulomb %.3f..%.3f" % (dr["coul"], tb.P0["coulomb"] * (1 - dr["coul"]), tb.P0["coulomb"] * (1 + dr["coul"])), flush=True)
    Bmax = 400_000; bo = np.zeros((Bmax, 5), np.float32); bc = np.zeros((Bmax, 9), np.float32); ba = np.zeros((Bmax, 1), np.float32)
    br = np.zeros((Bmax, 1), np.float32); bn = np.zeros((Bmax, 5), np.float32); bcn = np.zeros((Bmax, 9), np.float32); bd = np.zeros((Bmax, 1), np.float32)
    st = dict(ptr=0, full=False, steps=0, qupd=0, aupd=0)
    crit = lambda o, e: np.concatenate([o, (e.x[2:4] / 10).astype(np.float32), e.queue.astype(np.float32)])

    def det(o):
        with torch.no_grad():
            return actor(torch.from_numpy((o.astype(np.float32) / SC[:, None]).T.copy()))[:, 0].numpy().astype(np.float64)

    def rollout(gseed):
        env = Env(NE, dr, np.random.default_rng(gseed), bank, mix); o = env.observe().astype(np.float32) / SC[:, None]
        ret = np.zeros(NE)
        for k in range(T):
            co = crit(o, env)
            with torch.no_grad(): a = actor(torch.from_numpy(o.T.copy()))[:, 0].numpy()
            aprev = env.queue[0].copy(); env.step(a.astype(np.float64)); r, term = tb.reward(env.x, a, rw)
            term = term | env.deadNew; r[env.deadNew] = -rw["termPenalty"]
            r[~term] -= rw["regen"] * env.regen[~term] + rw["du"] * (a[~term] - aprev[~term]) ** 2
            o2 = env.observe().astype(np.float32) / SC[:, None]; ret += r
            idx = (st["ptr"] + np.arange(NE)) % Bmax; st["ptr"] = (st["ptr"] + NE) % Bmax; st["full"] |= st["ptr"] < NE
            bo[idx] = o.T; bc[idx] = co.T; ba[idx, 0] = a; br[idx, 0] = r; bn[idx] = o2.T; bcn[idx] = crit(o2, env).T; bd[idx, 0] = term
            st["steps"] += NE
            if term.any():
                env.reset_some(term); ob = env.observe().astype(np.float32) / SC[:, None]; o2[:, term] = ob[:, term]
            o = o2
        return float(ret.mean())

    def batch(B=256):
        n = Bmax if st["full"] else st["ptr"]; j = rng.integers(0, n, B)
        return [torch.from_numpy(z[j]) for z in (bo, bc, ba, br, bn, bcn, bd)]

    def train_critic(n):
        for u in range(n):
            O, Cc, Aa, Rr, O2, C2, Dd = batch()
            with torch.no_grad():
                a2 = (actor_t(O2) + (0.2 * torch.randn_like(Aa)).clamp(-0.5, 0.5)).clamp(-1, 1)
                y = Rr + gamma * (1 - Dd) * qt(torch.cat([C2, a2], 1)).min(1, keepdim=True)[0]
            lq = ((q(torch.cat([Cc, Aa], 1)) - y) ** 2).mean(); oq.zero_grad(); lq.backward(); nn.utils.clip_grad_norm_(q.parameters(), 10.0); oq.step()
            if u % 2 == 0:
                with torch.no_grad():
                    for pt, pq in zip(qt.parameters(), q.parameters()): pt.mul_(1 - 2 * tau).add_(2 * tau * pq)
            st["qupd"] += 1

    def train_actor(n):
        oa = torch.optim.Adam(actor.parameters(), cfg["lrA"])
        for _ in range(n):
            O, Cc = batch()[:2]; l = -q.a(torch.cat([Cc, actor(O)], 1)).mean()
            oa.zero_grad(); l.backward(); nn.utils.clip_grad_norm_(actor.parameters(), 10.0); oa.step(); st["aupd"] += 1

    path = os.path.join(OUT, f"log_{RUN}.csv"); fh = open(path, "w", newline=""); w = csv.writer(fh)
    w.writerow(["gen", "pass_d1", "pass_d2", "train_s", "env_steps", "q_updates", "a_updates", "fit_best", "fit_mean", "fit_meanactor", "wpk_d1", "wpk_d2", "armmax_d1", "armmax_d2"])
    t0 = time.perf_counter(); tev = 0.0; fb = fm = fmu = float("nan"); AM = [float("nan"), float("nan")]

    def log(g, d1, d2):
        row = [g, d1, d2, round(time.perf_counter() - t0 - tev, 1), st["steps"], st["qupd"], st["aupd"], round(fb, 1), round(fm, 1), round(fmu, 1),
               round(WSTAT[0], 3), round(WSTAT[1], 3), round(AM[0], 2), round(AM[1], 2)]
        w.writerow(row); fh.flush(); print("cemrl", *row, flush=True)

    setflat(actor, mu); te = time.perf_counter(); d1, d2 = evaluate(det); AM[:] = arm_max_hanging(det); tev += time.perf_counter() - te; log(0, d1, d2)
    for g in range(1, G + 1):
        gseed = seed * 1000 + g
        X = mu[None, :] + var.sqrt()[None, :] * torch.randn(POP, D)
        n_buf = Bmax if st["full"] else st["ptr"]
        if n_buf >= WARM:
            train_critic(QUPD)
            for i in range(ne):                               # RL half: TD3 actor steps from their sampled weights
                setflat(actor, X[i]); train_actor(QUPD // ne); X[i] = flat(actor)
        fit = np.zeros(POP)
        for i in range(POP):                                  # evaluate all (common random starts) and fill the buffer
            setflat(actor, X[i]); fit[i] = rollout(gseed)
        order = np.argsort(-fit); E_ = X[torch.from_numpy(order[:ne].copy())]
        old = mu.clone(); mu = (wts[:, None] * E_).sum(0)
        var = (wts[:, None] * (E_ - old[None, :]) ** 2).sum(0) + damp; damp = 0.95 * damp + 0.05 * damp_lim
        setflat(actor_t, mu)
        fb, fm = float(fit.max()), float(fit.mean())
        if g % EVAL_EVERY == 0 or g == G:
            setflat(actor, mu); fmu = rollout(gseed + 7)
            te = time.perf_counter(); d1, d2 = evaluate(det); AM[:] = arm_max_hanging(det); tev += time.perf_counter() - te
            log(g, d1, d2); R.save_ck("cemrl", g, actor[0], d1, d2)
        else:
            print("cemrl gen", g, "fit best %.1f mean %.1f" % (fb, fm), "steps", st["steps"], "t %.1f" % (time.perf_counter() - t0 - tev), flush=True)


if __name__ == "__main__":
    main()
