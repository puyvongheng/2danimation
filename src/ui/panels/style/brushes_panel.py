"""PRO NATURAL MEDIA BRUSH ENGINE — Dark studio brush library, 3D tip previews & live tuning."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from src.core.brushes.abr_loader import (
    create_custom_brush,
    export_brush_to_file,
    get_abr_tip,
    import_brush_file,
    update_custom_brush,
)
from src.core.brushes.natural_media import (
    NATURAL_BRUSH_SPECS,
    NATURAL_CATEGORIES,
    ensure_natural_media_previews,
    get_natural_brush_spec,
)
from src.core.model.layers import ImageLayer, VectorLayer
from src.state.studio_state import StudioState
from src.ui.components.spinner import MathDoubleSpinBox as QDoubleSpinBox
from src.ui.icons import get_all_brush_entries


class _PressureCurveWidget(QWidget):
    """Compact live pressure-sensitivity curve display for the active brush."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._curve: tuple[float, float, float, float] = (0.0, 0.25, 0.65, 1.0)
        self.setFixedHeight(36)
        self.setMinimumWidth(90)

    def set_curve(self, curve: tuple[float, float, float, float]) -> None:
        self._curve = curve
        self.update()

    def paintEvent(self, _ev) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        p.fillRect(self.rect(), QColor("#FFFFFF" if light else "#0E121A"))
        p.setPen(QPen(QColor("#CBD5E1" if light else "#283244"), 1.0))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        for gx in (0.33, 0.66):
            p.drawLine(QPointF(w * gx, 2), QPointF(w * gx, h - 2))
        p.drawLine(QPointF(2, h * 0.5), QPointF(w - 2, h * 0.5))
        c = self._curve
        qp = QPainterPath()
        qp.moveTo(4, h - 4 - c[0] * (h - 8))
        qp.cubicTo(
            w * 0.34, h - 4 - c[1] * (h - 8),
            w * 0.68, h - 4 - c[2] * (h - 8),
            w - 4, h - 4 - c[3] * (h - 8),
        )
        p.setPen(QPen(QColor("#2563EB" if light else "#38BDF8"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(qp)
        p.end()


class _NaturalBrushCard(QFrame):
    """Dark studio catalog card showing 3D tip icon, name, Khmer subtitle & textured stroke strip."""

    def __init__(
        self,
        preset_id: str,
        title: str,
        subtitle: str,
        tip_pixmap: QPixmap | None,
        stroke_pixmap: QPixmap | None,
        on_click,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._pid = preset_id
        self._on_click = on_click
        self._selected = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(56)

        row = QHBoxLayout(self)
        row.setContentsMargins(6, 4, 6, 4)
        row.setSpacing(8)

        tip_lbl = QLabel()
        self._tip_lbl = tip_lbl
        tip_lbl.setFixedSize(44, 44)
        tip_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if tip_pixmap is not None and not tip_pixmap.isNull():
            tip_lbl.setPixmap(tip_pixmap.scaled(42, 42, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        else:
            from src.ui.modern_icons import make_studio_icon
            tip_lbl.setPixmap(make_studio_icon("fx_sparkles", size=18).pixmap(18, 18))
        tip_lbl.setObjectName("BrushTipBox")
        row.addWidget(tip_lbl)

        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(2)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        name_lbl = QLabel(title)
        name_lbl.setObjectName("BrushCardTitle")
        top.addWidget(name_lbl)
        if subtitle:
            sub_lbl = QLabel(subtitle)
            sub_lbl.setObjectName("BrushCardSub")
            top.addWidget(sub_lbl)
        top.addStretch()
        col.addLayout(top)

        st_lbl = QLabel()
        st_lbl.setFixedHeight(26)
        st_lbl.setScaledContents(True)
        if stroke_pixmap is not None and not stroke_pixmap.isNull():
            st_lbl.setPixmap(stroke_pixmap)
        st_lbl.setObjectName("BrushStrokeBox")
        col.addWidget(st_lbl)
        row.addLayout(col, 1)
        self._apply_style()

    def set_selected(self, selected: bool) -> None:
        if self._selected != selected:
            self._selected = selected
            self._apply_style()

    def apply_theme_styles(self) -> None:
        self._apply_style()

    def _apply_style(self) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        bg = ("#DBEAFE" if light else "#172336") if self._selected else ("#FFFFFF" if light else "#121721")
        bdr = ("#2563EB" if light else "#38BDF8") if self._selected else ("#CBD5E1" if light else "#252E40")
        bw = "1.5px" if self._selected else "1px"
        hov_bg = "#EFF6FF" if light else "#161D2B"
        hov_bdr = "#60A5FA" if light else "#475569"
        t_fg = "#0F172A" if light else "#F1F5F9"
        s_fg = "#475569" if light else "#64748B"
        self.setStyleSheet(
            f"_NaturalBrushCard {{ background: {bg}; border: {bw} solid {bdr}; border-radius: 0px; }}"
            f"_NaturalBrushCard:hover {{ border-color: {hov_bdr}; background: {hov_bg}; }}"
            f"QLabel#BrushCardTitle {{ color: {t_fg}; font-weight: bold; font-size: 11px; background: transparent; border: none; }}"
            f"QLabel#BrushCardSub {{ color: {s_fg}; font-size: 9px; background: transparent; border: none; }}"
            "QLabel#BrushTipBox { background: #0F141D; border: 1px solid #263042; border-radius: 0px; }"
            "QLabel#BrushStrokeBox { border: 1px solid #252E3F; border-radius: 0px; background: #1E2430; }"
        )

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_click(self._pid)
        super().mousePressEvent(event)


class BrushesPanel(QWidget):
    """PRO NATURAL MEDIA BRUSH ENGINE — dark studio catalog, 3D tips, live curve & .abr manager."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._cards: dict[str, _NaturalBrushCard] = {}
        self._active_cat = "natural_all"
        self._search_text = ""

        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)
        outer.setSpacing(5)
        self.setObjectName("ModernBrushesPanel")
        self.apply_theme_styles()

        # Luxury studio header
        hdr_frame = QFrame()
        hdr_frame.setObjectName("BrushHeader")
        hf = QVBoxLayout(hdr_frame)
        hf.setContentsMargins(8, 5, 8, 5)
        hf.setSpacing(1)
        t_lbl = QLabel("PRO NATURAL MEDIA BRUSH ENGINE")
        t_lbl.setObjectName("BrushTitle")
        hf.addWidget(t_lbl)
        sub_row = QHBoxLayout()
        sub_row.setContentsMargins(0, 0, 0, 0)
        s_lbl = QLabel("29 Realistic Tips  •  Pencils · Watercolor · Oil · Ink · Charcoal · Smudge")
        s_lbl.setObjectName("BrushSub")
        sub_row.addWidget(s_lbl, 1)
        self._active_lbl = QLabel(self._state.brush_preset)
        self._active_lbl.setObjectName("BrushActive")
        sub_row.addWidget(self._active_lbl)
        hf.addLayout(sub_row)
        outer.addWidget(hdr_frame)

        # Search input
        self._search_edit = QLineEdit()
        self._search_edit.setObjectName("BrushSearch")
        self._search_edit.setPlaceholderText("Search brushes (2B, sable, impasto, 0.1mm, charcoal, .abr...)")
        self._search_edit.setClearButtonEnabled(True)
        self._search_edit.textChanged.connect(self._on_filter_changed)
        outer.addWidget(self._search_edit)

        # Structured Natural Media category pills (2 compact rows so panel stays sleek at narrow width!)
        self._cat_group = QButtonGroup(self)
        cat_rows = [
            [("natural_all", "All Pro"), ("pencils", "Pencils"), ("watercolor", "Watercolor"), ("oil", "Oil/Impasto"), ("fine_tip", "Fine Tip")],
            [("charcoal", "Charcoal"), ("smudge", "Smudge"), ("ink", "Ink"), ("fx", "FX/Other"), ("custom", ".abr")],
        ]
        for cr in cat_rows:
            r_lay = QHBoxLayout()
            r_lay.setSpacing(3)
            for cid, clbl in cr:
                cb = QPushButton(clbl)
                cb.setObjectName("BrushCat")
                cb.setCheckable(True)
                cb.setChecked(cid == "natural_all")
                cb.setFixedHeight(22)
                cb.clicked.connect(lambda _c=False, cat=cid: self._set_category(cat))
                self._cat_group.addButton(cb)
                r_lay.addWidget(cb)
            outer.addLayout(r_lay)

        # Scrollable studio brush catalog
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { background: transparent; }")
        self._list_host = QWidget()
        self._list_lay = QVBoxLayout(self._list_host)
        self._list_lay.setContentsMargins(0, 2, 2, 2)
        self._list_lay.setSpacing(5)
        self._rebuild_list()
        scroll.setWidget(self._list_host)
        outer.addWidget(scroll, stretch=1)

        # Quick .abr / custom actions
        act_row = QHBoxLayout()
        act_row.setSpacing(4)
        for lbl, tip, fn in [
            ("+ From Selection", "Create a custom brush from selected Vector shape or Image", self._on_create_from_selection),
            ("Import .abr", "Import .abr, .animbrush, or .png brush file", self._on_import_abr),
            ("Save / Share", "Export selected custom/.abr brush to .animbrush", self._on_share_brush),
        ]:
            b = QPushButton(lbl)
            b.setObjectName("BrushAct")
            b.setFixedHeight(22)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            act_row.addWidget(b)
        outer.addLayout(act_row)

        # Bottom live pressure curve + tuning controls
        tune_frame = QFrame()
        tune_frame.setObjectName("BrushTune")
        tf_row = QHBoxLayout(tune_frame)
        tf_row.setContentsMargins(6, 5, 6, 5)
        tf_row.setSpacing(8)

        curve_col = QVBoxLayout()
        curve_col.setSpacing(2)
        cl = QLabel("Pressure")
        cl.setObjectName("BrushSub")
        curve_col.addWidget(cl)
        self._pressure_widget = _PressureCurveWidget()
        curve_col.addWidget(self._pressure_widget)
        tf_row.addLayout(curve_col)

        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setVerticalSpacing(3)
        self._size_spin = QDoubleSpinBox()
        self._size_spin.setRange(1.0, 300.0)
        self._size_spin.setSuffix(" px")
        self._size_spin.setValue(self._state.brush_size)
        self._size_spin.valueChanged.connect(lambda v: setattr(self._state, "brush_size", v))
        form.addRow("Size:", self._size_spin)

        self._op_spin = QDoubleSpinBox()
        self._op_spin.setRange(0.05, 1.0)
        self._op_spin.setSingleStep(0.05)
        self._op_spin.setValue(self._state.brush_opacity)
        self._op_spin.valueChanged.connect(lambda v: setattr(self._state, "brush_opacity", v))
        form.addRow("Opacity:", self._op_spin)

        self._spacing_spin = QDoubleSpinBox()
        self._spacing_spin.setRange(0.05, 1.50)
        self._spacing_spin.setSingleStep(0.05)
        self._spacing_spin.setValue(0.25)
        self._spacing_spin.valueChanged.connect(self._on_spacing_changed)
        form.addRow("Spacing:", self._spacing_spin)
        tf_row.addLayout(form, 1)
        outer.addWidget(tune_frame)

        chk_row = QHBoxLayout()
        self._weld_chk = QCheckBox("Auto-Weld Ends")
        self._weld_chk.setChecked(self._state.brush_auto_weld)
        self._weld_chk.toggled.connect(lambda c: setattr(self._state, "brush_auto_weld", c))
        self._taper_chk = QCheckBox("Taper Ends")
        self._taper_chk.setChecked(self._state.brush_taper)
        self._taper_chk.toggled.connect(lambda c: setattr(self._state, "brush_taper", c))
        chk_row.addWidget(self._weld_chk)
        chk_row.addWidget(self._taper_chk)
        chk_row.addStretch()
        outer.addLayout(chk_row)

        self._state.tool_changed.connect(lambda *_a: self._sync_checked())
        self._sync_checked()

    @staticmethod
    def _brush_category(pid: str) -> str:
        spec = get_natural_brush_spec(pid)
        if spec is not None:
            return spec.category
        if pid.startswith("abr:"):
            return "custom"
        if pid in ("ink", "fountain_pen", "pencil", "marker", "calligraphy", "dotted", "dashed", "stitch", "double_line",
                   "pointed_nib", "hatched_pen", "pencil_sketchy_01", "pencil_sketchy_02", "pencil_flat", "pencil_shader", "pencil_noisy"):
            return "ink"
        return "fx"

    def _set_category(self, cat: str) -> None:
        self._active_cat = cat
        self._rebuild_list()

    def _on_filter_changed(self, text: str) -> None:
        self._search_text = text.strip().lower()
        self._rebuild_list()

    def _clear_list(self) -> None:
        while self._list_lay.count():
            it = self._list_lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        self._cards.clear()

    def _add_section_header(self, title: str, subtitle: str) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        title_col = "#0369A1" if light else "#7DD3FC"
        sub_col = "#64748B" if light else "#94A3B8"
        lbl = QLabel(f"{title}  ·  <span style='color:{sub_col};font-weight:normal;'>{subtitle}</span>")
        lbl.setTextFormat(Qt.TextFormat.RichText)
        lbl.setStyleSheet(f"color: {title_col}; font-size: 10px; font-weight: bold; letter-spacing: 0.6px; padding: 4px 2px 1px 2px;")
        self._list_lay.addWidget(lbl)

    def _rebuild_list(self) -> None:
        self._clear_list()
        q = self._search_text

        # 1) Pro Natural Media categories (with 3D brush tips & textured stroke strips!)
        if self._active_cat in ("natural_all", "pencils", "watercolor", "oil", "fine_tip", "charcoal", "smudge"):
            for cat_id, cat_title, cat_km in NATURAL_CATEGORIES:
                if self._active_cat != "natural_all" and self._active_cat != cat_id:
                    continue
                specs = [
                    s for s in NATURAL_BRUSH_SPECS
                    if s.category == cat_id and (not q or q in s.name.lower() or q in s.subtitle_km.lower() or q in s.preset_id.lower() or q in cat_title.lower())
                ]
                if not specs:
                    continue
                self._add_section_header(cat_title, cat_km)
                for s in specs:
                    tp, sp = ensure_natural_media_previews(s.preset_id)
                    card = _NaturalBrushCard(
                        s.preset_id,
                        s.name,
                        s.subtitle_km,
                        QPixmap(str(tp)) if tp.exists() else None,
                        QPixmap(str(sp)) if sp.exists() else None,
                        self._select_preset,
                    )
                    self._list_lay.addWidget(card)
                    self._cards[s.preset_id] = card

        # 2) Legacy vector / FX / .abr brushes
        if self._active_cat in ("natural_all", "ink", "fx", "custom"):
            legacy_entries = [
                (pid, plbl, ico) for (pid, plbl, ico) in get_all_brush_entries(dark_bg=True)
                if get_natural_brush_spec(pid) is None
                and (self._active_cat == "natural_all" and not q or self._active_cat == self._brush_category(pid) or (q and (q in plbl.lower() or q in pid.lower())))
            ]
            if self._active_cat == "natural_all" and q:
                legacy_entries = [e for e in legacy_entries if q in e[1].lower() or q in e[0].lower()]
            if legacy_entries and self._active_cat in ("ink", "fx", "custom", "natural_all"):
                if legacy_entries:
                    hdr_t = ".ABR & CUSTOM BRUSHES" if self._active_cat == "custom" else "STUDIO INK & FX LIBRARY"
                    self._add_section_header(hdr_t, "ជក់ទឹកខ្មៅ & FX")
                    for pid, plbl, ico in legacy_entries:
                        pm = ico.pixmap(QSize(180, 26))
                        card = _NaturalBrushCard(pid, plbl.split(" (")[0], "", None, pm, self._select_preset)
                        self._list_lay.addWidget(card)
                        self._cards[pid] = card

        self._list_lay.addStretch(1)
        self._sync_checked()

    def _on_import_abr(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import Brush (.abr / .animbrush / .png)",
            "",
            "Brush Files (*.abr *.animbrush *.png);;Photoshop Brushes (*.abr);;Shareable Brush (*.animbrush);;PNG (*.png)",
        )
        if not path:
            return
        try:
            tips = import_brush_file(path)
        except Exception as exc:
            QMessageBox.warning(self, "Import Brush Failed", str(exc))
            return
        if not tips:
            QMessageBox.information(self, "Import Brush", "No brush tips found in this file.")
            return
        self._rebuild_list()
        self._select_preset(tips[0].preset_id)

    def _on_create_from_selection(self) -> None:
        from src.engine.renderer import rasterize_layer_to_brush_rgba
        from src.ui.components.anchored_prompt import AnchoredTextPrompt

        layer = self._state.get_selected_layer()
        if not isinstance(layer, (VectorLayer, ImageLayer)):
            QMessageBox.information(self, "Create Brush", "Select a Vector shape or Image layer first.")
            return
        rgba = rasterize_layer_to_brush_rgba(layer, self._state.selected_path_idx, float(self._state.current_frame))
        if rgba is None or rgba[..., 3].max() <= 4:
            QMessageBox.information(self, "Create Brush", "Selected layer/shape is empty.")
            return
        name = AnchoredTextPrompt.ask(
            self,
            "Create Brush Name:",
            default_text=layer.name,
            anchor_widget=self.sender() if isinstance(self.sender(), QWidget) else self,
        )
        if not name:
            return
        tip = create_custom_brush(name, rgba[..., 3], spacing=self._spacing_spin.value(), rgba=rgba)
        self._rebuild_list()
        self._select_preset(tip.preset_id)

    def _on_share_brush(self) -> None:
        pid = self._state.brush_preset
        tip = get_abr_tip(pid)
        if tip is None:
            QMessageBox.information(self, "Save / Share Brush", "Select a custom or .abr brush first to export/share.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Shareable Brush", f"{tip.name}.animbrush", "Shareable Brush (*.animbrush)"
        )
        if not path:
            return
        export_brush_to_file(pid, path)

    def _on_spacing_changed(self, val: float) -> None:
        pid = self._state.brush_preset
        if pid.startswith("abr:"):
            update_custom_brush(pid, spacing=val)
            self._state.scene_dirty.emit()

    def _sync_checked(self) -> None:
        cur = self._state.brush_preset
        spec = get_natural_brush_spec(cur)
        if hasattr(self, "_active_lbl"):
            self._active_lbl.setText(spec.name if spec is not None else cur)
        if hasattr(self, "_pressure_widget"):
            self._pressure_widget.set_curve(spec.pressure_curve if spec is not None else (0.0, 0.25, 0.65, 1.0))
        for pid, card in self._cards.items():
            card.set_selected(pid == cur)
        if hasattr(self, "_size_spin"):
            self._size_spin.blockSignals(True)
            self._size_spin.setValue(float(self._state.brush_size))
            self._size_spin.blockSignals(False)
        if hasattr(self, "_op_spin"):
            self._op_spin.blockSignals(True)
            self._op_spin.setValue(float(self._state.brush_opacity))
            self._op_spin.blockSignals(False)
        tip = get_abr_tip(cur)
        if tip is not None and hasattr(self, "_spacing_spin"):
            self._spacing_spin.blockSignals(True)
            self._spacing_spin.setValue(float(tip.spacing))
            self._spacing_spin.blockSignals(False)

    def _select_preset(self, preset_id: str) -> None:
        self._state.brush_preset = preset_id
        spec = get_natural_brush_spec(preset_id)
        if spec is not None:
            # Apply realistic default opacity / scale feel without clobbering user's chosen stroke color!
            self._state.brush_opacity = float(spec.opacity_mul)
        self._sync_checked()
        layer = self._state.get_selected_layer()
        if isinstance(layer, VectorLayer) and layer.paths:
            idx = self._state.selected_path_idx
            targets = [layer.paths[idx]] if (idx is not None and 0 <= idx < len(layer.paths)) else layer.paths
            self._state.begin_undo_transaction(f"Brush Preset: {preset_id}")
            for vp in targets:
                vp.style.brush_preset = preset_id
            self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        bg = "#F1F5F9" if light else "#0D1118"
        fg = "#0F172A" if light else "#E2E8F0"
        hdr_bg = "#FFFFFF" if light else "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #141B29, stop:1 #1A2438)"
        hdr_bdr = "#CBD5E1" if light else "#2B3952"
        title_fg = "#0284C7" if light else "#38BDF8"
        sub_fg = "#475569" if light else "#94A3B8"
        act_fg = "#B45309" if light else "#FDE68A"
        in_bg = "#FFFFFF" if light else "#141923"
        in_bdr = "#CBD5E1" if light else "#2B3548"
        pill_bg = "#FFFFFF" if light else "#131924"
        pill_bdr = "#CBD5E1" if light else "#2C374C"
        pill_fg = "#334155" if light else "#CBD5E1"
        tune_bg = "#FFFFFF" if light else "#131823"
        tune_bdr = "#CBD5E1" if light else "#263144"
        self.setStyleSheet(
            f"QWidget#ModernBrushesPanel {{ background-color: {bg}; color: {fg}; }}"
            f"QFrame#BrushHeader {{ background: {hdr_bg}; border: 1px solid {hdr_bdr}; border-radius: 0px; }}"
            f"QLabel#BrushTitle {{ color: {title_fg}; font-weight: bold; font-size: 11px; letter-spacing: 0.7px; border: none; background: transparent; }}"
            f"QLabel#BrushSub {{ color: {sub_fg}; font-size: 9px; border: none; background: transparent; }}"
            f"QLabel#BrushActive {{ color: {act_fg}; font-size: 10px; font-weight: bold; border: none; background: transparent; }}"
            f"QLineEdit#BrushSearch {{ background: {in_bg}; color: {fg}; border: 1px solid {in_bdr}; border-radius: 0px; padding: 3px 8px; font-size: 11px; }}"
            f"QPushButton#BrushCat {{ background: {pill_bg}; color: {pill_fg}; border: 1px solid {pill_bdr}; border-radius: 0px; font-size: 10px; padding: 0 5px; }}"
            "QPushButton#BrushCat:checked { background: #2563EB; color: #FFFFFF; border-color: #3B82F6; font-weight: bold; }"
            f"QPushButton#BrushAct {{ background: {pill_bg}; color: {pill_fg}; border: 1px solid {pill_bdr}; border-radius: 0px; font-size: 10px; padding: 0 6px; }}"
            f"QPushButton#BrushAct:hover {{ border-color: {title_fg}; color: {fg}; }}"
            f"QFrame#BrushTune {{ background: {tune_bg}; border: 1px solid {tune_bdr}; border-radius: 0px; }}"
            f"QFrame#BrushTune QLabel {{ color: {fg}; border: none; background: transparent; }}"
        )
        for card in getattr(self, "_cards", {}).values():
            card.apply_theme_styles()
        if hasattr(self, "_pressure_widget"):
            self._pressure_widget.update()
