import argparse
import io
import threading
import time
from pathlib import Path
from flask import Flask, jsonify, request, Response, send_from_directory
from hardware import Hardware

ROOT = Path(__file__).resolve().parent
app = Flask(__name__, static_folder=None)
lock = threading.Lock()
stop = threading.Event()
frame = None
active = False
session = 0
last_command = 0
error = None
hw = None

@app.after_request
def no_cache(response):
    if request.path.startswith('/api/'): response.headers['Cache-Control'] = 'no-store'
    return response

@app.get('/')
def index(): return send_from_directory(ROOT, 'index.html')

@app.get('/<path:name>')
def assets(name):
    if name.split('/')[0] not in {'js','css','art','hamster images','models','vendor','manifest.webmanifest','sw.js','bench.html'}: return Response(status=404)
    return send_from_directory(ROOT, name)

@app.get('/api/presence')
def presence():
    with lock: return jsonify(active=active, session=session, error=error)

@app.get('/api/frame')
def get_frame():
    with lock: data = frame if active else None
    return Response(data, mimetype='image/jpeg') if data else Response(status=503)

@app.post('/api/state')
def state():
    global last_command
    data = request.get_json(silent=True) or {}
    with lock:
        if active and data.get('session') == session:
            hw.state(data.get('state'), data.get('targetSide'))
            last_command = time.monotonic()
    return jsonify(ok=True)

def worker(mock):
    global active, session, frame, error, last_command
    cam = None
    started = False
    try:
        if not mock:
            from picamera2 import Picamera2
            from libcamera import controls
            cam = Picamera2()
            cam.configure(cam.create_video_configuration(main={'size':(640,480),'format':'RGB888'}, controls={'FrameRate':15}))
        else:
            from PIL import Image
            buf = io.BytesIO(); Image.new('RGB',(640,480)).save(buf,'JPEG'); blank=buf.getvalue()
        while not stop.is_set():
            with lock:
                near = hw.presence()
                if near != active:
                    active = near; session += 1; frame = None
                    last_command = time.monotonic()
                    print('Awake' if active else 'Standby', flush=True)
                if time.monotonic() - last_command > 3: hw.apply('idle')
            if near:
                if cam and not started:
                    cam.start(); started = True
                    if 'AfMode' in cam.camera_controls: cam.set_controls({'AfMode': controls.AfModeEnum.Continuous})
                if cam:
                    buf = io.BytesIO(); cam.capture_file(buf, format='jpeg'); data = buf.getvalue()
                else: data = blank
                with lock: frame = data
                stop.wait(.04)
            else:
                if started: cam.stop(); started = False
                stop.wait(.1)
    except Exception as exc:
        with lock:
            error = str(exc); active = False; frame = None; hw.apply('idle')
        print('Hardware error:', exc, flush=True)
    finally:
        if cam:
            if started: cam.stop()
            cam.close()

if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--mock', action='store_true'); args = parser.parse_args()
    hw = Hardware(args.mock)
    thread = threading.Thread(target=worker, args=(args.mock,), daemon=True); thread.start()
    try: app.run(host='127.0.0.1', port=8000, threaded=True, use_reloader=False)
    finally:
        stop.set(); thread.join(); hw.close()
