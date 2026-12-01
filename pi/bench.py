"""Speed test: how long each model takes on this machine. No camera needed.

    python pi/bench.py                    timing only
    python pi/bench.py photo1.jpg ...     also show what the trash model says about each photo (center crop)

Rough guide for a Pi 4: trash model under ~600 ms/crop is fine with EXAMINE_S = 3 (needs MIN_VOTES = 2).
Slower? raise EXAMINE_S in pi/config.py.
"""
import os
import sys
import time

os.environ.setdefault('GLOG_minloglevel', '2')

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import config as C  # noqa: E402


def timed(fn, n=10):
    fn()  # warm-up
    t = time.perf_counter()
    for _ in range(n):
        fn()
    return (time.perf_counter() - t) / n * 1000


rng = np.random.default_rng(0)
frame = rng.integers(0, 255, (C.CAMERA_SIZE[1], C.CAMERA_SIZE[0], 3), dtype=np.uint8)
crop = rng.integers(0, 255, (256, 256, 3), dtype=np.uint8)

t0 = time.perf_counter()
from trash import Ballot, TrashModel  # noqa: E402
from vision import Vision  # noqa: E402
v = Vision()
m = TrashModel()
print(f'models load: {time.perf_counter() - t0:.1f} s')
ts = [0]


def hand():
    ts[0] += 0.05
    v.detect_hand(frame, ts[0])


print(f'hand tracker:  {timed(hand):6.0f} ms/frame')
det = timed(lambda: v.find_held_object(frame, (0.4, 0.4, 0.6, 0.65))) if C.OBJECT_ENABLED else 0.0
print(f'object finder: {det:6.0f} ms/sample')
ms = timed(lambda: m.classify(crop))
print(f'trash model:   {ms:6.0f} ms/crop  ({C.TRASH_THREADS} threads)')
votes = C.EXAMINE_S * 1000 / (ms + det + 30)   # one vote = find the item + crop + trash model
print(f'-> about {votes:.0f} votes in the {C.EXAMINE_S:.0f} s "hmmm" (need {C.MIN_VOTES})')

for path in sys.argv[1:]:
    im = Image.open(path).convert('RGB')
    s = min(im.size)
    im = im.crop(((im.width - s) // 2, (im.height - s) // 2, (im.width + s) // 2, (im.height + s) // 2)).resize((256, 256))
    b = Ballot()
    b.add(m.classify(np.asarray(im)))
    d = b.decide()
    print(f"{os.path.basename(path):28} -> {d['bin']:9} {d['item'] or '(' + str(d.get('guess')) + '?)'}  |  "
          + ', '.join(f"{r['item']} {r['p']:.2f}" for r in b.top(3)))
