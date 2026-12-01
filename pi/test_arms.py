"""Arm test: steps through every pose in config.POSES. TAKE THE SERVO HORNS / ARMS OFF THE FIRST TIME.

    python pi/test_arms.py              each pose for 2 s, then back to idle
    python pi/test_arms.py point_left   hold one pose (Ctrl+C to stop), to tune its angles

Wrong arm moves -> swap PIN_ARM_LEFT / PIN_ARM_RIGHT. Moves the wrong way -> flip that angle's sign.
"""
import sys
import time

import config as C
from arms import Arms

a = Arms()
try:
    if len(sys.argv) > 1:
        name = sys.argv[1]
        print(f'holding {name} {C.POSES.get(name, "(wave)")}; Ctrl+C to stop')
        a.set(name)
        while True:
            a.update(time.monotonic())
            time.sleep(0.02)
    for name in ['idle', 'point_left', 'idle', 'point_right', 'idle', 'happy', 'sad', 'idle']:
        print(f'{name:12} {C.POSES[name]}', flush=True)
        a.set(name)
        end = time.monotonic() + 2
        while time.monotonic() < end:
            a.update(time.monotonic())
            time.sleep(0.02)
    print('wave (not trash)')
    a.set('wave')
    end = time.monotonic() + 3
    while time.monotonic() < end:
        a.update(time.monotonic())
        time.sleep(0.02)
except KeyboardInterrupt:
    pass
finally:
    a.close()
    print('done (arms back to idle)')
