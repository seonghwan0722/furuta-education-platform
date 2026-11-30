"""PID / LQR / LMPC for the rev22 rig, scalar (pure Python + numpy) port of rev22_control/code/ctrl.Controller (n=1).
Same observation as the RL policies: o = [cos(phi), sin(phi), wrap(arm), arm_rate_f, pend_rate_f], phi = pendulum from UPRIGHT.
Returns u in [-1, 1] (x 1.5 A = x 3.15 N m).  Needs only numpy (no scipy / quadprog on the Pi).
Design data (K, observer L, QP matrices, model) come from an npz made by export_classic.py; gates/gains come from the
plan JSON so they can be changed between hardware trials without regenerating anything:
  mode        'pid' | 'lqr' | 'lmpc'
  kscale      multiplies the balance gains (LQR K, PID gains; LMPC: multiplies the QP output)        default 1
  pid         [Kp_pend, Kd_pend, Kp_arm, Kd_arm, Ki_pend]   (PID only; default 0.75 x K + Ki 0.5)
  kE, capAng_deg, capRate, relAng_deg, v1, v2, vGuard, armClamp, brakeMax, brakeV, brakeMaxBal, brakeVBal, slewBal, predExtra
  fc          balance Coulomb compensation of the arm, fraction of 1.0 = 0.30 N m (default 0)"""
import math
import numpy as np


def wrap(a):
    return math.atan2(math.sin(a), math.cos(a))


G_DEFAULT = dict(kE=600.0, capAng_deg=20.0, capRate=4.5, relAng_deg=40.0, Erest=1e-3, v1=10.0, v2=14.0, vGuard=13.5,
                 armClamp=0.6, brakeMax=0.0, brakeV=1.0, brakeMaxBal=0.33, brakeVBal=4.0, slewBal=None, predExtra=0,
                 kscale=1.0, pid=None, fc=0.0, fcV=0.05)


class Model:
    def __init__(self, p):
        self.a, self.b, self.b2, self.g, self.d = p['alpha'], p['beta'], p['beta2'], p['gam'], p['delta']
        self.ep, self.et, self.cl, self.tm = p['eta_phi'], p['eta_theta'], p['coulomb'], p['tau_max']

    def f(self, x0, x1, x2, x3, tau):
        s = math.sin(x1); c = math.cos(x1)
        dd = self.a + self.b * s * s; bb = self.g * c
        sg = 1.0 if x2 > 0 else (-1.0 if x2 < 0 else 0.0)
        ff = tau - 2 * self.b * s * c * x2 * x3 + self.g * s * x3 * x3 - self.ep * x2 - self.cl * sg
        gg = self.b * s * c * x2 * x2 - self.et * x3 + self.d * s
        det = dd * self.b2 - bb * bb
        return x2, x3, (self.b2 * ff - bb * gg) / det, (dd * gg - bb * ff) / det

    def rk4(self, x, a, Ts=0.01, h=0.002):
        tau = self.tm * a; x0, x1, x2, x3 = x
        for _ in range(int(round(Ts / h))):
            k1 = self.f(x0, x1, x2, x3, tau)
            k2 = self.f(x0 + h / 2 * k1[0], x1 + h / 2 * k1[1], x2 + h / 2 * k1[2], x3 + h / 2 * k1[3], tau)
            k3 = self.f(x0 + h / 2 * k2[0], x1 + h / 2 * k2[1], x2 + h / 2 * k2[2], x3 + h / 2 * k2[3], tau)
            k4 = self.f(x0 + h * k3[0], x1 + h * k3[1], x2 + h * k3[2], x3 + h * k3[3], tau)
            x0 += h / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0]); x1 += h / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
            x2 += h / 6 * (k1[2] + 2 * k2[2] + 2 * k3[2] + k4[2]); x3 += h / 6 * (k1[3] + 2 * k2[3] + 2 * k3[3] + k4[3])
        return [x0, x1, x2, x3]


def solve_qp(H, Hi, f, A, b, U0=None, tol=1e-10, it_max=40):
    """min 0.5 U'HU + f'U  s.t. A U <= b, H positive definite. Primal active-set method from a feasible start
    (Nocedal & Wright alg. 16.3). U0 must be feasible (U = 0 is used; returns ok=False if it is not).
    Same optimum as quadprog.solve_qp(H, -f, -A.T, -b) (checked on 3000 random states)."""
    n = H.shape[0]
    U = np.zeros(n) if U0 is None else U0.copy()
    if (A @ U - b).max() > 1e-9:
        return U, False
    W = []
    for _ in range(it_max):
        g = H @ U + f
        if W:
            Aw = A[W]
            KKT = np.block([[H, Aw.T], [Aw, np.zeros((len(W), len(W)))]])
            sol = np.linalg.solve(KKT, np.concatenate([-g, np.zeros(len(W))]))
            p, lam = sol[:n], sol[n:]
        else:
            p = -Hi @ g; lam = np.zeros(0)
        if np.abs(p).max() < 1e-12:
            if len(lam) == 0 or lam.min() >= -tol:
                return U, True
            W.pop(int(np.argmin(lam)))
            continue
        Ap = A @ p; r = b - A @ U
        Ap[W] = 0.0
        t = np.full(len(b), np.inf); m = Ap > 1e-14; t[m] = r[m] / Ap[m]
        blk = int(np.argmin(t)); a = t[blk]
        if a >= 1.0:
            U = U + p
        else:
            U = U + max(a, 0.0) * p; W.append(blk)
    return U, True          # iteration cap (compute budget): iterate is feasible, slightly suboptimal


class Classic:
    def __init__(self, npz, gates=None):
        d = np.load(npz, allow_pickle=False)
        self.p = {k: float(d['p_' + k]) for k in ('alpha', 'beta', 'beta2', 'gam', 'delta', 'eta_phi', 'eta_theta', 'coulomb', 'tau_max')}
        self.m = Model(self.p)
        self.K = [float(k) for k in d['K'][0]]; self.L = [[float(a) for a in r] for r in d['L']]
        self.H = d['H']; self.Hi = np.linalg.inv(self.H); self.Fq = d['Fq']; self.Gv = d['Gv']; self.Fv = d['Fv']
        self.vmax = float(d['vmax']); N = self.H.shape[0]; self.N = N
        self.Abox = np.vstack([np.eye(N), -np.eye(N)])
        self.Afull = np.vstack([self.Abox, self.Gv, -self.Gv])
        g = dict(G_DEFAULT); g.update(gates or {}); self.g = g
        if g['pid'] is None:
            K = [-k for k in self.K]; g['pid'] = [0.75 * K[1], 0.75 * K[3], 0.75 * K[0], 0.75 * K[2], 0.5]
        self.capAng = math.radians(g['capAng_deg']); self.relAng = math.radians(g['relAng_deg'])
        self.init = False; self.qp_fail = 0; self.bal = False

    def __call__(self, o):
        g = self.g; m = self.m; p = self.p
        thm = math.atan2(float(o[1]), float(o[0])); phm = float(o[2])
        if not self.init:
            self.xh = [phm, thm, 0.0, 0.0]; self.c1 = 0.0; self.c2 = 0.0; self.bal = False; self.home = 0.0; self.iint = 0.0
            self.init = True
        else:
            xp = m.rk4(self.xh, self.c2)
            e0 = wrap(phm - xp[0]); e1 = wrap(thm - xp[1]); L = self.L
            self.xh = [xp[i] + L[i][0] * e0 + L[i][1] * e1 for i in range(4)]
        xf = m.rk4(self.xh, self.c1)
        if g['predExtra']:
            xf = m.rk4(xf, self.c1, Ts=0.002 * g['predExtra'])
        th = wrap(xf[1]); w = xf[3]; v = xf[2]
        cap = abs(th) < self.capAng and abs(w) < g['capRate']
        if cap and not self.bal:
            self.home = xf[0]
        self.bal = (self.bal and abs(th) < self.relAng) or cap
        if not self.bal:
            self.iint = 0.0
            E = .5 * p['beta2'] * w * w + p['delta'] * (math.cos(th) - 1)
            dsg = math.copysign(1.0, w * math.cos(th)) if w * math.cos(th) != 0 else 1.0
            u = g['kE'] * E * dsg
            if (E + 2 * p['delta']) < g['Erest'] and abs(th) > math.pi / 2:
                u = -math.copysign(1.0, math.sin(th)) if math.sin(th) != 0 else -1.0
            over = max(0.0, (abs(v) - g['v1']) / (g['v2'] - g['v1']))
            if u != 0 and v != 0 and (u > 0) == (v > 0):
                u *= max(0.0, 1 - over)
        else:
            z = [max(-g['armClamp'], min(g['armClamp'], xf[0] - self.home)), th, v, w]
            ks = g['kscale']
            if g['mode'] == 'lqr':
                u = -ks * sum(self.K[i] * z[i] for i in range(4))
            elif g['mode'] == 'pid':
                G = g['pid']
                base = ks * (G[0] * z[1] + G[1] * z[3] + G[2] * z[0] + G[3] * z[2])
                cand = base + ks * G[4] * (self.iint + 0.01 * z[1])
                if abs(cand) <= 1 or (cand > 0) != (z[1] > 0):
                    self.iint += 0.01 * z[1]
                u = base + ks * G[4] * self.iint
            else:
                zz = np.array(z); f = self.Fq @ zz; fv = self.Fv @ zz
                bfull = np.concatenate([np.ones(2 * self.N), self.vmax - fv, self.vmax + fv])
                U, ok = solve_qp(self.H, self.Hi, f, self.Afull, bfull)
                if not ok:
                    self.qp_fail += 1
                    U, _ = solve_qp(self.H, self.Hi, f, self.Abox, np.ones(2 * self.N))
                u = ks * float(U[0])
            if g['fc'] and abs(v) > g['fcV']:
                u += g['fc'] * 0.30 / p['tau_max'] * math.copysign(1.0, v)
            if g['mode'] != 'lmpc' and abs(v) > g['vGuard'] and u != 0 and (u > 0) == (v > 0):
                u = 0.0
        u = max(-1.0, min(1.0, u))
        if u != 0 and (u > 0) != (v > 0) and abs(v) > g['brakeV'] and not self.bal:
            u = math.copysign(min(abs(u), g['brakeMax']), u)
        if u != 0 and (u > 0) != (v > 0) and abs(v) > g['brakeVBal'] and self.bal:
            u = math.copysign(min(abs(u), g['brakeMaxBal']), u)
        if g['slewBal'] is not None and self.bal:
            u = self.c1 + max(-g['slewBal'], min(g['slewBal'], u - self.c1))
        u = math.copysign(math.floor(abs(u) * 150 + 0.5) / 150, u)
        self.c2 = self.c1; self.c1 = u
        return u
