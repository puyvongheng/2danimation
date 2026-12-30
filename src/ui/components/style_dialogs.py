from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from src.core.model.types import ShapeStyle
from src.state.studio_state import StudioState
from src.ui.icons import get_all_brush_entries


class _BrushStrokePreview(QWidget):
    """Live S-curve preview strip inside Moho-style Brush Settings dialog."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(68)
        self.preset_id: str = "none"
        self.spacing: float = 0.30
        self.stroke_color: str = "#0F172A"
        self.jitter_angle: float = 0.0
        self.size_amp: float = 0.0
        self.align_to_curve: bool = True

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            p.fillRect(self.rect(), QColor("#FFFFFF"))
            p.setPen(QPen(QColor("#334155"), 1.0))
            p.drawRect(self.rect().adjusted(0, 0, -1, -1))

            w, h = float(self.width()), float(self.height())
            path = QPainterPath(QPointF(24.0, h * 0.35))
            path.cubicTo(
                QPointF(w * 0.30, h * 0.92),
                QPointF(w * 0.65, h * 0.08),
                QPointF(w - 24.0, h * 0.52),
            )
            col = QColor(self.stroke_color or "#0F172A")
            if self.preset_id in ("none", "", "solid"):
                p.setPen(QPen(col, 6.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(path)
            elif self.preset_id.startswith("abr:"):
                from src.engine.renderer import _get_abr_tinted_qimage
                stamp = _get_abr_tinted_qimage(self.preset_id, col.red(), col.green(), col.blue())
                path_len = max(40.0, path.length())
                base_sz = 34.0
                step_px = max(6.0, base_sz * max(0.18, self.spacing))
                n = max(8, min(70, int(path_len / step_px)))
                aspect = (stamp.height() / float(max(1, stamp.width()))) if stamp is not None else 1.0
                align_curve = bool(getattr(self, "align_to_curve", True))
                for i in range(n + 1):
                    t = i / float(n)
                    pt = path.pointAtPercent(t)
                    taper = math.sin(t * math.pi)
                    sw = max(8.0, base_sz * (0.45 + 0.55 * taper))
                    sh = max(6.0, sw * aspect)
                    if stamp is not None:
                        p.save()
                        try:
                            p.translate(pt)
                            jit = (((i * 37) % 19) - 9) * (self.jitter_angle / 9.0) if self.jitter_angle > 0 else 0.0
                            p.rotate((-path.angleAtPercent(t) if align_curve else 0.0) + jit)
                            p.setOpacity(0.82)
                            p.drawImage(QRectF(-sw * 0.5, -sh * 0.5, sw, sh), stamp)
                        finally:
                            p.restore()
                    else:
                        p.setPen(Qt.PenStyle.NoPen)
                        p.setBrush(QBrush(col))
                        p.drawEllipse(pt, sw * 0.3, sw * 0.3)
            else:
                from src.core.math.vec2 import Vec2
                from src.core.model.shapes import VectorPath, VectorPoint
                from src.engine.renderer import _draw_variable_brush_stroke
                pts = []
                for i in range(9):
                    t = i / 8.0
                    qpt = path.pointAtPercent(t)
                    taper = 0.4 + 0.9 * math.sin(t * math.pi)
                    pts.append(VectorPoint(Vec2(qpt.x(), qpt.y()), width=taper))
                st = ShapeStyle(
                    fill_enabled=False,
                    stroke_enabled=True,
                    stroke_color=self.stroke_color or "#0F172A",
                    stroke_width=8.0,
                    brush_preset=self.preset_id,
                )
                _draw_variable_brush_stroke(p, VectorPath(points=pts, style=st, closed=False), None, None, None, 0.0)
        finally:
            if p.isActive():
                p.end()


_BRUSH_CATEGORIES = [
    ("Recent", "Recent"),
    ("Pencils", "Pencils"),
    ("Pens", "Pens"),
    ("Inks", "Inks"),
    ("Markers", "Markers"),
    ("Pastels", "Pastels"),
    ("Oils", "Oils"),
    ("Paints", "Paints"),
    ("Gouache", "Gouache"),
    ("Watercolors", "Watercolors"),
    ("Charcoals", "Charcoals"),
    ("Basics", "Basics"),
    ("Lettering", "Lettering"),
]


def _classify_brush(pid: str, lbl: str) -> str:
    txt = f"{pid} {lbl}".lower()
    if "pencil" in txt or "sketch" in txt or "bruny" in txt:
        return "Pencils"
    if "pen" in txt or "jaegar" in txt or "fine" in txt:
        return "Pens"
    if "ink" in txt or "sanderling" in txt or "shearwater" in txt or "swift" in txt:
        return "Inks"
    if "marker" in txt or "chisel" in txt:
        return "Markers"
    if "pastel" in txt or "chalk" in txt or "mintbush" in txt:
        return "Pastels"
    if "oil" in txt or "kombu" in txt:
        return "Oils"
    if "paint" in txt or "brush" in txt or "scallop" in txt:
        return "Paints"
    if "gouache" in txt:
        return "Gouache"
    if "water" in txt or "wash" in txt:
        return "Watercolors"
    if "charcoal" in txt or "chunky" in txt or "trevallyn" in txt or "grain" in txt:
        return "Charcoals"
    if "letter" in txt or "callig" in txt:
        return "Lettering"
    return "Basics"


class BrushSettingsDialog(QDialog):
    """Moho-style Brush Settings dialog with categorized brush library & live preview."""

    def __init__(self, state: StudioState, style: ShapeStyle | None = None, parent: QWidget | None = None, target: str = "stroke") -> None:
        super().__init__(parent)
        self._state = state
        self._style = style
        self._target = target
        if target == "fill":
            self._selected_id = getattr(style, "fill_brush_preset", "none") if style is not None else getattr(state, "active_fill_brush_preset", "none")
            self.setWindowTitle("Fill Brush Settings")
        else:
            self._selected_id = style.brush_preset if style is not None else state.brush_preset
            self.setWindowTitle("Brush Settings")
        self.resize(680, 590)

        root = QVBoxLayout(self)
        root.setSpacing(8)

        lib_row = QHBoxLayout()
        lib_row.setSpacing(6)
        self._cat_btns: dict[str, QPushButton] = {}
        cat_panel = QWidget()
        cat_panel.setFixedWidth(115)
        cat_lay = QVBoxLayout(cat_panel)
        cat_lay.setContentsMargins(0, 0, 0, 0)
        cat_lay.setSpacing(2)
        from src.ui.theme import is_light_mode
        _lt = is_light_mode()
        _cat_css = (
            "QPushButton { text-align: left; padding: 4px 8px; border-radius: 0px; background: #FFFFFF; color: #0F172A; border: 1px solid #CBD5E1; font-size: 11px; }"
            "QPushButton:hover { background: #F1F5F9; }"
            "QPushButton:checked { background: #2563EB; color: #FFFFFF; border-color: #1D4ED8; font-weight: bold; }"
            if _lt else
            "QPushButton { text-align: left; padding: 4px 8px; border-radius: 0px; background: #23262E; color: #D1D5DB; border: 1px solid #374151; font-size: 11px; }"
            "QPushButton:hover { background: #2D3340; }"
            "QPushButton:checked { background: #2563EB; color: #FFFFFF; border-color: #3B82F6; font-weight: bold; }"
        )
        for cid, clbl in _BRUSH_CATEGORIES:
            cb = QPushButton(clbl)
            cb.setCheckable(True)
            cb.setStyleSheet(_cat_css)
            cb.clicked.connect(lambda _c, k=cid: self._filter_category(k))
            cat_lay.addWidget(cb)
            self._cat_btns[cid] = cb
        cat_lay.addStretch()
        lib_row.addWidget(cat_panel)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFixedHeight(270)
        grid_host = QWidget()
        grid = QGridLayout(grid_host)
        grid.setContentsMargins(4, 4, 4, 4)
        grid.setSpacing(3)

        self._btns: dict[str, QPushButton] = {}
        self._labels: dict[str, str] = {}
        self._brush_cats: dict[str, str] = {}
        entries = [("none", "None", None)] + [(pid, lbl, ico) for pid, lbl, ico in get_all_brush_entries(dark_bg=False)]
        self._entries = entries
        self._grid_layout = grid
        for idx, (pid, lbl, ico) in enumerate(entries):
            b = QPushButton()
            b.setFixedSize(46, 36)
            b.setCheckable(True)
            b.setToolTip(lbl)
            if ico is None:
                b.setText("None")
            else:
                b.setIcon(ico)
                b.setIconSize(QSize(40, 30))
            b.setStyleSheet(
                "QPushButton { background: #FFFFFF; color: #0F172A; border: 1px solid #475569; padding: 1px; }"
                "QPushButton:checked { border: 2px solid #2563EB; background: #EFF6FF; }"
            )
            b.clicked.connect(lambda _c, p=pid: self._select_brush(p))
            self._btns[pid] = b
            self._labels[pid] = lbl
            self._brush_cats[pid] = _classify_brush(pid, lbl)
        scroll.setWidget(grid_host)
        lib_row.addWidget(scroll, 1)
        root.addLayout(lib_row)
        self._filter_category("Recent")

        self._name_lbl = QLabel(self._labels.get(self._selected_id, self._selected_id))
        self._name_lbl.setStyleSheet("font-weight: 600; color: #E6EDF3;")
        root.addWidget(self._name_lbl)

        opts = QHBoxLayout()
        left_opts = QVBoxLayout()
        self._align_chk = QCheckBox("Align brush with curve")
        self._align_chk.setChecked(bool(getattr(style, "brush_align_to_curve", True)))
        self._rand_order_chk = QCheckBox("Random stamp order")
        self._rand_order_chk.setChecked(bool(getattr(style, "brush_random_order", True)))
        self._merge_alpha_chk = QCheckBox("Merge alpha")
        self._merge_alpha_chk.setChecked(bool(getattr(style, "brush_merge_alpha", False)))
        self._tint_chk = QCheckBox("Tint brush using stroke color")
        self._tint_chk.setChecked(bool(getattr(style, "brush_tint_stroke", True)))
        self._boil_chk = QCheckBox("Line boil")
        self._boil_chk.setChecked(bool(getattr(style, "brush_line_boil", False)))
        for w in (self._align_chk, self._rand_order_chk, self._merge_alpha_chk, self._tint_chk, self._boil_chk):
            w.toggled.connect(self._update_preview)
            left_opts.addWidget(w)
        opts.addLayout(left_opts, 1)

        right_form = QFormLayout()
        self._jitter_sp = QSpinBox()
        self._jitter_sp.setRange(0, 360)
        self._jitter_sp.setValue(int(round(float(getattr(style, "brush_jitter_angle", 0.0)))))
        self._spacing_sp = QSpinBox()
        self._spacing_sp.setRange(5, 200)
        self._spacing_sp.setSuffix("%")
        self._spacing_sp.setValue(int(round(float(getattr(style, "brush_spacing", 0.30)) * 100.0)))
        self._amp_sp = QSpinBox()
        self._amp_sp.setRange(0, 100)
        self._amp_sp.setSuffix("%")
        self._amp_sp.setValue(int(round(float(getattr(style, "brush_size_amp", 0.0)) * 100.0)))
        self._scale_sp = QSpinBox()
        self._scale_sp.setRange(0, 200)
        self._scale_sp.setSuffix("%")
        self._scale_sp.setValue(int(round(float(getattr(style, "brush_size_scale", 0.30)) * 100.0)))
        self._rand_iv_sp = QSpinBox()
        self._rand_iv_sp.setRange(1, 24)
        self._rand_iv_sp.setSuffix(" fr")
        self._rand_iv_sp.setValue(int(getattr(style, "brush_rand_interval", 1)))
        self._drift_sp = QSpinBox()
        self._drift_sp.setRange(0, 360)
        self._drift_sp.setValue(int(round(float(getattr(style, "brush_angle_drift", 0.0)))))
        for sp in (self._jitter_sp, self._spacing_sp, self._amp_sp, self._scale_sp, self._rand_iv_sp, self._drift_sp):
            sp.valueChanged.connect(self._update_preview)
        right_form.addRow("Jitter angle", self._jitter_sp)
        right_form.addRow("Spacing", self._spacing_sp)
        right_form.addRow("Size variation amplitude", self._amp_sp)
        right_form.addRow("Size variation scale", self._scale_sp)
        right_form.addRow("Randomness interval", self._rand_iv_sp)
        right_form.addRow("Angle drift", self._drift_sp)
        opts.addLayout(right_form, 1)
        root.addLayout(opts)

        self._preview = _BrushStrokePreview(self)
        self._preview.stroke_color = style.stroke_color if style is not None else state.active_stroke_color
        root.addWidget(self._preview)

        btn_row = QHBoxLayout()
        import_btn = QPushButton("Import Brush (.abr/.eps/.png)...")
        import_btn.clicked.connect(self._import_brush)
        btn_row.addWidget(import_btn)
        btn_row.addStretch(1)
        save_btn = QPushButton("Save Brush...")
        save_btn.clicked.connect(self._save_brush)
        ok_btn = QPushButton("OK")
        ok_btn.clicked.connect(self._apply_and_accept)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(save_btn)
        btn_row.addWidget(ok_btn)
        btn_row.addWidget(cancel_btn)
        root.addLayout(btn_row)

        self._select_brush(self._selected_id)

    def _filter_category(self, cat_id: str) -> None:
        for cid, cb in self._cat_btns.items():
            cb.blockSignals(True)
            cb.setChecked(cid == cat_id)
            cb.blockSignals(False)
        cols = 9
        vis_idx = 0
        for pid, _lbl, _ico in self._entries:
            btn = self._btns[pid]
            show = (cat_id == "Recent") or (pid == "none") or (self._brush_cats.get(pid) == cat_id)
            btn.setVisible(show)
            if show:
                self._grid_layout.addWidget(btn, vis_idx // cols, vis_idx % cols)
                vis_idx += 1

    def _select_brush(self, pid: str) -> None:
        self._selected_id = pid
        for k, b in self._btns.items():
            b.blockSignals(True)
            b.setChecked(k == pid)
            b.blockSignals(False)
        self._name_lbl.setText(self._labels.get(pid, pid))
        self._update_preview()

    def _update_preview(self) -> None:
        self._preview.preset_id = self._selected_id
        self._preview.spacing = self._spacing_sp.value() / 100.0
        self._preview.align_to_curve = self._align_chk.isChecked()
        self._preview.jitter_angle = float(self._jitter_sp.value())
        self._preview.update()

    def _import_brush(self) -> None:
        from src.core.brushes.abr_loader import import_brush_file
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import Brush Pack",
            "",
            "Brush Files (*.abr *.eps *.animbrush *.png *.jpg *.jpeg *.webp)",
        )
        if not path:
            return
        try:
            tips = import_brush_file(path)
        except Exception:
            tips = []
        if not tips:
            return
        # Rebuild entries & grid with newly imported tips and select the first one
        entries = [("none", "None", None)] + [(pid, lbl, ico) for pid, lbl, ico in get_all_brush_entries(dark_bg=False)]
        self._entries = entries
        for pid, lbl, ico in entries:
            if pid not in self._btns:
                b = QPushButton()
                b.setFixedSize(46, 36)
                b.setCheckable(True)
                b.setToolTip(lbl)
                if ico is None:
                    b.setText("None")
                else:
                    b.setIcon(ico)
                    b.setIconSize(QSize(40, 30))
                b.setStyleSheet(
                    "QPushButton { background: #FFFFFF; color: #0F172A; border: 1px solid #475569; padding: 1px; }"
                    "QPushButton:checked { border: 2px solid #2563EB; background: #EFF6FF; }"
                )
                b.clicked.connect(lambda _c, p=pid: self._select_brush(p))
                self._btns[pid] = b
                self._labels[pid] = lbl
                self._brush_cats[pid] = _classify_brush(pid, lbl)
        self._filter_category("Recent")
        self._select_brush(tips[0].preset_id)

    def _save_brush(self) -> None:
        from src.core.brushes.abr_loader import export_brush_to_file, get_abr_tip
        tip = get_abr_tip(self._selected_id)
        if tip is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save Brush", f"{tip.name}.animbrush", "Shareable Brush (*.animbrush)")
        if path:
            export_brush_to_file(self._selected_id, path)

    def _apply_and_accept(self) -> None:
        if self._target == "fill":
            setattr(self._state, "active_fill_brush_preset", self._selected_id)
            if self._style is not None:
                self._style.fill_brush_preset = self._selected_id
        else:
            self._state.brush_preset = self._selected_id
            if self._style is not None:
                self._style.brush_preset = self._selected_id
                self._style.brush_align_to_curve = self._align_chk.isChecked()
                self._style.brush_random_order = self._rand_order_chk.isChecked()
                self._style.brush_merge_alpha = self._merge_alpha_chk.isChecked()
                self._style.brush_tint_stroke = self._tint_chk.isChecked()
                self._style.brush_line_boil = self._boil_chk.isChecked()
                self._style.brush_jitter_angle = float(self._jitter_sp.value())
                self._style.brush_spacing = self._spacing_sp.value() / 100.0
                self._style.brush_size_amp = self._amp_sp.value() / 100.0
                self._style.brush_size_scale = self._scale_sp.value() / 100.0
                self._style.brush_rand_interval = int(self._rand_iv_sp.value())
                self._style.brush_angle_drift = float(self._drift_sp.value())
        self._state.scene_dirty.emit()
        self.accept()


class _EffectPreviewBox(QWidget):
    """Live sphere/circle preview widget inside Moho-style Effect Settings dialogs."""

    def __init__(self, mode: str, style: ShapeStyle, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(160, 160)
        self.mode = mode
        self.style = style
        self.angle_deg: float = 135.0
        self.offset_px: float = 24.0 if mode == "shaded" else 6.0
        self.blur_px: float = max(1.0, style.soft_edge) if mode == "soft_edge" else (12.0 if mode == "shaded" else 6.0)
        self.inset_px: float = 12.0
        self.threshold: bool = False
        self.halo_only: bool = False
        self.gradient_type: str = "Linear"
        self.allow_transparency: bool = False
        self.texture_path: str = getattr(style, "texture_path", "") or ""
        self.texture_repeat: str = getattr(style, "texture_repeat", "tile") or "tile"
        self.texture_scale: float = float(getattr(style, "texture_scale", 1.0) or 1.0)
        self.texture_rotation: float = float(getattr(style, "texture_rotation", 0.0) or 0.0)
        self.texture_offset_x: float = float(getattr(style, "texture_offset_x", 0.0) or 0.0)
        self.texture_offset_y: float = float(getattr(style, "texture_offset_y", 0.0) or 0.0)
        self.through_transparency: bool = False
        self.line_width: float = max(1.0, style.stroke_width)
        self.density: int = 90
        self.erase_bg: bool = False
        self.line_boil: bool = False
        self.magnitude: int = 24
        self.scale_val: int = 96
        self.monochrome: bool = False
        self.spot_length: int = 48
        self.spot_width: int = 12
        self.len_spacing: int = 96
        self.wid_spacing: int = 24
        self.color: str = (
            getattr(style, "gradient_color2", "#22D3EE")
            if mode == "gradient"
            else (getattr(style, "glow_color", "#83D9FF") if mode in ("halo", "glow") else ("#EF4444" if mode == "spots" else "#FACC15"))
        )

    def _draw_checker(self, p: QPainter) -> None:
        sz = 10
        for y in range(0, self.height(), sz):
            for x in range(0, self.width(), sz):
                col = QColor("#D1D5DB") if ((x // sz + y // sz) % 2 == 0) else QColor("#F3F4F6")
                p.fillRect(x, y, sz, sz, col)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        try:
            self._paint_impl(p)
        finally:
            if p.isActive():
                p.end()

    def _paint_impl(self, p: QPainter) -> None:
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        if self.through_transparency or self.allow_transparency:
            self._draw_checker(p)
        else:
            p.fillRect(self.rect(), QColor("#E5E7EB"))
        p.setPen(QPen(QColor("#1E293B"), 1.0))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        cx, cy, r = 80.0, 80.0, 48.0

        if self.mode == "shadow":
            rad = math.radians(self.angle_deg)
            ox = math.cos(rad) * self.offset_px * 0.8
            oy = math.sin(rad) * self.offset_px * 0.8
            p.setPen(Qt.PenStyle.NoPen)
            if self.threshold or self.blur_px <= 0.5:
                p.setBrush(QBrush(QColor(0, 0, 0, 110)))
                p.drawEllipse(QPointF(cx + ox, cy + oy), r, r)
            else:
                br = r + min(24.0, self.blur_px * 1.2)
                rg = QRadialGradient(QPointF(cx + ox, cy + oy), br)
                rg.setColorAt(0.0, QColor(0, 0, 0, 110))
                rg.setColorAt(max(0.1, (r / br) * 0.85), QColor(0, 0, 0, 85))
                rg.setColorAt(1.0, QColor(0, 0, 0, 0))
                p.setBrush(QBrush(rg))
                p.drawEllipse(QPointF(cx + ox, cy + oy), br, br)
            p.setBrush(QBrush(QColor("#FFFFFF")))
            p.drawEllipse(QPointF(cx, cy), r, r)

        elif self.mode == "shaded":
            rad = math.radians(self.angle_deg)
            lx = cx - math.cos(rad) * min(r * 0.8, self.offset_px * 0.7)
            ly = cy - math.sin(rad) * min(r * 0.8, self.offset_px * 0.7)
            spread = r * (1.0 + min(1.5, self.blur_px / 24.0))
            rg = QRadialGradient(QPointF(lx, ly), max(8.0, spread))
            if self.threshold:
                rg.setColorAt(0.0, QColor("#FFFFFF"))
                rg.setColorAt(0.62, QColor("#FFFFFF"))
                rg.setColorAt(0.63, QColor("#64748B"))
                rg.setColorAt(1.0, QColor("#475569"))
            else:
                rg.setColorAt(0.0, QColor("#FFFFFF"))
                rg.setColorAt(0.65, QColor("#E2E8F0"))
                rg.setColorAt(1.0, QColor("#475569"))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(rg))
            p.drawEllipse(QPointF(cx, cy), r, r)

        elif self.mode in ("halo", "glow"):
            p.setPen(Qt.PenStyle.NoPen)
            outer_r = r + min(22.0, self.blur_px * 0.8)
            rg = QRadialGradient(QPointF(cx, cy), outer_r)
            inner_stop = max(0.05, min(0.9, (r - self.inset_px) / outer_r))
            hc = QColor(self.color)
            if self.halo_only:
                rg.setColorAt(0.0, QColor(hc.red(), hc.green(), hc.blue(), 0))
                rg.setColorAt(inner_stop, QColor(hc.red(), hc.green(), hc.blue(), 220))
                rg.setColorAt(1.0, QColor(hc.red(), hc.green(), hc.blue(), 0))
            else:
                rg.setColorAt(0.0, QColor("#FFFFFF"))
                rg.setColorAt(inner_stop, QColor("#FFFFFF"))
                rg.setColorAt(min(0.98, r / outer_r), hc)
                rg.setColorAt(1.0, QColor(hc.red(), hc.green(), hc.blue(), 0))
            p.setBrush(QBrush(rg))
            p.drawEllipse(QPointF(cx, cy), outer_r, outer_r)

        elif self.mode == "soft_edge":
            p.setPen(Qt.PenStyle.NoPen)
            feather = min(28.0, self.blur_px * 0.9)
            outer_r = r + feather * 0.5
            if self.threshold or feather <= 0.5:
                p.setBrush(QBrush(QColor("#FFFFFF")))
                p.drawEllipse(QPointF(cx, cy), r, r)
            else:
                rg = QRadialGradient(QPointF(cx, cy), outer_r)
                solid_stop = max(0.1, min(0.95, (r - feather * 0.5) / outer_r))
                rg.setColorAt(0.0, QColor("#FFFFFF"))
                rg.setColorAt(solid_stop, QColor("#FFFFFF"))
                rg.setColorAt(1.0, QColor(255, 255, 255, 0))
                p.setBrush(QBrush(rg))
                p.drawEllipse(QPointF(cx, cy), outer_r, outer_r)

        elif self.mode == "gradient":
            c0 = QColor(255, 255, 255, 40 if self.allow_transparency else 255)
            c1 = QColor(self.color)
            if self.gradient_type == "Radial":
                grad = QRadialGradient(QPointF(cx, cy), r)
            else:
                grad = QLinearGradient(QPointF(cx - r, cy), QPointF(cx + r, cy))
            grad.setColorAt(0.0, c0)
            grad.setColorAt(1.0, c1)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(grad))
            p.drawEllipse(QPointF(cx, cy), r, r)

        elif self.mode == "texture":
            clip = QPainterPath()
            clip.addEllipse(QPointF(cx, cy), r, r)
            p.save()
            p.setClipPath(clip)
            if not self.through_transparency:
                p.fillRect(QRectF(cx - r, cy - r, r * 2, r * 2), QColor("#FFFFFF"))
            pm = QPixmap(self.texture_path) if self.texture_path else QPixmap()
            if not pm.isNull():
                sc = max(0.05, self.texture_scale)
                tw = max(4, int(36 * sc))
                scaled = pm.scaled(tw, tw, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                ox = self.texture_offset_x * 0.25
                oy = self.texture_offset_y * 0.25
                p.translate(cx + ox, cy + oy)
                p.rotate(self.texture_rotation)
                if self.texture_repeat == "tile":
                    p.drawTiledPixmap(int(-r * 1.5), int(-r * 1.5), int(r * 3), int(r * 3), scaled)
                else:
                    p.drawPixmap(int(-scaled.width() / 2), int(-scaled.height() / 2), scaled)
            else:
                # Procedural sample pattern so Tile / Don't Repeat / Through transparency visibly react
                p.setPen(QPen(QColor("#64748B"), 1.2))
                if self.texture_repeat == "tile":
                    for gy in range(int(cy - r), int(cy + r), 16):
                        for gx in range(int(cx - r), int(cx + r), 16):
                            p.setBrush(QBrush(QColor("#CBD5E1")))
                            p.drawRoundedRect(QRectF(gx + 2, gy + 2, 11, 11), 2, 2)
                else:
                    p.setBrush(QBrush(QColor("#94A3B8")))
                    p.drawRoundedRect(QRectF(cx - 18, cy - 18, 36, 36), 4, 4)
            p.restore()

        elif self.mode == "crayon":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor("#E5E7EB" if self.erase_bg else "#FFFFFF")))
            p.drawEllipse(QPointF(cx, cy), r, r)
            dots = max(24, int(140 * (self.density / 100.0)))
            pen_w = max(1.0, min(14.0, self.line_width * 0.45))
            p.setBrush(QBrush(QColor("#1E293B")))
            for i in range(dots):
                a = (i / dots) * math.tau
                jitter = math.sin(i * (7.3 if self.line_boil else 3.7)) * (pen_w * 0.45)
                px = cx + math.cos(a) * (r + jitter)
                py = cy + math.sin(a) * (r + jitter)
                p.drawEllipse(QPointF(px, py), pen_w * 0.55, pen_w * 0.55)

        elif self.mode == "splotchy":
            clip = QPainterPath()
            clip.addEllipse(QPointF(cx, cy), r, r)
            p.save()
            p.setClipPath(clip)
            p.fillRect(QRectF(cx - r, cy - r, r * 2, r * 2), QColor("#FFFFFF"))
            blob_r = max(6.0, min(32.0, self.scale_val * 0.22))
            alpha = max(30, min(220, int(self.magnitude * 2.2)))
            cols = ["#64748B", "#94A3B8", "#CBD5E1"] if self.monochrome else ["#F59E0B", "#3B82F6", "#10B981", "#EF4444"]
            for idx, (bx, by) in enumerate([(-22, -18), (18, -20), (-16, 16), (20, 14), (0, 0), (-30, 4), (26, -4)]):
                c = QColor(cols[idx % len(cols)])
                c.setAlpha(alpha)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(c))
                p.drawEllipse(QPointF(cx + bx, cy + by), blob_r, blob_r * 0.8)
            p.restore()

        elif self.mode == "spots":
            clip = QPainterPath()
            clip.addEllipse(QPointF(cx, cy), r, r)
            p.save()
            p.setClipPath(clip)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor("#FFFFFF")))
            p.drawEllipse(QPointF(cx, cy), r, r)
            p.setBrush(QBrush(QColor(self.color or "#EF4444")))
            sx_step = max(12, int(self.len_spacing * 0.35))
            sy_step = max(10, int(self.wid_spacing * 0.8))
            sw = max(4.0, self.spot_length * 0.35)
            sh = max(2.0, self.spot_width * 0.45)
            for y in range(int(cy - r), int(cy + r) + sy_step, sy_step):
                for x in range(int(cx - r), int(cx + r) + sx_step, sx_step):
                    p.save()
                    p.translate(x, y)
                    p.rotate(-self.angle_deg)
                    p.drawRoundedRect(QRectF(-sw / 2, -sh / 2, sw, sh), sh / 2, sh / 2)
                    p.restore()
            p.restore()
        else:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor("#FFFFFF")))
            p.drawEllipse(QPointF(cx, cy), r, r)


class _GradientStopBar(QWidget):
    """Photoshop-style interactive multi-stop gradient bar with checkerboard & draggable stop markers."""

    stops_changed = Signal()

    def __init__(self, style: ShapeStyle, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._style = style
        self.setMinimumSize(280, 56)
        self.setFixedHeight(56)
        self.selected_idx: int = 0
        self._dragging_idx: int = -1
        if len(getattr(style, "gradient_stops", []) or []) < 2:
            style.gradient_stops = [(0.0, str(style.fill_color or "#FFFFFF")), (1.0, str(style.gradient_color2 or "#1E88E5"))]

    def _bar_rect(self) -> QRectF:
        return QRectF(10.0, 6.0, max(40.0, float(self.width()) - 20.0), 26.0)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            br = self._bar_rect()
            sz = 6
            p.save()
            p.setClipRect(br)
            for y in range(int(br.top()), int(br.bottom()) + sz, sz):
                for x in range(int(br.left()), int(br.right()) + sz, sz):
                    c = QColor("#D1D5DB") if ((x // sz + y // sz) % 2 == 0) else QColor("#F3F4F6")
                    p.fillRect(x, y, sz, sz, c)
            p.restore()
            lg = QLinearGradient(br.topLeft(), br.topRight())
            for pos, col in sorted(self._style.gradient_stops, key=lambda s: float(s[0])):
                lg.setColorAt(max(0.0, min(1.0, float(pos))), QColor(col))
            p.setPen(QPen(QColor("#334155"), 1.0))
            p.setBrush(QBrush(lg))
            p.drawRect(br)

            for idx, (pos, col) in enumerate(self._style.gradient_stops):
                x = br.left() + max(0.0, min(1.0, float(pos))) * br.width()
                y_top = br.bottom() + 2.0
                sel = (idx == self.selected_idx)
                poly = QPolygonF([
                    QPointF(x, y_top),
                    QPointF(x + 6.0, y_top + 6.0),
                    QPointF(x + 6.0, y_top + 15.0),
                    QPointF(x - 6.0, y_top + 15.0),
                    QPointF(x - 6.0, y_top + 6.0),
                ])
                p.setPen(QPen(QColor("#38BDF8") if sel else QColor("#0F172A"), 1.8 if sel else 1.1))
                p.setBrush(QBrush(QColor(col)))
                p.drawPolygon(poly)
        finally:
            if p.isActive():
                p.end()

    def mousePressEvent(self, event) -> None:
        br = self._bar_rect()
        px = float(event.position().x())
        py = float(event.position().y())
        for idx, (pos, _col) in enumerate(self._style.gradient_stops):
            sx = br.left() + float(pos) * br.width()
            if abs(px - sx) <= 8.0 and py >= br.bottom() - 2.0:
                self.selected_idx = idx
                self._dragging_idx = idx
                self.update()
                self.stops_changed.emit()
                return
        if br.left() <= px <= br.right():
            from src.core.interpolation.evaluator import _lerp_hex_color
            t_new = max(0.0, min(1.0, (px - br.left()) / max(1.0, br.width())))
            s_sorted = sorted(self._style.gradient_stops, key=lambda s: float(s[0]))
            new_col = s_sorted[0][1]
            for a_s, b_s in zip(s_sorted, s_sorted[1:]):
                if a_s[0] <= t_new <= b_s[0]:
                    span = max(1e-4, float(b_s[0]) - float(a_s[0]))
                    new_col = _lerp_hex_color(a_s[1], b_s[1], (t_new - float(a_s[0])) / span)
                    break
            self._style.gradient_stops.append((t_new, new_col))
            self._style.gradient_stops.sort(key=lambda s: float(s[0]))
            self.selected_idx = next(i for i, s in enumerate(self._style.gradient_stops) if abs(s[0] - t_new) < 1e-5)
            self._dragging_idx = self.selected_idx
            self.update()
            self.stops_changed.emit()

    def mouseMoveEvent(self, event) -> None:
        if 0 <= self._dragging_idx < len(self._style.gradient_stops):
            br = self._bar_rect()
            t_new = max(0.0, min(1.0, (float(event.position().x()) - br.left()) / max(1.0, br.width())))
            _, col = self._style.gradient_stops[self._dragging_idx]
            self._style.gradient_stops[self._dragging_idx] = (t_new, col)
            self.update()
            self.stops_changed.emit()

    def mouseReleaseEvent(self, _event) -> None:
        self._dragging_idx = -1

    def mouseDoubleClickEvent(self, event) -> None:
        br = self._bar_rect()
        px = float(event.position().x())
        for idx, (pos, col) in enumerate(self._style.gradient_stops):
            sx = br.left() + float(pos) * br.width()
            if abs(px - sx) <= 9.0:
                self.selected_idx = idx
                from src.ui.components.color_widget import pick_color_with_alpha
                hx = pick_color_with_alpha(col, self, f"Gradient Stop {idx + 1} Color")
                if hx is not None:
                    self._style.gradient_stops[idx] = (float(pos), hx)
                    self.update()
                    self.stops_changed.emit()
                return


class EffectSettingsDialog(QDialog):
    """Moho-style Effect Settings dialog (Shaded, Soft Edge, Halo, Gradient, Texture, Shadow, Crayon, Splotchy, Spots)."""

    def __init__(self, mode: str, style: ShapeStyle, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        import copy
        self._mode = mode
        self._style = style
        self._style_backup = copy.deepcopy(style)
        self._state = state
        titles = {
            "shaded": "Shaded",
            "soft_edge": "Soft Edge",
            "halo": "Halo",
            "glow": "Halo",
            "gradient": "Gradient",
            "texture": "Texture",
            "shadow": "Shadow",
            "crayon": "Crayon",
            "splotchy": "Splotchy",
            "spots": "Spots",
        }
        self.setWindowTitle(titles.get(mode, "Effect Settings"))
        root = QVBoxLayout(self)

        body = QHBoxLayout()
        self._preview = _EffectPreviewBox(mode, style, self)
        body.addWidget(self._preview)

        def _pv(attr: str, val) -> None:
            setattr(self._preview, attr, val)
            self._preview.update()
            self._state.scene_dirty.emit()

        form = QFormLayout()
        if mode in ("shaded", "shadow"):
            ang_sp = QDoubleSpinBox()
            ang_sp.setRange(-360.0, 360.0)
            ang_sp.setSuffix("°")
            cur_ang = math.degrees(math.atan2(style.shadow_offset_y, style.shadow_offset_x)) if (style.shadow_offset_x or style.shadow_offset_y) else 45.0
            cur_off = math.hypot(style.shadow_offset_x, style.shadow_offset_y) if (style.shadow_offset_x or style.shadow_offset_y) else (24.0 if mode == "shaded" else 6.0)
            ang_sp.setValue(cur_ang)
            off_sp = QDoubleSpinBox()
            off_sp.setRange(0.0, 200.0)
            off_sp.setSuffix(" px")
            off_sp.setValue(cur_off)
            def _sync_shadow() -> None:
                a = ang_sp.value()
                d = off_sp.value()
                if mode == "shaded":
                    style.shaded_angle = a
                    style.shaded_offset = d
                else:
                    style.shadow_offset_x = math.cos(math.radians(a)) * d
                    style.shadow_offset_y = math.sin(math.radians(a)) * d
                self._preview.angle_deg = a
                self._preview.offset_px = d
                self._preview.update()
                self._state.scene_dirty.emit()
            ang_sp.valueChanged.connect(lambda _v: _sync_shadow())
            off_sp.valueChanged.connect(lambda _v: _sync_shadow())
            blur_sp = QDoubleSpinBox()
            blur_sp.setRange(0.0, 100.0)
            blur_sp.setSuffix(" px")
            blur_sp.setValue(12.0 if mode == "shaded" else 1.5)
            blur_sp.valueChanged.connect(lambda v: _pv("blur_px", float(v)))
            thresh_chk = QCheckBox("Threshold")
            thresh_chk.toggled.connect(lambda c: _pv("threshold", c))
            form.addRow("Light angle", ang_sp)
            form.addRow("Offset", off_sp)
            form.addRow("Blur", blur_sp)
            form.addRow(thresh_chk)
        elif mode == "soft_edge":
            blur_sp = QDoubleSpinBox()
            blur_sp.setRange(0.0, 100.0)
            blur_sp.setSuffix(" px")
            blur_sp.setValue(max(1.0, style.soft_edge))
            blur_sp.valueChanged.connect(lambda v: (setattr(style, "soft_edge", float(v)), _pv("blur_px", float(v))))
            thresh_chk = QCheckBox("Threshold")
            thresh_chk.toggled.connect(lambda c: _pv("threshold", c))
            form.addRow("Blur radius", blur_sp)
            form.addRow(thresh_chk)
        elif mode in ("halo", "glow"):
            style.glow_enabled = True
            in_sp = QDoubleSpinBox()
            in_sp.setRange(0.0, 100.0)
            in_sp.setSuffix(" px")
            in_sp.setValue(max(0.0, style.glow_width * 0.6))
            blur_sp = QDoubleSpinBox()
            blur_sp.setRange(0.0, 100.0)
            blur_sp.setSuffix(" px")
            blur_sp.setValue(max(0.0, style.glow_width * 0.4))
            def _sync_halo() -> None:
                style.glow_width = max(1.0, in_sp.value() + blur_sp.value())
                self._preview.inset_px = in_sp.value()
                self._preview.blur_px = blur_sp.value()
                self._preview.update()
                self._state.scene_dirty.emit()
            in_sp.valueChanged.connect(lambda _v: _sync_halo())
            blur_sp.valueChanged.connect(lambda _v: _sync_halo())
            col_btn = QPushButton("Halo color")
            col_btn.clicked.connect(self._pick_preview_color)
            halo_only_chk = QCheckBox("Halo only")
            halo_only_chk.setChecked(bool(getattr(style, "halo_only", False)))
            halo_only_chk.toggled.connect(lambda c: (setattr(style, "halo_only", c), _pv("halo_only", c)))
            form.addRow("Inset radius", in_sp)
            form.addRow("Blur radius", blur_sp)
            form.addRow(col_btn)
            form.addRow(halo_only_chk)
        elif mode == "gradient":
            style.gradient_enabled = True
            t_cb = QComboBox()
            t_cb.addItems(["Linear", "Radial", "Conical"])
            cur_gt = getattr(style, "gradient_type", "linear")
            t_cb.setCurrentText(cur_gt.title() if cur_gt in ("linear", "radial", "conical") else "Linear")
            t_cb.currentTextChanged.connect(lambda t: (setattr(style, "gradient_type", t.lower()), _pv("gradient_type", t)))
            ang_sp = QDoubleSpinBox()
            ang_sp.setRange(-360.0, 360.0)
            ang_sp.setSuffix("°")
            ang_sp.setValue(float(getattr(style, "gradient_angle", 90.0)))
            ang_sp.valueChanged.connect(lambda v: (setattr(style, "gradient_angle", float(v)), _pv("angle_deg", float(v))))

            # Photoshop-style Presets row
            presets_row = QHBoxLayout()
            presets = [
                ("Blue-White", [(0.0, "#1E88E5"), (1.0, "#FFFFFF")]),
                ("Fade Out", [(0.0, "#38BDF8"), (1.0, "#0038BDF8")]),
                ("Gold-Blue", [(0.0, "#D97706"), (0.65, "#94A3B8"), (1.0, "#1E3A8A")]),
                ("Sunset", [(0.0, "#F97316"), (0.5, "#EC4899"), (1.0, "#6366F1")]),
                ("Neon", [(0.0, "#22D3EE"), (0.5, "#A855F7"), (1.0, "#EC4899")]),
                ("Rainbow", [(0.0, "#EF4444"), (0.25, "#F59E0B"), (0.5, "#10B981"), (0.75, "#3B82F6"), (1.0, "#A855F7")]),
            ]
            gbar = _GradientStopBar(style, self)
            for p_name, p_stops in presets:
                pb = QPushButton("")
                pb.setFixedSize(26, 20)
                pb.setToolTip(p_name)
                css_stops = ", ".join(f"stop:{pos:.2f} {col}" for pos, col in p_stops)
                pb.setStyleSheet(f"background: qlineargradient(x1:0, y1:0, x2:1, y2:0, {css_stops}); border: 1px solid #475569; border-radius: 0px;")

                def _apply_preset(_c=False, ps=p_stops) -> None:
                    style.gradient_stops = list(ps)
                    style.fill_color = ps[0][1]
                    style.gradient_color2 = ps[-1][1]
                    gbar.selected_idx = 0
                    gbar.update()
                    _sync_stop_ui()
                    self._preview.color = style.gradient_color2
                    self._preview.update()
                    self._state.scene_dirty.emit()

                pb.clicked.connect(_apply_preset)
                presets_row.addWidget(pb)
            presets_row.addStretch(1)

            stop_col_btn = QPushButton("Color")
            stop_col_btn.setFixedWidth(72)
            op_sp = QSpinBox()
            op_sp.setRange(0, 100)
            op_sp.setSuffix("%")
            loc_sp = QSpinBox()
            loc_sp.setRange(0, 100)
            loc_sp.setSuffix("%")
            del_btn = QPushButton("Delete")

            def _sync_stop_ui() -> None:
                stops = style.gradient_stops
                idx = max(0, min(len(stops) - 1, gbar.selected_idx))
                gbar.selected_idx = idx
                pos_v, col_v = stops[idx]
                qc = QColor(col_v)
                stop_col_btn.setStyleSheet(f"background-color: {col_v}; border: 1px solid #94A3B8;")
                op_sp.blockSignals(True)
                op_sp.setValue(int(round(qc.alpha() * 100 / 255.0)))
                op_sp.blockSignals(False)
                loc_sp.blockSignals(True)
                loc_sp.setValue(int(round(float(pos_v) * 100.0)))
                loc_sp.blockSignals(False)
                del_btn.setEnabled(len(stops) > 2)
                s_sorted = sorted(stops, key=lambda s: float(s[0]))
                style.fill_color = s_sorted[0][1]
                style.gradient_color2 = s_sorted[-1][1]
                self._preview.color = style.gradient_color2
                self._preview.update()
                self._state.scene_dirty.emit()

            def _pick_sel_stop_color() -> None:
                from src.ui.components.color_widget import pick_color_with_alpha
                idx = gbar.selected_idx
                pos_v, col_v = style.gradient_stops[idx]
                hx = pick_color_with_alpha(col_v, self, f"Gradient Stop {idx + 1} Color")
                if hx is not None:
                    style.gradient_stops[idx] = (float(pos_v), hx)
                    gbar.update()
                    _sync_stop_ui()

            def _on_op_changed(pct: int) -> None:
                from src.ui.components.color_widget import color_to_hex
                idx = gbar.selected_idx
                pos_v, col_v = style.gradient_stops[idx]
                qc = QColor(col_v)
                qc.setAlpha(int(round(pct * 255.0 / 100.0)))
                style.gradient_stops[idx] = (float(pos_v), color_to_hex(qc))
                gbar.update()
                _sync_stop_ui()

            def _on_loc_changed(pct: int) -> None:
                idx = gbar.selected_idx
                _, col_v = style.gradient_stops[idx]
                style.gradient_stops[idx] = (pct / 100.0, col_v)
                gbar.update()
                _sync_stop_ui()

            def _del_stop() -> None:
                if len(style.gradient_stops) > 2:
                    style.gradient_stops.pop(gbar.selected_idx)
                    gbar.selected_idx = max(0, gbar.selected_idx - 1)
                    gbar.update()
                    _sync_stop_ui()

            stop_col_btn.clicked.connect(_pick_sel_stop_color)
            op_sp.valueChanged.connect(_on_op_changed)
            loc_sp.valueChanged.connect(_on_loc_changed)
            del_btn.clicked.connect(_del_stop)
            gbar.stops_changed.connect(_sync_stop_ui)
            _sync_stop_ui()

            stops_ctrl = QHBoxLayout()
            stops_ctrl.addWidget(stop_col_btn)
            stops_ctrl.addWidget(QLabel("Opacity:"))
            stops_ctrl.addWidget(op_sp)
            stops_ctrl.addWidget(QLabel("Loc:"))
            stops_ctrl.addWidget(loc_sp)
            stops_ctrl.addWidget(del_btn)

            form.addRow("Presets", presets_row)
            form.addRow("Type", t_cb)
            form.addRow("Angle", ang_sp)
            form.addRow("Gradient Bar", gbar)
            form.addRow("Stop", stops_ctrl)
        elif mode == "texture":
            sel_btn = QPushButton("Select Texture...")
            sel_btn.clicked.connect(self._pick_texture)
            form.addRow(sel_btn)
            r1 = QRadioButton("Tile")
            r1.setChecked(style.texture_repeat == "tile")
            r2 = QRadioButton("Don't Repeat")
            r2.setChecked(style.texture_repeat != "tile")
            r1.toggled.connect(lambda c: (setattr(style, "texture_repeat", "tile" if c else "dont_repeat"), _pv("texture_repeat", style.texture_repeat)))
            through_chk = QCheckBox("Through transparency")
            through_chk.toggled.connect(lambda c: _pv("through_transparency", c))
            form.addRow("Fill mode:", r1)
            form.addRow("", r2)
            form.addRow(through_chk)

            sc_sp = QDoubleSpinBox()
            sc_sp.setRange(0.05, 5.0)
            sc_sp.setSingleStep(0.05)
            sc_sp.setDecimals(2)
            sc_sp.setSuffix(" x")
            sc_sp.setValue(float(getattr(style, "texture_scale", 1.0) or 1.0))
            sc_sp.valueChanged.connect(lambda v: (setattr(style, "texture_scale", float(v)), _pv("texture_scale", float(v))))
            form.addRow("Zoom / Scale:", sc_sp)

            ox_sp = QDoubleSpinBox()
            ox_sp.setRange(-1000.0, 1000.0)
            ox_sp.setSingleStep(4.0)
            ox_sp.setSuffix(" px")
            ox_sp.setValue(float(getattr(style, "texture_offset_x", 0.0) or 0.0))
            ox_sp.valueChanged.connect(lambda v: (setattr(style, "texture_offset_x", float(v)), _pv("texture_offset_x", float(v))))
            form.addRow("Offset X:", ox_sp)

            oy_sp = QDoubleSpinBox()
            oy_sp.setRange(-1000.0, 1000.0)
            oy_sp.setSingleStep(4.0)
            oy_sp.setSuffix(" px")
            oy_sp.setValue(float(getattr(style, "texture_offset_y", 0.0) or 0.0))
            oy_sp.valueChanged.connect(lambda v: (setattr(style, "texture_offset_y", float(v)), _pv("texture_offset_y", float(v))))
            form.addRow("Offset Y:", oy_sp)

            rot_sp = QDoubleSpinBox()
            rot_sp.setRange(-360.0, 360.0)
            rot_sp.setSingleStep(5.0)
            rot_sp.setSuffix("°")
            rot_sp.setValue(float(getattr(style, "texture_rotation", 0.0) or 0.0))
            rot_sp.valueChanged.connect(lambda v: (setattr(style, "texture_rotation", float(v)), _pv("texture_rotation", float(v))))
            form.addRow("Rotation:", rot_sp)

            def _reset_tex_tf() -> None:
                sc_sp.setValue(1.0)
                ox_sp.setValue(0.0)
                oy_sp.setValue(0.0)
                rot_sp.setValue(0.0)

            rst_btn = QPushButton("Reset Zoom / Position")
            rst_btn.clicked.connect(_reset_tex_tf)
            form.addRow(rst_btn)
        elif mode == "crayon":
            lw = QDoubleSpinBox()
            lw.setRange(1.0, 100.0)
            lw.setSuffix(" px")
            lw.setValue(float(getattr(style, "crayon_line_width", max(1.0, style.stroke_width))))
            lw.valueChanged.connect(lambda v: (setattr(style, "crayon_line_width", float(v)), _pv("line_width", float(v))))
            dn = QSpinBox()
            dn.setRange(1, 100)
            dn.setSuffix("%")
            dn.setValue(int(getattr(style, "crayon_density", 90)))
            dn.valueChanged.connect(lambda v: (setattr(style, "crayon_density", int(v)), _pv("density", int(v))))
            erase_chk = QCheckBox("Erase to background")
            erase_chk.toggled.connect(lambda c: _pv("erase_bg", c))
            boil_chk = QCheckBox("Line boil")
            boil_chk.toggled.connect(lambda c: _pv("line_boil", c))
            form.addRow("Line width", lw)
            form.addRow("Density", dn)
            form.addRow(erase_chk)
            form.addRow(boil_chk)
        elif mode == "splotchy":
            mag = QSpinBox()
            mag.setRange(1, 100)
            mag.setValue(24)
            mag.valueChanged.connect(lambda v: _pv("magnitude", int(v)))
            sc = QSpinBox()
            sc.setRange(1, 300)
            sc.setValue(int(getattr(style, "splotchy_scale", 48)))
            sc.valueChanged.connect(lambda v: (setattr(style, "splotchy_scale", float(v)), _pv("scale_val", int(v))))
            mono_chk = QCheckBox("Monochrome")
            mono_chk.toggled.connect(lambda c: _pv("monochrome", c))
            form.addRow("Magnitude", mag)
            form.addRow("Scale", sc)
            form.addRow(mono_chk)
        elif mode == "spots":
            for lbl, attr, val in [
                ("Spot length", "spot_length", int(getattr(style, "spots_scale", 36))),
                ("Spot width", "spot_width", 12),
                ("Length spacing", "len_spacing", 96),
                ("Width spacing", "wid_spacing", 24),
            ]:
                sp = QSpinBox()
                sp.setRange(1, 300)
                sp.setSuffix(" px")
                sp.setValue(val)
                if attr == "spot_length":
                    sp.valueChanged.connect(lambda v, a=attr: (setattr(style, "spots_scale", float(v)), _pv(a, int(v))))
                else:
                    sp.valueChanged.connect(lambda v, a=attr: _pv(a, int(v)))
                form.addRow(lbl, sp)
            ang = QSpinBox()
            ang.setRange(-360, 360)
            ang.setSuffix("°")
            ang.setValue(45)
            ang.valueChanged.connect(lambda v: _pv("angle_deg", float(v)))
            form.addRow("Angle", ang)
            col_btn = QPushButton("Spot color")
            col_btn.clicked.connect(self._pick_preview_color)
            form.addRow(col_btn)

        body.addLayout(form)
        root.addLayout(body)

        btns = QHBoxLayout()
        btns.addStretch(1)
        ok_btn = QPushButton("OK")
        ok_btn.clicked.connect(self._accept_and_emit)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btns.addWidget(ok_btn)
        btns.addWidget(cancel_btn)
        root.addLayout(btns)

    def _pick_preview_color(self) -> None:
        c = QColorDialog.getColor(QColor(self._preview.color), self, "Pick Effect Color")
        if c.isValid():
            if self._mode in ("halo", "glow"):
                self._style.glow_color = c.name()
            self._preview.color = c.name()
            self._preview.update()
            self._state.scene_dirty.emit()

    def _sync_gradient_keyframes(self) -> None:
        from src.core.model.layers import VectorLayer
        lyr = self._state.get_selected_layer()
        if not isinstance(lyr, VectorLayer) or not lyr.paths:
            return
        for vp in lyr.paths:
            if vp.style is self._style:
                self._state.set_shape_style_property(lyr, vp, "fill_color", self._style.fill_color)
                self._state.set_shape_style_property(lyr, vp, "gradient_color2", self._style.gradient_color2)
                self._state.set_shape_style_property(lyr, vp, "gradient_angle", float(self._style.gradient_angle))
                self._state.set_shape_style_property(lyr, vp, "gradient_enabled", bool(self._style.gradient_enabled))
                if len(getattr(self._style, "gradient_stops", []) or []) >= 2:
                    self._style.gradient_stops[0] = (self._style.gradient_stops[0][0], self._style.fill_color)
                    self._style.gradient_stops[-1] = (self._style.gradient_stops[-1][0], self._style.gradient_color2)
                    for idx_s, (pos_s, col_s) in enumerate(self._style.gradient_stops):
                        self._state.set_shape_style_property(lyr, vp, f"gradient_stop_{idx_s}:color", str(col_s))
                        self._state.set_shape_style_property(lyr, vp, f"gradient_stop_{idx_s}:pos", float(pos_s))
                break

    def _pick_gradient_start_color(self) -> None:
        from src.ui.components.color_widget import pick_color_with_alpha
        cur = getattr(self._style, "fill_color", "#FFFFFF")
        hx = pick_color_with_alpha(cur, self, "Gradient Start Color")
        if hx is not None:
            self._style.fill_color = hx
            self._sync_gradient_keyframes()
            self._preview.update()
            self._state.scene_dirty.emit()

    def _pick_gradient_color(self) -> None:
        from src.ui.components.color_widget import pick_color_with_alpha
        cur = getattr(self._style, "gradient_color2", "#22D3EE")
        hx = pick_color_with_alpha(cur, self, "Gradient End Color")
        if hx is not None:
            self._style.gradient_color2 = hx
            self._sync_gradient_keyframes()
            self._preview.color = hx
            self._preview.update()
            self._state.scene_dirty.emit()

    def _pick_texture(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select Texture", "", "Images (*.png *.jpg *.jpeg *.webp)")
        if path:
            self._style.texture_path = path
            self._preview.texture_path = path
            self._preview.update()
            self._state.scene_dirty.emit()

    def reject(self) -> None:
        for k, v in vars(self._style_backup).items():
            setattr(self._style, k, v)
        self._state.scene_dirty.emit()
        super().reject()

    def _accept_and_emit(self) -> None:
        if self._mode == "gradient":
            self._sync_gradient_keyframes()
        self._state.scene_dirty.emit()
        self.accept()
