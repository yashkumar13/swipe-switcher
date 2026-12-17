# Swipe Switcher — plan

Control windows with hand swipes in front of the webcam. Windows 10/11 + Linux (X11 and Wayland).

## Phase 1 — the four gestures (building now)

| Gesture | Action | Windows | Linux X11 | Linux Wayland |
|---|---|---|---|---|
| Swipe right | Next window | Alt+Tab | Alt+Tab | Alt+Tab |
| Swipe left | Previous window | Alt+Shift+Tab | Alt+Shift+Tab | Alt+Shift+Tab |
| Swipe down | Minimise all (show desktop) | Win+D | `wmctrl -k on` (falls back to desktop shortcut) | desktop shortcut |
| Swipe up | Bring them all back; if nothing is minimised, maximise the current window | Win+D again / Win+Up | `wmctrl -k off` / `wmctrl -r :ACTIVE: -b add,maximized_vert,maximized_horz` | shortcut again / maximise shortcut |

Quick swipes left/right keep Alt held so you can flick through several windows; Alt is released ~1 s after the last one.

### Research findings
- **Hand tracking:** MediaPipe Hand Landmarker (Tasks API, VIDEO mode): 21 points per hand, CPU-only, offline after
  an ~8 MB one-time model download. Works on Windows and Linux.
- **Key presses on Windows:** `SendInput` via pynput. Win+D toggles the desktop (press again to restore). That's more
  reliable than Win+M / Win+Shift+M: Microsoft's own shortcut page lists Win+Shift+M with a different meaning.
- **Linux X11:** XTest via pynput for keys; `wmctrl` (EWMH) shows/hides the desktop and maximises windows on almost
  every X11 window manager without depending on shortcuts.
- **Linux Wayland:** apps can't fake key presses or move windows. The way through is a virtual keyboard on
  `/dev/uinput` (python-evdev), which needs a one-time permission (`linux-setup.sh`: udev rule + `input` group).
- **Show-desktop shortcut differs per desktop:** KDE Plasma = Meta+D (Plasma 6). GNOME has **no default** in vanilla
  GNOME (Ubuntu's may differ). The app reads GNOME's real binding with `gsettings`; if there is none it prints the
  one command to set Super+D. Cinnamon = Super+D, XFCE / MATE = Ctrl+Alt+D. All overridable in the config.
- **Maximise shortcut:** Windows/GNOME/Cinnamon = Super+Up, KDE = Meta+PgUp, XFCE = Alt+F10.

### Avoiding false triggers
- Only swipes made with an **open hand** count (at least 3 of 4 fingers stretched out).
- **Settle time:** the hand must be in view ~0.2 s before a swipe counts (raising your hand into view isn't "up").
- **One clean stroke:** a wave back and forth is ignored (path length vs distance check).
- **Return block:** for 1 s after a swipe only the same direction counts, so bringing your hand back or dropping
  your arm doesn't fire another gesture.
- Distance (30% of the frame), speed (0.45 s), cooldown — all in the config file.

### Code layout
```
swipe_switcher/
  main.py       camera loop, preview, CLI flags
  tracker.py    MediaPipe wrapper + model download
  gestures.py   swipe detector (pure Python, unit-tested)
  actions.py    what each gesture does, per OS/desktop
  config.py     JSON config with defaults (%APPDATA%\SwipeSwitcher, ~/.config/swipe-switcher)
  keys/         key presses: pynput (Windows, X11), uinput (Wayland)
tests/          gesture tests with simulated hand paths (no camera)
linux-setup.sh  one-time Wayland permission
```

### Phase 1 test checklist (on your PC)
1. `python -m swipe_switcher --show --dry-run` → swipes are labelled in the preview, no keys pressed.
2. Drop `--dry-run` → left/right switch windows; down shows the desktop; up brings windows back / maximises.
3. Talk with your hands, reach for the mouse, wave → nothing should fire. Tune `config.json` if needed.

## Phase 1.5 — done
Trained hand-shape model (MediaPipe Gesture Recognizer), engage-before-swipe, return-stroke lock, nearest hand
only, minimise all / bring all back, app gestures (👍 VS Code, 🤟 Chrome), remappable gestures in the config.

## Phase 2 — make it an app
Play / pause button (tray icon + app-menu launcher), a settings screen to remap gestures with dropdowns,
pause/resume hotkey, Show preview from the tray, start on login,
camera picker, lower frame rate when idle (already in), settings window.

## Phase 3 — package
PyInstaller single executable per OS (Windows `.exe`, Linux AppImage), autostart entries, README screenshots.

## Later ideas
Custom gesture → action mapping, pinch to click, volume/media gestures, per-app profiles, two-hand gestures.
