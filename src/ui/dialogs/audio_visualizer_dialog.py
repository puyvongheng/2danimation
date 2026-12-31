from __future__ import annotations

import uuid
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.core.model.document import AudioTrack
from src.core.model.layers import AudioVisualizerLayer
from src.engine.audio import extract_audio_spectrum
from src.state.studio_state import StudioState
from src.ui.components.spinner import MathDoubleSpinBox as QDoubleSpinBox, MathSpinBox as QSpinBox


def _make_audio_vis_icon(kind: str, size: int = 24) -> QIcon:
    """Create crisp vector icons for Audio Visualizer styles and actions."""
    import math

    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    s = float(size)
    cx, cy = s * 0.5, s * 0.5

    if kind == "circle":
        # Radial spectrum ring with bars radiating outward
        p.setPen(QPen(QColor("#38BDF8"), max(1.2, s * 0.06)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        r_in = s * 0.22
        p.drawEllipse(QPointF(cx, cy), r_in, r_in)
        bar_lens = (0.14, 0.22, 0.11, 0.24, 0.16, 0.20, 0.12, 0.23, 0.15, 0.19, 0.10, 0.21)
        for i, bl in enumerate(bar_lens):
            ang = (i / len(bar_lens)) * math.tau - math.pi * 0.5
            x1 = cx + math.cos(ang) * (r_in + s * 0.03)
            y1 = cy + math.sin(ang) * (r_in + s * 0.03)
            x2 = cx + math.cos(ang) * (r_in + s * (0.04 + bl))
            y2 = cy + math.sin(ang) * (r_in + s * (0.04 + bl))
            col = QColor("#38BDF8") if i % 2 == 0 else QColor("#A78BFA")
            p.setPen(QPen(col, max(1.4, s * 0.075), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
    elif kind == "bars":
        # Vertical equalizer bars with cyan-to-violet gradient
        heights = (0.35, 0.68, 0.85, 0.52, 0.76, 0.40)
        bw = s * 0.10
        gap = s * 0.045
        start_x = (s - (len(heights) * bw + (len(heights) - 1) * gap)) * 0.5
        lg = QLinearGradient(0.0, s * 0.86, 0.0, s * 0.12)
        lg.setColorAt(0.0, QColor("#38BDF8"))
        lg.setColorAt(0.6, QColor("#818CF8"))
        lg.setColorAt(1.0, QColor("#F472B6"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(lg)
        for i, h in enumerate(heights):
            bh = s * 0.74 * h
            bx = start_x + i * (bw + gap)
            p.drawRoundedRect(QRectF(bx, s * 0.86 - bh, bw, bh), bw * 0.35, bw * 0.35)
    elif kind == "mirror":
        # Mirrored up-and-down equalizer bars
        heights = (0.28, 0.62, 0.88, 0.48, 0.74, 0.34)
        bw = s * 0.10
        gap = s * 0.045
        start_x = (s - (len(heights) * bw + (len(heights) - 1) * gap)) * 0.5
        p.setPen(QPen(QColor("#64748B"), max(1.0, s * 0.04)))
        p.drawLine(QPointF(s * 0.08, cy), QPointF(s * 0.92, cy))
        p.setPen(Qt.PenStyle.NoPen)
        for i, h in enumerate(heights):
            bh = s * 0.38 * h
            bx = start_x + i * (bw + gap)
            p.setBrush(QColor("#38BDF8"))
            p.drawRoundedRect(QRectF(bx, cy - bh, bw, bh), bw * 0.3, bw * 0.3)
            p.setBrush(QColor("#A78BFA"))
            p.drawRoundedRect(QRectF(bx, cy + s * 0.02, bw, bh), bw * 0.3, bw * 0.3)
    elif kind == "wave":
        # Smooth glowing audio waveform
        path = QPainterPath()
        pts = [
            (0.08, 0.52), (0.20, 0.24), (0.34, 0.76), (0.48, 0.16),
            (0.62, 0.82), (0.76, 0.30), (0.92, 0.50),
        ]
        path.moveTo(s * pts[0][0], s * pts[0][1])
        for i in range(1, len(pts)):
            px0, py0 = pts[i - 1]
            px1, py1 = pts[i]
            mx = (px0 + px1) * 0.5
            path.cubicTo(s * mx, s * py0, s * mx, s * py1, s * px1, s * py1)
        p.setPen(QPen(QColor(56, 189, 248, 90), max(3.0, s * 0.16), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        p.setPen(QPen(QColor("#38BDF8"), max(1.5, s * 0.08), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
    elif kind == "stars":
        # Pulsing beat stars
        def _star(sx: float, sy: float, sr: float, col: str) -> None:
            st = QPainterPath()
            st.moveTo(sx, sy - sr)
            st.quadTo(sx, sy, sx + sr, sy)
            st.quadTo(sx, sy, sx, sy + sr)
            st.quadTo(sx, sy, sx - sr, sy)
            st.quadTo(sx, sy, sx, sy - sr)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(col))
            p.drawPath(st)

        _star(s * 0.42, s * 0.48, s * 0.30, "#FBBF24")
        _star(s * 0.74, s * 0.28, s * 0.18, "#38BDF8")
        _star(s * 0.72, s * 0.74, s * 0.16, "#F472B6")
    elif kind == "children":
        # Stacked child layers bouncing to beat
        p.setPen(QPen(QColor("#CBD5E1"), max(1.0, s * 0.05)))
        p.setBrush(QColor("#475569"))
        p.drawRoundedRect(QRectF(s * 0.16, s * 0.56, s * 0.52, s * 0.28), s * 0.08, s * 0.08)
        p.setBrush(QColor("#38BDF8"))
        p.drawRoundedRect(QRectF(s * 0.28, s * 0.22, s * 0.56, s * 0.34), s * 0.08, s * 0.08)
        p.setPen(QPen(QColor("#FBBF24"), max(1.4, s * 0.07), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(s * 0.56, s * 0.10), QPointF(s * 0.56, s * 0.20))
    elif kind == "song":
        # Music note icon
        p.setPen(QPen(QColor("#38BDF8"), max(1.5, s * 0.09), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(s * 0.38, s * 0.72), QPointF(s * 0.38, s * 0.24))
        p.drawLine(QPointF(s * 0.76, s * 0.64), QPointF(s * 0.76, s * 0.18))
        p.drawLine(QPointF(s * 0.38, s * 0.24), QPointF(s * 0.76, s * 0.18))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#38BDF8"))
        p.drawEllipse(QRectF(s * 0.18, s * 0.62, s * 0.24, s * 0.20))
        p.drawEllipse(QRectF(s * 0.56, s * 0.54, s * 0.24, s * 0.20))
    elif kind == "fit_timeline":
        # Horizontal expand-to-fit timeline arrows
        p.setPen(QPen(QColor("#34D399"), max(1.4, s * 0.085), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(s * 0.14, s * 0.22), QPointF(s * 0.14, s * 0.78))
        p.drawLine(QPointF(s * 0.86, s * 0.22), QPointF(s * 0.86, s * 0.78))
        p.drawLine(QPointF(s * 0.24, cy), QPointF(s * 0.76, cy))
        p.drawLine(QPointF(s * 0.34, s * 0.36), QPointF(s * 0.22, cy))
        p.drawLine(QPointF(s * 0.34, s * 0.64), QPointF(s * 0.22, cy))
        p.drawLine(QPointF(s * 0.66, s * 0.36), QPointF(s * 0.78, cy))
        p.drawLine(QPointF(s * 0.66, s * 0.64), QPointF(s * 0.78, cy))
    elif kind == "bind":
        # Link / bone bind icon with plus
        p.setPen(QPen(QColor("#FBBF24"), max(1.5, s * 0.09), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(s * 0.14, s * 0.32, s * 0.42, s * 0.36), s * 0.16, s * 0.16)
        p.drawRoundedRect(QRectF(s * 0.44, s * 0.32, s * 0.42, s * 0.36), s * 0.16, s * 0.16)
    elif kind == "remove":
        p.setPen(QPen(QColor("#F87171"), max(1.6, s * 0.11), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(s * 0.24, s * 0.24), QPointF(s * 0.76, s * 0.76))
        p.drawLine(QPointF(s * 0.76, s * 0.24), QPointF(s * 0.24, s * 0.76))

    p.end()
    return QIcon(pm)


class AudioVisualizerDialog(QDialog):
    """Settings & Song Picker dialog for AudioVisualizerLayer (Audio Spectrum)."""

    def __init__(self, state: StudioState, layer: AudioVisualizerLayer, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._layer = layer
        self.setWindowTitle(f"Audio Spectrum / Visualizer — {layer.name}")
        self.resize(440, 520)

        root = QVBoxLayout(self)
        form = QFormLayout()

        # Song Picker
        song_row = QHBoxLayout()
        self._song_lbl = QLabel()
        self._song_lbl.setWordWrap(True)
        pick_btn = QPushButton("Select Song...")
        pick_btn.setIcon(_make_audio_vis_icon("song", 16))
        pick_btn.setIconSize(QSize(16, 16))
        pick_btn.clicked.connect(self._pick_song)
        song_row.addWidget(self._song_lbl, stretch=1)
        song_row.addWidget(pick_btn)
        form.addRow("Audio / Song:", song_row)

        from src.ui.theme import is_light_mode
        _av_acc = "#0369A1" if is_light_mode() else "#38BDF8"
        dur_row = QHBoxLayout()
        self._dur_lbl = QLabel()
        self._dur_lbl.setStyleSheet(f"color: {_av_acc}; font-weight: bold;")
        self._fit_btn = QPushButton("Fit Timeline")
        self._fit_btn.setIcon(_make_audio_vis_icon("fit_timeline", 16))
        self._fit_btn.setIconSize(QSize(16, 16))
        self._fit_btn.setToolTip("Set project Total Frames to match the song's duration")
        self._fit_btn.clicked.connect(self._fit_timeline_to_song)
        dur_row.addWidget(self._dur_lbl, stretch=1)
        dur_row.addWidget(self._fit_btn)
        form.addRow("Song Length:", dur_row)
        self._sync_song_labels()

        # Style (visual icon toggle buttons for instant recognition)
        style_row = QHBoxLayout()
        style_row.setSpacing(5)
        self._style_group = QButtonGroup(self)
        self._style_group.setExclusive(True)
        self._style_btns: dict[str, QPushButton] = {}
        from src.ui.theme import is_light_mode
        _lt = is_light_mode()
        _vis_btn_style = (
            "QPushButton { background: #F1F5F9; border: 1px solid #CBD5E1; border-radius: 0px; padding: 3px; }"
            "QPushButton:hover { background: #E2E8F0; border-color: #0284C7; }"
            "QPushButton:checked { background: #DBEAFE; border: 2px solid #0284C7; }"
            if _lt else
            "QPushButton { background: #1E2430; border: 1px solid #3B4252; border-radius: 0px; padding: 3px; }"
            "QPushButton:hover { background: #2B3548; border-color: #38BDF8; }"
            "QPushButton:checked { background: #16324A; border: 2px solid #38BDF8; }"
        )
        for key, tip in [
            ("circle", "Circle (Radial Spectrum)"),
            ("bars", "Bars (Vertical Equalizer)"),
            ("mirror", "Mirror Bars"),
            ("wave", "Wave (Smooth Curve)"),
            ("stars", "Beat Stars (ផ្កាយតូចញ៉ាក់តាមភ្លេង)"),
            ("children", "Child Layers (ញ៉ាក់ Layer ខាងក្នុង)"),
        ]:
            sb = QPushButton()
            sb.setCheckable(True)
            sb.setFixedSize(44, 34)
            sb.setIcon(_make_audio_vis_icon(key, 24))
            sb.setIconSize(QSize(24, 24))
            sb.setToolTip(tip)
            sb.setStyleSheet(_vis_btn_style)
            sb.setCursor(Qt.CursorShape.PointingHandCursor)
            sb.setChecked(layer.vis_style == key)
            sb.clicked.connect(lambda _chk=False, k=key: self._set_attr("vis_style", k))
            self._style_group.addButton(sb)
            self._style_btns[key] = sb
            style_row.addWidget(sb)
        style_row.addStretch()
        form.addRow("Visualizer Style:", style_row)

        def _spin_int(val: int, lo: int, hi: int, attr: str, suffix: str = "") -> QSpinBox:
            sp = QSpinBox()
            sp.setRange(lo, hi)
            sp.setValue(int(val))
            if suffix:
                sp.setSuffix(suffix)
            sp.valueChanged.connect(lambda v, a=attr: self._set_attr(a, int(v)))
            return sp

        def _spin_flt(val: float, lo: float, hi: float, step: float, attr: str, suffix: str = "") -> QDoubleSpinBox:
            sp = QDoubleSpinBox()
            sp.setRange(lo, hi)
            sp.setSingleStep(step)
            sp.setDecimals(2)
            sp.setValue(float(val))
            if suffix:
                sp.setSuffix(suffix)
            sp.valueChanged.connect(lambda v, a=attr: self._set_attr(a, float(v)))
            return sp

        form.addRow("Bar Count:", _spin_int(layer.bar_count, 8, 180, "bar_count"))
        form.addRow("Circle Radius:", _spin_flt(layer.radius, 20.0, 600.0, 5.0, "radius", " px"))
        form.addRow("Bar Width:", _spin_flt(layer.bar_width, 1.5, 32.0, 0.5, "bar_width", " px"))
        form.addRow("Bar Max Height:", _spin_flt(layer.bar_height, 10.0, 500.0, 5.0, "bar_height", " px"))
        form.addRow("Sensitivity (Gain):", _spin_flt(layer.sensitivity, 0.2, 5.0, 0.1, "sensitivity", " x"))
        form.addRow("Smoothing:", _spin_flt(layer.smoothing, 0.0, 0.95, 0.05, "smoothing"))
        form.addRow("Spin Speed:", _spin_flt(layer.rotation_speed, -10.0, 10.0, 0.25, "rotation_speed", " °/f"))
        form.addRow("Start Frame:", _spin_int(layer.start_frame, 0, max(0, state.doc.total_frames - 1), "start_frame"))

        # Colors
        col_row = QHBoxLayout()
        self._c1_btn = QPushButton("Base Color")
        self._c2_btn = QPushButton("Tip Color")
        self._sync_color_btns()
        self._c1_btn.clicked.connect(lambda: self._pick_color("color"))
        self._c2_btn.clicked.connect(lambda: self._pick_color("color2"))
        col_row.addWidget(self._c1_btn)
        col_row.addWidget(self._c2_btn)
        form.addRow("Colors:", col_row)

        # Toggles
        for lbl, attr in [
            ("Gradient Color", "gradient_enabled"),
            ("Outer Glow", "glow_enabled"),
            ("Mirror Symmetry", "mirror_symmetry"),
            ("Show Time (mm:ss) on Canvas", "show_time_on_canvas"),
        ]:
            chk = QCheckBox(lbl)
            chk.setChecked(bool(getattr(layer, attr, True)))
            chk.toggled.connect(lambda c, a=attr: self._set_attr(a, bool(c)))
            form.addRow(chk)

        root.addLayout(form)

        # Bone Beat Binding (ភ្ជាប់ឆ្អឹងឱ្យញ៉ាក់តាមភ្លេង)
        from src.core.model.layers import BoneLayer
        bind_hdr = QLabel("Bone Beat Binding (ភ្ជាប់ឆ្អឹងញ៉ាក់តាមភ្លេង):")
        bind_hdr.setStyleSheet(f"font-weight: bold; color: {_av_acc}; margin-top: 6px;")
        root.addWidget(bind_hdr)

        bind_ctrl = QHBoxLayout()
        self._bone_cb = QComboBox()
        def _collect_bones(items) -> None:
            for it in items:
                if isinstance(it, BoneLayer):
                    for bn in it.bones:
                        self._bone_cb.addItem(f"{it.name} → {bn.name}", (it.id, bn.id))
                if getattr(it, "children", None):
                    _collect_bones(it.children)
        _collect_bones(state.doc.layers)
        if self._bone_cb.count() == 0:
            self._bone_cb.addItem("(No bones in scene)", None)

        self._band_cb = QComboBox()
        for lbl, key in [("Bass", "bass"), ("Mid", "mid"), ("Treble", "treble"), ("All", "all")]:
            self._band_cb.addItem(lbl, key)

        self._mode_cb = QComboBox()
        for lbl, key in [("Tap", "tap"), ("Bounce", "bounce"), ("Sway", "sway")]:
            self._mode_cb.addItem(lbl, key)

        self._amt_spin = QDoubleSpinBox()
        self._amt_spin.setRange(-90.0, 90.0)
        self._amt_spin.setSingleStep(5.0)
        self._amt_spin.setValue(25.0)
        self._amt_spin.setSuffix("°")
        self._amt_spin.setFixedWidth(74)

        add_bind_btn = QPushButton("Bind")
        add_bind_btn.setIcon(_make_audio_vis_icon("bind", 16))
        add_bind_btn.setIconSize(QSize(16, 16))
        add_bind_btn.setToolTip("Bind selected bone to audio beat")
        add_bind_btn.clicked.connect(self._add_bone_binding)
        bind_ctrl.addWidget(self._bone_cb, stretch=2)
        bind_ctrl.addWidget(self._band_cb)
        bind_ctrl.addWidget(self._mode_cb)
        bind_ctrl.addWidget(self._amt_spin)
        bind_ctrl.addWidget(add_bind_btn)
        root.addLayout(bind_ctrl)

        self._binds_box = QVBoxLayout()
        root.addLayout(self._binds_box)
        self._refresh_bone_bindings()

        close_btn = QPushButton("Done")
        close_btn.clicked.connect(self.accept)
        root.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)

    def _set_attr(self, attr: str, val) -> None:
        own_tx = self._state.begin_undo_transaction("Edit Audio Visualizer")
        setattr(self._layer, attr, val)
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()

    def _set_binding_field(self, bind: dict, key: str, val) -> None:
        own_tx = self._state.begin_undo_transaction("Edit Audio Bone Binding")
        bind[key] = val
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()

    def _add_bone_binding(self) -> None:
        data = self._bone_cb.currentData()
        if not data:
            return
        bl_id, b_id = data
        own_tx = self._state.begin_undo_transaction("Add Audio Bone Binding")
        self._layer.bone_bindings.append({
            "bone_layer_id": bl_id,
            "bone_id": b_id,
            "band": str(self._band_cb.currentData() or "bass"),
            "mode": str(self._mode_cb.currentData() or "tap"),
            "amount": float(self._amt_spin.value()),
        })
        if own_tx:
            self._state.commit_undo_transaction()
        self._refresh_bone_bindings()
        self._state.scene_dirty.emit()

    def _remove_bone_binding(self, idx: int) -> None:
        if 0 <= idx < len(self._layer.bone_bindings):
            own_tx = self._state.begin_undo_transaction("Remove Audio Bone Binding")
            self._layer.bone_bindings.pop(idx)
            if own_tx:
                self._state.commit_undo_transaction()
            self._refresh_bone_bindings()
            self._state.scene_dirty.emit()

    def _refresh_bone_bindings(self) -> None:
        while self._binds_box.count():
            it = self._binds_box.takeAt(0)
            if it.widget() is not None:
                it.widget().deleteLater()
        for idx, b in enumerate(self._layer.bone_bindings):
            bl = self._state.doc.find_layer(b.get("bone_layer_id", ""))
            bn = bl.get_bone(b.get("bone_id", "")) if bl is not None and hasattr(bl, "get_bone") else None
            b_name = bn.name if bn is not None else b.get("bone_id", "Bone")
            rw = QWidget()
            rl = QHBoxLayout(rw)
            rl.setContentsMargins(0, 1, 0, 1)
            rl.setSpacing(4)
            lbl = QLabel(f"🦴 {b_name}")
            lbl.setMinimumWidth(72)

            band_cb = QComboBox()
            for b_lbl, b_key in [("Bass", "bass"), ("Mid", "mid"), ("Treble", "treble"), ("All", "all")]:
                band_cb.addItem(b_lbl, b_key)
            bi = band_cb.findData(b.get("band", "bass"))
            if bi >= 0:
                band_cb.setCurrentIndex(bi)
            band_cb.currentIndexChanged.connect(
                lambda _i, bind=b, cb=band_cb: self._set_binding_field(bind, "band", str(cb.currentData() or "bass"))
            )

            mode_cb = QComboBox()
            for m_lbl, m_key in [("Tap", "tap"), ("Bounce", "bounce"), ("Sway", "sway")]:
                mode_cb.addItem(m_lbl, m_key)
            mi = mode_cb.findData(b.get("mode", "tap"))
            if mi >= 0:
                mode_cb.setCurrentIndex(mi)
            mode_cb.currentIndexChanged.connect(
                lambda _i, bind=b, cb=mode_cb: self._set_binding_field(bind, "mode", str(cb.currentData() or "tap"))
            )

            amt_sp = QDoubleSpinBox()
            amt_sp.setRange(-90.0, 90.0)
            amt_sp.setSingleStep(5.0)
            amt_sp.setValue(float(b.get("amount", 25.0)))
            amt_sp.setSuffix("°")
            amt_sp.setFixedWidth(70)
            amt_sp.valueChanged.connect(
                lambda v, bind=b: self._set_binding_field(bind, "amount", float(v))
            )

            rm = QPushButton()
            rm.setFixedSize(26, 24)
            rm.setIcon(_make_audio_vis_icon("remove", 14))
            rm.setIconSize(QSize(14, 14))
            rm.setToolTip("Remove bone beat binding")
            rm.clicked.connect(lambda _c=False, i=idx: self._remove_bone_binding(i))
            rl.addWidget(lbl, stretch=1)
            rl.addWidget(band_cb)
            rl.addWidget(mode_cb)
            rl.addWidget(amt_sp)
            rl.addWidget(rm)
            self._binds_box.addWidget(rw)

    def _sync_color_btns(self) -> None:
        for btn, col_str in ((self._c1_btn, self._layer.color), (self._c2_btn, self._layer.color2)):
            qc = QColor(col_str)
            if not qc.isValid():
                qc = QColor("#38BDF8")
            lum = 0.299 * qc.red() + 0.587 * qc.green() + 0.114 * qc.blue()
            fg = "#111827" if lum > 140 else "#FFFFFF"
            btn.setStyleSheet(f"background:{qc.name()}; color:{fg}; font-weight:bold; padding:4px 10px;")

    def _pick_color(self, attr: str) -> None:
        cur = getattr(self._layer, attr, "#FFFFFF")
        qc = QColor(cur)
        c = QColorDialog.getColor(qc if qc.isValid() else QColor("#FFFFFF"), self, "Select Visualizer Color")
        if c.isValid():
            own_tx = self._state.begin_undo_transaction("Pick Visualizer Color")
            setattr(self._layer, attr, c.name())
            if own_tx:
                self._state.commit_undo_transaction()
            self._sync_color_btns()
            self._state.scene_dirty.emit()

    def _sync_song_labels(self) -> None:
        if not self._layer.audio_path:
            self._song_lbl.setText("No song selected")
            self._dur_lbl.setText("00:00 (0.00 min • 0 frames)")
            self._fit_btn.setEnabled(False)
            return
        n_frames = len(self._layer.spectrum_frames)
        fps = max(1, int(self._state.doc.fps))
        sec_f = n_frames / float(fps)
        tot_s = int(round(sec_f))
        h, rem = divmod(tot_s, 3600)
        m, s = divmod(rem, 60)
        mmss = f"{h:02d}:{m:02d}:{s:02d}" if h > 0 else f"{m:02d}:{s:02d}"
        self._song_lbl.setText(Path(self._layer.audio_path).name)
        self._dur_lbl.setText(f"{mmss}  ({sec_f / 60.0:.2f} min • {n_frames:,} frames @ {fps} fps)")
        self._fit_btn.setEnabled(n_frames > 0)

    def _fit_timeline_to_song(self) -> None:
        n_frames = len(self._layer.spectrum_frames)
        if n_frames > 0:
            self._state.doc.total_frames = max(12, int(self._layer.start_frame) + n_frames)
            self._layer.clip_start_frame = int(self._layer.start_frame)
            self._layer.clip_end_frame = self._state.doc.total_frames - 1
            self._state.document_changed.emit()
            self._state.scene_dirty.emit()

    def _pick_song(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Song / Audio File",
            "",
            "Audio/Video (*.mp3 *.wav *.m4a *.aac *.ogg *.flac *.mp4);;All Files (*)",
        )
        if not path:
            return
        fps = max(1, int(self._state.doc.fps))
        bands, peaks = extract_audio_spectrum(path, fps=fps, num_bands=64)
        self._layer.audio_path = path
        self._layer.spectrum_frames = bands
        self._sync_song_labels()

        # Also add/update an AudioTrack so the music plays during playback & export
        existing = next((t for t in self._state.doc.audio_tracks if t.file_path == path), None)
        if existing is None:
            existing = AudioTrack(
                id=f"vis_{uuid.uuid4().hex[:6]}",
                name=Path(path).stem,
                file_path=path,
                start_frame=self._layer.start_frame,
                category="bg",
                waveform_peaks=peaks,
            )
            self._state.doc.audio_tracks.insert(0, existing)
        self._layer.audio_track_id = existing.id
        self._layer.clip_start_frame = int(self._layer.start_frame)
        self._layer.clip_end_frame = min(
            max(0, self._state.doc.total_frames - 1),
            int(self._layer.start_frame) + max(12, len(bands) - 1),
        )
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()
