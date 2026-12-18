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
