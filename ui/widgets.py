"""Original pure PySide6 WinUI 3 style widget & frameless window library (GNU AGPL-3.0)."""

from __future__ import annotations

import ctypes
import math
import sys
import weakref
from ctypes import wintypes

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QModelIndex,
    QObject,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
    Slot,
)
from PySide6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
    QTextBlockFormat,
    QTextCursor,
)
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFrame,
    QHeaderView,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QStyle,
    QStyleFactory,
    QStyledItemDelegate,
    QTableWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ui.icons import make_icon, make_pixmap
from ui.theme import apply_windows_titlebar_theme, build_ui_font, theme_manager


def _parse_color(text: str) -> QColor:
    if text.startswith("rgba"):
        inner = text[text.find("(") + 1 : text.find(")")]
        parts = [s.strip() for s in inner.split(",")]
        return QColor(int(parts[0]), int(parts[1]), int(parts[2]), int(float(parts[3]) * 255))
    return QColor(text)


def _paint_focus_underline(widget: QWidget, progress: float = 1.0, radius: float = 5.0) -> None:
    """Paint the signature WinUI 3 2px accent underline expanding smoothly from center."""
    if progress <= 0.01 or widget.objectName() == "logViewer" or widget.width() <= 2 or widget.height() <= 2:
        return
    p = max(0.0, min(1.0, float(progress)))
    painter = QPainter(widget)
    if not painter.isActive():
        return
    try:
        painter.setRenderHint(QPainter.Antialiasing, True)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(0.5, 0.5, widget.width() - 1.0, widget.height() - 1.0), radius, radius)
        painter.setClipPath(clip)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(theme_manager.palette["accent"]))
        bar_w = float(widget.width()) * p
        bar_x = (float(widget.width()) - bar_w) / 2.0
        painter.drawRect(QRectF(bar_x, widget.height() - 2.0, bar_w, 2.0))
    finally:
        painter.end()


class _FocusUnderlineAnimator(QObject):
    """Drives smooth center-out / center-in focus underline animation for input widgets."""

    def __init__(self, target: QWidget, repaint_target: QWidget | None = None):
        super().__init__(target)
        self._target = target
        self._repaint_target = repaint_target or target
        self.progress = 1.0 if target.hasFocus() else 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_value)

    def _on_value(self, val) -> None:
        self.progress = float(val)
        self._repaint_target.update()

    def animate_to(self, focused: bool) -> None:
        end_val = 1.0 if focused else 0.0
        if abs(self.progress - end_val) < 0.01:
            self.progress = end_val
            self._repaint_target.update()
            return
        self._anim.stop()
        self._anim.setDuration(170 if focused else 130)
        self._anim.setStartValue(self.progress)
        self._anim.setEndValue(end_val)
        self._anim.start()


class _FocusBarOverlay(QWidget):
    """Mouse-transparent overlay painting the WinUI 3 bottom focus bar on QAbstractScrollArea hosts."""

    def __init__(self, host: QWidget, animator: _FocusUnderlineAnimator, radius: float = 5.0):
        super().__init__(host)
        self._host = host
        self._animator = animator
        self._radius = radius
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        theme_manager.themeChanged.connect(self._on_theme_changed)

    @Slot(bool)
    def _on_theme_changed(self, _is_dark: bool) -> None:
        self.update()

    def paintEvent(self, _event) -> None:
        if self._host.objectName() == "logViewer" or self.width() <= 2 or self.height() <= 2:
            return
        p = max(0.0, min(1.0, float(self._animator.progress)))
        if p <= 0.01:
            return
        painter = QPainter(self)
        if not painter.isActive():
            return
        try:
            painter.setRenderHint(QPainter.Antialiasing, True)
            clip = QPainterPath()
            clip.addRoundedRect(
                QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0),
                self._radius,
                self._radius,
            )
            painter.setClipPath(clip)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(theme_manager.palette["accent"]))
            bar_w = float(self.width()) * p
            bar_x = (float(self.width()) - bar_w) / 2.0
            painter.drawRect(QRectF(bar_x, self.height() - 2.0, bar_w, 2.0))
        finally:
            painter.end()


# ---------------------------------------------------------------------------
# Win32 native frameless helpers (pure ctypes, zero external dependencies)
# ---------------------------------------------------------------------------
if sys.platform == "win32":

    class _MARGINS(ctypes.Structure):
        _fields_ = [
            ("cxLeftWidth", ctypes.c_int),
            ("cxRightWidth", ctypes.c_int),
            ("cyTopHeight", ctypes.c_int),
            ("cyBottomHeight", ctypes.c_int),
        ]

    class _NCCALCSIZE_PARAMS(ctypes.Structure):
        _fields_ = [
            ("rgrc", wintypes.RECT * 3),
            ("lppos", ctypes.c_void_p),
        ]

    class _MONITORINFO(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("rcMonitor", wintypes.RECT),
            ("rcWork", wintypes.RECT),
            ("dwFlags", wintypes.DWORD),
        ]

    _u32 = ctypes.WinDLL("user32", use_last_error=True)
    _u32.IsZoomed.argtypes = [wintypes.HWND]
    _u32.IsZoomed.restype = wintypes.BOOL
    _u32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    _u32.GetWindowRect.restype = wintypes.BOOL
    _u32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
    _u32.ClientToScreen.restype = wintypes.BOOL
    _u32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    _u32.MonitorFromWindow.restype = wintypes.HMONITOR
    _u32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(_MONITORINFO)]
    _u32.GetMonitorInfoW.restype = wintypes.BOOL
    _u32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    _u32.GetWindowLongW.restype = ctypes.c_long
    _u32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
    _u32.SetWindowLongW.restype = ctypes.c_long
    _u32.SetWindowPos.argtypes = [
        wintypes.HWND,
        wintypes.HWND,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.UINT,
    ]
    _u32.SetWindowPos.restype = wintypes.BOOL

    _dwm = ctypes.WinDLL("dwmapi", use_last_error=True)
    _dwm.DwmExtendFrameIntoClientArea.argtypes = [wintypes.HWND, ctypes.POINTER(_MARGINS)]
    _dwm.DwmExtendFrameIntoClientArea.restype = ctypes.c_long


# ---------------------------------------------------------------------------
# Typography & Containers
# ---------------------------------------------------------------------------
class ThemeLabel(QLabel):
    """QLabel supporting WinUI 3 typography roles, semantic colors, and crisp vector status dots."""

    _ROLE_FONTS: dict[str, tuple[int, QFont.Weight]] = {
        "subtitle": (20, QFont.Weight.DemiBold),
        "strong": (14, QFont.Weight.DemiBold),
        "body": (14, QFont.Weight.Normal),
        "caption": (12, QFont.Weight.Normal),
        "windowTitle": (12, QFont.Weight.Normal),
    }

    # (light_core, light_hi, dark_core, dark_hi) for unclipped vector status spheres
    _STATUS_DOT_STYLES: dict[str, tuple[str, str, str, str]] = {
        "🟢": ("#10B968", "#6EE7A8", "#22D47C", "#86F5BC"),
        "⚪": ("#9CA3AF", "#E5E7EB", "#B8B8C2", "#F3F4F6"),
        "🔴": ("#DC2626", "#FCA5A5", "#EF4444", "#FCA5A5"),
    }

    def __init__(self, text: str = "", role: str = "body", parent: QWidget | None = None):
        super().__init__("", parent)
        self.setProperty("role", role)
        px, wt = self._ROLE_FONTS.get(role, (14, QFont.Weight.Normal))
        self.setFont(build_ui_font(px, wt))
        self._custom_colors: tuple[str, str] | None = None
        self._dot_key: str | None = None
        theme_manager.themeChanged.connect(self._on_theme_changed)
        self.setText(text)

    def setText(self, text: str) -> None:
        s = str(text or "")
        matched: str | None = None
        for ch in self._STATUS_DOT_STYLES:
            if s.startswith(ch):
                matched = ch
                break
        if matched is not None:
            self._dot_key = matched
            rest = s[len(matched) :].lstrip(" ")
            self.setContentsMargins(18, 0, 0, 0)
            super().setText(rest)
        else:
            self._dot_key = None
            self.setContentsMargins(0, 0, 0, 0)
            super().setText(s)
        self.update()

    def setTextColor(self, light: str, dark: str) -> None:
        self._custom_colors = (light, dark)
        self._apply_custom_color()

    def clearTextColor(self) -> None:
        self._custom_colors = None
        self.setStyleSheet("")

    @Slot(bool)
    def _on_theme_changed(self, _is_dark: bool) -> None:
        if self._custom_colors is not None:
            self._apply_custom_color()
        if self._dot_key is not None:
            self.update()

    def _apply_custom_color(self) -> None:
        if self._custom_colors is None:
            return
        color = self._custom_colors[1] if theme_manager.is_dark else self._custom_colors[0]
        self.setStyleSheet(f"color: {color};")

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if self._dot_key is None:
            return
        l_core, l_hi, d_core, d_hi = self._STATUS_DOT_STYLES[self._dot_key]
        core = QColor(d_core if theme_manager.is_dark else l_core)
        hi = QColor(d_hi if theme_manager.is_dark else l_hi)

        painter = QPainter(self)
        if not painter.isActive():
            return
        try:
            painter.setRenderHint(QPainter.Antialiasing, True)
            if not self.isEnabled():
                painter.setOpacity(0.45)

            d = 10.5
            cx = 6.2
            cy = self.height() / 2.0
            grad = QRadialGradient(QPointF(cx - 1.8, cy - 1.8), d * 0.72)
            grad.setColorAt(0.0, hi)
            grad.setColorAt(0.55, core)
            grad.setColorAt(1.0, core.darker(118))

            painter.setPen(Qt.NoPen)
            painter.setBrush(grad)
            painter.drawEllipse(QPointF(cx, cy), d / 2.0, d / 2.0)
        finally:
            painter.end()


class SubtitleLabel(ThemeLabel):
    def __init__(self, text: str = "", parent: QWidget | None = None):
        super().__init__(text, role="subtitle", parent=parent)


class StrongBodyLabel(ThemeLabel):
    def __init__(self, text: str = "", parent: QWidget | None = None):
        super().__init__(text, role="strong", parent=parent)


class BodyLabel(ThemeLabel):
    def __init__(self, text: str = "", parent: QWidget | None = None):
        super().__init__(text, role="body", parent=parent)


class CaptionLabel(ThemeLabel):
    def __init__(self, text: str = "", parent: QWidget | None = None):
        super().__init__(text, role="caption", parent=parent)


class CardWidget(QFrame):
    """WinUI 3 elevated clean rounded card."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("cardWidget")
        self.setFrameShape(QFrame.NoFrame)


class IconWidget(QWidget):
    """Clean theme-reactive vector icon widget matching WinUI 3 status cards."""

    def __init__(
        self,
        icon_name: str,
        size: int = 28,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._icon_name = icon_name
        self.setFixedSize(size, size)
        theme_manager.themeChanged.connect(self._on_theme_changed)

    @Slot(bool)
    def _on_theme_changed(self, _is_dark: bool) -> None:
        self.update()

    def setIconName(self, icon_name: str) -> None:
        self._icon_name = icon_name
        self.update()

    def paintEvent(self, _event) -> None:
        sz = min(self.width(), self.height())
        if sz <= 0:
            return
        painter = QPainter(self)
        if not painter.isActive():
            return
        try:
            painter.setRenderHint(QPainter.Antialiasing, True)
            pm = make_pixmap(
                self._icon_name,
                theme_manager.palette["icon"],
                size=sz,
                dpr=self.devicePixelRatioF(),
            )
            painter.drawPixmap((self.width() - sz) // 2, (self.height() - sz) // 2, pm)
        finally:
            painter.end()


# ---------------------------------------------------------------------------
# Buttons, Switches & CheckBox
# ---------------------------------------------------------------------------
class PushButton(QPushButton):
    """WinUI 3 theme-reactive secondary button with fine vector icon."""

    def __init__(
        self,
        icon_or_text: str = "",
        text: str | None = None,
        parent: QWidget | None = None,
        variant: str = "secondary",
    ):
        if text is None or isinstance(text, QWidget):
            actual_parent = text if isinstance(text, QWidget) else parent
            super().__init__(icon_or_text, actual_parent)
            self._icon_name = ""
        else:
            super().__init__(text, parent)
            self._icon_name = icon_or_text

        self._variant = variant
        self.setProperty("btnVariant", variant)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(32)
        self.setIconSize(QSize(16, 16))
        theme_manager.themeChanged.connect(self._refresh_icon)
        self._refresh_icon()

    def setIconName(self, icon_name: str) -> None:
        self._icon_name = icon_name
        self._refresh_icon()

    @Slot(bool)
    def _refresh_icon(self, _is_dark: bool | None = None) -> None:
        if not self._icon_name:
            self.setIcon(QIcon())
            return
        p = theme_manager.palette
        dpr = self.devicePixelRatioF() or None
        ico_sz = self.iconSize()
        sz = max(12, min(ico_sz.width(), ico_sz.height())) if ico_sz.isValid() else 16
        normal_color = p["accent_fg"] if self._variant == "primary" else p["icon"]
        icon = QIcon()
        icon.addPixmap(make_pixmap(self._icon_name, normal_color, size=sz, dpr=dpr), QIcon.Normal)
        icon.addPixmap(make_pixmap(self._icon_name, p["text_muted"], size=sz, dpr=dpr), QIcon.Disabled)
        self.setIcon(icon)


class PrimaryPushButton(PushButton):
    """WinUI 3 accent primary button."""

    def __init__(
        self,
        icon_or_text: str = "",
        text: str | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(icon_or_text, text, parent=parent, variant="primary")


class ToggleSwitch(QWidget):
    """WinUI 3 ToggleSwitch: hollow outlined pill when OFF, accent filled pill when ON."""

    checkedChanged = Signal(bool)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._checked = False
        self._hovered = False
        self._pressed = False
        self._thumb_pos = 0.0
        self._knob_size = 11.6
        self._off_text = "关闭"
        self._on_text = "开启"
        self._track_w = 40
        self._track_h = 20
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(self._track_w + 10, 2, 2, 2)
        lay.setSpacing(0)
        self._label = BodyLabel(self._off_text, self)
        lay.addWidget(self._label)
        self.setMinimumHeight(26)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_anim_value)

        self._knob_anim = QVariantAnimation(self)
        self._knob_anim.setDuration(110)
        self._knob_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._knob_anim.valueChanged.connect(self._on_knob_anim_value)

        theme_manager.themeChanged.connect(self._on_theme_changed)

    @Slot(bool)
    def _on_theme_changed(self, _is_dark: bool) -> None:
        self.update()

    def _on_anim_value(self, val) -> None:
        self._thumb_pos = float(val)
        self.update()

    def _on_knob_anim_value(self, val) -> None:
        self._knob_size = float(val)
        self.update()

    def _animate_knob_size(self, target_d: float) -> None:
        self._knob_anim.stop()
        self._knob_anim.setStartValue(self._knob_size)
        self._knob_anim.setEndValue(target_d)
        self._knob_anim.start()

    def setOffText(self, text: str) -> None:
        self._off_text = text
        if not self._checked:
            self._label.setText(text)
        self.adjustSize()

    def setOnText(self, text: str) -> None:
        self._on_text = text
        if self._checked:
            self._label.setText(text)
        self.adjustSize()

    def isChecked(self) -> bool:
        return self._checked

    def setChecked(self, checked: bool, animate: bool = False) -> None:
        target = bool(checked)
        changed = target != self._checked
        self._checked = target
        self._label.setText(self._on_text if self._checked else self._off_text)
        if animate:
            self._anim.stop()
            self._anim.setStartValue(self._thumb_pos)
            self._anim.setEndValue(1.0 if self._checked else 0.0)
            self._anim.start()
        else:
            self._anim.stop()
            self._thumb_pos = 1.0 if self._checked else 0.0
            self.update()
        if changed:
            self.checkedChanged.emit(self._checked)

    def enterEvent(self, event) -> None:
        self._hovered = True
        self._animate_knob_size(13.2)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self._pressed = False
        self._animate_knob_size(11.6)
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._pressed = True
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        was_pressed = self._pressed
        self._pressed = False
        if was_pressed and event.button() == Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            self.setChecked(not self._checked, animate=True)
            event.accept()
            return
        self.update()
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            self.setChecked(not self._checked, animate=True)
            event.accept()
            return
        super().keyPressEvent(event)

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        self.update()

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        self.update()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.EnabledChange:
            self._hovered = False
            self._pressed = False
            self.setCursor(Qt.PointingHandCursor if self.isEnabled() else Qt.ArrowCursor)
            self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        if not painter.isActive():
            return
        try:
            painter.setRenderHint(QPainter.Antialiasing, True)

            enabled = self.isEnabled()
            if not enabled:
                painter.setOpacity(0.45)

            p = theme_manager.palette
            y = (self.height() - self._track_h) / 2.0
            track_rect = QRectF(0.75, y + 0.75, self._track_w - 1.5, self._track_h - 1.5)
            r = (self._track_h - 1.5) / 2.0
            t = self._thumb_pos

            if t > 0.5:
                fill = QColor(p["accent_hover"] if (self._hovered and enabled) else p["accent"])
                painter.setPen(Qt.NoPen)
                painter.setBrush(fill)
                painter.drawRoundedRect(QRectF(0.0, y, self._track_w, self._track_h), self._track_h / 2.0, self._track_h / 2.0)
                knob_color = QColor(p["accent_fg"])
            else:
                bg = QColor(255, 255, 255, 16) if (self._hovered and enabled and theme_manager.is_dark) else (
                    QColor(0, 0, 0, 10) if (self._hovered and enabled) else Qt.transparent
                )
                painter.setBrush(bg)
                painter.setPen(QPen(QColor(p["switch_off_border"]), 1.25))
                painter.drawRoundedRect(track_rect, r, r)
                knob_color = QColor(p["switch_off_knob"])

            knob_d = self._knob_size
            knob_w = knob_d + (4.2 if (self._pressed and enabled) else 0.0)
            pad = (self._track_h - knob_d) / 2.0
            travel = self._track_w - pad * 2.0 - knob_w
            knob_x = pad + travel * t
            knob_y = y + pad

            painter.setPen(Qt.NoPen)
            painter.setBrush(knob_color)
            painter.drawRoundedRect(QRectF(knob_x, knob_y, knob_w, knob_d), knob_d / 2.0, knob_d / 2.0)

            if enabled and self.hasFocus():
                focus_c = QColor(p["accent"])
                focus_c.setAlphaF(0.65)
                painter.setBrush(Qt.NoBrush)
                painter.setPen(QPen(focus_c, 1.5))
                painter.drawRoundedRect(
                    QRectF(0.75, y - 1.75, self._track_w - 1.5, self._track_h + 3.5),
                    (self._track_h + 3.5) / 2.0,
                    (self._track_h + 3.5) / 2.0,
                )
        finally:
            painter.end()


class ModernCheckBox(QCheckBox):
    """WinUI 3 CheckBox with 4.5px rounded corners and animated check stroke."""

    def __init__(self, text: str = "", parent: QWidget | None = None):
        super().__init__(text, parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(24)
        self._hovered = False
        self._check_progress = 1.0 if self.isChecked() else 0.0
        self._check_anim = QVariantAnimation(self)
        self._check_anim.setDuration(150)
        self._check_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._check_anim.valueChanged.connect(self._on_check_anim)
        self.toggled.connect(self._on_toggled)
        theme_manager.themeChanged.connect(self._on_theme_changed)

    @Slot(bool)
    def _on_theme_changed(self, _is_dark: bool) -> None:
        self.update()

    def _on_check_anim(self, val) -> None:
        self._check_progress = float(val)
        self.update()

    def _sync_check_visual(self, checked: bool, allow_anim: bool = True) -> None:
        target = 1.0 if checked else 0.0
        if not allow_anim or not self.isVisible():
            self._check_anim.stop()
            self._check_progress = target
            self.update()
            return
        self._check_anim.stop()
        self._check_anim.setStartValue(self._check_progress)
        self._check_anim.setEndValue(target)
        self._check_anim.start()

    def _on_toggled(self, checked: bool) -> None:
        self._sync_check_visual(checked, allow_anim=True)

    def checkStateSet(self) -> None:
        super().checkStateSet()
        # 兼容 blockSignals(True) + setChecked(...) 场景，确保视觉进度与真实勾选状态同步
        self._sync_check_visual(self.isChecked(), allow_anim=not self.signalsBlocked())

    def nextCheckState(self) -> None:
        super().nextCheckState()
        if self.signalsBlocked():
            self._sync_check_visual(self.isChecked(), allow_anim=False)

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        self.update()

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        self.update()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.EnabledChange:
            self._hovered = False
            self.setCursor(Qt.PointingHandCursor if self.isEnabled() else Qt.ArrowCursor)
            self.update()

    def sizeHint(self) -> QSize:
        fm = self.fontMetrics()
        w = 29 + fm.horizontalAdvance(self.text()) + 6
        return QSize(w, max(24, fm.height() + 6))

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        if not painter.isActive():
            return
        try:
            painter.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing, True)
            enabled = self.isEnabled()
            p = theme_manager.palette
            if self._check_anim.state() != QVariantAnimation.Running:
                self._check_progress = 1.0 if self.isChecked() else 0.0
            prog = self._check_progress

            box_sz = 18.0
            y = (self.height() - box_sz) / 2.0
            # 左留 2.5px 避免焦点外框 (adjusted -1.5 + 0.75 半笔宽) 左侧被裁切
            rect = QRectF(2.5, y, box_sz, box_sz)

            painter.save()
            if not enabled:
                painter.setOpacity(0.45)

            # Base unchecked frame
            if prog < 0.99:
                painter.setPen(QPen(QColor(p["switch_off_border"]), 1.2))
                painter.setBrush(QColor(p["btn_hover"] if (self._hovered and enabled) else p["input_bg"]))
                painter.drawRoundedRect(rect, 4.0, 4.0)

            # Animated accent fill + progressive check stroke
            if prog > 0.01:
                fill = QColor(p["accent_hover"] if (self._hovered and enabled) else p["accent"])
                fill.setAlphaF(min(1.0, prog * 1.35))
                painter.setPen(Qt.NoPen)
                painter.setBrush(fill)
                painter.drawRoundedRect(rect, 4.0, 4.0)

                pen_color = QColor(p["accent_fg"])
                pen_color.setAlphaF(min(1.0, prog * 1.2))
                pen = QPen(pen_color, 1.55, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
                painter.setPen(pen)

                p0 = QPointF(rect.left() + 4.3, rect.top() + 9.4)
                p1 = QPointF(rect.left() + 7.8, rect.top() + 12.9)
                p2 = QPointF(rect.left() + 14.3, rect.top() + 5.8)

                path = QPainterPath()
                path.moveTo(p0)
                if prog <= 0.45:
                    t1 = prog / 0.45
                    path.lineTo(p0 + (p1 - p0) * t1)
                else:
                    path.lineTo(p1)
                    t2 = (prog - 0.45) / 0.55
                    path.lineTo(p1 + (p2 - p1) * t2)
                painter.drawPath(path)

            if enabled and self.hasFocus():
                focus_c = QColor(p["accent"])
                focus_c.setAlphaF(0.65)
                painter.setBrush(Qt.NoBrush)
                painter.setPen(QPen(focus_c, 1.5))
                painter.drawRoundedRect(rect.adjusted(-1.5, -1.5, 1.5, 1.5), 5.5, 5.5)
            painter.restore()

            painter.setPen(QColor(p["text"] if enabled else p["text_muted"]))
            text_x = rect.right() + 8.5
            text_rect = QRectF(text_x, 0, max(0.0, self.width() - text_x), self.height())
            painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, self.text())
        finally:
            painter.end()


# ---------------------------------------------------------------------------
# Inputs, ComboBox & WinUI 3 Horizontal-Chevron SpinBoxes
# ---------------------------------------------------------------------------
class LineEdit(QLineEdit):
    """WinUI 3 single-line input with vector clear button and center-out focus underline."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setMinimumHeight(33)
        self._focus_anim = _FocusUnderlineAnimator(self)
        self._clear_enabled = False
        self._btnClear: QToolButton | None = None

    def setClearButtonEnabled(self, enable: bool) -> None:
        """Use a crisp vector trailing clear button instead of Qt's legacy bitmap button."""
        super().setClearButtonEnabled(False)
        self._clear_enabled = bool(enable)
        if self._clear_enabled and self._btnClear is None:
            btn = QToolButton(self)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFocusPolicy(Qt.NoFocus)
            btn.setFixedSize(26, 24)
            btn.setToolTip("清空内容")
            btn.setStyleSheet(
                "QToolButton { border: none; background: transparent; border-radius: 4px; }"
                "QToolButton:hover { background: rgba(128, 128, 128, 0.14); }"
            )
            btn.clicked.connect(self.clear)
            btn.installEventFilter(self)
            self._btnClear = btn
            self.textChanged.connect(self._sync_clear_button)
            theme_manager.themeChanged.connect(self._update_clear_icon)
            self._update_clear_icon()
            self._position_clear_button()
        if not isinstance(self, PasswordLineEdit):
            self.setTextMargins(0, 0, 28 if self._clear_enabled else 0, 0)
        self._sync_clear_button()

    def isClearButtonEnabled(self) -> bool:
        return self._clear_enabled

    def setReadOnly(self, ro: bool) -> None:
        super().setReadOnly(ro)
        self._sync_clear_button()

    @Slot(bool)
    def _update_clear_icon(self, _is_dark: bool | None = None) -> None:
        if self._btnClear is not None:
            self._btnClear.setIcon(
                make_icon(
                    "close",
                    theme_manager.palette["icon_muted"],
                    size=12,
                    dpr=self.devicePixelRatioF(),
                )
            )
            self._btnClear.setIconSize(QSize(12, 12))

    def _sync_clear_button(self, _text: str = "") -> None:
        if self._btnClear is None:
            return
        active = self.hasFocus() or self._btnClear.underMouse()
        show = (
            self._clear_enabled
            and self.isEnabled()
            and not self.isReadOnly()
            and bool(self.text())
            and active
        )
        self._btnClear.setVisible(show)

    def eventFilter(self, obj, event) -> bool:
        if obj is self._btnClear and event.type() in (QEvent.Leave, QEvent.Enter):
            self._sync_clear_button()
        return super().eventFilter(obj, event)

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.EnabledChange:
            self._sync_clear_button()

    def _position_clear_button(self) -> None:
        if self._btnClear is None:
            return
        x = self.width() - self._btnClear.width() - 4
        y = (self.height() - self._btnClear.height()) // 2
        self._btnClear.move(x, y)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._position_clear_button()

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        self._focus_anim.animate_to(True)
        self._sync_clear_button()

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        self._focus_anim.animate_to(False)
        self._sync_clear_button()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        _paint_focus_underline(self, self._focus_anim.progress, radius=5.0)


class PasswordLineEdit(LineEdit):
    """WinUI 3 password input with embedded fine vector eye toggle."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._revealed = False
        self.setEchoMode(QLineEdit.Password)
        self.setTextMargins(0, 0, 30, 0)

        self._btnEye = QToolButton(self)
        self._btnEye.setCursor(Qt.PointingHandCursor)
        self._btnEye.setFocusPolicy(Qt.NoFocus)
        self._btnEye.setFixedSize(26, 24)
        self._btnEye.setStyleSheet(
            "QToolButton { border: none; background: transparent; border-radius: 4px; }"
            "QToolButton:hover { background: rgba(128, 128, 128, 0.12); }"
        )
        self._btnEye.clicked.connect(self._toggle_visibility)
        theme_manager.themeChanged.connect(self._update_eye_icon)
        self._update_eye_icon()

    def setClearButtonEnabled(self, enable: bool) -> None:
        super().setClearButtonEnabled(enable)
        self.setTextMargins(0, 0, 58 if self._clear_enabled else 30, 0)
        self._position_clear_button()

    def _position_clear_button(self) -> None:
        if self._btnClear is None:
            return
        x = self.width() - self._btnEye.width() - self._btnClear.width() - 6
        y = (self.height() - self._btnClear.height()) // 2
        self._btnClear.move(x, y)

    def _toggle_visibility(self) -> None:
        self._revealed = not self._revealed
        self.setEchoMode(QLineEdit.Normal if self._revealed else QLineEdit.Password)
        self._update_eye_icon()

    @Slot(bool)
    def _update_eye_icon(self, _is_dark: bool | None = None) -> None:
        icon_name = "eye_off" if self._revealed else "eye"
        self._btnEye.setIcon(
            make_icon(
                icon_name,
                theme_manager.palette["icon_muted"],
                size=16,
                dpr=self.devicePixelRatioF(),
            )
        )
        self._btnEye.setIconSize(QSize(16, 16))
        self._btnEye.setToolTip("隐藏内容" if self._revealed else "显示明文")

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        x = self.width() - self._btnEye.width() - 4
        y = (self.height() - self._btnEye.height()) // 2
        self._btnEye.move(x, y)
        self._position_clear_button()


class PlainTextEdit(QPlainTextEdit):
    """WinUI 3 multi-line text area with comfortable CJK line height and animated focus bar."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._focus_anim = _FocusUnderlineAnimator(self)
        self._focus_overlay = _FocusBarOverlay(self, self._focus_anim, radius=5.0)
        self._focus_anim._repaint_target = self._focus_overlay
        self._focus_overlay.raise_()
        self._apply_line_height()

    def _apply_line_height(self, pct: float | None = None) -> None:
        """Apply proportional line height without polluting the Ctrl+Z undo stack."""
        if pct is None:
            pct = 112.0 if self.objectName() == "logViewer" else 118.0
        doc = self.document()
        was_mod = doc.isModified()
        was_undo = doc.isUndoRedoEnabled()
        was_blocked = self.blockSignals(True)
        try:
            doc.setUndoRedoEnabled(False)
            cur = QTextCursor(doc)
            cur.select(QTextCursor.SelectionType.Document)
            fmt = QTextBlockFormat()
            fmt.setLineHeight(
                float(pct), QTextBlockFormat.LineHeightTypes.ProportionalHeight.value
            )
            cur.mergeBlockFormat(fmt)
        finally:
            doc.setUndoRedoEnabled(was_undo)
            self.blockSignals(was_blocked)
            doc.setModified(was_mod)

    def setObjectName(self, name: str) -> None:
        super().setObjectName(name)
        if name == "logViewer":
            self._apply_line_height(112.0)

    def setPlainText(self, text: str) -> None:
        super().setPlainText(text)
        self._apply_line_height()

    def clear(self) -> None:
        super().clear()
        self._apply_line_height()

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        if self.objectName() != "logViewer" and not self.isReadOnly():
            self._focus_anim.animate_to(True)

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        if self.objectName() != "logViewer" and not self.isReadOnly():
            self._focus_anim.animate_to(False)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._focus_overlay.setGeometry(0, 0, self.width(), self.height())
        self._focus_overlay.raise_()


class ComboBox(QComboBox):
    """WinUI 3 ComboBox with fine downward chevron and rounded popup surface."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setMinimumHeight(33)
        self.setCursor(Qt.PointingHandCursor)
        self._configure_popup_window()
        theme_manager.themeChanged.connect(self._on_theme_changed)

    def _configure_popup_window(self) -> None:
        popup = self.view().window()
        if popup is not None and popup is not self:
            need_flags = Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint
            cur_flags = popup.windowFlags()
            if (cur_flags & need_flags) != need_flags:
                popup.setWindowFlags(cur_flags | need_flags)
            if not popup.testAttribute(Qt.WA_TranslucentBackground):
                popup.setAttribute(Qt.WA_TranslucentBackground, True)
            if not popup.property("_pureqtPopupStyled"):
                popup.setStyleSheet(
                    "QComboBoxPrivateContainer { background: transparent; border: none; }"
                )
                popup.setProperty("_pureqtPopupStyled", True)

    @Slot(bool)
    def _on_theme_changed(self, _is_dark: bool) -> None:
        self.update()

    def showPopup(self) -> None:
        self._configure_popup_window()
        super().showPopup()

    def wheelEvent(self, event) -> None:
        # Prevent accidental preset changes while scrolling parent ScrollArea
        if not self.hasFocus():
            event.ignore()
            return
        super().wheelEvent(event)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        if not painter.isActive():
            return
        try:
            painter.setRenderHint(QPainter.Antialiasing, True)
            if not self.isEnabled():
                painter.setOpacity(0.42)
            pen = QPen(QColor(theme_manager.palette["icon_muted"]), 1.35, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            painter.setPen(pen)
            cx = self.width() - 15.0
            cy = self.height() / 2.0
            path = QPainterPath()
            path.moveTo(cx - 4.0, cy - 1.8)
            path.lineTo(cx, cy + 2.2)
            path.lineTo(cx + 4.0, cy - 1.8)
            painter.drawPath(path)
        finally:
            painter.end()


class _SpinChevronButton(QToolButton):
    """Inline lightweight ^ or v step button for WinUI 3 side-by-side SpinBox."""

    def __init__(self, direction: str, parent: QWidget | None = None):
        super().__init__(parent)
        self._direction = direction
        self._hovered = False
        self._pressed = False
        self.setFocusPolicy(Qt.NoFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setAutoRepeat(True)
        self.setAutoRepeatDelay(350)
        self.setAutoRepeatInterval(60)
        self.setFixedSize(20, 24)
        theme_manager.themeChanged.connect(self._on_theme_changed)

    @Slot(bool)
    def _on_theme_changed(self, _is_dark: bool) -> None:
        self.update()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self._pressed = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        self._pressed = True
        self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._pressed = False
        self.update()
        super().mouseReleaseEvent(event)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        if not painter.isActive():
            return
        try:
            painter.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing, True)
            p = theme_manager.palette
            enabled = self.isEnabled()

            if enabled:
                if self._pressed:
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(_parse_color(p["title_btn_pressed"]))
                    painter.drawRoundedRect(self.rect(), 4, 4)
                elif self._hovered:
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(_parse_color(p["title_btn_hover"]))
                    painter.drawRoundedRect(self.rect(), 4, 4)
            else:
                painter.setOpacity(0.40)

            pen = QPen(QColor(p["icon_muted"]), 1.35, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            painter.setPen(pen)
            cx = self.width() / 2.0
            cy = self.height() / 2.0
            path = QPainterPath()
            if self._direction == "up":
                path.moveTo(cx - 4.0, cy + 1.8)
                path.lineTo(cx, cy - 2.2)
                path.lineTo(cx + 4.0, cy + 1.8)
            else:
                path.moveTo(cx - 4.0, cy - 1.8)
                path.lineTo(cx, cy + 2.2)
                path.lineTo(cx + 4.0, cy - 1.8)
            painter.drawPath(path)
        finally:
            painter.end()


def _attach_horizontal_spin_buttons(spin: QAbstractSpinBox) -> tuple[_SpinChevronButton, _SpinChevronButton]:
    spin.setButtonSymbols(QAbstractSpinBox.NoButtons)
    btn_up = _SpinChevronButton("up", spin)
    btn_dn = _SpinChevronButton("down", spin)
    btn_up.clicked.connect(spin.stepUp)
    btn_dn.clicked.connect(spin.stepDown)
    return btn_up, btn_dn


def _layout_horizontal_spin_buttons(spin: QAbstractSpinBox, btn_up: QWidget, btn_dn: QWidget) -> None:
    y = (spin.height() - btn_dn.height()) // 2
    dn_x = spin.width() - btn_dn.width() - 3
    up_x = dn_x - btn_up.width() - 1
    btn_up.move(up_x, y)
    btn_dn.move(dn_x, y)


class SpinBox(QSpinBox):
    """WinUI 3 SpinBox with side-by-side ^ v buttons and animated focus underline."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setMinimumHeight(33)
        self._btnUp, self._btnDn = _attach_horizontal_spin_buttons(self)
        self._focus_anim = _FocusUnderlineAnimator(self)
        theme_manager.themeChanged.connect(self._on_theme_changed)

    @Slot(bool)
    def _on_theme_changed(self, _is_dark: bool) -> None:
        self.update()

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        self._focus_anim.animate_to(True)

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        self._focus_anim.animate_to(False)

    def wheelEvent(self, event) -> None:
        if not self.hasFocus():
            event.ignore()
            return
        super().wheelEvent(event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        _layout_horizontal_spin_buttons(self, self._btnUp, self._btnDn)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        _paint_focus_underline(self, self._focus_anim.progress, radius=5.0)


class DoubleSpinBox(QDoubleSpinBox):
    """WinUI 3 DoubleSpinBox with side-by-side ^ v buttons and animated focus underline."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setMinimumHeight(33)
        self._btnUp, self._btnDn = _attach_horizontal_spin_buttons(self)
        self._focus_anim = _FocusUnderlineAnimator(self)
        theme_manager.themeChanged.connect(self._on_theme_changed)

    @Slot(bool)
    def _on_theme_changed(self, _is_dark: bool) -> None:
        self.update()

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        self._focus_anim.animate_to(True)

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        self._focus_anim.animate_to(False)

    def wheelEvent(self, event) -> None:
        if not self.hasFocus():
            event.ignore()
            return
        super().wheelEvent(event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        _layout_horizontal_spin_buttons(self, self._btnUp, self._btnDn)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        _paint_focus_underline(self, self._focus_anim.progress, radius=5.0)


class ListWidget(QListWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setSpacing(2)
        self.setFocusPolicy(Qt.NoFocus)
        fusion = QStyleFactory.create("Fusion")
        if fusion is not None:
            fusion.setParent(self)
            self.setStyle(fusion)

    def mousePressEvent(self, event) -> None:
        if not self.indexAt(event.position().toPoint()).isValid():
            self.clearSelection()
            self.setCurrentIndex(QModelIndex())
        super().mousePressEvent(event)


class _RoundedRowDelegate(QStyledItemDelegate):
    """Paints seamless uniform WinUI 3 hover / selected pill rows without style artifacts."""

    def __init__(self, table: "TableWidget"):
        super().__init__(table)
        self._table = table

    def sizeHint(self, option, index) -> QSize:
        text = str(index.data(Qt.DisplayRole) or "")
        font_data = index.data(Qt.FontRole)
        fm = QFontMetrics(font_data) if isinstance(font_data, QFont) else option.fontMetrics
        natural_w = fm.horizontalAdvance(text) + 28
        col = index.column()
        col_w = self._table.columnWidth(col)
        resize_mode = self._table.horizontalHeader().sectionResizeMode(col)
        if self._table.wordWrap() and col_w > 28 and resize_mode != QHeaderView.ResizeToContents:
            bound = fm.boundingRect(
                0,
                0,
                max(20, col_w - 24),
                10000,
                Qt.AlignLeft | Qt.AlignVCenter | Qt.TextWordWrap | Qt.TextWrapAnywhere,
                text,
            )
            return QSize(col_w, max(36, bound.height() + 14))
        return QSize(natural_w, max(36, fm.height() + 14))

    def paint(self, painter: QPainter, option, index) -> None:
        row = index.row()
        col = index.column()
        col_count = self._table.columnCount()
        is_selected = bool(option.state & QStyle.StateFlag.State_Selected)
        is_hovered = row == self._table._hover_row

        p = theme_manager.palette
        fill_str: str | None = None
        if is_selected:
            fill_str = p["selection_bg"]
        elif is_hovered:
            fill_str = p["table_hover"]

        painter.save()
        try:
            painter.setClipRect(option.rect)

            if fill_str and fill_str != "transparent":
                painter.setRenderHint(QPainter.Antialiasing, True)
                r = QRectF(option.rect)
                y_pad = 2.0
                rad = 5.0
                col0_x = float(self._table.columnViewportPosition(0))
                last_col = max(0, col_count - 1)
                row_right = float(
                    self._table.columnViewportPosition(last_col)
                    + self._table.columnWidth(last_col)
                )
                row_rect = QRectF(
                    col0_x + 2.0,
                    r.top() + y_pad,
                    max(0.0, (row_right - col0_x) - 4.0),
                    max(0.0, r.height() - y_pad * 2.0),
                )
                painter.setPen(Qt.NoPen)
                painter.setBrush(_parse_color(fill_str))
                painter.drawRoundedRect(row_rect, rad, rad)

                if is_selected and col == 0:
                    painter.setBrush(QColor(p["accent"]))
                    bar_h = max(14.0, r.height() - 16.0)
                    bar_y = r.top() + (r.height() - bar_h) / 2.0
                    painter.drawRoundedRect(
                        QRectF(col0_x + 3.0, bar_y, 3.0, bar_h), 1.5, 1.5
                    )

            # Draw text directly (avoids QWindows11Style stray blue focus/current-cell bar)
            text = str(index.data(Qt.DisplayRole) or "")
            if text:
                painter.setRenderHint(QPainter.TextAntialiasing, True)
                font_data = index.data(Qt.FontRole)
                draw_font = font_data if isinstance(font_data, QFont) else option.font
                painter.setFont(draw_font)

                if is_selected:
                    fg_color = QColor(p["selection_text"])
                else:
                    fg_data = index.data(Qt.ForegroundRole)
                    if isinstance(fg_data, QBrush):
                        fg_color = fg_data.color()
                    elif isinstance(fg_data, QColor):
                        fg_color = fg_data
                    else:
                        fg_color = QColor(p["text"])
                painter.setPen(fg_color)

                align_data = index.data(Qt.TextAlignmentRole)
                align = (
                    Qt.AlignmentFlag(align_data)
                    if align_data is not None
                    else (Qt.AlignLeft | Qt.AlignVCenter)
                )
                text_rect = QRectF(option.rect).adjusted(12.0, 5.0, -12.0, -5.0)
                flags = int(align)
                if self._table.wordWrap():
                    flags |= int(Qt.TextWordWrap) | int(Qt.TextWrapAnywhere)
                    draw_text = text
                else:
                    fm = QFontMetrics(draw_font)
                    draw_text = fm.elidedText(
                        text, Qt.TextElideMode.ElideRight, max(10, int(text_rect.width()))
                    )
                painter.drawText(text_rect, flags, draw_text)
        finally:
            painter.restore()


class TableWidget(QTableWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._hover_row = -1
        self.setWordWrap(False)
        self.setAlternatingRowColors(False)
        self.setShowGrid(False)
        self.setFrameShape(QFrame.NoFrame)
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)
        self.horizontalHeader().setHighlightSections(False)
        self.horizontalHeader().setFont(build_ui_font(13, QFont.Weight.Normal))
        self.verticalHeader().setDefaultSectionSize(38)
        self.setFocusPolicy(Qt.NoFocus)
        fusion = QStyleFactory.create("Fusion")
        if fusion is not None:
            fusion.setParent(self)
            self.setStyle(fusion)
        self.setItemDelegate(_RoundedRowDelegate(self))
        theme_manager.themeChanged.connect(self._on_theme_changed)

    @Slot(bool)
    def _on_theme_changed(self, _is_dark: bool) -> None:
        self.viewport().update()

    def _refresh_hover_from_cursor(self) -> None:
        vp = self.viewport()
        pos = vp.mapFromGlobal(QCursor.pos())
        if vp.rect().contains(pos):
            idx = self.indexAt(pos)
            new_row = idx.row() if idx.isValid() else -1
        else:
            new_row = -1
        if new_row != self._hover_row:
            self._hover_row = new_row
            vp.update()

    def mousePressEvent(self, event) -> None:
        if not self.indexAt(event.position().toPoint()).isValid():
            self.clearSelection()
            self.setCurrentIndex(QModelIndex())
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        idx = self.indexAt(event.position().toPoint())
        new_row = idx.row() if idx.isValid() else -1
        if new_row != self._hover_row:
            self._hover_row = new_row
            self.viewport().update()
        super().mouseMoveEvent(event)

    def wheelEvent(self, event) -> None:
        super().wheelEvent(event)
        self._refresh_hover_from_cursor()

    def viewportEvent(self, event) -> bool:
        if event.type() in (QEvent.Leave, QEvent.HoverLeave):
            if self._hover_row != -1:
                self._hover_row = -1
                self.viewport().update()
        return super().viewportEvent(event)

    def leaveEvent(self, event) -> None:
        if self._hover_row != -1:
            self._hover_row = -1
            self.viewport().update()
        super().leaveEvent(event)


class ScrollArea(QScrollArea):
    """Frameless transparent scroll container with WinUI 3 damped smooth wheel scrolling."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setFrameShape(QFrame.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._smooth_target: int | None = None
        self._smooth_anim = QVariantAnimation(self)
        self._smooth_anim.setDuration(220)
        self._smooth_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._smooth_anim.valueChanged.connect(self._on_smooth_scroll)
        self._smooth_anim.finished.connect(self._on_smooth_finished)
        self.verticalScrollBar().sliderPressed.connect(self._stop_smooth_scroll)
        self.verticalScrollBar().actionTriggered.connect(self._on_scrollbar_action)

    def _stop_smooth_scroll(self) -> None:
        self._smooth_anim.stop()
        self._smooth_target = None

    def _on_scrollbar_action(self, _action: int) -> None:
        # 用户点击滚动条轨道、上下箭头或按 PageDown/Home/End 时立即中断平滑滚轮动画
        if self._smooth_anim.state() == QVariantAnimation.Running:
            self._stop_smooth_scroll()

    def hideEvent(self, event) -> None:
        self._stop_smooth_scroll()
        super().hideEvent(event)

    def _on_smooth_scroll(self, val) -> None:
        self.verticalScrollBar().setValue(int(round(float(val))))

    def _on_smooth_finished(self) -> None:
        self._smooth_target = None

    def wheelEvent(self, event) -> None:
        # Preserve native 1:1 trackpad pixel scrolling; smooth-animate discrete mouse wheel
        if not event.pixelDelta().isNull():
            self._smooth_anim.stop()
            self._smooth_target = None
            super().wheelEvent(event)
            return

        dy = event.angleDelta().y()
        vbar = self.verticalScrollBar()
        if dy == 0 or vbar.maximum() <= vbar.minimum():
            super().wheelEvent(event)
            return

        step = -int(round(dy * 0.9))
        base = (
            self._smooth_target
            if (self._smooth_anim.state() == QVariantAnimation.Running and self._smooth_target is not None)
            else vbar.value()
        )
        target = max(vbar.minimum(), min(vbar.maximum(), base + step))
        if target == vbar.value() and self._smooth_anim.state() != QVariantAnimation.Running:
            event.ignore()
            return

        self._smooth_target = target
        self._smooth_anim.stop()
        self._smooth_anim.setStartValue(float(vbar.value()))
        self._smooth_anim.setEndValue(float(target))
        self._smooth_anim.start()
        event.accept()


class AnimatedStackedWidget(QStackedWidget):
    """WinUI 3 Pop-Up Entrance transition stacked widget (smooth slide-up + fade)."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._slide_offset = 54
        self._active_widget: QWidget | None = None
        self._pos_anim: QPropertyAnimation | None = None
        self._opacity_anim: QPropertyAnimation | None = None

    def _finish_active_transition(self) -> None:
        if self._pos_anim is not None:
            try:
                self._pos_anim.finished.disconnect(self._on_transition_done)
            except Exception:
                pass
            self._pos_anim.stop()
            self._pos_anim.deleteLater()
            self._pos_anim = None
        if self._opacity_anim is not None:
            self._opacity_anim.stop()
            self._opacity_anim.deleteLater()
            self._opacity_anim = None
        if self._active_widget is not None:
            try:
                self._active_widget.move(0, 0)
                self._active_widget.setGraphicsEffect(None)
            except RuntimeError:
                pass
            self._active_widget = None

    def resizeEvent(self, event) -> None:
        self._finish_active_transition()
        super().resizeEvent(event)

    def setCurrentWidget(self, widget: QWidget) -> None:
        idx = self.indexOf(widget)
        if idx >= 0:
            self.setCurrentIndex(idx)

    def setCurrentIndex(self, index: int) -> None:
        if index < 0 or index >= self.count():
            return
        if index == self.currentIndex():
            return
        self._finish_active_transition()
        super().setCurrentIndex(index)

        if not self.isVisible() or self.height() <= 0:
            return

        target = self.widget(index)
        if target is None:
            return

        self._active_widget = target
        target.move(0, self._slide_offset)

        effect = QGraphicsOpacityEffect(target)
        effect.setOpacity(0.32)
        target.setGraphicsEffect(effect)

        pos_anim = QPropertyAnimation(target, b"pos", self)
        pos_anim.setDuration(240)
        pos_anim.setStartValue(QPoint(0, self._slide_offset))
        pos_anim.setEndValue(QPoint(0, 0))
        pos_anim.setEasingCurve(QEasingCurve.OutQuart)

        op_anim = QPropertyAnimation(effect, b"opacity", self)
        op_anim.setDuration(190)
        op_anim.setStartValue(0.32)
        op_anim.setEndValue(1.0)
        op_anim.setEasingCurve(QEasingCurve.OutCubic)

        pos_anim.finished.connect(self._on_transition_done)
        self._pos_anim = pos_anim
        self._opacity_anim = op_anim
        pos_anim.start()
        op_anim.start()

    def _on_transition_done(self) -> None:
        if self._pos_anim is not None:
            try:
                self._pos_anim.finished.disconnect(self._on_transition_done)
            except Exception:
                pass
            self._pos_anim.stop()
            self._pos_anim.deleteLater()
            self._pos_anim = None
        if self._opacity_anim is not None:
            self._opacity_anim.stop()
            self._opacity_anim.deleteLater()
            self._opacity_anim = None
        if self._active_widget is not None:
            try:
                self._active_widget.move(0, 0)
                self._active_widget.setGraphicsEffect(None)
            except RuntimeError:
                pass
            self._active_widget = None


class SpinnerWidget(QWidget):
    """Smooth rotating indeterminate progress ring painted with QPainter."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._angle = 0
        self._stroke_width = 2.5
        self.setFixedSize(22, 22)
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

    def setStrokeWidth(self, width: int) -> None:
        self._stroke_width = max(1, float(width))
        self.update()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not self._timer.isActive():
            self._timer.start()

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self._timer.stop()

    def _tick(self) -> None:
        self._angle = (self._angle + 10) % 360
        self.update()

    def paintEvent(self, _event) -> None:
        pad = self._stroke_width / 2.0 + 1.5
        if self.width() <= pad * 2 or self.height() <= pad * 2:
            return
        painter = QPainter(self)
        if not painter.isActive():
            return
        try:
            painter.setRenderHint(QPainter.Antialiasing, True)
            rect = QRectF(pad, pad, self.width() - pad * 2, self.height() - pad * 2)

            track_pen = QPen(
                QColor(255, 255, 255, 28) if theme_manager.is_dark else QColor(0, 0, 0, 20),
                self._stroke_width,
            )
            painter.setPen(track_pen)
            painter.drawEllipse(rect)

            arc_pen = QPen(QColor(theme_manager.palette["accent"]), self._stroke_width)
            arc_pen.setCapStyle(Qt.RoundCap)
            painter.setPen(arc_pen)
            painter.drawArc(rect, -self._angle * 16, -110 * 16)
        finally:
            painter.end()


# ---------------------------------------------------------------------------
# Microsoft Store Style Compact Vertical Navigation Rail (72px)
# ---------------------------------------------------------------------------
class _NavItemButton(QWidget):
    """Compact icon-above-label navigation tile with left accent indicator pill."""

    clicked = Signal()

    def __init__(
        self,
        route_key: str,
        icon_name: str,
        text: str,
        selectable: bool = True,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.route_key = route_key
        self._icon_name = icon_name
        self._text = text
        self._selectable = selectable
        self._active = False
        self._hovered = False
        self._pressed = False
        self.setFixedSize(64, 60)
        self.setCursor(Qt.PointingHandCursor)
        theme_manager.themeChanged.connect(self._on_theme_changed)

    @Slot(bool)
    def _on_theme_changed(self, _is_dark: bool) -> None:
        self.update()

    def setActive(self, active: bool) -> None:
        if self._selectable and self._active != active:
            self._active = active
            self.update()

    def setText(self, text: str) -> None:
        self._text = text
        self.update()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self._pressed = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._pressed = True
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        was_pressed = self._pressed
        self._pressed = False
        self.update()
        if was_pressed and event.button() == Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        if not painter.isActive():
            return
        try:
            painter.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing, True)
            p = theme_manager.palette

            rect = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)
            if self._active:
                painter.setBrush(_parse_color(p["nav_active_bg"]))
                bdr = p["nav_active_border"]
                painter.setPen(Qt.NoPen if bdr == "transparent" else QPen(_parse_color(bdr), 1.0))
                painter.drawRoundedRect(rect, 6.0, 6.0)
                icon_color = p["nav_active_text"]
                text_color = p["nav_active_text"]
            elif self._pressed:
                painter.setPen(Qt.NoPen)
                painter.setBrush(_parse_color(p["title_btn_pressed"]))
                painter.drawRoundedRect(rect, 6.0, 6.0)
                icon_color = p["text_secondary"]
                text_color = p["text_secondary"]
            elif self._hovered:
                painter.setPen(Qt.NoPen)
                painter.setBrush(_parse_color(p["nav_hover"]))
                painter.drawRoundedRect(rect, 6.0, 6.0)
                icon_color = p["text"]
                text_color = p["text"]
            else:
                icon_color = p["icon_muted"]
                text_color = p["text_muted"]

            press_dy = 1 if self._pressed else 0
            pm = make_pixmap(self._icon_name, icon_color, size=20, dpr=self.devicePixelRatioF())
            painter.drawPixmap((self.width() - 20) // 2, 10 + press_dy, pm)

            font = build_ui_font(
                11, QFont.Weight.DemiBold if self._active else QFont.Weight.Normal
            )
            painter.setFont(font)
            painter.setPen(QColor(text_color))
            text_rect = QRectF(2.0, 35.0 + press_dy, self.width() - 4.0, 18.0)
            painter.drawText(text_rect, Qt.AlignHCenter | Qt.AlignVCenter, self._text)
        finally:
            painter.end()


class _NavIndicatorOverlay(QWidget):
    """Floating mouse-transparent layer painting the elastic jelly-stretch WinUI 3 pill."""

    def __init__(self, rail: "SidebarNav"):
        super().__init__(rail)
        self._rail = rail
        self._pill_h = 34.0
        self._anim_progress: float | None = None
        self._start_y: float = 0.0
        self._end_y: float = 0.0
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(210)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_anim_value)
        self._anim.finished.connect(self._on_anim_finished)
        theme_manager.themeChanged.connect(self._on_theme_changed)

    @Slot(bool)
    def _on_theme_changed(self, _is_dark: bool) -> None:
        self.update()

    def _on_anim_value(self, val) -> None:
        self._anim_progress = float(val)
        self.update()

    def _on_anim_finished(self) -> None:
        self._anim_progress = None
        self.update()

    def current_visual_y(self) -> float | None:
        """Return real-time top Y of the pill (mid-flight if animating, else resting target)."""
        if self._anim_progress is not None:
            p = max(0.0, min(1.0, self._anim_progress))
            return self._start_y + (self._end_y - self._start_y) * p
        return self._current_target_y()

    def animate_to(self, start_y: float, end_y: float) -> None:
        self._anim.stop()
        self._start_y = start_y
        self._end_y = end_y
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim_progress = 0.0
        self._anim.start()

    def _current_target_y(self) -> float | None:
        item = self._rail.active_item()
        if item is None or item.height() <= 0:
            return None
        return float(item.y()) + (float(item.height()) - self._pill_h) / 2.0

    def paintEvent(self, _event) -> None:
        if self._anim_progress is not None:
            p = max(0.0, min(1.0, self._anim_progress))
            extra = min(20.0, abs(self._end_y - self._start_y) * 0.28)
            stretch = math.sin(p * math.pi) * extra
            h = self._pill_h + stretch
            cy = (self._start_y + self._pill_h / 2.0) + (self._end_y - self._start_y) * p
            y = cy - h / 2.0
        else:
            y = self._current_target_y()
            if y is None:
                return
            h = self._pill_h

        painter = QPainter(self)
        if not painter.isActive():
            return
        try:
            painter.setRenderHint(QPainter.Antialiasing, True)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(theme_manager.palette["accent"]))
            painter.drawRoundedRect(QRectF(4.0, y, 3.0, h), 1.5, 1.5)
        finally:
            painter.end()


class SidebarNav(QFrame):
    """Compact 72px Microsoft Store style navigation rail with sliding indicator pill."""

    routeSelected = Signal(str)

    def __init__(self, app_icon: QIcon | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("sidebarNav")
        self.setFixedWidth(72)
        self._items: dict[str, _NavItemButton] = {}
        self._current_route: str = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(4, 4, 4, 8)
        root.setSpacing(4)

        self._topBox = QVBoxLayout()
        self._topBox.setContentsMargins(0, 0, 0, 0)
        self._topBox.setSpacing(4)
        self._topBox.setAlignment(Qt.AlignHCenter)
        root.addLayout(self._topBox)

        root.addStretch(1)

        self._bottomBox = QVBoxLayout()
        self._bottomBox.setContentsMargins(0, 0, 0, 0)
        self._bottomBox.setSpacing(4)
        self._bottomBox.setAlignment(Qt.AlignHCenter)
        root.addLayout(self._bottomBox)

        self._indicator = _NavIndicatorOverlay(self)
        self._indicator.raise_()

    def active_item(self) -> _NavItemButton | None:
        return self._items.get(self._current_route)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._indicator.setGeometry(0, 0, 10, self.height())
        self._indicator.raise_()

    def addNavItem(
        self,
        route_key: str,
        icon_name: str,
        text: str,
        bottom: bool = False,
        selectable: bool = True,
        on_click=None,
    ) -> _NavItemButton:
        item = _NavItemButton(route_key, icon_name, text, selectable=selectable, parent=self)
        if on_click is not None:
            item.clicked.connect(on_click)
        if selectable:
            item.clicked.connect(lambda rk=route_key: self._on_item_selected(rk))
        self._items[route_key] = item
        if bottom:
            self._bottomBox.addWidget(item, 0, Qt.AlignHCenter)
        else:
            self._topBox.addWidget(item, 0, Qt.AlignHCenter)
        self._indicator.raise_()
        return item

    def _on_item_selected(self, route_key: str) -> None:
        self.setCurrentRoute(route_key)
        self.routeSelected.emit(route_key)

    def setCurrentRoute(self, route_key: str) -> None:
        old_item = self._items.get(self._current_route)
        new_item = self._items.get(route_key)
        live_y = self._indicator.current_visual_y()
        self._current_route = route_key
        for rk, item in self._items.items():
            item.setActive(rk == route_key)
        if (
            self.isVisible()
            and old_item is not None
            and new_item is not None
            and old_item is not new_item
            and old_item.height() > 0
            and new_item.height() > 0
        ):
            start_y = (
                live_y
                if live_y is not None
                else float(old_item.y()) + (float(old_item.height()) - 34.0) / 2.0
            )
            end_y = float(new_item.y()) + (float(new_item.height()) - 34.0) / 2.0
            self._indicator.animate_to(start_y, end_y)
        else:
            self._indicator.update()
        self._indicator.raise_()


# ---------------------------------------------------------------------------
# Integrated Win11 TitleBar & Native Frameless MainWindow
# ---------------------------------------------------------------------------
class _CaptionButton(QToolButton):
    """Crisp Win11 1px stroke window caption button (minimize / maximize / close)."""

    def __init__(self, kind: str, parent: QWidget | None = None):
        super().__init__(parent)
        self._kind = kind
        self._hovered = False
        self._pressed = False
        self._maximized = False
        self.setFixedSize(46, 32)
        self.setFocusPolicy(Qt.NoFocus)
        theme_manager.themeChanged.connect(self._on_theme_changed)

    @Slot(bool)
    def _on_theme_changed(self, _is_dark: bool) -> None:
        self.update()

    def setMaximized(self, maximized: bool) -> None:
        if self._maximized != maximized:
            self._maximized = maximized
            self.update()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self._pressed = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        self._pressed = True
        self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._pressed = False
        self.update()
        super().mouseReleaseEvent(event)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        if not painter.isActive():
            return
        try:
            p = theme_manager.palette

            fg = QColor(p["text"])
            if self._kind == "close":
                if self._pressed:
                    painter.fillRect(self.rect(), QColor("#B12619"))
                    fg = QColor("#FFFFFF")
                elif self._hovered:
                    painter.fillRect(self.rect(), QColor("#C42B1C"))
                    fg = QColor("#FFFFFF")
            else:
                if self._pressed:
                    painter.fillRect(self.rect(), _parse_color(p["title_btn_pressed"]))
                elif self._hovered:
                    painter.fillRect(self.rect(), _parse_color(p["title_btn_hover"]))

            ix = int(round(self.width() / 2.0))
            iy = int(round(self.height() / 2.0))

            if self._kind == "min":
                painter.setRenderHint(QPainter.Antialiasing, False)
                painter.setPen(QPen(fg, 1.0))
                painter.drawLine(ix - 5, iy, ix + 5, iy)
            elif self._kind == "max":
                painter.setRenderHint(QPainter.Antialiasing, False)
                painter.setPen(QPen(fg, 1.0))
                if self._maximized:
                    painter.drawRect(ix - 5, iy - 3, 7, 7)
                    painter.drawLine(ix - 3, iy - 3, ix - 3, iy - 5)
                    painter.drawLine(ix - 3, iy - 5, ix + 4, iy - 5)
                    painter.drawLine(ix + 4, iy - 5, ix + 4, iy + 2)
                    painter.drawLine(ix + 4, iy + 2, ix + 2, iy + 2)
                else:
                    painter.drawRect(ix - 5, iy - 5, 9, 9)
            elif self._kind == "close":
                cx = float(ix)
                cy = float(iy)
                painter.setRenderHint(QPainter.Antialiasing, True)
                painter.setPen(QPen(fg, 1.15, Qt.SolidLine, Qt.RoundCap))
                painter.drawLine(QPointF(cx - 4.5, cy - 4.5), QPointF(cx + 4.5, cy + 4.5))
                painter.drawLine(QPointF(cx + 4.5, cy - 4.5), QPointF(cx - 4.5, cy + 4.5))
        finally:
            painter.end()


class _IntegratedTitleBar(QWidget):
    """48px integrated Win11 title bar aligned cleanly with the 72px left rail."""

    def __init__(self, title: str, app_icon: QIcon | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.setFixedHeight(48)
        self._app_icon: QIcon | None = app_icon

        lay = QHBoxLayout(self)
        lay.setContentsMargins(18, 0, 0, 0)
        lay.setSpacing(10)

        self._icoLabel = QLabel(self)
        self._icoLabel.setFixedSize(20, 20)
        self._icoLabel.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._refresh_app_icon()
        lay.addWidget(self._icoLabel, 0, Qt.AlignVCenter)

        self._titleLabel = ThemeLabel(title, role="windowTitle", parent=self)
        self._titleLabel.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        lay.addWidget(self._titleLabel, 0, Qt.AlignVCenter)

        lay.addStretch(1)

        btn_box = QHBoxLayout()
        btn_box.setContentsMargins(0, 0, 0, 0)
        btn_box.setSpacing(0)
        self.btnMin = _CaptionButton("min", self)
        self.btnMax = _CaptionButton("max", self)
        self.btnClose = _CaptionButton("close", self)
        btn_box.addWidget(self.btnMin, 0, Qt.AlignTop)
        btn_box.addWidget(self.btnMax, 0, Qt.AlignTop)
        btn_box.addWidget(self.btnClose, 0, Qt.AlignTop)
        lay.addLayout(btn_box)

    def _refresh_app_icon(self) -> None:
        dpr = max(1.0, float(self.devicePixelRatioF() or 1.0))
        if self._app_icon is not None and not self._app_icon.isNull():
            self._icoLabel.setPixmap(self._app_icon.pixmap(QSize(20, 20), dpr))
        else:
            self._icoLabel.setPixmap(make_pixmap("chat", "#07C160", size=18, dpr=dpr))

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._refresh_app_icon()

    def setTitle(self, title: str) -> None:
        self._titleLabel.setText(title)

    def setIcon(self, icon: QIcon) -> None:
        if icon is not None and not icon.isNull():
            self._app_icon = icon
            self._refresh_app_icon()

    def is_in_drag_region(self, local_pt: QPoint) -> bool:
        if not self.rect().contains(local_pt):
            return False
        for btn in (self.btnMin, self.btnMax, self.btnClose):
            if btn.geometry().contains(local_pt):
                return False
        return True

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self.is_in_drag_region(event.position().toPoint()):
            win = self.window()
            if win.isMaximized():
                win.showNormal()
            else:
                win.showMaximized()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


class FramelessMainWindow(QMainWindow):
    """Native Win11 frameless shell with integrated title bar, 72px rail, and rounded surface."""

    _RESIZE_BORDER = 6

    def __init__(self, title: str = "", app_icon: QIcon | None = None):
        super().__init__()
        self._use_win32_frameless = (
            sys.platform == "win32" and QGuiApplication.platformName().lower() == "windows"
        )
        self._is_win10 = (
            self._use_win32_frameless and sys.getwindowsversion().build < 22000
        )
        self._dwm_initialized = False
        self._screen_connected = False

        if self._use_win32_frameless:
            self.setWindowFlags(
                Qt.Window
                | Qt.WindowMinMaxButtonsHint
                | Qt.WindowSystemMenuHint
                | Qt.WindowCloseButtonHint
            )
        self.setWindowTitle(title)
        if app_icon is not None and not app_icon.isNull():
            self.setWindowIcon(app_icon)

        root = QWidget(self)
        root.setObjectName("shellRoot")
        self._shellRoot = root
        self.setCentralWidget(root)
        self._sync_win10_border()

        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.titleBar = _IntegratedTitleBar(title, app_icon=app_icon, parent=root)
        self.titleBar.btnMin.clicked.connect(self.showMinimized)
        self.titleBar.btnMax.clicked.connect(self._toggle_maximize)
        self.titleBar.btnClose.clicked.connect(self.close)
        outer.addWidget(self.titleBar)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        self.sidebar = SidebarNav(app_icon=app_icon, parent=root)
        body.addWidget(self.sidebar)

        self._contentSurface = QFrame(root)
        self._contentSurface.setObjectName("contentSurface")
        surf_lay = QVBoxLayout(self._contentSurface)
        surf_lay.setContentsMargins(0, 0, 0, 0)
        surf_lay.setSpacing(0)

        self.pageStack = AnimatedStackedWidget(self._contentSurface)
        self.pageStack.setObjectName("pageStack")
        surf_lay.addWidget(self.pageStack, 1)

        body.addWidget(self._contentSurface, 1)
        outer.addLayout(body, 1)

    def _toggle_maximize(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def setWindowTitle(self, title: str) -> None:
        super().setWindowTitle(title)
        if hasattr(self, "titleBar"):
            self.titleBar.setTitle(title)

    def setWindowIcon(self, icon: QIcon) -> None:
        super().setWindowIcon(icon)
        if hasattr(self, "titleBar"):
            self.titleBar.setIcon(icon)

    def _init_win32_frame(self) -> None:
        if not self._use_win32_frameless or self._dwm_initialized:
            return
        try:
            hwnd = int(self.winId())
            if not hwnd:
                return
            self._dwm_initialized = True
            # Ensure WS_THICKFRAME | WS_CAPTION | WS_MAXIMIZEBOX | WS_MINIMIZEBOX for native Snap/Shadow
            GWL_STYLE = -16
            style = _u32.GetWindowLongW(hwnd, GWL_STYLE)
            _u32.SetWindowLongW(hwnd, GWL_STYLE, style | 0x00C40000 | 0x00030000)
            margins = _MARGINS(0, 0, 1, 0)
            _dwm.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margins))
            apply_windows_titlebar_theme(self, theme_manager.is_dark)
            # SWP_FRAMECHANGED (0x0020) | SWP_NOMOVE (0x0002) | SWP_NOSIZE (0x0001) | SWP_NOZORDER (0x0004) | SWP_NOACTIVATE (0x0010)
            _u32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0037)
        except Exception:
            pass

    def _sync_win10_border(self) -> None:
        if not self._is_win10 or not hasattr(self, "_shellRoot"):
            return
        need_border = not self.isMaximized()
        if self._shellRoot.property("win10Border") != need_border:
            self._shellRoot.setProperty("win10Border", need_border)
            st = self._shellRoot.style()
            st.unpolish(self._shellRoot)
            st.polish(self._shellRoot)

    def _on_screen_changed(self, _screen=None) -> None:
        if hasattr(self, "titleBar"):
            self.titleBar._refresh_app_icon()
        for btn in self.findChildren(PushButton):
            btn._refresh_icon()
        for le in self.findChildren(LineEdit):
            le._update_clear_icon()
        for ple in self.findChildren(PasswordLineEdit):
            ple._update_eye_icon()
        self.update()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._init_win32_frame()
        self._sync_win10_border()
        apply_windows_titlebar_theme(self, theme_manager.is_dark)
        if not self._screen_connected and self.windowHandle() is not None:
            self._screen_connected = True
            self.windowHandle().screenChanged.connect(self._on_screen_changed)

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.WindowStateChange:
            if hasattr(self, "titleBar"):
                self.titleBar.btnMax.setMaximized(self.isMaximized())
            self._sync_win10_border()

    def nativeEvent(self, eventType, message):
        if not self._use_win32_frameless or eventType != b"windows_generic_MSG":
            return super().nativeEvent(eventType, message)
        try:
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == 0x0083:  # WM_NCCALCSIZE
                if msg.wParam:
                    hwnd = msg.hWnd
                    if _u32.IsZoomed(hwnd):
                        params = _NCCALCSIZE_PARAMS.from_address(msg.lParam)
                        hmon = _u32.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
                        mi = _MONITORINFO()
                        mi.cbSize = ctypes.sizeof(_MONITORINFO)
                        if _u32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                            work = mi.rcWork
                            mon = mi.rcMonitor
                            # Auto-hide taskbar guard: leave 1px bottom edge so taskbar can still unhide
                            if (
                                work.left == mon.left
                                and work.top == mon.top
                                and work.right == mon.right
                                and work.bottom == mon.bottom
                            ):
                                work.bottom -= 1
                            params.rgrc[0] = work
                    return True, 0
                return True, 0

            if msg.message == 0x0084:  # WM_NCHITTEST
                x = ctypes.c_short(msg.lParam & 0xFFFF).value
                y = ctypes.c_short((msg.lParam >> 16) & 0xFFFF).value
                hwnd = msg.hWnd
                rect = wintypes.RECT()
                if _u32.GetWindowRect(hwnd, ctypes.byref(rect)):
                    dpr = self.devicePixelRatioF() or 1.0
                    bw = int(round(self._RESIZE_BORDER * dpr))
                    zoomed = bool(_u32.IsZoomed(hwnd))
                    if not zoomed:
                        left = x < rect.left + bw
                        right = x >= rect.right - bw
                        top = y < rect.top + bw
                        bottom = y >= rect.bottom - bw
                        if top and left:
                            return True, 13  # HTTOPLEFT
                        if top and right:
                            return True, 14  # HTTOPRIGHT
                        if bottom and left:
                            return True, 16  # HTBOTTOMLEFT
                        if bottom and right:
                            return True, 17  # HTBOTTOMRIGHT
                        if left:
                            return True, 10  # HTLEFT
                        if right:
                            return True, 11  # HTRIGHT
                        if top:
                            return True, 12  # HTTOP
                        if bottom:
                            return True, 15  # HTBOTTOM

                    # Convert physical screen coordinates using real client-area origin
                    # (avoids outer-frame offset when maximized)
                    client_origin = wintypes.POINT(0, 0)
                    if _u32.ClientToScreen(hwnd, ctypes.byref(client_origin)):
                        origin_x, origin_y = client_origin.x, client_origin.y
                    else:
                        origin_x, origin_y = rect.left, rect.top
                    lx = math.floor((x - origin_x) / dpr)
                    ly = math.floor((y - origin_y) / dpr)
                    if hasattr(self, "titleBar") and self.titleBar is not None:
                        tb_pt = self.titleBar.mapFrom(self, QPoint(lx, ly))
                        if self.titleBar.is_in_drag_region(tb_pt):
                            return True, 2  # HTCAPTION (native Win11 drag & Snap)
        except Exception:
            pass
        return super().nativeEvent(eventType, message)


# ---------------------------------------------------------------------------
# WinUI 3 InfoBar Toast System
# ---------------------------------------------------------------------------
class _ToastIconBadge(QWidget):
    """18px solid circle badge with theme-adaptive high-contrast symbol matching WinUI 3 InfoBar."""

    def __init__(
        self,
        symbol: str,
        light_color: str,
        dark_color: str,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._symbol = symbol
        self._light_color = light_color
        self._dark_color = dark_color
        self.setFixedSize(18, 18)
        theme_manager.themeChanged.connect(self._on_theme_changed)

    @Slot(bool)
    def _on_theme_changed(self, _is_dark: bool) -> None:
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        if not painter.isActive():
            return
        try:
            painter.setRenderHint(QPainter.Antialiasing, True)
            is_dark = theme_manager.is_dark
            badge_bg = QColor(self._dark_color if is_dark else self._light_color)
            sym_fg = QColor("#1A1A1A" if is_dark else "#FFFFFF")

            painter.setPen(Qt.NoPen)
            painter.setBrush(badge_bg)
            painter.drawEllipse(QRectF(0.5, 0.5, 17.0, 17.0))

            pen = QPen(sym_fg, 1.65, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            painter.setPen(pen)
            if self._symbol == "check":
                path = QPainterPath()
                path.moveTo(5.2, 9.2)
                path.lineTo(7.9, 11.9)
                path.lineTo(13.0, 6.4)
                painter.drawPath(path)
            elif self._symbol == "warning":
                painter.drawLine(QPointF(9.0, 5.2), QPointF(9.0, 9.8))
                painter.setBrush(sym_fg)
                painter.setPen(Qt.NoPen)
                painter.drawEllipse(QPointF(9.0, 12.6), 1.05, 1.05)
            else:
                painter.drawLine(QPointF(9.0, 8.2), QPointF(9.0, 12.8))
                painter.setBrush(sym_fg)
                painter.setPen(Qt.NoPen)
                painter.drawEllipse(QPointF(9.0, 5.6), 1.05, 1.05)
        finally:
            painter.end()


class _ToastCard(QWidget):
    """WinUI 3 InfoBar style floating notification with soft painted shadow & slide/fade animation."""

    closed = Signal(object)

    _SHADOW_PAD = 8

    # (symbol, light_badge, dark_badge, light_bg, dark_bg)
    LEVEL_STYLES = {
        "success": ("check", "#0F7B0F", "#6CCB5F", "#DFF6DD", "#393D1B"),
        "info": ("info", "#07C160", "#31FF93", "#FFFFFF", "#323232"),
        "warning": ("warning", "#9D5D00", "#FCE100", "#FFF4CE", "#433519"),
    }

    def __init__(
        self,
        level: str,
        title: str,
        content: str,
        duration: int = 3000,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._level = level if level in self.LEVEL_STYLES else "info"
        self._dismissing = False
        self._has_entered = False
        self.setMinimumWidth(260 + self._SHADOW_PAD * 2)
        self.setMaximumWidth(460 + self._SHADOW_PAD * 2)

        sym, l_badge, d_badge, _l_bg, _d_bg = self.LEVEL_STYLES[self._level]

        self._opacity = QGraphicsOpacityEffect(self)
        self._opacity.setOpacity(0.0)
        self.setGraphicsEffect(self._opacity)

        self._pos_anim = QPropertyAnimation(self, b"pos", self)
        self._pos_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._op_anim = QPropertyAnimation(self._opacity, b"opacity", self)
        self._op_anim.setEasingCurve(QEasingCurve.OutCubic)

        p = self._SHADOW_PAD
        lay = QHBoxLayout(self)
        lay.setContentsMargins(p + 12, p + 10, p + 8, p + 10)
        lay.setSpacing(10)

        lay.addWidget(_ToastIconBadge(sym, l_badge, d_badge, self), 0, Qt.AlignVCenter)

        txt_col = QVBoxLayout()
        txt_col.setSpacing(1)
        lbl_t = StrongBodyLabel(title, self)
        txt_col.addWidget(lbl_t)
        if content:
            lbl_c = CaptionLabel(content, self)
            lbl_c.setWordWrap(True)
            txt_col.addWidget(lbl_c)
        lay.addLayout(txt_col, 1)

        self._btn_close = QToolButton(self)
        self._btn_close.setCursor(Qt.PointingHandCursor)
        self._btn_close.setFixedSize(24, 24)
        self._btn_close.setStyleSheet(
            "QToolButton { border: none; background: transparent; border-radius: 4px; }"
            "QToolButton:hover { background: rgba(128, 128, 128, 0.14); }"
        )
        self._btn_close.clicked.connect(self.dismiss)
        lay.addWidget(self._btn_close, 0, Qt.AlignTop)

        self._apply_theme_colors()
        theme_manager.themeChanged.connect(self._on_theme_changed)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.dismiss)
        if duration > 0:
            self._timer.start(duration)

    def _apply_theme_colors(self) -> None:
        _, _, _, l_bg, d_bg = self.LEVEL_STYLES[self._level]
        is_dark = theme_manager.is_dark
        self._bg_color = QColor(d_bg if is_dark else l_bg)
        self._border_color = QColor(255, 255, 255, 24) if is_dark else QColor(0, 0, 0, 22)
        self._btn_close.setIcon(make_icon("close", theme_manager.palette["icon_muted"], size=13))

    @Slot(bool)
    def _on_theme_changed(self, _is_dark: bool) -> None:
        self._apply_theme_colors()
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        if not painter.isActive():
            return
        try:
            painter.setRenderHint(QPainter.Antialiasing, True)
            p = self._SHADOW_PAD
            body = QRectF(p, p, self.width() - p * 2, self.height() - p * 2)

            # Soft layered shadow compatible with QGraphicsOpacityEffect
            painter.setPen(Qt.NoPen)
            layers = (
                ((6.0, 3.0, 14), (3.5, 2.0, 20), (1.5, 1.0, 26))
                if theme_manager.is_dark
                else ((6.0, 3.0, 6), (3.5, 2.0, 9), (1.5, 1.0, 12))
            )
            for spread, dy, alpha in layers:
                painter.setBrush(QColor(0, 0, 0, alpha))
                srect = body.adjusted(-spread, -spread + dy, spread, spread + dy)
                painter.drawRoundedRect(srect, 8.0, 8.0)

            painter.setBrush(self._bg_color)
            painter.setPen(QPen(self._border_color, 1.0))
            painter.drawRoundedRect(body.adjusted(0.5, 0.5, -0.5, -0.5), 6.0, 6.0)
        finally:
            painter.end()

    def animate_enter(self, target_pos: QPoint, position: str) -> None:
        self._has_entered = True
        offset = QPoint(0, -18) if position == "top" else QPoint(34, 0)
        start_pos = target_pos + offset
        self.move(start_pos)
        self.show()
        self.raise_()

        self._pos_anim.stop()
        self._pos_anim.setDuration(220)
        self._pos_anim.setStartValue(start_pos)
        self._pos_anim.setEndValue(target_pos)
        self._pos_anim.start()

        self._op_anim.stop()
        self._op_anim.setDuration(200)
        self._op_anim.setStartValue(0.0)
        self._op_anim.setEndValue(1.0)
        self._op_anim.start()

    def snap_to(self, target_pos: QPoint) -> None:
        """Stop any in-flight position animation and move immediately (e.g. on host resize)."""
        if self._dismissing:
            return
        self._pos_anim.stop()
        self.move(target_pos)

    def animate_move_to(self, target_pos: QPoint) -> None:
        if self._dismissing:
            return
        if not self._has_entered:
            self.move(target_pos)
            return
        if self.pos() == target_pos:
            return
        self._pos_anim.stop()
        self._pos_anim.setDuration(180)
        self._pos_anim.setStartValue(self.pos())
        self._pos_anim.setEndValue(target_pos)
        self._pos_anim.start()

    def dismiss(self) -> None:
        if self._dismissing:
            return
        self._dismissing = True
        self._timer.stop()
        self.closed.emit(self)

        if not self.isVisible():
            self.hide()
            self.deleteLater()
            return

        self._pos_anim.stop()
        self._pos_anim.setDuration(160)
        self._pos_anim.setStartValue(self.pos())
        self._pos_anim.setEndValue(self.pos() + QPoint(0, -10))
        self._pos_anim.start()

        self._op_anim.stop()
        self._op_anim.setDuration(160)
        self._op_anim.setStartValue(self._opacity.opacity())
        self._op_anim.setEndValue(0.0)
        self._op_anim.finished.connect(self._on_dismiss_finished)
        self._op_anim.start()

    def _on_dismiss_finished(self) -> None:
        self.hide()
        self.deleteLater()


class ToastManager:
    """Manages stacked non-blocking WinUI 3 InfoBar notifications on any host QWidget."""

    _instances: weakref.WeakKeyDictionary[QWidget, "ToastManager"] = weakref.WeakKeyDictionary()

    def __init__(self, host: QWidget):
        self._host_ref = weakref.ref(host)
        self._cards: list[_ToastCard] = []
        self_ref = weakref.ref(self)

        def _on_host_resize():
            mgr = self_ref()
            if mgr is not None:
                mgr._reposition(animate=False)

        self._filter = _ResizeFilter(_on_host_resize, parent=host)
        host.installEventFilter(self._filter)
        host.destroyed.connect(self._cleanup)

    @property
    def _host(self) -> QWidget | None:
        return self._host_ref() if self._host_ref is not None else None

    @classmethod
    def show(
        cls,
        host: QWidget,
        level: str,
        title: str,
        content: str,
        duration: int = 3000,
        position: str = "top_right",
    ) -> _ToastCard:
        mgr = cls._instances.get(host)
        if mgr is None:
            mgr = cls(host)
            cls._instances[host] = mgr
        return mgr._push(level, title, content, duration, position)

    def _cleanup(self) -> None:
        self._cards.clear()
        host = self._host
        if host is not None:
            ToastManager._instances.pop(host, None)
        self._host_ref = None

    def _push(
        self,
        level: str,
        title: str,
        content: str,
        duration: int,
        position: str,
    ) -> _ToastCard:
        card = _ToastCard(level, title, content, duration=duration, parent=self._host)
        card.setProperty("_toastPos", position)
        card.closed.connect(self._on_card_closed)
        self._cards.append(card)
        targets = self._compute_positions()
        for c, pt in targets:
            if c is card:
                c.animate_enter(pt, position)
            else:
                c.animate_move_to(pt)
        return card

    def _on_card_closed(self, card: _ToastCard) -> None:
        if card in self._cards:
            self._cards.remove(card)
        self._reposition(animate=True)

    def _compute_positions(self) -> list[tuple[_ToastCard, QPoint]]:
        if not self._host:
            return []
        try:
            w = self._host.width()
            has_titlebar = hasattr(self._host, "titleBar")
        except RuntimeError:
            return []
        pad = _ToastCard._SHADOW_PAD
        top_offset = (58 if has_titlebar else 16) - pad
        y_right = top_offset
        y_center = top_offset
        result: list[tuple[_ToastCard, QPoint]] = []
        for card in list(self._cards):
            try:
                card.adjustSize()
                cw = min(max(card.sizeHint().width(), 270 + pad * 2), min(440 + pad * 2, max(270 + pad * 2, w - 24)))
                card.setFixedWidth(cw)
                card.adjustSize()
                ch = card.sizeHint().height()
                pos = card.property("_toastPos") or "top_right"
                if pos == "top":
                    x = max(8, (w - cw) // 2)
                    result.append((card, QPoint(x, y_center)))
                    y_center += ch - pad + 4
                else:
                    x = max(8, w - cw - (18 - pad))
                    result.append((card, QPoint(x, y_right)))
                    y_right += ch - pad + 4
            except RuntimeError:
                pass
        return result

    def _reposition(self, animate: bool = False) -> None:
        for card, pt in self._compute_positions():
            try:
                if animate:
                    card.animate_move_to(pt)
                else:
                    card.snap_to(pt)
            except RuntimeError:
                pass


class _ResizeFilter(QObject):
    """Lightweight event filter invoking a callback on parent resize."""

    def __init__(self, callback, parent: QObject | None = None):
        super().__init__(parent)
        self._cb = callback

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Resize:
            self._cb()
        return False


# ---------------------------------------------------------------------------
# Dialogs
# ---------------------------------------------------------------------------
class ModernDialog(QDialog):
    """Clean WinUI 3 modal dialog base class with validate() lifecycle hook."""

    def __init__(self, title: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(title or "提示")
        self.setModal(True)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(22, 20, 22, 18)
        outer.setSpacing(14)

        self.viewLayout = QVBoxLayout()
        self.viewLayout.setContentsMargins(0, 0, 0, 0)
        self.viewLayout.setSpacing(10)
        outer.addLayout(self.viewLayout, 1)

        div = QFrame(self)
        div.setObjectName("sidebarDivider")
        outer.addWidget(div)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_row.addStretch(1)
        self.cancelButton = PushButton("取消", parent=self)
        self.cancelButton.setAutoDefault(False)
        self.cancelButton.setDefault(False)
        self.yesButton = PrimaryPushButton("确定", parent=self)
        self.yesButton.setDefault(True)
        self.cancelButton.clicked.connect(self.reject)
        self.yesButton.clicked.connect(self._on_yes_clicked)
        btn_row.addWidget(self.cancelButton)
        btn_row.addWidget(self.yesButton)
        outer.addLayout(btn_row)

        theme_manager.register_window(self)
        self._fade_started = False
        self.setWindowOpacity(0.0)
        self._fade_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade_anim.setDuration(150)
        self._fade_anim.setEasingCurve(QEasingCurve.OutCubic)

    def showEvent(self, event) -> None:
        if not self._fade_started:
            self.setWindowOpacity(0.0)
        super().showEvent(event)
        apply_windows_titlebar_theme(self, theme_manager.is_dark)
        if not self._fade_started:
            self._fade_started = True
            self._fade_anim.stop()
            self._fade_anim.setStartValue(0.0)
            self._fade_anim.setEndValue(1.0)
            self._fade_anim.start()

    def validate(self) -> bool:
        return True

    def _on_yes_clicked(self) -> None:
        if self.validate():
            self.accept()


class ConfirmDialog(ModernDialog):
    """Simple themed alert/confirm dialog replacing MessageBox (scrollable on long content)."""

    def __init__(
        self,
        title: str,
        content: str,
        parent: QWidget | None = None,
        ok_text: str | None = None,
        show_cancel: bool = True,
    ):
        super().__init__(title=title, parent=parent)
        self.setMinimumWidth(400)
        lbl_title = SubtitleLabel(title, self)
        lbl_content = BodyLabel(content, self)
        lbl_content.setWordWrap(True)
        self.viewLayout.addWidget(lbl_title)

        # 超长内容（如批量导入报错明细）自动启用受限高度滚动区，左上对齐并预留右侧滚动条间距
        if len(content or "") > 260 or (content or "").count("\n") >= 8:
            lbl_content.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            scroll = ScrollArea(self)
            scroll.setMaximumHeight(360)
            scroll.setMinimumHeight(140)
            holder = QWidget(scroll)
            holder.setObjectName("scrollContent")
            h_lay = QVBoxLayout(holder)
            h_lay.setContentsMargins(0, 0, 12, 0)
            h_lay.setSpacing(0)
            h_lay.addWidget(lbl_content)
            h_lay.addStretch(1)
            scroll.setWidget(holder)
            self.viewLayout.addWidget(scroll)
        else:
            self.viewLayout.addWidget(lbl_content)

        if ok_text:
            self.yesButton.setText(ok_text)
        if not show_cancel:
            self.cancelButton.hide()
