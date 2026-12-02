"""The two arm servos (gpiozero). Poses are in config.POSES as (left_arm, right_arm) degrees.

A background thread sweeps each arm toward its target at SERVO_SPEED degrees/s (instead of snapping there),
which keeps the current spikes small, flips the not-trash wave, and lets go of the servos once they arrive.
"""
import threading
import time

import config as C

STEP_S = 0.02   # the sweep thread updates the servos 50x a second (= the servo pulse rate)


def servo_factory():
    """pigpio times the servo pulses in hardware (steady arms). None = gpiozero's default (software, can jitter)."""
    if C.SERVO_DRIVER != 'pigpio':
        return None
    try:
        from gpiozero.pins.pigpio import PiGPIOFactory
        f = PiGPIOFactory()
        print('[arms] using pigpio (hardware-timed pulses)', flush=True)
        return f
    except Exception as e:  # noqa: BLE001 - not installed, or pigpiod not running
        print(f'[arms] pigpio not available ({e.__class__.__name__}): software pulses, arms may jitter.\n'
              '       Fix: sudo apt install -y pigpio python3-pigpio && sudo systemctl enable --now pigpiod',
              flush=True)
        return None


def clamp(a):
    return max(-90.0, min(90.0, float(a)))


class Arms:
    def __init__(self, mock=False):
        self.mock = mock
        self.servos = []
        if not mock:
            from gpiozero import AngularServo
            lo, hi = C.SERVO_PULSE
            factory = servo_factory()
            # initial_angle=None: no pulses until the first pose (no jump to 0 at startup)
            self.servos = [AngularServo(pin, min_angle=-90, max_angle=90, initial_angle=None,
                                        min_pulse_width=lo, max_pulse_width=hi, pin_factory=factory)
                           for pin in (C.PIN_ARM_LEFT, C.PIN_ARM_RIGHT)]
        self.pose = None
        self.target = [None, None]   # where each arm is headed (degrees)
        self.current = [None, None]  # where we last told it to be; None = unknown (first move snaps)
        self.moved_at = 0.0
        self.relaxed = True
        self.waving = False
        self.wave_flip = 0.0
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self.set('idle')
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    # ---------- what the rest of the program calls ----------
    def set(self, name, now=None):
        """name: a key of config.POSES, or 'wave' (the not-trash wave)."""
        now = time.monotonic() if now is None else now
        with self._lock:
            if name == 'wave':
                if not self.waving:
                    self.waving, self.wave_flip, self.pose = True, now, 'wave_a'
                    self._aim(C.POSES['wave_a'], 'wave')
                return
            self.waving = False
            if name != self.pose:
                self.pose = name
                self._aim(C.POSES[name], name)

    def goto(self, left, right):
        """Aim both arms at raw angles (the tuning tool)."""
        with self._lock:
            self.waving, self.pose = False, None
            self._aim((left, right), None)

    def update(self, now):
        """Kept for the main loop; the sweep thread does the work."""

    def arrived(self):
        with self._lock:
            return self.current == self.target

    def close(self):
        self.set('idle')
        end = time.monotonic() + 3
        while not self.arrived() and time.monotonic() < end:
            time.sleep(STEP_S)
        time.sleep(0.2)
        self._stop.set()
        self._thread.join(timeout=1)
        for s in self.servos:
            s.close()

    # ---------- inside ----------
    def _aim(self, angles, name):
        self.target = [clamp(a) for a in angles]
        if self.mock and name:
            print(f'[arms] {name} {tuple(angles)}', flush=True)

    def _run(self):
        while not self._stop.is_set():
            now = time.monotonic()
            with self._lock:
                self._step(now)
            time.sleep(STEP_S)

    def _step(self, now):
        if self.waving and now - self.wave_flip >= C.WAVE_MS / 1000:
            self.wave_flip = now
            self.pose = 'wave_b' if self.pose == 'wave_a' else 'wave_a'
            self._aim(C.POSES[self.pose], None)
        max_step = C.SERVO_SPEED * STEP_S if C.SERVO_SPEED else 999.0
        for i in range(2):
            t, c = self.target[i], self.current[i]
            if t is None or c == t:
                continue
            # unknown start: go straight there. Otherwise a small step toward the target.
            c = t if c is None else (min(t, c + max_step) if t > c else max(t, c - max_step))
            self.current[i] = c
            if self.servos:
                self.servos[i].angle = c
            self.moved_at, self.relaxed = now, False
        # stop the pulses once both arms got there: no buzzing/jitter while holding still
        if (C.SERVO_RELAX_S is not None and not self.waving and not self.relaxed
                and self.current == self.target and now - self.moved_at > C.SERVO_RELAX_S):
            for s in self.servos:
                s.detach()
            self.relaxed = True


def pose_for(brain):
    """Which arm pose goes with the brain's current state."""
    s, info = brain.state, brain.info
    if s in ('recycle', 'landfill', 'confused', 'setup_done'):
        return 'point_' + info.get('target_side', 'left')
    if s == 'setup' and info.get('side'):
        return 'point_' + info['side']    # "this side?" while you wave
    if s == 'happy':
        return 'happy'
    if s == 'sad':
        return 'sad'
    if s == 'nottrash':
        return 'wave'
    return 'idle'
