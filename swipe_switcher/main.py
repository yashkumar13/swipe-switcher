"""Terminal mode: python -m swipe_switcher --cli [--show] [--debug] [--dry-run]

Default mapping (change it in the app or the config, "gestures"):
  open hand swipe  ->  right: next window   left: previous window   down: minimise all   up: bring all back
  V sign swipe     ->  right: next tab      left: previous tab
  hold thumbs up   ->  VS Code              hold "I love you" sign (thumb + index + pinky) -> Chrome
"""

import argparse
import threading

import cv2

from . import config, keys
from .engine import Engine, EngineError


def main(argv=None):
    ap = argparse.ArgumentParser(description="Control windows with hand gestures at the webcam (terminal mode).")
    ap.add_argument("--cli", action="store_true", help="terminal mode (default when other flags are given)")
    ap.add_argument("--show", action="store_true", help="show the camera preview (to test and tune)")
    ap.add_argument("--camera", type=int, help="camera number (default from config, usually 0)")
    ap.add_argument("--any-hand", action="store_true", help="count swipes made with any hand shape")
    ap.add_argument("--dry-run", action="store_true", help="detect gestures but don't press any keys")
    ap.add_argument("--debug", action="store_true", help="print why a movement didn't count as a swipe")
    args = ap.parse_args(argv)

    cfg = config.load()
    if args.camera is not None:
        cfg.camera = args.camera
    if args.any_hand:
        cfg.require_open_palm = False

    print(f"Config:  {config.config_path()}")
    print(f"Desktop: {keys.session_kind()}")
    print("Gestures:")
    for g, a in cfg.gestures.items():
        print(f"  {g:<10} -> {a}")
    print("Ctrl+C to stop.")

    stop = threading.Event()

    def on_event(kind, data):
        if kind == "status":
            print(data)
        elif kind == "reason" and args.debug:
            print("  ignored:", data)
        elif kind == "frame":
            cv2.imshow("Swipe Switcher - q to quit", data)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                stop.set()

    try:
        Engine(cfg, args.dry_run, on_event, want_frames=lambda: args.show).run(stop)
    except EngineError as e:
        raise SystemExit(str(e))
    except KeyboardInterrupt:
        pass
    finally:
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
