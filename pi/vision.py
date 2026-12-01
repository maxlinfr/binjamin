"""Hand tracking + "find the item in the hand" + the crop the trash model sees (= js/vision.js).

All boxes are in RAW camera coords, 0-1 (not mirrored). config.MIRROR is applied in the brain.
"""
import time

import numpy as np
from PIL import Image

import config as C


def _clamp(v, a, b):
    return max(a, min(b, v))


class Vision:
    def __init__(self):
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision
        self.mp = mp
        self.hands = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(C.HAND_MODEL)),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=1,
            min_hand_detection_confidence=C.HAND_MIN_CONFIDENCE,
            min_hand_presence_confidence=max(0.5, C.HAND_MIN_CONFIDENCE - 0.1),
            min_tracking_confidence=0.5,
        ))
        self.detector = None
        if C.OBJECT_ENABLED:
            self.detector = vision.ObjectDetector.create_from_options(vision.ObjectDetectorOptions(
                base_options=BaseOptions(model_asset_path=str(C.OBJECT_MODEL)),
                running_mode=vision.RunningMode.IMAGE,
                max_results=8,
                score_threshold=C.OBJECT_MIN_SCORE,
                category_denylist=C.OBJECT_IGNORE,
            ))
        self.last_ts = -1
        self.last_obj = None        # last object found, stored relative to the hand so it moves with it
        self.crop_info = {'source': 'hand', 'label': '', 'conf': 0.0, 'box': None}
        self.det_ms = 0.0
        self.hand_ms = 0.0

    def _image(self, rgb):
        return self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))

    # -> None | {'box': (x0, y0, x1, y1), 'cx', 'cy', 'size'}   (raw camera 0-1)
    def detect_hand(self, rgb, now):
        t0 = time.perf_counter()
        ts = max(int(now * 1000), self.last_ts + 1)
        self.last_ts = ts
        res = self.hands.detect_for_video(self._image(rgb), ts)
        self.hand_ms = (time.perf_counter() - t0) * 1000
        if not res.hand_landmarks:
            return None
        lm = res.hand_landmarks[0]
        xs = [p.x for p in lm]
        ys = [p.y for p in lm]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        return {'box': (x0, y0, x1, y1), 'cx': (x0 + x1) / 2, 'cy': (y0 + y1) / 2, 'size': max(x1 - x0, y1 - y0)}

    def find_held_object(self, rgb, hbox):
        """The hand is the waypoint: search a window around it for an object the fingers are touching."""
        if not self.detector or not hbox:
            return None
        t0 = time.perf_counter()
        vh, vw = rgb.shape[:2]
        short = min(vw, vh)
        hx0, hy0, hx1, hy1 = hbox[0] * vw, hbox[1] * vh, hbox[2] * vw, hbox[3] * vh
        hw, hh = hx1 - hx0, hy1 - hy0
        size = _clamp(max(hw, hh) * C.OBJECT_SEARCH_SCALE, short * 0.4, short)
        sx = _clamp((hx0 + hx1) / 2 - size / 2, 0, vw - size)
        sy = _clamp((hy0 + hy1) / 2 - size / 2, 0, vh - size)
        win = Image.fromarray(rgb).crop((int(sx), int(sy), int(sx + size), int(sy + size))).resize((320, 320), Image.BILINEAR)
        k = size / 320
        p = 0.15  # landmarks hug the skin; the held thing pokes out a bit
        H = (hx0 - hw * p, hy0 - hh * p, hx1 + hw * p, hy1 + hh * p)
        h_area = (H[2] - H[0]) * (H[3] - H[1])
        best = None
        for d in self.detector.detect(self._image(np.asarray(win))).detections:
            if not d.categories or not d.bounding_box:
                continue
            c, bb = d.categories[0], d.bounding_box
            b = (sx + bb.origin_x * k, sy + bb.origin_y * k, sx + (bb.origin_x + bb.width) * k, sy + (bb.origin_y + bb.height) * k)
            area = (b[2] - b[0]) * (b[3] - b[1])
            if area > h_area * C.OBJECT_MAX_VS_HAND or area < h_area * C.OBJECT_MIN_VS_HAND:
                continue
            ix = max(0, min(b[2], H[2]) - max(b[0], H[0]))
            iy = max(0, min(b[3], H[3]) - max(b[1], H[1]))
            touch = ix * iy / max(1e-6, min(area, h_area))
            if touch < C.OBJECT_MIN_TOUCH:
                continue
            score = c.score * (0.5 + touch)
            if not best or score > best['score']:
                best = {'score': score, 'label': c.category_name, 'conf': c.score,
                        'box': (b[0] / vw, b[1] / vh, b[2] / vw, b[3] / vh)}
        self.det_ms = (time.perf_counter() - t0) * 1000
        return best

    def forget_object(self):
        self.last_obj = None

    def crop_held(self, rgb, hbox, n=0, now=None):
        """Square 256x256 RGB crop of the thing being held: the object if found, else around the hand.
        n = sample number; sizes alternate so the votes see a tight and a loose view."""
        now = time.monotonic() if now is None else now
        vh, vw = rgb.shape[:2]
        short = min(vw, vh)
        cx, cy, size = vw / 2, vh / 2, short * 0.8
        self.crop_info = {'source': 'hand', 'label': '', 'conf': 0.0, 'box': None}
        if hbox:
            hcx, hcy = (hbox[0] + hbox[2]) / 2 * vw, (hbox[1] + hbox[3]) / 2 * vh
            hs = max((hbox[2] - hbox[0]) * vw, (hbox[3] - hbox[1]) * vh)
            obj = self.find_held_object(rgb, hbox)
            ob = None
            if obj:
                ob = (obj['box'][0] * vw, obj['box'][1] * vh, obj['box'][2] * vw, obj['box'][3] * vh)
                self.last_obj = {'label': obj['label'], 'conf': obj['conf'], 'at': now,
                                 'rel': (((ob[0] + ob[2]) / 2 - hcx) / hs, ((ob[1] + ob[3]) / 2 - hcy) / hs,
                                         (ob[2] - ob[0]) / hs, (ob[3] - ob[1]) / hs)}
            elif self.last_obj and now - self.last_obj['at'] < C.OBJECT_HOLD_S:
                dx, dy, w, h = self.last_obj['rel']   # detector blinked: reuse the last box, moved with the hand
                ocx, ocy = hcx + dx * hs, hcy + dy * hs
                ob = (ocx - w * hs / 2, ocy - h * hs / 2, ocx + w * hs / 2, ocy + h * hs / 2)
                obj = {'label': self.last_obj['label'], 'conf': self.last_obj['conf'], 'remembered': True}
            if ob:
                pads = C.OBJECT_CROP_PADS
                cx, cy = (ob[0] + ob[2]) / 2, (ob[1] + ob[3]) / 2
                size = _clamp(max(ob[2] - ob[0], ob[3] - ob[1]) * pads[n % len(pads)], short * 0.2, short)
                self.crop_info = {'source': 'object (remembered)' if obj.get('remembered') else 'object',
                                  'label': obj['label'], 'conf': obj['conf'],
                                  'box': (ob[0] / vw, ob[1] / vh, ob[2] / vw, ob[3] / vh)}
            else:
                scales = C.HAND_CROP_SCALES
                cx, cy = hcx, hcy
                size = _clamp(hs * scales[n % len(scales)], short * 0.3, short)
        sx = _clamp(cx - size / 2, 0, vw - size)
        sy = _clamp(cy - size / 2, 0, vh - size)
        crop = Image.fromarray(rgb).crop((int(sx), int(sy), int(sx + size), int(sy + size)))
        return np.asarray(crop.resize((256, 256), Image.BILINEAR))
