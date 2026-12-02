"""The two arm servos (gpiozero). Poses are in config.POSES as (left_arm, right_arm) degrees."""
import time

import config as C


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


class Arms:
    def __init__(self, mock=False):
        self.mock = mock
        self.servos = []
        if not mock:
            from gpiozero import AngularServo
            lo, hi = C.SERVO_PULSE
            factory = servo_factory()
            self.servos = [AngularServo(pin, min_angle=-90, max_angle=90, initial_angle=0,
                                        min_pulse_width=lo, max_pulse_width=hi, pin_factory=factory)
                           for pin in (C.PIN_ARM_LEFT, C.PIN_ARM_RIGHT)]
        self.pose = None
        self.moved_at = 0.0
        self.relaxed = False
        self.waving = False
        self.wave_flip = 0.0
        self.set('idle')

    def _apply(self, name, now):
        angles = C.POSES[name]
        for servo, a in zip(self.servos, angles):
            servo.angle = max(-90, min(90, a))
        self.moved_at, self.relaxed = now, False
        if self.mock:
            print(f'[arms] {name} {angles}', flush=True)

    def set(self, name, now=None):
        """name: a key of config.POSES, or 'wave' (the not-trash wave)."""
        now = time.monotonic() if now is None else now
        if name == 'wave':
            if not self.waving:
                self.waving, self.wave_flip, self.pose = True, now, 'wave_a'
                self._apply('wave_a', now)
            return
        self.waving = False
        if name != self.pose:
            self.pose = name
            self._apply(name, now)

    def update(self, now):
        if self.waving and now - self.wave_flip >= C.WAVE_MS / 1000:
            self.wave_flip = now
            self.pose = 'wave_b' if self.pose == 'wave_a' else 'wave_a'
            self._apply(self.pose, now)
        # stop the pulses once the arm got there: no buzzing/jitter while holding still
        if (C.SERVO_RELAX_S is not None and not self.waving and not self.relaxed
                and now - self.moved_at > C.SERVO_RELAX_S):
            for s in self.servos:
                s.detach()
            self.relaxed = True

    def close(self):
        self.set('idle')
        time.sleep(0.5)
        for s in self.servos:
            s.close()


def pose_for(brain):
    """Which arm pose goes with the brain's current state."""
    s, info = brain.state, brain.info
    if s in ('recycle', 'landfill', 'confused'):
        return 'point_' + info.get('target_side', 'left')
    if s == 'happy':
        return 'happy'
    if s == 'sad':
        return 'sad'
    if s == 'nottrash':
        return 'wave'
    return 'idle'
