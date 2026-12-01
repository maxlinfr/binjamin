"""Camera + hand test: saves camera_test.jpg (check the colors!) and prints whether it sees a hand.

    python pi/test_camera.py          on the Pi (Camera Module 3)
    python pi/test_camera.py --mock   on a laptop (webcam)

camera_test.jpg: a red thing looks blue -> flip CAMERA_SWAP_RB. Upside down -> CAMERA_ROTATE_180 = True.
Hold a hand up ~50 cm away: it should say "hand: yes" with size above HAND_MIN_SIZE.
"""
import argparse
import os
import time

os.environ.setdefault('GLOG_minloglevel', '2')

from PIL import Image  # noqa: E402

import config as C  # noqa: E402
from camera import Camera  # noqa: E402
from vision import Vision  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('--mock', action='store_true')
ap.add_argument('--seconds', type=float, default=15)
args = ap.parse_args()

cam = Camera(mock=args.mock)
cam.start()
time.sleep(1)  # let exposure settle
rgb = cam.read()
if rgb is None:
    raise SystemExit('no camera frame. Pi: rpicam-hello --list-cameras. Laptop: is the webcam free?')
out = C.ROOT / 'camera_test.jpg'
Image.fromarray(rgb).save(out)
print(f'saved {out} ({rgb.shape[1]}x{rgb.shape[0]}): open it and check the colors')

v = Vision()
n, t0, last = 0, time.monotonic(), 0
try:
    while time.monotonic() - t0 < args.seconds:
        rgb = cam.read()
        if rgb is None:
            continue
        h = v.detect_hand(rgb, time.monotonic())
        n += 1
        if time.monotonic() - last > 0.5:
            last = time.monotonic()
            fps = n / (time.monotonic() - t0)
            hand = f"yes, size {h['size']:.2f} ({'big enough' if h['size'] >= C.HAND_MIN_SIZE else 'too small/far'})" if h else 'no'
            print(f'{fps:4.1f} fps  hand tracker {v.hand_ms:4.0f} ms  hand: {hand}', flush=True)
except KeyboardInterrupt:
    pass
finally:
    cam.close()
