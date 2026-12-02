"""The 320x240 screen: draws Binjamin's messages (Pillow) and sends them to the ST7789 over SPI.

Backends: ST7789 (the real screen), Window (--mock: a window on the laptop), or Null (no screen).
"""
import random
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import config as C
import messages as M

W, H = C.DISPLAY_SIZE
FONT_BIG = C.FONTS / 'PermanentMarker-Regular.ttf'   # RECYCLE / LANDFILL / W
FONT_HAND = C.FONTS / 'CaveatBrush-Regular.ttf'      # "show me some trash", "hmmm"
FONT_SMALL = C.FONTS / 'GochiHand-Regular.ttf'       # the line underneath
_font_cache = {}


def font(path, size):
    key = (str(path), size)
    if key not in _font_cache:
        try:
            _font_cache[key] = ImageFont.truetype(str(path), size)
        except OSError:
            _font_cache[key] = ImageFont.load_default()
    return _font_cache[key]


def fit(draw, text, path, max_w, max_h, start):
    """Biggest font size (<= start) at which text fits in max_w x max_h."""
    size = start
    while size > 12:
        f = font(path, size)
        l, t, r, b = draw.textbbox((0, 0), text, font=f)
        if r - l <= max_w and b - t <= max_h:
            return f
        size -= 2
    return font(path, 12)


def wrap(draw, text, f, max_w, max_lines=2):
    words, lines, cur = text.split(), [], ''
    for w in words:
        test = f'{cur} {w}'.strip()
        if draw.textlength(test, font=f) <= max_w or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines[:max_lines]


def arrow(draw, x, y, size, direction, color):
    """Chunky arrow centered on (x, y) pointing 'left' or 'right'."""
    s = size / 2
    pts = [(-s, -s * 0.28), (s * 0.1, -s * 0.28), (s * 0.1, -s * 0.75), (s, 0), (s * 0.1, s * 0.75), (s * 0.1, s * 0.28), (-s, s * 0.28)]
    if direction == 'left':
        pts = [(-px, py) for px, py in pts]
    draw.polygon([(x + px, y + py) for px, py in pts], fill=color)


class Screens:
    """Turns (state, info, line) into a picture. Picks a random sub-line once per state change."""

    def __init__(self):
        self.key = None
        self.sub = ''

    def render(self, state, info, line=None, t=0.0):
        img = Image.new('RGB', (W, H), (0, 0, 0))
        if state == 'standby':
            return img
        d = ImageDraw.Draw(img)
        if state == 'setup':
            self._setup(d, info)
            self.key = None
            return img
        key = (state, line, info.get('item'), info.get('target_side'))
        if key != self.key:  # new screen: pick a new sub-line
            self.key = key
            pool = M.LINES.get(line or state, [''])
            self.sub = random.choice(pool).replace('{item}', info.get('item') or info.get('guess') or 'that')
        head = M.HEADLINES.get(state, '')
        if line == 'nudge':
            head = 'hold it up!'
        if state == 'examining':
            head += '.' * (1 + int(t / 0.35) % 3)       # animated dots
        color = M.COLORS.get(state, M.DEFAULT_COLOR)
        side = info.get('target_side') if state in ('recycle', 'landfill', 'confused', 'setup_done') else None

        # headline: big, centered in the top ~60%, arrow beside it when pointing at a bin
        big = state in ('recycle', 'landfill', 'confused', 'happy', 'sad', 'nottrash', 'setup_done')
        path = FONT_BIG if big else FONT_HAND
        arrow_w = 70 if side else 0
        max_w = W - 40 - arrow_w - (10 if side else 0)
        start = 150 if state in ('happy',) else 110 if state == 'sad' else 64
        f = fit(d, head, path, max_w, int(H * 0.5), start)
        l, tp, r, b = d.textbbox((0, 0), head, font=f)
        tw, th = r - l, b - tp
        total = tw + (arrow_w + 10 if side else 0)
        x0 = (W - total) / 2
        y_mid = H * 0.38
        tx = x0 + (arrow_w + 10 if side == 'left' else 0)
        d.text((tx - l, y_mid - th / 2 - tp), head, font=f, fill=color)
        if side:
            ax = x0 + arrow_w / 2 if side == 'left' else x0 + tw + 10 + arrow_w / 2
            arrow(d, ax, y_mid, arrow_w, side, color)

        # sub-line: smaller, up to 2 lines, bottom part
        if self.sub:
            fs = font(FONT_SMALL, 30)
            rows = wrap(d, self.sub, fs, W - 24)
            if len(rows) > 1 or d.textlength(rows[0], font=fs) > W - 24:
                fs = font(FONT_SMALL, 26)
                rows = wrap(d, self.sub, fs, W - 24)
            y = H * 0.72 - (len(rows) - 1) * 15
            for row in rows:
                d.text((W / 2, y), row, font=fs, fill=M.SUB_COLOR, anchor='mm')
                y += 30
        return img

    def _setup(self, d, info):
        """ "where's recycling?" + an arrow on the side the hand is on + a progress bar."""
        side, prog = info.get('side'), info.get('progress', 0.0)
        green = M.COLORS['setup_done']
        head = M.HEADLINES['setup']
        f = fit(d, head, FONT_HAND, W - 30, 70, 56)
        d.text((W / 2, H * 0.2), head, font=f, fill=M.DEFAULT_COLOR, anchor='mm')
        sub = M.SETUP_SUB_SEEN.replace('{item}', side) if side else M.SETUP_SUB
        fs = fit(d, sub, FONT_SMALL, W - 24, 40, 30)
        d.text((W / 2, H * 0.45), sub, font=fs, fill=M.SUB_COLOR, anchor='mm')
        if side:
            arrow(d, 60 if side == 'left' else W - 60, H * 0.68, 80, side, green)
            x0, x1, y0, y1 = 20, W - 20, H - 30, H - 14
            d.rectangle((x0, y0, x1, y1), outline=M.SUB_COLOR, width=2)
            if prog > 0:
                d.rectangle((x0 + 3, y0 + 3, x0 + 3 + (x1 - x0 - 6) * prog, y1 - 3), fill=green)


class ST7789:
    """Adafruit 2.0" 320x240 ST7789 over SPI (spidev + gpiozero for DC / RST / backlight)."""

    def __init__(self):
        import spidev
        from gpiozero import DigitalOutputDevice
        self.spi = spidev.SpiDev()
        self.spi.open(*C.DISPLAY_SPI)
        self.spi.max_speed_hz = C.DISPLAY_SPI_HZ
        self.spi.mode = 0
        self.dc = DigitalOutputDevice(C.PIN_DISPLAY_DC)
        self.rst = DigitalOutputDevice(C.PIN_DISPLAY_RST, initial_value=True)
        self.bl = DigitalOutputDevice(C.PIN_DISPLAY_BL, initial_value=False) if C.PIN_DISPLAY_BL is not None else None
        self.rst.off(); time.sleep(0.05); self.rst.on(); time.sleep(0.15)
        madctl = {90: 0x60, 270: 0xA0}.get(C.DISPLAY_ROTATION, 0x60) | (0x08 if C.DISPLAY_BGR else 0)
        self._cmd(0x01); time.sleep(0.15)            # software reset
        self._cmd(0x11); time.sleep(0.5)             # wake from sleep
        self._cmd(0x3A, 0x55); time.sleep(0.01)      # 16-bit color
        self._cmd(0x36, madctl)                      # orientation (landscape)
        self._cmd(0x21 if C.DISPLAY_INVERT else 0x20)
        self._cmd(0x13); time.sleep(0.01)            # normal mode
        self._cmd(0x29); time.sleep(0.1)             # display on
        self.on()

    def _cmd(self, c, *data):
        self.dc.off()
        self.spi.writebytes([c])
        if data:
            self.dc.on()
            self.spi.writebytes(list(data))

    def show(self, img):
        a = np.asarray(img.convert('RGB'), dtype=np.uint16)
        px = ((a[..., 0] & 0xF8) << 8) | ((a[..., 1] & 0xFC) << 3) | (a[..., 2] >> 3)
        data = px.astype('>u2').tobytes()
        self._cmd(0x2A, 0, 0, (W - 1) >> 8, (W - 1) & 0xFF)   # columns 0..319
        self._cmd(0x2B, 0, 0, (H - 1) >> 8, (H - 1) & 0xFF)   # rows 0..239
        self._cmd(0x2C)
        self.dc.on()
        if hasattr(self.spi, 'writebytes2'):
            self.spi.writebytes2(data)
        else:  # old spidev: 4 KB at a time
            for i in range(0, len(data), 4096):
                self.spi.writebytes(list(data[i:i + 4096]))

    def on(self):
        if self.bl:
            self.bl.on()

    def off(self):
        self.show(Image.new('RGB', (W, H)))
        if self.bl:
            self.bl.off()

    def close(self):
        try:
            self.off()
        finally:
            self.spi.close()


class Window:
    """--mock: show the screen in a window on the laptop (2x size)."""

    def __init__(self):
        import cv2
        self.cv2 = cv2

    def show(self, img):
        bgr = np.asarray(img.convert('RGB'))[..., ::-1]
        self.cv2.imshow('binjamin screen', self.cv2.resize(bgr, (W * 2, H * 2), interpolation=self.cv2.INTER_NEAREST))

    def on(self):
        pass

    def off(self):
        self.show(Image.new('RGB', (W, H)))

    def close(self):
        pass


class Null:
    def show(self, img): pass
    def on(self): pass
    def off(self): pass
    def close(self): pass


class Display:
    """Redraws only when the picture would change (state change, or the examining dots)."""

    def __init__(self, mock=False):
        self.dev = Window() if mock else ST7789()
        self.screens = Screens()
        self.last = None

    def update(self, brain, now):
        anim = int(now / 0.35) if brain.state == 'examining' else 0
        key = (brain.version, anim)
        if key == self.last:
            return
        self.last = key
        self.dev.show(self.screens.render(brain.state, brain.info, brain.line, now))

    def show_state(self, state, info=None, line=None, now=0.0):
        self.dev.show(self.screens.render(state, info or {}, line, now))
        self.last = None

    def sleep(self):
        self.dev.off()
        self.last = None

    def wake(self):
        self.dev.on()

    def close(self):
        self.dev.close()
