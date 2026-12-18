"""Which app this build is. The beta branch builds "Swipe Switcher Beta": its own name, settings folder,
install folder and single-instance lock, so it installs next to the normal app without touching it.
Updates are off in the beta (the normal app's releases would replace it with the normal app)."""

BETA = True
APP_NAME = "Swipe Switcher Beta"   # window title, menus, shortcuts, autostart, Windows Run key
APP_ID = "swipe-switcher-beta"     # Linux file names, settings folder, single-instance lock
WIN_DIR = "SwipeSwitcherBeta"      # Windows settings folder (%APPDATA%)
CLOSE_TO_TRAY = True              # the window's X hides it to the tray; Quit in the tray menu ends it
