import io
import json

from swipe_switcher import updater


class Resp(io.BytesIO):
    headers = {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def fake_release(monkeypatch, tag, assets):
    body = json.dumps({"tag_name": tag, "html_url": "https://example.invalid/rel",
                       "assets": [{"name": n, "browser_download_url": "https://example.invalid/" + n, "size": 5}
                                  for n in assets]}).encode()
    monkeypatch.setattr(updater.urllib.request, "urlopen", lambda req, timeout=0: Resp(body))


def test_parse_versions():
    assert updater.parse("v0.4.10") > updater.parse("0.4.9")
    assert updater.parse("v1.0") > updater.parse("0.9.9")
    assert updater.parse("junk") == ()


def test_no_update_when_same_or_older(monkeypatch):
    fake_release(monkeypatch, "v0.5.0", ["SwipeSwitcher-Setup.exe"])
    assert updater.check("0.5.0") is None
    assert updater.check("0.6.0") is None


def test_windows_install_gets_setup(monkeypatch):
    fake_release(monkeypatch, "v0.6.0", ["SwipeSwitcher-windows.zip", "SwipeSwitcher-Setup.exe",
                                         "swipe-switcher_0.6.0_amd64.deb"])
    monkeypatch.setattr(updater, "install_kind", lambda: "windows")
    up = updater.check("0.5.0")
    assert up.version == "0.6.0" and up.asset == "SwipeSwitcher-Setup.exe"


def test_deb_install_gets_deb(monkeypatch):
    fake_release(monkeypatch, "v0.6.0", ["SwipeSwitcher-Setup.exe", "swipe-switcher_0.6.0_amd64.deb"])
    monkeypatch.setattr(updater, "install_kind", lambda: "deb")
    assert updater.check("0.5.0").asset == "swipe-switcher_0.6.0_amd64.deb"


def test_portable_copy_gets_release_page(monkeypatch):
    fake_release(monkeypatch, "v0.6.0", ["SwipeSwitcher-Setup.exe"])
    monkeypatch.setattr(updater, "install_kind", lambda: "")
    up = updater.check("0.5.0")
    assert up.asset == "" and up.page == "https://example.invalid/rel"
