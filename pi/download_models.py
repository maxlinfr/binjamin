"""Download the model files the Pi version needs into models/ (once; ~60 MB). Safe to re-run.

    python pi/download_models.py
"""
import sys
import urllib.request

import config as C

FILES = {
    C.HAND_MODEL: 'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task',
    C.OBJECT_MODEL: 'https://storage.googleapis.com/mediapipe-models/object_detector/efficientdet_lite0/int8/1/efficientdet_lite0.tflite',
    # MobileCLIP-S0 image half, full precision. (Don't swap in the int8/"quantized" file: it's broken for this model.)
    C.TRASH_MODEL: 'https://huggingface.co/Xenova/mobileclip_s0/resolve/main/onnx/vision_model.onnx',
}


def main():
    C.MODELS.mkdir(exist_ok=True)
    for path, url in FILES.items():
        if path.exists() and path.stat().st_size > 0:
            print(f'have  {path.name}')
            continue
        print(f'get   {path.name} ...', end='', flush=True)
        tmp = path.with_suffix(path.suffix + '.part')
        req = urllib.request.Request(url, headers={'User-Agent': 'binjamin-setup'})
        with urllib.request.urlopen(req, timeout=60) as r, open(tmp, 'wb') as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
        tmp.replace(path)
        print(f' {path.stat().st_size / 1e6:.1f} MB')
    if not C.TRASH_EMBEDDINGS.exists():
        sys.exit(f'missing {C.TRASH_EMBEDDINGS} (it is in the repo: did the clone finish?)')
    print('models ready.')


if __name__ == '__main__':
    main()
