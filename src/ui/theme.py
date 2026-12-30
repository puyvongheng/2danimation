from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSettings, QSize, Qt
from PySide6.QtWidgets import QApplication, QLayout, QPushButton, QSizePolicy, QVBoxLayout, QWidget

# Re-export from components for backward compatibility
from src.ui.components.collapsible import CollapsibleSection  # noqa: F401
from src.ui.components.flow_layout import FlowLayout  # noqa: F401

from pathlib import Path

_CHECK_SVG = (Path(__file__).resolve().parents[2] / "assets" / "icons" / "check_teal.svg").as_posix()

_COMMON_RULES = """
* {
    font-family: "Segoe UI", "Khmer OS System", Arial, sans-serif;
    font-size: 11px;
}
QMainWindow::separator { width: 2px; height: 2px; }
QMainWindow::separator:hover { background-color: #3B82F6; }
QSplitter::handle { background-color: #222733; }
QSplitter::handle:horizontal { width: 2px; }
QSplitter::handle:vertical { height: 2px; }
QSplitter::handle:hover { background-color: #3B82F6; }
QDockWidget::title {
    padding: 5px 10px;
    font-weight: 600;
    font-size: 11px;
}
QTabWidget::pane { border: 1px solid #282E3A; top: -1px; }
QTabBar::tab {
    padding: 5px 12px;
    border-bottom: none;
    border-top-left-radius: 0px;
    border-top-right-radius: 0px;
    margin-right: 1px;
    font-size: 11px;
}
QPushButton { border-radius: 0px; padding: 3px 10px; min-height: 18px; }
QPushButton#PrimaryBtn {
    background-color: #2563EB;
    border: 1px solid #3B82F6;
    color: #FFFFFF;
    font-weight: 600;
}
QPushButton#PrimaryBtn:hover { background-color: #1D4ED8; border-color: #60A5FA; }
QPushButton#DangerBtn {
    background-color: #991B1B;
    border: 1px solid #EF4444;
    color: #FEE2E2;
    font-weight: 600;
}
QPushButton#DangerBtn:hover { background-color: #B91C1C; }
QPushButton#TagPill { border-radius: 0px; padding: 2px 9px; font-size: 10px; font-weight: 600; }
QLabel#StatusTag { border-radius: 0px; padding: 2px 8px; font-size: 10px; font-weight: 600; }
QPushButton#CollapsibleHeader {
    text-align: left;
    font-weight: 600;
    padding: 5px 8px;
    border-radius: 0px;
}
QGroupBox {
    border-radius: 0px;
    margin-top: 10px;
    padding: 10px 6px 6px 6px;
    font-weight: 600;
    font-size: 11px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 8px;
    padding: 0px 4px;
}
QProgressBar { border-radius: 0px; height: 10px; text-align: center; }
QProgressBar::chunk { border-radius: 0px; background-color: #3B82F6; }
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QTextEdit, QPlainTextEdit {
    border-radius: 0px;
    padding: 2px 6px;
}
QSpinBox > QLineEdit, QDoubleSpinBox > QLineEdit {
    border: none;
    border-radius: 0px;
    padding: 0px;
    margin: 0px;
    background: transparent;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 18px;
    border: none;
}
QCheckBox { spacing: 6px; }
QCheckBox::indicator { width: 13px; height: 13px; border-radius: 0px; }
QRadioButton { spacing: 6px; }
QRadioButton::indicator { width: 13px; height: 13px; border-radius: 6px; }
QSlider::groove:horizontal { height: 4px; border-radius: 0px; }
QSlider::sub-page:horizontal { height: 4px; border-radius: 0px; background: #3B82F6; }
QSlider::handle:horizontal { width: 10px; height: 14px; margin: -5px 0px; border-radius: 0px; }
QScrollBar:vertical { width: 9px; margin: 0px; border-radius: 0px; }
QScrollBar::handle:vertical { border-radius: 0px; min-height: 24px; margin: 1px; }
QScrollBar:horizontal { height: 9px; margin: 0px; border-radius: 0px; }
QScrollBar::handle:horizontal { border-radius: 0px; min-width: 24px; margin: 1px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0px; height: 0px; background: transparent; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QMenu { padding: 4px 0px; border-radius: 0px; }
QMenu::item { padding: 5px 24px 5px 24px; }
QMenu::indicator { width: 14px; height: 14px; left: 6px; }
QStatusBar { padding: 1px 4px; font-size: 11px; }
"""

_DARK_STYLESHEET = _COMMON_RULES + f"""
QMainWindow, QDialog, QWidget {{ background-color: #181C24; color: #E2E8F0; }}
QLabel {{ background-color: transparent; }}
QCheckBox, QRadioButton {{ background-color: transparent; }}
QMainWindow::separator {{ background-color: #282E3A; }}
QDockWidget {{ border: 1px solid #282E3A; background-color: #181C24; }}
QDockWidget::title {{
    background-color: #1C2029;
    color: #CBD5E1;
    border-bottom: 1px solid #282E3A;
}}
QTabWidget::pane {{ background-color: #181C24; border: 1px solid #282E3A; }}
QTabBar::tab {{
    background-color: #14171D;
    color: #8B97AB;
    border: 1px solid #282E3A;
    border-bottom: none;
}}
QTabBar::tab:selected {{
    background-color: #1C2029;
    color: #F8FAFC;
    border-bottom: 2px solid #3B82F6;
}}
QTabBar::tab:hover:!selected {{ background-color: #1A1E27; color: #E2E8F0; }}
QGroupBox {{
    background-color: #1B1F28;
    border: 1px solid #282E3A;
    color: #CBD5E1;
}}
QGroupBox::title {{ background-color: #181C24; color: #7DD3FC; }}
QPushButton {{
    background-color: #222733;
    border: 1px solid #303848;
    color: #E2E8F0;
}}
QPushButton:hover {{ background-color: #2A3140; border-color: #475569; color: #FFFFFF; }}
QPushButton:checked {{ background-color: #2563EB; border-color: #60A5FA; color: #FFFFFF; }}
QPushButton:pressed {{ background-color: #1D4ED8; }}
QPushButton:disabled {{ background-color: #191D25; border-color: #252B37; color: #525C6E; }}
QToolButton {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 0px;
    color: #CBD5E1;
}}
QToolButton:hover {{ background-color: #262C3A; border-color: #384152; color: #FFFFFF; }}
QToolButton:checked {{ background-color: #1E3A8A; border-color: #3B82F6; color: #FFFFFF; }}
QPushButton#CollapsibleHeader {{
    background-color: #1C2029;
    border: 1px solid #282E3A;
    color: #CBD5E1;
}}
QPushButton#CollapsibleHeader:hover {{ background-color: #242A36; border-color: #3B82F6; color: #FFFFFF; }}
QPushButton#TagPill {{ background-color: #191D26; border: 1px solid #282E3A; color: #94A3B8; }}
QPushButton#TagPill:hover {{ border-color: #3E485C; color: #E2E8F0; }}
QPushButton#TagPill:checked {{ background-color: #1D4ED8; border-color: #60A5FA; color: #FFFFFF; }}
QLabel#StatusTag {{ background-color: #1E3A8A; color: #BFDBFE; }}
QProgressBar {{ background-color: #11141A; border: 1px solid #282E3A; color: #CBD5E1; }}
QMenuBar {{ background-color: #14171D; color: #CBD5E1; border-bottom: 1px solid #282E3A; padding: 1px 0px; }}
QMenuBar::item {{ padding: 4px 9px; background: transparent; }}
QMenuBar::item:selected, QMenu::item:selected {{ background-color: #2563EB; color: #FFFFFF; border-radius: 0px; }}
QMenu {{ background-color: #1C2029; border: 1px solid #303848; color: #E2E8F0; }}
QMenu::separator {{ height: 1px; background-color: #282E3A; margin: 4px 8px; }}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QTextEdit, QPlainTextEdit, QTableWidget, QToolButton#ComboDropdownBtn {{
    background-color: #11141A;
    border: 1px solid #2A313F;
    color: #E2E8F0;
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus, QTextEdit:focus, QPlainTextEdit:focus {{
    border-color: #3B82F6;
}}
QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover {{ border-color: #3E485C; }}
QComboBox QAbstractItemView {{
    background-color: #191D26;
    border: 1px solid #303848;
    color: #E2E8F0;
    selection-background-color: #2563EB;
    selection-color: #FFFFFF;
    outline: none;
}}
QCheckBox::indicator {{ background-color: #11141A; border: 1px solid #303848; }}
QCheckBox::indicator:hover {{ border-color: #38BDF8; }}
QCheckBox::indicator:checked {{
    background-color: #1D4ED8;
    border: 1px solid #60A5FA;
    image: url("{_CHECK_SVG}");
}}
QRadioButton::indicator {{ background-color: #11141A; border: 1px solid #303848; }}
QRadioButton::indicator:checked {{ background-color: #3B82F6; border: 3px solid #1E3A8A; }}
QSlider::groove:horizontal {{ background: #262C3A; border: 1px solid #1E2430; }}
QSlider::handle:horizontal {{ background: #E2E8F0; border: 1px solid #3B82F6; }}
QSlider::handle:horizontal:hover {{ background: #38BDF8; border-color: #FFFFFF; }}
QToolButton#ComboDropdownBtn {{ border-radius: 0px; padding: 3px 22px 3px 8px; }}
QToolButton#ComboDropdownBtn:hover {{ border-color: #3E485C; }}
QToolButton#ComboDropdownBtn::menu-indicator {{
    subcontrol-origin: padding;
    subcontrol-position: right center;
    right: 6px;
}}
QHeaderView::section {{ background-color: #1C2029; color: #94A3B8; border: 1px solid #282E3A; padding: 3px 6px; }}
QTreeWidget, QListWidget, QTableView {{ background-color: #14171D; border: 1px solid #282E3A; alternate-background-color: #161A22; }}
QTreeWidget::item:hover:!selected, QListWidget::item:hover:!selected {{ background-color: #1F2633; }}
QTreeWidget::item:selected, QTreeWidget::item:selected:active, QTreeWidget::item:selected:!active,
QListWidget::item:selected, QListWidget::item:selected:active, QListWidget::item:selected:!active {{
    background-color: #1D4ED8; color: #FFFFFF;
}}
QScrollBar:vertical {{ background: #14171D; border-left: 1px solid #222733; }}
QScrollBar::handle:vertical {{ background: #2E3646; }}
QScrollBar::handle:vertical:hover {{ background: #3B82F6; }}
QScrollBar:horizontal {{ background: #14171D; border-top: 1px solid #222733; }}
QScrollBar::handle:horizontal {{ background: #2E3646; }}
QScrollBar::handle:horizontal:hover {{ background: #3B82F6; }}
QAbstractScrollArea::corner {{ background: #14171D; }}
QStatusBar {{ background-color: #14171D; border-top: 1px solid #282E3A; color: #94A3B8; }}
QToolTip {{ background-color: #191D26; color: #F1F5F9; border: 1px solid #3B82F6; border-radius: 0px; padding: 4px 8px; font-size: 11px; }}
"""

_LIGHT_STYLESHEET = _COMMON_RULES + f"""
QMainWindow, QDialog, QWidget {{ background-color: #F3F4F6; color: #111827; }}
QMainWindow::separator {{ background-color: #D1D5DB; }}
QDockWidget {{ border: 1px solid #D1D5DB; }}
QDockWidget::title {{ background-color: #E5E7EB; color: #1F2937; border-bottom: 1px solid #D1D5DB; }}
QTabWidget::pane {{ background-color: #FFFFFF; border: 1px solid #D1D5DB; }}
QTabBar::tab {{ background-color: #E5E7EB; color: #4B5563; border: 1px solid #D1D5DB; }}
QTabBar::tab:selected {{ background-color: #FFFFFF; color: #111827; border-bottom: 2px solid #2563EB; }}
QTabBar::tab:hover:!selected {{ background-color: #F9FAFB; color: #111827; }}
QGroupBox {{ background-color: #FFFFFF; border: 1px solid #D1D5DB; color: #1F2937; }}
QGroupBox::title {{ background-color: #F3F4F6; color: #1D4ED8; }}
QPushButton {{ background-color: #FFFFFF; border: 1px solid #D1D5DB; color: #111827; }}
QPushButton:hover {{ background-color: #F9FAFB; border-color: #9CA3AF; }}
QPushButton:checked {{ background-color: #2563EB; border-color: #1D4ED8; color: #FFFFFF; }}
QPushButton:pressed {{ background-color: #1D4ED8; color: #FFFFFF; }}
QPushButton:disabled {{ background-color: #E5E7EB; border-color: #D1D5DB; color: #9CA3AF; }}
QPushButton#CollapsibleHeader {{ background-color: #E5E7EB; border: 1px solid #D1D5DB; color: #1F2937; }}
QPushButton#CollapsibleHeader:hover {{ background-color: #D1D5DB; }}
QPushButton#TagPill {{ background-color: #FFFFFF; border: 1px solid #D1D5DB; color: #4B5563; }}
QPushButton#TagPill:checked {{ background-color: #2563EB; border-color: #1D4ED8; color: #FFFFFF; }}
QLabel#StatusTag {{ background-color: #DBEAFE; color: #1E40AF; }}
QProgressBar {{ background-color: #E5E7EB; border: 1px solid #D1D5DB; }}
QMenuBar {{ background-color: #FFFFFF; border-bottom: 1px solid #D1D5DB; color: #111827; }}
QMenuBar::item:selected, QMenu::item:selected {{ background-color: #2563EB; color: #FFFFFF; border-radius: 0px; }}
QToolTip {{ background-color: #FFFFFF; color: #111827; border: 1px solid #94A3B8; border-radius: 0px; padding: 4px 8px; font-size: 11px; }}
QMenu {{ background-color: #FFFFFF; border: 1px solid #D1D5DB; color: #111827; }}
QMenu::separator {{ height: 1px; background-color: #D1D5DB; margin: 4px 8px; }}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QTextEdit, QPlainTextEdit, QTableWidget, QToolButton#ComboDropdownBtn {{
    background-color: #FFFFFF; border: 1px solid #D1D5DB; color: #111827;
}}
QComboBox QAbstractItemView {{
    background-color: #FFFFFF; border: 1px solid #CBD5E1; color: #111827;
    selection-background-color: #2563EB; selection-color: #FFFFFF;
}}
QCheckBox::indicator {{ background-color: #FFFFFF; border: 1px solid #9CA3AF; }}
QCheckBox::indicator:checked {{ background-color: #2563EB; border-color: #1D4ED8; image: url("{_CHECK_SVG}"); }}
QSlider::groove:horizontal {{ background: #D1D5DB; }}
QSlider::handle:horizontal {{ background: #FFFFFF; border: 1px solid #2563EB; }}
QToolButton#ComboDropdownBtn {{ border-radius: 0px; padding: 3px 22px 3px 8px; }}
QToolButton#ComboDropdownBtn:hover {{ border-color: #9CA3AF; }}
QToolButton#ComboDropdownBtn::menu-indicator {{
    subcontrol-origin: padding;
    subcontrol-position: right center;
    right: 6px;
}}
QHeaderView::section {{ background-color: #E5E7EB; color: #374151; border: 1px solid #D1D5DB; padding: 3px 6px; }}
QTreeWidget, QListWidget, QTableView {{ background-color: #FFFFFF; border: 1px solid #D1D5DB; color: #111827; }}
QTreeWidget::item:selected, QTreeWidget::item:selected:active, QTreeWidget::item:selected:!active,
QListWidget::item:selected, QListWidget::item:selected:active, QListWidget::item:selected:!active {{
    background-color: #BFDBFE; color: #1E3A8A;
}}
QScrollBar:vertical {{ background: #E5E7EB; }}
QScrollBar::handle:vertical {{ background: #9CA3AF; }}
QScrollBar::handle:vertical:hover {{ background: #6B7280; }}
QScrollBar:horizontal {{ background: #E5E7EB; }}
QScrollBar::handle:horizontal {{ background: #9CA3AF; }}
QScrollBar::handle:horizontal:hover {{ background: #6B7280; }}
QStatusBar {{ background-color: #FFFFFF; border-top: 1px solid #D1D5DB; color: #4B5563; }}
"""


_ACTIVE_THEME: str | None = None


def get_saved_theme() -> str:
    val = str(QSettings("2DCartoonStudio", "App").value("ui_theme", "dark")).lower()
    return "light" if val == "light" else "dark"


def is_light_mode() -> bool:
    return (_ACTIVE_THEME or get_saved_theme()) == "light"


_CORNER_FILTER = None


def _install_sharp_win11_corners(app: QApplication) -> None:
    """Disable Windows 11 DWM rounded corners on menus, popups, and windows."""
    import sys
    if sys.platform != "win32":
        return
    global _CORNER_FILTER
    if _CORNER_FILTER is not None:
        return
    import ctypes
    from PySide6.QtCore import QEvent, QObject

    class _CornerFilter(QObject):
        def eventFilter(self, obj, event):
            if event.type() == QEvent.Type.Show and isinstance(obj, QWidget) and obj.isWindow():
                try:
                    hwnd = int(obj.winId())
                    pref = ctypes.c_int(1)  # DWMWCP_DONOTROUND
                    ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(pref), ctypes.sizeof(pref))
                except Exception:
                    pass
            return False

    _CORNER_FILTER = _CornerFilter(app)
    app.installEventFilter(_CORNER_FILTER)


def apply_theme(app: QApplication, mode: str | None = None, *, persist: bool = True) -> str:
    global _ACTIVE_THEME
    theme = (mode or get_saved_theme()).lower()
    if theme not in ("dark", "light"):
        theme = "dark"
    _ACTIVE_THEME = theme
    if persist:
        QSettings("2DCartoonStudio", "App").setValue("ui_theme", theme)
    app.setStyleSheet(_LIGHT_STYLESHEET if theme == "light" else _DARK_STYLESHEET)
    _install_sharp_win11_corners(app)
    try:
        from src.ui.icons import clear_icon_cache
        clear_icon_cache()
    except Exception:
        pass
    from PySide6.QtWidgets import QDialog
    widgets = [
        w for w in app.allWidgets()
        if not (isinstance(w.window(), QDialog) and not w.window().isVisible())
    ]
    for w in widgets:
        if hasattr(w, "apply_theme_styles"):
            try:
                w.apply_theme_styles()
            except Exception:
                pass
    for w in widgets:
        if hasattr(w, "refresh_icons"):
            try:
                w.refresh_icons()
            except Exception:
                pass
    for w in app.topLevelWidgets():
        if w.isVisible():
            w.update()
    return theme


# CollapsibleSection and FlowLayout are now defined in src/ui/components/
# and re-exported at the top of this file for backward compatibility.
