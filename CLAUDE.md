# Swipe Switcher: handoff and handbook

> **This branch (`claude/stroke-swipes`) is the BETA app**, not main: main's code plus `brand.BETA = True` and beta
> names in packaging, spec and CI. Every push here publishes a GitHub pre-release `v<version>-beta` (never "latest").
> Bring main in with `git merge origin/main` (keep `BETA = True` and this branch's packaging / spec / CI). To promote a
> beta feature: copy its code + tests to main and keep main's `BETA = False` and packaging (see "Beta builds" in §8).

Read all of this before you change anything. This file is the project's memory: what the app does, how every part
works, every bug we hit and exactly how it was fixed, and the rules that stop a new feature from breaking an old one.

- Repo: https://github.com/yashkumar13/swipe-switcher (public). Work happens directly on `main`.
- Current version: **0.7.0** (`swipe_switcher/__init__.py`). Release notes: `packaging/RELEASE_NOTES.md`.
- Releases: https://github.com/yashkumar13/swipe-switcher/releases (CI builds every push to `main`).
- Download page (a claude.ai artifact the owner uses as the "install page"): slug
  `53f2abb6-704b-447f-8af8-243228dd4142`, https://claude.ai/artifact/BNF4VvyTK1aZDHWryhmZRs
- The owner tests on **Windows 11** (home PC) and **Ubuntu 26.04 LTS, GNOME 50, Wayland** (work PC).
  GNOME 50 has no X11 session: assume Wayland on Linux.

---

## 0. Rules: read before every change (this is how old features stay working)

A previous session added features and broke existing ones. These rules exist so that never happens again.

1. **Run the whole test suite before and after every change:** `python -m pytest -q tests` (103 tests, about 10 s with the GUI test).
   All must pass. Never delete, skip, weaken or "update to match" an existing test to make a change pass. If an
   old test fails, your change broke a feature: fix the change. The only exception: the owner explicitly asked
   for that behaviour to change. Then say so in the commit message.
2. **Every guard in section 5 exists because of a real bug in section 8.** Don't remove or loosen one (a
   threshold, a lockout, a check) unless the owner asks, and re-run `tests/test_reliability.py` after any
   change to `gestures.py`, `tracker.py` or `engine.py`.
3. **Add a test for every bug you fix and every feature you add.** Check that the test fails on the old code
   (`git stash`, run it, `git stash pop`), as was done for every fix since 0.5.7.
4. **Data shapes are shared between files.** History rows in `GestureDetector.history` are 6-tuples
   `(t, x, y, pose, sure, open_)`, read in `gestures.py` *and* `engine.draw()`. App rows in the GUI are
   6-tuples `(card, name, title, program, slot, mode)`, read in several GUI methods. If you change a shape,
   `grep` every reader. A missed reader caused the 0.5.7 crash. Prefer `a, b, *_ = row` when unpacking.
5. **Keep Windows and Linux working together.** Any change to app launching, key presses or window handling
   needs a branch for `windows`, `x11` and `wayland` (`keys.session_kind()`). Every program the app starts goes
   through `env=child_env()` (see bug 0.5.9).
6. **Config changes need a migration.** If you change defaults in `Config`, bump `version` and add a step in
   `config.load()` so existing users' files are upgraded, not wiped. New optional per-app keys (like `mode`) can
   just default with `.get()`.
7. **The GUI must stay responsive:** no horizontal scrolling. Pages reflow in `Window._reflow()` (bug 0.5.6).
   New wide widgets need wrapping labels or a reflow rule.
8. **A failure in one action or the preview must never stop gesture control:** keep the `try/except` around
   `actions.handle()` and `draw()` in `engine._loop`.
9. Ship only through the release flow in section 7, and **update the download page after every release**.

---

## 1. What it is

A desktop app that watches the webcam and turns hand gestures into window, tab and app control. It runs on
**Windows 10/11 and Linux (X11 and Wayland)**, offline, on the CPU. Python + MediaPipe + OpenCV + PySide6, packaged
with PyInstaller into a Windows installer (`SwipeSwitcher-Setup.exe`, Inno Setup) and a Linux `.deb`, with
in-app updates from GitHub releases.

The project was started as "Alt+Tab with a webcam", then grew into a full app. It is separate from the owner's
other projects (Binjo / movie-it, an IPO tracker): never mix code or repos.

---

## 2. Working with the owner

- Talks in short voice-typed messages. Wants short, direct replies and real fixes, tested before saying "done".
- Wants **files and links directly** (installers sent in chat / the download page), not "go to GitHub".
- Every release: bump the version, write release notes, push, **watch CI to the end**, then **update the
  download page** and tell the owner the version number.
- Wants project repos public. Before making anything public, scan for secrets. A cloud session can't change repo
  visibility: ask the owner to flip it.
- Commits: author `yashkumar13 <yashkumar13@users.noreply.github.com>` (never the owner's real email). No model
  names in commits.
- Check facts before stating them (e.g. whether a build finished: query the GitHub API, don't guess).

---

## 3. Code map

```
app.py                      PyInstaller entry. `--selftest` imports everything, checks the model + apps (CI runs it)
swipe-switcher.spec         PyInstaller onedir spec (icon, assets, MediaPipe data)
swipe_switcher/
  __init__.py               __version__
  __main__.py, main.py      `python -m swipe_switcher`: GUI by default; CLI flags --cli --show --camera --any-hand
                            --dry-run --debug
  gui.py        (~1240 l)   PySide6 window: Home, Gestures, Apps, Settings, Help pages; tray; single instance;
                            updater UI; responsive reflow
  engine.py                 Engine.run(stop): camera -> tracker -> detector -> actions loop on a thread; draw() =
                            preview overlay; events to the GUI: status / gesture / reason / frame
  camera.py                 OpenCV capture on its own thread; read(last_seq) returns (seq, t, frame) or None
  tracker.py                MediaPipe GestureRecognizer (VIDEO mode, 2 hands, nearest hand wins), model download
  gestures.py               GestureDetector: pure Python, all the gesture logic and guards (unit-tested)
  actions.py                gesture -> action (Alt+Tab chain, tabs, minimise/restore all, lock, apps, custom keys)
  apps.py                   find / focus / maximise / start apps per OS; KNOWN app profiles; PRESETS; dock slot
  keys/                     key presses: pynput (Windows SendInput, X11 XTest), uinput via evdev (Wayland)
  system.py                 child_env(), autostart, app-menu launcher, Linux uinput permission fix (pkexec)
  config.py                 Config dataclass (JSON in %APPDATA%\SwipeSwitcher or ~/.config/swipe-switcher), migrations
  updater.py                GitHub latest release check, download, silent install, restart
  assets/                   Inter fonts, icon.png, chevron.svg
packaging/                  windows-installer.iss, build-deb.sh, make_icon.py, icon.ico, READMEs, RELEASE_NOTES.md
tests/                      test_gestures, test_reliability, test_apps, test_child_env, test_preview, test_updater
.github/workflows/build.yml test -> build (Windows + Linux, self-test) -> release
```

**One frame, end to end:** `camera.read` → mirror (`cv2.flip`) → shrink to `process_width` → `tracker.find()`
returns `(landmarks, pose, sure)` for the nearest hand → `detector.update(t, x, y, pose, sure, openness)` returns a
gesture name or None → `actions.handle(gesture)` → GUI events. With no hand for `idle_after` s the loop drops to
`idle_fps`.

---

## 4. Features (all working as of 0.6.0)

**Gestures (defaults, all remappable on the Gestures page)**

| Hand | Move | Default action |
|---|---|---|
| ✋ open hand | swipe right / left | next / previous window (Alt+Tab, Alt held ~1 s so swipes chain) |
| ✋ open hand | swipe down | minimise all windows (Win+D / wmctrl / desktop's show-desktop keys) |
| ✋ open hand | swipe up | bring all windows back |
| ✌️ V sign | swipe right / left | next / previous tab (Ctrl+Tab / Ctrl+Shift+Tab) |
| 👍 thumbs up | hold ½ s | VS Code (switch to it maximised, or start it) |
| ☝️ index up | hold ½ s | Chrome (Brave etc. selectable) |
| ✊ upright fist | hold 1 s | lock the computer |
| 🤟 / 👎 | hold | free to assign (none by default) |
| ✋ open hand | hold still ~0.8 s, move, close/lower | **window picker** (beta 0.7.1): Alt+Tab switcher stays open, sideways = pick, close hand or lower it = switch (Settings toggle `palm_picker`) |

Actions available: next/prev window, next/prev tab, minimise all, restore all, lock screen, open any app from the
Apps list, custom key combo (`keys:ctrl+shift+t`), none.

**App**
- Home: big play/pause, status chip, last gesture + counter, "Didn't count: <reason>" line, live camera preview
  toggle (off saves CPU), "Your gestures" tiles, update banner.
- Gestures page: one card per gesture with an action dropdown (+ custom keys box).
- Apps page: app rows (name, window title, program, Linux slot) + **"If it's already open: Switch to it
  (maximised) / Always open a new window"** per app (0.6.0). "Add an app" menu: Chrome, Brave, Edge, Firefox,
  VS Code, Spotify, Other app.
- Settings: swipe length, hold time, open-hand-only, camera number, start with computer (opens minimised and
  starts), add to Start/apps menu, fix key permission (Linux Wayland), updates (auto-check toggle, Check now),
  settings file path. Help page with tips and Linux notes.
- Closing the window **hides it to the tray** and gestures keep running (`brand.CLOSE_TO_TRAY`, owner's choice
  since 0.7.0). Quit is in the tray menu; with no tray available, X quits. One instance only: a second launch brings
  the first window forward.
- Responsive layout: cards stack and tiles reflow on narrow windows; min size 640×480.
- In-app updates: banner "Update now" → downloads the installer from the latest GitHub release and installs
  silently, then reopens.
- Icon: violet tile with a white hand and swipe chevrons (green dot while running).

**Installers**
- Windows: per-user Inno Setup installer (no admin), Start-menu + optional desktop shortcut, uninstaller (also
  removes autostart), closes the running app on update. Portable zip too.
- Linux: `.deb` → `/opt/swipe-switcher`, `/usr/bin/swipe-switcher`, menu entry, icon, udev rule giving the
  logged-in user `/dev/uinput` (Wayland keys), uinput module autoload. **Depends: wmctrl**. Portable tar.gz too.

---

## 5. Gesture engine: every guard and why (gestures.py / tracker.py)

Positions are the palm centre in the mirrored image, 0..1, y grows downwards.

**Hand shapes.** MediaPipe Gesture Recognizer labels map to poses: Open_Palm→open, Victory→two, Thumb_Up→thumbs_up,
ILoveYou→love_you, Thumb_Down→thumbs_down, Closed_Fist→fist, Pointing_Up→point_up. `resolve_pose()` adds:
- hold signs need model score ≥ `HOLD_MIN_SCORE` 0.65, else not "sure"; **except** "Thumb_Up" at 0.5–0.65 when
  `thumbs_up_shape()` passes (owner's request, 0.6.4: right hand stuck at 64%);
- 👍/👎 must pass `thumb_points()` geometry (thumb really up/down), or a fist labelled thumbs-up becomes a fist;
- ✊ must be upright (`fist_upright()`: wrist below the knuckles), else "other".
- 👍 must also pass `thumb_out()` (beta 0.7.3, owner: a fist with the thumb a little up fired thumbs up): tip ≥
  `THUMB_ABOVE` 0.4 palm above the top knuckle and ≥ `THUMB_OUT` 0.5 palm from the index knuckle; applies to the
  confident label, the 50–65% rule and the `thumbs_up_shape()` rescue.
- Back of the hand (beta 0.7.3, owner): `palm_facing(lm, handed)` = sign of the wrist→index × wrist→pinky winding
  vs MediaPipe's Left/Right label (on the mirrored picture a right palm has the index knuckle left of the pinky;
  in 2D a right back looks like a left palm, so the label decides). `tracker.find` turns an open hand / V sign
  into (other, unsure) when `back_of_hand()`: handedness score ≥ `BACK_HAND_SCORE` 0.8 and not edge-on
  (`BACK_EDGE`). Settings → Palm only (`palm_only`). Tests: `test_back_of_the_hand_is_not_an_open_palm`,
  `test_tracker_drops_a_hand_showing_its_back` (needs mediapipe + libgles2, skips otherwise).
- Fallback finger-geometry pose (`hand_pose`) only counts for swipe shapes and never as "sure".
- Exception (0.6.1): `thumbs_up_shape()` (4 fingers curled, thumb up ≥ 0.4 palm, within ~40° of vertical, passes
  `thumb_points`) makes a sure thumbs up when the model said None / Closed_Fist / low score, or a 0.5–0.65
  "Thumb_Up". Never overrides another confident label.
- `pose_problem()` gives the "Didn't count" text for a rejected hold sign; tracker keeps `why` and `raw` (model
  label + score, drawn in the preview).

**Swipes** (`_swipe`), in order:
1. Engage first: an open hand / V sign recognised `engage_frames` (3) frames in a row **while steady** (moved
   < `still_speed` × `ENGAGE_STILL` 2 over the last `STEADY_SPAN` 0.1 s, measured over the span, not frame to frame:
   landmark jitter) allows swipes for `engage_window` (1.2 s). Becoming engaged clears the history (the lift
   before it isn't a swipe); each fired swipe renews the window (chains). Stops talking-with-hands and
   lifting-the-hand accidents (bug 0.6.3).
2. `settle_time` 0.15 s after the hand appears: raising your hand into view isn't "up".
3. Window `swipe_time` 0.6 s; distance ≥ `swipe_distance` 0.20 (sideways) or 0.20 × `VERTICAL_EXTRA` 1.1 (up/down).
4. `AXIS_SWITCH_TIME` (1.0, 2.0): after up/down, sideways waits 1 s; **after sideways, up/down waits 2 s** (the arm
   drops and lifts between left/right swipes; bug 0.5.5).
5. Reverse within `return_window` 2 s needs a pause (`rested`) and 1.5× distance; **except up after down once
   rested: normal distance** (restore after minimise; bug 0.5.8).
6. Straightness: cross drift ≤ 0.6 × main (up/down: ≤ `VERTICAL_CROSS` 0.4). Waves rejected (path ≤ 1.6 × distance).
7. Direction change soon after a swipe without a pause → rejected ("hand coming back").
8. `_closing()`: a sure non-swipe pose in the last 3 frames rejects; an **openness drop > 30% rejects only
   downward strokes** (closing a fist moves the palm down; lifting the arm tilts the palm and fingers look
   shorter; bugs 0.5.4 / 0.5.8).
9. Shape: ≥ `pose_ratio` 35% of frames open (V sign → tabs), when `require_open_palm`.
10. `cooldown` 0.5 s, history cleared after firing: one stroke = one action.

**Window picker** (beta 0.7.1, `_pick_begin` / `_pick` / `_pick_end`, owner's request): an open hand, sure and
`steady`, staying within `PICK_STILL` 0.05 (1€-smoothed) of one spot for `picker_hold` 0.8 s → `pick_start` (a slow
drift is not "still": `test_slow_drift_is_ignored` caught that). While picking only picker events come out: every
`picker_step` 0.07 of smoothed sideways movement → `pick_next` / `pick_prev` (the anchor moves one step at a time:
hysteresis, jitter never steps); a stroke faster than `PICK_FLICK` 1.0 widths/s moves **one** window only (a habitual
swipe after a long pause must not skip four windows); `PICK_END_FRAMES` 3 sure non-open frames, the hand gone
> `lost_grace`, or `PICK_MAX` 20 s → `pick_done`, which also sets `last_swipe_t` (the closing fist doesn't lock) and
drops engagement (lowering the hand isn't a swipe). `actions._pick`: start = Alt down, Tab, Shift+Tab (switcher open
on the current window: letting go without moving changes nothing); if Alt is still held from a swipe it carries on
from that window; `tick()` never lets go of Alt while picking; done = Alt up. Same keys on all three platforms.
GNOME's Alt+Tab switches **apps** (windows grouped), so since beta 0.7.2 the app sets it itself (owner: "no terminal
commands, just the app"): `actions.gnome_every_window(on)` binds switch-windows to Alt+Tab and switch-applications to
Super+Tab via gsettings (only on GNOME, only if not already so), on engine start when `cfg.every_window` (default on);
turning the Settings switch off resets the four keys to GNOME's defaults. Tests: `tests/test_picker.py`,
`tests/test_every_window.py`.

**Holds** (`_hold`): pose held still (speed < 2 × `still_speed`) for `hold_time` 0.5 s (✊ and 👎: 2× = 1 s,
`LONG_HOLD`), fires once per hold. ✊ is ignored for `FIST_AFTER_SWIPE` 2 s after a swipe (closing the hand to bring
it back). Unsure / blurry frames shorter than `HOLD_GRACE` 0.35 s don't reset the timer; switching to an open hand
does. While a hold sign is shown, swipe reasons are suppressed (bug 0.5.9).

**Other:** nearest (biggest) hand only, `min_hand_size` 0.12; tracker loss up to `lost_grace` 0.3 s forgiven
(motion blur); MediaPipe timestamps forced strictly increasing.

---

## 6. Platform behaviour

| | Windows | Linux X11 | Linux Wayland (owner's Ubuntu 26.04) |
|---|---|---|---|
| Keys | pynput SendInput | pynput XTest | evdev uinput virtual keyboard (needs /dev/uinput access: udev rule in the .deb, or Settings → Fix key permission) |
| Minimise / restore all | Win+D (toggle) | `wmctrl -k on/off` | desktop show-desktop keys (GNOME binding read via gsettings; warns if unset) |
| Find + switch to app | EnumWindows (skips cloaked/tool/owned), match exe name then title; ShowWindow(MAXIMIZE) + SetForegroundWindow after an Alt tap | `wmctrl -lx` by WM_CLASS then title; `-i -a` + maximize | running? (/proc stat, zombies ignored) → **Super+N of its pinned dock position** (from `gsettings get org.gnome.shell favorite-apps`, matched by `.desktop` id or by what the launcher's Exec / StartupWMClass runs (`desktop_runs`), or the manual Slot), **no maximise keys** (0.6.2); else XWayland via wmctrl; else **show "pin it to your dock", never open a duplicate** |
| Start app | App Paths registry, known paths, PATH (.cmd → sibling exe), detached | PATH / flatpak, `child_env()` | same |
| New-window mode | start with `--new-window`, wait for a window not in the "before" set, maximise | same with wmctrl | start with `--new-window` |
| Lock | `LockWorkStation()` (faked Win+L is ignored) | loginctl lock-session → xdg-screensaver → super+l | same |

`apps.KNOWN` holds per-app process names, WM classes, Windows paths, Linux commands, flatpak id, `.desktop` ids
(snap/flatpak variants included) and `new_args`. Unknown apps get a profile built from their program name.

---

## 7. Config, CI, releases, updater, download page

**Config** (`config.py`): version **9**. Migrations in `load()`: v4→5 drop slots/add program, v5→6 add Brave,
v6→7 thumbs_down lock, v7→8 lock moves to fist, v8→9 point_up takes love_you's app. Unknown older versions are
replaced with defaults. Per-app optional keys: `title`, `program`, `slot` (1-9), `mode` ("new" only when chosen).

**CI** (`.github/workflows/build.yml`, every push to main):
1. `test` (ubuntu, Python 3.12, `pip install pytest numpy opencv-python-headless`, **no mediapipe / PySide6**:
   tests must import without them; see `tests/test_preview.py` for the tracker stub).
2. `build` (windows-latest + ubuntu-22.04): PyInstaller, `--selftest` on the frozen app (xvfb on Linux), Inno
   Setup (`iscc /DAppVersion=…`), `packaging/build-deb.sh`.
3. `release`: `gh release create/upload --clobber` tag `v<version>` with SwipeSwitcher-Setup.exe,
   swipe-switcher_<v>_amd64.deb, SwipeSwitcher-windows.zip, SwipeSwitcher-linux.tar.gz.

**Release steps**
1. All tests pass locally.
2. Bump `__version__`, add a "New in x.y.z" paragraph at the top of `packaging/RELEASE_NOTES.md` (the previous
   one becomes "**x.y.z:**").
3. Commit + `git push origin main`.
4. Watch the run (`gh api repos/yashkumar13/swipe-switcher/actions/runs?per_page=3`, then `/jobs`) until
   `release` succeeds and `releases/latest` shows the new tag. Logs: `gh api …/actions/jobs/<id>/logs`.
   (`gh run`/`gh release` porcelain may be blocked in cloud sessions; use `gh api` REST.)
5. Update the download page: `edit_version` on slug `53f2abb6-704b-447f-8af8-243228dd4142` replacing the old
   version in its 10 places (meta description, "Version x ·" tag, 4 download URLs `releases/download/vX/…`, the
   .deb file name label, the release-page link, the `sudo apt install ./swipe-switcher_X_amd64.deb` line, the
   footer). Get the live `base_version` from `get_artifact` first.
6. Tell the owner the version and that it's live.

Never reuse a version that already started releasing: bump instead (the updater compares versions).

**Updater** (`updater.py`): `install_kind()` = "windows" (an `unins*.exe` beside the exe), "deb" (exe under
`/opt/swipe-switcher`), else "" (opens the release page). Windows runs Setup `/SILENT /SUPPRESSMSGBOXES
/NORESTART /CLOSEAPPLICATIONS` detached and quits (installer relaunches). Linux: `pkexec sh -c 'apt-get install -y
"$0" || dpkg -i "$0"' file.deb` (apt pulls new dependencies such as wmctrl), then restarts itself.

---

## 8. Bug history: symptom → root cause → fix (→ guarding test)

**Setup / early versions (0.2–0.4)**
- `pip install` → "externally-managed-environment" on Ubuntu → use a venv (README); later irrelevant with installers.
- Wayland: `UInputError: "/dev/uinput" cannot be opened for writing` → needs write access to /dev/uinput:
  `linux-setup.sh` / Settings "Fix key permission" (pkexec udev rule + input group), quick fix `sudo setfacl -m
  u:$USER:rw /dev/uinput`; the .deb installs udev rule `KERNEL=="uinput", SUBSYSTEM=="misc", TAG+="uaccess",
  OPTIONS+="static_node=uinput"` + module autoload.
- UI "too basic" → 0.4.0 PySide6 redesign (rounded cards, Inter font, sidebar).
- CI Linux self-test couldn't load MediaPipe → install libgles2 in the build job.

**0.4.1:** 👍/🤟 opened Copilot / This PC and snapped a window to half screen → they pressed Win+1/Win+2 (taskbar
slots) and Win+Up. → Find the window by process exe / title (EnumWindows, 64-bit-safe ctypes argtypes), maximise
and focus it, or start the program; all slot/Win+Up fallbacks removed. (`test_no_taskbar_keys_when_app_missing`)

**0.4.2:** closing left copies in the tray / running in background → closeEvent quits, tray hidden before quit,
`os._exit` after `app.exec()`, single instance via QLocalServer `swipe-switcher-<user>`.

**0.4.3:** no Brave option → Brave/Edge/Firefox/Spotify profiles + presets; config v6.

**0.5.0:** zip instead of installer → Inno Setup + .deb, updater, icon.

**0.5.1–0.5.3:** lock gesture. Faked Win+L ignored by Windows → `LockWorkStation()`. A fist was read as thumbs up and
opened VS Code → thumbs geometry check + upright-fist check; lock moved to ✊ (config v8); ☝️ opens the browser
(config v9). (`test_fist_labelled_thumbs_up_does_not_open_apps`, `test_lock_fist_must_point_up`)

**0.5.4:** closing the open hand into a fist minimised everything (palm centre moves down) → openness tracking,
`_closing()`. (`test_closing_the_hand_is_not_a_swipe_down`)

**0.5.5:** left-right-left caused minimise/restore (arm drops and lifts between sideways swipes) → 2 s up/down
lockout after sideways, stricter vertical straightness/length. (`test_left_right_left_never_minimises`)

**0.5.6:** content cut off on the right when the window was resized → horizontal scrollbar off, `QBoxLayout` Home
row switches to vertical below 980 px, gesture tiles 4/2/1 columns, Gestures cards 2/1, wrapping labels, min size
640×480 (`Window._reflow`).

**0.5.7:** "Problem: ValueError: too many values to unpack (expected 4)", gesture control stopping after a few
seconds or one gesture → `engine.draw()` unpacked 4 values from history rows that 0.5.4 had grown to 6; it only
ran with Preview on. → `for _, x, y, p, *_ in …`; `draw()` and `actions.handle()` wrapped so errors are logged,
not fatal. (`test_preview_draws_with_hand_history`.) CI follow-up: the test job lacked numpy/OpenCV, then
mediapipe → installed numpy + opencv-headless, stubbed the tracker in the test.

**0.5.8:** swipe up unreliable (86%) and up-after-down (restore) ignored → lifting the arm tilts the palm, read as
"closing"; reverse needed 1.5× (~38% of frame height) → openness check only for downward strokes, no 1.5× for up
after down once rested, `VERTICAL_EXTRA` 1.25 → 1.1. (`test_swipe_up_while_palm_tilts_back`,
`test_up_after_down_restores_after_a_pause`, `test_reliability.py`)

**0.5.9:** (a) Linux: Chrome/Brave/VS Code gestures did nothing → the PyInstaller app sets `LD_LIBRARY_PATH` (and Qt
paths) to its bundled libs; started programs inherited it and died. → `system.child_env()` restores the user's
environment; used for every subprocess (apps, wmctrl, gsettings, lock, pkexec, updater).
(`test_started_apps_dont_get_the_bundles_libraries`.) (b) Thumbs up sometimes never fired and showed "too short"
→ one unsure frame reset the hold timer; swipe reasons shown during holds → `HOLD_GRACE`, reasons suppressed while
holding. (`test_thumbs_up_hold_survives_unsure_frames`)

**0.6.0:** Linux opened a new Chrome/VS Code window every time instead of the open one → Wayland can't look up
windows, so the app just started the program again. → Dock position Super+N (auto from GNOME favorites), XWayland
wmctrl attempt, otherwise a "pin it to your dock" message and no duplicate; per-app "switch to it / always new
window" option; .deb depends on wmctrl; updater uses apt. (`test_wayland_open_but_not_pinned_does_not_open_a_second_window`
and the other tests after the "0.6.0" comment in `test_apps.py`)

**0.6.1:** (a) right-hand thumbs up never recognised (left worked) → the model labels some hands' thumbs up as a
fist / nothing → `thumbs_up_shape()` geometry rescue. (`test_thumbs_up_counts_with_either_hand_when_the_model_misses_it`,
`test_shape_check_does_not_turn_other_hands_into_thumbs_up`.) (b) Ubuntu: VS Code pinned, thumbs up recognised, nothing
opened → `running()` counted zombie processes: `/usr/bin/code` is a script that exits after starting VS Code and
stays a zombie child of the app, so VS Code looked open forever (also made `test_wayland_starts_program` flaky) →
skip Z/X states (`test_finished_launcher_is_not_a_running_app`); and `slot_in()` counted pinned apps that aren't
installed (GNOME's dock hides them) → `desktop_installed()` check, case-sensitive file names
(`test_dock_position_skips_pinned_apps_that_are_not_installed`, `test_dock_slot_reads_desktop_files`). (c) The GUI
threw all logs away → `config.FileLog` writes `swipe-switcher.log` beside config.json (path shown in Settings).

**0.6.2:** Ubuntu: switching to a full-screen Chrome made it smaller → after Super+N the app pressed the maximise
keys (Super+Up), which Ubuntu's tiling toggles → owner asked for focus only: Wayland presses just Super+N. Windows
(ShowWindow MAXIMIZE) and X11 (wmctrl add,maximized: idempotent) unchanged. (`test_wayland_open_app_is_switched_to_through_the_dock`
updated at the owner's request.)

**0.6.3:** lifting a V sign (or open hand) into place switched tabs/windows before any swipe → the shape engaged
swipes while the hand was still rising, and the lift's curve up and out to the side passed as a sideways stroke →
engage only while steady over 0.1 s, clear history on engaging, renew the window on each swipe. Checked against
landmark jitter (σ 0.004–0.012 per frame: same rate as before). (`test_lifting_the_hand_into_view_is_not_a_swipe`,
`test_swipe_right_after_lifting_and_a_short_pause_still_works`)

**0.6.4:** (a) right-hand thumbs up stuck at "64% sure, needs 65%" → owner asked: 0.5–0.65 "Thumb_Up" counts when
`thumbs_up_shape()` confirms (`test_thumbs_up_at_64_percent_counts_when_the_shape_is_clear`; two asserts in
`test_fist_labelled_thumbs_up_does_not_open_apps` updated at the owner's request, fist-with-thumb-across still
rejected). (b) VS Code pinned but "pin VS Code to your dock" → its favorite-apps id wasn't one of the known ids →
`desktop_runs()` matches a pinned launcher by its main Exec program (env/VAR= skipped, flatpak id) or
StartupWMClass; when not found the log lists the pinned apps (`apps.last_favorites`).
(`test_pinned_app_found_by_what_its_launcher_runs`)

---

**0.7.0** (tested by the owner as 0.6.5 / 0.6.6 beta): a small wind-up or the returning hand fired the wrong
direction, because a swipe fired after the first 20% of movement → `_stroke()` judges the whole stroke: a candidate from
`_swipe()` stays `pending` until the hand slows to half its peak speed, or fires at once on a long fast stroke; positions
go through a 1€ filter (`OneEuro`). The X now hides to the tray. The simulated paths in the tests rest briefly after each
stroke because swipes fire at its end.

**Beta builds:** `swipe_switcher/brand.py` `BETA = True` makes a separate app (own name, settings, AppId, .deb, lock, no
updates). The branch `claude/stroke-swipes` carries that switch plus beta names in packaging, spec and CI, and every push
there publishes a pre-release `v<version>-beta`, which the normal updater ignores. New, camera-untested features go there
first. To promote: copy the code and tests to main, but keep `BETA = False` and main's packaging / spec / CI files.

## 9. Testing

- `python -m pytest -q tests`: 81 tests. No camera needed: hand paths are simulated frame by frame (30 fps).
  `tests/test_gestures.py` covers each guard and old bug; `tests/test_reliability.py` runs 200 noisy, arcing
  swipes per direction (must recognise ≥ 196/200) and real sequences (down-pause-up restores, no minimise in
  left-right-left). On 0.5.6 code it fails with "up: only 166/200".
- GUI smoke test without a screen: `QT_QPA_PLATFORM=offscreen`, create `gui.Window()`, resize to several widths,
  check each `QScrollArea`'s `widget().minimumSizeHint().width() <= viewport().width()`, `w.grab().save(...)` and
  look at it. Point `config.config_path` at a temp dir first so you don't touch real settings.
- Frozen-app checks: `pyinstaller swipe-switcher.spec` then `dist/SwipeSwitcher/SwipeSwitcher --selftest`
  (CI does this on both OSes).
- **Not testable here:** real camera input, real Windows window switching, real Wayland dock switching. Say so
  when you report, and ask the owner to try it.

---

## 10. Known limits and open items

- Wayland switching needs the app **pinned** to the dock (Super+1..9/0 = first 10 pinned apps). Unpinned + open →
  message only. KDE Wayland: only the manual Slot works (no favorites lookup).
- GNOME without a show-desktop shortcut: swipe down/up can't work; the app logs the `gsettings` command to set
  Super+D (Ubuntu sets one by default).
- 0.6.0's dock switching, the 0.5.9 launch fix and 0.6.1's thumbs-up / VS Code fixes are not yet confirmed on the
  owner's Ubuntu PC. Ask for `~/.config/swipe-switcher/swipe-switcher.log` if something still fails.
- Ideas raised, not built: pinch to click, volume/media gestures, per-app profiles, two-hand gestures.
- The owner's to-dos: pin swipe-switcher on the GitHub profile, add repo topics.

## 11. Adding a feature safely (checklist)
1. Read the files you'll touch and every reader of any data you change (`grep`).
2. Write the test first; watch it fail.
3. Implement for windows, x11 and wayland.
4. Run all tests and the reliability test; GUI changes: offscreen smoke test at 640, 900, 1300 px.
5. Config defaults changed? Version bump + migration.
6. Release flow (section 7), download page, release notes, then add the change to section 8 of this file.
