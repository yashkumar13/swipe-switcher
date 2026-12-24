**Swipe Switcher Beta: a test build, installed next to the normal app (its own name, folder and settings).**
Don't run both at once (they share the camera). No in-app updates: download new betas here.
Beta downloads: `SwipeSwitcherBeta-Setup.exe`, `swipe-switcher-beta_<version>_amd64.deb`.

**New in 0.7.3 beta:** a fist with the thumb only a little up no longer counts as thumbs up: the thumb has to stick
up properly. The back of your hand no longer counts as an open hand or V sign: only your palm swipes and opens the
window picker (Settings → Palm only).

**0.7.2 beta:** on Ubuntu the app makes Alt+Tab go through every window, not one per app, so swipes and the
window picker reach each window (apps move to Super+Tab). No commands needed; turn it off in Settings → Every window.

**0.7.1 beta: window picker.** Hold your open hand still for about a second: the Alt+Tab window switcher opens
and stays open. Move your hand left or right to pick a window (a quick flick moves one window), then close your hand
or lower it to switch. Letting go without moving keeps the window you're on. Turn it off in Settings → Window picker.

**Download:** `SwipeSwitcher-Setup.exe` (Windows 10/11 installer) or `swipe-switcher_<version>_amd64.deb`
(Ubuntu / Debian). Portable copies: `SwipeSwitcher-windows.zip`, `SwipeSwitcher-linux.tar.gz`.

**0.7.0:** the tested beta is now the main version.
- Swipes are judged by the whole stroke. A small wind-up before a swipe, or your hand coming back after it, no longer
  fires the wrong direction, and shaky hand paths are smoothed.
- The window's close button now hides the app to the tray icon (top bar on Ubuntu, taskbar corner on Windows) and
  gestures keep working. To stop it completely, use Quit in the tray icon's menu.
- If you installed Swipe Switcher Beta, you can uninstall it. Don't run both at once: they share the camera.

**0.6.4:** thumbs up counts at 50–65% sure when the thumb clearly points up (the right hand stopped at 64%).
Ubuntu: a pinned app is found in the dock even when its launcher has an unusual name (VS Code showed "pin it to your
dock" although it was pinned): the app now looks at what each pinned launcher runs. If it still can't find it, the
log file lists your pinned apps.

**0.6.3:** lifting your hand into place no longer counts as a swipe. Raising a V sign or an open hand
swings it up and out to the side, which used to switch a tab or window before you had swiped. Swipes now start only
after the hand has been still for a moment (a tenth of a second is enough), and chained swipes still flow.

**0.6.2:** Ubuntu: an app gesture now just brings the open window to the front and leaves its size alone.
It used to press the maximise keys too, which Ubuntu treats as a toggle, so a full-screen Chrome got smaller.

**0.6.1:** thumbs up now works with either hand: when the hand model misses it (it often did for the
right hand), the hand's shape decides (fingers curled, thumb straight up). Linux: the VS Code gesture works again. A
finished VS Code launcher was taken for a running VS Code, so it was never started, and a pinned app could get the
wrong dock number when an uninstalled app was still in the pinned list. When a sign isn't counted, Home says why
(e.g. "thumbs up not clear (55% sure)"), the preview shows what the model saw, and the app keeps a log file
(path in Settings).

**0.6.0:** choose per app what its gesture does when the app is already open: **switch to it (maximised)**,
the default, or **always open a new window** (Apps page). Linux: switching no longer opens a second Chrome / VS Code
window. On Wayland (Ubuntu's default) it switches through the app's place in your dock, found automatically: pin the
app to the dock (right-click its icon → Pin to Dash). If an open app isn't pinned, the app tells you instead of
opening a duplicate. On X11, wmctrl is now installed with the app. The in-app updater installs new dependencies.

**0.5.9:** Linux: the app gestures open Chrome, Brave and VS Code again. The installed app passed its own
bundled libraries on to the programs it started, so they quit at once; it now starts them with your normal desktop
setup (the same fix covers wmctrl focusing, the lock command and the updater). Thumbs up and the other hold signs
fire reliably: a blurry or unsure frame no longer restarts the 1-second count, and "too short" no longer shows
while you hold a sign.

**0.5.8:** swipe up works reliably again. Lifting your arm tilts the palm, and that was mistaken for the hand
closing; swipe up right after swipe down (restore after minimise) now works after a short pause, with a normal-sized
move; up/down need a little less distance. In tests, swipe up went from 86% to 100% recognised, and the guards
against accidental swipes still hold.

**0.5.7:** fixes "Problem: ValueError: too many values to unpack". With the camera preview on, gesture
control stopped as soon as a hand moved through the picture (Windows and Linux). The preview is fixed, and a glitch in
the preview or in one action can no longer stop gesture control.

**0.5.6:** the window resizes properly. Nothing gets cut off on the right any more: on a narrower window the
cards stack and the gesture tiles use fewer columns, and you just scroll down. The window can also be made smaller.

**0.5.5:** swiping left and right back and forth no longer minimises / restores windows. After a sideways
swipe, up/down wait 2 seconds (your arm drops and lifts between swipes), and up/down must be straighter and a bit
longer than sideways swipes.

**0.5.4:** closing your hand into a fist no longer counts as a swipe down (it used to minimise everything).

**0.5.3:** ☝️ index finger up (held ½ s) opens the browser, Chrome or Brave (it was 🤟, now free to assign).
✊ upright closed fist (knuckles to the camera, wrist below) held for 1 second locks the computer, like Windows+L.
It never fires right after a swipe, when the closed hand is just coming back. Thumbs up is stricter: the thumb must
really point up, so a fist no longer opens VS Code. 👎 thumbs down is free to assign in Gestures.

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
