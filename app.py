"""Entry point for the packaged app (PyInstaller). Same as `python -m swipe_switcher`."""

import sys


def selftest():
    """Used by the build: load everything, run the hand model once, exit 0 if it all works."""
    import numpy as np
    from swipe_switcher.tracker import HandTracker
    t = HandTracker()
    t.find(np.zeros((270, 480, 3), np.uint8), 0)
    t.close()
    import PySide6.QtWidgets  # noqa: F401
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
