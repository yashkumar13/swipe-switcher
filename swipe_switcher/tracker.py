"""Hand tracking + hand-shape recognition with MediaPipe Gesture Recognizer.

It gives 21 hand points plus a trained hand-shape label (Open_Palm, Victory, Thumb_Up, ILoveYou...),
which is far more reliable than judging finger positions by hand. The model (~8 MB) is downloaded
once, then everything runs offline.
"""

import os
import urllib.request

os.environ.setdefault("GLOG_minloglevel", "2")       # quiet MediaPipe start-up logs
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision

from .config import config_path
from .gestures import OTHER, back_of_hand, hand_pose, hand_size, pose_problem, resolve_pose

MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/gesture_recognizer/"
             "gesture_recognizer/float16/1/gesture_recognizer.task")
MODEL_FILE = "gesture_recognizer.task"


def model_path():
    path = os.path.join(os.path.dirname(config_path()), MODEL_FILE)
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        print("Downloading the hand model (first run only)...")
        tmp = path + ".part"
        urllib.request.urlretrieve(MODEL_URL, tmp)
        os.replace(tmp, path)
    return path


class HandTracker:
    def __init__(self):
        self.recognizer = vision.GestureRecognizer.create_from_options(vision.GestureRecognizerOptions(
            base_options=BaseOptions(model_asset_path=model_path()),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=2,  # so we can pick the nearest hand when someone walks past
            min_hand_detection_confidence=0.5,
            min_hand_presence_confidence=0.3,
            min_tracking_confidence=0.3,  # keep following the hand through fast, blurry moves
        ))
        self.last_ms = -1
        self.raw = self.why = ""

    def find(self, rgb, t_ms, min_size=0.0, min_score=0.5, palm_only=True):
        """The biggest (nearest) hand: (landmarks, pose, sure) or (None, None, False).

        sure = the trained model recognised the shape (not just the finger-position fallback).
        """
        t_ms = max(int(t_ms), self.last_ms + 1)  # timestamps must keep increasing
        self.last_ms = t_ms
        res = self.recognizer.recognize_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), t_ms)
        best = None
        for i, lm in enumerate(res.hand_landmarks):
            size = hand_size(lm)
            if size >= min_size and (best is None or size > best[0]):
                best = (size, i, lm)
        self.raw = self.why = ""
        if best is None:
            return None, None, False
        _, i, lm = best
        label, score = None, 0.0
        if i < len(res.gestures) and res.gestures[i]:
            label, score = res.gestures[i][0].category_name, res.gestures[i][0].score
        pose, sure = resolve_pose(label, score, hand_pose(lm), min_score, lm)
        self.raw = f"{label} {score:.0%}" if label else ""  # what the model saw, for the preview
        self.why = "" if sure else pose_problem(label, score, lm, min_score)
        handed, hscore = None, 0.0
        if i < len(getattr(res, "handedness", [])) and res.handedness[i]:
            handed, hscore = res.handedness[i][0].category_name, res.handedness[i][0].score
        if palm_only and back_of_hand(lm, pose, handed, hscore):
            pose, sure = OTHER, False
            self.why = "back of the hand: turn your palm to the camera"
        return lm, pose, sure

    def close(self):
        self.recognizer.close()
