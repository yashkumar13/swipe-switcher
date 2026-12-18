"""The beta build must never share files, names or locks with the normal app, so both can be installed."""
import os

from swipe_switcher import brand, config, system


def test_beta_uses_its_own_settings_autostart_and_menu_entry(monkeypatch, tmp_path):
    assert brand.BETA and brand.APP_ID == "swipe-switcher-beta" and brand.APP_NAME == "Swipe Switcher Beta"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    path = config.config_path()
    assert ("swipe-switcher-beta" in path or "SwipeSwitcherBeta" in path)
    assert os.sep + "swipe-switcher" + os.sep not in path and os.sep + "SwipeSwitcher" + os.sep not in path
    if os.name != "nt":
        assert system._autostart_file().endswith("swipe-switcher-beta.desktop")
        assert "Name=Swipe Switcher Beta\n" in system._desktop_entry(["x"])


def test_beta_close_button_hides_to_tray_and_quits_without_one(monkeypatch, tmp_path):
    import pytest
    pytest.importorskip("PySide6")
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from PySide6.QtWidgets import QApplication
    from swipe_switcher import gui
    app = QApplication.instance() or QApplication([])
    quits = []
    monkeypatch.setattr(QApplication, "quit", staticmethod(lambda: quits.append(1)))

    class Tray:
        def __init__(self):
            self.messages = []

        def showMessage(self, *a):
            self.messages.append(a)

        def hide(self):
            pass

    w = gui.Window()
    w.show()
    w.tray = Tray()
    w.close()
    assert w.isHidden() and not quits and not w.quitting  # hidden, still running
    assert len(w.tray.messages) == 1
    w.show()
    w.close()
    assert len(w.tray.messages) == 1  # told once
    w._show_window()
    assert not w.isHidden()
    w.tray = None  # no tray to come back from: X quits
    w.close()
    assert quits and w.quitting
    app.processEvents()
