"""Window picker (0.7.1): hold an open hand still -> Alt+Tab switcher stays open, move sideways to pick, close or
lower the hand to switch. Simulated frames, no camera."""
import random

from swipe_switcher.actions import Actions
from swipe_switcher.config import Config
from swipe_switcher.gestures import (FIST, LEFT, OPEN, PICK_DONE, PICK_NEXT, PICK_PREV, PICK_START, RIGHT,
                                     SwipeDetector)

FPS = 30


class Clock:
    def __init__(self, d):
        self.d, self.t, self.out = d, 0.0, []

    def frames(self, secs, x=0.5, y=0.5, pose=OPEN, to=None, jitter=0.0, rnd=random.Random(1)):
        """Hand at (x, y) for secs, or moving in a straight line to `to`."""
        n = max(1, int(secs * FPS))
        for i in range(n):
            px, py = (x, y) if to is None else (x + (to[0] - x) * i / (n - 1 or 1), y + (to[1] - y) * i / (n - 1 or 1))
            r = self.d.update(self.t, px + rnd.gauss(0, jitter), py + rnd.gauss(0, jitter), pose)
            self.out += [r] if r else []
            self.t += 1 / FPS
        return self

    def gone(self, secs):
        for _ in range(int(secs * FPS)):
            r = self.d.update(self.t)
            self.out += [r] if r else []
            self.t += 1 / FPS
        return self


def test_holding_an_open_hand_opens_the_picker_and_moving_picks():
    c = Clock(SwipeDetector(Config()))
    c.frames(1.0)                              # hold still: picker opens
    assert c.out == [PICK_START]
    c.frames(0.6, 0.5, 0.5, to=(0.72, 0.5))    # slow move right, 0.22 of the frame: 3 windows on
    c.frames(0.3, 0.72)
    assert c.out.count(PICK_NEXT) == 3 and PICK_PREV not in c.out
    c.frames(0.4, 0.72, 0.5, to=(0.55, 0.5))   # back two
    c.frames(0.3, 0.55)
    assert c.out.count(PICK_PREV) == 2
    c.frames(0.2, 0.55, pose=FIST)             # close the hand: switch
    assert c.out[-1] == PICK_DONE and RIGHT not in c.out and LEFT not in c.out
    c.frames(1.5, 0.55, pose=FIST)             # the fist that closed the picker doesn't lock
    assert c.out[-1] == PICK_DONE


def test_lowering_the_hand_out_of_view_switches():
    c = Clock(SwipeDetector(Config()))
    c.frames(1.0).frames(0.3, 0.5, 0.5, to=(0.6, 0.5)).frames(0.2, 0.6)
    c.gone(0.5)
    assert c.out == [PICK_START, PICK_NEXT, PICK_DONE]


def test_a_quick_swipe_after_a_short_pause_is_still_a_swipe():
    c = Clock(SwipeDetector(Config()))
    c.frames(0.4).frames(0.2, 0.3, 0.5, to=(0.65, 0.5)).frames(0.3, 0.65)
    assert c.out == [RIGHT]


def test_picker_never_opens_when_turned_off_or_for_a_drifting_or_closed_hand():
    c = Clock(SwipeDetector(Config(palm_picker=False)))
    c.frames(3.0)
    assert c.out == []
    c = Clock(SwipeDetector(Config()))
    c.frames(3.0, 0.3, 0.5, to=(0.7, 0.5))     # slow drift across: not holding still
    assert PICK_START not in c.out
    c = Clock(SwipeDetector(Config()))
    c.frames(0.5, pose=FIST)
    assert PICK_START not in c.out


def test_landmark_jitter_does_not_move_the_selection():
    c = Clock(SwipeDetector(Config()))
    c.frames(1.0, jitter=0.004).frames(3.0, jitter=0.012)
    assert c.out == [PICK_START]


def test_shaky_open_hand_still_opens_the_picker():
    c = Clock(SwipeDetector(Config()))
    c.frames(1.5, jitter=0.008)
    assert c.out == [PICK_START]


class Keys:
    def __init__(self):
        self.log = []

    def down(self, k): self.log.append(("down", k))
    def up(self, k): self.log.append(("up", k))
    def combo(self, k): self.log.append(k)
    def close(self): pass


def test_picker_holds_alt_until_done_and_starts_on_the_current_window():
    k = Keys()
    a = Actions(Config(hold_alt_for=0.0), k, "windows", log=lambda *_: None)
    a.handle(PICK_START)
    assert k.log == [("down", "alt"), "tab", "shift+tab"]
    a.handle(PICK_NEXT)
    a.handle(PICK_NEXT)
    a.handle(PICK_PREV)
    a.tick()                                   # Alt stays down while picking, however long it takes
    assert ("up", "alt") not in k.log
    a.handle(PICK_DONE)
    assert k.log[3:] == ["tab", "tab", "shift+tab", ("up", "alt")]


def test_picker_right_after_a_swipe_carries_on_from_the_swiped_window():
    k = Keys()
    a = Actions(Config(), k, "wayland", log=lambda *_: None)
    a.handle(RIGHT)                            # next window: Alt held to chain
    a.handle(PICK_START)
    assert k.log == [("down", "alt"), "tab"]   # no extra Tab / Shift+Tab
    a.handle(PICK_DONE)
    assert k.log[-1] == ("up", "alt")


def test_a_fast_swipe_while_the_picker_is_open_moves_one_window_only():
    c = Clock(SwipeDetector(Config()))
    c.frames(1.0)                                     # paused long enough: picker open
    c.frames(0.2, 0.5, 0.5, to=(0.85, 0.5)).frames(0.4, 0.85)   # habitual quick swipe right
    assert c.out == [PICK_START, PICK_NEXT]
    c.frames(0.5, 0.85, 0.5, to=(0.70, 0.5)).frames(0.3, 0.70)  # then slow: window by window again
    assert c.out.count(PICK_PREV) == 2
