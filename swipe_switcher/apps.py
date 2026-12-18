"""Bring an app to the front, maximised, or start it if it isn't running.

An app in the config looks like {"title": "Google Chrome", "program": "chrome", "slot": 0}.
  title    part of its window title
  program  how to start it (a name like "chrome" / "code", or a full path)
  slot     optional taskbar / dock position, only used on Linux Wayland when the app is
           already running (there is no way to find a window there). 0 = don't use.

Windows: the window is found by its program (chrome.exe, Code.exe...) or title, then
maximised and focused. Not running -> started, then maximised once its window shows up.
Linux X11 (wmctrl): the same, by window class or title.
Linux Wayland: an open app is brought to the front through its dock position (Super+N), its size
left as it is; not running -> started.
"""

import glob
import os
import shutil
import subprocess
import sys
import threading
import time

from .system import child_env

# well-known apps: matched by the config name, title or program
KNOWN = {
    "chrome": {
        "match": ("chrome", "google chrome"),
        "procs": ("chrome.exe", "chrome", "google-chrome", "google-chrome-stable", "chromium", "chromium-browser"),
        "classes": ("google-chrome", "chromium"),
        "win": [r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
                r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
                r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"],
        "linux": ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser"],
        "flatpak": "com.google.Chrome",
        "desktop": ("google-chrome.desktop", "com.google.Chrome.desktop", "chromium.desktop", "chromium-browser.desktop",
                    "chromium_chromium.desktop"),
        "new_args": ["--new-window"],
    },
    "brave": {
        "match": ("brave", "brave browser", "brave-browser"),
        "procs": ("brave.exe", "brave", "brave-browser", "brave-browser-stable"),
        "classes": ("brave-browser",),
        "win": [r"%ProgramFiles%\BraveSoftware\Brave-Browser\Application\brave.exe",
                r"%ProgramFiles(x86)%\BraveSoftware\Brave-Browser\Application\brave.exe",
                r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\Application\brave.exe"],
        "linux": ["brave-browser", "brave-browser-stable", "brave"],
        "flatpak": "com.brave.Browser",
        "desktop": ("brave-browser.desktop", "com.brave.Browser.desktop", "brave_brave.desktop"),
        "new_args": ["--new-window"],
    },
    "edge": {
        "match": ("edge", "microsoft edge", "msedge"),
        "procs": ("msedge.exe", "msedge", "microsoft-edge", "microsoft-edge-stable"),
        "classes": ("microsoft-edge",),
        "win": [r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
                r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"],
        "linux": ["microsoft-edge", "microsoft-edge-stable"],
        "flatpak": "com.microsoft.Edge",
        "desktop": ("microsoft-edge.desktop", "com.microsoft.Edge.desktop"),
        "new_args": ["--new-window"],
    },
    "firefox": {
        "match": ("firefox", "mozilla firefox"),
        "procs": ("firefox.exe", "firefox", "firefox-bin"),
        "classes": ("firefox",),
        "win": [r"%ProgramFiles%\Mozilla Firefox\firefox.exe",
                r"%ProgramFiles(x86)%\Mozilla Firefox\firefox.exe"],
        "linux": ["firefox"],
        "flatpak": "org.mozilla.firefox",
        "desktop": ("firefox.desktop", "firefox_firefox.desktop", "org.mozilla.firefox.desktop"),
        "new_args": ["--new-window"],
    },
    "spotify": {
        "match": ("spotify",),
        "procs": ("spotify.exe", "spotify"),
        "classes": ("spotify",),
        "win": [r"%APPDATA%\Spotify\Spotify.exe"],
        "linux": ["spotify"],
        "flatpak": "com.spotify.Client",
        "desktop": ("spotify.desktop", "spotify_spotify.desktop", "com.spotify.Client.desktop"),
        "new_args": [],
    },
    "code": {
        "match": ("vs code", "vscode", "code", "visual studio code"),
        "procs": ("code.exe", "code"),
        "classes": ("code",),
        "win": [r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe",
                r"%ProgramFiles%\Microsoft VS Code\Code.exe",
                r"%ProgramFiles(x86)%\Microsoft VS Code\Code.exe"],
        "linux": ["code"],
        "flatpak": "com.visualstudio.code",
        "desktop": ("code.desktop", "code_code.desktop", "com.visualstudio.code.desktop"),
        "new_args": ["--new-window"],
    },
}


# ready-made apps for the Apps page: (name, window title, program)
PRESETS = [
    ("Chrome", "Google Chrome", "chrome"),
    ("Brave", "Brave", "brave"),
    ("Edge", "Microsoft Edge", "msedge"),
    ("Firefox", "Mozilla Firefox", "firefox"),
    ("VS Code", "Visual Studio Code", "code"),
    ("Spotify", "Spotify", "spotify"),
]


def profile(name, app):
    """The KNOWN entry for this app, or a plain one built from its config."""
    keys = {name.lower().strip(), str(app.get("program", "")).lower().strip(),
            str(app.get("title", "")).lower().strip()}
    for p in KNOWN.values():
        if keys & set(p["match"]):
            return p
    prog = str(app.get("program", "")).strip()
    base = os.path.basename(prog).lower()
    procs = (base, base + ".exe") if base and not base.endswith(".exe") else ((base,) if base else ())
    return {"procs": procs, "classes": (base.replace(".exe", ""),) if base else (),
            "win": [prog] if prog else [], "linux": [prog] if prog else [], "flatpak": None,
            "desktop": (base.replace(".exe", "") + ".desktop",) if base else (), "new_args": []}


class AppFocus:
    def __init__(self, kind, keys, max_keys, log=print):
        self.kind = kind
        self.keys = keys
        self.max_keys = max_keys
        self.log = log
        has_wmctrl = shutil.which("wmctrl") is not None
        self.wmctrl = kind == "x11" and has_wmctrl
        # Wayland: apps under XWayland (often Chrome, VS Code) can still be found this way
        self.xwayland = kind != "x11" and has_wmctrl and bool(os.environ.get("DISPLAY"))
        self.note = ""  # why the last request couldn't be done, for the GUI

    def bring(self, name, app):
        """mode "focus" (default): switch to its open window, maximised, or start it.
        mode "new": always open a new window."""
        self.note = ""
        title = app.get("title") or name
        p = profile(name, app)
        new = app.get("mode") == "new"
        if self.kind == "windows":
            hwnd = None if new else win_find(title, p["procs"])
            if hwnd:
                win_focus(hwnd, self.keys)
                return "focused"
            before = set(h for h, *_ in win_windows()) if new else set()
            if self._start(p, app, new):
                threading.Thread(target=self._wait_win, args=(title, p, before), daemon=True).start()
                return "started"
        elif self.wmctrl:
            wid = None if new else x11_find(title, p["classes"])
            if wid:
                x11_focus(wid)
                return "focused"
            before = set(w for w, *_ in x11_windows()) if new else set()
            if self._start(p, app, new):
                threading.Thread(target=self._wait_x11, args=(title, p, before), daemon=True).start()
                return "started"
        else:
            if not new and running(p["procs"]):
                slot = int(app.get("slot") or 0) or dock_slot(p)
                self.log(f"   {name} is running; dock position {slot or 'unknown'}"
                         + ("" if slot else f"; pinned apps: {last_favorites or '(none)'}"))
                if slot and self.keys:
                    # the dock brings its open window to the front, size untouched. No maximise keys:
                    # Ubuntu's Super+Up toggles and un-maximised a full-screen window (0.6.2)
                    self.keys.combo(f"super+{slot % 10}")
                    return "focused"
                wid = x11_find(title, p["classes"]) if self.xwayland else None
                if wid:
                    x11_focus(wid)
                    return "focused"
                # opening it again would only make a second window: say how to fix it instead
                self.note = (f"{name} is open, but can't be switched to: pin {name} to your dock "
                             "(right-click its icon → Pin to Dash)" if self.kind != "x11" else
                             f"{name} is open, but can't be switched to: install wmctrl (sudo apt install wmctrl)")
                self.log("   " + self.note)
                return None
            if self._start(p, app, new):
                return "started"
        self.note = self.note or f"couldn't find or start {name}: set its program in the Apps page"
        self.log("   " + self.note)
        return None

    # ---- starting ----------------------------------------------------------
    def _start(self, p, app, new=False):
        cmd = find_program(p, app)
        if not cmd:
            return False
        if new:
            cmd = cmd + list(p.get("new_args", []))
        try:
            if sys.platform == "win32":
                flags = 0x00000008 | 0x08000000  # DETACHED_PROCESS | CREATE_NO_WINDOW
                subprocess.Popen(cmd, creationflags=flags, close_fds=True,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                subprocess.Popen(cmd, start_new_session=True, env=child_env(),
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.log(f"   starting {' '.join(cmd)}")
            return True
        except OSError as e:
            self.log(f"   couldn't start {cmd[0]}: {e}")
            return False

    def _wait_win(self, title, p, skip=(), timeout=12.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            time.sleep(0.3)
            hwnd = win_find(title, p["procs"], skip)
            if hwnd:
                time.sleep(0.4)  # let it finish drawing
                win_focus(hwnd, self.keys)
                return

    def _wait_x11(self, title, p, skip=(), timeout=12.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            time.sleep(0.3)
            wid = x11_find(title, p["classes"], skip)
            if wid:
                time.sleep(0.4)
                x11_focus(wid)
                return


def find_program(p, app):
    """The command line to start the app, or None."""
    prog = str(app.get("program", "")).strip()
    if sys.platform == "win32":
        cands = ([prog] if prog else []) + list(p.get("win", []))
        for c in cands:
            path = os.path.expandvars(c)
            if os.path.isfile(path):
                return [path]
        for c in cands:
            if not c or os.sep in c or "/" in c:
                continue
            exe = c if c.lower().endswith(".exe") else c + ".exe"
            path = _app_path(exe)
            if path:
                return [path]
            found = shutil.which(c)
            if found:
                if found.lower().endswith((".cmd", ".bat")):
                    # e.g. VS Code's bin\code.cmd -> ..\Code.exe, so no console window flashes up
                    near = glob.glob(os.path.join(os.path.dirname(os.path.dirname(found)), "*.exe"))
                    near = [n for n in near if os.path.basename(n).lower() == exe.lower()]
                    if near:
                        return [near[0]]
                return [found]
        return None
    for c in ([prog] if prog else []) + list(p.get("linux", [])):
        found = shutil.which(os.path.expanduser(c)) if c else None
        if found:
            return [found]
    if p.get("flatpak") and shutil.which("flatpak"):
        try:
            ok = subprocess.run(["flatpak", "info", p["flatpak"]], capture_output=True, timeout=3,
                                env=child_env()).returncode == 0
        except (OSError, subprocess.SubprocessError):
            ok = False
        if ok:
            return ["flatpak", "run", p["flatpak"]]
    return None


def _app_path(exe):
    """Windows "App Paths" registry entry (how Win+R finds chrome.exe)."""
    try:
        import winreg
    except ImportError:
        return None
    key = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths" + "\\" + exe
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(root, key) as k:
                path = os.path.expandvars(winreg.QueryValue(k, None).strip('"'))
                if os.path.isfile(path):
                    return path
        except OSError:
            pass
    return None


last_favorites = ""  # what gsettings said last time, for the log


def dock_slot(p):
    """GNOME / Ubuntu dock: the app's place among the pinned apps (1-10), or 0.
    Super+N then switches to its open window (or starts it)."""
    desk = (os.environ.get("XDG_CURRENT_DESKTOP", "") + os.environ.get("DESKTOP_SESSION", "")).lower()
    if "gnome" not in desk and "ubuntu" not in desk:
        return 0
    try:
        r = subprocess.run(["gsettings", "get", "org.gnome.shell", "favorite-apps"],
                           capture_output=True, text=True, timeout=3, env=child_env())
        out = r.stdout
    except (OSError, subprocess.SubprocessError) as e:
        out = f"(gsettings failed: {e})"
    global last_favorites
    last_favorites = out.strip()
    return slot_in(out, p.get("desktop", ()), desktop_installed, lambda d: desktop_runs(d, p))


# where .desktop files live besides $XDG_DATA_HOME and $XDG_DATA_DIRS (snap / flatpak apps)
EXTRA_APP_DIRS = ("/var/lib/snapd/desktop", "/var/lib/flatpak/exports/share",
                  "~/.local/share/flatpak/exports/share")


def desktop_file(desktop_id):
    """Path of the .desktop file for this id, or None."""
    env = child_env()  # without the bundle's own share folder
    dirs = [env.get("XDG_DATA_HOME") or "~/.local/share"]
    dirs += (env.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(os.pathsep)
    dirs += list(EXTRA_APP_DIRS)
    names = (desktop_id, desktop_id.replace("-", "/", 1))  # "kde-foo.desktop" may be kde/foo.desktop
    for d in dirs:
        for n in names:
            path = os.path.join(os.path.expanduser(d), "applications", n) if d else ""
            if path and os.path.isfile(path):
                return path
    return None


def desktop_installed(desktop_id):
    """Is there a .desktop file for this id? (GNOME's dock hides pinned apps that have none.)"""
    return desktop_file(desktop_id) is not None


def desktop_runs(desktop_id, p):
    """Does this pinned launcher start the app in profile p? Its file name varies by install
    (code.desktop, visual-studio-code.desktop...), so look at its main Exec= / StartupWMClass=."""
    path = desktop_file(desktop_id)
    if not path:
        return False
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return False
    main = text.split("[Desktop Action", 1)[0]  # the app itself, not its extra actions
    names = {n.lower().replace(".exe", "") for n in p.get("procs", ()) if n}
    names |= {os.path.basename(c).lower() for c in p.get("linux", ()) if c}
    classes = {c.lower() for c in p.get("classes", ()) if c}
    for line in main.splitlines():
        key, _, val = line.partition("=")
        key, val = key.strip(), val.strip()
        if key == "StartupWMClass" and val.lower() in classes:
            return True
        if key == "Exec" and val:
            words = [w for w in val.split() if "=" not in w and w != "env"]  # skip "env VAR=x"
            if words and os.path.basename(words[0]).lower() in names:
                return True
            if p.get("flatpak") and p["flatpak"] in val.split():
                return True
    return False


def slot_in(favorites, desktop_ids, installed=None, matches=None):
    """Position (1-10) of the first of desktop_ids among the dock's pinned apps (gsettings'
    favorite-apps output). installed(id): False for ids the dock doesn't show (not installed)."""
    import ast
    text = favorites.strip()
    if text.startswith("@as"):
        text = text[3:].strip()
    try:
        favs = [str(f) for f in ast.literal_eval(text or "[]")]
    except (ValueError, SyntaxError):
        return 0
    ids = {d.lower() for d in desktop_ids}
    shown = 0
    for f in favs:  # file names are case-sensitive (org.gnome.Nautilus.desktop): only compare lowercased
        if f.lower() in ids or (matches is not None and matches(f)):
            return shown + 1 if shown < 10 else 0
        if installed is None or installed(f):
            shown += 1
    return 0


def running(procs):
    """Linux: is a process with one of these names running?"""
    names = {p.lower() for p in procs if p}
    try:
        for pid in os.listdir("/proc"):
            if pid.isdigit():
                try:
                    with open(f"/proc/{pid}/stat") as f:
                        stat = f.read()  # "pid (name) state ..."
                except OSError:
                    continue
                name, _, rest = stat[stat.find("(") + 1:].rpartition(")")
                # a finished launcher (VS Code's /usr/bin/code script) stays a zombie until reaped: not running
                if name.lower() in names and rest.split()[:1] not in (["Z"], ["X"]):
                    return True
    except OSError:
        pass
    return False


# ---- Windows -------------------------------------------------------------
_w = None


def _win():
    """ctypes functions with proper 64-bit handle types."""
    global _w
    if _w is None:
        import ctypes
        from ctypes import wintypes as wt
        u, k = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
        try:
            dwm = ctypes.WinDLL("dwmapi")
        except OSError:
            dwm = None
        enum_proc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
        u.EnumWindows.argtypes = [enum_proc, wt.LPARAM]
        for f in ("IsWindowVisible", "GetWindowTextLengthW", "IsIconic", "SetForegroundWindow", "BringWindowToTop"):
            getattr(u, f).argtypes = [wt.HWND]
        u.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
        u.GetWindow.argtypes = [wt.HWND, wt.UINT]
        u.GetWindow.restype = wt.HWND
        u.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
        u.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
        u.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
        k.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
        k.OpenProcess.restype = wt.HANDLE
        k.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
        k.CloseHandle.argtypes = [wt.HANDLE]
        if dwm:
            dwm.DwmGetWindowAttribute.argtypes = [wt.HWND, wt.DWORD, ctypes.POINTER(ctypes.c_int), wt.DWORD]
        _w = (ctypes, wt, u, k, dwm, enum_proc)
    return _w


def _proc_name(hwnd):
    ctypes, wt, u, k, *_ = _win()
    pid = wt.DWORD()
    u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    h = k.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        n = wt.DWORD(1024)
        if k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
            return os.path.basename(buf.value).lower()
        return ""
    finally:
        k.CloseHandle(h)


def win_windows():
    """Real app windows, front to back: (hwnd, title, exe name)."""
    if sys.platform != "win32":
        return []
    ctypes, wt, u, k, dwm, enum_proc = _win()
    out = []

    def each(hwnd, _):
        if not u.IsWindowVisible(hwnd) or u.GetWindow(hwnd, 4):  # GW_OWNER: skip dialogs / popups
            return True
        if u.GetWindowLongW(hwnd, -20) & 0x80:  # WS_EX_TOOLWINDOW
            return True
        if dwm:
            cloaked = ctypes.c_int(0)
            dwm.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4)  # DWMWA_CLOAKED
            if cloaked.value:
                return True
        n = u.GetWindowTextLengthW(hwnd)
        if not n:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        u.GetWindowTextW(hwnd, buf, n + 1)
        out.append((hwnd, buf.value, _proc_name(hwnd)))
        return True

    u.EnumWindows(enum_proc(each), 0)
    return out


def win_find(title, procs, skip=()):
    wins = [w for w in win_windows() if w[0] not in skip]
    procs = {p.lower() for p in procs if p}
    for hwnd, _, exe in wins:  # by program first: titles change (tabs, files)
        if exe in procs:
            return hwnd
    t = title.lower()
    for hwnd, text, exe in wins:
        if t and t in text.lower() and exe not in ("swipeswitcher.exe", "explorer.exe"):
            return hwnd
    return None


def win_focus(hwnd, keys):
    ctypes, wt, u, *_ = _win()
    if keys:
        keys.combo("alt")  # Windows only lets the app that last had input change the front window
    u.ShowWindow(hwnd, 3)  # SW_MAXIMIZE (also restores a minimised window)
    u.BringWindowToTop(hwnd)
    u.SetForegroundWindow(hwnd)


# ---- Linux X11 -------------------------------------------------------------
def x11_windows():
    """[(id, wm_class, title)] from wmctrl -lx."""
    try:
        out = subprocess.run(["wmctrl", "-lx"], capture_output=True, text=True, timeout=3, env=child_env()).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    wins = []
    for line in out.splitlines():
        parts = line.split(None, 4)
        if len(parts) >= 4:
            wins.append((parts[0], parts[2].lower(), parts[4] if len(parts) > 4 else ""))
    return wins


def x11_find(title, classes, skip=()):
    wins = [w for w in x11_windows() if w[0] not in skip]
    for wid, cls, _ in wins:
        if any(c and c in cls.split(".") for c in classes):
            return wid
    t = title.lower()
    for wid, cls, text in wins:
        if t and t in text.lower() and "swipe" not in cls:
            return wid
    return None


def x11_focus(wid):
    subprocess.run(["wmctrl", "-i", "-a", wid], check=False, env=child_env())
    subprocess.run(["wmctrl", "-i", "-r", wid, "-b", "add,maximized_vert,maximized_horz"], check=False,
                   env=child_env())
