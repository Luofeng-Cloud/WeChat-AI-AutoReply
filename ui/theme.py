"""Original WinUI 3 style Light & Dark theme engine (pure PySide6, GNU AGPL-3.0)."""

from __future__ import annotations

import ctypes
import sys
import weakref
from ctypes import wintypes

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QWidget

# WinUI 3 typography font stacks (Latin/digits in Segoe UI, CJK in full Microsoft YaHei)
UI_FONT_FAMILIES = ["Segoe UI", "Microsoft YaHei", "Segoe UI Emoji", "PingFang SC"]
MONO_FONT_FAMILIES = ["Consolas", "Cascadia Mono", "Microsoft YaHei", "Segoe UI Emoji"]


def build_ui_font(
    pixel_size: int = 14,
    weight: QFont.Weight = QFont.Weight.Normal,
    mono: bool = False,
) -> QFont:
    """Create a crisp WinUI 3 font using native Windows ClearType default hinting."""
    font = QFont()
    font.setFamilies(MONO_FONT_FAMILIES if mono else UI_FONT_FAMILIES)
    font.setPixelSize(pixel_size)
    font.setWeight(weight)
    font.setHintingPreference(QFont.HintingPreference.PreferDefaultHinting)
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    return font


def apply_app_font(app: QApplication | None = None) -> None:
    """Apply the unified WinUI 3 font stack to the active QApplication."""
    target = app or QApplication.instance()
    if target is not None:
        target.setFont(build_ui_font(14, QFont.Weight.Normal))

# Brand accent: WeChat Green (#07C160)
ACCENT_LIGHT = "#07C160"
ACCENT_LIGHT_HOVER = "#06B057"
ACCENT_LIGHT_PRESSED = "#059E4E"
ACCENT_LIGHT_BOTTOM = "#048B44"

ACCENT_DARK = "#31FF93"
ACCENT_DARK_HOVER = "#49FFA0"
ACCENT_DARK_PRESSED = "#24E680"
ACCENT_DARK_BOTTOM = "#1DC46C"
ACCENT_DARK_TEXT = "#31FF93"

LIGHT_PALETTE = {
    "shell_bg": "#F0F4F9",
    "bg": "#F7F9FC",
    "content_border": "rgba(0, 0, 0, 0.06)",
    "card_bg": "#FFFFFF",
    "card_border": "rgba(0, 0, 0, 0.075)",
    "card_border_bottom": "rgba(0, 0, 0, 0.11)",
    "input_bg": "#FFFFFF",
    "input_hover_bg": "#FCFCFC",
    "input_border": "rgba(0, 0, 0, 0.085)",
    "input_bottom_border": "rgba(0, 0, 0, 0.44)",
    "input_disabled_bg": "#F4F4F4",
    "text": "#000000",
    "text_secondary": "#262626",
    "text_muted": "#666666",
    "btn_bg": "#FFFFFF",
    "btn_border": "rgba(0, 0, 0, 0.08)",
    "btn_border_top": "rgba(0, 0, 0, 0.07)",
    "btn_border_bottom": "rgba(0, 0, 0, 0.17)",
    "btn_hover": "#F8F8F8",
    "btn_pressed": "#F0F0F0",
    "nav_hover": "rgba(0, 0, 0, 0.042)",
    "nav_active_bg": "#FFFFFF",
    "nav_active_border": "rgba(0, 0, 0, 0.06)",
    "nav_active_text": ACCENT_LIGHT,
    "table_header_bg": "transparent",
    "table_grid": "rgba(0, 0, 0, 0.065)",
    "table_alt": "rgba(0, 0, 0, 0.028)",
    "table_hover": "rgba(0, 0, 0, 0.048)",
    "selection_bg": "rgba(7, 193, 96, 0.13)",
    "selection_text": "#000000",
    "scroll_handle": "rgba(0, 0, 0, 0.24)",
    "scroll_handle_hover": "rgba(0, 0, 0, 0.44)",
    "divider": "rgba(0, 0, 0, 0.075)",
    "toast_bg": "#FFFFFF",
    "toast_border": "rgba(0, 0, 0, 0.09)",
    "log_bg": "#18181B",
    "log_fg": "#E4E4E7",
    "log_border": "rgba(0, 0, 0, 0.12)",
    "accent": ACCENT_LIGHT,
    "accent_hover": ACCENT_LIGHT_HOVER,
    "accent_pressed": ACCENT_LIGHT_PRESSED,
    "accent_bottom": ACCENT_LIGHT_BOTTOM,
    "accent_fg": "#FFFFFF",
    "icon": "#1A1A1A",
    "icon_muted": "#555555",
    "switch_off_border": "#848484",
    "switch_off_knob": "#5A5A5A",
    "title_btn_hover": "rgba(0, 0, 0, 0.06)",
    "title_btn_pressed": "rgba(0, 0, 0, 0.10)",
    "window_border": "#D4D4D4",
}

DARK_PALETTE = {
    "shell_bg": "#202020",
    "bg": "#272727",
    "content_border": "rgba(255, 255, 255, 0.055)",
    "card_bg": "#323232",
    "card_border": "rgba(255, 255, 255, 0.07)",
    "card_border_bottom": "rgba(0, 0, 0, 0.24)",
    "input_bg": "#3E3E3E",
    "input_hover_bg": "#454545",
    "input_border": "rgba(255, 255, 255, 0.09)",
    "input_bottom_border": "rgba(255, 255, 255, 0.54)",
    "input_disabled_bg": "#323232",
    "text": "#FFFFFF",
    "text_secondary": "#CCCCCC",
    "text_muted": "#A0A0A0",
    "btn_bg": "#3E3E3E",
    "btn_border": "rgba(255, 255, 255, 0.07)",
    "btn_border_top": "rgba(255, 255, 255, 0.11)",
    "btn_border_bottom": "rgba(255, 255, 255, 0.05)",
    "btn_hover": "#464646",
    "btn_pressed": "#343434",
    "nav_hover": "rgba(255, 255, 255, 0.055)",
    "nav_active_bg": "rgba(255, 255, 255, 0.075)",
    "nav_active_border": "transparent",
    "nav_active_text": ACCENT_DARK_TEXT,
    "table_header_bg": "transparent",
    "table_grid": "rgba(255, 255, 255, 0.065)",
    "table_alt": "rgba(255, 255, 255, 0.032)",
    "table_hover": "rgba(255, 255, 255, 0.062)",
    "selection_bg": "rgba(47, 230, 132, 0.18)",
    "selection_text": "#FFFFFF",
    "scroll_handle": "rgba(255, 255, 255, 0.26)",
    "scroll_handle_hover": "rgba(255, 255, 255, 0.48)",
    "divider": "rgba(255, 255, 255, 0.08)",
    "toast_bg": "#323232",
    "toast_border": "rgba(255, 255, 255, 0.10)",
    "log_bg": "#18181B",
    "log_fg": "#E4E4E7",
    "log_border": "rgba(255, 255, 255, 0.08)",
    "accent": ACCENT_DARK,
    "accent_hover": ACCENT_DARK_HOVER,
    "accent_pressed": ACCENT_DARK_PRESSED,
    "accent_bottom": ACCENT_DARK_BOTTOM,
    "accent_fg": "#000000",
    "icon": "#FFFFFF",
    "icon_muted": "#CCCCCC",
    "switch_off_border": "#A2A2A2",
    "switch_off_knob": "#D2D2D2",
    "title_btn_hover": "rgba(255, 255, 255, 0.07)",
    "title_btn_pressed": "rgba(255, 255, 255, 0.11)",
    "window_border": "#3A3A3A",
}


def detect_system_dark_mode() -> bool:
    """Detect Windows system app theme preference (Light/Dark)."""
    if sys.platform != "win32":
        return False
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        ) as key:
            val, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return int(val) == 0
    except Exception:
        return False


def apply_windows_titlebar_theme(widget: QWidget, dark: bool) -> None:
    """Synchronize Win10/11 DWM dark mode and Win11 native rounded corners."""
    if sys.platform != "win32":
        return
    try:
        hwnd = int(widget.winId())
        if not hwnd:
            return
        dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)
        dwmapi.DwmSetWindowAttribute.argtypes = [
            wintypes.HWND,
            wintypes.DWORD,
            ctypes.c_void_p,
            wintypes.DWORD,
        ]
        dwmapi.DwmSetWindowAttribute.restype = ctypes.c_long

        flag = ctypes.c_int(1 if dark else 0)
        hr = dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(flag), 4)
        if hr != 0:
            dwmapi.DwmSetWindowAttribute(hwnd, 19, ctypes.byref(flag), 4)

        # Windows 11 native rounded window corners (DWMWA_WINDOW_CORNER_PREFERENCE = 33, DWMWCP_ROUND = 2)
        if sys.getwindowsversion().build >= 22000:
            pref = ctypes.c_int(2)
            dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(pref), 4)
    except Exception:
        pass


def build_stylesheet(dark: bool) -> str:
    """Generate complete WinUI 3 style QSS stylesheet for the active theme."""
    p = DARK_PALETTE if dark else LIGHT_PALETTE
    return f"""
QWidget {{
    color: {p['text']};
}}

QMainWindow, QDialog {{
    background-color: {p['shell_bg']};
}}

QWidget#shellRoot {{
    background-color: {p['shell_bg']};
}}
QWidget#shellRoot[win10Border="true"] {{
    border: 1px solid {p['window_border']};
}}

QFrame#contentSurface {{
    background-color: {p['bg']};
    border-top: 1px solid {p['content_border']};
    border-left: 1px solid {p['content_border']};
    border-top-left-radius: 10px;
}}

QStackedWidget#pageStack, QWidget#scrollContent, QWidget#homePage {{
    background: transparent;
}}

QScrollArea {{
    background: transparent;
    border: none;
}}

QFrame#sidebarNav {{
    background: transparent;
    border: none;
}}

QFrame#sidebarDivider {{
    background-color: {p['divider']};
    max-height: 1px;
    min-height: 1px;
    border: none;
}}

QFrame#cardWidget {{
    background-color: {p['card_bg']};
    border: 1px solid {p['card_border']};
    border-bottom: 1px solid {p['card_border_bottom']};
    border-radius: 8px;
}}

QLabel {{
    background: transparent;
}}
QLabel:disabled {{
    color: {p['text_muted']};
}}

QLabel[role="subtitle"] {{
    color: {p['text']};
}}

QLabel[role="strong"] {{
    color: {p['text']};
}}

QLabel[role="body"] {{
    color: {p['text']};
}}

QLabel[role="caption"] {{
    color: {p['text']};
}}

QLabel[role="windowTitle"] {{
    color: {p['text']};
}}

/* WinUI 3 Buttons: crisp 5px radius + top highlight + subtle elevation */
QPushButton[btnVariant="secondary"] {{
    background-color: {p['btn_bg']};
    color: {p['text']};
    border: 1px solid {p['btn_border']};
    border-top: 1px solid {p['btn_border_top']};
    border-bottom: 1px solid {p['btn_border_bottom']};
    border-radius: 5px;
    padding: 4px 13px;
    min-height: 22px;
}}
QPushButton[btnVariant="secondary"]:hover {{
    background-color: {p['btn_hover']};
}}
QPushButton[btnVariant="secondary"]:pressed {{
    background-color: {p['btn_pressed']};
    border-top: 1px solid {p['btn_border']};
    border-bottom: 1px solid {p['btn_border']};
    color: {p['text_secondary']};
}}
QPushButton[btnVariant="secondary"]:disabled {{
    background-color: {p['input_disabled_bg']};
    color: {p['text_muted']};
    border-color: {p['card_border']};
}}

QPushButton[btnVariant="primary"] {{
    background-color: {p['accent']};
    color: {p['accent_fg']};
    border: 1px solid {p['accent']};
    border-bottom: 1px solid {p['accent_bottom']};
    border-radius: 5px;
    padding: 4px 14px;
    min-height: 22px;
}}
QPushButton[btnVariant="primary"]:hover {{
    background-color: {p['accent_hover']};
    border-color: {p['accent_hover']};
    border-bottom: 1px solid {p['accent_bottom']};
}}
QPushButton[btnVariant="primary"]:pressed {{
    background-color: {p['accent_pressed']};
    border-color: {p['accent_pressed']};
}}
QPushButton[btnVariant="primary"]:disabled {{
    background-color: {p['input_disabled_bg']};
    color: {p['text_muted']};
    border-color: {p['card_border']};
}}

/* WinUI 3 Inputs: 5px radius + subtle top/side edges + darker baseline (focus underline painted in widget) */
QLineEdit, QPlainTextEdit {{
    background-color: {p['input_bg']};
    color: {p['text']};
    border: 1px solid {p['input_border']};
    border-bottom: 1px solid {p['input_bottom_border']};
    border-radius: 5px;
    padding: 5px 10px;
    selection-background-color: {p['accent']};
    selection-color: {p['accent_fg']};
}}
QPlainTextEdit {{
    padding: 6px 10px;
}}
QLineEdit:hover, QPlainTextEdit:hover {{
    background-color: {p['input_hover_bg']};
}}
QLineEdit:focus, QPlainTextEdit:focus {{
    background-color: {p['input_bg']};
    border: 1px solid {p['input_border']};
    border-bottom: 1px solid {p['input_border']};
}}
QLineEdit:read-only {{
    background-color: {p['input_disabled_bg']};
    color: {p['text_secondary']};
}}
QLineEdit:disabled, QPlainTextEdit:disabled {{
    background-color: {p['input_disabled_bg']};
    color: {p['text_muted']};
    border: 1px solid {p['card_border']};
}}
QPlainTextEdit#logViewer {{
    background-color: {p['log_bg']};
    color: {p['log_fg']};
    border: 1px solid {p['log_border']};
    border-radius: 8px;
    padding: 8px 10px;
    selection-background-color: {p['accent']};
    selection-color: {p['accent_fg']};
}}

/* ComboBox */
QComboBox {{
    background-color: {p['btn_bg']};
    color: {p['text']};
    border: 1px solid {p['btn_border']};
    border-bottom: 1px solid {p['btn_border_bottom']};
    border-radius: 5px;
    padding: 5px 28px 5px 10px;
    min-height: 22px;
}}
QComboBox:hover {{
    background-color: {p['btn_hover']};
}}
QComboBox:focus {{
    border: 1px solid {p['btn_border']};
    border-bottom: 1px solid {p['accent']};
}}
QComboBox:disabled {{
    background-color: {p['input_disabled_bg']};
    color: {p['text_muted']};
    border: 1px solid {p['card_border']};
}}
QComboBox::drop-down {{
    border: none;
    width: 24px;
    background: transparent;
}}
QComboBox::down-arrow {{
    image: none;
    width: 0px;
    height: 0px;
}}
QComboBox QAbstractItemView {{
    background-color: {p['card_bg']};
    color: {p['text']};
    border: 1px solid {p['card_border_bottom']};
    border-radius: 7px;
    padding: 4px;
    outline: none;
    selection-background-color: {p['selection_bg']};
    selection-color: {p['selection_text']};
}}
QComboBox QAbstractItemView::item {{
    min-height: 28px;
    padding: 4px 10px;
    border-radius: 4px;
}}

/* SpinBox & DoubleSpinBox (side-by-side ^ v buttons painted & hosted inside widget) */
QSpinBox, QDoubleSpinBox {{
    background-color: {p['input_bg']};
    color: {p['text']};
    border: 1px solid {p['input_border']};
    border-bottom: 1px solid {p['input_bottom_border']};
    border-radius: 5px;
    padding: 4px 44px 4px 8px;
    min-height: 24px;
    selection-background-color: {p['accent']};
    selection-color: {p['accent_fg']};
}}
QSpinBox:hover, QDoubleSpinBox:hover {{
    background-color: {p['input_hover_bg']};
}}
QSpinBox:focus, QDoubleSpinBox:focus {{
    background-color: {p['input_bg']};
    border: 1px solid {p['input_border']};
    border-bottom: 1px solid {p['input_border']};
}}
QSpinBox:disabled, QDoubleSpinBox:disabled {{
    background-color: {p['input_disabled_bg']};
    color: {p['text_muted']};
    border: 1px solid {p['card_border']};
}}

/* ListWidget: frameless transparent integration inside cards */
QListWidget {{
    background: transparent;
    color: {p['text']};
    border: none;
    padding: 2px 0px;
    outline: none;
}}
QListWidget::item {{
    padding: 8px 12px;
    border-radius: 5px;
    margin: 1px 0px;
}}
QListWidget::item:hover {{
    background-color: {p['nav_hover']};
}}
QListWidget::item:selected {{
    background-color: {p['selection_bg']};
    color: {p['selection_text']};
}}

/* TableWidget: frameless clean WinUI 3 table with rounded alternating pill rows (painted by delegate) */
QTableWidget {{
    background: transparent;
    alternate-background-color: transparent;
    color: {p['text']};
    border: none;
    gridline-color: transparent;
    outline: none;
    selection-background-color: transparent;
    selection-color: {p['selection_text']};
}}
QTableWidget::item {{
    padding: 6px 12px;
    border: none;
    background: transparent;
}}
QTableWidget::item:hover {{
    background: transparent;
}}
QTableWidget::item:selected {{
    background: transparent;
    color: {p['selection_text']};
}}
QHeaderView {{
    background: transparent;
}}
QHeaderView::section {{
    background: transparent;
    color: {p['text_muted']};
    padding: 6px 12px;
    border: none;
    border-bottom: 1px solid {p['divider']};
}}
QTableCornerButton::section {{
    background: transparent;
    border: none;
}}

/* Thin unobtrusive scrollbars */
QScrollBar:vertical {{
    background: transparent;
    width: 7px;
    margin: 4px 1px 4px 1px;
}}
QScrollBar::handle:vertical {{
    background: {p['scroll_handle']};
    min-height: 28px;
    border-radius: 3px;
}}
QScrollBar::handle:vertical:hover {{
    background: {p['scroll_handle_hover']};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: none;
    height: 0px;
}}

QScrollBar:horizontal {{
    background: transparent;
    height: 7px;
    margin: 1px 4px 1px 4px;
}}
QScrollBar::handle:horizontal {{
    background: {p['scroll_handle']};
    min-width: 28px;
    border-radius: 3px;
}}
QScrollBar::handle:horizontal:hover {{
    background: {p['scroll_handle_hover']};
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    background: none;
    width: 0px;
}}

/* Toast InfoBar card */
QFrame#toastCard {{
    background-color: {p['toast_bg']};
    border: 1px solid {p['toast_border']};
    border-radius: 6px;
}}

QToolTip {{
    background-color: {p['card_bg']};
    color: {p['text']};
    border: 1px solid {p['card_border_bottom']};
    border-radius: 5px;
    padding: 4px 8px;
}}
"""


class ThemeManager(QObject):
    """Global Light/Dark theme controller emitting reactive updates."""

    themeChanged = Signal(bool)

    def __init__(self):
        super().__init__()
        self._is_dark = False
        self._tracked_windows: weakref.WeakSet[QWidget] = weakref.WeakSet()

    @property
    def is_dark(self) -> bool:
        return self._is_dark

    @property
    def palette(self) -> dict[str, str]:
        return DARK_PALETTE if self._is_dark else LIGHT_PALETTE

    def register_window(self, win: QWidget) -> None:
        """Track a top-level window weakly so its Win32 DWM attributes follow theme changes."""
        self._tracked_windows.add(win)
        apply_windows_titlebar_theme(win, self._is_dark)

    def set_dark(self, dark: bool) -> None:
        self._is_dark = bool(dark)
        app = QApplication.instance()
        if app is not None:
            apply_app_font(app)
            app.setStyleSheet(build_stylesheet(self._is_dark))
        for win in list(self._tracked_windows):
            try:
                apply_windows_titlebar_theme(win, self._is_dark)
                win.update()
            except Exception:
                pass
        self.themeChanged.emit(self._is_dark)

    def init_auto_theme(self) -> bool:
        dark = detect_system_dark_mode()
        self.set_dark(dark)
        return dark

    def toggle(self) -> bool:
        self.set_dark(not self._is_dark)
        return self._is_dark


theme_manager = ThemeManager()
