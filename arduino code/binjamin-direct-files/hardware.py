import time
from gpiozero import AngularServo, DistanceSensor
from gpiozero.pins.lgpio import LGPIOFactory

PINS = (12, 13, 18, 19) # visitor-left arm, right arm, left brow, right brow
POSES = {'idle': (0,0,0,0), 'left': (-60,0,0,0), 'right': (0,60,0,0), 'sad': (0,0,-30,30), 'happy': (0,0,15,-15)}
WAKE_DISTANCE = .85
SLEEP_DISTANCE = 1.10
SLEEP_DELAY = 8

class Hardware:
    def __init__(self, mock=False):
        self.mock = mock
        self.active = False
        self.last_near = 0
        self.pose = None
        self.factory = LGPIOFactory() if not mock else None
        self.servos = [AngularServo(p, min_angle=-90, max_angle=90, initial_angle=0, min_pulse_width=.001, max_pulse_width=.002, pin_factory=self.factory) for p in PINS] if not mock else []
        self.sensor = DistanceSensor(trigger=23, echo=24, max_distance=2, queue_len=5, partial=True, pin_factory=self.factory) if not mock else None
        self.apply('idle')
    def apply(self, name):
        if name == self.pose: return
        for servo, angle in zip(self.servos, POSES[name]): servo.angle = angle
        self.pose = name
        print('Servo pose:', name, flush=True)
    def presence(self):
        now = time.monotonic()
        distance = 0 if self.mock else self.sensor.distance
        if distance < (SLEEP_DISTANCE if self.active else WAKE_DISTANCE):
            self.last_near = now
            self.active = True
        elif now - self.last_near >= SLEEP_DELAY:
            self.active = False
            self.apply('idle')
        return self.active
    def state(self, state, side):
        pose = 'idle'
        if self.active:
            if state in ('recycle','landfill','confused') and side in ('left','right'): pose = side
            elif state in ('sad','happy'): pose = state
        self.apply(pose)
    def close(self):
        self.apply('idle')
        time.sleep(.3)
        for servo in self.servos: servo.close()
        if self.sensor: self.sensor.close()
        if self.factory: self.factory.close()
