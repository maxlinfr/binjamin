"""Screen test: color bars + a corner marker (check orientation/colors), then every message screen.

    python pi/test_display.py           on the Pi (the real screen)
    python pi/test_display.py --mock    on a laptop (window)

What to look for (fix in pi/config.py):
  - "TOP LEFT" not in the top-left corner / upside down -> DISPLAY_ROTATION = 270 (or 90)
  - bars not red, green, blue left to right           -> DISPLAY_BGR = True
  - looks like a photo negative                        -> DISPLAY_INVERT = False
  - black screen: SPI on? (ls /dev/spidev*), wiring, backlight pin
"""
import argparse
import time

from PIL import Image, ImageDraw

import config as C
import display

ap = argparse.ArgumentParser()
ap.add_argument('--mock', action='store_true')
args = ap.parse_args()
dev = display.Window() if args.mock else display.ST7789()
W, H = C.DISPLAY_SIZE
cv2 = None
if args.mock:
    import cv2


def show(img, secs):
    dev.show(img)
    end = time.time() + secs
    while time.time() < end:
        if cv2:
            cv2.waitKey(50)
        else:
            time.sleep(0.05)


img = Image.new('RGB', (W, H), (0, 0, 0))
d = ImageDraw.Draw(img)
for i, c in enumerate([(255, 0, 0), (0, 255, 0), (0, 0, 255)]):
    d.rectangle((i * W // 3, H // 3, (i + 1) * W // 3, H), fill=c)
d.text((6, 6), 'TOP LEFT', fill=(255, 255, 255), font=display.font(display.FONT_SMALL, 30))
d.text((W - 150, 6), 'red green blue', fill=(255, 255, 0), font=display.font(display.FONT_SMALL, 22))
print('color bars: red, green, blue (left to right), "TOP LEFT" in the top-left corner')
show(img, 5)

screens = display.Screens()
cases = [('loading', {}), ('idle', {}), ('noticed', {}), ('examining', {}),
         ('recycle', {'item': 'plastic bottle', 'target_side': 'left'}),
         ('landfill', {'item': 'coffee cup', 'target_side': 'right'}),
         ('confused', {'guess': 'mystery blob', 'target_side': 'right'}),
         ('happy', {'item': 'plastic bottle'}), ('sad', {}), ('nottrash', {'item': 'phone'})]
for state, info in cases:
    print('screen:', state)
    t0 = time.time()
    end = t0 + 2
    while time.time() < end:  # animate the "hmmm..." dots
        dev.show(screens.render(state, info, t=time.time() - t0))
        if cv2:
            cv2.waitKey(100)
        else:
            time.sleep(0.1)
t = time.perf_counter()
for _ in range(10):
    dev.show(screens.render('examining', {}, t=0))
print(f'redraw: {(time.perf_counter() - t) * 100:.0f} ms per full screen')
dev.close()
print('done')
