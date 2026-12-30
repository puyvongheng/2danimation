from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import (
    QColorDialog,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from src.core.interpolation.evaluator import evaluate_track
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import LightLayer
from src.core.model.types import InterpolationType
from src.state.studio_state import StudioState
from src.ui.components.spinner import MathSpinBox


def _make_light_icon(kind: str, size: int = 28) -> QIcon:
    """Create crisp vector icons for Light / Spotlight presets and controls."""
    import math

    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    s = float(size)
    cx, cy = s * 0.5, s * 0.5

    if kind == "campfire":
        # Radial warm fire glow + layered orange/yellow flame
        rg = QRadialGradient(cx, s * 0.58, s * 0.46)
        rg.setColorAt(0.0, QColor(255, 160, 50, 200))
        rg.setColorAt(0.65, QColor(239, 68, 68, 85))
        rg.setColorAt(1.0, QColor(239, 68, 68, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(rg)
        p.drawEllipse(QRectF(s * 0.04, s * 0.08, s * 0.92, s * 0.88))
        outer = QPainterPath()
        outer.moveTo(cx, s * 0.14)
        outer.cubicTo(s * 0.78, s * 0.38, s * 0.80, s * 0.78, cx, s * 0.84)
        outer.cubicTo(s * 0.20, s * 0.78, s * 0.22, s * 0.38, cx, s * 0.14)
        p.setBrush(QColor("#F97316"))
        p.drawPath(outer)
        inner = QPainterPath()
        inner.moveTo(cx, s * 0.38)
        inner.cubicTo(s * 0.65, s * 0.54, s * 0.64, s * 0.78, cx, s * 0.82)
        inner.cubicTo(s * 0.36, s * 0.78, s * 0.35, s * 0.54, cx, s * 0.38)
        p.setBrush(QColor("#FDE047"))
        p.drawPath(inner)
    elif kind == "god_rays":
        from src.ui.theme import is_light_mode
        _lt = is_light_mode()
        for off_x in (-0.28, -0.10, 0.10, 0.28):
            beam = QPainterPath()
            beam.moveTo(cx, s * 0.08)
            beam.lineTo(cx + s * (off_x - 0.11), s * 0.92)
            beam.lineTo(cx + s * (off_x + 0.11), s * 0.92)
            beam.closeSubpath()
            lg = QLinearGradient(cx, s * 0.08, cx + s * off_x, s * 0.92)
            if _lt:
                lg.setColorAt(0.0, QColor(217, 119, 6, 230))
                lg.setColorAt(1.0, QColor(245, 158, 11, 20))
            else:
                lg.setColorAt(0.0, QColor(255, 255, 255, 235))
                lg.setColorAt(1.0, QColor(255, 255, 255, 10))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(lg)
            p.drawPath(beam)
    elif kind == "side_face":
        # Directional spotlight cone shining from top-left onto a circular target
        cone = QPainterPath()
        cone.moveTo(s * 0.18, s * 0.24)
        cone.lineTo(s * 0.88, s * 0.36)
        cone.lineTo(s * 0.64, s * 0.88)
        cone.closeSubpath()
        lg = QLinearGradient(s * 0.18, s * 0.24, s * 0.82, s * 0.76)
        lg.setColorAt(0.0, QColor(255, 224, 130, 235))
        lg.setColorAt(0.65, QColor(255, 183, 77, 130))
        lg.setColorAt(1.0, QColor(255, 183, 77, 15))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(lg)
        p.drawPath(cone)
        p.setBrush(QColor("#FBBF24"))
        p.drawEllipse(QPointF(s * 0.20, s * 0.24), s * 0.11, s * 0.11)
        p.setPen(QPen(QColor("#FFFBEB"), max(1.1, s * 0.05)))
        p.setBrush(QColor("#1E293B"))
        p.drawEllipse(QRectF(s * 0.52, s * 0.44, s * 0.32, s * 0.32))
    elif kind == "moonlight":
        from src.ui.theme import is_light_mode
        _lt = is_light_mode()
        # Cool ice-blue glowing crescent moon + tiny star
        rg = QRadialGradient(cx, cy, s * 0.46)
        rg.setColorAt(0.0, QColor(59, 130, 246, 120) if _lt else QColor(147, 197, 253, 150))
        rg.setColorAt(1.0, QColor(147, 197, 253, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(rg)
        p.drawEllipse(QRectF(s * 0.04, s * 0.04, s * 0.92, s * 0.92))
        moon = QPainterPath()
        moon.addEllipse(QRectF(s * 0.18, s * 0.16, s * 0.64, s * 0.64))
        cut = QPainterPath()
        cut.addEllipse(QRectF(s * 0.36, s * 0.10, s * 0.56, s * 0.56))
        p.setBrush(QColor("#2563EB" if _lt else "#BAE6FD"))
        p.drawPath(moon.subtracted(cut))
        p.setBrush(QColor("#0284C7" if _lt else "#E0F2FE"))
        p.drawEllipse(QPointF(s * 0.72, s * 0.26), s * 0.06, s * 0.06)
    elif kind == "ambient_darkness":
        p.setPen(QPen(QColor("#94A3B8"), max(1.1, s * 0.08)))
        p.setBrush(QColor("#1E293B"))
        p.drawEllipse(QRectF(s * 0.16, s * 0.16, s * 0.68, s * 0.68))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#CBD5E1"))
        p.drawPie(QRectF(s * 0.16, s * 0.16, s * 0.68, s * 0.68), 90 * 16, 180 * 16)
    elif kind == "radius":
        p.setPen(QPen(QColor("#38BDF8"), max(1.2, s * 0.08)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72))
        p.setPen(QPen(QColor("#FBBF24"), max(1.1, s * 0.08)))
        p.drawLine(QPointF(cx, cy), QPointF(s * 0.80, cy))
        p.setBrush(QColor("#FBBF24"))
        p.drawEllipse(QPointF(cx, cy), s * 0.09, s * 0.09)
    elif kind == "cone_angle":
        p.setPen(QPen(QColor("#FBBF24"), max(1.2, s * 0.08)))
        p.setBrush(QColor(251, 191, 36, 75))
        wedge = QPainterPath()
        wedge.moveTo(s * 0.18, cy)
        wedge.lineTo(s * 0.84, s * 0.18)
        wedge.lineTo(s * 0.84, s * 0.82)
        wedge.closeSubpath()
        p.drawPath(wedge)
    elif kind == "direction_deg":
        p.setPen(QPen(QColor("#60A5FA"), max(1.3, s * 0.09), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(s * 0.18, s * 0.78), QPointF(s * 0.78, s * 0.22))
        p.drawLine(QPointF(s * 0.50, s * 0.22), QPointF(s * 0.78, s * 0.22))
        p.drawLine(QPointF(s * 0.78, s * 0.50), QPointF(s * 0.78, s * 0.22))
    elif kind == "intensity":
        p.setPen(QPen(QColor("#FDE047"), max(1.2, s * 0.085), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for i in range(8):
            ang = i * math.pi / 4.0
            p.drawLine(
                QPointF(cx + math.cos(ang) * s * 0.26, cy + math.sin(ang) * s * 0.26),
                QPointF(cx + math.cos(ang) * s * 0.42, cy + math.sin(ang) * s * 0.42),
            )
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FBBF24"))
        p.drawEllipse(QPointF(cx, cy), s * 0.18, s * 0.18)
    elif kind == "softness":
        rg = QRadialGradient(cx, cy, s * 0.42)
        rg.setColorAt(0.0, QColor(255, 255, 255, 240))
        rg.setColorAt(0.55, QColor(148, 163, 184, 150))
        rg.setColorAt(1.0, QColor(148, 163, 184, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(rg)
        p.drawEllipse(QRectF(s * 0.08, s * 0.08, s * 0.84, s * 0.84))
    elif kind == "edge_blur":
        p.setPen(QPen(QColor(56, 189, 248, 95), max(2.8, s * 0.18)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(s * 0.22, s * 0.22, s * 0.56, s * 0.56))
        p.setPen(QPen(QColor("#E0F2FE"), max(1.1, s * 0.07)))
        p.drawEllipse(QRectF(s * 0.22, s * 0.22, s * 0.56, s * 0.56))
    elif kind == "flicker":
        fl = QPainterPath()
        fl.moveTo(cx, s * 0.12)
        fl.cubicTo(s * 0.78, s * 0.40, s * 0.76, s * 0.82, cx, s * 0.86)
        fl.cubicTo(s * 0.24, s * 0.82, s * 0.22, s * 0.40, cx, s * 0.12)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FB923C"))
        p.drawPath(fl)
    elif kind == "light_color":
        p.setPen(QPen(QColor("#FDE047"), max(1.1, s * 0.08)))
        p.setBrush(QColor("#FFB74D"))
        p.drawEllipse(QRectF(s * 0.22, s * 0.12, s * 0.56, s * 0.54))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#94A3B8"))
        p.drawRoundedRect(QRectF(s * 0.34, s * 0.68, s * 0.32, s * 0.20), s * 0.06, s * 0.06)
    elif kind == "new_light":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FBBF24"))
        p.drawEllipse(QRectF(s * 0.14, s * 0.12, s * 0.54, s * 0.54))
        p.setPen(QPen(QColor("#34D399"), max(1.6, s * 0.11), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(s * 0.72, s * 0.54), QPointF(s * 0.72, s * 0.88))
        p.drawLine(QPointF(s * 0.55, s * 0.71), QPointF(s * 0.89, s * 0.71))

    p.end()
    return QIcon(pm)


class LightDialog(QDialog):
    """Non-modal studio dialog for 1-click Spotlight / Campfire / Side-Face Lighting."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._syncing = False
        self.setWindowTitle("💡 Light / Spotlight (ពន្លឺចំហៀង & ភ្លើងគប់)")
        self.setModal(False)
        self.resize(370, 440)

        root = QVBoxLayout(self)
        root.setSpacing(8)

        from src.ui.theme import is_light_mode
        _light = is_light_mode()
        self._target_lbl = QLabel("Target: Light / Spotlight")
        self._target_lbl.setStyleSheet(f"font-weight: bold; color: {'#B45309' if _light else '#FBBF24'}; background: transparent;")
        root.addWidget(self._target_lbl)

        hint = QLabel("Tip: Drag on Canvas to move light position or aim the cone!")
        hint.setStyleSheet(f"color: {'#475569' if _light else '#94A3B8'}; font-size: 11px; background: transparent;")
        root.addWidget(hint)

        # 1-Click Presets (visual icon buttons for quick recognition)
        pre_box = QGroupBox("1-Click Presets (ជ្រើសរើសរហ័ស)")
        pre_lay = QHBoxLayout(pre_box)
        pre_lay.setSpacing(8)
        _pre_btn_style = (
            "QPushButton { background: #F1F5F9; border: 1px solid #CBD5E1; border-radius: 0px; padding: 4px; }"
            "QPushButton:hover { background: #FEF3C7; border-color: #D97706; }"
            "QPushButton:pressed { background: #FDE68A; border-color: #B45309; }"
            if _light else
            "QPushButton { background: #1E2430; border: 1px solid #3B4252; border-radius: 0px; padding: 4px; }"
            "QPushButton:hover { background: #2B3548; border-color: #FBBF24; }"
            "QPushButton:pressed { background: #172030; border-color: #FDE047; }"
        )
        for icon_kind, tip, preset in [
            ("campfire", "Campfire — Warm flickering firelight", ("campfire", "#FF8A3D", "#080D24", 0.82, 260.0, 360.0, 0.0, 1.0, 0.72, 0.25)),
            ("side_face", "Side Face — Directional warm spotlight", ("spotlight", "#FFB74D", "#0A102A", 0.85, 320.0, 85.0, 0.0, 0.95, 0.65, 0.05)),
            ("moonlight", "Moonlight — Cool night spotlight", ("spotlight", "#93C5FD", "#050A1E", 0.80, 380.0, 130.0, 45.0, 0.55, 0.80, 0.0)),
            ("god_rays", "3D Volumetric Rays — Overhead light beams (ពន្លឺ 3D ជៀសពីលើ)", ("god_rays", "#FFFFFF", "#05070C", 0.90, 900.0, 62.0, 90.0, 1.30, 0.78, 0.0)),
        ]:
            btn = QPushButton()
            btn.setFixedHeight(42)
            btn.setIcon(_make_light_icon(icon_kind, 28))
            btn.setIconSize(QSize(28, 28))
            btn.setToolTip(tip)
            btn.setStyleSheet(_pre_btn_style)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, pr=preset: self._apply_preset(*pr))
            pre_lay.addWidget(btn)
        root.addWidget(pre_box)

        # Sliders + Editable Input Boxes (MathSpinBox with < > scrub + typing)
        form_box = QGroupBox("🔆 Light Settings (អាចដាក់ Keyframe តាម Frame)")
        form = QFormLayout(form_box)
        self._sliders: dict[str, tuple[QSlider, MathSpinBox, float, str]] = {}
        specs = [
            ("ambient_darkness", "Darkness (ងងឹតជុំវិញ):", 0, 95, 95, 100.0, "%"),
            ("radius", "Radius (ទំហំពន្លឺ):", 10, 5000, 50000, 1.0, " px"),
            ("cone_angle", "Cone Angle (មុំពន្លឺ):", 5, 360, 360, 1.0, "°"),
            ("direction_deg", "Direction (ទិសដៅ):", -180, 180, 360, 1.0, "°"),
            ("intensity", "Intensity (កម្លាំង):", 0, 200, 300, 100.0, "%"),
            ("softness", "Softness (ភាពទន់):", 5, 100, 100, 100.0, "%"),
            ("edge_blur", "Edge Blur (ព្រិលគែមពន្លឺ):", 0, 150, 500, 1.0, " px"),
            ("flicker", "Fire Flicker (ញាក់ភ្លើង):", 0, 100, 100, 100.0, "%"),
            ("light_z", "3D Depth Z (ជម្រៅ 3D):", -300, 500, 1000, 1.0, " px"),
            ("volumetric_rays", "Light Rays (កាំពន្លឺ):", 0, 16, 24, 1.0, ""),
        ]
        for attr, lbl_txt, lo, sld_hi, spin_hi, scale, suf in specs:
            sld = QSlider(Qt.Orientation.Horizontal)
            sld.setRange(lo, sld_hi)
            spin = MathSpinBox()
            spin.setRange(lo, spin_hi)
            spin.setSuffix(suf)
            spin.setFixedWidth(84)

            def _on_sld(v: int, a=attr, sc=scale, sp=spin) -> None:
                if sp.value() != v:
                    sp.blockSignals(True)
                    sp.setValue(v)
                    sp.blockSignals(False)
                if not self._syncing:
                    self._set_prop(a, v / sc)

            def _on_spin(v: int, a=attr, sc=scale, sl=sld) -> None:
                clamped = max(sl.minimum(), min(sl.maximum(), v))
                if sl.value() != clamped:
                    sl.blockSignals(True)
                    sl.setValue(clamped)
                    sl.blockSignals(False)
                if not self._syncing:
                    self._set_prop(a, v / sc)

            sld.valueChanged.connect(_on_sld)
            spin.valueChanged.connect(_on_spin)
            row_w = QWidget()
            row_l = QHBoxLayout(row_w)
            row_l.setContentsMargins(0, 0, 0, 0)
            row_l.addWidget(sld, 1)
            row_l.addWidget(spin)
            self._sliders[attr] = (sld, spin, scale, suf)
            lbl_w = QWidget()
            lbl_l = QHBoxLayout(lbl_w)
            lbl_l.setContentsMargins(0, 0, 4, 0)
            lbl_l.setSpacing(5)
            ic_lbl = QLabel()
            ic_lbl.setPixmap(_make_light_icon(attr, 16).pixmap(16, 16))
            ic_lbl.setFixedSize(16, 16)
            lbl_l.addWidget(ic_lbl)
            lbl_l.addWidget(QLabel(lbl_txt))
            form.addRow(lbl_w, row_w)

        self._col_btn = QPushButton("#FFB74D")
        self._col_btn.clicked.connect(self._pick_color)
        col_lbl_w = QWidget()
        col_lbl_l = QHBoxLayout(col_lbl_w)
        col_lbl_l.setContentsMargins(0, 0, 4, 0)
        col_lbl_l.setSpacing(5)
        col_ic = QLabel()
        col_ic.setPixmap(_make_light_icon("light_color", 16).pixmap(16, 16))
        col_ic.setFixedSize(16, 16)
        col_lbl_l.addWidget(col_ic)
        col_lbl_l.addWidget(QLabel("Light Color (ពណ៌ពន្លឺ):"))
        form.addRow(col_lbl_w, self._col_btn)
        root.addWidget(form_box)

        bot = QHBoxLayout()
        new_btn = QPushButton("New Light")
        new_btn.setIcon(_make_light_icon("new_light", 16))
        new_btn.setIconSize(QSize(16, 16))
        new_btn.clicked.connect(self._create_light_layer)
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.close)
        bot.addWidget(new_btn)
        bot.addStretch()
        bot.addWidget(close_btn)
        root.addLayout(bot)

        self._state.selection_changed.connect(self.sync_from_layer)
        self._state.document_changed.connect(self.sync_from_layer)
        self._state.frame_changed.connect(lambda _f: self.sync_from_layer())
        self.sync_from_layer()

    def _target_layer(self) -> LightLayer | None:
        lyr = self._state.get_selected_layer()
        if isinstance(lyr, LightLayer):
            return lyr
        def _find_light(items):
            for it in reversed(items):
                if isinstance(it, LightLayer):
                    return it
                ch = getattr(it, "children", None)
                if ch:
                    sub = _find_light(ch)
                    if sub is not None:
                        return sub
            return None
        return _find_light(self._state.doc.layers)

    def _create_light_layer(self) -> LightLayer:
        doc = self._state.doc
        n = sum(1 for l in doc.layers if isinstance(l, LightLayer)) + 1
        lyr = LightLayer(
            name=f"💡 Light {n}" if n > 1 else "💡 Light / Spotlight",
            light_x=doc.width * 0.42,
            light_y=doc.height * 0.50,
        )
        doc.layers.append(lyr)
        self._state.select_layer(lyr.id)
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()
        return lyr

    def ensure_layer(self) -> LightLayer:
        return self._target_layer() or self._create_light_layer()

    def _set_prop(self, attr: str, value) -> None:
        if self._syncing:
            return
        lyr = self.ensure_layer()
        f = int(self._state.current_frame)
        trk = lyr.tracks.get(attr)
        if f > 0 or (trk is not None and trk.keyframes):
            base_val = getattr(lyr, attr, 0.0)
            if trk is None:
                trk = KeyframeTrack(attr, base_val)
                lyr.tracks[attr] = trk
            if f > 0 and not trk.keyframes:
                trk.set_keyframe(0, base_val, InterpolationType.SMOOTH)
            trk.set_keyframe(f, value, InterpolationType.SMOOTH)
            if f == 0:
                setattr(lyr, attr, value)
        else:
            setattr(lyr, attr, value)
        self._state.scene_dirty.emit()

    def _apply_preset(
        self,
        style: str,
        lcol: str,
        acol: str,
        dark: float,
        rad: float,
        cone: float,
        dir_deg: float,
        inten: float,
        soft: float,
        flick: float,
    ) -> None:
        own_tx = self._state.begin_undo_transaction(f"Light Preset: {style}")
        lyr = self.ensure_layer()
        lyr.light_style = style
        lyr.light_color = lcol
        lyr.ambient_color = acol
        lyr.flicker = flick
        if style == "god_rays":
            self._set_prop("light_x", float(self._state.doc.width) * 0.5)
            self._set_prop("light_y", -24.0)
            self._set_prop("light_z", 140.0)
            self._set_prop("volumetric_rays", 7.0)
        for attr, val in (
            ("ambient_darkness", dark),
            ("radius", rad),
            ("cone_angle", cone),
            ("direction_deg", dir_deg),
            ("intensity", inten),
            ("softness", soft),
        ):
            self._set_prop(attr, val)
        if own_tx:
            self._state.commit_undo_transaction()
        self.sync_from_layer()
        self._state.scene_dirty.emit()

    def _pick_color(self) -> None:
        lyr = self.ensure_layer()
        c = QColorDialog.getColor(QColor(lyr.light_color), self, "Select Light Color")
        if c.isValid():
            lyr.light_color = c.name()
            self.sync_from_layer()
            self._state.scene_dirty.emit()

    def sync_from_layer(self) -> None:
        lyr = self._target_layer()
        self._syncing = True
        try:
            if lyr is None:
                self._target_lbl.setText("Target: Adjust any slider or preset to create Light")
                return
            self._target_lbl.setText(f"Target: {lyr.name}")
            f = float(self._state.current_frame)
            for attr, (sld, spin, scale, _suf) in self._sliders.items():
                trk = lyr.tracks.get(attr)
                val = float(evaluate_track(trk, f)) if (trk is not None and trk.keyframes) else float(getattr(lyr, attr, 0.0))
                iv = int(round(val * scale))
                sld.setValue(iv)
                spin.setValue(iv)
            qc = QColor(lyr.light_color)
            if not qc.isValid():
                qc = QColor("#FFB74D")
            lum = 0.299 * qc.red() + 0.587 * qc.green() + 0.114 * qc.blue()
            fg_col = "#111827" if lum > 140 else "#FFFFFF"
            self._col_btn.setText(lyr.light_color)
            self._col_btn.setStyleSheet(f"background: {qc.name()}; color: {fg_col}; font-weight: bold;")
        finally:
            self._syncing = False
