"""The beta build must never share files, names or locks with the normal app, so both can be installed."""
import os

from swipe_switcher import brand, config, system


def test_each_build_uses_its_own_settings_autostart_and_menu_entry(monkeypatch, tmp_path):
    names = (("Swipe Switcher Beta", "swipe-switcher-beta", "SwipeSwitcherBeta") if brand.BETA else
             ("Swipe Switcher", "swipe-switcher", "SwipeSwitcher"))
    assert (brand.APP_NAME, brand.APP_ID, brand.WIN_DIR) == names
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    folder = os.path.basename(os.path.dirname(config.config_path()))
    assert folder == (names[2] if os.name == "nt" else names[1])
    if os.name != "nt":
        assert system._autostart_file().endswith(names[1] + ".desktop")
        assert f"Name={names[0]}\n" in system._desktop_entry(["x"])


def test_close_button_hides_to_tray_and_quits_without_one(monkeypatch, tmp_path):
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
