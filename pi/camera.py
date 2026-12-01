"""Camera Module 3 via Picamera2 on the Pi, or the laptop's webcam (OpenCV) in --mock.

read() always returns an RGB numpy array (height, width, 3), or None.
"""
import numpy as np

import config as C


class Camera:
    def __init__(self, mock=False):
        self.mock = mock
        self.running = False
        self.cam = None

    def start(self):
        if self.running:
            return
        if self.mock:
            import cv2
            self.cam = cv2.VideoCapture(0)
            self.cam.set(cv2.CAP_PROP_FRAME_WIDTH, C.CAMERA_SIZE[0])
            self.cam.set(cv2.CAP_PROP_FRAME_HEIGHT, C.CAMERA_SIZE[1])
        else:
            from picamera2 import Picamera2
            from libcamera import Transform, controls
            if self.cam is None:
                self.cam = Picamera2()
                cfg = self.cam.create_video_configuration(
                    main={'size': C.CAMERA_SIZE, 'format': 'RGB888'},
                    transform=Transform(hflip=1, vflip=1) if C.CAMERA_ROTATE_180 else Transform(),
                    controls={'FrameRate': C.CAMERA_FPS})
                self.cam.configure(cfg)
            self.cam.start()
            if 'AfMode' in self.cam.camera_controls:  # Camera Module 3 has autofocus
                self.cam.set_controls({'AfMode': controls.AfModeEnum.Continuous})
        self.running = True

    def read(self):
        if not self.running:
            return None
        if self.mock:
            ok, bgr = self.cam.read()
            if not ok:
                return None
            if C.CAMERA_ROTATE_180:
                bgr = bgr[::-1, ::-1]
            return np.ascontiguousarray(bgr[..., ::-1])
        # Picamera2's 'RGB888' is stored as B, G, R per pixel: flip to real RGB (config.CAMERA_SWAP_RB)
        a = self.cam.capture_array('main')[..., :3]
        return np.ascontiguousarray(a[..., ::-1] if C.CAMERA_SWAP_RB else a)

    def stop(self):
        if not self.running:
            return
        if self.mock:
            self.cam.release()
            self.cam = None
        else:
            self.cam.stop()
        self.running = False

    def close(self):
        self.stop()
        if self.cam is not None and not self.mock:
            self.cam.close()
