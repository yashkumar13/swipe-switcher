"""Webcam reader on its own thread: the main loop always gets the newest frame, never a stale backlog."""

import sys
import threading
import time

import cv2


def _open(index, width, height, fps):
    api = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_V4L2 if sys.platform.startswith("linux") else cv2.CAP_ANY
    cap = cv2.VideoCapture(index, api)
    if not cap.isOpened():
        cap = cv2.VideoCapture(index)
    if not cap.isOpened():
        return None
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))  # most webcams only hit 30 fps in MJPG
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    cap.set(cv2.CAP_PROP_FPS, fps)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # don't queue old frames
    return cap


class Camera:
    def __init__(self, index=0, width=640, height=480, fps=30):
        self.args = (index, width, height, fps)
        self.cap = _open(*self.args)
        if self.cap is None:
            raise RuntimeError(f"Can't open camera {index}")
        self.frame, self.t, self.seq = None, 0.0, 0
        self.cond = threading.Condition()
        self.running = True
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        fails = 0
        while self.running:
            ok, frame = self.cap.read()
            if not ok:
                fails += 1
                if fails > 30:  # unplugged or taken by another app: try to reopen
                    self.cap.release()
                    time.sleep(2)
                    self.cap = _open(*self.args) or self.cap
                    fails = 0
                time.sleep(0.03)
                continue
            fails = 0
            with self.cond:
                self.frame, self.t, self.seq = frame, time.monotonic(), self.seq + 1
                self.cond.notify()

    def read(self, last_seq, timeout=1.0):
        """Wait for a frame newer than last_seq. Returns (seq, capture_time, frame) or None."""
        with self.cond:
            if not self.cond.wait_for(lambda: self.seq != last_seq, timeout):
                return None
            return self.seq, self.t, self.frame

    def close(self):
        self.running = False
        self.thread.join(timeout=1)
        self.cap.release()
