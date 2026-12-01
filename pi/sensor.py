"""US-100 distance sensor in trigger/echo mode (jumper OFF): is anyone standing at the bin?

Two distances so he doesn't flicker at the edge: wakes under WAKE_DISTANCE, sleeps once nobody has
been under SLEEP_DISTANCE for SLEEP_DELAY seconds. (Logic from the colleague's hardware.py.)
"""
import config as C


class Presence:
    def __init__(self, mock=False):
        self.mock = mock
        self.sensor = None
        if not mock:
            from gpiozero import DistanceSensor
            self.sensor = DistanceSensor(echo=C.PIN_ECHO, trigger=C.PIN_TRIG, max_distance=2,
                                         queue_len=5, partial=True)
        self.active = False
        self.last_near = -1e9
        self.forced = True if mock else None   # --mock: someone is "there" until you press P

    @property
    def distance(self):
        """Meters (2.0 = nothing in range)."""
        if self.mock:
            return 0.5 if self.forced else 2.0
        return self.sensor.distance * 1.0

    def update(self, now):
        d = self.distance
        if d < (C.SLEEP_DISTANCE if self.active else C.WAKE_DISTANCE):
            self.last_near = now
            self.active = True
        elif now - self.last_near >= C.SLEEP_DELAY:
            self.active = False
        return self.active

    def close(self):
        if self.sensor:
            self.sensor.close()
