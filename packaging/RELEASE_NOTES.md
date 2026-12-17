**Download:** `SwipeSwitcher-windows.zip` (Windows 10/11) or `SwipeSwitcher-linux.tar.gz` (Linux).
Step-by-step instructions are inside each download (README.txt).

**New in 0.4.3:** Brave support: pick "Open Brave" for any gesture (Gestures page). "Add an app" now offers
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
