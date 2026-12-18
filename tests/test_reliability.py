"""Stress test: hundreds of noisy, realistic swipes per direction, plus the move sequences people make.

If a change to gestures.py drops recognition or lets accidents through, this fails. Don't loosen the
thresholds here to make a change pass: fix the change."""

import random

from swipe_switcher.config import Config
from swipe_switcher.gestures import OPEN, SwipeDetector

FPS = 30
DIRS = {"right": (1, 0), "left": (-1, 0), "down": (0, 1), "up": (0, -1)}


def swipe(d, t, dx, dy, secs, hold, open_drop, rnd):
    n, out = max(3, int(secs * FPS)), []
    x0, y0 = 0.5 - dx / 2, 0.5 - dy / 2
    for _ in range(int(hold * FPS)):
        r = d.update(t, x0, y0, OPEN, True, 1.6)
        out += [r] if r else []
        t += 1 / FPS
    side = rnd.choice((-1, 1))
    for i in range(n):
        f = i / (n - 1)
        x = x0 + dx * f + rnd.gauss(0, 0.006) + (0.06 * f * f * side if dy else 0)  # arm arcs
        y = y0 + dy * f + rnd.gauss(0, 0.006) + (0.05 * f * f if dx else 0)
        r = d.update(t, x, y, OPEN, True, 1.6 * (1 - open_drop * f))
        out += [r] if r else []
        t += 1 / FPS
    return out, t


def rest(d, t, secs=0.3):
    """The hand holds still where it stopped."""
    out, (_, x, y) = [], d.prev
    for k in range(int(secs * FPS)):
        r = d.update(t + k / FPS, x, y, OPEN, True, 1.6)
        out += [r] if r else []
    return out


def test_every_direction_is_recognised_reliably():
    rnd = random.Random(1)
    for name, (sx, sy) in DIRS.items():
        ok = 0
        for _ in range(200):
            dist, secs = rnd.uniform(0.25, 0.38), rnd.uniform(0.2, 0.45)
            drop = rnd.uniform(0, 0.4) if name == "up" else rnd.uniform(0, 0.15)  # palm tilts when lifting
            d = SwipeDetector(Config())
            out, t = swipe(d, 0.0, sx * dist, sy * dist, secs, 0.4, drop, rnd)
            out += rest(d, t)  # the hand stops after the swipe (0.6.5: swipes are decided once the stroke is over)
            ok += out == [name]
        assert ok >= 196, f"{name}: only {ok}/200 recognised"


def seq(steps):
    rnd, d, t, res = random.Random(2), SwipeDetector(Config()), 0.0, []
    for name, hold in steps:
        sx, sy = DIRS[name]
        out, t = swipe(d, t, sx * 0.3, sy * 0.3, 0.3, hold, 0.0, rnd)
        res += out
    return res + rest(d, t)


def test_real_sequences():
    assert seq([("down", 0.4), ("up", 0.6)]) == ["down", "up"]        # minimise, pause, restore
    assert seq([("down", 0.4), ("up", 0.0)]) == ["down"]              # hand going straight back: nothing
    assert "down" not in seq([("right", 0.4), ("left", 0.5), ("right", 0.5)])  # back and forth: never minimise
    assert "up" not in seq([("right", 0.4), ("left", 0.5), ("right", 0.5)])
