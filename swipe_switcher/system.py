"""OS integration: start with the computer, app-menu launcher, Linux key permission."""

import os
import shlex
import subprocess
import sys


def child_env():
    """Environment for programs we start (Chrome, VS Code, wmctrl...).

    The bundled (PyInstaller) app points LD_LIBRARY_PATH and some Qt / SSL variables at its own
    private libraries. Programs started with that load the wrong libraries and quit at once,
    so give them the environment the user's desktop gave us."""
    env = dict(os.environ)
    if not getattr(sys, "frozen", False) or sys.platform == "win32":
        return env
    bundle = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    for var in ("LD_LIBRARY_PATH", "LD_PRELOAD"):
        orig = env.pop(var + "_ORIG", None)
        if orig is not None:
            env[var] = orig
        elif var in env and bundle in env[var]:
            parts = [p for p in env[var].split(os.pathsep) if p and bundle not in p]
            if parts:
                env[var] = os.pathsep.join(parts)
            else:
                del env[var]
    for k in list(env):
        if k not in ("PATH", "LD_LIBRARY_PATH", "LD_PRELOAD") and bundle in env[k]:
            del env[k]  # QT_PLUGIN_PATH, SSL_CERT_FILE, GTK paths... pointing into the bundle
    return env

APP_NAME = "Swipe Switcher"
APP_ID = "swipe-switcher"

# same as linux-setup.sh: let this user create a virtual keyboard (needed on Wayland)
LINUX_SETUP = r"""set -e
U="{user}"
modprobe uinput
echo uinput > /etc/modules-load.d/swipe-switcher-uinput.conf
echo 'KERNEL=="uinput", SUBSYSTEM=="misc", GROUP="input", MODE="0660", OPTIONS+="static_node=uinput"' > /etc/udev/rules.d/99-swipe-switcher-uinput.rules
usermod -aG input "$U"
udevadm control --reload-rules
udevadm trigger --name-match=uinput || true
setfacl -m "u:$U:rw" /dev/uinput 2>/dev/null || chmod 0660 /dev/uinput
"""


def launch_command(tray=True):
    """The command that starts the app (works for the packaged app and for a source checkout)."""
    extra = ["--tray"] if tray else []
    if getattr(sys, "frozen", False):
        exe = os.environ.get("APPIMAGE") or sys.executable  # AppImage: the .AppImage file, not the temp copy
        return [exe] + extra
    py = sys.executable
    if sys.platform == "win32" and py.lower().endswith("python.exe"):
        py = py[:-10] + "pythonw.exe"  # no console window
    return [py, "-m", "swipe_switcher"] + extra


def _desktop_entry(cmd):
    # a source checkout runs "python -m swipe_switcher", which needs to start in the project folder
    path = "" if getattr(sys, "frozen", False) else f"Path={os.path.dirname(os.path.dirname(os.path.abspath(__file__)))}\n"
    return ("[Desktop Entry]\nType=Application\nName=Swipe Switcher\n" + path +
            "Comment=Control windows with hand gestures\n"
            f"Exec={' '.join(shlex.quote(c) for c in cmd)}\nIcon=input-gaming\n"
            "Categories=Utility;\nTerminal=false\nX-GNOME-Autostart-enabled=true\n")


def _autostart_file():
    base = os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config"))
    return os.path.join(base, "autostart", APP_ID + ".desktop")


def autostart_enabled():
    if sys.platform == "win32":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
                winreg.QueryValueEx(k, APP_NAME)
                return True
        except OSError:
            return False
    return os.path.exists(_autostart_file())


def set_autostart(on):
    if sys.platform == "win32":
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0,
                            winreg.KEY_SET_VALUE) as k:
            if on:
                winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, subprocess.list2cmdline(launch_command(True)))
            else:
                try:
                    winreg.DeleteValue(k, APP_NAME)
                except OSError:
                    pass
        return
    path = _autostart_file()
    if on:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(_desktop_entry(launch_command(True)))
    elif os.path.exists(path):
        os.remove(path)


def add_to_app_menu():
    """A launcher in the Start menu (Windows) / applications menu (Linux). Returns its path."""
    if sys.platform == "win32":
        return _windows_shortcut()
    base = os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share"))
    path = os.path.join(base, "applications", APP_ID + ".desktop")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(_desktop_entry(launch_command(False)))
    return path


def needs_key_permission():
    """Linux Wayland without write access to /dev/uinput."""
    from .keys import session_kind
    return session_kind() == "wayland" and not os.access("/dev/uinput", os.W_OK)


def fix_key_permission():
    """Ask for the admin password (pkexec) and run the one-time setup. Returns (ok, message)."""
    user = os.environ.get("USER") or os.getlogin()
    script = LINUX_SETUP.format(user=user)
    try:
        r = subprocess.run(["pkexec", "sh", "-c", script], capture_output=True, text=True, timeout=120, env=child_env())
    except FileNotFoundError:
        return False, "pkexec not found. Run in a terminal:  sudo sh linux-setup.sh"
    except subprocess.TimeoutExpired:
        return False, "Timed out waiting for the password."
    if r.returncode != 0:
        return False, (r.stderr or "Cancelled.").strip()[-300:]
    return True, "Done. It works now; after your next login it keeps working without this."


def _windows_shortcut():
    cmd = launch_command(False)
    folder = os.path.join(os.environ["APPDATA"], "Microsoft", "Windows", "Start Menu", "Programs")
    lnk = os.path.join(folder, "Swipe Switcher.lnk")
    args = subprocess.list2cmdline(cmd[1:])
    workdir = os.path.dirname(cmd[0]) if getattr(sys, "frozen", False) else \
        os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:LNK);"
          "$s.TargetPath=$env:TARGET;$s.Arguments=$env:ARGS;$s.WorkingDirectory=$env:WD;$s.Save()")
    env = dict(os.environ, LNK=lnk, TARGET=cmd[0], ARGS=args, WD=workdir)
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], env=env, check=True,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return lnk
