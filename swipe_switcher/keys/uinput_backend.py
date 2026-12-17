"""Linux Wayland: a virtual keyboard through /dev/uinput (Wayland blocks normal fake key presses).

Needs write access to /dev/uinput once: run linux-setup.sh, then log out and back in.
"""

import time

from evdev import UInput, ecodes as e
from evdev.uinput import UInputError

from . import LETTERS

_CODES = {"alt": e.KEY_LEFTALT, "ctrl": e.KEY_LEFTCTRL, "shift": e.KEY_LEFTSHIFT, "super": e.KEY_LEFTMETA,
          "tab": e.KEY_TAB, "up": e.KEY_UP, "pageup": e.KEY_PAGEUP, "f10": e.KEY_F10}
_CODES.update({c: getattr(e, "KEY_" + c.upper()) for c in LETTERS})


class UInputBackend:
    def __init__(self):
        try:
            self.ui = UInput({e.EV_KEY: list(_CODES.values())}, name="swipe-switcher")
        except (PermissionError, OSError, UInputError) as err:
            raise SystemExit(
                f"Can't open /dev/uinput ({err}).\n"
                "Run once:  sudo ./linux-setup.sh   then log out and back in.") from err
        time.sleep(0.5)  # let the desktop notice the new keyboard

    def _send(self, name, value):
        if name not in _CODES:
            raise ValueError(f"Unknown key: {name}")
        self.ui.write(e.EV_KEY, _CODES[name], value)
        self.ui.syn()

    def down(self, name):
        self._send(name, 1)

    def up(self, name):
        self._send(name, 0)

    def close(self):
        self.ui.close()
