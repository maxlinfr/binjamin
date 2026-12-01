"""Distance sensor test: prints the distance ~5x a second and whether he'd be awake. Ctrl+C to stop.

    python pi/test_sensor.py

Always 2.00 m / never changes -> US-100 jumper still ON (take it off), or Trig/Echo swapped/miswired.
Stand within WAKE_DISTANCE (config.py) -> AWAKE. Walk away -> standby after SLEEP_DELAY seconds.
"""
import time

import config as C
from sensor import Presence

p = Presence()
print(f'wake < {C.WAKE_DISTANCE} m, sleep > {C.SLEEP_DISTANCE} m for {C.SLEEP_DELAY} s')
try:
    while True:
        now = time.monotonic()
        awake = p.update(now)
        d = p.distance
        bar = '#' * int(min(d, 2) * 20)
        print(f'{d:5.2f} m  {"AWAKE  " if awake else "standby"}  {bar}', flush=True)
        time.sleep(0.2)
except KeyboardInterrupt:
    pass
finally:
    p.close()
