"""Gesture detection from hand landmarks. Pure Python, no camera needed (unit-tested).

Swipes (hand shape held before and during the move):
  open hand  -> RIGHT / LEFT / UP / DOWN
  V sign     -> TAB_RIGHT / TAB_LEFT
Holds (shape held still for a moment, recognised by the trained model):
  index finger up -> POINT_UP
  thumbs up  -> THUMBS_UP     "I love you" sign (thumb + index + pinky) -> LOVE_YOU
  thumbs down -> THUMBS_DOWN   closed fist, knuckles to the camera -> FIST (held twice as long: it locks
  the screen by default, and never right after a swipe, when a closed hand is just coming back)
What each gesture does is set in the config ("gestures"), see actions.py.
"""

import collections
import math

# MediaPipe hand landmark indices
WRIST, THUMB_TIP, INDEX_BASE, MIDDLE_BASE = 0, 4, 5, 9
FINGERS = ((8, 6), (12, 10), (16, 14), (20, 18))  # (tip, middle joint) for index..pinky
PALM = (0, 5, 9, 13, 17)                          # wrist + finger bases

RIGHT, LEFT, UP, DOWN = "right", "left", "up", "down"
TAB_RIGHT, TAB_LEFT = "tab_right", "tab_left"
OPEN, TWO, THUMBS_UP, LOVE_YOU, OTHER = "open", "two", "thumbs_up", "love_you", "other"
THUMBS_DOWN, FIST, POINT_UP = "thumbs_down", "fist", "point_up"
# window picker (0.7.1): hold an open hand still -> Alt+Tab switcher stays open, sideways moves pick, closing or
# lowering the hand switches to the picked window
PICK_START, PICK_NEXT, PICK_PREV, PICK_DONE = "pick_start", "pick_next", "pick_prev", "pick_done"
PICK_EVENTS = (PICK_START, PICK_NEXT, PICK_PREV, PICK_DONE)
PICK_END_FRAMES = 3             # a sure closed / other hand shape this many frames in a row ends the picker
PICK_MAX = 20.0                 # s: the picker never stays open longer than this
PICK_FLICK = 1.0                # frame widths / s: faster than this is a flick (a swipe): one window per flick,
                                # however far it goes. Slower moves pick window by window.
PICK_STILL = 0.05               # the open hand must stay this close (smoothed) to where it stopped: a slow drift
                                # is not holding still
HOLD_POSES = (THUMBS_UP, LOVE_YOU, THUMBS_DOWN, FIST, POINT_UP)
LONG_HOLD = (THUMBS_DOWN, FIST)  # need 2x hold_time: harder to do by accident
THUMB_ABOVE = 0.4               # thumbs up: tip this many palm lengths above the knuckles (a fist with the
THUMB_OUT = 0.5                 # thumb a little up is ~0.3), and this far from the index knuckle (0.7.3 beta)
BACK_HAND_SCORE = 0.8           # back of the hand is ignored only when the model is this sure which hand it is
BACK_EDGE = 0.15                # |palm winding| below this x palm^2: hand edge-on, can't tell palm from back
HOLD_MIN_SCORE = 0.65            # hold signs fire actions while still: the model must be sure
AXIS_SWITCH_TIME = (1.0, 2.0)   # s: after up/down, left/right waits 1 s; after left/right, up/down waits 2 s
                                # (the arm drops and gets lifted back between sideways swipes)
VERTICAL_CROSS = 0.4            # up/down must be straighter than left/right (arm swings arc)
VERTICAL_EXTRA = 1.1            # and a little longer
FIST_AFTER_SWIPE = 2.0           # s: a fist this soon after a swipe is the hand coming back, not a lock
SWIPE_POSES = (OPEN, TWO)
HOLD_GRACE = 0.35               # s: a hold survives this long of blurry / unsure frames
STEADY_SPAN = 0.1               # s: steadiness is measured over this long
# A stroke is only decided once it's over (0.6.5): a short move the other way first (a wind-up) used to fire.
STROKE_END = 0.5                # stroke is over when the hand slows below this share of its top speed
REVERSAL_WAIT = 0.15            # s: after a stroke ends, wait this long for a bigger stroke the other way
TURN_START = 0.03               # moved back this far from the stroke's end: a stroke the other way started
WINDUP_RATIO = 1.25             # the stroke back replaces the first if this much bigger (and nearly as fast),
                                # or as big and 1.2x faster
EARLY_FIRE = 2.0                # a stroke this many times the swipe distance is never a wind-up: fire at once
ENGAGE_STILL = 2                # engaging: hand slower than this x still_speed (lifting it doesn't count)

# MediaPipe Gesture Recognizer labels -> our hand shapes
MODEL_LABELS = {"Open_Palm": OPEN, "Victory": TWO, "Thumb_Up": THUMBS_UP, "ILoveYou": LOVE_YOU, "Thumb_Down": THUMBS_DOWN, "Closed_Fist": FIST, "Pointing_Up": POINT_UP}


def resolve_pose(label, score, fallback, min_score=0.5, lm=None):
    """Combine the trained model's label with the finger-position fallback -> (pose, sure).

    The model is trusted when confident. Fast swipes blur and the model often says "None" then,
    so the fallback may still say open / V sign (good enough mid-swipe), but never a hold sign.
    Hold signs need a surer model, and a thumbs up / down must really have the thumb pointing
    up / down: a fist with the thumb across the knuckles is sometimes labelled "Thumb_Up".
    """
    if lm is not None and label != "Thumb_Up" and (label in (None, "None", "Closed_Fist") or score < min_score) \
            and thumbs_up_shape(lm):
        return THUMBS_UP, True  # the model misses some hands' thumbs up (often the right one): the shape is clear
    if label and score >= min_score:
        if label in MODEL_LABELS:
            pose = MODEL_LABELS[label]
            if pose in HOLD_POSES and score < HOLD_MIN_SCORE:
                if pose == THUMBS_UP and lm is not None and thumbs_up_shape(lm):
                    return THUMBS_UP, True  # 50-65% sure but the thumb clearly points up (right hand: ~64%, 0.6.4)
                return OTHER, False
            if pose in (THUMBS_UP, THUMBS_DOWN) and lm is not None and not thumb_points(lm, pose == THUMBS_UP):
                return (FIST if pose == THUMBS_UP else OTHER), False
            if pose == THUMBS_UP and lm is not None and not thumb_out(lm):
                return FIST, False  # fist with the thumb only a little up (owner, 0.7.3 beta)
            if pose == FIST and lm is not None and not fist_upright(lm):
                return OTHER, True  # sideways / flat fist: not the lock sign
            return pose, True
        if label != "None":
            return OTHER, True  # pointing etc.: clearly not a gesture hand
    return (fallback if fallback in SWIPE_POSES else OTHER), False


POSE_NAMES = {THUMBS_UP: "thumbs up", THUMBS_DOWN: "thumbs down", LOVE_YOU: "I love you sign",
              FIST: "fist", POINT_UP: "pointing up"}


def pose_problem(label, score, lm=None, min_score=0.5):
    """Why a hold sign the model saw doesn't count, for the "Didn't count" line ("" = nothing to say)."""
    pose = MODEL_LABELS.get(label)
    if pose not in HOLD_POSES or score < min_score:
        return ""
    if score < HOLD_MIN_SCORE:
        hint = ": fingers curled, thumb straight up" if pose == THUMBS_UP else ""
        return f"{POSE_NAMES[pose]} not clear ({score:.0%} sure, needs {HOLD_MIN_SCORE:.0%}){hint}"
    if pose in (THUMBS_UP, THUMBS_DOWN) and lm is not None and not thumb_points(lm, pose == THUMBS_UP):
        return "thumb not pointing straight " + ("up" if pose == THUMBS_UP else "down")
    if pose == THUMBS_UP and lm is not None and not thumb_out(lm):
        return "thumb not up far enough: stick it straight up"
    return ""


def thumbs_up_shape(lm):
    """A clear thumbs up from the hand points alone: all four fingers curled in, the thumb out,
    pointing (nearly) straight up and well above the knuckles. Same test for either hand."""
    w = lm[WRIST]
    if any(_d(lm[tip], w) > _d(lm[joint], w) * 1.1 for tip, joint in FINGERS):
        return False  # a finger is out
    palm = _d(w, lm[MIDDLE_BASE]) or 1e-6
    tip, mcp = lm[THUMB_TIP], lm[2]
    rise = mcp.y - tip.y
    return (thumb_points(lm, True) and thumb_out(lm) and rise > 0.4 * palm   # thumb out, not tucked
            and rise > 1.2 * abs(tip.x - mcp.x))           # upright, not lying across the fist


def thumb_out(lm):
    """Thumb really sticking up out of the fist, not just raised a little: tip well above the knuckles and well
    away from the index knuckle (a half-raised thumb rests against it)."""
    palm = _d(lm[WRIST], lm[MIDDLE_BASE]) or 1e-6
    knuckles = min(lm[i].y for i in (5, 9, 13, 17))
    return knuckles - lm[THUMB_TIP].y >= THUMB_ABOVE * palm and _d(lm[THUMB_TIP], lm[INDEX_BASE]) >= THUMB_OUT * palm


def palm_facing(lm, handed):
    """True: palm to the camera, False: back of the hand, None: can't tell (hand edge-on, unknown hand).
    handed: "Left" / "Right" as MediaPipe names it on the mirrored picture (the user's own hand). On the mirrored
    picture a right palm has its index knuckle left of the pinky knuckle (fingers up); in 2D the back of a right
    hand looks like a left palm, so the hand label is what tells them apart."""
    w, i, p = lm[WRIST], lm[INDEX_BASE], lm[17]
    cross = (i.x - w.x) * (p.y - w.y) - (i.y - w.y) * (p.x - w.x)
    palm = _d(w, lm[MIDDLE_BASE]) or 1e-6
    if handed not in ("Left", "Right") or abs(cross) < BACK_EDGE * palm * palm:
        return None
    return (cross > 0) == (handed == "Right")


def back_of_hand(lm, pose, handed, hand_score):
    """An open hand / V sign showing its back: not a gesture (owner, 0.7.3 beta). Only when the model is sure which
    hand it is, so a blurry frame mid-swipe never blocks a swipe."""
    return pose in SWIPE_POSES and hand_score >= BACK_HAND_SCORE and palm_facing(lm, handed) is False


def fist_upright(lm):
    """Fist pointing up: the wrist clearly below the knuckles (forearm upright, knuckles to the camera)."""
    palm = _d(lm[WRIST], lm[MIDDLE_BASE]) or 1e-6
    knuckles = sum(lm[i].y for i in (5, 9, 13, 17)) / 4
    dx = abs(lm[WRIST].x - lm[MIDDLE_BASE].x)
    return lm[WRIST].y - knuckles > 0.6 * palm and dx < lm[WRIST].y - knuckles


def thumb_points(lm, up):
    """Thumb clearly sticking up (or down): tip beyond its own joints and well past the knuckles."""
    palm = _d(lm[WRIST], lm[MIDDLE_BASE]) or 1e-6
    tip, ip, mcp = lm[THUMB_TIP].y, lm[3].y, lm[2].y
    s = -1 if up else 1  # image y grows downwards
    knuckles = min(lm[i].y for i in (5, 9, 13, 17)) if up else max(lm[i].y for i in (5, 9, 13, 17))
    return (s * (tip - ip) > 0 and s * (ip - mcp) > 0
            and s * (tip - knuckles) > 0.25 * palm)


def palm_center(lm):
    return (sum(lm[i].x for i in PALM) / len(PALM),
            sum(lm[i].y for i in PALM) / len(PALM))


def openness(lm):
    """How open the hand is: finger tips' distance from the wrist over their knuckles' (open ~1.8, fist ~1.0).
    Landmarks stay usable in blurry frames, so this tells a closing hand from a moving one."""
    w = lm[WRIST]
    return sum(_d(lm[tip], w) / (_d(lm[base], w) or 1e-6) for tip, base in ((8, 5), (12, 9), (16, 13), (20, 17))) / 4


def hand_size(lm):
    """Width of the hand's bounding box as a share of the frame: small = far away (someone else)."""
    xs = [p.x for p in lm]
    ys = [p.y for p in lm]
    return max(max(xs) - min(xs), max(ys) - min(ys))


def _d(a, b):
    return math.hypot(a.x - b.x, a.y - b.y)


def hand_pose(lm):
    """Finger-position fallback: OPEN, TWO (V sign), THUMBS_UP or OTHER.

    A finger is "out" when its tip is clearly farther from the wrist than its middle joint.
    """
    w = lm[WRIST]
    out = [_d(lm[tip], w) > _d(lm[joint], w) * 1.1 for tip, joint in FINGERS]
    palm = _d(lm[WRIST], lm[MIDDLE_BASE]) or 1e-6
    thumb_out = _d(lm[THUMB_TIP], lm[INDEX_BASE]) > palm * 0.7
    n = sum(out)
    if n == 4 or (n == 3 and out[3]):  # a slightly curled finger still counts as open, unless it's the pinky
        return OPEN
    if out == [True, True, False, False]:
        return TWO
    if n == 0 and thumb_out:
        return THUMBS_UP
    return OTHER


EURO = (5.0, 20.0, 5.0)         # 1€ filter: min cutoff (Hz), speed coefficient, derivative cutoff (Hz)


class OneEuro:
    """1€ filter (Casiez, Roussel & Vogel, CHI 2012): a low-pass filter whose cutoff rises with speed,
    so a still hand loses its jitter and a fast one keeps up without lag."""

    def __init__(self, mincutoff=None, beta=None, dcutoff=None):
        mincutoff = EURO[0] if mincutoff is None else mincutoff
        beta = EURO[1] if beta is None else beta
        dcutoff = EURO[2] if dcutoff is None else dcutoff
        self.mincutoff, self.beta, self.dcutoff = mincutoff, beta, dcutoff
        self.x = self.dx = self.t = None

    @staticmethod
    def _alpha(cutoff, dt):
        tau = 1.0 / (2 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def __call__(self, t, x):
        if self.t is None:
            self.x, self.dx, self.t = x, 0.0, t
            return x
        dt = max(t - self.t, 1e-3)
        self.t = t
        a_d = self._alpha(self.dcutoff, dt)
        self.dx = a_d * (x - self.x) / dt + (1 - a_d) * self.dx
        a = self._alpha(self.mincutoff + self.beta * abs(self.dx), dt)
        self.x = a * x + (1 - a) * self.x
        return self.x


class GestureDetector:
    """Feed one sample per frame with update(); returns a gesture name or None.

    x, y are the palm centre in the mirrored image, 0..1, y growing downwards.
    """

    def __init__(self, cfg):
        self.cfg = cfg
        self.history = collections.deque()  # (t, x, y, pose) inside the swipe window
        self.recent = collections.deque()   # (t, x, y) of the last ~0.15 s: is the hand steady?
        self.pending = None                 # a swipe found but not fired yet: waiting for its stroke to end
        self.fx, self.fy = OneEuro(), OneEuro()  # smoothed palm position: steadier stroke speeds
        self.hand_since = None
        self.lost_since = None
        self.last_swipe_t = -1e9
        self.last_dir = None
        self.rested = True                  # hand has paused since the last swipe
        self.still_since = None
        self.prev = None
        self.hold_pose, self.hold_since, self.hold_fired = None, None, False
        self.hold_seen = -1e9                # last frame the held sign was really seen
        self.streak_pose, self.streak = None, 0
        self.engaged_until = -1e9          # an open hand / V sign was clearly shown: swipes allowed until then
        self.picking = False                # window picker open (Alt held, switcher showing)
        self.open_still_since = None        # open hand held steady since (opens the picker)
        self.still_at = (0.0, 0.0)          # ...around this (smoothed) spot
        self.pick_anchor = self.pick_since = 0.0
        self.pick_off = 0                   # frames in a row showing a closed / other hand while picking
        self.reason = ""                    # why the last movement didn't count (for --debug)

    # ------------------------------------------------------------------
    def update(self, t, x=None, y=None, pose=OPEN, sure=True, open_=None):
        c = self.cfg
        if x is None:
            self.open_still_since = None
            if self.picking:  # hand lowered out of view: switch to the picked window
                if self.lost_since is None:
                    self.lost_since = t
                return self._pick_end(t) if t - self.lost_since > c.lost_grace else None
            if self.pending:  # swiped out of the picture
                return self._fire(t, self.pending["dir"])
            # fast swipes blur: forgive the tracker losing the hand for a few frames
            if self.lost_since is None:
                self.lost_since = t
            if t - self.lost_since > c.lost_grace:
                self.history.clear()
                self.recent.clear()
                self.fx, self.fy = OneEuro(), OneEuro()
                self.hand_since = self.prev = self.still_since = None
                self.hold_pose = None
                self.streak = 0
                self.rested = True          # hand left the picture: next swipe is a fresh one
            return None
        self.lost_since = None
        if self.hand_since is None:
            self.hand_since = t
        self.sx, self.sy = self.fx(t, x), self.fy(t, y)  # 1€-smoothed position for stroke speeds

        speed = 0.0
        if self.prev:
            dt = max(t - self.prev[0], 1e-3)
            speed = math.hypot(x - self.prev[1], y - self.prev[2]) / dt
        self.prev = (t, x, y)
        if speed < c.still_speed:
            self.still_since = self.still_since or t
            if t - self.still_since >= c.rest_time:
                self.rested = True
        else:
            self.still_since = None

        # intent: a swipe only counts if an open hand / V sign was clearly recognised for a few
        # frames in a row just before it ("engage" first, then move), like a clutch
        # The hand must be (nearly) still while it's shown: a hand being lifted into place shows the
        # shape too, and its curve up and out to the side used to count as a swipe (0.6.3)
        # steadiness over ~0.1 s, not frame to frame: landmark jitter alone looks like movement
        self.recent.append((t, x, y))
        while len(self.recent) > 2 and t - self.recent[1][0] >= STEADY_SPAN:
            self.recent.popleft()
        t0, x0, y0 = self.recent[0]
        steady = t - t0 >= STEADY_SPAN * 0.9 and math.hypot(x - x0, y - y0) / (t - t0) < c.still_speed * ENGAGE_STILL
        if sure and pose in SWIPE_POSES:
            self.streak = self.streak + 1 if pose == self.streak_pose else 1
            self.streak_pose = pose
            if self.streak >= c.engage_frames and steady:
                if t > self.engaged_until:
                    self.history.clear()  # just engaged: the movement before (the lift) isn't part of a swipe
                self.engaged_until = t + c.engage_window
        elif sure:
            self.streak = 0

        if self.picking:
            return self._pick(t, pose, sure, abs(x - x0) / max(t - t0, 1e-3))
        if self.pending and sure and pose not in SWIPE_POSES:
            return self._fire(t, self.pending["dir"])  # hand closing after the swipe: the stroke is over
        # window picker: an open hand held still for picker_hold (longer than the short pause before a swipe)
        if getattr(c, "palm_picker", False) and sure and pose == OPEN and steady and not self.pending:
            if self.open_still_since is None or math.hypot(self.sx - self.still_at[0],
                                                           self.sy - self.still_at[1]) > PICK_STILL:
                self.open_still_since, self.still_at = t, (self.sx, self.sy)
            if t - self.open_still_since >= c.picker_hold and t - self.hand_since >= c.settle_time:
                return self._pick_begin(t)
        elif sure or not steady:
            self.open_still_since = None

        held = self._hold(t, pose if sure else None, speed)
        if held:
            return held
        if self.hold_pose in HOLD_POSES and not self.hold_fired:
            self.reason = ""  # holding a sign: not a swipe attempt
            return None
        if t - self.hand_since < c.settle_time:  # hand just came into view
            return None
        return self._stroke(t, x, y, pose, sure, open_)

    # ------------------------------------------------------------------
    def _fire(self, t, direction):
        c = self.cfg
        p, self.pending = self.pending, None
        # timers (cooldown, axis switch, return window) run from when the hand finished the stroke,
        # not from the decision a moment later, or they'd eat into the next swipe
        self.last_swipe_t = min(t, p["t_ext"]) if p and p["dir"] == direction else t
        self.last_dir = direction
        self.engaged_until = t + c.engage_window  # chained swipes don't need a new pause each time
        self.rested = False
        self.reason = ""
        self.history.clear()
        return direction

    def _pick_begin(self, t):
        self.picking, self.pick_since, self.pick_off, self.flicked = True, t, 0, False
        self.pick_anchor = self.sx
        self.history.clear()
        self.reason = ""
        return PICK_START

    def _pick(self, t, pose, sure, vx=0.0):
        """Picker open: every picker_step of sideways movement moves the selection one window; a fast flick moves
        it one window only (a habitual swipe must not skip four windows)."""
        c = self.cfg
        if vx < PICK_FLICK / 2:
            self.flicked = False
        if self.flicked:
            self.pick_anchor = self.sx  # the rest of the flick doesn't count
            return None
        self.pick_off = self.pick_off + 1 if sure and pose not in SWIPE_POSES else 0
        if self.pick_off >= PICK_END_FRAMES or t - self.pick_since > PICK_MAX:
            return self._pick_end(t)
        dx = self.sx - self.pick_anchor
        if abs(dx) >= c.picker_step:  # the anchor moves one step at a time: built-in hysteresis
            self.pick_anchor += c.picker_step if dx > 0 else -c.picker_step
            self.flicked = vx > PICK_FLICK
            return PICK_NEXT if dx > 0 else PICK_PREV
        return None

    def _pick_end(self, t):
        self.picking = False
        self.open_still_since = None
        self.last_swipe_t = t          # the fist that closes the picker is not a lock (FIST_AFTER_SWIPE)
        self.engaged_until = -1e9      # lowering the hand afterwards is not a swipe
        self.rested = True
        self.history.clear()
        self.pending = None
        return PICK_DONE

    def _stroke(self, t, x, y, pose, sure, open_):
        """Decide a swipe once its stroke is over. Gesture research splits a movement into
        preparation -> stroke -> retraction; only the stroke counts. A short move the other way
        first (preparation / wind-up) followed by a bigger, faster stroke is just that stroke."""
        cand = self._swipe(t, x, y, pose, sure, open_)
        p = self.pending
        if p is None:
            if not cand:
                return None
            axis = 1 if cand in (RIGHT, LEFT, TAB_RIGHT, TAB_LEFT) else 2
            sign = 1 if cand in (RIGHT, DOWN, TAB_RIGHT) else -1
            h = self.history
            start = sign * self._cand_start[axis]
            pos = sign * (x, y)[axis - 1]
            n = min(3, len(h) - 1)
            v = sign * (h[-1][axis] - h[-1 - n][axis]) / max(h[-1][0] - h[-1 - n][0], 1e-3)
            need = self._cand_need
            if pos - start >= need * EARLY_FIRE:
                return self._fire(t, cand)
            self.pending = {"dir": cand, "axis": axis, "sign": sign, "start": start, "ext": pos, "t_ext": t,
                            "last": (t, sign * (self.sx, self.sy)[axis - 1]), "peak": max(v, 1e-3), "end": None, "turn": None, "bpeak": 0.0,
                            "need": need}
            self.reason = ""
            return None

        pos = p["sign"] * (x, y)[p["axis"] - 1]          # where the hand is
        spos = p["sign"] * (self.sx, self.sy)[p["axis"] - 1]  # 1€-smoothed: for its speed
        lt, lpos = p["last"]
        v = (spos - lpos) / max(t - lt, 1e-3)  # + = still going the swipe's way
        p["last"] = (t, spos)
        if pos > p["ext"]:
            p["ext"], p["t_ext"] = pos, t
        dist, back = p["ext"] - p["start"], p["ext"] - pos
        self.reason = ""
        if p["turn"] is None:
            if dist >= p["need"] * EARLY_FIRE:
                return self._fire(t, p["dir"])
            p["peak"] = max(p["peak"], v)
            if p["end"] is None:
                if v < STROKE_END * p["peak"]:
                    p["end"] = t
            elif v > STROKE_END * p["peak"]:
                p["end"] = None  # it sped up again: same stroke
            # only sideways strokes have wind-ups; up/down keeps its own return rules (minimise then drop the hand)
            if p["axis"] == 1 and back >= TURN_START and (p["end"] is None or t - p["end"] <= REVERSAL_WAIT):
                p["turn"] = t  # a stroke the other way started straight after: it may be the real one
                while self.history and self.history[0][0] < p["t_ext"]:
                    self.history.popleft()
            elif p["end"] is not None and t - p["end"] >= REVERSAL_WAIT:
                return self._fire(t, p["dir"])
            return None

        # contest: the first stroke vs the one coming back. The real swipe is the bigger and faster one;
        # a wind-up is smaller and slower than the swipe, a return usually slower than the swipe.
        bv = -v
        p["bpeak"] = max(p["bpeak"], bv)
        if cand and cand != p["dir"] and _opposite(cand, p["dir"]) and ((back >= dist * WINDUP_RATIO and p["bpeak"] >= 0.85 * p["peak"])
                     or (back >= dist and p["bpeak"] >= 1.2 * p["peak"])):
            return self._fire(t, cand)
        b_over = p["bpeak"] > 0 and bv < STROKE_END * p["bpeak"] and t - p["turn"] > 0.1
        if b_over or t - p["turn"] > self.cfg.swipe_time:
            return self._fire(t, p["dir"])  # the move back was just the hand returning
        return None

    # ------------------------------------------------------------------
    def _hold(self, t, pose, speed):
        """Thumbs up / I-love-you sign held still -> that gesture, once per hold."""
        c = self.cfg
        if pose != self.hold_pose:
            if (self.hold_pose in HOLD_POSES and pose not in HOLD_POSES and pose not in SWIPE_POSES
                    and t - self.hold_seen < HOLD_GRACE):
                return None  # one blurry / unsure frame mid-hold: keep counting
            self.hold_pose, self.hold_since, self.hold_fired = pose, t, False
            self.hold_seen = t
            return None
        self.hold_seen = t
        if pose not in HOLD_POSES or self.hold_fired or speed > c.still_speed * 2:
            if speed > c.still_speed * 2:
                self.hold_since = t
            return None
        if pose == FIST and t - self.last_swipe_t < FIST_AFTER_SWIPE:
            self.hold_since = t  # closing the hand to bring it back after a swipe: not a lock
            return None
        if t - self.hold_since >= c.hold_time * (2 if pose in LONG_HOLD else 1):
            self.hold_fired = True
            self.history.clear()
            return pose
        return None

    def _swipe(self, t, x, y, pose, sure=False, open_=None):
        c = self.cfg
        h = self.history
        h.append((t, x, y, pose, sure, open_))
        while h and t - h[0][0] > c.swipe_time:
            h.popleft()
        if t - self.last_swipe_t < c.cooldown:
            h.clear()  # the rest of the same stroke must not count again
            return None
        if len(h) < 3:
            return None

        # Measure from the last turn: a short move the other way first (wind-up) isn't part of the
        # swipe. Two or more turns in the window is waving (0.6.5).
        seg, turns = _from_last_turn(list(h))
        if turns >= 2:
            self.reason = "wobbly / waving"
            return None
        dx = seg[-1][1] - seg[0][1]
        dy = seg[-1][2] - seg[0][2]
        if abs(dx) >= abs(dy):
            main, cross, axis, need = dx, dy, 1, c.swipe_distance
            direction = RIGHT if dx > 0 else LEFT
        else:
            main, cross, axis, need = dy, dx, 2, c.swipe_distance_vertical * VERTICAL_EXTRA
            direction = DOWN if dy > 0 else UP

        # left/right swipes swing the arm in an arc and the arm drops after: no up/down (minimise /
        # restore) right after a sideways swipe, and no sideways right after up/down
        if self.last_dir and _axis(self.last_dir) != axis and t - self.last_swipe_t < AXIS_SWITCH_TIME[axis - 1]:
            self.reason = "just swiped the other way: wait a moment"
            return None

        # going the other way right after a swipe is usually the hand coming back:
        # it only counts once the hand has paused, and it has to be a bigger, clearer move
        reverse = self.last_dir and _opposite(direction, self.last_dir) and t - self.last_swipe_t < c.return_window
        if reverse and not (axis == 2 and self.rested):
            # up after down (restore after minimise) is a real move once the hand paused: normal size
            need *= c.return_distance_factor

        if abs(main) < need:
            self.reason = f"too short ({abs(main):.2f} of {need:.2f})" if abs(main) > need / 2 else ""
            return None
        if abs(cross) > abs(main) * (min(c.max_cross_ratio, VERTICAL_CROSS) if axis == 2 else c.max_cross_ratio):
            self.reason = "too diagonal"
            return None
        # one clean stroke, not a wave: the path is not much longer than the distance covered
        path = sum(abs(seg[i][axis] - seg[i - 1][axis]) for i in range(1, len(seg)))
        if path > abs(main) * 1.6:
            self.reason = "wobbly / waving"
            return None
        # any change of direction soon after a swipe (hand coming back, arm dropping) needs a pause first
        if (self.last_dir and direction != self.last_dir and t - self.last_swipe_t < c.return_window
                and not self.rested):
            self.reason = "hand coming back (pause first, or close your hand to bring it back)"
            h.clear()
            return None

        # closing the hand moves its centre down a little: that is not a swipe
        if _closing(seg, c.require_open_palm, direction == DOWN):
            self.reason = "hand closing, not a swipe"
            h.clear()
            return None

        # the hand shape during the swipe decides: open = windows, V sign = tabs, anything else = ignored.
        # Blurry frames read as "other", so only a share of the frames needs the shape.
        n_open = sum(s[3] == OPEN for s in seg)
        n_two = sum(s[3] == TWO for s in seg)
        enough = max(2, len(seg) * c.pose_ratio)
        if axis == 1 and n_two >= enough and n_two > n_open:
            direction = TAB_RIGHT if dx > 0 else TAB_LEFT
        elif c.require_open_palm and n_open < enough:
            self.reason = "hand not open"
            return None
        if c.require_open_palm and t > self.engaged_until:
            self.reason = "show an open hand (or V sign) for a moment first"
            return None

        self._cand_need, self._cand_start = need, seg[0]
        self.reason = ""
        return direction  # a candidate: _stroke decides when (and whether) it fires


TURN_MIN = 0.06                 # a change of direction counts as a turn once the hand went back this far


def _from_last_turn(rows):
    """(rows from the last change of direction on the main axis, number of turns). A 3-frame average
    keeps landmark jitter from looking like turns."""
    n = len(rows)
    sm = [(sum(r[1] for r in rows[max(0, i - 1):i + 2]) / len(rows[max(0, i - 1):i + 2]),
           sum(r[2] for r in rows[max(0, i - 1):i + 2]) / len(rows[max(0, i - 1):i + 2])) for i in range(n)]
    best = None
    for a in (0, 1):
        turns, dirn, ext, last = 0, 0, 0, 0
        for i in range(1, n):
            v = sm[i][a]
            if dirn == 0:
                if abs(v - sm[0][a]) >= TURN_MIN:
                    dirn = 1 if v > sm[0][a] else -1
                    ext = i
                elif abs(v - sm[0][a]) > abs(sm[ext][a] - sm[0][a]):
                    ext = i
            elif (v - sm[ext][a]) * dirn > 0:
                ext = i
            elif (sm[ext][a] - v) * dirn >= TURN_MIN:
                turns, last, dirn, ext = turns + 1, ext, -dirn, i
        run = abs(sm[-1][a] - sm[last][a])
        if best is None or run > best[0]:
            best = (run, last, turns)
    _, last, turns = best
    return rows[last:] if n - last >= 3 else rows, turns


def _closing(h, shape_matters=True, downward=True):
    """True if the hand closed (fist) during this stroke: openness dropped a lot, or the
    model is sure the hand is now a fist / other non-swipe shape.

    Closing a fist only moves the palm centre down, so the openness drop counts only for
    downward strokes: lifting the arm tilts the palm and fingers look shorter, which is not a fist."""
    recent = list(h)[-3:]
    if shape_matters and any(s[4] and s[3] not in SWIPE_POSES for s in recent):
        return True
    if not downward:
        return False
    opens = [s[5] for s in h if s[5] is not None]
    return len(opens) >= 2 and max(opens) - opens[-1] > 0.3 * max(opens)


SwipeDetector = GestureDetector  # old name


def _axis(d):
    return 2 if d in (UP, DOWN) else 1


def _opposite(a, b):
    pairs = {RIGHT: LEFT, LEFT: RIGHT, UP: DOWN, DOWN: UP, TAB_RIGHT: TAB_LEFT, TAB_LEFT: TAB_RIGHT}
    return pairs.get(a) == b
