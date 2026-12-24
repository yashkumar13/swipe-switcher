"""Simulated hand paths through the swipe detector: no camera needed.  Run: python -m pytest tests"""

from swipe_switcher.config import Config
from swipe_switcher.gestures import (DOWN, LEFT, OPEN, OTHER, LOVE_YOU, RIGHT, TAB_LEFT, TAB_RIGHT, THUMBS_UP, TWO, UP,
                                     SwipeDetector, hand_pose, resolve_pose)

FPS = 30


def run(path, pose=OPEN, cfg=None, hold=0.3, start=0.0):
    """path: list of (x, y) points, one per frame, after holding the first point for `hold` seconds."""
    d = SwipeDetector(cfg or Config())
    return feed(d, path, pose, hold, start), d


def feed(d, path, pose=OPEN, hold=0.3, start=0.0, tail=None):
    """tail: the hand rests this long after the path, as a real hand does. Since 0.6.5 a swipe is decided
    once its stroke is over (owner's request: a wind-up the other way used to fire), so a simulated swipe
    needs a few frames after it. Default 0.3 s for swipe shapes, none for hold signs."""
    out, t = [], start
    for _ in range(int(hold * FPS)):
        r = d.update(t, *path[0], pose)
        out += [r] if r else []
        t += 1 / FPS
    for x, y in path:
        r = d.update(t, x, y, pose)
        out += [r] if r else []
        t += 1 / FPS
    for _ in range(int((0.3 if tail is None and pose in (OPEN, TWO) else tail or 0) * FPS)):
        r = d.update(t, *path[-1], pose)
        out += [r] if r else []
        t += 1 / FPS
    return out


def line(x0, y0, x1, y1, secs):
    n = max(2, int(secs * FPS))
    return [(x0 + (x1 - x0) * i / (n - 1), y0 + (y1 - y0) * i / (n - 1)) for i in range(n)]


def test_four_directions():
    assert run(line(0.2, 0.5, 0.8, 0.5, 0.3))[0] == [RIGHT]
    assert run(line(0.8, 0.5, 0.2, 0.5, 0.3))[0] == [LEFT]
    assert run(line(0.5, 0.2, 0.5, 0.8, 0.3))[0] == [DOWN]
    assert run(line(0.5, 0.8, 0.5, 0.2, 0.3))[0] == [UP]


def test_v_sign_switches_tabs():
    assert run(line(0.2, 0.5, 0.8, 0.5, 0.3), pose=TWO)[0] == [TAB_RIGHT]
    assert run(line(0.8, 0.5, 0.2, 0.5, 0.3), pose=TWO)[0] == [TAB_LEFT]


def test_fires_mid_swipe_not_at_the_end():
    # the gesture should fire as soon as the hand has gone far enough, well before the stroke ends
    d = SwipeDetector(Config())
    path, t, fired_at = line(0.1, 0.5, 0.9, 0.5, 0.4), 0.0, None
    for _ in range(9):
        d.update(t, *path[0], OPEN)
        t += 1 / FPS
    for i, (x, y) in enumerate(path):
        if d.update(t, x, y, OPEN):
            fired_at = i
            break
        t += 1 / FPS
    assert fired_at is not None and fired_at < len(path) * 0.6


def test_slow_drift_is_ignored():
    assert run(line(0.2, 0.5, 0.8, 0.5, 2.0))[0] == []


def test_diagonal_is_ignored():
    assert run(line(0.2, 0.2, 0.7, 0.7, 0.3))[0] == []


def test_wave_is_ignored():
    wave = line(0.4, 0.5, 0.6, 0.5, 0.12) + line(0.6, 0.5, 0.4, 0.5, 0.12)
    assert run(wave * 4)[0] == []


def test_fist_and_pointing_are_ignored():
    assert run(line(0.2, 0.5, 0.8, 0.5, 0.3), pose=OTHER)[0] == []


def test_any_hand_option():
    cfg = Config(require_open_palm=False)
    assert run(line(0.2, 0.5, 0.8, 0.5, 0.3), pose=OTHER, cfg=cfg)[0] == [RIGHT]


def test_hand_entering_from_below_is_not_up():
    # hand rises into view and keeps moving: settle time swallows the entry
    assert run(line(0.5, 0.95, 0.5, 0.6, 0.25), hold=0.0)[0] == []


def test_bringing_the_hand_back_is_not_a_swipe():
    d = SwipeDetector(Config())
    out = feed(d, line(0.2, 0.5, 0.8, 0.5, 0.3))
    out += feed(d, line(0.8, 0.5, 0.2, 0.5, 0.3), hold=0.1, start=0.65)
    assert out == [RIGHT]


def test_dropping_the_arm_after_a_swipe_is_not_down():
    d = SwipeDetector(Config())
    out = feed(d, line(0.2, 0.5, 0.8, 0.5, 0.3))
    out += feed(d, line(0.8, 0.5, 0.8, 0.95, 0.2), hold=0.0, start=0.65)
    assert out == [RIGHT]


def test_chained_swipes_same_direction():
    d = SwipeDetector(Config())
    out = []
    for k in range(3):  # swipe right, hand vanishes, comes back left side, swipe right again
        out += feed(d, line(0.2, 0.5, 0.8, 0.5, 0.25), start=k * 1.0)
        d.update(k * 1.0 + 0.6)  # hand out of view
        d.update(k * 1.0 + 0.95)
    assert out == [RIGHT, RIGHT, RIGHT]


class P:
    def __init__(self, x, y):
        self.x, self.y = x, y


def hand(fingers_out, thumb_out=False):
    """Fake 21 landmarks: wrist at bottom, each finger's tip above or folded below its middle joint."""
    lm = [P(0.5, 0.5) for _ in range(21)]
    lm[0] = P(0.5, 0.9)
    lm[5], lm[9] = P(0.45, 0.65), P(0.5, 0.65)
    lm[4] = P(0.25, 0.45) if thumb_out else P(0.47, 0.68)
    for (tip, joint), out in zip(((8, 6), (12, 10), (16, 14), (20, 18)), fingers_out):
        lm[joint] = P(0.5, 0.6)
        lm[tip] = P(0.5, 0.4 if out else 0.75)
    return lm


def test_hand_pose():
    assert hand_pose(hand([1, 1, 1, 1])) == OPEN
    assert hand_pose(hand([0, 1, 1, 1])) == OPEN
    assert hand_pose(hand([0, 0, 0, 0], thumb_out=True)) == THUMBS_UP
    assert hand_pose(hand([1, 1, 0, 0])) == TWO
    assert hand_pose(hand([1, 0, 0, 0])) == OTHER
    assert hand_pose(hand([0, 0, 0, 0])) == OTHER


def test_fast_swipe_at_15fps_with_blurred_frames():
    """Low-fps webcam: a few frames lose the hand and the rest read as 'other' because of blur."""
    d = SwipeDetector(Config())
    t, out = 0.0, []
    for _ in range(6):                     # hold an open hand ~0.4 s
        d.update(t, 0.2, 0.5, OPEN)
        t += 1 / 15
    for i, x in enumerate([0.27, 0.36, None, None, 0.62, 0.72, 0.8]):
        r = d.update(t, x, 0.5, OTHER, sure=False) if x is not None else d.update(t)  # blur: model unsure
        out += [r] if r else []
        t += 1 / 15
    assert out == [RIGHT]


def test_hand_gone_for_long_resets():
    d = SwipeDetector(Config())
    feed(d, [(0.2, 0.5)], hold=0.4)
    for k in range(10):                    # 0.6 s without a hand
        d.update(0.5 + k * 0.06)
    assert not d.history and d.hand_since is None


def test_old_config_file_is_replaced(tmp_path, monkeypatch):
    import json
    from swipe_switcher import config
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    p = config.config_path()
    import os
    os.makedirs(os.path.dirname(p))
    json.dump({"swipe_distance": 0.30, "swipe_time": 0.45}, open(p, "w"))  # v1 file, no version
    cfg = config.load()
    assert cfg.swipe_distance == config.Config().swipe_distance and json.load(open(p))["version"] == config.Config.version
    json.dump({**json.load(open(p)), "swipe_distance": 0.2}, open(p, "w"))  # user tweak on v2 is kept
    assert config.load().swipe_distance == 0.2


def test_return_stroke_after_a_pause_needs_a_bigger_move():
    d = SwipeDetector(Config())
    out = feed(d, line(0.3, 0.5, 0.7, 0.5, 0.25))                  # right
    out += feed(d, line(0.7, 0.5, 0.45, 0.5, 0.25), hold=0.5, start=0.6)  # pause, small move back
    assert out == [RIGHT]


def test_deliberate_reverse_after_a_pause_counts():
    d = SwipeDetector(Config())
    out = feed(d, line(0.2, 0.5, 0.8, 0.5, 0.25))
    out += feed(d, line(0.8, 0.5, 0.2, 0.5, 0.25), hold=0.5, start=0.6)   # pause, full swipe back
    assert out == [RIGHT, LEFT]


def test_closed_hand_coming_back_is_ignored():
    d = SwipeDetector(Config())
    out = feed(d, line(0.2, 0.5, 0.8, 0.5, 0.25))
    out += feed(d, line(0.8, 0.5, 0.2, 0.5, 0.25), pose=OTHER, hold=0.5, start=0.6)
    assert out == [RIGHT]


def test_hold_thumbs_up_fires_once():
    d = SwipeDetector(Config())
    out = feed(d, [(0.5, 0.5)] * 45, pose=THUMBS_UP, hold=0.0)     # 1.5 s still
    assert out == [THUMBS_UP]


def test_moving_thumbs_up_does_not_fire():
    d = SwipeDetector(Config())
    path = [(0.3 + 0.01 * i * (-1) ** i, 0.5) for i in range(30)]   # jittering around fast
    path = [(0.2 + 0.02 * i, 0.5) for i in range(30)]              # sliding across
    assert feed(d, path, pose=THUMBS_UP, hold=0.0) == []


def test_one_long_swipe_fires_once():
    assert run(line(0.05, 0.5, 0.95, 0.5, 0.5))[0] == [RIGHT]


def test_actions_mapping():
    from swipe_switcher.actions import Actions
    from swipe_switcher.keys import Keys

    class Rec:
        def __init__(s): s.log = []
        def down(s, n): s.log.append("+" + n)
        def up(s, n): s.log.append("-" + n)
        def close(s): pass

    cfg = Config()
    cfg.gestures["love_you"] = "keys:ctrl+shift+t"
    r = Rec()
    a = Actions(cfg, Keys(r), "wayland", log=lambda *x: None)
    assert a.check() == []
    for g in (RIGHT, DOWN, DOWN, UP, UP, LOVE_YOU):
        a.handle(g)
    a.close()
    assert " ".join(r.log) == ("+alt +tab -tab -alt +super +d -d -super +super +d -d -super "
                              "+ctrl +shift +t -t -shift -ctrl")
    cfg.gestures["up"] = "app:Nope"
    assert a.check()


def test_resolve_pose():
    assert resolve_pose("Open_Palm", 0.9, OTHER) == (OPEN, True)
    assert resolve_pose("ILoveYou", 0.8, OTHER) == (LOVE_YOU, True)
    assert resolve_pose("Thumb_Down", 0.9, OPEN, lm=None) == ("thumbs_down", True)
    assert resolve_pose("Closed_Fist", 0.9, OPEN) == ("fist", True)       # model wins over the fallback
    assert resolve_pose("Closed_Fist", 0.9, OPEN) == ("fist", True)
    assert resolve_pose("None", 0.9, OPEN) == (OPEN, False)              # blurry: fallback, not sure
    assert resolve_pose("Thumb_Up", 0.3, THUMBS_UP) == (OTHER, False)    # holds need the model


def test_swipe_needs_a_clearly_shown_hand_first():
    """Hand drifting by with only unsure / fallback readings: no swipe."""
    d = SwipeDetector(Config())
    out, t = [], 0.0
    for x, y in [(0.2, 0.5)] * 9 + line(0.2, 0.5, 0.8, 0.5, 0.3):
        r = d.update(t, x, y, OPEN, sure=False)
        out += [r] if r else []
        t += 1 / FPS
    assert out == [] and "open hand" in d.reason


def test_unsure_thumbs_up_does_not_open_apps():
    d = SwipeDetector(Config())
    out, t = [], 0.0
    for _ in range(45):
        r = d.update(t, 0.5, 0.5, THUMBS_UP, sure=False)
        out += [r] if r else []
        t += 1 / FPS
    assert out == []


def test_thumbs_down_needs_a_full_second():
    from swipe_switcher.gestures import THUMBS_DOWN
    assert resolve_pose("Thumb_Down", 0.8, OTHER) == (THUMBS_DOWN, True)
    d = SwipeDetector(Config())
    assert feed(d, [(0.5, 0.5)] * 24, pose=THUMBS_DOWN, hold=0.0) == []           # 0.8 s: not yet
    d = SwipeDetector(Config())
    assert feed(d, [(0.5, 0.5)] * 45, pose=THUMBS_DOWN, hold=0.0) == [THUMBS_DOWN]  # 1.5 s: once


def test_fist_locks_on_linux(monkeypatch):
    import subprocess
    from swipe_switcher import actions as act
    ran = []
    monkeypatch.setattr(act.shutil, "which", lambda c: "/usr/bin/" + c)
    monkeypatch.setattr(act.subprocess, "run",
                        lambda cmd, **k: ran.append(cmd) or subprocess.CompletedProcess(cmd, 0))

    class K:
        pressed = []
        def combo(self, c): self.pressed.append(c)
        def down(self, k): pass
        def up(self, k): pass
    k = K()
    a = act.Actions(Config(), k, "x11", log=lambda *_: None)
    assert a.handle("thumbs_down") == "none"     # lock moved to the fist
    assert a.handle("fist") == "lock_screen"
    assert ["loginctl", "lock-session"] in ran and k.pressed == []


class P:
    def __init__(self, x, y):
        self.x, self.y = x, y


def fake_hand(thumb):
    """Front-on fist: wrist low, knuckles at y=0.40. thumb: 'up', 'down' or 'across' the knuckles."""
    lm = [P(0.5, 0.6)] + [P(0.5, 0.5)] * 20
    for i, x in zip((5, 9, 13, 17), (0.44, 0.48, 0.52, 0.56)):
        lm[i] = P(x, 0.40)
    lm[9] = P(0.48, 0.40)
    lm[2], lm[3], lm[4] = {"up": (P(0.40, 0.48), P(0.39, 0.38), P(0.38, 0.28)),
                           "down": (P(0.40, 0.50), P(0.40, 0.60), P(0.40, 0.70)),
                           "across": (P(0.40, 0.50), P(0.43, 0.46), P(0.47, 0.44))}[thumb]
    return lm


def test_fist_labelled_thumbs_up_does_not_open_apps():
    from swipe_switcher.gestures import FIST
    assert resolve_pose("Thumb_Up", 0.9, OTHER, lm=fake_hand("up")) == (THUMBS_UP, True)
    pose, sure = resolve_pose("Thumb_Up", 0.9, OTHER, lm=fake_hand("across"))
    assert pose != THUMBS_UP and not sure
    # 0.6.4, owner's request: 50-65% sure is enough when the thumb clearly points up (was: not sure enough)
    assert resolve_pose("Thumb_Up", 0.6, OTHER, lm=fake_hand("up")) == (THUMBS_UP, True)
    assert resolve_pose("Thumb_Up", 0.6, OTHER, lm=fake_hand("across"))[0] != THUMBS_UP
    assert resolve_pose("Closed_Fist", 0.8, OTHER) == (FIST, True)


def test_fist_hold_locks_but_not_right_after_a_swipe():
    from swipe_switcher.gestures import FIST
    d = SwipeDetector(Config())
    assert feed(d, [(0.5, 0.5)] * 45, pose=FIST, hold=0.0) == [FIST]
    d = SwipeDetector(Config())
    out = feed(d, line(0.2, 0.5, 0.8, 0.5, 0.25))                                  # swipe right
    out += feed(d, line(0.8, 0.5, 0.5, 0.5, 0.2) + [(0.5, 0.5)] * 30, pose=FIST, hold=0.0, start=0.6)
    assert out == [RIGHT]                                                           # closed hand back + still: no lock


def test_lock_fist_must_point_up():
    from swipe_switcher.gestures import FIST
    up = fake_hand("across")
    assert resolve_pose("Closed_Fist", 0.9, OTHER, lm=up) == (FIST, True)
    side = fake_hand("across")
    side[0] = P(0.25, 0.42)            # wrist off to the side: fist lying sideways
    assert resolve_pose("Closed_Fist", 0.9, OTHER, lm=side) == (OTHER, True)
    down = fake_hand("across")
    down[0] = P(0.5, 0.25)             # wrist above the knuckles: fist hanging down
    assert resolve_pose("Closed_Fist", 0.9, OTHER, lm=down) == (OTHER, True)


def test_closing_the_hand_is_not_a_swipe_down():
    """Open palm, then close it into a fist: the centre drops a bit. Must not minimise everything."""
    from swipe_switcher.gestures import FIST
    d = SwipeDetector(Config())
    out = feed(d, [(0.5, 0.40)], hold=0.4)                                   # open palm shown
    t = 0.45
    ys = [0.40 + 0.03 * i for i in range(10)]                                 # drops 0.27 while closing
    opens = [1.8 - 0.08 * i for i in range(10)]                               # fingers curling
    for i, (y, o) in enumerate(zip(ys, opens)):
        pose, sure = (OPEN, True) if i < 3 else ((OTHER, False) if i < 7 else (FIST, True))
        r = d.update(t, 0.5, y, pose, sure, o)
        out += [r] if r else []
        t += 1 / FPS
    assert out == []


def test_real_swipe_down_still_works_with_openness():
    d = SwipeDetector(Config())
    out, t = feed(d, [(0.5, 0.3)], hold=0.4), 0.4
    for y in [0.3 + 0.05 * i for i in range(10)]:
        r = d.update(t, 0.5, y, OPEN, True, 1.8)
        out += [r] if r else []
        t += 1 / FPS
    assert out == [DOWN]


def test_left_right_left_never_minimises():
    """Back-and-forth sideways swipes with the arm arcing and dropping between them: only left/right fire."""
    d = SwipeDetector(Config())
    out = feed(d, line(0.2, 0.45, 0.8, 0.55, 0.3))                                 # right, arcing down
    out += feed(d, line(0.8, 0.55, 0.8, 0.85, 0.25), hold=0.4, start=0.75)         # arm drops after it
    out += feed(d, line(0.8, 0.5, 0.2, 0.42, 0.3), hold=0.4, start=1.6)            # left, arcing up
    out += feed(d, line(0.2, 0.42, 0.2, 0.12, 0.25), hold=0.4, start=2.4)          # hand lifts after it
    out += feed(d, line(0.2, 0.5, 0.8, 0.5, 0.3), hold=0.4, start=3.2)             # right again
    assert out == [RIGHT, LEFT, RIGHT]


def test_diagonal_arc_is_not_up_or_down():
    assert run(line(0.4, 0.3, 0.6, 0.65, 0.3))[0] == []      # mostly down but 0.2 sideways: too curved


def test_minimise_still_works_on_its_own():
    assert run(line(0.5, 0.25, 0.52, 0.65, 0.3))[0] == [DOWN]


# ---- 0.5.7: swipe up must work like the others ---------------------------------------------
def feed_open(d, path, open_vals, hold=0.4, start=0.0, tail=0.3):
    """Like feed(), with an openness value per frame (sure open hand). tail: see feed()."""
    out, t = [], start
    for _ in range(int(hold * FPS)):
        r = d.update(t, *path[0], OPEN, True, open_vals[0])
        out += [r] if r else []
        t += 1 / FPS
    for (x, y), o in zip(path, open_vals):
        r = d.update(t, x, y, OPEN, True, o)
        out += [r] if r else []
        t += 1 / FPS
    for _ in range(int(tail * FPS)):
        r = d.update(t, *path[-1], OPEN, True, open_vals[-1])
        out += [r] if r else []
        t += 1 / FPS
    return out, t


def test_modest_swipe_up_with_a_little_arc():
    # 27% of the frame up, slight sideways drift: an everyday "up"
    path = [(0.5 + 0.1 * (i / 9) ** 2, 0.65 - 0.27 * i / 9) for i in range(10)]
    out, _ = feed_open(SwipeDetector(Config()), path, [1.6] * 10)
    assert out == [UP]


def test_swipe_up_while_palm_tilts_back():
    # lifting the arm tilts the palm: fingers look shorter (openness drops ~40%), hand stays open
    path = line(0.5, 0.7, 0.5, 0.35, 0.3)
    opens = [1.7 - 0.7 * i / (len(path) - 1) for i in range(len(path))]
    out, _ = feed_open(SwipeDetector(Config()), path, opens)
    assert out == [UP]


def test_closing_fist_still_not_a_swipe_down():
    path = line(0.5, 0.45, 0.5, 0.72, 0.3)
    opens = [1.7 - 0.9 * i / (len(path) - 1) for i in range(len(path))]
    out, _ = feed_open(SwipeDetector(Config()), path, opens)
    assert out == []


def test_up_after_down_restores_after_a_pause():
    d = SwipeDetector(Config())
    out, t = feed_open(d, line(0.5, 0.35, 0.5, 0.65, 0.3), [1.6] * 9)
    assert out == [DOWN]
    # pause half a second, then a normal-sized swipe up
    out, _ = feed_open(d, line(0.5, 0.65, 0.5, 0.36, 0.3), [1.6] * 9, hold=0.5, start=t)
    assert out == [UP]


def test_dropping_hand_right_after_down_does_not_restore():
    d = SwipeDetector(Config())
    out, t = feed_open(d, line(0.5, 0.35, 0.5, 0.65, 0.3), [1.6] * 9, tail=0.0)
    # no pause: hand goes straight back up (since 0.6.5 the down is decided once this is over)
    more, _ = feed_open(d, line(0.5, 0.65, 0.5, 0.3, 0.3), [1.6] * 9, hold=0.0, start=t)
    assert out + more == [DOWN]


def test_thumbs_up_hold_survives_unsure_frames():
    """The model sometimes loses confidence for a frame or two: the hold must keep counting."""
    d = SwipeDetector(Config())
    out, t = [], 0.0
    for i in range(int(1.6 * FPS)):
        flicker = i % 7 == 3  # every ~0.23 s one unsure frame
        r = d.update(t, 0.5 + 0.004 * (i % 3), 0.5, OTHER if flicker else THUMBS_UP, not flicker)
        out += [r] if r else []
        t += 1 / FPS
    assert out == [THUMBS_UP]
    assert d.reason == ""


def test_hold_resets_when_hand_changes_to_open():
    d = SwipeDetector(Config())
    out, t = [], 0.0
    for i in range(int(1.6 * FPS)):
        pose = THUMBS_UP if (i // 10) % 2 == 0 else OPEN  # switching every 1/3 s: never held long enough
        r = d.update(t, 0.5, 0.5, pose, True)
        out += [r] if r else []
        t += 1 / FPS
    assert THUMBS_UP not in out


# ---- 0.6.1: a right-hand thumbs up was never recognised -------------------------------------
def side_thumbs_up(flip=False):
    """Sideways fist, thumb straight up (the usual thumbs up). flip=True: the other hand."""
    pts = {0: (0.55, 0.75), 1: (0.50, 0.55), 2: (0.47, 0.42), 3: (0.47, 0.34), 4: (0.47, 0.27),
           5: (0.45, 0.45), 9: (0.45, 0.52), 13: (0.46, 0.59), 17: (0.47, 0.65)}
    for base, (pip, dip, tip) in {5: (6, 7, 8), 9: (10, 11, 12), 13: (14, 15, 16), 17: (18, 19, 20)}.items():
        y = pts[base][1]
        pts[pip], pts[dip], pts[tip] = (0.38, y), (0.39, y + 0.04), (0.43, y + 0.05)  # curled into the palm
    return [P(1 - x if flip else x, y) for x, y in (pts[i] for i in range(21))]


def test_thumbs_up_counts_with_either_hand_when_the_model_misses_it():
    from swipe_switcher.gestures import FIST
    for flip in (False, True):
        lm = side_thumbs_up(flip)
        assert resolve_pose("Thumb_Up", 0.9, OTHER, lm=lm) == (THUMBS_UP, True)
        # the model often calls one hand's thumbs up a fist, or nothing: the hand's shape decides
        assert resolve_pose("Closed_Fist", 0.8, OTHER, lm=lm) == (THUMBS_UP, True)
        assert resolve_pose("None", 0.7, OTHER, lm=lm) == (THUMBS_UP, True)
        assert resolve_pose(None, 0.0, OTHER, lm=lm) == (THUMBS_UP, True)
    assert resolve_pose("Closed_Fist", 0.9, OTHER, lm=fake_hand("across")) == (FIST, True)  # lock unchanged


def test_shape_check_does_not_turn_other_hands_into_thumbs_up():
    flat = side_thumbs_up()
    flat[2], flat[3], flat[4] = P(0.47, 0.42), P(0.40, 0.40), P(0.33, 0.39)   # thumb lying sideways
    assert resolve_pose("Closed_Fist", 0.9, OTHER, lm=flat)[0] != THUMBS_UP
    loose = side_thumbs_up()
    loose[8], loose[12] = P(0.20, 0.30), P(0.20, 0.37)                          # fingers out
    assert resolve_pose("None", 0.9, OTHER, lm=loose)[0] != THUMBS_UP
    assert resolve_pose("Open_Palm", 0.9, OTHER, lm=side_thumbs_up()) == (OPEN, True)  # model sure of another sign
    assert resolve_pose("Thumb_Up", 0.6, OTHER, lm=fake_hand("across"))[0] != THUMBS_UP  # unsure + thumb across


def test_unclear_sign_says_why():
    from swipe_switcher.gestures import pose_problem
    assert "55%" in pose_problem("Thumb_Up", 0.55, fake_hand("across"))
    assert "thumb" in pose_problem("Thumb_Up", 0.9, fake_hand("across"))
    assert pose_problem("Thumb_Up", 0.9, fake_hand("up")) == ""
    assert pose_problem("Open_Palm", 0.3) == ""


# ---- 0.6.3: lifting a V sign into view switched tabs -----------------------------------------
def lift(d, pose, secs, side, start=0.0):
    """Raise the hand from the bottom of the picture in a curve (up first, then out to the side), then hold."""
    n, t, out = int(secs * FPS), start, []
    for i in range(n):
        f = i / (n - 1)
        x, y = 0.5 - side * 0.05 + side * 0.3 * f * f, 0.95 - 0.5 * (2 * f - f * f)
        r = d.update(t, x, y, pose)
        out += [r] if r else []
        t += 1 / FPS
    for _ in range(20):
        r = d.update(t, x, y, pose)
        out += [r] if r else []
        t += 1 / FPS
    return out, t, (x, y)


def test_lifting_the_hand_into_view_is_not_a_swipe():
    for pose in (TWO, OPEN):
        for secs in (0.4, 0.5, 0.7):
            for side in (1, -1):
                out, *_ = lift(SwipeDetector(Config()), pose, secs, side)
                assert out == [], (pose, secs, side, out)


def test_swipe_right_after_lifting_and_a_short_pause_still_works():
    d = SwipeDetector(Config())
    out, t, (x, y) = lift(d, TWO, 0.5, -1)                 # hand lifted, held ~0.6 s
    out += feed(d, line(x, y, x + 0.3, y, 0.25), pose=TWO, hold=0.0, start=t)
    assert out == [TAB_RIGHT]


# ---- 0.6.4: the right hand's thumbs up stopped at 64% (needs 65%) ---------------------------
def test_thumbs_up_at_64_percent_counts_when_the_shape_is_clear():
    for flip in (False, True):
        assert resolve_pose("Thumb_Up", 0.64, OTHER, lm=side_thumbs_up(flip)) == (THUMBS_UP, True)
        assert resolve_pose("Thumb_Up", 0.52, OTHER, lm=side_thumbs_up(flip)) == (THUMBS_UP, True)
    assert resolve_pose("Thumb_Up", 0.45, OTHER) == (OTHER, False)        # below the model minimum, no hand points
    assert resolve_pose("Thumb_Up", 0.64, OTHER)[1] is False               # no hand points: still needs 65%


# ---- 0.6.5: a small move the other way first (wind-up) fired the wrong direction -------------
def smooth(x0, x1, secs, y=0.5):
    """A real hand stroke: speeds up, then slows down (not a constant-speed line)."""
    n = max(3, int(secs * FPS))
    return [(x0 + (x1 - x0) * f * f * (3 - 2 * f), y) for f in (i / (n - 1) for i in range(n))]


def test_wind_up_before_a_swipe_counts_as_the_swipe_only():
    for want, s in ((RIGHT, 1), (LEFT, -1)):
        for back, pause in ((0.15, 0), (0.22, 0), (0.22, 2), (0.12, 1)):
            x = 0.5 - s * 0.1
            path = [(x, 0.5)] * 12                                    # show the hand
            path += smooth(x, x - s * back, 0.2)                      # wind-up the other way
            path += [path[-1]] * pause
            path += smooth(x - s * back, x - s * back + s * 0.32, 0.3)  # the real swipe
            path += [path[-1]] * 15                                   # hand stops
            out, _ = run(path, hold=0.0)
            assert out == [want], (want, back, pause, out)


def test_swipe_then_quick_smaller_return_is_one_swipe():
    path = [(0.35, 0.5)] * 12 + smooth(0.35, 0.68, 0.3) + smooth(0.68, 0.52, 0.35) + [(0.52, 0.5)] * 15
    out, _ = run(path, hold=0.0)
    assert out == [RIGHT]


def test_swipe_out_of_the_picture_still_counts():
    d = SwipeDetector(Config())
    out = feed(d, [(0.4, 0.5)] * 12 + smooth(0.4, 0.68, 0.25)[:-2], hold=0.0)   # hand leaves mid-slowdown
    t = 12 / FPS + 0.25
    for k in range(12):
        r = d.update(t + k / FPS)                                                 # no hand
        out += [r] if r else []
    assert out == [RIGHT]


def test_closing_the_hand_after_a_swipe_counts_the_swipe_and_never_locks():
    from swipe_switcher.gestures import FIST
    d = SwipeDetector(Config())
    out = feed(d, [(0.4, 0.5)] * 12 + smooth(0.4, 0.68, 0.25), hold=0.0)
    out += feed(d, [(0.68, 0.5)] * 45, pose=FIST, hold=0.0, start=0.7)           # fist straight after
    assert out == [RIGHT]


# ---- 0.7.3 beta: a fist with the thumb only a little up counted as thumbs up ---------------------
def half_thumb_fist(flip=False):
    """Sideways fist, thumb raised only a little: tip ~0.3 palm above the knuckles, resting near the index."""
    lm = side_thumbs_up(flip)
    x = (lambda v: 1 - v) if flip else (lambda v: v)
    lm[2], lm[3], lm[4] = P(x(0.46), 0.47), P(x(0.455), 0.42), P(x(0.45), 0.365)
    return lm


def test_a_fist_with_the_thumb_a_little_up_is_not_thumbs_up():
    for flip in (False, True):
        lm = half_thumb_fist(flip)
        for label, score in (("Closed_Fist", 0.9), ("Closed_Fist", 0.6), ("Thumb_Up", 0.6), ("Thumb_Up", 0.9),
                             ("None", 0.7), (None, 0.0)):
            assert resolve_pose(label, score, OTHER, lm=lm)[0] != THUMBS_UP, (flip, label, score)
        assert resolve_pose("Thumb_Up", 0.9, OTHER, lm=side_thumbs_up(flip)) == (THUMBS_UP, True)  # real one still counts
    from swipe_switcher.gestures import pose_problem
    assert "thumb" in pose_problem("Thumb_Up", 0.9, half_thumb_fist())


# ---- 0.7.3 beta: the back of the hand counted as an open palm ------------------------------------
def upright_open_hand(back=False):
    """Right hand, fingers up, on the mirrored picture. Palm to the camera: index knuckle left of the pinky.
    back=True: the same hand turned round (its back to the camera), which mirrors it left-right."""
    pts = {0: (0.50, 0.80), 5: (0.44, 0.60), 9: (0.50, 0.58), 13: (0.55, 0.59), 17: (0.58, 0.62)}
    lm = [P(0.5, 0.5)] * 21
    for i, (x, y) in pts.items():
        lm[i] = P(1 - x if back else x, y)
    return lm


def test_back_of_the_hand_is_not_an_open_palm():
    from swipe_switcher.gestures import back_of_hand, palm_facing
    assert palm_facing(upright_open_hand(), "Right") is True
    assert palm_facing(upright_open_hand(back=True), "Right") is False
    assert palm_facing(upright_open_hand(back=True), "Left") is True       # a left palm looks like that
    assert palm_facing(upright_open_hand(), None) is None
    assert back_of_hand(upright_open_hand(back=True), OPEN, "Right", 0.95)
    assert back_of_hand(upright_open_hand(back=True), TWO, "Right", 0.95)
    assert not back_of_hand(upright_open_hand(), OPEN, "Right", 0.95)     # palm: fine
    assert not back_of_hand(upright_open_hand(back=True), OPEN, "Right", 0.6)  # model unsure which hand: allow
    assert not back_of_hand(upright_open_hand(back=True), THUMBS_UP, "Right", 0.95)  # hold signs untouched
    edge = upright_open_hand()
    edge[5], edge[17] = P(0.50, 0.60), P(0.505, 0.62)                       # hand edge-on: can't tell
    assert palm_facing(edge, "Right") is None


def test_tracker_drops_a_hand_showing_its_back():
    import pytest
    from types import SimpleNamespace as NS
    try:
        from swipe_switcher import tracker as tr
    except (ImportError, OSError):
        pytest.skip("mediapipe not available here")
    if not isinstance(getattr(tr, "HandTracker", None), type):
        pytest.skip("tracker is stubbed here (no mediapipe)")  # tests/test_preview.py stubs it in CI

    def result(back):
        return NS(hand_landmarks=[upright_open_hand(back)], gestures=[[NS(category_name="Open_Palm", score=0.95)]],
                  handedness=[[NS(category_name="Right", score=0.97)]])

    t = object.__new__(tr.HandTracker)
    t.last_ms, t.raw, t.why = -1, "", ""
    for back, want in ((False, (OPEN, True)), (True, (OTHER, False))):
        t.recognizer = NS(recognize_for_video=lambda img, ms, r=result(back): r)
        rgb = __import__("numpy").zeros((4, 4, 3), "uint8")
        _, pose, sure = t.find(rgb, 1000 + back)
        assert (pose, sure) == want
    assert "back of the hand" in t.why
    t.recognizer = NS(recognize_for_video=lambda img, ms: result(True))
    assert t.find(rgb, 2000, palm_only=False)[1:] == (OPEN, True)   # Settings switch off
