from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QColorDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.core.presets.design_library import (
    COLOR_THEMES,
    DESIGN_PRESET_CATALOG,
    VECTOR_ICON_CATALOG,
)
from src.state.studio_state import StudioState
from src.ui.modern_icons import make_studio_icon


class DesignPresetsPanel(QWidget):
    """Dockable Pro Motion Design studio: Motion UI Presets, Vector Icons, and Color Themes."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._icon_color = "#38BDF8"
        self._build_ui()
        self.apply_theme_styles()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        hdr = QLabel("Motion Design & Pro Kits")
        hdr.setObjectName("DesignHdr")
        root.addWidget(hdr)

        tabs = QTabWidget()
        tabs.addTab(self._build_presets_tab(), make_studio_icon("fx_sparkles", size=14), "Motion UI")
        tabs.addTab(self._build_icons_tab(), make_studio_icon("star", size=14), "Icons (16)")
        tabs.addTab(self._build_themes_tab(), make_studio_icon("color_tag", size=14), "Themes")
        root.addWidget(tabs, 1)

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode

        light = is_light_mode()
        accent = "#2563EB" if light else "#38BDF8"
        fg = "#0F172A" if light else "#E2E8F0"
        muted = "#475569" if light else "#94A3B8"
        bdr = "#CBD5E1" if light else "#334155"
        card_bg = "#FFFFFF" if light else "#181C24"
        btn_bg = "#EFF6FF" if light else "#1E3A5F"
        btn_fg = "#1D4ED8" if light else "#E0F2FE"
        btn_bdr = "#2563EB" if light else "#38BDF8"
        btn_hov = "#DBEAFE" if light else "#0284C7"
        btn_hov_fg = "#1E3A8A" if light else "#FFFFFF"
        sec_bg = "#F1F5F9" if light else "#121721"
        sec_hov = "#E2E8F0" if light else "#1E293B"
        self.setStyleSheet(
            f"QLabel#DesignHdr {{ font-weight: 700; font-size: 12px; color: {accent}; padding: 2px 0; }}"
            f"QLabel#DesignHint {{ color: {muted}; font-size: 10px; background: transparent; }}"
            f"QGroupBox#DesignCard {{ font-weight: 700; font-size: 11px; color: {fg}; background: {card_bg}; "
            f"border: 1px solid {bdr}; border-radius: 0px; margin-top: 8px; padding-top: 8px; }}"
            f"QGroupBox#DesignCard::title {{ subcontrol-origin: margin; left: 8px; padding: 0 4px; color: {fg}; }}"
            f"QPushButton#DesignPrimaryBtn {{ background: {btn_bg}; color: {btn_fg}; border: 1px solid {btn_bdr}; "
            f"border-radius: 0px; font-weight: 600; font-size: 11px; padding: 2px 6px; }}"
            f"QPushButton#DesignPrimaryBtn:hover {{ background: {btn_hov}; color: {btn_hov_fg}; }}"
            f"QPushButton#DesignSecondaryBtn {{ background: {sec_bg}; color: {fg}; border: 1px solid {bdr}; "
            f"border-radius: 0px; font-size: 11px; padding: 2px 4px; }}"
            f"QPushButton#DesignSecondaryBtn:hover {{ border-color: {accent}; background: {sec_hov}; }}"
        )

    def _build_presets_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(6)

        hint = QLabel("One-click animated UI templates inserted at current frame:")
        hint.setObjectName("DesignHint")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        for pid, title, desc in DESIGN_PRESET_CATALOG:
            card = QGroupBox(title)
            card.setObjectName("DesignCard")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(8, 6, 8, 8)
            cl.setSpacing(4)
            dl = QLabel(desc)
            dl.setObjectName("DesignHint")
            dl.setWordWrap(True)
            cl.addWidget(dl)
            btn = QPushButton("Insert at Current Frame")
            btn.setIcon(make_studio_icon("plus", size=13))
            btn.setIconSize(QSize(13, 13))
            btn.setObjectName("DesignPrimaryBtn")
            btn.setFixedHeight(24)
            btn.clicked.connect(lambda _c=False, p=pid: self._state.insert_design_preset(p))
            cl.addWidget(btn)
            lay.addWidget(card)

        lay.addStretch(1)
        scroll.setWidget(inner)
        return scroll

    def _build_icons_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        outer = QVBoxLayout(inner)
        outer.setContentsMargins(4, 4, 4, 4)
        outer.setSpacing(8)

        row = QHBoxLayout()
        row.addWidget(QLabel("Icon Color:"))
        self._col_btn = QPushButton(self._icon_color)
        self._col_btn.setFixedHeight(24)
        self._update_color_btn()
        self._col_btn.clicked.connect(self._pick_icon_color)
        row.addWidget(self._col_btn, 1)
        outer.addLayout(row)

        grid = QGridLayout()
        grid.setSpacing(5)
        for idx, (iid, label) in enumerate(VECTOR_ICON_CATALOG):
            btn = QPushButton(label)
            btn.setObjectName("DesignSecondaryBtn")
            btn.setFixedHeight(30)
            btn.setToolTip(f"Insert vector icon '{label}' centered on stage")
            btn.clicked.connect(
                lambda _c=False, ic=iid: self._state.insert_vector_icon(ic, color=self._icon_color)
            )
            grid.addWidget(btn, idx // 2, idx % 2)
        outer.addLayout(grid)
        outer.addStretch(1)
        scroll.setWidget(inner)
        return scroll

    def _build_themes_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(8)

        hint = QLabel("Apply harmonized stage background & active tool colors:")
        hint.setObjectName("DesignHint")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        for tid, pal in COLOR_THEMES.items():
            box = QGroupBox(pal["name"])
            box.setObjectName("DesignCard")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(8, 6, 8, 8)
            bl.setSpacing(6)

            sw_row = QHBoxLayout()
            sw_row.setSpacing(4)
            for key in ("bg", "card_bg", "accent", "accent2", "text", "muted"):
                sw = QLabel()
                sw.setFixedSize(22, 16)
                sw.setToolTip(f"{key}: {pal[key]}")
                sw.setStyleSheet(
                    f"background: {pal[key]}; border: 1px solid #475569; border-radius: 0px;"
                )
                sw_row.addWidget(sw)
            sw_row.addStretch(1)
            bl.addLayout(sw_row)

            btn = QPushButton("Apply Theme to Stage")
            btn.setIcon(make_studio_icon("check", size=13))
            btn.setIconSize(QSize(13, 13))
            btn.setObjectName("DesignSecondaryBtn")
            btn.setFixedHeight(24)
            btn.clicked.connect(lambda _c=False, t=tid: self._state.apply_color_theme(t))
            bl.addWidget(btn)
            lay.addWidget(box)

        lay.addStretch(1)
        scroll.setWidget(inner)
        return scroll

    def _update_color_btn(self) -> None:
        self._col_btn.setText(self._icon_color)
        self._col_btn.setStyleSheet(
            f"background: {self._icon_color}; color: #0F172A; font-weight: bold; "
            "border: 1px solid #475569; border-radius: 0px;"
        )

    def _pick_icon_color(self) -> None:
        from PySide6.QtGui import QColor

        c = QColorDialog.getColor(QColor(self._icon_color), self, "Select Icon Color")
        if c.isValid():
            self._icon_color = c.name()
            self._update_color_btn()
