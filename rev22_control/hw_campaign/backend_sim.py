"""Simulated hardware with the SAME raw interface as backend_hw (0x92 degrees, AS5600 counts, iq amps, motor temp).
Used to dry-run the whole campaign (order, stopping rules, resets, resume) before touching the real rig.
Plant: rev22 analytic model (coefficients copied from rev22_control stress.py: REV22 nominal, IDENT08 pessimistic)
+ arm stiction + pendulum bearing friction + deliberately 'wrong' raw signs/zero, so the sign/zero calibration
path is exercised too. Self-contained (numpy only)."""
import math
import numpy as np

TWO_PI = 2 * math.pi
REV22 = dict(alpha=0.02524484966634696, beta=0.00033927654995443964, beta2=0.00034044645664679893,
             gam=0.0002246910791273731, delta=0.02755307586113978, eta_phi=0.186, eta_theta=0.0001, coulomb=0.785)
IDENT08 = dict(REV22, alpha=0.022009004435187884, gam=0.00017975286330189848, eta_phi=0.12, coulomb=0.4)


class XPlant:
    """x = [arm, pend(0=upright), arm_rate, pend_rate]; same equations as stress.XPlant (scalar version)."""
    def __init__(self, p, stic=0.0, coulTh=0.0):
        self.p = p; self.coulS = p["coulomb"] * (1 + stic); self.stic = stic > 0; self.coulTh = coulTh

    def reset(self, x0): self.x = np.array(x0, float).reshape(4, 1).copy()

    def _accel(self, x, tau):
        p = self.p; s = math.sin(x[1]); c = math.cos(x[1]); v = x[2]; w = x[3]
        d = p["alpha"] + p["beta"] * s * s; b = p["gam"] * c
        f = tau - 2 * p["beta"] * s * c * v * w + p["gam"] * s * w * w - p["eta_phi"] * v - p["coulomb"] * np.sign(v)
        g = p["beta"] * s * c * v * v - p["eta_theta"] * w + p["delta"] * s - self.coulTh * math.tanh(w / 0.05)
        det = d * p["beta2"] - b * b
        return np.array([(p["beta2"] * f - b * g) / det, (d * g - b * f) / det])

    def advance(self, tau_new, tau_old=None, n_old=0, nsub=5, h=0.002):
        x = self.x[:, 0].copy(); tau0 = float(np.ravel(tau_new)[0])
        for _ in range(nsub):
            tau = tau0; stk = self.stic and abs(x[2]) < 1e-3 and abs(tau) < self.coulS
            if stk: tau = 0.0; x[2] = 0.0
            rhs = lambda z: np.concatenate([z[2:4], self._accel(z, tau)])
            k1 = rhs(x); k2 = rhs(x + h / 2 * k1); k3 = rhs(x + h / 2 * k2); k4 = rhs(x + h * k3)
            dx = h / 6 * (k1 + 2 * k2 + 2 * k3 + k4); x = x + dx
            if stk: x[2] = 0.0; x[0] -= dx[0]
        self.x = x.reshape(4, 1)


class SimBackend:
    def __init__(self, cfg):
        truth = cfg.get("truth", "nominal")
        self.p = dict(REV22 if truth == "nominal" else IDENT08)
        self.XPlant = XPlant
        self.stic, self.coulTh = cfg.get("stiction", 0.5), cfg.get("pend_coulomb", 1e-3)
        self.arm_raw_sign, self.pend_raw_sign, self.cur_raw_sign = -1, +1, -1      # 'unknown' to the campaign
        self.hang_raw = 2034.0 + cfg.get("zero_error_counts", 0.0)
        self.T, self.Tamb = 30.0, 28.0
        self.rs = np.random.RandomState(cfg.get("seed", 3))
        self.realtime = False
        self.t = 0.0
        self.plant = XPlant(self.p, stic=self.stic, coulTh=self.coulTh)
        self.plant.reset(np.array([[0.0], [math.pi + 0.02], [0.0], [0.0]]))
        self.a0 = 0.0

    # ---- raw sensors
    def _raw(self):
        x = self.plant.x[:, 0]
        a92 = self.arm_raw_sign * math.degrees(x[0]) + self.a0
        a92 = round(a92 * 100) / 100
        psi = math.atan2(math.sin(x[1] - math.pi), math.cos(x[1] - math.pi))            # 0 = hanging
        hang = self.hang_raw + 3.4 * math.cos(math.radians(a92 - 200.0))
        raw = int(round(hang + self.pend_raw_sign * psi * 4096 / TWO_PI)) % 4096
        return a92, raw, self.arm_raw_sign * x[2]

    def _advance(self, cur_phys, dt=0.01):
        cur = self.cur_raw_sign * cur_phys
        tau = np.array([2.1 * cur])
        n = int(round(dt / 0.01))
        for _ in range(n):
            self.plant.advance(tau, tau, np.zeros(1))
            self.T += 0.01 * (0.12 * cur * cur - (self.T - self.Tamb) / 600.0)
            self.t += 0.01

    # ---- interface used by campaign.py
    def open(self): pass
    def close(self): pass
    def stop(self): self.plant.x[2, 0] *= 0.0 if abs(self.plant.x[2, 0]) < 2 else 0.5

    def idle(self, seconds):
        """motor off: pendulum and arm coast (stiction, friction)."""
        for _ in range(int(seconds / 0.01)):
            self._advance(0.0)

    def rest_sample(self, seconds=0.5):
        v = []
        for _ in range(int(seconds / 0.01)):
            self._advance(0.0); v.append(self._raw()[1])
        return v

    def begin(self):
        self.qprev = 0.0
        a92, raw, spd = self._raw(); return dict(a92=a92, raw=raw, speed=spd, temp=self.T, iq=0.0)

    def step(self, cur_phys):
        prev, self.qprev = getattr(self, 'qprev', 0.0), cur_phys      # 1-period transport delay like PiEnv delay=1
        self._advance(prev)
        a92, raw, spd = self._raw()
        return dict(a92=a92, raw=raw, speed=spd, temp=self.T, iq=cur_phys, ok=True,
                    t_cycle=0.01, t_ctrl=0.0)

    def temperature(self): return self.T

    def zero_raw(self, a92):
        """like the team formula: hanging RAW drifts with the arm angle (amplitude 3.4 counts here)."""
        return self.hang_raw + 3.4 * math.cos(math.radians(a92 - 200.0))

    def arm_angle(self): return self._raw()[0]

    def bump(self, dv=0.0, dw=0.0):
        """sim only: velocity kick (used to emulate a hand push; the campaign itself pushes through arm torque)."""
        self.plant.x[2, 0] += dv; self.plant.x[3, 0] += dw
