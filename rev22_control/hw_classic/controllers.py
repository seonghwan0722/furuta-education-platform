"""Controllers for the rev22 hardware campaign. All take the 5-vector Pi observation
[cos(phi), sin(phi), wrap(theta), theta_dot_f, phi_dot_f]  (phi = pendulum from UPRIGHT, theta = arm)
and return u in [-1, 1] (x 1.5 A). Every trial builds a NEW controller object (no state carried between trials)."""
import math, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def wrap(a):
    return math.atan2(math.sin(a), math.cos(a))


class MLPPolicy:
    """MATLAB/PyTorch PPO/SAC actor exported as npz (W1 b1 W2 b2 W3 b3 sc). Stateless."""
    def __init__(self, path):
        w = np.load(path)
        self.W = [w[k].astype(np.float32) for k in ("W1", "b1", "W2", "b2", "W3", "b3")]
        self.sc = w["sc"].astype(np.float32)

    def __call__(self, o):
        W1, b1, W2, b2, W3, b3 = self.W
        z = np.asarray(o, np.float32) / self.sc
        h = np.tanh(W1 @ z + b1); h = np.tanh(W2 @ h + b2)
        return float(np.tanh(W3 @ h + b3)[0])


class CEMPolicy:
    """rev22c CEM (cem_core.py = rev22_control/cem/python/cem.py) with the design exported by export_cem.py.
    Has internal state (observer, warm start, disturbance estimate) -> one object per trial."""
    def __init__(self, path, seed=12345):
        from cem_core import cem_batch_step, shift_means   # numba; first call compiles (done in warmup())
        self._step, self._shift = cem_batch_step, shift_means
        d = np.load(path)
        self.pv, self.gv, self.P, self.L, self.L5 = (np.ascontiguousarray(d[k]) for k in ("pv", "gv", "P", "L", "L5"))
        self.hold = int(d["hold"]); M = int(d["H"]) // self.hold
        self.xh = np.zeros((4, 1)); self.c1 = np.zeros(1); self.c2 = np.zeros(1); self.bal = np.zeros(1, np.bool_)
        self.home = np.zeros(1); self.mean = np.zeros((M, 1)); self.st = np.array([seed or 1], dtype=np.uint32)
        self.init = np.zeros(1, np.int64); self.k = 0; self.dh = np.zeros(1)

    def __call__(self, o):
        u = self._step(np.ascontiguousarray(np.asarray(o, float).reshape(5, 1)), self.xh, self.c1, self.c2, self.bal, self.home,
                       self.mean, self.st, self.init, self.pv, self.gv, self.P, self.L, self.dh, self.L5)
        self._shift(self.mean, self.k, self.hold); self.k += 1
        return float(u[0])


def make(spec):
    """spec: dict(kind='mlp'|'cem'|'classic', file=..., gates={...} for classic)."""
    p = os.path.join(HERE, "policies", spec["file"])
    if spec["kind"] == "classic":
        from classic_hw import Classic          # PID / LQR / LMPC (rev22, model fitted to the 11-28 hardware logs)
        return Classic(p, spec.get("gates", {}))
    return MLPPolicy(p) if spec["kind"] == "mlp" else CEMPolicy(p)


class Observer:
    """Same as policy_np.PiObserver / sp_env2: finite difference of the measured angles + first-order filter."""
    def __init__(self, tau=0.03, Ts=0.01):
        self.k = Ts / (tau + Ts); self.Ts = Ts; self.prev = None

    def update(self, th, ph):
        if self.prev is None:
            self.prev = (th, ph); self.f = [0.0, 0.0]
        d = ((th - self.prev[0]) / self.Ts, wrap(ph - self.prev[1]) / self.Ts)
        self.f = [f + self.k * (x - f) for f, x in zip(self.f, d)]
        self.prev = (th, ph)
        return [math.cos(ph), math.sin(ph), wrap(th), self.f[0], self.f[1]]


class Settler:
    """Between trials: removes pendulum swing energy near hanging and walks the arm back to the campaign home.
    u = -k psi_dot - ka theta_dot - kp theta, |u| <= umax.  psi = wrap(phi - pi).
    Policy convention: +u -> arm theta_ddot > 0 and, near hanging, psi_ddot > 0."""
    def __init__(self, k=0.08, ka=0.03, kp=0.15, umax=0.3):
        self.k, self.ka, self.kp, self.umax = k, ka, kp, umax

    def __call__(self, o):
        psi_dot, th_dot, th = o[4], o[3], o[2]
        return max(-self.umax, min(self.umax, -self.k * psi_dot - self.ka * th_dot - self.kp * th))
