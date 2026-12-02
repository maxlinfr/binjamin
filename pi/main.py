"""Binjamin on a Raspberry Pi: camera + models + arms + distance sensor + screen, in one program.

    python pi/main.py            the real thing (on the Pi)
    python pi/main.py --debug    + print what he's thinking
    python pi/main.py --mock     on a laptop: webcam, screen in a window, arms printed, always "someone there"

--mock keys (click the screen window first): P = someone there / nobody, F = flip recycle side,
1-9 = show a state, A = back to automatic, Q = quit.
"""
import argparse
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

os.environ.setdefault('GLOG_minloglevel', '2')       # quiet MediaPipe's C++ logging
os.environ.setdefault('TF_CPP_MIN_LOG_LEVEL', '2')

try:
    import mediapipe  # noqa: F401
    import onnxruntime  # noqa: F401
except ImportError as e:
    sys.exit(f'{e}.\nThis terminal isn\'t using Binjamin\'s Python. Run:  source ~/binjamin-venv/bin/activate\n'
             f'(or, to fix it for good:  echo \'source ~/binjamin-venv/bin/activate\' >> ~/.bashrc)')

import config as C  # noqa: E402
from arms import Arms, pose_for  # noqa: E402
from brain import STATES, Brain, other_side  # noqa: E402
from camera import Camera  # noqa: E402
from display import Display  # noqa: E402
from sensor import Presence  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description='Binjamin (Raspberry Pi)')
    ap.add_argument('--mock', action='store_true', help='laptop: webcam, screen window, no GPIO')
    ap.add_argument('--debug', action='store_true', help='print state changes, hand checks, trash model guesses')
    args = ap.parse_args()
    log = (lambda *a: print(time.strftime('%H:%M:%S'), *a, flush=True))

    display = Display(mock=args.mock)
    display.show_state('loading')
    arms = Arms(mock=args.mock)
    presence = Presence(mock=args.mock)
    camera = Camera(mock=args.mock)

    log('loading models...')
    t0 = time.monotonic()
    from trash import TrashModel
    from vision import Vision
    vision = Vision()
    trash = TrashModel()
    log(f'models ready ({time.monotonic() - t0:.1f}s)')

    pool = ThreadPoolExecutor(max_workers=1)   # the trash model runs here so hand tracking keeps going
    current = {'rgb': None, 'box': None}

    def sample(rgb, box, n):
        crop = vision.crop_held(rgb, box, n)
        return trash.classify(crop)

    def classify(n):
        if current['rgb'] is None:
            return None
        if n == 0:
            vision.forget_object()
        return pool.submit(sample, current['rgb'], current['box'], n)

    brain = Brain(classify)
    awake, auto = False, True

    # Watchdog: if the loop stops (a camera that drops out makes capture wait forever), exit with an
    # error so systemd's Restart=always starts a fresh Binjamin, which reconnects the camera.
    progress = {'t': time.monotonic()}

    def watchdog():
        while True:
            time.sleep(2)
            stuck = time.monotonic() - progress['t']
            if stuck > C.WATCHDOG_S:
                log(f'WATCHDOG: no progress for {stuck:.0f}s (camera stopped sending frames?). '
                    'Exiting so the service restarts me. Check the camera ribbon cable.')
                os._exit(1)
    threading.Thread(target=watchdog, daemon=True).start()
    seen_version, last_debug = -1, 0.0
    fps_n, fps_t, fps = 0, time.monotonic(), 0.0
    cv2 = None
    if args.mock:
        import cv2  # noqa: F811

    try:
        while True:
            now = time.monotonic()
            progress['t'] = now
            present = presence.update(now)

            if not present and auto:
                if awake:
                    awake = False
                    camera.stop()
                    brain.standby(now)
                    arms.set('idle', now)
                    display.sleep()
                    log('standby (nobody near)')
                arms.update(now)
                if cv2 and handle_key(cv2.waitKey(100), brain, presence, now) == 'quit':
                    break
                if not cv2:
                    time.sleep(0.1)
                continue

            if not awake:
                awake = True
                display.wake()
                camera.start()
                brain.go('idle', {}, now)
                log(f'awake (someone at {presence.distance:.2f} m)')

            rgb = camera.read()
            if rgb is None:
                time.sleep(0.01)
                continue
            raw = vision.detect_hand(rgb, now)
            hand = None
            if raw:
                x = 1 - raw['cx'] if C.MIRROR else raw['cx']   # user's view: their left is the camera's right
                hand = {'x': x, 'y': raw['cy'], 'size': raw['size']}
            current['rgb'], current['box'] = rgb, raw['box'] if raw else None
            if auto:
                brain.tick(now, hand, present)

            if brain.version != seen_version:
                seen_version = brain.version
                log(f'-> {brain.state}' + (f" ({brain.line})" if brain.line else '') + describe(brain))
            display.update(brain, now)
            arms.set(pose_for(brain), now)
            arms.update(now)

            fps_n += 1
            if now - fps_t >= 1:
                fps, fps_n, fps_t = fps_n / (now - fps_t), 0, now
            if args.debug and now - last_debug > 1:
                last_debug = now
                q = brain.quality
                hand_s = (f"hand size {q['size']:.2f}{'' if q['big'] else '!'} moved {q['range']:.2f}{'' if q['still'] else '!'}"
                          f"{'' if q['in_zone'] else ' edge!'} held {brain.held:.1f}s") if q.get('size') is not None else 'hand -'
                log(f'[{brain.state}] {fps:.0f} fps | dist {presence.distance:.2f} m | {hand_s} | '
                    f'hand {vision.hand_ms:.0f} ms, objects {vision.det_ms:.0f} ms, trash {trash.ms:.0f} ms'
                    + (f" | crop: {crop_desc(vision.crop_info)} | votes {brain.ballot.frames}: "
                       + ', '.join(f"{r['item']} {r['p']:.2f}" for r in brain.ballot.top(3))
                       if brain.state == 'examining' else ''))
            if cv2:
                preview(cv2, rgb, raw, vision, brain)
                k = handle_key(cv2.waitKey(1), brain, presence, now)
                if k == 'quit':
                    break
                if k == 'manual':
                    auto = False
                elif k == 'auto':
                    auto = True
                    brain.go('idle', {}, now)
    except KeyboardInterrupt:
        pass
    finally:
        log('shutting down')
        pool.shutdown(wait=False, cancel_futures=True)
        for close in (arms.close, camera.close, presence.close, display.close):
            try:
                close()
            except Exception as e:  # noqa: BLE001
                print('close failed:', e, file=sys.stderr)


def crop_desc(ci):
    if ci['source'] == 'hand':
        return 'around the hand (no object found)'
    return f"on {ci['label']} {ci['conf']:.2f}" + (' (remembered)' if 'remembered' in ci['source'] else '')


def describe(brain):
    i = brain.info
    if brain.state in ('recycle', 'landfill', 'confused', 'nottrash'):
        d = brain.last_decision or {}
        top = ', '.join(f"{r['item']} {r['p']:.2f}" for r in d.get('top', []))
        return f" {i.get('item') or i.get('guess') or ''} | conf {d.get('conf', 0):.2f}, {d.get('frames', 0)} votes | saw: {top}"
    if brain.state in ('happy', 'sad'):
        return f" (item went {i.get('went_side')}, should be {i.get('target_side')})"
    return ''


def handle_key(k, brain, presence, now):
    """--mock keyboard."""
    if k < 0:
        return None
    ch = chr(k & 0xFF).lower()
    if ch == 'q' or k == 27:
        return 'quit'
    if ch == 'p':
        presence.forced = not presence.forced
        print('[mock] someone there' if presence.forced else '[mock] nobody there', flush=True)
    elif ch == 'f':
        C.RECYCLE_SIDE = other_side(C.RECYCLE_SIDE)
        print(f'[mock] recycling is now on the {C.RECYCLE_SIDE}', flush=True)
    elif ch == 'a':
        return 'auto'
    elif ch.isdigit() and ch != '0' and int(ch) <= len(STATES):
        brain.force(STATES[int(ch) - 1], now)
        return 'manual'
    return None


def preview(cv2, rgb, raw, vision, brain):
    """--mock: camera view (mirrored, like a selfie) with the hand box, the object box and the midline."""
    img = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    h, w = img.shape[:2]
    if raw:
        x0, y0, x1, y1 = raw['box']
        ok = brain.quality.get('ok')
        cv2.rectangle(img, (int(x0 * w), int(y0 * h)), (int(x1 * w), int(y1 * h)), (90, 255, 60) if ok else (140, 90, 255), 2)
    ci = vision.crop_info
    if ci.get('box') and brain.state == 'examining':
        x0, y0, x1, y1 = ci['box']
        cv2.rectangle(img, (int(x0 * w), int(y0 * h)), (int(x1 * w), int(y1 * h)), (30, 160, 255), 3)
        cv2.putText(img, ci['label'], (int(x0 * w) + 4, int(y1 * h) - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (30, 160, 255), 2)
    if C.MIRROR:
        img = cv2.flip(img, 1)
    mx = int(C.MIDLINE * w)
    cv2.line(img, (mx, 0), (mx, h), (60, 210, 255), 1)
    cv2.putText(img, f'RECYCLE {C.RECYCLE_SIDE.upper()}', (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 200, 60), 2)
    cv2.imshow('binjamin camera', img)


if __name__ == '__main__':
    main()
