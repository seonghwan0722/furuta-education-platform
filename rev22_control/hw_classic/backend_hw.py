"""Raspberry Pi 5 + RMD-X6 (CAN 0x141/0x241, 1 Mbps) + AS5600 (I2C 1, 0x36) backend.
Protocol use follows the team's proven host (rev11_s2r 보정결과/pi_host/run_policy.py, session.py, canguard.py):
  0xA1 torque (iq 0.01 A) -> reply temp, iq, speed(dps), angle(1 deg)   |  0x92 multi-turn angle 0.01 deg
  0x77 brake release (+0x9A DATA[3]==1), stop: iq 0 until slow -> 0x81 -> 0x78 -> (0x9C slow) 0x80.
The campaign never sends anything outside these commands. Torque is hard-limited to 1.5 A here, whatever the caller asks."""
import math, os, sys, time

AS5600, RAW_ANGLE = 0x36, 0x0C
HARD_MAX_A = 1.5


class HardwareFault(RuntimeError):
    """CAN/I2C/sensor problem: the trial is INVALID (not counted), not a controller failure."""


class InterlockTrip(RuntimeError):
    """safety stop caused by the run itself (base IMU tilt): the trial counts as a FAILURE, with the reason."""


class HwBackend:
    def __init__(self, cfg):
        self.cfg = cfg; self.realtime = True
        ph = cfg.get("pi_host_dir")
        if ph and os.path.isdir(ph):
            sys.path.insert(0, ph)
        try:
            import canguard, session          # team's checks (other CAN senders, bitrate, ERROR-ACTIVE, wrong-reply state)
            self.canguard, self.session = canguard, session
        except ImportError:
            self.canguard = self.session = None
        try:
            import baseimu                    # team's base IMU monitor (MPU6500/9250 at 0x68 on the same I2C bus)
            self.baseimu = baseimu
        except ImportError:
            self.baseimu = None
        self.imu = None
        self.req = 0x140 + cfg.get("motor_id", 1); self.rsp = 0x240 + cfg.get("motor_id", 1)
        self.Ts = 0.01; self.next_t = None; self.last_temp = None

    # ------------------------------------------------------------------ low level
    def open(self):
        import can
        from smbus2 import SMBus
        self.can = can
        self.bus = can.interface.Bus(channel=self.cfg.get("can_channel", "can0"), interface="socketcan")
        self.i2c = SMBus(self.cfg.get("i2c_bus", 1))
        if self.session is not None:
            try:
                self.session.preflight(self.bus, self.i2c, "rev22 campaign")
            except Exception as e:
                raise HardwareFault(f"preflight: {e}")

    def close(self):
        try:
            if self.session is not None:
                self.session.record_end_angle(self.bus)
        except Exception:
            pass
        for o in ("bus",):
            try: getattr(self, o).shutdown()
            except Exception: pass
        try: self.i2c.close()
        except Exception: pass

    def _send(self, data):
        if self.canguard is not None:
            self.canguard.fast_check()
        while True:
            old = self.bus.recv(timeout=0.0)
            if old is None:
                break
            if self.canguard is not None:
                self.canguard.foreign_frame(old)
        self.bus.send(self.can.Message(arbitration_id=self.req, data=bytes(data), is_extended_id=False))

    def _xfer(self, data, timeout=0.004):
        self._send(data)
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            m = self.bus.recv(timeout=max(0.0, end - time.monotonic()))
            if m is None:
                break
            if self.canguard is not None:
                self.canguard.foreign_frame(m)
            if m.arbitration_id == self.rsp:
                if m.data[0] == data[0]:
                    return bytes(m.data)
                self.stale = getattr(self, "stale", 0) + 1   # late echo of an earlier command (e.g. 0x77 before 0x9A): skip it, keep waiting
        return None

    def _pend_raw(self):
        try:
            hi, lo = self.i2c.read_i2c_block_data(AS5600, RAW_ANGLE, 2)
        except OSError as e:
            raise HardwareFault(f"AS5600 read: {e}")
        return ((hi & 0x0F) << 8) | lo

    def _a92(self):
        d = self._xfer(bytes([0x92, 0, 0, 0, 0, 0, 0, 0]))
        return None if d is None else int.from_bytes(d[4:8], "little", signed=True) * 0.01

    def _torque(self, cur):
        iq = int(round(max(-HARD_MAX_A, min(HARD_MAX_A, cur)) / 0.01)) & 0xFFFF
        d = self._xfer(bytes([0xA1, 0, 0, 0, iq & 0xFF, iq >> 8, 0, 0]))
        if d is None:
            return None
        return dict(temp=d[1], iq=int.from_bytes(d[2:4], "little", signed=True) * 0.01,
                    speed=math.radians(int.from_bytes(d[4:6], "little", signed=True)))

    # ------------------------------------------------------------------ interface used by campaign.py
    def zero_raw(self, a92):
        """team pendulum zero formula (session.zero_raw: C + A cos(a92 - phi), depends on the arm angle)."""
        if self.session is None:
            raise HardwareFault("session.py (pendulum zero formula) not found: set hardware.pi_host_dir")
        return self.session.zero_raw(a92)

    def arm_angle(self):
        a = self._a92()
        if a is None:
            raise HardwareFault("0x92 no reply")
        return a

    def temperature(self):
        d = self._xfer(bytes([0x9A, 0, 0, 0, 0, 0, 0, 0]), timeout=0.03)
        if d is not None:
            self.last_temp = d[1]
        return self.last_temp

    def idle(self, seconds):
        time.sleep(seconds)

    def rest_sample(self, seconds=0.5):
        v = []; end = time.monotonic() + seconds
        while time.monotonic() < end:
            v.append(self._pend_raw()); time.sleep(0.005)
        return v

    def begin(self):
        """release brake, first torque-0 exchange; returns the first raw sample. Starts the 100 Hz clock."""
        self._send(bytes([0x77, 0, 0, 0, 0, 0, 0, 0]))
        t0 = time.monotonic()
        while time.monotonic() - t0 < 3.0:
            d = self._xfer(bytes([0x9A, 0, 0, 0, 0, 0, 0, 0]), timeout=0.03)
            if d is not None and d[3] == 1:
                break
            time.sleep(0.05)
        else:
            raise HardwareFault("brake release not confirmed (0x9A DATA[3] != 1)")
        st = self._torque(0.0); a = self._a92()
        if st is None or a is None:
            raise HardwareFault("no reply at start")
        self.imu = None
        if self.baseimu is not None and self.cfg.get("imu_stop_deg", 2.0) is not None:
            try:                               # same as run_policy: baseline at start, warn and run without if absent
                self.imu = self.baseimu.BaseImu(self.i2c, stop_deg=self.cfg.get("imu_stop_deg", 2.0), dt=self.Ts)
                self.imu.baseline()
            except Exception as e:
                self.imu = None; print("base IMU monitor off:", e, flush=True)
        self.next_t = time.monotonic() + self.Ts; self.misses = 0; self.last_a92 = a
        return dict(a92=a, raw=self._pend_raw(), speed=st["speed"], temp=st["temp"], iq=st["iq"])

    def step(self, cur):
        """wait for the next 10 ms tick, send the current, read angle/pendulum. Returns raw sample (+timing)."""
        now = time.monotonic()
        late = now - self.next_t
        if late < 0:
            time.sleep(-late)
        t_start = time.monotonic()
        self.next_t += self.Ts
        if late > 3 * self.Ts:                       # schedule slipped badly: resync, count as overrun
            self.next_t = time.monotonic() + self.Ts
        st = self._torque(cur)
        a = self._a92()
        raw = self._pend_raw()
        ok = st is not None and a is not None
        if a is None:                          # 0x92 reply missed: hold the last good angle (as run_policy), counted as a miss
            a = self.last_a92
        else:
            self.last_a92 = a
        self.misses = 0 if ok else self.misses + 1
        if self.misses > self.cfg.get("miss_tolerance", 2):
            raise HardwareFault(f"motor reply missing {self.misses} cycles in a row")
        out = dict(a92=a, raw=raw, ok=ok, t_io=time.monotonic() - t_start, late=max(0.0, late))
        if st is not None:
            out.update(st); self.last_temp = st["temp"]
        if self.imu is not None:               # end of the cycle, like run_policy
            out["imu_dev"] = round(self.imu.update(), 3)
            if self.imu.tripped:
                raise InterlockTrip(f"base IMU: {self.imu.reason}")
        return out

    def stop(self):
        """same graceful stop as run_policy.graceful_stop."""
        if self.imu is not None:
            try: self.imu.close()
            except Exception: pass
            self.imu = None
        t0 = time.monotonic()
        try:
            while time.monotonic() - t0 < 1.0:
                st = self._torque(0.0)
                if st is not None and abs(math.degrees(st["speed"])) < 50:
                    break
                time.sleep(0.008)
        except Exception:
            pass
        for cmd in (0x81, 0x78):
            for _ in range(3):
                try: self._send(bytes([cmd, 0, 0, 0, 0, 0, 0, 0]))
                except Exception: pass
        try:
            time.sleep(0.02)
            d = self._xfer(bytes([0x9C, 0, 0, 0, 0, 0, 0, 0]), timeout=0.03)
            if d is not None and abs(int.from_bytes(d[4:6], "little", signed=True)) < 50:
                for _ in range(3):
                    self._send(bytes([0x80, 0, 0, 0, 0, 0, 0, 0]))
        except Exception:
            pass
