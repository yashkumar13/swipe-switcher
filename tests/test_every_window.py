"""Ubuntu/GNOME: the app itself makes Alt+Tab go through every window (owner: no terminal commands)."""
from swipe_switcher import actions
from swipe_switcher.config import Config


def fake_gnome(monkeypatch, current):
    calls = []

    class R:
        def __init__(self, out=""):
            self.stdout, self.returncode = out, 0

    def run(cmd, **kw):
        calls.append(cmd)
        if cmd[1] == "get":
            return R(current.get(cmd[3], "@as []"))
        if cmd[1] == "set":
            current[cmd[3]] = cmd[4]
        if cmd[1] == "reset":
            current.pop(cmd[3], None)
        return R()

    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "ubuntu:GNOME")
    monkeypatch.setattr(actions.shutil, "which", lambda name: "/usr/bin/" + name)
    monkeypatch.setattr(actions.subprocess, "run", run)
    return calls


def test_app_switches_alt_tab_to_every_window_once(monkeypatch):
    state = {}
    calls = fake_gnome(monkeypatch, state)
    assert actions.gnome_every_window(True, log=lambda *_: None)
    assert state["switch-windows"] == "['<Alt>Tab']" and state["switch-applications"] == "['<Super>Tab']"
    sets = [c for c in calls if c[1] == "set"]
    assert len(sets) == 4
    assert not actions.gnome_every_window(True, log=lambda *_: None)  # already done: nothing more
    assert len([c for c in calls if c[1] == "set"]) == 4


def test_turning_it_off_gives_back_gnomes_defaults(monkeypatch):
    state = {"switch-windows": "['<Alt>Tab']"}
    calls = fake_gnome(monkeypatch, state)
    assert actions.gnome_every_window(False, log=lambda *_: None)
    assert [c[3] for c in calls if c[1] == "reset"] == [n for n, _ in actions.SWITCH_KEYS]
    assert not actions.gnome_every_window(False, log=lambda *_: None)


def test_not_gnome_or_windows_is_never_touched(monkeypatch):
    calls = fake_gnome(monkeypatch, {})
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "KDE")
    assert not actions.gnome_every_window(True, log=lambda *_: None)
    actions.Actions(Config(), None, "windows", log=lambda *_: None)
    assert calls == []


def test_engine_start_on_ubuntu_applies_it_unless_turned_off(monkeypatch):
    state = {}
    fake_gnome(monkeypatch, state)
    actions.Actions(Config(every_window=False), None, "wayland", log=lambda *_: None)
    assert "switch-windows" not in state
    actions.Actions(Config(), None, "wayland", log=lambda *_: None)
    assert state["switch-windows"] == "['<Alt>Tab']"
