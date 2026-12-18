import sys
import types

import numpy as np

if "swipe_switcher.tracker" not in sys.modules:  # CI has no mediapipe: the preview doesn't need it
    try:
        import mediapipe  # noqa: F401
    except ImportError:
        sys.modules["swipe_switcher.tracker"] = types.SimpleNamespace(HandTracker=None)

from swipe_switcher.config import Config
from swipe_switcher.engine import draw
from swipe_switcher.gestures import OPEN, GestureDetector


def test_preview_draws_with_hand_history():
    """0.5.4-0.5.5 crashed here: history rows grew to 6 values, the preview unpacked 4."""
    d = GestureDetector(Config())
    for i in range(6):
        d.update(i * 0.03, 0.3 + i * 0.02, 0.5, OPEN, True, 1.5)
    assert d.history and len(d.history[0]) > 4
    frame = np.zeros((240, 320, 3), np.uint8)
    draw(frame, None, OPEN, d, "", 30.0, "test")
    assert frame.any()


def test_preview_shows_what_the_model_saw():
    d = GestureDetector(Config())
    frame = np.zeros((240, 320, 3), np.uint8)
    draw(frame, None, OPEN, d, "", 30.0, "thumbs up not clear (55% sure)", "Closed_Fist 81%")
    assert frame[180:205].any()  # the model line above the bottom text


def test_log_file(tmp_path):
    from swipe_switcher.config import FileLog
    log = FileLog(str(tmp_path / "x" / "swipe-switcher.log"), limit=200)
    log("   starting", "/usr/bin/code")
    text = (tmp_path / "x" / "swipe-switcher.log").read_text()
    assert text.endswith("starting /usr/bin/code\n")
    for _ in range(20):
        log("a line that fills the file up")
    assert (tmp_path / "x" / "swipe-switcher.log").stat().st_size < 400  # started fresh, didn't grow forever
