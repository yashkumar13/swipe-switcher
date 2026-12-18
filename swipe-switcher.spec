# PyInstaller build: pyinstaller swipe-switcher.spec  ->  dist/SwipeSwitcherBeta/
import sys
from PyInstaller.utils.hooks import collect_all

datas, binaries, hidden = [("swipe_switcher/assets", "swipe_switcher/assets")], [], []
for pkg in ("mediapipe",):
    d, b, h = collect_all(pkg)
    datas += d; binaries += b; hidden += h

if sys.platform == "win32":
    hidden += ["pynput.keyboard._win32", "pynput.mouse._win32"]
else:
    hidden += ["pynput.keyboard._xorg", "pynput.mouse._xorg", "evdev"]

a = Analysis(["app.py"], datas=datas, binaries=binaries, hiddenimports=hidden,
             excludes=["tkinter", "sounddevice", "mediapipe.tasks.python.audio", "PySide6.QtWebEngineCore", "PySide6.QtQml", "PySide6.QtQuick",
                       "PySide6.Qt3DCore", "PySide6.QtMultimedia", "PySide6.QtPdf"])
# OpenCV bundles its own Qt plugins: they clash with PySide6's, and the app never uses OpenCV windows
a.binaries = [b for b in a.binaries if "cv2/qt" not in b[0].replace("\\", "/")]
a.datas = [d for d in a.datas if "cv2/qt" not in d[0].replace("\\", "/")]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="SwipeSwitcherBeta", console=False,
          icon="packaging/icon.ico" if sys.platform == "win32" else None)
coll = COLLECT(exe, a.binaries, a.datas, name="SwipeSwitcherBeta")
