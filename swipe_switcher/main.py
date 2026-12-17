"""Swipe Switcher: control windows with hand gestures at the webcam.

Default mapping (change it in the config, "gestures"):
  open hand swipe  ->  right: next window   left: previous window   down: minimise all   up: bring all back
  V sign swipe     ->  right: next tab      left: previous tab
  hold thumbs up   ->  VS Code              hold "I love you" sign (thumb + index + pinky) -> Chrome
"""

import argparse
import time

import cv2

from . import config, keys
from .actions import Actions
from .camera import Camera
from .gestures import LOVE_YOU, OPEN, THUMBS_UP, TWO, GestureDetector, palm_center
from .tracker import HandTracker

COLORS = {OPEN: (0, 220, 0), TWO: (255, 170, 0)}
POSE_TEXT = {OPEN: "open hand", TWO: "V sign", THUMBS_UP: "thumbs up", LOVE_YOU: "I love you sign"}
GREY, YELLOW = (150, 150, 150), (0, 230, 255)


def draw(frame, lm, pose, detector, label, fps, reason=""):
    h, w = frame.shape[:2]
    if lm:
        for p in lm:
            cv2.circle(frame, (int(p.x * w), int(p.y * h)), 3, GREY, -1)
    for _, x, y, p in detector.history:
        cv2.circle(frame, (int(x * w), int(y * h)), 6, COLORS.get(p, GREY), -1)
    text = POSE_TEXT.get(pose, "other hand shape" if lm else "no hand")
    cv2.putText(frame, f"{text}   {fps:.0f} fps", (10, h - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    if label:
        cv2.putText(frame, label, (20, 55), cv2.FONT_HERSHEY_SIMPLEX, 1.3, YELLOW, 3)
    elif reason:
        cv2.putText(frame, reason, (20, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (80, 80, 255), 2)


def main():
    ap = argparse.ArgumentParser(description="Control windows by swiping your hand at the webcam.")
    ap.add_argument("--show", action="store_true", help="show the camera preview (to test and tune)")
    ap.add_argument("--camera", type=int, help="camera number (default from config, usually 0)")
    ap.add_argument("--any-hand", action="store_true", help="count swipes made with any hand shape")
    ap.add_argument("--dry-run", action="store_true", help="detect gestures but don't press any keys")
    ap.add_argument("--debug", action="store_true", help="print why a movement didn't count as a swipe")
    args = ap.parse_args()

    cfg = config.load()
    if args.camera is not None:
        cfg.camera = args.camera
    if args.any_hand:
        cfg.require_open_palm = False

    kind = keys.session_kind()
    actions = Actions(cfg, None if args.dry_run else keys.Keys(keys.get_backend()), kind)
    print(f"Config:  {config.config_path()}")
    print(f"Desktop: {kind} ({actions.describe()})")
    for problem in actions.check():
        print("!! config:", problem)

    tracker = HandTracker()
    try:
        cam = Camera(cfg.camera, cfg.frame_width, cfg.frame_height, cfg.fps)
    except RuntimeError:
        raise SystemExit(f"Can't open camera {cfg.camera}. Close other apps using it, or try --camera 1")
    detector = GestureDetector(cfg)

    print("Running. Gestures:")
    for g, a in cfg.gestures.items():
        print(f"  {g:<10} -> {a}")
    print("Ctrl+C to stop.")
    seq, last_hand, fps, label, label_until = 0, time.monotonic(), 0.0, "", 0.0
    prev, last_reason = time.monotonic(), ""
    try:
        while True:
            got = cam.read(seq)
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
                                          cfg.min_hand_size, cfg.min_gesture_score)
            if lm:
                last_hand = t
                gesture = detector.update(t, *palm_center(lm), pose, sure)
            else:
                gesture = detector.update(t)

            if args.debug and detector.reason and detector.reason != last_reason:
                print("  ignored:", detector.reason)
            last_reason = detector.reason
            if gesture:
                action = actions.handle(gesture)
                label, label_until = f"{gesture.replace('_', ' ')}: {action}".upper(), t + 0.8
            actions.tick()

            now = time.monotonic()
            if args.show:
                fps = fps * 0.9 + 0.1 / max(now - prev, 1e-3)
                prev = now
                draw(frame, lm, pose, detector, label if now < label_until else "", fps,
                     detector.reason if args.debug else "")
                cv2.imshow("Swipe Switcher - q to quit", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
            elif now - last_hand > cfg.idle_after and not actions.alt_held:
                time.sleep(1 / cfg.idle_fps)  # nobody around: save CPU
    except KeyboardInterrupt:
        pass
    finally:
        actions.close()  # never leave Alt stuck down
        cam.close()
        cv2.destroyAllWindows()
        tracker.close()


if __name__ == "__main__":
    main()
