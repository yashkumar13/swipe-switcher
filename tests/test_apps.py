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


# ---- 0.6.0: switch to the open window, or open a new one -----------------------------------
class Started(list):
    def __call__(self, cmd, **kw):
        self.append(cmd)


def wayland(monkeypatch, is_running, slot):
    started = Started()
    monkeypatch.setattr(apps, "running", lambda procs: is_running)
    monkeypatch.setattr(apps, "dock_slot", lambda p: slot)
    monkeypatch.setattr(apps, "find_program", lambda p, app: ["/usr/bin/google-chrome"])
    monkeypatch.setattr(apps.subprocess, "Popen", started)
    monkeypatch.setattr(apps.sys, "platform", "linux")
    monkeypatch.setattr(apps.time, "sleep", lambda s: None)
    keys = FakeKeys()
    f = apps.AppFocus("wayland", keys, "super+up", log=lambda *a: None)
    f.xwayland = False
    return f, keys, started


def test_wayland_open_app_is_switched_to_through_the_dock(monkeypatch):
    f, keys, started = wayland(monkeypatch, True, 2)
    assert f.bring("Chrome", {"program": "chrome"}) == "focused"
    # 0.6.2, owner's request: only bring it to the front. Ubuntu's Super+Up toggles, so it un-maximised windows
    assert keys.pressed == ["super+2"] and started == []


def test_wayland_open_but_not_pinned_does_not_open_a_second_window(monkeypatch):
    f, keys, started = wayland(monkeypatch, True, 0)
    assert f.bring("Chrome", {"program": "chrome"}) is None
    assert started == [] and "pin Chrome" in f.note


def test_wayland_not_running_starts_it(monkeypatch):
    f, keys, started = wayland(monkeypatch, False, 2)
    assert f.bring("Chrome", {"program": "chrome"}) == "started"
    assert started == [["/usr/bin/google-chrome"]]


def test_new_window_mode_always_opens_a_new_window(monkeypatch):
    f, keys, started = wayland(monkeypatch, True, 2)
    assert f.bring("Chrome", {"program": "chrome", "mode": "new"}) == "started"
    assert started == [["/usr/bin/google-chrome", "--new-window"]] and keys.pressed == []


def test_x11_new_window_mode_skips_the_open_window(monkeypatch):
    started = Started()
    monkeypatch.setattr(apps, "x11_windows", lambda: [("0x1", "google-chrome.google-chrome", "Chrome")])
    monkeypatch.setattr(apps, "find_program", lambda p, app: ["/usr/bin/google-chrome"])
    monkeypatch.setattr(apps.subprocess, "Popen", started)
    monkeypatch.setattr(apps.sys, "platform", "linux")
    monkeypatch.setattr(apps.threading, "Thread", lambda **kw: type("T", (), {"start": lambda self: None})())
    f = apps.AppFocus("x11", FakeKeys(), "super+up", log=lambda *a: None)
    f.wmctrl = True
    assert f.bring("Chrome", {"program": "chrome", "mode": "new"}) == "started"
    assert started == [["/usr/bin/google-chrome", "--new-window"]]
    focused = []
    monkeypatch.setattr(apps, "x11_focus", focused.append)
    assert f.bring("Chrome", {"program": "chrome"}) == "focused" and focused == ["0x1"]


def test_dock_position_from_gnome_favorites():
    fav = "['org.gnome.Nautilus.desktop', 'google-chrome.desktop', 'code.desktop']"
    assert apps.slot_in(fav, apps.KNOWN["chrome"]["desktop"]) == 2
    assert apps.slot_in(fav, apps.KNOWN["code"]["desktop"]) == 3
    assert apps.slot_in("@as []", apps.KNOWN["brave"]["desktop"]) == 0
    assert apps.slot_in("garbage", apps.KNOWN["brave"]["desktop"]) == 0
    snap = "['firefox_firefox.desktop', 'code_code.desktop']"
    assert apps.slot_in(snap, apps.KNOWN["code"]["desktop"]) == 2


# ---- 0.6.1: VS Code pinned but the gesture did nothing ---------------------------------------
def test_dock_position_skips_pinned_apps_that_are_not_installed():
    """GNOME keeps uninstalled apps in favorite-apps but the dock doesn't show them, so Super+N
    counts only the shown ones. Counting the missing one sent VS Code's Super+N to an empty slot."""
    fav = "['firefox.desktop', 'rhythmbox.desktop', 'google-chrome.desktop', 'code.desktop']"
    installed = lambda d: d != "rhythmbox.desktop"
    assert apps.slot_in(fav, apps.KNOWN["chrome"]["desktop"], installed) == 2
    assert apps.slot_in(fav, apps.KNOWN["code"]["desktop"], installed) == 3
    many = "[" + ", ".join(f"'gone{i}.desktop'" for i in range(12)) + ", 'code.desktop']"
    assert apps.slot_in(many, apps.KNOWN["code"]["desktop"], lambda d: d == "code.desktop") == 1
    assert apps.slot_in(many, apps.KNOWN["code"]["desktop"]) == 0          # 13th shown: no Super key


def test_dock_slot_reads_desktop_files(tmp_path, monkeypatch):
    import subprocess
    share = tmp_path / "share"
    (share / "applications").mkdir(parents=True)
    for d in ("firefox.desktop", "org.gnome.Nautilus.desktop", "code.desktop"):
        (share / "applications" / d).write_text("[Desktop Entry]\n")
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "ubuntu:GNOME")
    monkeypatch.setenv("XDG_DATA_DIRS", str(share))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(apps, "EXTRA_APP_DIRS", ())
    out = "['firefox.desktop', 'org.gnome.Nautilus.desktop', 'libreoffice-writer.desktop', 'code.desktop']\n"
    monkeypatch.setattr(apps.subprocess, "run", lambda cmd, **k: subprocess.CompletedProcess(cmd, 0, out, ""))
    assert apps.dock_slot(apps.KNOWN["code"]) == 3


def test_finished_launcher_is_not_a_running_app(tmp_path):
    """/usr/bin/code is a script: once it has started VS Code it exits and stays a zombie until
    reaped. That dead process made the app think VS Code was still open, so it never started it."""
    import subprocess
    import sys
    import time
    if not sys.platform.startswith("linux"):
        return
    prog = tmp_path / "fakeapp-zz"
    prog.write_text("#!/bin/sh\nexit 0\n")
    prog.chmod(prog.stat().st_mode | stat.S_IEXEC)
    p = subprocess.Popen([str(prog)])
    try:
        for _ in range(100):
            with open(f"/proc/{p.pid}/stat") as f:
                if f.read().rsplit(")", 1)[1].split()[0] == "Z":
                    break
            time.sleep(0.02)
        assert not apps.running(("fakeapp-zz",))
    finally:
        p.wait()


# ---- 0.6.4: VS Code pinned, but "pin VS Code to your dock" -----------------------------------
def test_pinned_app_found_by_what_its_launcher_runs(tmp_path, monkeypatch):
    """The pinned entry's file name isn't always code.desktop: match on the program it starts."""
    import subprocess
    apps_dir = tmp_path / "share" / "applications"
    apps_dir.mkdir(parents=True)
    (apps_dir / "firefox.desktop").write_text("[Desktop Entry]\nExec=firefox %u\n")
    (apps_dir / "visual-studio-code.desktop").write_text(
        "[Desktop Entry]\nName=Visual Studio Code\nExec=/usr/share/code/code --unity-launch %F\n"
        "[Desktop Action new-empty-window]\nExec=/usr/share/code/code --new-window %F\n")
    (apps_dir / "vscode-snap.desktop").write_text(
        "[Desktop Entry]\nExec=env BAMF_DESKTOP_FILE_HINT=/x.desktop /snap/bin/code --force-user-env %F\n")
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "ubuntu:GNOME")
    monkeypatch.setenv("XDG_DATA_DIRS", str(tmp_path / "share"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(apps, "EXTRA_APP_DIRS", ())
    for fav, slot in (("['firefox.desktop', 'visual-studio-code.desktop']", 2),
                      ("['vscode-snap.desktop']", 1),
                      ("['firefox.desktop']", 0)):
        monkeypatch.setattr(apps.subprocess, "run",
                            lambda cmd, out=fav, **k: subprocess.CompletedProcess(cmd, 0, out + "\n", ""))
        assert apps.dock_slot(apps.KNOWN["code"]) == slot, fav
    assert apps.dock_slot(apps.KNOWN["chrome"]) == 0                # firefox's launcher isn't Chrome
