<p align="center"><img src="swipe_switcher/assets/icon.png" width="96" alt=""/></p>
<h1 align="center">Swipe Switcher</h1>
<p align="center"><b>Control your PC with hand gestures.</b> Wave at your webcam to switch windows, minimise everything,<br/>
flip browser tabs, open apps or lock the screen. Windows 10/11 and Linux (X11 + Wayland), fully offline.</p>

<p align="center">
  <a href="../../releases/latest"><img src="https://img.shields.io/github/v/release/yashkumar13/swipe-switcher?style=for-the-badge&color=6d6afe" alt="Latest release"/></a>
  <a href="../../releases"><img src="https://img.shields.io/github/downloads/yashkumar13/swipe-switcher/total?style=for-the-badge&color=a35cff" alt="Downloads"/></a>
  <a href="../../actions"><img src="https://img.shields.io/github/actions/workflow/status/yashkumar13/swipe-switcher/build.yml?branch=main&style=for-the-badge&label=build" alt="Build"/></a>
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20Linux-3ddc97?style=for-the-badge" alt="Platforms"/>
</p>

<p align="center">
  <a href="../../releases/latest/download/SwipeSwitcher-Setup.exe"><b>⬇ Windows installer</b></a> &nbsp;·&nbsp;
  <a href="../../releases/latest"><b>⬇ Linux .deb</b></a>
</p>

<p align="center"><img src="docs/screenshot-home.png" width="85%" alt="Swipe Switcher app"/></p>

**How it works:** MediaPipe's trained hand-gesture model runs on the CPU (~10 ms a frame), and a tested gesture
engine turns hand shapes and movements into actions, with guards against accidental triggers.

## Download and use (no Python needed)

The installed app updates itself: when a new release is out it shows **Update now**.

Get the latest app from **[Releases](../../releases/latest)**:

**Windows 10/11:** `SwipeSwitcher-Setup.exe`
1. Run it and click through the installer (installs for your user, no admin needed).
2. If Windows says *"Windows protected your PC"*: **More info → Run anyway** (the app isn't code-signed yet).
3. Open **Swipe Switcher** from the Start menu and press the green **▶**.
(`SwipeSwitcher-windows.zip` is the same app without an installer.)

**Linux:** `swipe-switcher_<version>_amd64.deb` (Ubuntu, Debian, Mint, Pop!_OS)
1. Install it: double-click, or `sudo apt install ./swipe-switcher_*_amd64.deb`. Other distros: extract
   `SwipeSwitcher-linux.tar.gz` and run `./install.sh`.
2. Open **Swipe Switcher** from your apps menu and press **▶**.
3. On Wayland it asks once for permission to press keys: **Fix now** + your password.
4. GNOME: set a *Hide all normal windows* shortcut (Settings → Keyboard → Shortcuts → Navigation → Super+D)
   for "minimise all". 

The first start downloads the hand model (~8 MB); after that it runs offline. Full steps are in the
`README.txt` inside each download and in the app's **Help** tab.

## Gestures (default)

| Hand | Move | Does |
|---|---|---|
| ✋ open hand | swipe → right | next window (Alt+Tab) |
| ✋ open hand | swipe ← left | previous window (Alt+Shift+Tab) |
| ✋ open hand | swipe ↓ down | minimise **all** windows |
| ✋ open hand | swipe ↑ up | bring **all** windows back |
| ✌️ V sign | swipe → / ← | next / previous tab (Chrome, Edge, Firefox, VS Code…) |
| 👍 thumbs up | hold still ½ s | VS Code to the front, maximised |
| ☝️ index finger pointing up | hold still ½ s | Chrome (or Brave…) to the front, maximised |
| ✊ closed fist, knuckles to the camera | hold still 1 s | lock the computer (like Windows+L) |

**How to swipe:** show your open hand to the camera for a moment, then make one quick, straight move across about
a fifth of the picture. To go again the other way, pause first, or close your hand while bringing it back.

Every gesture can be remapped in the config (see *Change the gestures*).

## Not triggering by accident
Built from how other open-source gesture apps and HCI research deal with the "Midas touch" problem
(gestures you didn't mean):
- **Trained hand-shape model** (MediaPipe Gesture Recognizer) instead of guessing from finger positions.
- **Engage first:** a swipe only counts if an open hand / V sign was clearly recognised for a few frames in a row
  just before it. Talking with your hands, scratching your head or reaching for a cup doesn't do that.
- **Hold signs need the model to be sure** and the hand to be still for ½ s, and fire once per hold.
- **Return-stroke lock:** after a swipe, moving the other way (or dropping your arm) only counts after a pause,
  and has to be a bigger move.
- **Nearest hand only:** small hands far away (people walking past) are ignored.
- **One stroke, one action:** waves, diagonal moves and slow drifts are ignored; the rest of a long swipe can't
  fire twice.

## Run from source (developers)
Python 3.10+.
```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```
On Debian/Ubuntu you may first need `sudo apt install python3-venv python3-dev`.

**Linux on Wayland** (most new Ubuntu/Fedora): run once, then log out and back in:
```bash
sudo ./linux-setup.sh
```
**Linux X11:** optional `sudo apt install wmctrl` for the most reliable minimise / app focus.
**GNOME:** if it says there's no "hide all windows" shortcut, run the `gsettings` command it prints.
**Wayland + app gestures:** pin VS Code first and Chrome second in your dock (Super+1 / Super+2 open them).

## Run
```bash
python -m swipe_switcher                    # the app (play / pause, settings)
python -m swipe_switcher --cli --show --dry-run   # terminal mode: watch it detect, presses nothing
python -m swipe_switcher --cli --show --debug     # terminal mode, live, with the reason a move didn't count
```
Stop: Ctrl+C, or `q` in the preview.

## Change the gestures
Settings: `%APPDATA%\SwipeSwitcher\config.json` (Windows) or `~/.config/swipe-switcher/config.json` (Linux),
created on first run. Edit `"gestures"`:
```json
"gestures": {
  "right": "next_window", "left": "prev_window",
  "down": "minimize_all", "up": "restore_all",
  "tab_right": "next_tab", "tab_left": "prev_tab",
  "thumbs_up": "app:VS Code", "point_up": "app:Chrome", "fist": "lock_screen", "love_you": "none", "thumbs_down": "none"
},
"apps": {
  "VS Code": {"title": "Visual Studio Code", "program": "code"},
  "Chrome":  {"title": "Google Chrome", "program": "chrome"}
}
```
Actions: `next_window`, `prev_window`, `next_tab`, `prev_tab`, `minimize_all`, `restore_all`,
`lock_screen`, `app:<name in apps>`, `keys:<any shortcut, e.g. ctrl+shift+t>`, `none`.
Apps: `title` is part of the window title; `program` is how to start the app when it isn't open (`chrome`, `code`,
`spotify` or a full path). The open window is found by its program or title and maximised. `slot` (optional, Linux
Wayland only) is its dock position, used when it's already running.

Tuning: `swipe_distance` (0.20 of the picture), `swipe_time` (0.6 s), `hold_time` (0.5 s), `engage_frames` (3),
`min_hand_size` (0.12), `min_gesture_score` (0.5).

## Build the apps
Every push to `main` runs `.github/workflows/build.yml`: tests, then PyInstaller builds on Windows and Linux
(each self-tested), published as a GitHub release (`v<version>`). Locally: `pip install pyinstaller` then
`pyinstaller swipe-switcher.spec` → `dist/SwipeSwitcher/`.

## Tests
```bash
pip install pytest && python -m pytest tests
```
