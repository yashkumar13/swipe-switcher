"""Swipe Switcher app: play / pause, live camera, gesture settings, tray icon. Windows + Linux (Qt)."""

import copy
import os
import sys
import threading

from PySide6.QtCore import (QUrl, Property, QEasingCurve, QObject, QPointF, QPropertyAnimation, QRectF, QSize, Qt, QTimer,
                            Signal)
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtGui import (QDesktopServices, QAction, QBrush, QColor, QFont, QFontDatabase, QIcon, QImage, QLinearGradient,
                           QPainter, QPainterPath, QPen, QPixmap, QRadialGradient)
from PySide6.QtWidgets import (QAbstractButton, QApplication, QCheckBox, QComboBox, QFrame, QGraphicsDropShadowEffect,
                               QBoxLayout, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox,
                               QPushButton, QScrollArea, QSizePolicy, QSlider, QSpinBox, QStackedWidget,
                               QSystemTrayIcon, QVBoxLayout, QWidget)

from . import __version__, apps, config, keys, system, updater
from . import brand as BRAND
from .actions import gnome_every_window
from .engine import Engine, EngineError

# ---------------------------------------------------------------- look
BG, SIDEBAR, SURFACE, ELEVATED, BORDER = "#0d0f14", "#11141b", "#161a23", "#1d2230", "#262c3b"
TEXT, MUTED, FAINT = "#eef0f6", "#9097a8", "#5d6478"
ACCENT, ACCENT2 = "#6d6afe", "#a35cff"
GREEN, RED, AMBER = "#22c55e", "#f43f5e", "#f59e0b"

GESTURES = [  # (config key, emoji, title, how, tint)
    ("right", "✋", "Swipe right", "Open hand", "#6d6afe"),
    ("left", "✋", "Swipe left", "Open hand", "#6d6afe"),
    ("down", "✋", "Swipe down", "Open hand", "#22c55e"),
    ("up", "✋", "Swipe up", "Open hand", "#22c55e"),
    ("tab_right", "✌️", "V sign → right", "Two fingers", "#f59e0b"),
    ("tab_left", "✌️", "V sign → left", "Two fingers", "#f59e0b"),
    ("thumbs_up", "👍", "Thumbs up", "Hold ½ second", "#ec4899"),
    ("point_up", "☝️", "Finger up", "Index finger up, hold ½ s", "#06b6d4"),
    ("love_you", "🤟", "Love-you sign", "Hold ½ second", "#8b5cf6"),
    ("fist", "✊", "Closed fist", "Knuckles to camera, hold 1 s", "#ef4444"),
    ("thumbs_down", "👎", "Thumbs down", "Hold 1 second", "#94a3b8"),
]
ACTION_NAMES = {
    "next_window": "Next window", "prev_window": "Previous window",
    "next_tab": "Next tab", "prev_tab": "Previous tab",
    "minimize_all": "Minimise all windows", "restore_all": "Bring all windows back",
    "lock_screen": "Lock the computer (Win+L)", "none": "Do nothing",
}
KEYS_CHOICE = "keys:"

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets").replace("\\", "/")

STYLE = f"""
* {{ font-family: "Inter", "Segoe UI", "Noto Sans", sans-serif; font-size: 13px; color: {TEXT}; }}
QMainWindow, #root {{ background: {BG}; }}
#sidebar {{ background: {SIDEBAR}; border-right: 1px solid {BORDER}; }}
#page {{ background: {BG}; }}
QLabel {{ background: transparent; }}
QLabel[role="h1"] {{ font-size: 24px; font-weight: 700; }}
QLabel[role="h2"] {{ font-size: 15px; font-weight: 600; }}
QLabel[role="muted"] {{ color: {MUTED}; }}
QLabel[role="faint"] {{ color: {FAINT}; font-size: 12px; }}
QLabel[role="brand"] {{ font-size: 16px; font-weight: 700; }}
#card {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 18px; }}
#tile {{ background: {ELEVATED}; border: 1px solid {BORDER}; border-radius: 14px; }}
QPushButton[nav="true"] {{ background: transparent; border: none; border-radius: 12px; padding: 10px 14px;
    text-align: left; color: {MUTED}; font-weight: 500; font-size: 14px; }}
QPushButton[nav="true"]:hover {{ background: {SURFACE}; color: {TEXT}; }}
QPushButton[nav="true"]:checked {{ background: {ELEVATED}; color: {TEXT}; font-weight: 600; }}
QPushButton {{ background: {ELEVATED}; border: 1px solid {BORDER}; border-radius: 12px; padding: 9px 16px;
    font-weight: 500; }}
QPushButton:hover {{ background: #252b3c; border-color: #343c52; }}
QPushButton[kind="primary"] {{ border: none; color: white; font-weight: 600; padding: 10px 22px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {ACCENT}, stop:1 {ACCENT2}); }}
QPushButton[kind="primary"]:hover {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #8280ff,
    stop:1 #b47aff); }}
QPushButton[kind="ghost"] {{ background: transparent; border: none; color: {MUTED}; padding: 6px 10px; }}
QPushButton[kind="ghost"]:hover {{ color: {RED}; }}
QComboBox, QLineEdit, QSpinBox {{ background: {ELEVATED}; border: 1px solid {BORDER}; border-radius: 10px;
    padding: 8px 12px; selection-background-color: {ACCENT}; }}
QComboBox:hover, QLineEdit:hover, QSpinBox:hover {{ border-color: #3a4258; }}
QComboBox:focus, QLineEdit:focus, QSpinBox:focus {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 28px; }}
QComboBox::down-arrow {{ image: url("{ASSETS}/chevron.svg"); width: 12px; height: 8px; margin-right: 12px; }}
QComboBox QAbstractItemView {{ background: {ELEVATED}; border: 1px solid {BORDER}; border-radius: 10px;
    padding: 6px; outline: none; selection-background-color: {ACCENT}; }}
QSpinBox::up-button, QSpinBox::down-button {{ width: 0; border: none; }}
QSlider::groove:horizontal {{ height: 6px; border-radius: 3px; background: {ELEVATED}; }}
QSlider::sub-page:horizontal {{ border-radius: 3px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {ACCENT}, stop:1 {ACCENT2}); }}
QSlider::handle:horizontal {{ width: 18px; height: 18px; margin: -7px 0; border-radius: 9px; background: white; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 4px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 3px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QToolTip {{ background: {ELEVATED}; border: 1px solid {BORDER}; border-radius: 8px; padding: 6px; }}
QMenu {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; padding: 6px; }}
QMenu::item {{ padding: 8px 18px; border-radius: 8px; }}
QMenu::item:selected {{ background: {ELEVATED}; }}
"""


def load_fonts():
    if os.path.isdir(ASSETS):
        for f in os.listdir(ASSETS):
            if f.endswith(".ttf"):
                QFontDatabase.addApplicationFont(os.path.join(ASSETS, f))


def label(text, role=None, wrap=False):
    lab = QLabel(text)
    if role:
        lab.setProperty("role", role)
    lab.setWordWrap(wrap)
    return lab


def shadow(widget, blur=40, alpha=90, dy=10):
    eff = QGraphicsDropShadowEffect(widget)
    eff.setBlurRadius(blur)
    eff.setOffset(0, dy)
    eff.setColor(QColor(0, 0, 0, alpha))
    widget.setGraphicsEffect(eff)


class Card(QFrame):
    def __init__(self, name="card", pad=20, spacing=12, glow=False):
        super().__init__(objectName=name)
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(pad, pad, pad, pad)
        self.lay.setSpacing(spacing)
        if glow:
            shadow(self)


def make_icon(running=False):
    """The app icon (assets/icon.png); a green dot on it while gestures are on."""
    pm = QPixmap(os.path.join(ASSETS, "icon.png"))
    if pm.isNull():
        pm = QPixmap(128, 128)
        pm.fill(QColor(ACCENT))
    pm = pm.scaled(128, 128, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    if running:
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#0d0f14"), 8))
        p.setBrush(QColor("#34d399"))
        p.drawEllipse(QPointF(100, 100), 22, 22)
        p.end()
    return QIcon(pm)


# ---------------------------------------------------------------- custom widgets
class Toggle(QCheckBox):
    """iOS-style switch."""

    def __init__(self, text=""):
        super().__init__(text)
        self.setCursor(Qt.PointingHandCursor)
        self._pos = 0.0
        self.anim = QPropertyAnimation(self, b"knob", self)
        self.anim.setDuration(160)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.toggled.connect(lambda on: (self.anim.stop(), self.anim.setEndValue(1.0 if on else 0.0),
                                         self.anim.start()))

    def sizeHint(self):
        return QSize(46, 26)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def get_knob(self):
        return self._pos

    def set_knob(self, v):
        self._pos = v
        self.update()

    knob = Property(float, get_knob, set_knob)

    def setChecked(self, on):
        super().setChecked(on)
        self._pos = 1.0 if on else 0.0

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(0, 0, 46, 26)
        off, on = QColor(ELEVATED), QColor(ACCENT)
        mix = QColor(int(off.red() + (on.red() - off.red()) * self._pos),
                     int(off.green() + (on.green() - off.green()) * self._pos),
                     int(off.blue() + (on.blue() - off.blue()) * self._pos))
        p.setPen(QPen(QColor(BORDER), 1) if self._pos < 0.5 else Qt.NoPen)
        p.setBrush(mix)
        p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 13, 13)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("white"))
        x = 3 + self._pos * 20
        p.drawEllipse(QRectF(x, 3, 20, 20))


class PlayButton(QAbstractButton):
    """Big round start / stop button with a soft pulsing ring while running."""

    def __init__(self):
        super().__init__()
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(168, 168)
        self.running = False
        self.phase = 0.0
        self.hover = False
        self.timer = QTimer(self, interval=33, timeout=self._tick)

    def set_running(self, on):
        self.running = on
        self.timer.start() if on else self.timer.stop()
        self.phase = 0.0
        self.update()

    def _tick(self):
        self.phase = (self.phase + 0.02) % 1.0
        self.update()

    def enterEvent(self, e):
        self.hover = True
        self.update()

    def leaveEvent(self, e):
        self.hover = False
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QPointF(self.width() / 2, self.height() / 2)
        base = 56
        col_a, col_b = (QColor("#fb7185"), QColor("#e11d48")) if self.running else (QColor("#4ade80"),
                                                                                      QColor("#16a34a"))
        # glow
        glow = QRadialGradient(c, base * 1.5)
        g = QColor(col_b)
        g.setAlpha(90 if self.hover else 60)
        glow.setColorAt(0.55, g)
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(glow)
        p.drawEllipse(c, base * 1.5, base * 1.5)
        # pulse rings
        if self.running:
            for k in (0.0, 0.5):
                t = (self.phase + k) % 1.0
                ring = QColor(col_a)
                ring.setAlphaF(0.45 * (1 - t))
                p.setPen(QPen(ring, 2))
                p.setBrush(Qt.NoBrush)
                rr = base + 6 + t * 22
                p.drawEllipse(c, rr, rr)
        # body
        grad = QLinearGradient(c.x() - base, c.y() - base, c.x() + base, c.y() + base)
        grad.setColorAt(0, col_a.lighter(108 if self.hover else 100))
        grad.setColorAt(1, col_b)
        p.setPen(Qt.NoPen)
        p.setBrush(grad)
        p.drawEllipse(c, base, base)
        # icon
        p.setBrush(QColor("white"))
        if self.running:
            w, h, gap = 10, 34, 9
            p.drawRoundedRect(QRectF(c.x() - gap / 2 - w, c.y() - h / 2, w, h), 3, 3)
            p.drawRoundedRect(QRectF(c.x() + gap / 2, c.y() - h / 2, w, h), 3, 3)
        else:
            path = QPainterPath()
            s = 22
            path.moveTo(c.x() - s * 0.55, c.y() - s)
            path.lineTo(c.x() + s * 0.95, c.y())
            path.lineTo(c.x() - s * 0.55, c.y() + s)
            path.closeSubpath()
            p.setPen(QPen(QColor("white"), 6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPath(path)


class StatusChip(QLabel):
    def __init__(self):
        super().__init__()
        self.set("Stopped", FAINT)

    def set(self, text, color):
        self.setText(f"<span style='color:{color}'>●</span>&nbsp; {text}")
        self.setStyleSheet(f"background: {ELEVATED}; border: 1px solid {BORDER}; border-radius: 13px;"
                           f" padding: 5px 12px; font-weight: 600;")


class Preview(QWidget):
    """Camera picture with rounded corners, or a placeholder."""

    def __init__(self):
        super().__init__()
        self.pm = None
        self.placeholder = "Camera preview is off"
        self.setMinimumSize(320, 240)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_frame(self, pm):
        self.pm = pm
        self.update()

    def clear(self, text=None):
        self.pm = None
        if text:
            self.placeholder = text
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect())
        if self.pm:  # keep 4:3, centred
            ar = self.pm.width() / self.pm.height()
            w = min(r.width(), r.height() * ar)
            h = w / ar
            r = QRectF(r.x() + (r.width() - w) / 2, r.y() + (r.height() - h) / 2, w, h)
        path = QPainterPath()
        path.addRoundedRect(r, 14, 14)
        p.setClipPath(path)
        if self.pm:
            p.drawPixmap(r.toRect(), self.pm)
        else:
            p.fillRect(r, QColor(ELEVATED))
            p.setPen(QColor(FAINT))
            f = QFont(self.font())
            f.setPixelSize(13)
            p.setFont(f)
            p.drawText(r, Qt.AlignCenter, "📷\n\n" + self.placeholder)


class UpdateBridge(QObject):
    """Update thread -> GUI thread."""
    found = Signal(object, bool)   # Update or None, asked by the user
    failed = Signal(str, bool)
    progress = Signal(int, int)
    ready = Signal(str)            # installer path


class Bridge(QObject):
    """Engine thread -> GUI thread."""
    event = Signal(str, object)
    finished = Signal(str)  # "" = stopped normally, else the error text


# ---------------------------------------------------------------- window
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
        self.count = 0
        self.update_info = None
        self.ub = UpdateBridge()
        self.ub.found.connect(self._update_found)
        self.ub.failed.connect(self._update_failed)
        self.ub.progress.connect(self._update_progress)
        self.ub.ready.connect(self._update_ready)

        self.setWindowTitle(BRAND.APP_NAME)
        self.setWindowIcon(make_icon())
        self.resize(1040, 700)
        self.setMinimumSize(640, 480)
        self._quick_cols = 4
        self.setStyleSheet(STYLE)
        self._build()
        self._build_tray()
        self._load_into_form()
        if start_hidden:
            QTimer.singleShot(300, self.start)
        if self.cfg.check_updates and not BRAND.BETA:
            QTimer.singleShot(3000, lambda: self.check_updates(False))

    # ------------------------------------------------------------ layout
    def _build(self):
        root = QWidget(objectName="root")
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)

        side = QFrame(objectName="sidebar")
        side.setFixedWidth(220)
        sv = QVBoxLayout(side)
        sv.setContentsMargins(16, 22, 16, 18)
        sv.setSpacing(4)
        brand = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(make_icon().pixmap(34, 34))
        brand.addWidget(logo)
        brand.addSpacing(6)
        if BRAND.BETA:  # "Swipe Switcher Beta" is too wide for the sidebar: name on top, BETA below
            names = QVBoxLayout()
            names.setSpacing(0)
            names.addWidget(label("Swipe Switcher", "brand"))
            names.addWidget(label("BETA", "faint"))
            brand.addLayout(names)
        else:
            brand.addWidget(label(BRAND.APP_NAME, "brand"))
        brand.addStretch()
        sv.addLayout(brand)
        sv.addSpacing(22)

        self.stack = QStackedWidget()
        self.nav = []
        pages = [("⏯", "Home", self._home_page()), ("✋", "Gestures", self._gestures_page()),
                 ("🧩", "Apps", self._apps_page()), ("⚙", "Settings", self._settings_page()),
                 ("❔", "Help", self._help_page())]
        for i, (icon, name, page) in enumerate(pages):
            b = QPushButton(f"{icon}   {name}")
            b.setProperty("nav", True)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _, i=i: self._go(i))
            sv.addWidget(b)
            self.nav.append(b)
            self.stack.addWidget(page)
        sv.addStretch()
        self.side_status = StatusChip()
        sv.addWidget(self.side_status, alignment=Qt.AlignLeft)
        sv.addSpacing(8)
        sv.addWidget(label(f"Version {__version__}", "faint"))
        h.addWidget(side)
        h.addWidget(self.stack, 1)
        self.setCentralWidget(root)
        self._go(0)

    def _go(self, i):
        for k, b in enumerate(self.nav):
            b.setChecked(k == i)
        if i == 1:
            self._refresh_action_choices()
        self.stack.setCurrentIndex(i)

    def _page(self, title, subtitle, save=False):
        """A scrollable page with a header. Returns (page widget, content layout)."""
        outer = QWidget(objectName="page")
        ov = QVBoxLayout(outer)
        ov.setContentsMargins(32, 28, 32, 24)
        ov.setSpacing(18)
        head = QHBoxLayout()
        tv = QVBoxLayout()
        tv.setSpacing(4)
        tv.addWidget(label(title, "h1"))
        tv.addWidget(label(subtitle, "muted"))
        head.addLayout(tv)
        head.addStretch()
        if save:
            saved = label("", "muted")
            btn = QPushButton("Save changes")
            btn.setProperty("kind", "primary")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda: self.save(saved))
            head.addWidget(saved)
            head.addSpacing(10)
            head.addWidget(btn, alignment=Qt.AlignTop)
        ov.addLayout(head)
        body = QWidget(objectName="page")
        bv = QVBoxLayout(body)
        bv.setContentsMargins(0, 0, 6, 0)
        bv.setSpacing(16)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sc.setWidget(body)
        ov.addWidget(sc, 1)
        return outer, bv

    # ------------------------------------------------------------ pages
    def _home_page(self):
        page, v = self._page("Home", "Wave at your webcam to switch windows, tabs and apps.")
        self.banner = Card(pad=16, spacing=8)
        bh = QHBoxLayout()
        self.banner_text = label("", None, wrap=True)
        bh.addWidget(self.banner_text, 1)
        self.banner_btn = QPushButton("Update now")
        self.banner_btn.setProperty("kind", "primary")
        self.banner_btn.setCursor(Qt.PointingHandCursor)
        self.banner_btn.clicked.connect(self.do_update)
        bh.addWidget(self.banner_btn)
        self.banner.lay.addLayout(bh)
        self.banner.hide()
        v.addWidget(self.banner)
        row = QBoxLayout(QBoxLayout.LeftToRight)
        row.setSpacing(16)
        self.home_row = row

        ctl = Card(glow=True, pad=26)
        ctl.setMinimumWidth(260)
        top = QHBoxLayout()
        top.addWidget(label("Gesture control", "h2"))
        top.addStretch()
        self.status = StatusChip()
        top.addWidget(self.status)
        ctl.lay.addLayout(top)
        ctl.lay.addStretch()
        self.play = PlayButton()
        self.play.clicked.connect(self.toggle)
        ctl.lay.addWidget(self.play, alignment=Qt.AlignCenter)
        self.hint = label("Press play to start watching", "muted")
        self.hint.setAlignment(Qt.AlignCenter)
        ctl.lay.addWidget(self.hint)
        ctl.lay.addStretch()

        last = QFrame(objectName="tile")
        lh = QHBoxLayout(last)
        lh.setContentsMargins(14, 12, 14, 12)
        self.last_emoji = QLabel("👋")
        self.last_emoji.setStyleSheet("font-size: 28px;")
        lh.addWidget(self.last_emoji)
        lv = QVBoxLayout()
        lv.setSpacing(2)
        lv.addWidget(label("LAST GESTURE", "faint"))
        self.last = label("Nothing yet", None, wrap=True)
        self.last.setStyleSheet("font-weight: 600;")
        lv.addWidget(self.last)
        lh.addLayout(lv, 1)
        self.counter = label("0", "faint")
        self.counter.setToolTip("Gestures this session")
        lh.addWidget(self.counter, alignment=Qt.AlignTop)
        ctl.lay.addWidget(last)
        self.reason = label("", "faint", wrap=True)
        self.reason.setAlignment(Qt.AlignCenter)
        ctl.lay.addWidget(self.reason)
        row.addWidget(ctl, 5)

        cam = Card(glow=True, pad=22)
        ch = QHBoxLayout()
        ch.addWidget(label("Live camera", "h2"))
        ch.addStretch()
        ch.addWidget(label("Preview", "muted"))
        self.show_cam = Toggle()
        self.show_cam.toggled.connect(self._toggle_preview)
        ch.addWidget(self.show_cam)
        cam.lay.addLayout(ch)
        self.preview = Preview()
        self.preview.setMinimumSize(240, 180)
        cam.lay.addWidget(self.preview, 1)
        cam.lay.addWidget(label("Turn the preview on to see what it sees, and why a move didn't count. "
                                "Off saves CPU.", "faint", wrap=True))
        row.addWidget(cam, 6)
        v.addLayout(row, 1)

        quick = Card(pad=20)
        quick.lay.addWidget(label("Your gestures", "h2"))
        self.quick_grid = QGridLayout()
        self.quick_grid.setHorizontalSpacing(12)
        self.quick_grid.setVerticalSpacing(10)
        quick.lay.addLayout(self.quick_grid)
        v.addWidget(quick)
        return page

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._reflow()

    def _reflow(self):
        """Fit the pages to the window width: stack cards and use fewer columns when narrow."""
        w = self.width()
        if hasattr(self, "home_row"):
            d = QBoxLayout.LeftToRight if w >= 980 else QBoxLayout.TopToBottom
            if self.home_row.direction() != d:
                self.home_row.setDirection(d)
        cols = 4 if w >= 1250 else 2 if w >= 760 else 1
        if hasattr(self, "quick_grid") and cols != self._quick_cols:
            self._quick_cols = cols
            self._fill_quick()
        if getattr(self, "gesture_cards", None):
            gc = 2 if w >= 900 else 1
            if getattr(self, "_gesture_cols", 2) != gc:
                self._gesture_cols = gc
                for c in self.gesture_cards:
                    self.gesture_grid.removeWidget(c)
                for i, c in enumerate(self.gesture_cards):
                    self.gesture_grid.addWidget(c, i // gc, i % gc)
                for c in range(2):
                    self.gesture_grid.setColumnStretch(c, 1 if c < gc else 0)

    def _fill_quick(self):
        while self.quick_grid.count():
            w = self.quick_grid.takeAt(0).widget()
            if w:
                w.deleteLater()
        for i, (key, emoji, title, how, tint) in enumerate(GESTURES):
            tile = QFrame(objectName="tile")
            th = QHBoxLayout(tile)
            th.setContentsMargins(12, 10, 12, 10)
            e = QLabel(emoji)
            e.setStyleSheet("font-size: 20px;")
            th.addWidget(e)
            tv = QVBoxLayout()
            tv.setSpacing(1)
            tv.addWidget(label(title, None, wrap=True))
            tv.addWidget(label(self._action_text(self.cfg.gestures.get(key, "none")), "faint", wrap=True))
            th.addLayout(tv, 1)
            cols = self._quick_cols
            self.quick_grid.addWidget(tile, i // cols, i % cols)
        for c in range(4):
            self.quick_grid.setColumnStretch(c, 1 if c < self._quick_cols else 0)

    def _gestures_page(self):
        page, v = self._page("Gestures", "Choose what each gesture does.", save=True)
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(16)
        self.combos, self.key_edits = {}, {}
        self.gesture_grid, self.gesture_cards = grid, []
        for i, (key, emoji, title, how, tint) in enumerate(GESTURES):
            card = Card(pad=18, spacing=12)
            top = QHBoxLayout()
            badge = QLabel(emoji)
            badge.setFixedSize(48, 48)
            badge.setAlignment(Qt.AlignCenter)
            c = QColor(tint)
            badge.setStyleSheet(f"font-size: 24px; border-radius: 14px;"
                                f" background: rgba({c.red()},{c.green()},{c.blue()},40);")
            top.addWidget(badge)
            top.addSpacing(6)
            tv = QVBoxLayout()
            tv.setSpacing(2)
            tv.addWidget(label(title, "h2"))
            tv.addWidget(label(how, "muted"))
            top.addLayout(tv, 1)
            card.lay.addLayout(top)
            combo = QComboBox()
            combo.setCursor(Qt.PointingHandCursor)
            edit = QLineEdit(placeholderText="Shortcut, e.g. ctrl+shift+t")
            edit.hide()
            combo.currentIndexChanged.connect(lambda _, cb=combo, e=edit: e.setVisible(cb.currentData() == KEYS_CHOICE))
            card.lay.addWidget(combo)
            card.lay.addWidget(edit)
            grid.addWidget(card, i // 2, i % 2)
            self.gesture_cards.append(card)
            self.combos[key], self.key_edits[key] = combo, edit
        v.addLayout(grid)
        v.addStretch()
        return page

    def _apps_page(self):
        page, v = self._page("Apps", "Apps your gestures can jump to: brought to the front, maximised.", save=True)
        self.apps_box = QVBoxLayout()
        self.apps_box.setSpacing(12)
        v.addLayout(self.apps_box)
        add = QPushButton("＋  Add an app")
        add.setCursor(Qt.PointingHandCursor)
        add_menu = QMenu(add)
        for name, title, prog in apps.PRESETS:
            add_menu.addAction(name, lambda n=name, t=title, p=prog: self._add_preset(n, t, p))
        add_menu.addSeparator()
        add_menu.addAction("Other app…", lambda: self._add_app_row("", "", "", 0, "focus"))
        add.setMenu(add_menu)
        v.addWidget(add, alignment=Qt.AlignLeft)
        tip = Card(pad=16)
        tip.lay.addWidget(label("💡  <b>Window title</b>: a word from the app's window title, e.g. “Visual Studio "
                                "Code”, “Google Chrome”, “Spotify”.<br><b>Program</b>: how to start it when it "
                                "isn't open: a name like <i>chrome</i>, <i>code</i>, <i>spotify</i>, or the full "
                                "path to the app.<br><b>If it's already open</b>: switch to its window, or always open a "
                                "new one.<br><b>Linux (Wayland)</b>: to switch to an open app, pin it to your dock "
                                "(right-click its icon → Pin to Dash). Its place is found automatically; "
                                "<b>Slot</b> sets it by hand.", "muted", wrap=True))
        v.addWidget(tip)
        v.addStretch()
        self.app_rows = []
        return page

    def _add_preset(self, name, title, prog):
        if name in self._app_names():
            QMessageBox.information(self, "Apps", f"{name} is already in your apps.")
            return
        self._add_app_row(name, title, prog, 0, "focus")
        self._refresh_action_choices()

    def _add_app_row(self, name, title, program, slot, mode="focus"):
        card = Card(pad=14, spacing=8)
        h = QHBoxLayout()
        h.setSpacing(10)
        icon = QLabel("🧩")
        icon.setFixedSize(40, 40)
        icon.setAlignment(Qt.AlignCenter)
        icon.setStyleSheet(f"font-size: 18px; border-radius: 12px; background: {ELEVATED};")
        n = QLineEdit(name, placeholderText="Name (e.g. Spotify)")
        t = QLineEdit(title, placeholderText="Window title contains…")
        p = QLineEdit(program, placeholderText="Program (e.g. chrome)")
        s = QSpinBox(minimum=0, maximum=9)
        s.setValue(int(slot or 0))
        s.setPrefix("Slot ")
        s.setSpecialValueText("No slot")
        s.setFixedWidth(100)
        rm = QPushButton("Remove")
        rm.setProperty("kind", "ghost")
        rm.setCursor(Qt.PointingHandCursor)
        h.addWidget(icon)
        h.addWidget(n, 2)
        h.addWidget(t, 3)
        h.addWidget(p, 2)
        h.addWidget(s)
        s.setVisible(sys.platform != "win32")
        h.addWidget(rm)
        card.lay.addLayout(h)
        mh = QHBoxLayout()
        mh.setContentsMargins(50, 0, 0, 0)
        mh.addWidget(label("If it's already open:", "muted"))
        m = QComboBox()
        m.setCursor(Qt.PointingHandCursor)
        m.addItem("Switch to it (maximised)", "focus")
        m.addItem("Always open a new window", "new")
        m.setCurrentIndex(1 if mode == "new" else 0)
        mh.addWidget(m)
        mh.addStretch()
        card.lay.addLayout(mh)
        row = (card, n, t, p, s, m)
        self.app_rows.append(row)
        rm.clicked.connect(lambda: (self.app_rows.remove(row), card.deleteLater()))
        self.apps_box.addWidget(card)

    def _settings_page(self):
        page, v = self._page("Settings", "Tune detection and how the app starts.", save=True)

        det = Card(pad=22, spacing=16)
        det.lay.addWidget(label("Detection", "h2"))
        self.sens, self.sens_val = self._slider_row(det, "Swipe length", "How far your hand moves for a swipe",
                                                    10, 35, lambda x: f"{x}% of the picture")
        self.hold, self.hold_val = self._slider_row(det, "Hold time", "How long to hold 👍 / 🤟",
                                                    2, 15, lambda x: f"{x / 10:.1f} s")
        self.open_only = self._toggle_row(det, "Open hand only",
                                          "Only count swipes made with an open hand or V sign (fewer accidents)")
        self.palm_only = self._toggle_row(det, "Palm only",
                                          "Ignore your hand when it shows its back to the camera (fewer accidents)")
        self.picker = self._toggle_row(det, "Window picker",
                                       "Hold an open hand still for a second to open the window switcher, move to "
                                       "pick, close or lower your hand to switch")
        self.every_window = self._toggle_row(det, "Every window (Ubuntu)",
                                             "Alt+Tab, swipes and the picker go through every window, not one per "
                                             "app (apps move to Super+Tab). The app sets this for you.")
        self.every_window.setEnabled(sys.platform.startswith("linux"))
        v.addWidget(det)

        cam = Card(pad=22, spacing=16)
        cam.lay.addWidget(label("Camera", "h2"))
        r = QHBoxLayout()
        tv = QVBoxLayout()
        tv.setSpacing(2)
        tv.addWidget(label("Camera number", None))
        tv.addWidget(label("0 is the built-in or first webcam", "faint"))
        r.addLayout(tv, 1)
        self.camera = QSpinBox(minimum=0, maximum=9)
        self.camera.setFixedWidth(90)
        r.addWidget(self.camera)
        cam.lay.addLayout(r)
        v.addWidget(cam)

        sysc = Card(pad=22, spacing=16)
        sysc.lay.addWidget(label("System", "h2"))
        self.autostart = self._toggle_row(sysc, "Start with my computer",
                                          "Opens " + BRAND.APP_NAME + " (minimised) and starts it when you log in")
        btns = QHBoxLayout()
        if sys.platform == "win32" or sys.platform.startswith("linux"):
            menu = QPushButton("Add to Start menu" if sys.platform == "win32" else "Add to apps menu")
            menu.setCursor(Qt.PointingHandCursor)
            menu.clicked.connect(self._add_menu)
            btns.addWidget(menu)
        if sys.platform.startswith("linux") and keys.session_kind() == "wayland":
            fix = QPushButton("Fix key permission")
            fix.setCursor(Qt.PointingHandCursor)
            fix.clicked.connect(lambda: self._fix_permission())
            btns.addWidget(fix)
        btns.addStretch()
        sysc.lay.addLayout(btns)
        sysc.lay.addWidget(label(f"Settings file: {config.config_path()}", "faint", wrap=True))
        sysc.lay.addWidget(label(f"Log file: {config.log_path()}", "faint", wrap=True))
        v.addWidget(sysc)

        upc = Card(pad=22, spacing=16)
        upc.lay.addWidget(label("Updates", "h2"))
        self.auto_updates = self._toggle_row(upc, "Check for updates automatically",
                                             "Looks for a new version when the app opens")
        ur = QHBoxLayout()
        chk = QPushButton("Check now")
        chk.setCursor(Qt.PointingHandCursor)
        chk.clicked.connect(lambda: self.check_updates(True))
        ur.addWidget(chk)
        self.update_status = label(f"You have version {__version__}.", "muted", wrap=True)
        ur.addWidget(self.update_status, 1)
        upc.lay.addLayout(ur)
        v.addWidget(upc)
        v.addStretch()
        return page

    def _slider_row(self, card, title, sub, lo, hi, fmt):
        r = QHBoxLayout()
        tv = QVBoxLayout()
        tv.setSpacing(2)
        tv.addWidget(label(title, None))
        tv.addWidget(label(sub, "faint"))
        r.addLayout(tv, 2)
        s = QSlider(Qt.Horizontal, minimum=lo, maximum=hi)
        s.setCursor(Qt.PointingHandCursor)
        val = label("", "muted")
        val.setMinimumWidth(130)
        val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        s.valueChanged.connect(lambda x: val.setText(fmt(x)))
        r.addWidget(s, 2)
        r.addWidget(val)
        card.lay.addLayout(r)
        return s, val

    def _toggle_row(self, card, title, sub):
        r = QHBoxLayout()
        tv = QVBoxLayout()
        tv.setSpacing(2)
        tv.addWidget(label(title, None))
        tv.addWidget(label(sub, "faint", wrap=True))
        r.addLayout(tv, 1)
        t = Toggle()
        r.addWidget(t)
        card.lay.addLayout(r)
        return t

    def _help_page(self):
        page, v = self._page("Help", "Everything you need, in order.")
        steps = [
            ("1", "Sit in the light", "About an arm's length from the webcam, in a well-lit room. More light = "
                                      "faster and more reliable."),
            ("2", "Press play", "The status turns green: it's watching. The first start downloads the hand model "
                                "(~8 MB) once; after that it works offline."),
            ("3", "Swipe", "Show your open hand for a moment, then one quick, straight move across about a fifth "
                           "of the picture. To go the other way next, pause first, or close your hand while "
                           "you bring it back."),
            ("4", "Pick a window", "Hold your open hand still for about a second: the window switcher opens and "
                                   "stays open. Move your hand left or right to pick, then close your hand or lower "
                                   "it to switch to that window. Turn it off in Settings."),
            ("5", "Hold a sign", "👍 or 🤟: hold still for half a second to jump to that app."),
            ("6", "Make it yours", "Gestures: pick what each one does. Apps: add apps to jump to. Settings: swipe "
                                   "length, hold time, start with your computer."),
        ]
        for num, title, text in steps:
            card = Card(pad=18)
            h = QHBoxLayout()
            n = QLabel(num)
            n.setFixedSize(36, 36)
            n.setAlignment(Qt.AlignCenter)
            n.setStyleSheet(f"font-weight: 700; color: white; border-radius: 18px; background: qlineargradient("
                            f"x1:0, y1:0, x2:1, y2:1, stop:0 {ACCENT}, stop:1 {ACCENT2});")
            h.addWidget(n, alignment=Qt.AlignTop)
            h.addSpacing(8)
            tv = QVBoxLayout()
            tv.setSpacing(4)
            tv.addWidget(label(title, "h2"))
            tv.addWidget(label(text, "muted", wrap=True))
            h.addLayout(tv, 1)
            card.lay.addLayout(h)
            v.addWidget(card)
        linux = Card(pad=18)
        linux.lay.addWidget(label("🐧  Linux notes", "h2"))
        linux.lay.addWidget(label(
            "• <b>Wayland</b> (most new Ubuntu / Fedora): the first time you press play it asks for permission to "
            "press keys. Click <b>Fix now</b> and type your password. One time only.<br>"
            "• <b>GNOME</b>: “minimise all” needs a <i>Hide all normal windows</i> shortcut: Settings → Keyboard → "
            "Shortcuts → Navigation → Super+D.<br>"
            "• <b>App gestures</b>: on X11 install <i>wmctrl</i> so open windows are found and maximised. On Wayland "
            "the app is started or focused through its program.", "muted",
            wrap=True))
        v.addWidget(linux)
        v.addStretch()
        return page

    # ------------------------------------------------------------ tray
    def _build_tray(self):
        self.tray = None
        self.told_tray = False
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(make_icon(), self)
        self.tray.setToolTip(BRAND.APP_NAME)
        menu = QMenu()
        self.tray_toggle = QAction("Start", self, triggered=self.toggle)
        menu.addAction(self.tray_toggle)
        menu.addAction(QAction("Open " + BRAND.APP_NAME, self, triggered=self._show_window))
        menu.addSeparator()
        menu.addAction(QAction("Quit", self, triggered=self.quit))
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda reason: self._show_window()
                                    if reason == QSystemTrayIcon.Trigger else None)
        self.tray.show()

    # ------------------------------------------------------------ form <-> config
    def _action_text(self, action):
        if action.startswith("app:"):
            return f"Open {action[4:]}"
        if action.startswith("keys:"):
            return f"Press {action[5:]}"
        return ACTION_NAMES.get(action, action)

    def _app_names(self):
        return [n.text().strip() for _, n, *_ in self.app_rows if n.text().strip()]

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
            if current.startswith("keys:") and current != KEYS_CHOICE:
                self.key_edits[key].setText(current[5:])
                current = KEYS_CHOICE
            i = combo.findData(current)
            combo.setCurrentIndex(i if i >= 0 else combo.findData("none"))
            combo.blockSignals(False)
            self.key_edits[key].setVisible(combo.currentData() == KEYS_CHOICE)

    def _load_into_form(self):
        c = self.cfg
        for card, *_ in list(self.app_rows):
            card.deleteLater()
        self.app_rows.clear()
        for name, a in c.apps.items():
            self._add_app_row(name, a.get("title", ""), a.get("program", ""), a.get("slot", 0), a.get("mode", "focus"))
        for combo in self.combos.values():
            combo.clear()
        self._refresh_action_choices()
        for key, combo in self.combos.items():
            a = c.gestures.get(key, "none")
            if a.startswith("keys:"):
                self.key_edits[key].setText(a[5:])
                a = KEYS_CHOICE
            i = combo.findData(a)
            combo.setCurrentIndex(i if i >= 0 else combo.findData("none"))
        self.sens.setValue(round(c.swipe_distance * 100))
        self.hold.setValue(round(c.hold_time * 10))
        self.camera.setValue(c.camera)
        self.open_only.setChecked(c.require_open_palm)
        self.picker.setChecked(c.palm_picker)
        self.palm_only.setChecked(c.palm_only)
        self.every_window.setChecked(c.every_window)
        self.auto_updates.setChecked(c.check_updates)
        try:
            self.autostart.setChecked(system.autostart_enabled())
        except Exception:
            self.autostart.setEnabled(False)
        self._fill_quick()

    def _form_to_config(self):
        c = copy.deepcopy(self.cfg)
        app_map = {}
        for _, n, t, p, s, m in self.app_rows:
            name = n.text().strip()
            if name:
                entry = {"title": t.text().strip() or name}
                if p.text().strip():
                    entry["program"] = p.text().strip()
                if s.value():
                    entry["slot"] = s.value()
                if m.currentData() == "new":
                    entry["mode"] = "new"
                app_map[name] = entry
        c.apps = app_map
        for key, combo in self.combos.items():
            a = combo.currentData() or "none"
            if a == KEYS_CHOICE:
                k = self.key_edits[key].text().strip().lower().replace(" ", "")
                a = f"keys:{k}" if k else "none"
            if a.startswith("app:") and a[4:] not in app_map:
                a = "none"
            c.gestures[key] = a
        c.swipe_distance = c.swipe_distance_vertical = self.sens.value() / 100
        c.hold_time = self.hold.value() / 10
        c.camera = self.camera.value()
        c.require_open_palm = self.open_only.isChecked()
        c.palm_picker = self.picker.isChecked()
        c.palm_only = self.palm_only.isChecked()
        c.every_window = self.every_window.isChecked()
        c.check_updates = self.auto_updates.isChecked()
        return c

    def save(self, saved_label=None):
        self.cfg = self._form_to_config()
        config.save(self.cfg)
        if sys.platform.startswith("linux"):
            try:
                gnome_every_window(self.cfg.every_window, config.FileLog())
            except Exception:
                pass
        try:
            if self.autostart.isEnabled() and self.autostart.isChecked() != system.autostart_enabled():
                system.set_autostart(self.autostart.isChecked())
        except Exception as e:
            QMessageBox.warning(self, "Start with my computer", f"Couldn't change it: {e}")
        self._refresh_action_choices()
        self._fill_quick()
        if saved_label is not None:
            saved_label.setText("✓ Saved")
            QTimer.singleShot(2500, lambda: saved_label.setText(""))
        if self.running():
            self.stop()
            QTimer.singleShot(600, self.start)  # restart with the new settings

    # ------------------------------------------------------------ engine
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
                        want_frames=lambda: self.preview_on, log=config.FileLog())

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
        self._set_status("Starting…", AMBER)
        self.play.set_running(True)
        self.hint.setText("Starting the camera…")

    def stop(self):
        if self.stop_event:
            self.stop_event.set()
        self._set_status("Stopping…", AMBER)

    def _on_finished(self, err):
        self.play.set_running(False)
        self.preview.clear("Camera preview is off" if not self.preview_on else "Press play to see the camera")
        if err:
            self._set_status("Problem", RED)
            self.hint.setText(err)
            if self.isHidden() and self.tray:
                self.tray.showMessage(BRAND.APP_NAME, err, QSystemTrayIcon.Warning, 8000)
        else:
            self._set_status("Stopped", FAINT)
            self.hint.setText("Press play to start watching")
        self.reason.setText("")

    def _on_event(self, kind, data):
        if kind == "status":
            running = data == "Running"
            self._set_status(data, GREEN if running else AMBER)
            if running:
                self.hint.setText("Watching · show your open hand, then swipe")
        elif kind == "gesture" and data[0].startswith("pick_"):  # window picker: count the switch, not each step
            gesture = data[0]
            if gesture == "pick_done":
                self.count += 1
                self.counter.setText(str(self.count))
            self.last_emoji.setText("✋")
            self.last.setText({"pick_start": "Window picker  →  move your hand to pick",
                               "pick_done": "Window picker  →  switched"}.get(gesture, "Window picker  →  picking"))
            self.reason.setText("")
        elif kind == "gesture":
            gesture, action = data
            self.count += 1
            self.counter.setText(str(self.count))
            self.last_emoji.setText(next((e for k, e, *_ in GESTURES if k == gesture), "👋"))
            title = next((t for k, _, t, *_ in GESTURES if k == gesture), gesture)
            self.last.setText(f"{title}  →  {self._action_text(action)}")
            self.reason.setText("")
        elif kind == "reason":
            self.reason.setText(data[1:] if data.startswith("!") else f"Didn't count: {data}")
        elif kind == "frame" and self.preview_on:
            rgb = data[:, :, ::-1].copy()
            h, w = rgb.shape[:2]
            self.preview.set_frame(QPixmap.fromImage(QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888)))

    def _toggle_preview(self, on):
        self.preview_on = on
        if not on:
            self.preview.clear("Camera preview is off")
        elif not self.running():
            self.preview.clear("Press play to see the camera")

    def _set_status(self, text, color):
        self.status.set(text, color)
        self.side_status.set(text, color)
        running = text in ("Running", "Starting…")
        if self.tray:
            self.tray.setIcon(make_icon(running))
            self.tray_toggle.setText("Pause" if running else "Start")
        self.setWindowIcon(make_icon(running))

    # ------------------------------------------------------------ Linux helpers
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
            QMessageBox.warning(self, "Shortcut", str(e))

    # ------------------------------------------------------------ updates
    def check_updates(self, asked):
        if BRAND.BETA:  # the normal app's releases would replace the beta with the normal app
            self.update_status.setText("This is the beta: updates are off. New betas come from the download page.")
            return
        if asked:
            self.update_status.setText("Checking…")

        def run():
            try:
                self.ub.found.emit(updater.check(), asked)
            except Exception as e:  # offline, GitHub down, repo not public...
                self.ub.failed.emit(str(e), asked)
        threading.Thread(target=run, daemon=True).start()

    def _update_found(self, up, asked):
        self.update_info = up
        if not up:
            if asked:
                self.update_status.setText(f"You're up to date (version {__version__}).")
            return
        how = "Update now" if up.asset else "Download"
        self.banner_text.setText(f"<b>Version {up.version} is out.</b> You have {__version__}. "
                                 + ("One click installs it and reopens the app." if up.asset
                                    else "Download the new installer from GitHub."))
        self.banner_btn.setText(how)
        self.banner_btn.setEnabled(True)
        self.banner.show()
        self.update_status.setText(f"Version {up.version} is available.")
        if self.tray and (self.isHidden() or self.isMinimized()):
            self.tray.showMessage(BRAND.APP_NAME, f"Version {up.version} is available.",
                                  QSystemTrayIcon.Information, 6000)

    def _update_failed(self, err, asked):
        if asked:
            self.update_status.setText(f"Couldn't check for updates: {err}")

    def do_update(self):
        up = self.update_info
        if not up:
            return
        if not up.asset:
            QDesktopServices.openUrl(QUrl(up.page))
            return
        self.banner_btn.setEnabled(False)
        self.banner_text.setText(f"Downloading version {up.version}…")

        def run():
            try:
                path = updater.download(up, lambda d, t: self.ub.progress.emit(d, t))
                self.ub.ready.emit(path)
            except Exception as e:
                self.ub.failed.emit(str(e), True)
                self.ub.found.emit(up, False)
        threading.Thread(target=run, daemon=True).start()

    def _update_progress(self, done, total):
        mb = done / 1e6
        pct = f" ({done * 100 // total}%)" if total else ""
        self.banner_text.setText(f"Downloading version {self.update_info.version}… {mb:.0f} MB{pct}")

    def _update_ready(self, path):
        self.banner_text.setText("Installing… the app will reopen by itself.")
        QApplication.processEvents()
        try:
            updater.install(path)
        except Exception as e:
            self.banner_text.setText(f"Update didn't install: {e}")
            self.banner_btn.setEnabled(True)
            return
        if sys.platform != "win32":
            updater.restart()
        self.quit()

    # ------------------------------------------------------------ window / tray
    def _show_window(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, ev):
        # owner's request (0.7.0): X hides the window, gestures keep running, open it again from the tray icon.
        # No tray to come back from: closing the window quits the app.
        if BRAND.CLOSE_TO_TRAY and self.tray and not self.quitting:
            ev.ignore()
            self.hide()
            if not self.told_tray:
                self.told_tray = True
                self.tray.showMessage(BRAND.APP_NAME, "Still running. Open it or quit it from the tray icon.",
                                      QSystemTrayIcon.Information, 5000)
            return
        ev.accept()
        self.quit()

    def quit(self):
        self.quitting = True
        self._shutdown()
        QApplication.quit()

    def _shutdown(self):
        if self.tray:
            self.tray.hide()  # take the icon away now (Windows leaves dead icons until hovered)
        if self.stop_event:
            self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=3)


def main():
    for var in ("QT_QPA_PLATFORM_PLUGIN_PATH", "QT_PLUGIN_PATH"):  # set by OpenCV's own Qt: not ours
        os.environ.pop(var, None)
    app = QApplication(sys.argv)
    app.setApplicationName("Swipe Switcher")
    app.setDesktopFileName(BRAND.APP_ID)
    app.setQuitOnLastWindowClosed(False)
    load_fonts()
    app.setFont(QFont("Inter", 10))
    if getattr(sys, "frozen", False) and sys.platform == "win32":
        lnk = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs",
                           BRAND.APP_NAME + ".lnk")
        if not os.path.exists(lnk):  # first run of the downloaded app: put it in the Start menu
            try:
                system.add_to_app_menu()
            except Exception:
                pass
    # one copy only: opening it again brings the running window forward instead of a 2nd/3rd copy
    server = single_instance()
    if server is None:
        sys.exit(0)
    start_hidden = "--tray" in sys.argv or "--minimized" in sys.argv
    win = Window(start_hidden=start_hidden)
    server.newConnection.connect(lambda: (server.nextPendingConnection(), win._show_window()))
    if start_hidden:
        win.showMinimized()
    else:
        win.show()
    app.aboutToQuit.connect(win._shutdown)
    code = app.exec()
    server.close()
    os._exit(code)  # don't let a stuck camera thread keep the process alive


def single_instance():
    """Listen as the one running copy, or poke the running copy and return None."""
    name = BRAND.APP_ID + "-" + "".join(ch for ch in (os.environ.get("USERNAME") or os.environ.get("USER") or "me")
                                       if ch.isalnum())
    sock = QLocalSocket()
    sock.connectToServer(name)
    if sock.waitForConnected(300):
        sock.disconnectFromServer()
        return None
    QLocalServer.removeServer(name)  # left over from a crash
    server = QLocalServer()
    server.listen(name)
    return server


if __name__ == "__main__":
    main()
