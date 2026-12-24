"""What gestures do. The gesture -> action mapping lives in the config ("gestures").

Actions:
  next_window / prev_window   Alt+Tab / Alt+Shift+Tab (quick swipes in a row keep Alt held)
  next_tab / prev_tab         Ctrl+Tab / Ctrl+Shift+Tab
  minimize_all / restore_all  hide every window / bring them all back
  lock_screen                 lock the computer (like Windows+L)
  app:<name>                  bring that app (from "apps") to the front, maximised; start it if needed
  keys:<combo>                press any shortcut, e.g. keys:ctrl+shift+t
  none                        do nothing

Window picker events (not in the mapping; on while cfg.palm_picker): pick_start holds Alt and opens the
system's Alt+Tab switcher on the current window, pick_next / pick_prev move the selection (Tab / Shift+Tab),
pick_done lets go of Alt, which switches to the selected window. Same keys on Windows, X11 and Wayland.
"""

import os
import re
import shutil
import subprocess
import time

from .apps import AppFocus
from .system import child_env

# Linux desktops: (show desktop, maximise window). GNOME is read from its settings instead.
DESKTOP_KEYS = {
    "kde": ("super+d", "super+pageup"),
    "cinnamon": ("super+d", "super+up"),
    "xfce": ("ctrl+alt+d", "alt+f10"),
    "mate": ("ctrl+alt+d", "alt+f10"),
    "gnome": ("super+d", "super+up"),
}
GNOME_LIKE = ("gnome", "ubuntu", "unity", "pop", "budgie")
ACTIONS = ("next_window", "prev_window", "next_tab", "prev_tab", "minimize_all", "restore_all", "lock_screen", "none")


def gnome_binding(name):
    """GNOME's shortcut for e.g. "show-desktop" as "super+d", "" if none is set, None if unknown."""
    try:
        out = subprocess.run(["gsettings", "get", "org.gnome.desktop.wm.keybindings", name],
                             capture_output=True, text=True, timeout=3, env=child_env()).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    accels = re.findall(r"'([^']+)'", out)
    return accel_to_combo(accels[0]) if accels else ""


SWITCH_KEYS = (("switch-windows", "['<Alt>Tab']"), ("switch-windows-backward", "['<Shift><Alt>Tab']"),
               ("switch-applications", "['<Super>Tab']"), ("switch-applications-backward", "['<Shift><Super>Tab']"))


def gnome_every_window(on, log=print):
    """GNOME's Alt+Tab groups windows by app. on: Alt+Tab goes through every window (apps move to Super+Tab), so
    swipes and the window picker reach each window. off: back to GNOME's defaults. Only touches GNOME, only when
    needed; returns True if it changed something."""
    desk = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
    if not any(g in desk for g in GNOME_LIKE) or not shutil.which("gsettings"):
        return False
    every = gnome_binding("switch-windows") == "alt+tab"
    if every == on:
        return False
    schema = "org.gnome.desktop.wm.keybindings"
    for name, value in SWITCH_KEYS:
        cmd = ["gsettings", "set", schema, name, value] if on else ["gsettings", "reset", schema, name]
        try:
            subprocess.run(cmd, capture_output=True, timeout=3, env=child_env())
        except (OSError, subprocess.SubprocessError):
            return False
    log("Alt+Tab now shows every window (apps: Super+Tab)" if on else "Alt+Tab back to GNOME's default (apps)")
    return True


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
        self.picking = False
        self.last_switch = 0.0
        self.minimized = False
        self.wmctrl = kind == "x11" and shutil.which("wmctrl") is not None
        if kind in ("x11", "wayland"):
            self.show_keys, self.max_keys = self._linux_keys()
            if getattr(cfg, "every_window", False):
                gnome_every_window(True, log)
        else:
            self.show_keys, self.max_keys = "super+d", "super+up"
        self.focus = AppFocus(kind, keys, self.max_keys, log)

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
        self.note = ""
        if gesture.startswith("pick_"):
            self._pick(gesture)
            return "window_picker"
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
        elif action == "lock_screen":
            self._lock()
        elif action.startswith("app:"):
            self._focus_app(action[4:])
        elif action.startswith("keys:"):
            self._combo(f"Keys {action[5:]}", action[5:])
        return action

    def tick(self):
        """Call every frame: lets go of Alt once you stop swiping, so the chosen window comes forward."""
        if self.alt_held and not self.picking and time.monotonic() - self.last_switch > self.cfg.hold_alt_for:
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

    def _pick(self, event):
        if event == "pick_start":
            self.log("Window picker open")
            self.picking = True
            if self.keys and not self.alt_held:
                # Alt+Tab opens the switcher on the previous window, Shift+Tab goes back to this one:
                # letting go without moving changes nothing. Right after a swipe Alt is still down and the
                # switcher is open: carry on from the window the swipe picked.
                self.keys.down("alt")
                self.alt_held = True
                self.keys.combo("tab")
                self.keys.combo("shift+tab")
        elif event in ("pick_next", "pick_prev") and self.picking:
            if self.keys:
                self.keys.combo("tab" if event == "pick_next" else "shift+tab")
        elif event == "pick_done":
            self.log("Window picked")
            self.picking = False
            self._let_go_alt()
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
        if self.focus.bring(name, app):
            self.minimized = False
        self.note = self.focus.note

    def _lock(self):
        """Windows+L. Windows ignores a faked Win+L, so call its lock function; Linux asks the session."""
        self._let_go_alt()
        self.log("Lock screen")
        if not self.keys:
            return
        if self.kind == "windows":
            import ctypes
            ctypes.windll.user32.LockWorkStation()
            return
        for cmd in (["loginctl", "lock-session"], ["xdg-screensaver", "lock"]):
            if shutil.which(cmd[0]):
                try:
                    if subprocess.run(cmd, capture_output=True, timeout=5, env=child_env()).returncode == 0:
                        return
                except (OSError, subprocess.SubprocessError):
                    pass
        self.keys.combo("super+l")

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
            subprocess.run(["wmctrl", "-k", "on" if on else "off"], check=False, env=child_env())
        else:
            self.keys.combo(self.show_keys)  # Linux show-desktop shortcuts toggle too

