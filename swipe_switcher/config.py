"""Settings with defaults, stored as JSON in the user's config folder."""

from .brand import APP_ID, WIN_DIR
import dataclasses
import json
import os
import sys


@dataclasses.dataclass
class Config:
    version: int = 9                  # bump when defaults change: older files are replaced
    camera: int = 0
    frame_width: int = 640
    frame_height: int = 480
    fps: int = 30
    process_width: int = 480          # hand model runs on a frame this wide (smaller = faster)
    swipe_distance: float = 0.20      # left/right: hand travels this share of the frame width...
    swipe_distance_vertical: float = 0.20  # up/down: this share of the frame height...
    swipe_time: float = 0.60          # ...within this many seconds
    max_cross_ratio: float = 0.6      # sideways drift may be at most 60% of the swipe distance
    settle_time: float = 0.15         # hand must be in view this long before a swipe counts
    cooldown: float = 0.5             # seconds between two swipes
    return_window: float = 2.0        # after a swipe, the opposite direction is treated as "hand coming back"...
    return_distance_factor: float = 1.5  # ...and only counts if the hand paused first and moves 1.5x as far
    still_speed: float = 0.25         # hand moving slower than this (picture widths per second) = still
    rest_time: float = 0.3            # pause this long to "re-arm" after a swipe
    engage_frames: int = 3            # open hand / V sign recognised this many frames in a row...
    engage_window: float = 1.2        # ...allows swipes for this long (shows you mean it)
    min_gesture_score: float = 0.5    # how sure the hand-shape model must be
    hold_time: float = 0.5            # hold thumbs up / "I love you" sign this long to pop up its app
    min_hand_size: float = 0.12       # ignore hands smaller than this share of the picture (people far away)
    require_open_palm: bool = True    # only count swipes made with an open hand (or a V sign for tabs)
    pose_ratio: float = 0.35          # share of the swipe's frames that must show that hand shape
    lost_grace: float = 0.3           # tracker may lose the hand this long mid-swipe (motion blur)
    hold_alt_for: float = 1.0         # keep Alt down this long after a swipe, to chain swipes
    palm_picker: bool = True          # hold an open hand still: window picker (Alt+Tab stays open, move to pick)
    picker_hold: float = 0.8          # ...held still this long (longer than the pause before a swipe)
    picker_step: float = 0.07         # move the hand this share of the frame width to pick the next window
    palm_only: bool = True            # ignore an open hand / V sign showing the back of the hand
    every_window: bool = True         # Ubuntu/GNOME: Alt+Tab shows every window, not apps (the app sets it)
    check_updates: bool = True        # look for a newer version on GitHub when the app opens
    idle_after: float = 5.0           # no hand this long -> check the camera less often
    idle_fps: int = 8
    # Linux only: override the desktop's shortcuts, e.g. "super+d", "ctrl+alt+d", "super+up". Empty = auto.
    show_desktop_keys: str = ""
    maximize_keys: str = ""
    # what each gesture does. Actions: next_window, prev_window, next_tab, prev_tab, minimize_all,
    # restore_all, app:<name from "apps">, keys:<combo e.g. ctrl+shift+t>, none
    gestures: dict = dataclasses.field(default_factory=lambda: {
        "right": "next_window", "left": "prev_window",
        "down": "minimize_all", "up": "restore_all",
        "tab_right": "next_tab", "tab_left": "prev_tab",
        "thumbs_up": "app:VS Code", "point_up": "app:Chrome", "love_you": "none",
        "thumbs_down": "none", "fist": "lock_screen",
    })
    # apps that gestures can bring to the front (maximised), or start if they aren't running.
    # "title": part of its window title. "program": how to start it ("chrome", "code" or a full path).
    # "slot" (optional): its taskbar / dock position, only used on Linux Wayland when it's already open.
    apps: dict = dataclasses.field(default_factory=lambda: {
        "VS Code": {"title": "Visual Studio Code", "program": "code"},
        "Chrome": {"title": "Google Chrome", "program": "chrome"},
        "Brave": {"title": "Brave", "program": "brave"},
    })


def log_path():
    """What the app did (gestures, apps started, errors), next to the settings file."""
    return os.path.join(os.path.dirname(config_path()), "swipe-switcher.log")


class FileLog:
    """log(text): append a timed line to log_path(). Starts fresh once it passes 1 MB. Never raises."""

    def __init__(self, path=None, limit=1_000_000):
        self.path, self.limit = path or log_path(), limit

    def __call__(self, *parts):
        import time
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            mode = "w" if os.path.exists(self.path) and os.path.getsize(self.path) > self.limit else "a"
            with open(self.path, mode, encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(str(p) for p in parts) + "\n")
        except OSError:
            pass


def config_path():
    if sys.platform == "win32":
        base = os.environ.get("APPDATA", os.path.expanduser("~"))
        return os.path.join(base, WIN_DIR, "config.json")
    base = os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config"))
    return os.path.join(base, APP_ID, "config.json")


def load():
    path = config_path()
    cfg = Config()
    data = None
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            if data.get("version", 1) == 4:
                data = _from_v4(data)
            if data.get("version", 1) == 5:
                data.setdefault("apps", {}).setdefault("Brave", {"title": "Brave", "program": "brave"})
                data["version"] = 6
            if data.get("version", 1) == 6:
                data.setdefault("gestures", {}).setdefault("thumbs_down", "lock_screen")
                data["version"] = 7
            if data.get("version", 1) == 7:
                g = data.setdefault("gestures", {})
                if g.get("thumbs_down") == "lock_screen":
                    g["thumbs_down"] = "none"   # lock moved to the fist
                g.setdefault("fist", "lock_screen")
                data["version"] = 8
            if data.get("version", 1) == 8:
                g = data.setdefault("gestures", {})
                if "point_up" not in g:  # the browser moves from the love-you sign to pointing up
                    g["point_up"] = g.get("love_you", "app:Chrome")
                    g["love_you"] = "none"
                data["version"] = 9
            if data.get("version", 1) >= Config.version:
                known = {f.name for f in dataclasses.fields(Config)}
                cfg = Config(**{k: v for k, v in data.items() if k in known})
            else:
                data = None  # old defaults: replace the file
        except (OSError, ValueError, TypeError, AttributeError) as e:
            print(f"Config file ignored ({e}): {path}")
    if data is None:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(dataclasses.asdict(cfg), f, indent=2)
        except OSError:
            pass
    return cfg


def _from_v4(data):
    """0.4.0 configs: keep the user's settings, but drop the taskbar slots (Win+1/Win+2 opened
    whatever is pinned there, e.g. Copilot or This PC) and add how to start the two default apps."""
    starts = {"VS Code": "code", "Chrome": "chrome"}
    for name, app in (data.get("apps") or {}).items():
        if isinstance(app, dict):
            app.pop("slot", None)
            if name in starts:
                app.setdefault("program", starts[name])
    data["version"] = 5
    return data


def save(cfg):
    path = config_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dataclasses.asdict(cfg), f, indent=2)
    os.replace(tmp, path)
