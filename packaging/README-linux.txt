SWIPE SWITCHER for Linux (Ubuntu, Fedora, Mint, Debian... X11 or Wayland)
========================================================================

BEFORE YOU START
1. You need a webcam and a reasonably lit room.
2. Ubuntu / Debian / Mint: install swipe-switcher_<version>_amd64.deb (double-click it, or run
       sudo apt install ./swipe-switcher_*_amd64.deb
   ). It adds the app to your menu and sets up key access for Wayland. Updates come in-app.
   Other distros: extract SwipeSwitcher-linux.tar.gz, open a terminal in the folder and run ./install.sh

FIRST LAUNCH
3. Open "Swipe Switcher" from your apps menu.
4. Press the green PLAY button.
   On Wayland (most new Ubuntu / Fedora) it asks once for permission to press keys:
   click "Fix now" and type your password. One time only.
5. The first start downloads the hand model (~8 MB) once. After that it works offline.
6. GNOME users: "minimise all" needs a "Hide all normal windows" shortcut:
   Settings -> Keyboard -> View and Customise Shortcuts -> Navigation -> set it to Super+D.
7. App gestures (VS Code / Chrome) on Wayland: pin VS Code FIRST and Chrome SECOND in your dock.

HOW TO USE
- Press PLAY. Status turns green = watching.
- Swipe: show your OPEN HAND for a moment, then one quick straight move.
    right = next window      left = previous window
    down  = minimise all     up   = bring all windows back
- V sign + swipe right / left = next / previous browser tab.
- Hold THUMBS UP for half a second = VS Code.  Hold your INDEX FINGER UP = Chrome (or pick Brave in Gestures).
- Hold a CLOSED FIST (knuckles to the camera) for one second = lock the computer (like Windows+L).
- Going the other way right after a swipe? Pause first, or close your hand while bringing it back.
- PAUSE button stops it.

CHANGE THINGS
- Gestures tab: pick what each gesture does, then Save.
- Apps tab: add apps to jump to.
- Settings: swipe length, hold time, camera, "Start with my computer".

If the app doesn't open:  sudo apt install libxcb-cursor0
Remove it:                ./uninstall.sh
