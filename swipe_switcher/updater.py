"""In-app updates from the GitHub releases of this repo.

check()     -> Update or None: is a newer release out, and which file installs it here
download()  -> saves the installer to a temp folder (with progress)
install()   -> Windows: runs SwipeSwitcher-Setup.exe silently; it reopens the app when done.
               Linux (.deb install in /opt): installs the .deb with pkexec, then reopens the app.
Other setups (zip / tar.gz copies, running from source) get the release page to open instead.
"""

import json
import os
import subprocess
import sys
import tempfile
import urllib.request
from dataclasses import dataclass

from . import __version__
from .system import child_env

REPO = "yashkumar13/swipe-switcher"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
WIN_ASSET = "SwipeSwitcher-Setup.exe"
DEB_DIR = "/opt/swipe-switcher"


@dataclass
class Update:
    version: str
    page: str            # release page, for "what's new" / manual download
    asset: str = ""      # file name to install, "" = no self-install here
    url: str = ""        # its download URL
    size: int = 0


def parse(v):
    """'v0.4.10' -> (0, 4, 10); junk -> ()."""
    out = []
    for part in v.strip().lstrip("vV").split("."):
        digits = "".join(ch for ch in part if ch.isdigit())
        if not digits:
            break
        out.append(int(digits))
    return tuple(out)


def install_kind():
    """'windows' (installed by Setup.exe), 'deb' (installed by the .deb), or '' (portable / source)."""
    if not getattr(sys, "frozen", False):
        return ""
    exe = os.path.abspath(sys.executable)
    if sys.platform == "win32":
        here = os.path.dirname(exe)
        return "windows" if any(f.lower().startswith("unins") and f.lower().endswith(".exe")
                                for f in os.listdir(here)) else ""
    if exe.startswith(DEB_DIR + os.sep):
        return "deb"
    return ""


def pick_asset(assets, kind):
    for a in assets:
        name = a.get("name", "")
        if kind == "windows" and name == WIN_ASSET:
            return a
        if kind == "deb" and name.endswith("_amd64.deb"):
            return a
    return None


def check(current=__version__, timeout=6):
    """Newer release than `current`, or None. Raises OSError/ValueError when GitHub can't be reached."""
    req = urllib.request.Request(API, headers={"Accept": "application/vnd.github+json",
                                               "User-Agent": "SwipeSwitcher-updater"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.load(r)
    tag = data.get("tag_name", "")
    if not parse(tag) or parse(tag) <= parse(current):
        return None
    up = Update(version=tag.lstrip("vV"), page=data.get("html_url", f"https://github.com/{REPO}/releases"))
    a = pick_asset(data.get("assets", []), install_kind())
    if a:
        up.asset, up.url, up.size = a["name"], a["browser_download_url"], int(a.get("size") or 0)
    return up


def download(up, progress=lambda done, total: None):
    """Saves the installer and returns its path."""
    folder = tempfile.mkdtemp(prefix="swipe-switcher-update-")
    path = os.path.join(folder, up.asset)
    req = urllib.request.Request(up.url, headers={"User-Agent": "SwipeSwitcher-updater"})
    with urllib.request.urlopen(req, timeout=30) as r, open(path, "wb") as f:
        total = int(r.headers.get("Content-Length") or up.size or 0)
        done = 0
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            progress(done, total)
    if up.size and os.path.getsize(path) != up.size:
        raise OSError("the download was cut short, try again")
    return path


def install(path):
    """Start installing. Windows: returns at once (quit the app next: the installer reopens it).
    Linux: waits for the password prompt + install, then the caller restarts the app."""
    if sys.platform == "win32":
        flags = 0x00000008  # DETACHED_PROCESS
        subprocess.Popen([path, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"],
                         creationflags=flags, close_fds=True)
        return
    # apt also installs new dependencies (e.g. wmctrl); plain dpkg if apt is busy
    path = os.path.abspath(path)
    r = subprocess.run(["pkexec", "sh", "-c", 'apt-get install -y "$0" || dpkg -i "$0"', path],
                       capture_output=True, text=True, env=child_env())
    if r.returncode != 0:
        raise OSError((r.stderr or r.stdout or "install was cancelled").strip().splitlines()[-1])


def restart():
    """Linux: open the freshly installed app a moment after this one has quit (only one copy may run)."""
    exe = os.path.join(DEB_DIR, "SwipeSwitcher")
    subprocess.Popen(["sh", "-c", 'sleep 2; exec "$0"', exe], start_new_session=True, close_fds=True, env=child_env(),
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
