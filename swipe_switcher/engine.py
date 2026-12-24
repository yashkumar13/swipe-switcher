"""The gesture engine: camera -> hand model -> gesture -> action. Used by the app and the terminal mode."""

import threading
import time

import cv2

from . import keys
from .actions import Actions
from .camera import Camera
from .gestures import FIST, POINT_UP, LOVE_YOU, OPEN, THUMBS_DOWN, THUMBS_UP, TWO, GestureDetector, openness, palm_center
from .tracker import HandTracker

POSE_TEXT = {OPEN: "open hand", TWO: "V sign", THUMBS_UP: "thumbs up", LOVE_YOU: "I love you sign", THUMBS_DOWN: "thumbs down", FIST: "fist", POINT_UP: "pointing up"}
COLORS = {OPEN: (0, 220, 0), TWO: (255, 170, 0)}
GREY, YELLOW = (150, 150, 150), (0, 230, 255)


class EngineError(Exception):
    """Something the user has to fix (camera busy, key permission...)."""


def draw(frame, lm, pose, detector, label, fps, reason="", raw=""):
    h, w = frame.shape[:2]
    if lm:
        for p in lm:
            cv2.circle(frame, (int(p.x * w), int(p.y * h)), 3, GREY, -1)
    for _, x, y, p, *_ in detector.history:
        cv2.circle(frame, (int(x * w), int(y * h)), 6, COLORS.get(p, GREY), -1)
    text = POSE_TEXT.get(pose, "other hand shape" if lm else "no hand")
    cv2.putText(frame, f"{text}   {fps:.0f} fps", (10, h - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    if raw:  # what the hand model itself saw: tells a missed sign from a rejected one
        cv2.putText(frame, f"model: {raw}", (10, h - 40), cv2.FONT_HERSHEY_SIMPLEX, 0.5, GREY, 1)
    if label:
        cv2.putText(frame, label, (20, 55), cv2.FONT_HERSHEY_SIMPLEX, 1.1, YELLOW, 3)
    elif reason:
        cv2.putText(frame, reason, (20, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (80, 80, 255), 2)


class Engine:
    """run(stop) blocks until stop is set. Events go to on_event(kind, data):
       "status" text · "gesture" (gesture, action) · "reason" text · "frame" BGR image (only if want_frames())
    """

    def __init__(self, cfg, dry_run=False, on_event=None, want_frames=None, log=print):
        self.cfg = cfg
        self.dry_run = dry_run
        self.on_event = on_event or (lambda kind, data: None)
        self.want_frames = want_frames or (lambda: False)
        self.log = log

    def run(self, stop: threading.Event):
        cfg = self.cfg
        kind = keys.session_kind()
        try:
            backend = None if self.dry_run else keys.Keys(keys.get_backend())
        except SystemExit as e:  # key permission missing (Wayland /dev/uinput)
            raise EngineError(str(e)) from None
        actions = Actions(cfg, backend, kind, log=self.log)
        from . import __version__
        self.log(f"started {__version__} on {kind}; {actions.describe()}")
        cam = tracker = None
        try:
            for problem in actions.check():
                self.log(f"!! config: {problem}")
            self.on_event("status", "Loading hand model…")
            tracker = HandTracker()
            try:
                cam = Camera(cfg.camera, cfg.frame_width, cfg.frame_height, cfg.fps)
            except RuntimeError:
                raise EngineError(f"Can't open camera {cfg.camera}. Close other apps using it, "
                                  "or pick another camera in Settings.") from None
            detector = GestureDetector(cfg)
            self.on_event("status", "Running")
            self._loop(stop, cam, tracker, detector, actions)
        finally:
            actions.close()  # never leave Alt stuck down
            if cam:
                cam.close()
            if tracker:
                tracker.close()

    def _loop(self, stop, cam, tracker, detector, actions):
        cfg = self.cfg
        seq, last_hand, fps, label, label_until = 0, time.monotonic(), 0.0, "", 0.0
        prev, last_reason = time.monotonic(), ""
        while not stop.is_set():
            got = cam.read(seq, timeout=0.5)
            if got is None:
                actions.tick()
                continue
            seq, t, frame = got
            frame = cv2.flip(frame, 1)  # mirror, so "right" is your right

            # the model works on a small copy: much faster, same accuracy at arm's length
            h, w = frame.shape[:2]
            small = cv2.resize(frame, (cfg.process_width, int(h * cfg.process_width / w)),
                               interpolation=cv2.INTER_AREA) if w > cfg.process_width else frame
            lm, pose, sure = tracker.find(cv2.cvtColor(small, cv2.COLOR_BGR2RGB), t * 1000,
                                          cfg.min_hand_size, cfg.min_gesture_score,
                                          getattr(cfg, "palm_only", True))
            if lm:
                last_hand = t
                gesture = detector.update(t, *palm_center(lm), pose, sure, openness(lm))
            else:
                gesture = detector.update(t)

            # a hold sign the model saw but didn't trust says why (e.g. "thumbs up not clear (55% sure)")
            reason = detector.reason or (getattr(tracker, "why", "") if lm and not gesture else "")
            if reason and reason != last_reason:
                self.on_event("reason", reason)
                self.log(f"didn't count: {reason}")
            last_reason = reason
            if gesture:
                try:
                    action = actions.handle(gesture)
                except Exception as e:  # one failed action must not stop the engine
                    self.log(f"!! action: {type(e).__name__}: {e}")
                    action = "failed"
                self.on_event("gesture", (gesture, action))
                if getattr(actions, "note", ""):
                    self.on_event("reason", "!" + actions.note)
                label, label_until = f"{gesture.replace('_', ' ')}: {action}".upper(), t + 0.8
            actions.tick()

            now = time.monotonic()
            if self.want_frames():
                fps = fps * 0.9 + 0.1 / max(now - prev, 1e-3)
                prev = now
                try:
                    draw(frame, lm, pose, detector, label if now < label_until else "", fps, reason,
                         getattr(tracker, "raw", ""))
                except Exception as e:  # a preview glitch must never stop the gestures
                    self.log(f"!! preview: {type(e).__name__}: {e}")
                self.on_event("frame", frame)
            elif now - last_hand > cfg.idle_after and not actions.alt_held:
                stop.wait(1 / cfg.idle_fps)  # nobody around: save CPU
