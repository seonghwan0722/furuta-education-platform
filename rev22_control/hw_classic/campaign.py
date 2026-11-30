"""rev22 unattended hardware campaign: SAC / PPO / CEM under software-injected conditions.

    python campaign.py plan_rev22.json --hw            # real rig (Pi 5).  Start it yourself; it then runs alone.
    python campaign.py plan_rev22.json --sim           # same campaign against the simulator (dry run)
    python campaign.py plan_rev22.json --hw --status   # progress only, no motor command

Design (why it needs few repetitions and why trials do not influence each other):
  * cells = (policy, condition). Each cell is decided by a sequential test (SPRT, p0 0.5 vs p1 0.9, alpha=beta=0.1):
    4 passes in a row -> "통과", 2 fails in a row -> "실패", mixed results continue up to n_max.
    The anchor cell (base condition) always gets >= anchor_n_min trials so its times/metrics are usable.
  * order = randomized complete blocks: every undecided cell runs once per block, in a fresh random order.
    Slow drifts (temperature, friction, zero) are spread over all policies instead of biasing one.
  * before EVERY trial: active settle of the pendulum (small current) -> motor off -> thermal gate -> minimum rest ->
    pendulum zero re-measured from the hanging rest -> new controller object, new observer, arm reference re-latched.
  * sentinel: every N trials a fixed reference trial (not counted). Two sentinel fails in a row stop the campaign
    (the rig changed; results after that point would not be comparable).
  * invalid trials (CAN/I2C fault, not the controller) are repeated and never counted. 3 invalid in a row -> stop.
  * state is saved after each trial (atomic). Re-running the same command resumes at the next trial of the same block.
"""
import argparse, json, math, os, random, statistics, sys, time, csv, traceback
import signal


def _graceful(signum, frame):
    raise KeyboardInterrupt(f"signal {signum}")


# nohup/& starts the process with SIGINT ignored; re-enable it and route SIGTERM the same way so run()'s finally stops the motor
signal.signal(signal.SIGINT, _graceful); signal.signal(signal.SIGTERM, _graceful)
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import controllers as C

Kt, I_NOM, TS = 2.1, 1.5, 0.01


def wrap(a): return math.atan2(math.sin(a), math.cos(a))


def now_s(): return time.strftime("%Y-%m-%d %H:%M:%S")


class Campaign:
    def __init__(self, plan_path, backend, outdir):
        self.plan = json.load(open(plan_path, encoding="utf-8")); self.be = backend
        self.out = outdir; os.makedirs(os.path.join(outdir, "trials"), exist_ok=True)
        self.state_path = os.path.join(outdir, "campaign_state.json")
        self.state = json.load(open(self.state_path, encoding="utf-8")) if os.path.exists(self.state_path) else dict(
            created=now_s(), plan=self.plan, calib=None, trials=[], block=0, pending=[], counted_since_sentinel=0,
            sentinel_fail_streak=0, invalid_streak=0, skipped={}, T0=None, status="running")
        self.sim = not getattr(backend, "realtime", True); self.max_trials = None; self.n_run = 0; self.practice = None

    # ------------------------------------------------------------------ bookkeeping
    def save(self):
        tmp = self.state_path + ".tmp"
        json.dump(self.state, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        os.replace(tmp, self.state_path)

    def log(self, msg):
        line = f"[{now_s()}] {msg}"; print(line, flush=True)
        with open(os.path.join(self.out, "events.log"), "a", encoding="utf-8") as fh: fh.write(line + "\n")

    def cells(self):
        P = self.plan
        out = []
        for pol in P["policies"]:
            for cond in P["conditions"]:
                if cond in P.get("skip", {}).get(pol, []) or f"{pol}|{cond}" in self.state["skipped"]:
                    continue
                out.append(f"{pol}|{cond}")
        # decomposition: for the first rung a policy fails, run each factor of that rung alone (which factor broke it?)
        if P.get("decompose") and P.get("ladder"):
            for pol in P["policies"]:
                for rung in P["ladder"]:
                    if self.decision(f"{pol}|{rung}", "rung_pass")[0] == "실패":
                        out += [f"{pol}|{rung}~{f}" for f in P["conditions"][rung] if len(P["conditions"][rung]) > 1]
                        break
        return out

    def cond_spec(self, cond):
        if "~" in cond:
            rung, fac = cond.split("~"); return {fac: self.plan["conditions"][rung][fac]}
        return self.plan["conditions"][cond]

    def outcomes(self, cell, key="passed"):
        return [t.get(key, t["passed"]) for t in self.state["trials"] if t["cell"] == cell and t["valid"] and not t.get("sentinel")]

    def decision(self, cell, key="passed"):
        P = self.plan["decision"]; pol, cond = cell.split("|"); o = self.outcomes(cell, key); n = len(o)
        if self.cond_spec(cond).get("n_fixed"):
            return ("완료" if n >= self.cond_spec(cond)["n_fixed"] else None), n
        if self.cond_spec(cond).get("push"):
            return ("완료" if n >= P["push_n"] else None), n
        lad = self.plan.get("ladder", [])
        if cond in lad:      # severity ladder: once a milder rung failed, harsher rungs are not run
            for lower in lad[:lad.index(cond)]:
                if self.decision(f"{pol}|{lower}", "rung_pass")[0] == "실패": return "생략", n
        n_min = P["anchor_n_min"] if cond == self.plan["anchor"] else P.get("n_min", 1)
        a = math.log((1 - P["beta"]) / P["alpha"]); b = math.log(P["beta"] / (1 - P["alpha"]))
        up, dn = math.log(P["p1"] / P["p0"]), math.log((1 - P["p1"]) / (1 - P["p0"]))
        llr = sum(up if x else dn for x in o)
        if n >= n_min and llr >= a: return "통과", n
        if n >= n_min and llr <= b: return "실패", n
        if n >= max(P["n_max"], n_min): return "불확정", n
        return None, n

    # ------------------------------------------------------------------ measurement mapping (raw -> policy frame)
    def zero(self, a92):
        """pendulum hanging RAW at this arm angle: team formula (session.zero_raw, depends on arm angle) when the
        backend has it, else the campaign calibration value."""
        if hasattr(self.be, "zero_raw"):
            return self.be.zero_raw(a92)
        return self.state["calib"]["hang_raw"]

    def frame(self, raw, a0, hang=None):
        c = self.state["calib"]
        if hang is None or hasattr(self.be, "zero_raw"): hang = self.zero(raw["a92"])
        th = c["arm_sign"] * math.radians(raw["a92"] - a0)
        ph = wrap(c["pend_sign"] * (raw["raw"] - hang) * 2 * math.pi / 4096 + math.pi)
        return th, ph

    # ------------------------------------------------------------------ reset between trials
    def knock_down(self):
        """pendulum left standing (friction) after a stop: arm torque pulse, the same mechanism as the push disturbance.
        team rule: still (spread <= 6 counts over 1 s) and > 1700 counts from hanging -> pulse, alternate sign, max 3."""
        R = self.plan["reset"]; K = R.get("knock", dict(cur_A=0.6, pulse_s=0.2, max_tries=3, wait_s=3.0))
        for k in range(K["max_tries"] + 1):
            self.be.idle(1.0)
            v = self.be.rest_sample(1.0); a92 = self.be.arm_angle()
            d = self.cdiff(statistics.median(v), self.zero(a92))
            if not (self.spread(v) <= R["settle_spread_counts"] and abs(d) > 1700):
                return k
            if k == K["max_tries"]:
                raise C_Abort(f"pendulum still standing after {k} arm pulses ({d:+.0f} counts)")
            sgn = 1 if k % 2 == 0 else -1
            self.log(f"pendulum stopped standing ({d:+.0f} counts) -> arm pulse {sgn * K['cur_A']:+.2f} A {K['pulse_s']} s (#{k + 1})")
            self.be.begin()
            for _ in range(int(K["pulse_s"] / TS)):
                st = self.be.step(sgn * K["cur_A"])
                if abs(st.get("speed", 0.0)) > math.radians(400): break
            self.be.stop(); self.be.idle(K["wait_s"])

    def still_hanging(self, max_s):
        """team rule (batch_rev22.wait_still): 0.5 s windows with spread <= 6 counts and within +-60 counts of the
        zero formula, 3 in a row. Returns seconds waited, or None after max_s."""
        R = self.plan["reset"]; ok = 0; t0 = time.time(); waited = 0.0
        while waited < max_s:
            v = self.be.rest_sample(0.5); waited = time.time() - t0 if not self.sim else waited + 0.5
            d = self.cdiff(v[-1], self.zero(self.be.arm_angle()))
            ok = ok + 1 if (self.spread(v) <= R["settle_spread_counts"] and abs(d) <= R.get("hang_tol_counts", 60)) else 0
            if ok >= 3: return round(waited, 1)
        return None

    def settle_and_zero(self):
        R = self.plan["reset"]; t0 = time.time(); be = self.be
        if self.state["calib"] is not None:
            self.knock_down()
        if self.state["calib"] is not None and R.get("settler", True):
            hang0 = None
            st = be.begin(); a0 = self.state["calib"].get("home_a92", st["a92"]); obs = C.Observer(); stl = C.Settler(**R.get("settler_gains", {}))
            win = []; ok = False
            for k in range(int(R["settle_max_s"] / TS)):
                th, ph = self.frame(st, a0, hang0); o = obs.update(th, ph)
                u = stl(o) if k > 2 else 0.0            # o[2] = arm angle from the campaign home
                st = be.step(self.state["calib"]["cur_sign"] * u * I_NOM)
                win.append(st["raw"]); win = win[-50:]
                if len(win) == 50 and self.spread(win) <= R["settle_spread_counts"] and abs(o[3]) < 0.05 and abs(o[2]) < math.radians(R.get("home_tol_deg", 10)):
                    ok = True; break
            be.stop()
            if not ok:
                self.log("settler: pendulum not still within settle_max_s, waiting passively")
        # passive wait (also used when the settler is off): team rule, 300 s max
        if self.still_hanging(R.get("still_max_s", 300)) is None:
            raise C_Abort(f"pendulum did not come to rest hanging within {R.get('still_max_s', 300)} s")
        # thermal gate (motor off)
        T = be.temperature()
        if self.state["T0"] is None: self.state["T0"] = T
        lim = min(R["temp_max_c"], self.state["T0"] + R["temp_rise_max_c"])
        waited = 0
        while T is not None and T > lim:
            if waited == 0: self.log(f"thermal gate: motor {T:.0f} C > {lim:.0f} C, cooling")
            be.idle(30.0); waited += 30; T = be.temperature()
            if waited > 3600: raise C_Abort("motor did not cool down in 1 h")
        # minimum rest since the previous trial ended
        last = self.state.get("last_end_wall")
        rest = R["min_rest_s"] - ((time.time() - last) if (last and not self.sim) else 0)
        if self.sim: rest = R["min_rest_s"]
        if rest > 0: be.idle(rest)
        if self.still_hanging(R.get("still_max_s", 300)) is None:
            return self.settle_and_zero()
        v = be.rest_sample(1.0); a92 = be.arm_angle()
        # The pendulum zero is NOT re-taken from this rest: bearing friction lets the pendulum stop up to a few degrees
        # off the true bottom (same size as the zero errors that break PPO_ML), so a per-trial zero would inject a
        # random offset. The campaign zero (calibration, rests on both sides averaged) is used; this rest is a check.
        hang = self.zero(a92)
        dev = self.cdiff(statistics.median(v), hang) * 360 / 4096
        if abs(dev) > R.get("zero_guard_deg", 5.0):
            raise C_Abort(f"pendulum rests {dev:+.1f} deg from the campaign zero: magnet/encoder moved? re-calibrate")
        return dict(hang=hang, rest_dev_deg=round(dev, 2), temp=T, settle_s=round(time.time() - t0, 1), cool_s=waited)

    @staticmethod
    def cdiff(a, b):
        return ((a - b + 2048) % 4096) - 2048

    @staticmethod
    def spread(v):
        # circular spread in counts
        a = np.array(v, float); a = (a - a[0] + 2048) % 4096
        return float(a.max() - a.min())

    # ------------------------------------------------------------------ sign calibration (once per campaign)
    def calibrate(self):
        be = self.be; Cc = self.plan["calibration"]; res = []
        self.state["calib"] = None; home = None; rests = []
        for rep in range(Cc["reps"]):
            for s in (+1, -1):
                self.settle_and_zero_passive()
                hang = statistics.median(be.rest_sample(0.5)); rests.append(hang)
                st = be.begin(); a0 = st["a92"]; tr = []
                if home is None: home = a0                         # arm position at campaign start = home
                for k in range(Cc["pulse_steps"] + Cc["watch_steps"]):
                    cur = s * Cc["pulse_A"] if k < Cc["pulse_steps"] else 0.0
                    st = be.step(cur); tr.append((st["a92"] - a0, int(round(((st["raw"] - hang + 2048) % 4096) - 2048))))
                be.stop()
                da = tr[Cc["pulse_steps"] + 5][0]
                dr = max((r for _, r in tr[:Cc["early_steps"]]), key=abs)
                res.append(dict(sign=s, d_arm_deg=da, d_pend_counts=dr))
                self.log(f"calib rep{rep} pulse {s * Cc['pulse_A']:+.2f} A: arm {da:+.2f} deg, pendulum early {dr:+d} counts")
        arm = {1 if r["sign"] * r["d_arm_deg"] > 0 else -1 for r in res}
        pend = {1 if r["sign"] * r["d_pend_counts"] > 0 else -1 for r in res}
        small = [r for r in res if abs(r["d_arm_deg"]) < Cc["min_arm_deg"] or abs(r["d_pend_counts"]) < Cc["min_pend_counts"]]
        if len(arm) != 1 or len(pend) != 1 or small:
            raise C_Abort(f"sign calibration not consistent/too small: {res}")
        self.settle_and_zero_passive(); rests.append(statistics.median(be.rest_sample(0.5)))
        r0 = rests[0]; offs = [self.cdiff(r, r0) for r in rests]
        hang = (r0 + sum(offs) / len(offs)) % 4096          # rests after + and - pulses averaged (friction dead band cancels)
        self.log(f"campaign pendulum zero {hang:.1f} counts, rests spread {max(offs) - min(offs):.0f} counts")
        self.state["calib"] = dict(arm_sign=arm.pop(), pend_sign=pend.pop(), cur_sign=1, pulses=res, time=now_s(), home_a92=home, hang_raw=hang, rests=rests)
        self.log(f"calibration: {self.state['calib']}")
        self.save()

    def settle_and_zero_passive(self):
        R = self.plan["reset"]; t0 = time.time()
        while True:
            v = self.be.rest_sample(0.5)
            if self.spread(v) <= R["settle_spread_counts"]: return
            if time.time() - t0 > 600 and not self.sim: raise C_Abort("pendulum not at rest for calibration")
            self.be.idle(2.0)

    # ------------------------------------------------------------------ one trial
    def run_trial(self, cell, sentinel=False):
        pol, cond = cell.split("|"); P = self.plan; cd = dict(self.cond_spec(cond)); TR = P["trial"]
        rs = random.Random(int(P["seed"]) * 100003 + len(self.state["trials"]))     # deterministic, differs per trial
        pre = self.settle_and_zero()
        ctl = C.make(P["policies"][pol])
        obs_i = C.Observer(tau=cd.get("filter_tau", 0.03)); obs_e = C.Observer(tau=0.03)
        D = cd.get("delay_steps", 0); q = [0.0] * D; last = 0.0
        Imax = cd.get("imax", I_NOM); zero = math.radians(cd.get("zero_deg", 0.0)); ns = math.radians(cd.get("noise_deg", 0.0))
        cnt = cd.get("counts"); drop = cd.get("drop", 0.0); dist = cd.get("dist_nm", 0.0) / Kt
        push = cd.get("push"); pushes = list(P["push"]["levels_nm"]) if push else []
        team = P.get("criterion") == "team"
        fixed_T = cd.get("fixed_T") or (TR.get("T_team") if team and not push else None)
        T = TR["T_push"] if push else (fixed_T or TR["T"])
        st = self.be.begin(); a0 = st["a92"]; hang = pre["hang"]
        rows = []; held = 0; reach = None; ebr = 0.0; ebr_max = 0.0; sat = 0; interlock = None; tctl = []; late = []
        ph_max_after = []; p_state = None; prec = []; imu_vals = []
        cs = self.state["calib"]["cur_sign"]; asg = self.state["calib"]["arm_sign"]
        N = int(T / TS)
        # per-trial CSV in the team format (analyze_runs.py works on trials/<policy>__<cond>/), written while running
        tid = len(self.state["trials"]) + 1
        cdir = os.path.join(self.out, "trials", f"{pol}__{cond}{'__sentinel' if sentinel else ''}"); os.makedirs(cdir, exist_ok=True)
        fn = os.path.join(cdir, f"run_{tid:04d}.csv"); fh = open(fn, "w", newline="", encoding="utf-8"); w = csv.writer(fh)
        w.writerow(["t", "theta", "theta_dot", "alpha", "alpha_dot", "u", "iq", "a92_deg", "pend_raw", "pend_zero_raw",
                    "iq_reply", "temp_C", "obs_theta", "obs_alpha", "inj_dist_A", "ctrl_ms", "late_ms", "imu_dev_deg"])
        try:
            for k in range(N):
                a92_k, raw_k = st["a92"], st["raw"]
                th, ph = self.frame(st, a0, hang)
                oe = obs_e.update(th, ph); w_e, v_e = oe[4], oe[3]
                thi = th + (rs.gauss(0, ns) if ns else 0.0); phi = ph + zero + (rs.gauss(0, ns) if ns else 0.0)
                if cnt: phi = wrap(round(phi / (2 * math.pi) * cnt) * 2 * math.pi / cnt)
                o = obs_i.update(thi, phi)
                t1 = time.perf_counter(); u = ctl(o); tctl.append(time.perf_counter() - t1)
                cur = max(-Imax, min(Imax, round(u * I_NOM / 0.01) * 0.01))
                if drop and rs.random() < drop: cur = last
                last = cur
                if D: q.append(cur); cur = q.pop(0)
                extra = dist
                # ---------------- push schedule: after the 5 s strict hold, then every time it is back and quiet
                t = k * TS
                if push and reach is not None:
                    if p_state is None and pushes and held >= int(TR["hold_s"] / TS) + int(1.0 / TS):
                        p_state = dict(level=pushes.pop(0), k0=k, maxdev=0.0, rec=None, quiet=0)
                    if p_state is not None:
                        dk = k - p_state["k0"]
                        if dk < int(P["push"]["pulse_s"] / TS):
                            extra += p_state["level"] / Kt
                        p_state["maxdev"] = max(p_state["maxdev"], abs(math.degrees(ph)))
                        okq = abs(math.degrees(ph)) <= 5 and abs(w_e) <= 0.5
                        p_state["quiet"] = p_state["quiet"] + 1 if okq else 0
                        if p_state["rec"] is None and p_state["quiet"] >= int(1.0 / TS) and dk > int(P["push"]["pulse_s"] / TS):
                            p_state["rec"] = max(0.0, (dk - int(1.0 / TS)) * TS)   # 0 = never left the band
                        if p_state["rec"] is not None and p_state["quiet"] >= int(2.0 / TS):
                            prec.append(dict(level=p_state["level"], rec_s=p_state["rec"], in_place=p_state["maxdev"] < 90, maxdev=p_state["maxdev"]))
                            p_state = None; held = int(TR["hold_s"] / TS)          # continue with the next push
                        elif dk * TS > P["push"]["recover_s"]:
                            prec.append(dict(level=p_state["level"], rec_s=None, in_place=False, maxdev=p_state["maxdev"]))
                            pushes = []; p_state = None                            # stop pushing once one is not recovered
                cmd = max(-I_NOM, min(I_NOM, cur + extra))
                if abs(cmd) >= 0.999 * min(Imax, I_NOM): sat += 1
                try:
                    st = self.be.step(cs * cmd)
                except InterlockTrip as e:
                    interlock = f"t={t:.2f}s {e}"; break
                if st.get("late") is not None: late.append(st["late"])
                v_m = asg * st.get("speed", v_e)
                # regen energy of one continuous braking event (same definition as the simulations)
                pb = max(0.0, -Kt * cmd * v_m) * TS; ebr = ebr + pb if pb > 0 else 0.0; ebr_max = max(ebr_max, ebr)
                # strict criterion on the TRUE (not injected) measurement
                ok = abs(math.degrees(ph)) <= 5 and abs(w_e) <= 0.5
                held = held + 1 if ok else 0
                if reach is None and held >= int(TR["hold_s"] / TS): reach = t - TR["hold_s"] + TS
                if abs(v_m) >= TR["arm_lim"] or abs(w_e) >= TR["pend_lim"]:
                    interlock = f"t={t:.2f}s arm {v_m:.1f} pend {w_e:.1f}"; break
                rows.append((round(t, 3), th, ph, v_m, w_e, u, cmd, st.get("iq"), st.get("temp"), tctl[-1] * 1e3, st.get("late", 0) * 1e3))
                # team columns: alpha 0 = hanging, pi = upright; iq = commanded current in 0.01 A
                w.writerow([round(t, 3), round(th, 5), round(v_m, 4), round(wrap(ph + math.pi), 5), round(w_e, 4), round(u, 4),
                            int(round(cmd / 0.01)), a92_k, raw_k, round(self.zero(a92_k), 1),
                            "" if st.get("iq") is None else int(round(st["iq"] / 0.01)), st.get("temp"),
                            round(thi, 5), round(wrap(phi + math.pi), 5), round(cmd - cur, 4),
                            round(tctl[-1] * 1e3, 3), round(st.get("late", 0) * 1e3, 3), st.get("imu_dev", "")])
                if st.get("imu_dev") not in (None, ""): imu_vals.append(st["imu_dev"])
                if k % 100 == 0: fh.flush()
                if not push and not fixed_T and reach is not None and t >= reach + TR["hold_s"] + TR["post_s"]:
                    break                                          # pass is settled + post window recorded: end early
                if push and reach is not None and not pushes and p_state is None:
                    break
        finally:
            self.be.stop(); fh.close()
        self.state["last_end_wall"] = time.time()
        tend = rows[-1][0] if rows else 0.0
        last10 = [r for r in rows if r[0] >= tend - TR["post_s"]]   # last post_s seconds of the trial
        passed = interlock is None and reach is not None and reach <= TR["reach_max_s"]
        if push:   # push trial passes = every scheduled push recovered
            passed = interlock is None and reach is not None and len(prec) == len(P["push"]["levels_nm"]) and all(p["rec_s"] is not None for p in prec)
        E = team_metrics(rows, P.get("team", {}))
        E["imu_max"] = max(imu_vals) if imu_vals else None
        E["E17"] = bool(E["E15"] and E["falls"] == 0 and interlock is None and T >= 60 - 1e-9) if cd.get("fixed_T") else None
        strict = bool(passed)
        rung_pass = None
        if team and not push:     # team criterion fixed before the tests: E15 and E16 (E17 for the 60 s cells)
            # + strict criterion (+-5 deg and +-0.5 rad/s held 5 s) when team.with_strict
            ws = strict if P["team"].get("with_strict") else True
            passed = interlock is None and E["E15"] and E["E16"] and (E["E17"] if cd.get("fixed_T") else True) and ws
            # severity rungs above the anchor (and their decomposition) test robustness, not swing-up speed:
            # judged on E15 only when team.rung_criterion == "E15"; the anchor keeps E15+E16 for the acceptance line
            rung_pass = bool(interlock is None and E["E15"] and ws) if P["team"].get("rung_criterion") == "E15" else bool(passed)
            if cond != P["anchor"] and not cd.get("fixed_T") and P["team"].get("rung_criterion") == "E15":
                passed = rung_pass
        res = dict(cell=cell, sentinel=sentinel, valid=True, passed=bool(passed), rung_pass=rung_pass, strict_pass=strict, team=E, reach_s=reach, interlock=interlock,
                   upright_end=bool(last10) and all(abs(math.degrees(r[2])) < 10 for r in last10),
                   wjit=max((abs(r[4]) for r in last10), default=None), max_arm=max((abs(r[3]) for r in rows), default=None),
                   regen_J=round(ebr_max, 3), sat_pct=100 * sat / max(1, len(rows)), Irms=math.sqrt(sum(r[6] ** 2 for r in rows) / max(1, len(rows))),
                   t_ctrl_ms_p99=float(np.percentile(tctl, 99) * 1e3) if tctl else None, late_ms_p99=float(np.percentile(late, 99) * 1e3) if late else None,
                   no_start=not any(abs(r[1]) > math.radians(2) for r in rows[:300]),   # arm never moved in the first 3 s
                   pushes=prec, pre=pre, end=now_s())
        res["file"] = os.path.relpath(fn, self.out); res["id"] = tid
        return res

    # ------------------------------------------------------------------ CEM compute check on this machine
    def compute_check(self):
        P = self.plan
        for pol, spec in P["policies"].items():
            if spec["kind"] != "cem" or f"{pol}|_checked" in self.state["skipped"]: continue
            c = C.make(spec); o = [math.cos(3.0), math.sin(3.0), 0.0, 0.0, 0.0]
            for _ in range(5): c(o)                                     # numba compile
            ts = []
            for i in range(300):
                o = [math.cos(3.0 - i * 0.01), math.sin(3.0 - i * 0.01), 0.0, 0.1, 0.5]
                t1 = time.perf_counter(); c(o); ts.append(time.perf_counter() - t1)
            p99 = float(np.percentile(ts, 99) * 1e3)
            self.log(f"{pol} compute on this machine: median {np.median(ts) * 1e3:.2f} ms, p99 {p99:.2f} ms (budget {P['compute_budget_ms']} ms)")
            self.state["skipped"][f"{pol}|_checked"] = dict(p99_ms=p99, median_ms=float(np.median(ts) * 1e3))
            if p99 > P["compute_budget_ms"] and not self.sim:
                for cond in P["conditions"]:
                    self.state["skipped"][f"{pol}|{cond}"] = f"계산 시간 초과 p99 {p99:.1f} ms"
                self.log(f"{pol}: all cells skipped (compute)")
            self.save()

    # ------------------------------------------------------------------ main loop
    def run(self):
        S = self.state; P = self.plan
        self.be.open()
        try:
            if S["calib"] is None: self.calibrate()
            if self.practice:
                for _ in range(self.practice):
                    self.do_trial(P["sentinel"]["cell"], sentinel=True); self.save()
                S["status"] = "practice done"; self.log("practice finished (trials are marked sentinel, not counted)"); return
            self.compute_check()
            while True:
                if not S["pending"]:
                    todo = [c for c in self.cells() if self.decision(c)[0] is None]
                    if not todo: break
                    S["block"] += 1; rnd = random.Random(P["seed"] * 1000 + S["block"]); rnd.shuffle(todo)
                    S["pending"] = todo; self.log(f"block {S['block']}: {len(todo)} cells"); self.save()
                if self.max_trials is not None and self.n_run >= self.max_trials:
                    self.log(f"stopped after {self.n_run} trial(s) (--max-trials); run the same command to continue"); break
                cell = S["pending"][0]
                if self.decision(cell)[0] is not None: S["pending"].pop(0); self.save(); continue
                if S["counted_since_sentinel"] >= P["sentinel"]["every"]:
                    ok = self.do_trial(P["sentinel"]["cell"], sentinel=True); self.save()
                    if S["sentinel_fail_streak"] >= P["sentinel"]["max_fail_streak"]:
                        raise C_Abort("sentinel failed repeatedly: the rig changed (zero, friction, temperature?)")
                    if not ok or S["sentinel_fail_streak"] > 0: continue  # invalid or failed once: run the sentinel again
                    S["counted_since_sentinel"] = 0
                ok = self.do_trial(cell)
                if ok: S["pending"].pop(0); S["counted_since_sentinel"] += 1
                self.save()
            if self.max_trials is not None and self.n_run >= self.max_trials: S["status"] = "paused"
            else: S["status"] = "done"; self.log("campaign finished")
        except C_Abort as e:
            S["status"] = f"aborted: {e}"; self.log(f"ABORT: {e}")
        finally:
            try: self.be.stop()          # whatever raised: never leave a torque command / released brake behind
            except Exception: pass
            self.save(); self.be.close()

    def do_trial(self, cell, sentinel=False):
        S = self.state; self.n_run += 1
        try:
            r = self.run_trial(cell, sentinel)
            S["invalid_streak"] = 0
        except (C_Invalid, HardwareFaultT) as e:
            S["invalid_streak"] += 1; self.log(f"INVALID trial {cell}: {e} (streak {S['invalid_streak']})")
            S["trials"].append(dict(cell=cell, sentinel=sentinel, valid=False, passed=False, error=str(e), end=now_s()))
            try: self.be.stop()
            except Exception: pass
            if S["invalid_streak"] >= self.plan["max_invalid_streak"]: raise C_Abort("hardware faults in a row")
            return False
        S["trials"].append(r)
        if sentinel:
            S["sentinel_fail_streak"] = 0 if r["passed"] else S["sentinel_fail_streak"] + 1
        d, n = self.decision(cell) if not sentinel else (None, 0)
        self.log(f"#{r['id']} {cell}{' (sentinel)' if sentinel else ''}: {'PASS' if r['passed'] else 'FAIL'} reach {r['reach_s']} "
                 f"max_arm {r['max_arm']:.1f} regen {r['regen_J']} T {r['pre']['temp']} -> cell {d or '계속'} (n={n})")
        if r.get("t_ctrl_ms_p99") and r["t_ctrl_ms_p99"] > self.plan["compute_budget_ms"] and not self.sim:
            self.log(f"warning: controller p99 {r['t_ctrl_ms_p99']:.1f} ms")
        return True


def team_metrics(rows, cfg):
    """Team criterion (section 7). phi = pendulum tilt from upright (rad, wrapped), t from policy start.
    stand time = start of the first unbroken |phi|<10 deg run lasting 0.5 s. E16: stand <= 5 s. E15: >= 90 % of the
    last 2 s upright. falls = exits from |phi|<10 deg after the first stand. Extra (not used for judging): sway RMS,
    arm turns/min, mean |iq|, mean |iq| over whole turns, last motor temp. Base IMU: no sensor on this rig -> None."""
    lim = math.radians(cfg.get("upright_deg", 10.0)); need = int(round(cfg.get("stand_hold_s", 0.5) / TS))
    up = [abs(r[2]) < lim for r in rows]; t = [r[0] for r in rows]
    stand_i = None; run = 0
    for i, u in enumerate(up):
        run = run + 1 if u else 0
        if run >= need: stand_i = i - need + 1; break
    stand = t[stand_i] if stand_i is not None else None
    tail = [u for r, u in zip(rows, up) if r[0] >= t[-1] - cfg.get("tail_s", 2.0)] if rows else []
    E15 = bool(tail) and sum(tail) / len(tail) >= cfg.get("tail_frac", 0.9)
    E16 = stand is not None and stand <= cfg.get("stand_max_s", 5.0)
    falls = 0; sway = []; arm = []; iq = []
    if stand_i is not None:
        for a, b in zip(up[stand_i:], up[stand_i + 1:]):
            if a and not b: falls += 1
        seg = [r for r in rows if r[0] >= stand + 1.0]
        sway = [r[2] for r, u in zip(rows, up) if r[0] >= stand + 1.0 and u]
        arm = [r[1] for r in seg]; iq = [abs(r[7]) for r in seg if r[7] is not None]
    rms = math.degrees(math.sqrt(sum(x * x for x in sway) / len(sway))) if sway else None
    rpm = ((arm[-1] - arm[0]) / (2 * math.pi)) / ((len(arm) - 1) * TS / 60) if len(arm) > 1 else None
    iq_turn = None
    if len(arm) > 1:
        nt = int(abs(arm[-1] - arm[0]) // (2 * math.pi))
        if nt >= 1:
            k = next(i for i, a in enumerate(arm) if abs(a - arm[0]) >= nt * 2 * math.pi)
            iq_turn = sum(iq[:k + 1]) / (k + 1) if iq else None
    return dict(stand_s=stand, E15=E15, E16=E16, falls=falls, sway_rms_deg=rms, arm_rev_per_min=rpm,
                iq_mean=(sum(iq) / len(iq)) if iq else None, iq_mean_turns=iq_turn,
                temp_last=rows[-1][8] if rows else None, imu_max=None)


class C_Abort(RuntimeError): pass
try:
    from backend_hw import InterlockTrip
except Exception:
    class InterlockTrip(RuntimeError): pass
class C_Invalid(RuntimeError): pass
try:
    from backend_hw import HardwareFault as HardwareFaultT
except Exception:
    class HardwareFaultT(RuntimeError): pass


def status(outdir, plan_path):
    camp = Campaign(plan_path, type("B", (), {"realtime": True})(), outdir)
    S = camp.state; n = sum(1 for t in S["trials"] if t["valid"]); inv = sum(1 for t in S["trials"] if not t["valid"])
    print(f"status {S['status']}, block {S['block']}, valid trials {n}, invalid {inv}")
    for c in camp.cells():
        d, k = camp.decision(c); o = camp.outcomes(c)
        print(f"  {c:28s} {d or '진행 중':6s} n={k}  {''.join('o' if x else 'x' for x in o)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("plan"); g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--hw", action="store_true"); g.add_argument("--sim", action="store_true")
    ap.add_argument("--out", default=None); ap.add_argument("--status", action="store_true")
    ap.add_argument("--sim-truth", default="nominal")
    ap.add_argument("--practice", type=int, default=None, help="calibration + N uncounted practice trials of the sentinel cell (SAC_Py base), then exit")
    ap.add_argument("--max-trials", type=int, default=None, help="stop after this many trials in THIS invocation (practice run); state is kept, run again to continue")
    a = ap.parse_args()
    out = os.path.abspath(a.out or os.path.join(HERE, "runs", "hw" if a.hw else "sim"))
    a.plan = os.path.abspath(a.plan)
    if a.status: status(out, a.plan); sys.exit(0)
    plan = json.load(open(a.plan, encoding="utf-8"))
    if a.hw:
        from backend_hw import HwBackend; be = HwBackend(plan["hardware"])
    else:
        from backend_sim import SimBackend; be = SimBackend(dict(plan.get("sim", {}), truth=a.sim_truth))
    camp = Campaign(a.plan, be, out); camp.max_trials = a.max_trials; camp.practice = a.practice; camp.run()
