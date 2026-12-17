"""Windows (SendInput) and Linux X11 (XTest) through pynput."""

from pynput.keyboard import Controller, Key, KeyCode

_NAMED = {"alt": Key.alt_l, "ctrl": Key.ctrl_l, "shift": Key.shift_l, "super": Key.cmd,
          "tab": Key.tab, "up": Key.up, "pageup": Key.page_up, "f10": Key.f10}


def _key(name):
    if name in _NAMED:
        return _NAMED[name]
    if len(name) == 1:
        return KeyCode.from_char(name)
    raise ValueError(f"Unknown key: {name}")


class PynputBackend:
    def __init__(self):
        self.kb = Controller()

    def down(self, name):
        self.kb.press(_key(name))

    def up(self, name):
        self.kb.release(_key(name))

    def close(self):
        pass
