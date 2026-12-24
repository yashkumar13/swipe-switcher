"""Which app this build is. main builds "Swipe Switcher"; the beta branch sets BETA = True and builds
"Swipe Switcher Beta": its own name, settings folder, install folder and single-instance lock, so it installs
next to the normal app without touching it. Updates are off in the beta (the normal app's releases would
replace it with the normal app)."""

BETA = False
APP_NAME = "Swipe Switcher Beta" if BETA else "Swipe Switcher"  # window title, menus, shortcuts, autostart, Run key
APP_ID = "swipe-switcher-beta" if BETA else "swipe-switcher"    # Linux file names, settings folder, single-instance lock
WIN_DIR = "SwipeSwitcherBeta" if BETA else "SwipeSwitcher"      # Windows settings folder (%APPDATA%)
CLOSE_TO_TRAY = True              # the window's X hides it to the tray; Quit in the tray menu ends it
