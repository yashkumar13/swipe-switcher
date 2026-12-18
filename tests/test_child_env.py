import sys

from swipe_switcher import system


def test_started_apps_dont_get_the_bundles_libraries(monkeypatch):
    if sys.platform == "win32":
        return
    bundle = "/opt/swipe-switcher/_internal"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", bundle, raising=False)
    monkeypatch.setenv("LD_LIBRARY_PATH", bundle)
    monkeypatch.delenv("LD_LIBRARY_PATH_ORIG", raising=False)
    monkeypatch.setenv("QT_PLUGIN_PATH", bundle + "/PySide6/plugins")
    monkeypatch.setenv("HOME", "/home/max")
    env = system.child_env()
    assert "LD_LIBRARY_PATH" not in env and "QT_PLUGIN_PATH" not in env
    assert env["HOME"] == "/home/max"
    monkeypatch.setenv("LD_LIBRARY_PATH_ORIG", "/usr/local/lib")
    assert system.child_env()["LD_LIBRARY_PATH"] == "/usr/local/lib"


def test_not_bundled_env_untouched(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    monkeypatch.setenv("LD_LIBRARY_PATH", "/x")
    assert system.child_env()["LD_LIBRARY_PATH"] == "/x"
