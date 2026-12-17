"""What gestures do. The gesture -> action mapping lives in the config ("gestures").

Actions:
  next_window / prev_window   Alt+Tab / Alt+Shift+Tab (quick swipes in a row keep Alt held)
  next_tab / prev_tab         Ctrl+Tab / Ctrl+Shift+Tab
  minimize_all / restore_all  hide every window / bring them all back
  app:<name>                  bring that app (from "apps") to the front, maximised
  keys:<combo>                press any shortcut, e.g. keys:ctrl+shift+t
  none                        do nothing
"""

import os
import re
import shutil
import subprocess
import sys
import time

# Linux desktops: (show desktop, maximise window). GNOME is read from its settings instead.
DESKTOP_KEYS = {
    "kde": ("super+d", "super+pageup"),
    "cinnamon": ("super+d", "super+up"),
    "xfce": ("ctrl+alt+d", "alt+f10"),
    "mate": ("ctrl+alt+d", "alt+f10"),
    "gnome": ("super+d", "super+up"),
}
GNOME_LIKE = ("gnome", "ubuntu", "unity", "pop", "budgie")
ACTIONS = ("next_window", "prev_window", "next_tab", "prev_tab", "minimize_all", "restore_all", "none")


def gnome_binding(name):
    """GNOME's shortcut for e.g. "show-desktop" as "super+d", "" if none is set, None if unknown."""
    try:
        out = subprocess.run(["gsettings", "get", "org.gnome.desktop.wm.keybindings", name],
                             capture_output=True, text=True, timeout=3).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    accels = re.findall(r"'([^']+)'", out)
    return accel_to_combo(accels[0]) if accels else ""


def accel_to_combo(accel):
    """GTK accelerator "<Super>d" / "<Primary><Alt>Page_Up" -> "super+d" / "ctrl+alt+pageup"."""
    mods = {"super": "super", "primary": "ctrl", "control": "ctrl", "ctrl": "ctrl", "alt": "alt", "shift": "shift"}
    parts = [mods.get(m.lower(), m.lower()) for m in re.findall(r"<([^>]+)>", accel)]
    key = re.sub(r"<[^>]+>", "", accel).lower().replace("_", "")
    return "+".join(parts + [key])


class Actions:
    def __init__(self, cfg, keys, kind, log=print):
        self.cfg = cfg
        self.keys = keys  # keys.Keys, or None for --dry-run
        self.kind = kind
        self.log = log
        self.alt_held = False
        self.last_switch = 0.0
        self.minimized = False
        self.wmctrl = kind == "x11" and shutil.which("wmctrl") is not None
        if kind in ("x11", "wayland"):
            self.show_keys, self.max_keys = self._linux_keys()
        else:
            self.show_keys, self.max_keys = "super+d", "super+up"

    # ---- setup -------------------------------------------------------------
    def _linux_keys(self):
        desk = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
        show, mx = DESKTOP_KEYS["gnome"]
        for name, pair in DESKTOP_KEYS.items():
            if name in desk:
                show, mx = pair
        if any(g in desk for g in GNOME_LIKE):
            gs = gnome_binding("show-desktop")
            if gs:
                show = gs
            elif gs == "" and not self.wmctrl:
                self.log("!! GNOME has no 'hide all windows' shortcut, so swipe down/up can't work. Fix once with:\n"
                         "   gsettings set org.gnome.desktop.wm.keybindings show-desktop \"['<Super>d']\"")
            gm = gnome_binding("maximize")
            if gm:
                mx = gm
        return self.cfg.show_desktop_keys or show, self.cfg.maximize_keys or mx

    def describe(self):
        if self.kind == "windows":
            return "minimise all: Win+D"
        if self.wmctrl:
            return "minimise all / apps: wmctrl"
        return f"minimise all: {self.show_keys}, maximise: {self.max_keys}"

    def check(self):
        """Problems in the gesture mapping, as text lines (empty = all good)."""
        problems = []
        for gesture, action in self.cfg.gestures.items():
            if action.startswith("app:"):
                if action[4:] not in self.cfg.apps:
                    problems.append(f'"{gesture}": app "{action[4:]}" is not in "apps"')
            elif not action.startswith("keys:") and action not in ACTIONS:
                problems.append(f'"{gesture}": unknown action "{action}"')
        return problems

    # ---- gestures ----------------------------------------------------------
    def handle(self, gesture):
        action = self.cfg.gestures.get(gesture, "none")
        if action == "next_window":
            self._switch(True)
        elif action == "prev_window":
            self._switch(False)
        elif action == "next_tab":
            self._combo("Next tab", "ctrl+tab")
        elif action == "prev_tab":
            self._combo("Previous tab", "ctrl+shift+tab")
        elif action == "minimize_all":
            self._minimize_all()
        elif action == "restore_all":
            self._restore_all()
        elif action.startswith("app:"):
            self._focus_app(action[4:])
        elif action.startswith("keys:"):
            self._combo(f"Keys {action[5:]}", action[5:])
        return action

    def tick(self):
        """Call every frame: lets go of Alt once you stop swiping, so the chosen window comes forward."""
        if self.alt_held and time.monotonic() - self.last_switch > self.cfg.hold_alt_for:
            self._let_go_alt()

    def close(self):
        if self.keys:
            self.keys.close()

    # ---- the actions -------------------------------------------------------
    def _switch(self, forward):
        self.log("Next window" if forward else "Previous window")
        if not self.keys:
            return
        if not self.alt_held:
            self.keys.down("alt")
            self.alt_held = True
        self.keys.combo("tab" if forward else "shift+tab")
        self.last_switch = time.monotonic()

    def _combo(self, text, combo):
        self.log(text)
        self._let_go_alt()
        if self.keys:
            self.keys.combo(combo)

    def _minimize_all(self):
        self._let_go_alt()
        if self.minimized:
            self.log("Already minimised (swipe up to bring them back)")
            return
        self.log("Minimise all")
        self._show_desktop(True)
        self.minimized = True

    def _restore_all(self):
        self._let_go_alt()
        if not self.minimized:
            self.log("Nothing to bring back")
            return
        self.log("Bring all windows back")
        self._show_desktop(False)
        self.minimized = False

    def _focus_app(self, name):
        self._let_go_alt()
        app = self.cfg.apps.get(name)
        if not app:
            self.log(f'App "{name}" is not in the config')
            return
        self.log(f"Bring up {name}")
        if not self.keys:
            return
        title, slot = app.get("title", name), app.get("slot")
        if self.kind == "windows" and _win_focus(title, self.keys):
            pass
        elif self.wmctrl and subprocess.run(["wmctrl", "-a", title], check=False).returncode == 0:
            subprocess.run(["wmctrl", "-r", ":ACTIVE:", "-b", "add,maximized_vert,maximized_horz"], check=False)
        elif slot:
            # taskbar / dock position: Super+N opens that app or brings its window forward
            self.keys.combo(f"super+{slot}")
            time.sleep(0.25)
            self.keys.combo(self.max_keys)
        else:
            self.log(f"   couldn't find a window titled '{title}' and no dock slot is set")
            return
        self.minimized = False

    def _let_go_alt(self):
        if self.alt_held:
            if self.keys:
                self.keys.up("alt")
            self.alt_held = False

    def _show_desktop(self, on):
        if not self.keys:
            return
        if self.kind == "windows":
            self.keys.combo("super+d")  # toggles: press again to bring the windows back
        elif self.wmctrl:
            subprocess.run(["wmctrl", "-k", "on" if on else "off"], check=False)
        else:
            self.keys.combo(self.show_keys)  # Linux show-desktop shortcuts toggle too


def _win_focus(title_part, keys):
    """Windows: find a visible window whose title contains title_part, maximise it, bring it to the front."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            if n:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                if title_part.lower() in buf.value.lower():
                    found.append(hwnd)
                    return False
        return True

    user32.EnumWindows(each, 0)
    if not found:
        return False
    hwnd = found[0]
    keys.combo("alt")  # Windows only lets the app that last had input change the front window
    user32.ShowWindow(hwnd, 3)  # SW_MAXIMIZE (also restores a minimised window)
    user32.SetForegroundWindow(hwnd)
    return True
