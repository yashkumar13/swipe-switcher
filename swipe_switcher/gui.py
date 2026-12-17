"""Swipe Switcher app: play / pause, camera preview, gesture settings, tray icon. Windows + Linux (Qt)."""

import copy
import sys
import threading

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFrame,
                               QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow, QMenu,
                               QMessageBox, QPushButton, QScrollArea, QSlider, QSpinBox, QSystemTrayIcon,
                               QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from . import __version__, config, keys, system
from .engine import Engine, EngineError

GESTURES = [  # (config key, emoji, how)
    ("right", "✋", "Open hand · swipe right"),
    ("left", "✋", "Open hand · swipe left"),
    ("down", "✋", "Open hand · swipe down"),
    ("up", "✋", "Open hand · swipe up"),
    ("tab_right", "✌️", "V sign · swipe right"),
    ("tab_left", "✌️", "V sign · swipe left"),
    ("thumbs_up", "👍", "Thumbs up · hold ½ s"),
    ("love_you", "🤟", "Love-you sign · hold ½ s"),
]
ACTION_NAMES = {
    "next_window": "Next window", "prev_window": "Previous window",
    "next_tab": "Next tab", "prev_tab": "Previous tab",
    "minimize_all": "Minimise all windows", "restore_all": "Bring all windows back",
    "none": "Do nothing",
}
KEYS_CHOICE = "keys:"

HELP = """<h3>Before you start</h3>
<ol>
<li>Sit about an arm's length from the webcam, in a well-lit room (light = faster, more reliable).</li>
<li><b>Linux on Wayland</b> (most new Ubuntu / Fedora): press ▶ once. If it asks for permission,
click <b>Fix now</b> and enter your password. One time only.</li>
<li><b>GNOME</b>: for “minimise all” you need a <i>Hide all normal windows</i> shortcut
(Settings → Keyboard → Shortcuts → Navigation, e.g. Super+D).</li>
<li><b>App gestures on Linux Wayland</b>: pin the apps to your dock in the order of their <i>slot</i>
(VS Code 1st, Chrome 2nd).</li>
</ol>
<h3>How to use</h3>
<ol>
<li>Press <b>▶</b>. The status turns green: it's watching.</li>
<li><b>Swipe:</b> show your open hand for a moment, then one quick, straight move across about a fifth of
the picture. Want the other way next? Pause first, or close your hand while you bring it back.</li>
<li><b>Hold signs</b> (👍, 🤟): hold still for half a second.</li>
<li>Turn on <b>Show camera</b> to see what it sees and why a move didn't count.</li>
<li>Press <b>⏸</b> to stop. Closing the window keeps it running in the tray (if your desktop has one).</li>
</ol>
<h3>Change what gestures do</h3>
<p>Gestures tab: pick an action for each gesture, then <b>Save</b>. Apps tab: add the apps you want to jump to
(part of the window title, and the app's position in your taskbar / dock).</p>
"""

STYLE = """
* { font-size: 13px; }
QMainWindow, QWidget#root { background: #12141a; color: #e8eaf0; }
QLabel { color: #e8eaf0; }
QLabel#muted { color: #8b90a0; }
QLabel#title { font-size: 20px; font-weight: 700; }
QLabel#status { font-weight: 600; padding: 4px 10px; border-radius: 10px; background: #22252e; }
QPushButton { background: #262a35; color: #e8eaf0; border: 1px solid #343949; border-radius: 8px;
              padding: 7px 14px; }
QPushButton:hover { background: #30354a; }
QPushButton#primary { background: #4f7cff; border: none; font-weight: 600; }
QPushButton#primary:hover { background: #6a90ff; }
QPushButton#play { border-radius: 48px; font-size: 34px; border: none; color: white; }
QTabWidget::pane { border: 1px solid #2a2e3a; border-radius: 8px; top: -1px; background: #171a21; }
QTabBar::tab { background: transparent; color: #8b90a0; padding: 8px 14px; }
QTabBar::tab:selected { color: #e8eaf0; border-bottom: 2px solid #4f7cff; }
QComboBox, QLineEdit, QSpinBox, QDoubleSpinBox { background: #1f222b; border: 1px solid #343949;
              border-radius: 6px; padding: 5px 8px; color: #e8eaf0; }
QComboBox QAbstractItemView { background: #1f222b; color: #e8eaf0; selection-background-color: #4f7cff; }
QTableWidget { background: #1f222b; gridline-color: #2a2e3a; color: #e8eaf0; border: none; }
QHeaderView::section { background: #171a21; color: #8b90a0; border: none; padding: 6px; }
QCheckBox { spacing: 8px; color: #e8eaf0; }
QFrame#card { background: #171a21; border: 1px solid #2a2e3a; border-radius: 10px; }
QScrollArea { border: none; background: transparent; }
QWidget#page { background: #171a21; }
"""


def make_icon(running=False):
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor("#2fbf71" if running else "#4f7cff"))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(2, 2, 60, 60, 16, 16)
    p.setPen(QColor("white"))
    f = QFont()
    f.setPixelSize(36)
    p.setFont(f)
    p.drawText(pm.rect(), Qt.AlignCenter, "✋")
    p.end()
    return QIcon(pm)


class Bridge(QObject):
    """Engine thread -> GUI thread."""
    event = Signal(str, object)
    finished = Signal(str)  # "" = stopped normally, else the error text


class Window(QMainWindow):
    def __init__(self, start_hidden=False):
        super().__init__()
        self.cfg = config.load()
        self.stop_event = None
        self.thread = None
        self.preview_on = False
        self.bridge = Bridge()
        self.bridge.event.connect(self._on_event)
        self.bridge.finished.connect(self._on_finished)
        self.quitting = False

        self.setWindowTitle("Swipe Switcher")
        self.setWindowIcon(make_icon())
        self.resize(560, 780)
        self.setStyleSheet(STYLE)
        self._build()
        self._build_tray()
        self._load_into_form()
        if start_hidden:
            QTimer.singleShot(300, self.start)

    # ------------------------------------------------------------------ layout
    def _build(self):
        root = QWidget(objectName="root")
        lay = QVBoxLayout(root)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)

        head = QHBoxLayout()
        title = QLabel("Swipe Switcher", objectName="title")
        ver = QLabel(f"v{__version__}", objectName="muted")
        self.status = QLabel("● Stopped", objectName="status")
        head.addWidget(title)
        head.addWidget(ver)
        head.addStretch()
        head.addWidget(self.status)
        lay.addLayout(head)

        card = QFrame(objectName="card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(16, 16, 16, 16)
        cl.setSpacing(8)
        self.play = QPushButton("▶", objectName="play")
        self.play.setFixedSize(96, 96)
        self.play.setCursor(Qt.PointingHandCursor)
        self.play.clicked.connect(self.toggle)
        self.play.setToolTip("Start / stop watching for gestures")
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(self.play)
        row.addStretch()
        cl.addLayout(row)
        self.last = QLabel("Press ▶ to start", alignment=Qt.AlignCenter)
        self.last.setWordWrap(True)
        self.reason = QLabel("", objectName="muted", alignment=Qt.AlignCenter)
        self.reason.setWordWrap(True)
        cl.addWidget(self.last)
        cl.addWidget(self.reason)
        self.show_cam = QCheckBox("Show camera (see what it sees)")
        self.show_cam.toggled.connect(self._toggle_preview)
        cl.addWidget(self.show_cam, alignment=Qt.AlignCenter)
        self.preview = QLabel(alignment=Qt.AlignCenter)
        self.preview.setMinimumHeight(0)
        self.preview.hide()
        cl.addWidget(self.preview)
        lay.addWidget(card)
        self._style_play(False)

        tabs = QTabWidget()
        tabs.addTab(self._gestures_tab(), "Gestures")
        tabs.addTab(self._apps_tab(), "Apps")
        tabs.addTab(self._settings_tab(), "Settings")
        tabs.addTab(self._help_tab(), "Help")
        tabs.currentChanged.connect(lambda _: self._refresh_action_choices())
        lay.addWidget(tabs, 1)

        bottom = QHBoxLayout()
        self.saved = QLabel("", objectName="muted")
        save = QPushButton("Save", objectName="primary")
        save.setCursor(Qt.PointingHandCursor)
        save.clicked.connect(self.save)
        bottom.addWidget(self.saved)
        bottom.addStretch()
        bottom.addWidget(save)
        lay.addLayout(bottom)
        self.setCentralWidget(root)

    def _gestures_tab(self):
        w = QWidget()
        g = QGridLayout(w)
        g.setContentsMargins(12, 12, 12, 12)
        g.setVerticalSpacing(8)
        self.combos, self.key_edits = {}, {}
        for r, (key, emoji, how) in enumerate(GESTURES):
            lab = QLabel(f"<span style='font-size:18px'>{emoji}</span>&nbsp; {how}")
            combo = QComboBox()
            combo.setMinimumWidth(190)
            edit = QLineEdit(placeholderText="e.g. ctrl+shift+t")
            edit.setMaximumWidth(150)
            edit.hide()
            combo.currentIndexChanged.connect(lambda _, c=combo, e=edit: e.setVisible(c.currentData() == KEYS_CHOICE))
            g.addWidget(lab, r, 0)
            g.addWidget(combo, r, 1)
            g.addWidget(edit, r, 2)
            self.combos[key], self.key_edits[key] = combo, edit
        g.setRowStretch(len(GESTURES), 1)
        return self._scroll(w)

    def _apps_tab(self):
        w = QWidget(objectName="page")
        v = QVBoxLayout(w)
        v.setContentsMargins(12, 12, 12, 12)
        v.addWidget(QLabel("Apps your gestures can jump to (brought to the front, maximised).", objectName="muted"))
        self.apps = QTableWidget(0, 3)
        self.apps.setHorizontalHeaderLabels(["Name", "Window title contains", "Dock slot"])
        self.apps.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.apps.verticalHeader().hide()
        self.apps.setSelectionBehavior(QAbstractItemView.SelectRows)
        v.addWidget(self.apps)
        row = QHBoxLayout()
        add = QPushButton("+ Add app")
        add.clicked.connect(lambda: self._add_app_row("", "", ""))
        rem = QPushButton("Remove")
        rem.clicked.connect(lambda: self.apps.removeRow(self.apps.currentRow()) if self.apps.currentRow() >= 0 else None)
        row.addWidget(add)
        row.addWidget(rem)
        row.addStretch()
        v.addLayout(row)
        v.addWidget(QLabel("Dock slot = the app's position in your taskbar / dock (1 = first). "
                           "Used on Linux Wayland, where windows can't be found by title.", objectName="muted",
                           wordWrap=True))
        return w

    def _settings_tab(self):
        w = QWidget()
        g = QGridLayout(w)
        g.setContentsMargins(12, 12, 12, 12)
        g.setVerticalSpacing(10)
        r = 0
        g.addWidget(QLabel("Swipe length"), r, 0)
        self.sens = QSlider(Qt.Horizontal, minimum=10, maximum=35)
        self.sens_lab = QLabel(objectName="muted")
        self.sens.valueChanged.connect(lambda v: self.sens_lab.setText(f"{v}% of the picture"))
        g.addWidget(self.sens, r, 1)
        g.addWidget(self.sens_lab, r, 2)
        r += 1
        g.addWidget(QLabel("Hold signs for"), r, 0)
        self.hold = QDoubleSpinBox(minimum=0.2, maximum=2.0, singleStep=0.1, suffix=" s")
        g.addWidget(self.hold, r, 1)
        r += 1
        g.addWidget(QLabel("Camera"), r, 0)
        self.camera = QSpinBox(minimum=0, maximum=9)
        self.camera.setToolTip("0 = the built-in / first webcam")
        g.addWidget(self.camera, r, 1)
        r += 1
        self.open_only = QCheckBox("Only count swipes made with an open hand / V sign (fewer accidents)")
        g.addWidget(self.open_only, r, 0, 1, 3)
        r += 1
        self.autostart = QCheckBox("Start with my computer (in the background)")
        g.addWidget(self.autostart, r, 0, 1, 3)
        r += 1
        if sys.platform == "win32" or sys.platform.startswith("linux"):
            menu = QPushButton("Add to Start menu" if sys.platform == "win32" else "Add to app menu")
            menu.clicked.connect(self._add_menu)
            g.addWidget(menu, r, 0)
            if sys.platform.startswith("linux") and keys.session_kind() == "wayland":
                fix = QPushButton("Fix key permission")
                fix.clicked.connect(self._fix_permission)
                g.addWidget(fix, r, 1)
            r += 1
        g.addWidget(QLabel(f"Settings file: {config.config_path()}", objectName="muted", wordWrap=True), r, 0, 1, 3)
        g.setRowStretch(r + 1, 1)
        return self._scroll(w)

    def _help_tab(self):
        lab = QLabel(HELP, wordWrap=True, textFormat=Qt.RichText)
        lab.setContentsMargins(12, 4, 12, 12)
        lab.setAlignment(Qt.AlignTop)
        return self._scroll(lab)

    def _scroll(self, w):
        w.setObjectName("page")
        s = QScrollArea()
        s.setWidgetResizable(True)
        s.setWidget(w)
        return s

    def _build_tray(self):
        self.tray = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(make_icon(), self)
        self.tray.setToolTip("Swipe Switcher")
        menu = QMenu()
        self.tray_toggle = QAction("Start", self, triggered=self.toggle)
        menu.addAction(self.tray_toggle)
        menu.addAction(QAction("Open window", self, triggered=self._show_window))
        menu.addSeparator()
        menu.addAction(QAction("Quit", self, triggered=self.quit))
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda reason: self._show_window()
                                    if reason == QSystemTrayIcon.Trigger else None)
        self.tray.show()

    # ------------------------------------------------------------------ form <-> config
    def _app_names(self):
        names = []
        for r in range(self.apps.rowCount()):
            item = self.apps.item(r, 0)
            if item and item.text().strip():
                names.append(item.text().strip())
        return names

    def _refresh_action_choices(self):
        names = self._app_names()
        for key, combo in self.combos.items():
            current = combo.currentData() or self.cfg.gestures.get(key, "none")
            combo.blockSignals(True)
            combo.clear()
            for a, text in ACTION_NAMES.items():
                combo.addItem(text, a)
            for n in names:
                combo.addItem(f"Open {n}", f"app:{n}")
            combo.addItem("Press a shortcut…", KEYS_CHOICE)
            if current.startswith("keys:"):
                self.key_edits[key].setText(current[5:])
                current = KEYS_CHOICE
            i = combo.findData(current)
            combo.setCurrentIndex(i if i >= 0 else combo.findData("none"))
            combo.blockSignals(False)
            self.key_edits[key].setVisible(combo.currentData() == KEYS_CHOICE)

    def _add_app_row(self, name, title, slot):
        r = self.apps.rowCount()
        self.apps.insertRow(r)
        for c, v in enumerate((name, title, str(slot) if slot else "")):
            self.apps.setItem(r, c, QTableWidgetItem(v))

    def _load_into_form(self):
        c = self.cfg
        self.apps.setRowCount(0)
        for name, a in c.apps.items():
            self._add_app_row(name, a.get("title", ""), a.get("slot", ""))
        self._refresh_action_choices()
        for key, combo in self.combos.items():  # select the saved action
            a = c.gestures.get(key, "none")
            if a.startswith("keys:"):
                self.key_edits[key].setText(a[5:])
                a = KEYS_CHOICE
            i = combo.findData(a)
            combo.setCurrentIndex(i if i >= 0 else combo.findData("none"))
        self.sens.setValue(round(c.swipe_distance * 100))
        self.hold.setValue(c.hold_time)
        self.camera.setValue(c.camera)
        self.open_only.setChecked(c.require_open_palm)
        try:
            self.autostart.setChecked(system.autostart_enabled())
        except Exception:
            self.autostart.setEnabled(False)

    def _form_to_config(self):
        c = copy.deepcopy(self.cfg)
        apps = {}
        for r in range(self.apps.rowCount()):
            cells = [(self.apps.item(r, i).text().strip() if self.apps.item(r, i) else "") for i in range(3)]
            if cells[0]:
                entry = {"title": cells[1] or cells[0]}
                if cells[2].isdigit():
                    entry["slot"] = int(cells[2])
                apps[cells[0]] = entry
        c.apps = apps
        for key, combo in self.combos.items():
            a = combo.currentData() or "none"
            if a == KEYS_CHOICE:
                k = self.key_edits[key].text().strip().lower().replace(" ", "")
                a = f"keys:{k}" if k else "none"
            if a.startswith("app:") and a[4:] not in apps:
                a = "none"
            c.gestures[key] = a
        c.swipe_distance = c.swipe_distance_vertical = self.sens.value() / 100
        c.hold_time = round(self.hold.value(), 2)
        c.camera = self.camera.value()
        c.require_open_palm = self.open_only.isChecked()
        return c

    def save(self):
        self.cfg = self._form_to_config()
        config.save(self.cfg)
        try:
            if self.autostart.isEnabled() and self.autostart.isChecked() != system.autostart_enabled():
                system.set_autostart(self.autostart.isChecked())
        except Exception as e:
            QMessageBox.warning(self, "Start with my computer", f"Couldn't change it: {e}")
        self.saved.setText("Saved ✓")
        QTimer.singleShot(2500, lambda: self.saved.setText(""))
        if self.running():
            self.stop()
            QTimer.singleShot(600, self.start)  # restart with the new settings

    # ------------------------------------------------------------------ engine
    def running(self):
        return self.thread is not None and self.thread.is_alive()

    def toggle(self):
        self.stop() if self.running() else self.start()

    def start(self):
        if self.running():
            return
        if system.needs_key_permission() and not self._fix_permission(ask=True):
            return
        self.stop_event = threading.Event()
        engine = Engine(copy.deepcopy(self.cfg), on_event=lambda k, d: self.bridge.event.emit(k, d),
                        want_frames=lambda: self.preview_on, log=lambda *a: None)

        def run(stop=self.stop_event):
            err = ""
            try:
                engine.run(stop)
            except EngineError as e:
                err = str(e)
            except Exception as e:  # never die silently
                err = f"{type(e).__name__}: {e}"
            self.bridge.finished.emit(err)

        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()
        self._set_status("● Starting…", "#e0b341")
        self._style_play(True)

    def stop(self):
        if self.stop_event:
            self.stop_event.set()
        self._set_status("● Stopping…", "#e0b341")

    def _on_finished(self, err):
        self._style_play(False)
        self.preview.clear()
        if err:
            self._set_status("● Problem", "#ff5c5c")
            self.last.setText(err)
            if self.isHidden() and self.tray:
                self.tray.showMessage("Swipe Switcher", err, QSystemTrayIcon.Warning, 8000)
        else:
            self._set_status("● Stopped", "#8b90a0")
            self.last.setText("Press ▶ to start")
        self.reason.setText("")

    def _on_event(self, kind, data):
        if kind == "status":
            self._set_status(f"● {data}", "#2fbf71" if data == "Running" else "#e0b341")
            if data == "Running":
                self.last.setText("Watching. Show your open hand, then swipe.")
        elif kind == "gesture":
            gesture, action = data
            emoji = next((e for k, e, _ in GESTURES if k == gesture), "")
            text = ACTION_NAMES.get(action) or (f"Open {action[4:]}" if action.startswith("app:") else action)
            self.last.setText(f"<b>{emoji} {gesture.replace('_', ' ')}</b> → {text}")
            self.reason.setText("")
        elif kind == "reason":
            self.reason.setText(f"Didn't count: {data}")
        elif kind == "frame" and self.preview_on:
            rgb = data[:, :, ::-1].copy()
            h, w = rgb.shape[:2]
            img = QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888)
            pm = QPixmap.fromImage(img).scaledToWidth(min(440, self.width() - 80), Qt.SmoothTransformation)
            self.preview.setPixmap(pm)

    def _toggle_preview(self, on):
        self.preview_on = on
        self.preview.setVisible(on)
        if not on:
            self.preview.clear()

    def _set_status(self, text, color):
        self.status.setText(text)
        self.status.setStyleSheet(f"color: {color};")
        running = "Running" in text or "Starting" in text
        if self.tray:
            self.tray.setIcon(make_icon(running))
            self.tray_toggle.setText("Pause" if running else "Start")
        self.setWindowIcon(make_icon(running))

    def _style_play(self, running):
        self.play.setText("⏸" if running else "▶")
        bg = "#ff5c5c" if running else "#2fbf71"
        self.play.setStyleSheet(f"QPushButton#play {{ background: {bg}; }}")

    # ------------------------------------------------------------------ Linux helpers
    def _fix_permission(self, ask=False):
        if ask:
            box = QMessageBox(self)
            box.setWindowTitle("One-time permission")
            box.setText("On Wayland, Swipe Switcher needs permission to press keys for you "
                        "(a virtual keyboard). This is a one-time setup and asks for your password.")
            fix = box.addButton("Fix now", QMessageBox.AcceptRole)
            box.addButton("Cancel", QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton() is not fix:
                return False
        ok, msg = system.fix_key_permission()
        (QMessageBox.information if ok else QMessageBox.warning)(self, "Key permission", msg)
        return ok

    def _add_menu(self):
        try:
            path = system.add_to_app_menu()
            QMessageBox.information(self, "Shortcut", f"Added. Look for “Swipe Switcher” in your apps.\n{path}")
        except Exception as e:
            QMessageBox.warning(self, "App menu", str(e))

    # ------------------------------------------------------------------ window / tray
    def _show_window(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, ev):
        if self.tray and not self.quitting:
            ev.ignore()
            self.hide()
            if not getattr(self, "_told", False):
                self.tray.showMessage("Swipe Switcher", "Still here in the tray. Right-click it to quit.",
                                      QSystemTrayIcon.Information, 4000)
                self._told = True
            return
        self._shutdown()
        ev.accept()
        QApplication.quit()

    def quit(self):
        self.quitting = True
        self._shutdown()
        QApplication.quit()

    def _shutdown(self):
        if self.stop_event:
            self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=3)


def main():
    import os
    for var in ("QT_QPA_PLATFORM_PLUGIN_PATH", "QT_PLUGIN_PATH"):  # set by OpenCV's own Qt: not ours
        os.environ.pop(var, None)
    app = QApplication(sys.argv)
    app.setApplicationName("Swipe Switcher")
    app.setDesktopFileName("swipe-switcher")
    app.setQuitOnLastWindowClosed(False)
    start_hidden = "--tray" in sys.argv or "--minimized" in sys.argv
    if getattr(sys, "frozen", False) and sys.platform == "win32":
        lnk = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs",
                           "Swipe Switcher.lnk")
        if not os.path.exists(lnk):  # first run of the downloaded app: put it in the Start menu
            try:
                system.add_to_app_menu()
            except Exception:
                pass
    win = Window(start_hidden=start_hidden)
    if not (start_hidden and win.tray):
        win.show()
    app.aboutToQuit.connect(win._shutdown)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
