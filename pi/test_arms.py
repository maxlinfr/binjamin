"""Arm test + tuning. TAKE THE SERVO HORNS / ARMS OFF THE FIRST TIME.

    python pi/test_arms.py              each pose for 2 s, then a wave, then back to idle
    python pi/test_arms.py point_left   hold one pose (Ctrl+C to stop)
    python pi/test_arms.py --tune       type angles, the arm moves there: find ARM_LEFT / ARM_RIGHT numbers

Wrong arm moves -> swap PIN_ARM_LEFT / PIN_ARM_RIGHT in pi/config.py.
"""
import sys
import time

import config as C
from arms import Arms

HELP = """
Tuning: find each arm's 'down', 'out', 'up' and 'droop' angles, then put them in ARM_LEFT / ARM_RIGHT
in pi/config.py. Commands (press Enter after each):
  L 30        move the visitor's LEFT arm to 30 degrees    (any number from -90 to 90)
  R -45       move the visitor's RIGHT arm to -45
  L+ / L-     nudge the left arm 5 degrees  (R+ / R- for the right)
  pose happy  show a pose from the config  (idle, point_left, point_right, happy, sad)
  q           quit (arms go back to idle)
"""


def tune(a):
    print(HELP)
    left, right = C.POSES['idle']
    sl, sr = a.servos if a.servos else (None, None)

    def move():
        if sl:
            sl.angle = max(-90, min(90, left))
            sr.angle = max(-90, min(90, right))
            if C.SERVO_RELAX_S is not None:   # same as the real program: stop the pulses once they got there
                time.sleep(C.SERVO_RELAX_S)
                sl.detach()
                sr.detach()
        print(f'   now: L {left}   R {right}', flush=True)

    move()
    while True:
        try:
            cmd = input('> ').strip().lower().split()
        except EOFError:
            break
        if not cmd:
            continue
        try:
            if cmd[0] == 'q':
                break
            if cmd[0] == 'pose' and len(cmd) > 1:
                left, right = C.POSES[cmd[1]]
            elif cmd[0] in ('l+', 'l-'):
                left += 5 if cmd[0] == 'l+' else -5
            elif cmd[0] in ('r+', 'r-'):
                right += 5 if cmd[0] == 'r+' else -5
            elif cmd[0] == 'l':
                left = int(float(cmd[1]))
            elif cmd[0] == 'r':
                right = int(float(cmd[1]))
            else:
                print(HELP)
                continue
        except (IndexError, ValueError, KeyError):
            print('   ?? try:  L 30   R -45   L+   pose happy   q')
            continue
        left, right = max(-90, min(90, left)), max(-90, min(90, right))
        move()


def hold(a, name, secs=None):
    a.set(name)
    end = None if secs is None else time.monotonic() + secs
    while end is None or time.monotonic() < end:
        a.update(time.monotonic())
        time.sleep(0.02)


a = Arms()
try:
    if len(sys.argv) > 1 and sys.argv[1] == '--tune':
        tune(a)
    elif len(sys.argv) > 1:
        print(f'holding {sys.argv[1]} {C.POSES.get(sys.argv[1], "(wave)")}; Ctrl+C to stop')
        hold(a, sys.argv[1])
    else:
        for name in ['idle', 'point_left', 'idle', 'point_right', 'idle', 'happy', 'sad', 'idle']:
            print(f'{name:12} {C.POSES[name]}', flush=True)
            hold(a, name, 2)
        print('wave (not trash)')
        hold(a, 'wave', 3)
except KeyboardInterrupt:
    pass
finally:
    a.close()
    print('done (arms back to idle)')
