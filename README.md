# Swipe Switcher

Control your windows with hand gestures in front of the webcam. Windows 10/11 and Linux (X11 + Wayland).
Runs fully offline: MediaPipe's trained hand-gesture model on the CPU (~10 ms a frame).

## Gestures (default)

| Hand | Move | Does |
|---|---|---|
| ✋ open hand | swipe → right | next window (Alt+Tab) |
| ✋ open hand | swipe ← left | previous window (Alt+Shift+Tab) |
| ✋ open hand | swipe ↓ down | minimise **all** windows |
| ✋ open hand | swipe ↑ up | bring **all** windows back |
| ✌️ V sign | swipe → / ← | next / previous tab (Chrome, Edge, Firefox, VS Code…) |
| 👍 thumbs up | hold still ½ s | VS Code to the front, maximised |
| 🤟 "I love you" (thumb + index + pinky) | hold still ½ s | Chrome to the front, maximised |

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

## Install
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
python -m swipe_switcher --show --dry-run   # watch it detect, presses nothing
python -m swipe_switcher --show --debug     # live, with preview and the reason a move didn't count
python -m swipe_switcher                    # background, no preview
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
  "thumbs_up": "app:VS Code", "love_you": "app:Chrome"
},
"apps": {
  "VS Code": {"title": "Visual Studio Code", "slot": 1},
  "Chrome":  {"title": "Google Chrome", "slot": 2}
}
```
Actions: `next_window`, `prev_window`, `next_tab`, `prev_tab`, `minimize_all`, `restore_all`,
`app:<name in apps>`, `keys:<any shortcut, e.g. ctrl+shift+t>`, `none`.
Apps: `title` is part of the window title (Windows, X11); `slot` is the app's position in the taskbar / dock
(used on Wayland).

Tuning: `swipe_distance` (0.20 of the picture), `swipe_time` (0.6 s), `hold_time` (0.5 s), `engage_frames` (3),
`min_hand_size` (0.12), `min_gesture_score` (0.5).

## Tests
```bash
pip install pytest && python -m pytest tests
```
