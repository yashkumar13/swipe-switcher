**Download:** `SwipeSwitcher-Setup.exe` (Windows 10/11 installer) or `swipe-switcher_<version>_amd64.deb`
(Ubuntu / Debian). Portable copies: `SwipeSwitcher-windows.zip`, `SwipeSwitcher-linux.tar.gz`.

**New in 0.5.1:** 👎 thumbs down held for 1 second locks the computer, like Windows+L (Windows and Linux).
Change it in Gestures like any other.

**0.5.0:** real installers (Windows setup wizard with Start-menu + desktop shortcuts and an uninstaller;
a .deb for Linux that also sets up key access on Wayland), in-app updates ("Update now"), and a proper app icon.

**0.4.3:** Brave support: pick "Open Brave" for any gesture (Gestures page). "Add an app" now offers
ready-made apps: Chrome, Brave, Edge, Firefox, VS Code, Spotify.

**0.4.2:** closing the window quits the app completely, so nothing is left in the tray or running in the
background. Opening it again while it's running brings the open window forward instead of starting a second copy.

**0.4.1:** 👍 and 🤟 now really open VS Code and Chrome. The open window is found by its program and maximised,
or the app is started if it isn't running. No more Win+1 / Win+2 taskbar presses (they opened Copilot / This PC) and
no more Win+Up half-screen snaps. Same fix on Linux (wmctrl on X11, the app's program on Wayland).

- Play / pause app with a live camera preview, tray icon and gesture settings
- Open hand swipes: next / previous window, minimise all / bring all back
- V sign swipes: next / previous tab · 👍 VS Code · 🤟 Chrome (all remappable)
- Trained hand-shape model, accidental-gesture protection, runs offline
