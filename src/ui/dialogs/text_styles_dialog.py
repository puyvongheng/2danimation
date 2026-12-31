"""Unified Styles & Motion Studio — 18 Video Text Styles & 100 Studio Motions.

One cohesive sharp-0px Studio panel combining:
  - Tab 0: Text Styles (18)      — Video Text Style cards (3D Gold, Neon, CapCut Box, Comic, Glass...)
  - Tab 1: 100 Motions (1–100)   — All 10 categories (Entrances, Exits, Camera, Text, Cartoon Physics,
                                   Particles/Energy, Weather/Nature, Glow/Glitch, Loops, UI)
  - Tab 2: Live Pop-In (16)      — Live animated preview cards playable on Text & ALL layers
  - Tab 3: Out & Loop (16)       — Quick Exit & seamless Loop/Rubber presets (incl. Elastic / កៅស៊ូយឺត)
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QDialog,
    QDoubleSpinBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from src.core.model.layers import Layer, TextLayer
from src.core.presets.motion_catalog_100 import (
    MOTION_CATEGORIES_100,
    MOTION_PRESETS_100,
    MotionPreset100,
)
from src.core.presets.text_styles import VIDEO_TEXT_STYLES, apply_text_style_preset
from src.engine.rendering.text_renderer import compute_text_layer_local_rect, render_text_layer
from src.state.studio_state import StudioState
from src.ui.components.layer_motion_dialog import (
    LOOP_PRESETS,
    OUT_PRESETS,
    _MotionPresetCard,
    apply_layer_motion_preset,
)
from src.ui.components.motion_applier_100 import apply_motion_preset_100
from src.ui.modern_icons import make_studio_icon

_CAT_ACCENTS: dict[str, str] = {
    "entrances": "#38BDF8",
    "exits": "#F472B6",
    "camera": "#A78BFA",
    "text": "#FACC15",
    "character": "#4ADE80",
    "particles": "#FB923C",
    "weather": "#60A5FA",
    "glitch": "#22D3EE",
    "loops": "#34D399",
    "ui": "#818CF8",
}

_UNIFIED_IN_MOTIONS: tuple[tuple[str, str, str, str, str], ...] = (
    ("elastic_stretch", "elastic_stretch", "Elastic Stretch", "កៅស៊ូយឺត Elastic", "Rubber"),
    ("pop_in", "pop", "Pop Bounce", "លោត Pop ឡើង", "Scale"),
    ("zoom_punch", "zoom_punch", "Zoom Punch / Slam", "ទម្លាក់កម្លាំង Slam", "Impact"),
    ("drop_bounce", "bounce", "Drop Bounce", "ធ្លាក់លោត Gravity", "Gravity"),
    ("flip_3d_x", "flip_3d_x", "3D Flip X", "បត់ 3D អ័ក្ស X", "3D"),
    ("slide_left_whip", "slide_left_whip", "Slide Left Whip", "ក្រវាត់ចូលពីស្តាំ", "Whip"),
    ("glitch_in", "glitch", "Glitch Flash In", "ភ្លឹបភ្លែត Glitch", "Strobe"),
    ("spin_in", "rotate_spin", "Rotate Spin In", "បង្វិលចូល Spin", "Spin"),
    ("fade_in", "blur_focus", "Fade / Focus In", "លេច→ច្បាស់ Focus", "Focus"),
    ("typing_pop", "typing", "Typewriter Reveal", "វាយអក្សរតម្រៀប", "Text"),
    ("slide_up", "slide_up", "Slide Up Reveal", "រុញឡើងពីក្រោម", "Mask"),
    ("slide_down", "slide_up", "Slide Down", "រុញចុះពីលើ", "Slide"),
    ("slide_left", "slide_left_whip", "Slide Left", "រំកិលពីស្តាំ", "Slide"),
    ("slide_right", "slide_left_whip", "Slide Right", "រំកិលពីឆ្វេង", "Slide"),
    ("zoom_in", "pop", "Zoom In", "ពង្រីកចូល", "Zoom"),
    ("wave_in", "wave", "Wave Tilt / Swing", "រលកយោល Swing", "Wave"),
)


def _draw_motion_glyph(p: QPainter, icon_key: str, cx: float, cy: float, acc: QColor, fg: QColor) -> None:
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(QPen(fg, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    k = icon_key
    if k in ("fade", "dissolve"):
        for i, a in enumerate((70, 145, 240)):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor(acc.red(), acc.green(), acc.blue(), a)))
            p.drawRect(QRectF(cx - 12 + i * 9, cy - 8, 7, 16))
    elif k in ("elastic", "blob"):
        p.setPen(QPen(acc, 1.6))
        p.drawRect(QRectF(cx - 12, cy - 5, 24, 10))
        p.setPen(QPen(fg, 1.1, Qt.PenStyle.DashLine))
        p.drawRect(QRectF(cx - 6, cy - 11, 12, 22))
    elif k in ("slide_l", "slide_r", "slide_u", "slide_d"):
        p.drawRect(QRectF(cx - 6, cy - 6, 12, 12))
        p.setPen(QPen(acc, 1.6))
        if k == "slide_l":
            p.drawLine(QPointF(cx + 12, cy), QPointF(cx - 12, cy))
        elif k == "slide_r":
            p.drawLine(QPointF(cx - 12, cy), QPointF(cx + 12, cy))
        elif k == "slide_u":
            p.drawLine(QPointF(cx, cy + 12), QPointF(cx, cy - 12))
        else:
            p.drawLine(QPointF(cx, cy - 12), QPointF(cx, cy + 12))
    elif k in ("pop", "spark"):
        p.setPen(QPen(acc, 1.6))
        p.drawEllipse(QPointF(cx, cy), 5.0, 5.0)
        for i in range(6):
            ang = i * math.pi / 3.0
            p.drawLine(QPointF(cx + math.cos(ang) * 8, cy + math.sin(ang) * 8), QPointF(cx + math.cos(ang) * 12, cy + math.sin(ang) * 12))
    elif k in ("flip3d",):
        poly = QPainterPath()
        poly.moveTo(cx - 10, cy - 9)
        poly.lineTo(cx + 10, cy - 5)
        poly.lineTo(cx + 10, cy + 5)
        poly.lineTo(cx - 10, cy + 9)
        poly.closeSubpath()
        p.setPen(QPen(acc, 1.6))
        p.drawPath(poly)
    elif k in ("zoom_in", "zoom_out", "expand", "slam"):
        p.drawRect(QRectF(cx - 11, cy - 8, 22, 16))
        p.setPen(QPen(acc, 1.6))
        p.drawRect(QRectF(cx - 5, cy - 4, 10, 8))
    elif k in ("ring", "glow", "blur"):
        p.setPen(QPen(acc, 1.5))
        p.drawEllipse(QPointF(cx, cy), 10.0, 10.0)
        p.setPen(QPen(fg, 1.2))
        p.drawEllipse(QPointF(cx, cy), 5.0, 5.0)
    elif k in ("wave", "float"):
        path = QPainterPath(QPointF(cx - 12, cy))
        path.cubicTo(QPointF(cx - 6, cy - 9), QPointF(cx + 6, cy + 9), QPointF(cx + 12, cy))
        p.setPen(QPen(acc, 1.8))
        p.drawPath(path)
    elif k in ("spin",):
        p.setPen(QPen(acc, 1.6))
        p.drawArc(QRectF(cx - 9, cy - 9, 18, 18), 35 * 16, 270 * 16)
    elif k in ("shake", "glitch", "bolt"):
        zp = QPainterPath(QPointF(cx - 11, cy))
        for i, dy in enumerate((-6, 6, -5, 5, 0)):
            zp.lineTo(QPointF(cx - 7 + i * 4.5, cy + dy))
        p.setPen(QPen(acc, 1.7))
        p.drawPath(zp)
    elif k in ("jump", "swing", "pulse"):
        path = QPainterPath(QPointF(cx - 12, cy + 6))
        path.quadTo(QPointF(cx - 4, cy - 10), QPointF(cx + 3, cy + 6))
        path.quadTo(QPointF(cx + 8, cy - 3), QPointF(cx + 12, cy + 6))
        p.setPen(QPen(acc, 1.7))
        p.drawPath(path)
    elif k in ("rain", "snow", "drop"):
        p.setPen(QPen(acc, 1.6))
        for ox in (-7, 0, 7):
            p.drawLine(QPointF(cx + ox + 2, cy - 8), QPointF(cx + ox - 2, cy + 8))
    elif k in ("cloud", "leaf"):
        p.setPen(QPen(acc, 1.5))
        p.drawEllipse(QRectF(cx - 10, cy - 4, 12, 10))
        p.drawEllipse(QRectF(cx - 3, cy - 8, 13, 12))
    elif k in ("fire",):
        fp = QPainterPath(QPointF(cx, cy - 10))
        fp.quadTo(QPointF(cx + 10, cy + 2), QPointF(cx, cy + 10))
        fp.quadTo(QPointF(cx - 10, cy + 2), QPointF(cx, cy - 10))
        p.setPen(QPen(acc, 1.6))
        p.drawPath(fp)
    elif k in ("shatter",):
        p.setPen(QPen(acc, 1.5))
        p.drawRect(QRectF(cx - 9, cy - 7, 7, 6))
        p.drawRect(QRectF(cx + 2, cy - 9, 7, 6))
        p.drawRect(QRectF(cx - 4, cy + 2, 8, 6))
    elif k in ("whip", "line"):
        p.setPen(QPen(acc, 1.8))
        p.drawLine(QPointF(cx - 12, cy - 3), QPointF(cx + 12, cy - 3))
        p.setPen(QPen(fg, 1.3))
        p.drawLine(QPointF(cx - 8, cy + 4), QPointF(cx + 8, cy + 4))
    else:
        p.setPen(QPen(acc, 1.8))
        p.drawLine(QPointF(cx - 7, cy - 7), QPointF(cx + 7, cy - 7))
        p.drawLine(QPointF(cx, cy - 7), QPointF(cx, cy + 8))
    p.restore()


class _Motion100Card(QWidget):
    """Compact sharp-0px card for any of the 100 Studio Motion Presets."""

    def __init__(self, preset: MotionPreset100, on_click, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.preset = preset
        self._on_click = on_click
        self._hovered = False
        self._selected = False
        self.setFixedHeight(74)
        self.setMinimumWidth(195)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f"#{preset.number} {preset.title}\n{preset.description}\nTarget: {preset.target_kind.upper()}")

    def set_selected(self, sel: bool) -> None:
        if self._selected != sel:
            self._selected = sel
            self.update()

    def enterEvent(self, ev) -> None:  # type: ignore[override]
        self._hovered = True
        self.update()
        super().enterEvent(ev)

    def leaveEvent(self, ev) -> None:  # type: ignore[override]
        self._hovered = False
        self.update()
        super().leaveEvent(ev)

    def mousePressEvent(self, ev) -> None:  # type: ignore[override]
        if ev.button() == Qt.MouseButton.LeftButton:
            self._on_click(self.preset.id)
        super().mousePressEvent(ev)

    def paintEvent(self, _ev) -> None:  # type: ignore[override]
        from src.ui.theme import is_light_mode

        light = is_light_mode()
        w, h = float(self.width()), float(self.height())
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        acc_hex = _CAT_ACCENTS.get(self.preset.category, "#38BDF8")
        acc = QColor(acc_hex)
        bg = QColor("#FFFFFF" if light else "#151A24")
        if self._hovered:
            bg = QColor("#F1F5F9" if light else "#1D2433")
        fg = QColor("#0F172A" if light else "#F1F5F9")
        muted = QColor("#64748B" if light else "#94A3B8")
        bdr = acc if self._selected else (QColor(acc.red(), acc.green(), acc.blue(), 160) if self._hovered else QColor("#CBD5E1" if light else "#273041"))

        p.fillRect(self.rect(), bg)
        # Crisp left accent strip
        p.fillRect(QRectF(0.0, 0.0, 3.0, h), acc)

        # Icon cell
        ic_box = QRectF(10.0, 12.0, 38.0, 38.0)
        p.fillRect(ic_box, QColor("#E2E8F0" if light else "#0E121A"))
        _draw_motion_glyph(p, self.preset.icon_key, ic_box.center().x(), ic_box.center().y(), acc, fg)

        # Number + Title
        p.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        p.setPen(acc)
        p.drawText(QRectF(56.0, 8.0, 34.0, 14.0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, f"#{self.preset.number:02d}")

        # Target chip
        chip_r = QRectF(w - 58.0, 8.0, 50.0, 15.0)
        p.fillRect(chip_r, QColor("#E2E8F0" if light else "#1E293B"))
        p.setFont(QFont("Segoe UI", 6, QFont.Weight.Bold))
        p.setPen(muted)
        p.drawText(chip_r, Qt.AlignmentFlag.AlignCenter, self.preset.target_kind.upper())

        p.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        p.setPen(fg)
        p.drawText(QRectF(56.0, 22.0, w - 64.0, 18.0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self.preset.title)

        p.setFont(QFont("Segoe UI", 7))
        p.setPen(muted)
        p.drawText(QRectF(56.0, 41.0, w - 64.0, 26.0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, self.preset.description)

        p.setPen(QPen(bdr, 1.8 if self._selected else 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0))
        p.end()


class _TextPreviewCard(QWidget):
    """Live QPainter preview card for a Video Text Style or animated Pop-In preset."""

    def __init__(
        self,
        *,
        title_en: str,
        title_km: str,
        badge: str,
        sample_layer: TextLayer,
        on_click,
        selected: bool = False,
        initial_frame: float = 20.0,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._title_en = title_en
        self._title_km = title_km
        self._badge = badge
        self._layer = sample_layer
        self._on_click = on_click
        self._selected = selected
        self._hovered = False
        self._preview_frame = float(initial_frame)
        self.setFixedHeight(138)
        self.setMinimumWidth(182)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_selected(self, sel: bool) -> None:
        if self._selected != sel:
            self._selected = sel
            self.update()

    def set_sample_text(self, text: str) -> None:
        self._layer.text = text or "POP IN TITLE!"
        self.update()

    def set_preview_frame(self, frame: float) -> None:
        self._preview_frame = float(frame)
        self.update()

    def apply_base_style_from(self, style_id: str) -> None:
        apply_text_style_preset(self._layer, style_id)
        self.update()

    def enterEvent(self, ev) -> None:  # type: ignore[override]
        self._hovered = True
        self.update()
        super().enterEvent(ev)

    def leaveEvent(self, ev) -> None:  # type: ignore[override]
        self._hovered = False
        self.update()
        super().leaveEvent(ev)

    def mousePressEvent(self, ev) -> None:  # type: ignore[override]
        if ev.button() == Qt.MouseButton.LeftButton:
            self._on_click()
        super().mousePressEvent(ev)

    def paintEvent(self, _ev) -> None:  # type: ignore[override]
        from src.ui.theme import is_light_mode

        light = is_light_mode()
        w, h = float(self.width()), float(self.height())
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        card_bg = QColor("#FFFFFF" if light else "#151922")
        stage_bg = QColor("#1E293B" if light else "#0E121A")
        bdr = (
            QColor("#2563EB" if light else "#38BDF8")
            if self._selected
            else (QColor("#60A5FA") if self._hovered else QColor("#CBD5E1" if light else "#2B3342"))
        )
        p.fillRect(self.rect(), card_bg)

        prev_h = h - 46.0
        p.save()
        p.setClipRect(QRectF(1.0, 1.0, w - 2.0, prev_h))
        p.fillRect(QRectF(1.0, 1.0, w - 2.0, prev_h), stage_bg)
        bbox = compute_text_layer_local_rect(self._layer, 24.0)
        bw = max(12.0, bbox.width())
        bh = max(12.0, bbox.height())
        sc = min((w - 28.0) / bw, (prev_h - 16.0) / bh, 1.2)
        p.translate(w * 0.5, prev_h * 0.5)
        p.scale(sc, sc)
        p.translate(-bbox.center().x(), -bbox.center().y())
        render_text_layer(p, self._layer, self._preview_frame)
        p.restore()

        p.setPen(QPen(QColor("#E2E8F0" if light else "#232A37"), 1.0))
        p.drawLine(1, int(prev_h), int(w) - 2, int(prev_h))

        fg = QColor("#0F172A" if light else "#F1F5F9")
        muted = QColor("#64748B" if light else "#94A3B8")
        badge_bg = QColor("#DBEAFE" if light else "#1E293B")
        badge_fg = QColor("#1D4ED8" if light else "#38BDF8")
        badge_bdr = QColor("#93C5FD" if light else "#334155")

        p.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        p.setPen(fg)
        p.drawText(QRectF(9.0, prev_h + 5.0, w - 74.0, 18.0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._title_en)

        f_sub = QFont("Khmer OS Battambang", 8)
        if not f_sub.exactMatch():
            f_sub = QFont("Segoe UI", 8)
        p.setFont(f_sub)
        p.setPen(muted)
        p.drawText(QRectF(9.0, prev_h + 23.0, w - 74.0, 18.0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._title_km)

        badge_r = QRectF(w - 64.0, prev_h + 14.0, 55.0, 19.0)
        p.fillRect(badge_r, badge_bg)
        p.setPen(QPen(badge_bdr, 1.0))
        p.drawRect(badge_r)
        p.setFont(QFont("Segoe UI", 7, QFont.Weight.DemiBold))
        p.setPen(badge_fg)
        p.drawText(badge_r, Qt.AlignmentFlag.AlignCenter, self._badge)

        p.setPen(QPen(bdr, 2.0 if self._selected else 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0))
        p.end()


class TextStylesDialog(QDialog):
    """Unified Styles & Motion Studio: 18 Text Styles + 100 Motions + Live Pop-In & Out/Loop."""

    def __init__(
        self,
        state: StudioState,
        layer: Layer | None = None,
        parent: QWidget | None = None,
        initial_tab: int = 0,
    ) -> None:
        super().__init__(parent)
        self._state = state
        sel = layer if layer is not None else state.get_selected_layer()
        self._target: TextLayer | None = sel if isinstance(sel, TextLayer) else None
        self._active_layer: Layer | None = sel
        self._selected_style = str(getattr(self._target, "text_style_preset", "extruded_3d") or "extruded_3d")
        if self._selected_style == "none":
            self._selected_style = "extruded_3d"
        self._selected_motion = str(getattr(self._target, "motion_mode", "elastic_stretch") or "elastic_stretch")
        self._anim_frame = 5.0
        self._active_cat_100 = "all"
        self._style_cards: dict[str, _TextPreviewCard] = {}
        self._motion_cards: dict[str, _TextPreviewCard] = {}
        self._layer_cards: dict[str, _MotionPresetCard] = {}
        self._motion100_cards: dict[str, _Motion100Card] = {}
        self._cat_btns_100: dict[str, QPushButton] = {}

        lname = sel.name if sel is not None else "No Layer"
        ltype = sel.layer_type.value.title() if sel is not None else "—"
        self.setWindowTitle(f"Styles & 100 Motion Studio — {lname}")
        self.resize(980, 680)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(8)

        # Unified 4-Tab Header Bar
        hdr = QHBoxLayout()
        hdr.setSpacing(6)
        self._tab_btns: list[QPushButton] = []
        tab_specs = [
            ("Text Styles (18)", "fx_sparkles", 0),
            ("Live Pop-In (16)", "bolt", 1),
            ("100 Motions (1–100)", "motion_diamond", 2),
            ("Out & Loop (16)", "loop", 3),
        ]
        for label, ic, idx in tab_specs:
            b = QPushButton(label)
            b.setCheckable(True)
            b.setIcon(make_studio_icon(ic, size=14))
            b.setIconSize(QSize(14, 14))
            b.clicked.connect(lambda _c=False, i=idx: self._switch_tab(i))
            self._tab_btns.append(b)
            hdr.addWidget(b)
        hdr.addStretch()

        self._target_lbl = QLabel(f"Target: {lname} ({ltype})")
        self._target_lbl.setObjectName("StudioTargetLbl")
        hdr.addWidget(self._target_lbl)
        root.addLayout(hdr)

        # Shared Controls Row: Sample Text + Duration + Replay + Play Stage
        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(6)
        ctrl_row.addWidget(QLabel("Text:"))
        init_txt = (self._target.text if self._target is not None and self._target.text else "POP IN TITLE!")
        self._text_edit = QLineEdit(init_txt)
        self._text_edit.setPlaceholderText("វាយអក្សរខ្មែរ ឬ English...")
        self._text_edit.textChanged.connect(self._on_sample_text_changed)
        ctrl_row.addWidget(self._text_edit, 1)

        ctrl_row.addWidget(QLabel("Duration:"))
        self._dur_sp = QDoubleSpinBox()
        self._dur_sp.setRange(0.2, 5.0)
        self._dur_sp.setSingleStep(0.1)
        self._dur_sp.setValue(0.8)
        self._dur_sp.setSuffix(" s")
        self._dur_sp.setFixedWidth(74)
        self._dur_sp.setToolTip("Duration in seconds for motion keyframes")
        ctrl_row.addWidget(self._dur_sp)

        self._replay_btn = QPushButton("Replay")
        self._replay_btn.setIcon(make_studio_icon("refresh", size=13))
        self._replay_btn.setIconSize(QSize(13, 13))
        self._replay_btn.clicked.connect(self._replay_motions)
        ctrl_row.addWidget(self._replay_btn)

        self._play_btn = QPushButton("Play Stage")
        self._play_btn.setIcon(make_studio_icon("play", size=13))
        self._play_btn.setIconSize(QSize(13, 13))
        self._play_btn.clicked.connect(self._play_stage)
        ctrl_row.addWidget(self._play_btn)
        root.addLayout(ctrl_row)

        # Stacked Unified Pages
        self._stack = QStackedWidget()
        self._stack.addWidget(self._build_styles_page(init_txt))
        self._stack.addWidget(self._build_motions_page(init_txt))
        self._stack.addWidget(self._build_100_motions_page())
        self._stack.addWidget(self._build_layer_cards_page(OUT_PRESETS + LOOP_PRESETS))
        root.addWidget(self._stack, 1)

        # Footer Status & Actions
        foot = QHBoxLayout()
        self._hint_lbl = QLabel("Works on ALL layers (Text, Group, Rig, Vector, Image, 3D) + Camera & Particles!")
        foot.addWidget(self._hint_lbl, 1)

        self._create_btn = QPushButton("New Styled Text")
        self._create_btn.setIcon(make_studio_icon("plus", size=14))
        self._create_btn.setIconSize(QSize(14, 14))
        self._create_btn.clicked.connect(self._create_new_text_layer)
        foot.addWidget(self._create_btn)

        self._apply_btn = QPushButton("Done")
        self._apply_btn.setIcon(make_studio_icon("check", color="#FFFFFF", size=14))
        self._apply_btn.setIconSize(QSize(14, 14))
        self._apply_btn.setObjectName("StudioPrimaryBtn")
        self._apply_btn.clicked.connect(self.accept)
        foot.addWidget(self._apply_btn)

        close_btn = QPushButton("Close")
        close_btn.setIcon(make_studio_icon("close", size=14))
        close_btn.setIconSize(QSize(14, 14))
        close_btn.clicked.connect(self.reject)
        foot.addWidget(close_btn)
        root.addLayout(foot)

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(55)
        self._anim_timer.timeout.connect(self._tick_motion_preview)

        self.apply_theme_styles()
        self._switch_tab(max(0, min(3, int(initial_tab))))

    def _make_sample_layer(self, text: str, style_id: str, motion_id: str) -> TextLayer:
        lyr = TextLayer(
            name="Preview",
            text=text or "POP IN TITLE!",
            font_family="Segoe UI",
            font_size=26.0,
            align="center",
            bold=True,
            anchor_mode="top",
            motion_mode=motion_id,
            typing_start_frame=0,
            typing_speed=0.75,
            show_cursor=False,
        )
        apply_text_style_preset(lyr, style_id)
        return lyr

    def _build_styles_page(self, init_txt: str) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        host = QWidget()
        grid = QGridLayout(host)
        grid.setContentsMargins(2, 2, 6, 2)
        grid.setSpacing(10)
        for idx, (sid, en, km, badge, _props) in enumerate(VIDEO_TEXT_STYLES):
            sample = self._make_sample_layer(init_txt, sid, "none")
            card = _TextPreviewCard(
                title_en=en,
                title_km=km,
                badge=badge,
                sample_layer=sample,
                selected=(sid == self._selected_style),
                on_click=lambda s=sid: self._select_style(s),
            )
            self._style_cards[sid] = card
            grid.addWidget(card, idx // 4, idx % 4)
        grid.setRowStretch((len(VIDEO_TEXT_STYLES) // 4) + 1, 1)
        scroll.setWidget(host)
        return scroll

    def _build_motions_page(self, init_txt: str) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        host = QWidget()
        grid = QGridLayout(host)
        grid.setContentsMargins(2, 2, 6, 2)
        grid.setSpacing(10)
        for idx, (pid, text_mid, en, km, badge) in enumerate(_UNIFIED_IN_MOTIONS):
            sample = self._make_sample_layer(init_txt, self._selected_style, text_mid)
            card = _TextPreviewCard(
                title_en=en,
                title_km=km,
                badge=badge,
                sample_layer=sample,
                initial_frame=5.0,
                selected=(pid == self._selected_motion or text_mid == self._selected_motion),
                on_click=lambda p_id=pid, t_mid=text_mid: self._select_in_motion(p_id, t_mid),
            )
            self._motion_cards[pid] = card
            grid.addWidget(card, idx // 4, idx % 4)
        grid.setRowStretch((len(_UNIFIED_IN_MOTIONS) // 4) + 1, 1)
        scroll.setWidget(host)
        return scroll

    def _build_100_motions_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)

        self._search_100 = QLineEdit()
        self._search_100.setPlaceholderText("Search 100 motions (e.g. Elastic, Camera, Rain, Fire, Glitch, Heartbeat, Toast...)")
        self._search_100.textChanged.connect(lambda _t: self._refresh_100_grid())
        lay.addWidget(self._search_100)

        chip_grid = QGridLayout()
        chip_grid.setSpacing(4)
        for idx, (cid, clbl) in enumerate(MOTION_CATEGORIES_100):
            cb = QPushButton(clbl)
            cb.setCheckable(True)
            cb.setChecked(cid == "all")
            cb.setFixedHeight(24)
            cb.clicked.connect(lambda _c=False, c=cid: self._set_cat_100(c))
            self._cat_btns_100[cid] = cb
            chip_grid.addWidget(cb, idx // 6, idx % 6)
        lay.addLayout(chip_grid)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._grid_100_host = QWidget()
        self._grid_100 = QGridLayout(self._grid_100_host)
        self._grid_100.setContentsMargins(2, 2, 6, 2)
        self._grid_100.setSpacing(8)
        for preset in MOTION_PRESETS_100:
            card = _Motion100Card(preset, self._apply_preset_100)
            self._motion100_cards[preset.id] = card
        scroll.setWidget(self._grid_100_host)
        lay.addWidget(scroll, 1)
        self._refresh_100_grid()
        return page

    def _set_cat_100(self, cat_id: str) -> None:
        self._active_cat_100 = cat_id
        for cid, cb in self._cat_btns_100.items():
            cb.setChecked(cid == cat_id)
        self._refresh_100_grid()

    def _refresh_100_grid(self) -> None:
        while self._grid_100.count():
            it = self._grid_100.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
        q = self._search_100.text().strip().lower()
        cat = self._active_cat_100
        shown = 0
        for preset in MOTION_PRESETS_100:
            if cat != "all" and preset.category != cat:
                continue
            if q and not (
                q in preset.title.lower()
                or q in preset.description.lower()
                or q in preset.category.lower()
                or q == str(preset.number)
            ):
                continue
            card = self._motion100_cards[preset.id]
            card.show()
            self._grid_100.addWidget(card, shown // 4, shown % 4)
            shown += 1
        self._grid_100.setRowStretch((shown // 4) + 1, 1)

    def _build_layer_cards_page(self, items: list[tuple[str, str, str]]) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        host = QWidget()
        grid = QGridLayout(host)
        grid.setContentsMargins(6, 10, 6, 6)
        grid.setSpacing(10)
        for idx, (pid, lbl, ik) in enumerate(items):
            card = _MotionPresetCard(pid, lbl, ik)
            card.card_clicked.connect(self._select_layer_motion)
            self._layer_cards[pid] = card
            grid.addWidget(card, idx // 4, idx % 4, Qt.AlignmentFlag.AlignCenter)
        grid.setRowStretch((len(items) // 4) + 1, 1)
        scroll.setWidget(host)
        return scroll

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode

        light = is_light_mode()
        bg = "#F1F5F9" if light else "#11151E"
        fg = "#0F172A" if light else "#E2E8F0"
        bdr = "#CBD5E1" if light else "#2B3342"
        acc = "#2563EB" if light else "#38BDF8"
        muted = "#475569" if light else "#94A3B8"
        self.setStyleSheet(
            f"QDialog {{ background: {bg}; color: {fg}; }}"
            f"QScrollArea, QScrollArea > QWidget > QWidget {{ background: {bg}; border: none; }}"
            f"QLineEdit, QDoubleSpinBox {{ background: {'#FFFFFF' if light else '#0D1017'}; border: 1px solid {bdr}; "
            f"border-radius: 0px; color: {fg}; padding: 4px 8px; }}"
            f"QPushButton {{ background: {'#FFFFFF' if light else '#1C222E'}; border: 1px solid {bdr}; "
            f"border-radius: 0px; color: {fg}; padding: 4px 10px; font-weight: 600; font-size: 11px; }}"
            f"QPushButton:hover {{ border-color: {acc}; }}"
            f"QPushButton:checked, QPushButton#StudioPrimaryBtn {{ background: #2563EB; border-color: #3B82F6; color: #FFFFFF; }}"
            f"QPushButton#StudioPrimaryBtn:hover {{ background: #3B82F6; }}"
            f"QLabel#StudioTargetLbl {{ color: {'#0369A1' if light else '#5EEAD4'}; font-weight: 700; font-size: 11px; }}"
        )
        self._hint_lbl.setStyleSheet(f"color: {muted}; font-size: 11px;")
        for card in self._layer_cards.values():
            card.update()
        for card in self._motion100_cards.values():
            card.update()

    def _switch_tab(self, idx: int) -> None:
        idx = max(0, min(3, int(idx)))
        self._stack.setCurrentIndex(idx)
        for i, btn in enumerate(self._tab_btns):
            btn.setChecked(i == idx)
        if idx == 1:
            self._replay_motions()
        else:
            self._anim_timer.stop()

    def _on_sample_text_changed(self, text: str) -> None:
        for card in self._style_cards.values():
            card.set_sample_text(text)
        for card in self._motion_cards.values():
            card.set_sample_text(text)

    def _select_style(self, style_id: str) -> None:
        self._selected_style = style_id
        for sid, card in self._style_cards.items():
            card.set_selected(sid == style_id)
        for card in self._motion_cards.values():
            card.apply_base_style_from(style_id)
        if self._target is not None:
            own_tx = self._state.begin_undo_transaction(f"Text Style: {style_id}")
            apply_text_style_preset(self._target, style_id)
            if self._text_edit.text().strip():
                self._target.text = self._text_edit.text()
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()
            self._state.document_changed.emit()
            self._hint_lbl.setText(f"Applied text style '{style_id}' to '{self._target.name}'!")
        else:
            self._hint_lbl.setText(f"Selected style '{style_id}' — click 'New Styled Text' to create it on Stage!")

    def _select_in_motion(self, preset_id: str, text_motion_id: str) -> None:
        self._selected_motion = preset_id
        for pid, card in self._motion_cards.items():
            card.set_selected(pid == preset_id)
        for card in self._layer_cards.values():
            card.set_selected(False)
        self._replay_motions()
        if self._target is not None:
            own_tx = self._state.begin_undo_transaction(f"Text Motion: {text_motion_id}")
            self._target.motion_mode = text_motion_id
            self._target.typing_start_frame = max(0, int(self._state.current_frame))
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()
            self._state.document_changed.emit()
            self._hint_lbl.setText(f"Applied '{text_motion_id}' motion to Text '{self._target.name}'!")
            return
        sel = self._state.get_selected_layer()
        if sel is not None:
            layer_pid = preset_id if preset_id not in ("typing_pop", "wave_in") else (
                "pop_in" if preset_id == "typing_pop" else "loop_swing"
            )
            if apply_layer_motion_preset(self._state, layer_pid, self._dur_sp.value()):
                self._hint_lbl.setText(
                    f"Applied '{layer_pid}' keyframes ({self._dur_sp.value():.1f}s) to '{sel.name}' ({sel.layer_type.value}) — press Play!"
                )

    def _select_layer_motion(self, pid: str) -> None:
        for k, card in self._layer_cards.items():
            card.set_selected(k == pid)
        for card in self._motion_cards.values():
            card.set_selected(False)
        sel = self._state.get_selected_layer()
        if apply_layer_motion_preset(self._state, pid, self._dur_sp.value()) and sel is not None:
            self._hint_lbl.setText(
                f"Applied '{pid.replace('_', ' ').title()}' ({self._dur_sp.value():.1f}s) to '{sel.name}' ({sel.layer_type.value}) — press Play!"
            )

    def _apply_preset_100(self, preset_id: str) -> None:
        for pid, card in self._motion100_cards.items():
            card.set_selected(pid == preset_id)
        ok, feedback = apply_motion_preset_100(self._state, preset_id, self._dur_sp.value())
        self._hint_lbl.setText(feedback)
        if ok:
            sel = self._state.get_selected_layer()
            if sel is not None:
                self._target_lbl.setText(f"Target: {sel.name} ({sel.layer_type.value.title()})")

    def _select_motion(self, motion_id: str) -> None:
        """Backward-compatible helper selecting a motion by either preset_id or text motion_id."""
        for pid, tmid, *_rest in _UNIFIED_IN_MOTIONS:
            if motion_id == pid or motion_id == tmid:
                self._select_in_motion(pid, tmid)
                return
        if motion_id in self._motion100_cards:
            self._apply_preset_100(motion_id)
            return
        self._select_layer_motion(motion_id)

    def _replay_motions(self) -> None:
        self._anim_frame = 3.0
        for card in self._motion_cards.values():
            card.set_preview_frame(self._anim_frame)
        self._anim_timer.start()

    def _tick_motion_preview(self) -> None:
        self._anim_frame += 0.85
        if self._anim_frame > 18.0:
            self._anim_frame = 0.0
        for card in self._motion_cards.values():
            card.set_preview_frame(self._anim_frame)

    def _play_stage(self) -> None:
        win = self.window()
        if win is not None and hasattr(win, "stage_container") and hasattr(win.stage_container, "playback"):
            win.stage_container.playback.play()

    def _create_new_text_layer(self) -> None:
        txt = self._text_edit.text().strip() or "POP IN TITLE!"
        own_tx = self._state.begin_undo_transaction("Create Styled Text Layer")
        lyr = self._state.insert_text_or_speech_bubble(txt, speech_bubble=False)
        if isinstance(lyr, TextLayer):
            apply_text_style_preset(lyr, self._selected_style)
            matched_tmid = next(
                (tmid for pid, tmid, *_r in _UNIFIED_IN_MOTIONS if pid == self._selected_motion),
                self._selected_motion,
            )
            lyr.motion_mode = matched_tmid
            lyr.typing_start_frame = max(0, int(self._state.current_frame))
            lyr.align = "center"
            self._target = lyr
            self._active_layer = lyr
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()
        self.accept()

    def closeEvent(self, ev) -> None:  # type: ignore[override]
        self._anim_timer.stop()
        super().closeEvent(ev)
