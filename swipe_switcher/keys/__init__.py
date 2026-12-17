"""Key presses on every platform. Keys are named like "alt", "ctrl", "shift", "super", "tab",
"up", "pageup", "f10" or a single letter; combos are written "ctrl+alt+d"."""

import os
import sys
import time

NAMED = ("alt", "ctrl", "shift", "super", "tab", "up", "pageup", "f10")
LETTERS = tuple("abcdefghijklmnopqrstuvwxyz0123456789")


def session_kind():
    if sys.platform == "win32":
        return "windows"
    if sys.platform.startswith("linux"):
        if os.environ.get("XDG_SESSION_TYPE") == "wayland" or os.environ.get("WAYLAND_DISPLAY"):
            return "wayland"
        return "x11"
    return "other"


def get_backend():
    if session_kind() == "wayland":
        from .uinput_backend import UInputBackend
        return UInputBackend()
    from .pynput_backend import PynputBackend  # Windows (SendInput) and X11 (XTest)
    return PynputBackend()


class Keys:
    """Press, release, tap and combos on top of a backend that only knows down(name) / up(name)."""

    def __init__(self, backend):
        self.b = backend
        self.held = set()

    def down(self, name):
        self.b.down(name)
        self.held.add(name)

    def up(self, name):
        self.b.up(name)
        self.held.discard(name)

    def combo(self, spec):
        """Press e.g. "ctrl+shift+tab": hold the keys in order, release in reverse."""
        names = [k.strip().lower() for k in spec.split("+") if k.strip()]
        for n in names:
            self.down(n)
            time.sleep(0.015)
        for n in reversed(names):
            self.up(n)

    def release_all(self):
        for n in list(self.held):
            self.up(n)

    def close(self):
        self.release_all()  # never leave a key stuck down
        self.b.close()
