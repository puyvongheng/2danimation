"""Dark Studio DCC live animated asset card with LIVE/ANIMATED badge & Preview trigger."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from src.core.presets.asset_motion_specs import AssetMotionSpec
from src.ui.modern_icons import make_studio_icon
from src.ui.panels.assets.live_asset_canvas import LiveAssetCanvas
from src.ui.theme import is_light_mode


class LiveAssetCard(QFrame):
    """Single card in Library — Live Animated Assets grid."""

    clicked = Signal(str)
    double_clicked = Signal(str)
    preview_requested = Signal(str)

    def __init__(
        self,
        key: str,
        label: str,
        spec: AssetMotionSpec | None,
        fallback_pixmap: QPixmap | None = None,
        *,
        compact: bool = False,
        show_tags: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.key = key
        self.label = label
        self.spec = spec
        self._selected = False
        self._compact = compact
        self._show_tags = show_tags
        self.setObjectName("LiveAssetCard")
        self.setProperty("selected", False)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 8)
        root.setSpacing(6)

        # Animated canvas box with floating top-left LIVE/ANIMATED badge & bottom-right Preview btn
        self._canvas_wrap = QFrame()
        self._canvas_wrap.setObjectName("CardCanvasWrap")
        self._canvas_wrap.setFixedHeight(92 if compact else 128)
        cw_lay = QVBoxLayout(self._canvas_wrap)
        cw_lay.setContentsMargins(0, 0, 0, 0)

        self._canvas = LiveAssetCanvas(
            kind=spec.kind if spec is not None else None,
            fallback_pixmap=fallback_pixmap,
            background="Dark",
            scale_mul=0.88 if compact else 1.0,
            parent=self._canvas_wrap,
        )
        cw_lay.addWidget(self._canvas)

        overlay = QVBoxLayout(self._canvas)
        overlay.setContentsMargins(8, 8, 8, 8)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        if spec is not None:
            badge = QLabel(f"● {spec.badge}")
            badge.setObjectName("LiveBadge" if spec.badge == "LIVE" else "AnimatedBadge")
            top_row.addWidget(badge)
        top_row.addStretch()
        overlay.addLayout(top_row)

        overlay.addStretch()

        bot_row = QHBoxLayout()
        bot_row.setContentsMargins(0, 0, 0, 0)
        bot_row.addStretch()
        self._preview_btn = QPushButton("Preview")
        self._preview_btn.setObjectName("CardPreviewBtn")
        self._preview_btn.setIcon(make_studio_icon("eye", size=12))
        self._preview_btn.setIconSize(QSize(12, 12))
        self._preview_btn.setToolTip("Open Live Preview & Motion Inspector")
        self._preview_btn.clicked.connect(lambda: self.preview_requested.emit(self.key))
        bot_row.addWidget(self._preview_btn)
        overlay.addLayout(bot_row)

        root.addWidget(self._canvas_wrap)

        # Title row
        self._title_lbl = QLabel(label)
        self._title_lbl.setObjectName("CardTitle")
        self._title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._title_lbl.setWordWrap(True)
        self._title_lbl.setMinimumWidth(0)
        self._title_lbl.setMaximumHeight(34)
        self._title_lbl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self._title_lbl.setToolTip(label)
        root.addWidget(self._title_lbl)

        # Optional tag pill row
        self._tag_lbl = QLabel("")
        self._tag_lbl.setObjectName("CardTagPill")
        self._tag_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if spec is not None and spec.tags:
            self._tag_lbl.setText(" · ".join(spec.tags[:3]))
        self._tag_lbl.setVisible(show_tags and bool(self._tag_lbl.text()))
        root.addWidget(self._tag_lbl)

        self.apply_theme_styles()

    def set_phase(self, phase: float) -> None:
        self._canvas.set_phase(phase)

    def set_selected(self, selected: bool) -> None:
        self._selected = bool(selected)
        self.setProperty("selected", self._selected)
        self.apply_theme_styles()

    def apply_theme_styles(self) -> None:
        light = is_light_mode()
        bg = "#FFFFFF" if light else "#141922"
        border = "#2563EB" if self._selected else ("#CBD5E1" if light else "#2A3240")
        bw = "2px" if self._selected else "1px"
        fg = "#0F172A" if light else "#E2E8F0"
        tag_fg = "#475569" if light else "#94A3B8"
        self.setStyleSheet(
            f"#LiveAssetCard {{ background-color: {bg}; border: {bw} solid {border}; border-radius: 6px; }}"
            f"#LiveAssetCard:hover {{ border-color: #3B82F6; }}"
            f"#CardCanvasWrap {{ border: 1px solid {'#CBD5E1' if light else '#222A38'}; border-radius: 5px; background-color: #0F131A; }}"
            f"#CardTitle {{ color: {fg}; font-family: 'Inter', 'Kantumruy Pro', sans-serif; font-size: {'11px' if self._compact else '12px'}; font-weight: 600; background: transparent; }}"
            f"#CardTagPill {{ color: {tag_fg}; font-size: 10px; background: transparent; }}"
            "#LiveBadge { color: #34D399; background-color: rgba(6, 78, 59, 200); border: 1px solid rgba(52, 211, 153, 140); border-radius: 4px; padding: 1px 6px; font-family: 'JetBrains Mono', 'Consolas', monospace; font-size: 9px; font-weight: 700; }"
            "#AnimatedBadge { color: #60A5FA; background-color: rgba(30, 58, 138, 210); border: 1px solid rgba(96, 165, 250, 150); border-radius: 4px; padding: 1px 6px; font-family: 'JetBrains Mono', 'Consolas', monospace; font-size: 9px; font-weight: 700; }"
            "#CardPreviewBtn { background-color: rgba(15, 23, 42, 215); color: #E2E8F0; border: 1px solid #334155; border-radius: 4px; padding: 3px 8px; font-size: 10px; font-weight: 600; }"
            "#CardPreviewBtn:hover { background-color: #2563EB; border-color: #60A5FA; color: #FFFFFF; }"
        )

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.key)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.double_clicked.emit(self.key)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)
