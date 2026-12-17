"""Entry point for the packaged app (PyInstaller). Same as `python -m swipe_switcher`."""

import sys


def selftest():
    """Used by the build: load everything, run the hand model once, exit 0 if it all works."""
    import numpy as np
    from swipe_switcher.tracker import HandTracker
    t = HandTracker()
    t.find(np.zeros((270, 480, 3), np.uint8), 0)
    t.close()
    import os
    from swipe_switcher import apps
    # exercises the Windows window lookup (ctypes) and program finding on the build machine
    wins = apps.win_windows()
    print(f"windows found: {len(wins)}")
    for name, cfg in (("Chrome", {"title": "Google Chrome", "program": "chrome"}),
                      ("VS Code", {"title": "Visual Studio Code", "program": "code"})):
        print(f"{name}: {apps.find_program(apps.profile(name, cfg), cfg)}")
    for var in ("QT_QPA_PLATFORM_PLUGIN_PATH", "QT_PLUGIN_PATH"):
        os.environ.pop(var, None)
    from PySide6.QtWidgets import QApplication
    from swipe_switcher import gui
    app = QApplication(sys.argv)
    gui.load_fonts()
    w = gui.Window()  # builds every page: catches missing assets / plugins
    shot = os.environ.get("SWIPE_SELFTEST_SHOT")
    if shot:
        w.show()
        app.processEvents()
        w.grab().save(shot)
    w.quit()
    print("selftest OK")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    elif len(sys.argv) > 1 and sys.argv[1] not in ("--tray", "--minimized"):
        from swipe_switcher.main import main
        main()
    else:
        from swipe_switcher.gui import main
        main()
