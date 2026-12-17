import json
import os
import stat

from swipe_switcher import apps, config
from swipe_switcher.actions import Actions


class FakeKeys:
    def __init__(self):
        self.pressed = []

    def combo(self, c):
        self.pressed.append(c)

    def down(self, k): pass
    def up(self, k): pass
    def close(self): pass


def test_profiles_match_defaults():
    assert apps.profile("Chrome", {"title": "Google Chrome"}) is apps.KNOWN["chrome"]
    assert apps.profile("VS Code", {"title": "Visual Studio Code"}) is apps.KNOWN["code"]
    p = apps.profile("Spotify", {"program": "spotify"})
    assert "spotify" in p["procs"] and "spotify.exe" in p["procs"]


def test_v4_config_drops_slots(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    monkeypatch.setattr(config, "config_path", lambda: str(path))
    path.write_text(json.dumps({"version": 4, "cooldown": 0.9, "apps": {
        "VS Code": {"title": "Visual Studio Code", "slot": 1},
        "Chrome": {"title": "Google Chrome", "slot": 2}}}))
    cfg = config.load()
    assert cfg.version == 9 and cfg.cooldown == 0.9
    assert cfg.apps["Chrome"] == {"title": "Google Chrome", "program": "chrome"}
    assert cfg.apps["VS Code"] == {"title": "Visual Studio Code", "program": "code"}


def test_no_taskbar_keys_when_app_missing(tmp_path, monkeypatch):
    """The 0.4.0 bug: no window found -> Win+1 / Win+2 opened Copilot / This PC. Never press slots now."""
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setattr(apps, "running", lambda procs: False)
    cfg = config.Config()
    keys = FakeKeys()
    a = Actions(cfg, keys, "wayland", log=lambda *_: None)
    a.handle("point_up")
    assert not any(k.startswith("super+") for k in keys.pressed)


def test_wayland_starts_program(tmp_path, monkeypatch):
    marker = tmp_path / "started"
    prog = tmp_path / "google-chrome"
    prog.write_text(f"#!/bin/sh\n/usr/bin/env -i /bin/sh -c \"echo > {marker}\"\n")
    prog.chmod(prog.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", str(tmp_path))
    f = apps.AppFocus("wayland", FakeKeys(), "super+up", log=lambda *_: None)
    assert f.bring("Chrome", {"title": "Google Chrome", "program": "chrome"}) == "started"
    import time
    for _ in range(50):
        if marker.exists():
            break
        time.sleep(0.05)
    assert marker.exists()


def test_x11_finds_by_class(monkeypatch):
    monkeypatch.setattr(apps, "x11_windows", lambda: [
        ("0x01", "nautilus.org.gnome.nautilus", "Home"),
        ("0x02", "code.code", "main.py - proj - Visual Studio Code"),
        ("0x03", "google-chrome.google-chrome", "New Tab - Google Chrome"),
    ])
    assert apps.x11_find("Google Chrome", apps.KNOWN["chrome"]["classes"]) == "0x03"
    assert apps.x11_find("Visual Studio Code", apps.KNOWN["code"]["classes"]) == "0x02"
    assert apps.x11_find("Spotify", ("spotify",)) is None


def test_brave_and_other_browsers_known():
    assert apps.profile("Brave", {"title": "Brave", "program": "brave"}) is apps.KNOWN["brave"]
    assert apps.profile("Edge", {"program": "msedge"}) is apps.KNOWN["edge"]
    assert apps.profile("Firefox", {"title": "Mozilla Firefox"}) is apps.KNOWN["firefox"]
    for name, title, prog in apps.PRESETS:
        assert apps.profile(name, {"title": title, "program": prog}) in apps.KNOWN.values()


def test_x11_finds_brave(monkeypatch):
    monkeypatch.setattr(apps, "x11_windows", lambda: [
        ("0x03", "google-chrome.google-chrome", "New Tab - Google Chrome"),
        ("0x04", "brave-browser.brave-browser", "New Tab - Brave"),
    ])
    assert apps.x11_find("Brave", apps.KNOWN["brave"]["classes"]) == "0x04"
    assert apps.x11_find("Google Chrome", apps.KNOWN["chrome"]["classes"]) == "0x03"


def test_v5_config_gets_brave(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    monkeypatch.setattr(config, "config_path", lambda: str(path))
    path.write_text(json.dumps({"version": 5, "gestures": {"love_you": "app:Chrome"},
                                "apps": {"Chrome": {"title": "Google Chrome", "program": "chrome"}}}))
    cfg = config.load()
    assert cfg.apps["Brave"]["program"] == "brave" and cfg.gestures["point_up"] == "app:Chrome"


def test_v7_config_moves_lock_to_fist(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    monkeypatch.setattr(config, "config_path", lambda: str(path))
    path.write_text(json.dumps({"version": 7, "gestures": {"thumbs_down": "lock_screen", "love_you": "app:Brave"}}))
    cfg = config.load()
    assert cfg.gestures["fist"] == "lock_screen" and cfg.gestures["thumbs_down"] == "none"
    assert cfg.gestures["point_up"] == "app:Brave" and cfg.gestures["love_you"] == "none"


def test_pointing_up_opens_the_browser():
    from swipe_switcher.gestures import POINT_UP, resolve_pose
    assert resolve_pose("Pointing_Up", 0.8, "other") == (POINT_UP, True)
    assert config.Config().gestures["point_up"] == "app:Chrome"
