"""Draw/Vector/Text/Scatter tool option builders for ToolOptionsBar."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QCheckBox, QColorDialog, QComboBox, QFontComboBox, QPushButton, QSlider

from src.core.math.vec2 import Vec2
from src.core.math.vector_ops import get_point_curvature, set_point_curvature
from src.core.model.layers import Layer, TextLayer, VectorLayer
from src.core.model.types import ToolType
from src.ui.components.spinner import MathDoubleSpinBox as QDoubleSpinBox


class DrawToolOptionsMixin:
    """Option builders for Vector Drawing, Brushes, Curvature, Points, Scatter & Text tools."""

    def _build_draw_tool_options(self, tool: ToolType) -> bool:
        if tool in (ToolType.DRAW_SHAPE, ToolType.RECTANGLE, ToolType.ELLIPSE):
            auto_fill = QCheckBox("Auto-fill")
            auto_fill.setChecked(bool(getattr(self._state, "draw_auto_fill", True)))
            auto_fill.toggled.connect(lambda c: setattr(self._state, "draw_auto_fill", c))
            auto_stroke = QCheckBox("Auto-stroke")
            auto_stroke.setChecked(bool(getattr(self._state, "draw_auto_stroke", True)))
            auto_stroke.toggled.connect(lambda c: setattr(self._state, "draw_auto_stroke", c))
            self._layout.addWidget(auto_fill)
            self._layout.addWidget(auto_stroke)
            active_kind = "ellipse" if tool == ToolType.ELLIPSE else ("rectangle" if tool == ToolType.RECTANGLE else self._state.draw_shape_kind)

            def _pick_shape_kind(_c=False, k=""):
                self._state.draw_shape_kind = k
                if self._state.active_tool != ToolType.DRAW_SHAPE:
                    self._state.set_tool(ToolType.DRAW_SHAPE)
                else:
                    self.rebuild()

            for sid, slbl in [
                ("rectangle", "▭ Rect"),
                ("ellipse", "◯ Oval"),
                ("polygon", "⬡ Poly"),
                ("triangle", "△ Tri"),
                ("star", "☆ Star"),
                ("arrow", "↘ Arrow"),
                ("line", "╱ Line"),
                ("blur_glass", "🧊 Blur Glass"),
            ]:
                b = self._btn(slbl, lambda _c=False, k=sid: _pick_shape_kind(False, k))
                b.setCheckable(True)
                b.setChecked(active_kind == sid)
                self._layout.addWidget(b)

            from PySide6.QtWidgets import QMenu
            from src.core.model.shapes import DRAW_SHAPE_CATALOG
            from src.ui.icons import make_shape_preview_icon

            cat_match = next((lbl for sid, lbl, _cat in DRAW_SHAPE_CATALOG if sid == active_kind), None)
            more_btn = QPushButton(f"{cat_match.split(' (')[0]} ▾" if cat_match else "✦ More Shapes ▾")
            if cat_match is not None:
                more_btn.setIcon(make_shape_preview_icon(active_kind, 16))
            more_btn.setCheckable(True)
            more_btn.setChecked(cat_match is not None)
            more_menu = QMenu(more_btn)
            cat_menus: dict[str, QMenu] = {}
            for sid, slbl, scat in DRAW_SHAPE_CATALOG:
                sub_m = cat_menus.get(scat)
                if sub_m is None:
                    sub_m = more_menu.addMenu(scat)
                    cat_menus[scat] = sub_m
                act = sub_m.addAction(make_shape_preview_icon(sid, 18), slbl)
                act.setCheckable(True)
                act.setChecked(active_kind == sid)
                act.triggered.connect(lambda _c=False, k=sid: _pick_shape_kind(False, k))
            more_btn.setMenu(more_menu)
            self._layout.addWidget(more_btn)
            if active_kind == "polygon":
                self._layout.addWidget(self._lbl("Sides:"))
                self._layout.addWidget(self._num_spin(float(getattr(self._state, "draw_polygon_sides", 6)), 3.0, 24.0, 1.0, lambda v: setattr(self._state, "draw_polygon_sides", int(v))))
            elif active_kind == "star":
                self._layout.addWidget(self._lbl("Points:"))
                self._layout.addWidget(self._num_spin(float(getattr(self._state, "draw_star_points", 5)), 3.0, 24.0, 1.0, lambda v: setattr(self._state, "draw_star_points", int(v))))
                self._layout.addWidget(self._lbl("Inner %:"))
                self._layout.addWidget(self._num_spin(round(float(getattr(self._state, "draw_star_inner_ratio", 0.45)) * 100.0), 15.0, 90.0, 5.0, lambda v: setattr(self._state, "draw_star_inner_ratio", float(v) / 100.0)))
            self._add_quick_fx_and_vector_menus()
            return True

        if tool == ToolType.SHAPE_BUILDER:
            self._layout.addWidget(self._lbl("✨ Shape Builder: Drag across shapes to Combine (+), Alt+Click to Cut (−)"))
            def _merge_sel():
                lyr = self._state.get_selected_layer()
                idxs = list(getattr(self._state, "selected_path_indices", []))
                if isinstance(lyr, VectorLayer) and len(idxs) >= 2:
                    from src.ui.components.shape_builder import shape_builder_merge
                    shape_builder_merge(self._state, lyr, idxs)
            self._layout.addWidget(self._btn("Combine Selected (+)", _merge_sel))
            self._layout.addWidget(self._btn("Offset Path (+12px)", lambda: self._state.offset_selected_path(12.0, True)))
            return True

        if tool == ToolType.PEN:
            for lbl, attr, default in [
                ("Auto-weld", "brush_auto_weld", True),
                ("Auto-fill", "draw_auto_fill", True),
                ("Auto-stroke", "draw_auto_stroke", True),
                ("Sharp corners", "pen_sharp_corners", False),
                ("Ctrl to curve", "pen_ctrl_to_curve", False),
            ]:
                chk = QCheckBox(lbl)
                chk.setChecked(bool(getattr(self._state, attr, default)))
                if attr == "pen_ctrl_to_curve":
                    chk.setToolTip("Draw straight lines by default; hold <Ctrl> and drag to curve with Bezier handles (ទាល់តែចុច Ctrl ទើបអូសកោងបាន)")
                chk.toggled.connect(lambda c, a=attr: setattr(self._state, a, c))
                self._layout.addWidget(chk)
            self._add_quick_fx_and_vector_menus()
            return True

        if tool == ToolType.BRUSH:
            from src.ui.icons import get_all_brush_entries
            self._layout.addWidget(self._lbl("🖌 Brush:"))
            b_cb = QComboBox()
            b_cb.setFixedHeight(22)
            b_cb.setMinimumWidth(145)
            b_cb.setIconSize(QSize(56, 14))
            b_cb.addItem("Solid / None", "none")
            for pid, plbl, pico in get_all_brush_entries(dark_bg=True):
                b_cb.addItem(pico, plbl, pid)
            cur_bp = str(getattr(self._state, "brush_preset", "none") or "none")
            b_idx = b_cb.findData(cur_bp)
            if b_idx >= 0:
                b_cb.setCurrentIndex(b_idx)
            b_cb.currentIndexChanged.connect(lambda idx: (setattr(self._state, "brush_preset", str(b_cb.itemData(idx) or "none")), self._state.scene_dirty.emit()))
            self._layout.addWidget(b_cb)

            def _open_brush_dlg() -> None:
                from src.ui.components.style_dialogs import BrushSettingsDialog
                dlg = BrushSettingsDialog(self._state, None, self.window())
                if dlg.exec():
                    self.rebuild()
            b_cfg = self._btn("⚙ Brushes...", _open_brush_dlg)
            b_cfg.setToolTip("Open Brush Settings (28+ built-in & .abr brushes)")
            self._layout.addWidget(b_cfg)

            self._layout.addWidget(self._lbl("Size:"))
            sz_sp = self._num_spin(self._state.brush_size, 1.0, 300.0, 2.0, lambda v: setattr(self._state, "brush_size", v))
            sz_sp.setSuffix(" px")
            self._layout.addWidget(sz_sp)
            self._layout.addWidget(self._lbl("Opacity:"))
            op_sp = self._num_spin(round(float(getattr(self._state, "brush_opacity", 0.92)) * 100.0), 5.0, 100.0, 5.0, lambda v: setattr(self._state, "brush_opacity", max(0.05, min(1.0, v / 100.0))))
            op_sp.setSuffix("%")
            self._layout.addWidget(op_sp)
            weld = QCheckBox("Weld ends")
            weld.setChecked(self._state.brush_auto_weld)
            weld.toggled.connect(lambda c: setattr(self._state, "brush_auto_weld", c))
            af = QCheckBox("Auto-fill")
            af.setChecked(bool(getattr(self._state, "draw_auto_fill", False)))
            af.toggled.connect(lambda c: setattr(self._state, "draw_auto_fill", c))
            astr = QCheckBox("Auto-stroke")
            astr.setChecked(bool(getattr(self._state, "draw_auto_stroke", True)))
            astr.toggled.connect(lambda c: setattr(self._state, "draw_auto_stroke", c))
            taper = QCheckBox("Taper")
            taper.setChecked(self._state.brush_taper)
            taper.toggled.connect(lambda c: setattr(self._state, "brush_taper", c))
            for w in (weld, af, astr, taper):
                self._layout.addWidget(w)
            self._layout.addWidget(self._lbl("Smooth:"))
            sm_sp = self._num_spin(float(getattr(self._state, "brush_smoothing", 40.0)), 0.0, 100.0, 5.0, lambda v: setattr(self._state, "brush_smoothing", v))
            sm_sp.setSuffix("%")
            self._layout.addWidget(sm_sp)
            self._layout.addWidget(self._lbl("🦋 Symmetry:"))
            sym_cb = QComboBox()
            sym_cb.setFixedHeight(22)
            for sid, slbl in [
                ("off", "Off"),
                ("mirror_x", "Mirror ↔"),
                ("mirror_y", "Mirror ↕"),
                ("quad", "4-Way ✛"),
                ("mandala_6", "Mandala 6"),
                ("mandala_8", "Mandala 8"),
                ("mandala_12", "Mandala 12"),
            ]:
                sym_cb.addItem(slbl, sid)
            s_idx = sym_cb.findData(getattr(self._state, "symmetry_mode", "off"))
            if s_idx >= 0:
                sym_cb.setCurrentIndex(s_idx)
            sym_cb.currentIndexChanged.connect(
                lambda _i, cb=sym_cb: (
                    setattr(self._state, "symmetry_mode", str(cb.currentData() or "off")),
                    self._viewport.update() if self._viewport is not None else None,
                )
            )
            self._layout.addWidget(sym_cb)
            self._add_quick_fx_and_vector_menus(include_vector=False)
            return True

        if tool == ToolType.BLOB_BRUSH:
            self._layout.addWidget(self._lbl("Radius:"))
            sz_bl = self._num_spin(self._state.brush_size, 1.0, 300.0, 2.0, lambda v: setattr(self._state, "brush_size", v))
            sz_bl.setSuffix(" px")
            self._layout.addWidget(sz_bl)
            self._layout.addWidget(self._lbl("Opacity:"))
            op_bl = self._num_spin(round(float(getattr(self._state, "brush_opacity", 0.92)) * 100.0), 5.0, 100.0, 5.0, lambda v: setattr(self._state, "brush_opacity", max(0.05, min(1.0, v / 100.0))))
            op_bl.setSuffix("%")
            self._layout.addWidget(op_bl)
            for lbl, attr, default in [
                ("Use pen pressure", "brush_taper", True),
                ("Auto-stroke", "draw_auto_stroke", False),
                ("Merge strokes", "brush_auto_weld", True),
            ]:
                chk = QCheckBox(lbl)
                chk.setChecked(bool(getattr(self._state, attr, default)))
                chk.toggled.connect(lambda c, a=attr: setattr(self._state, a, c))
                self._layout.addWidget(chk)
            self._add_quick_fx_and_vector_menus()
            return True

        if tool == ToolType.ERASER:
            self._layout.addWidget(self._lbl("Eraser radius:"))
            self._layout.addWidget(self._num_spin(self._state.brush_size, 1.0, 300.0, 2.0, lambda v: setattr(self._state, "brush_size", v)))
            chk = QCheckBox("Use pen pressure")
            chk.setChecked(self._state.brush_taper)
            chk.toggled.connect(lambda c: setattr(self._state, "brush_taper", c))
            self._layout.addWidget(chk)
            return True

        if tool == ToolType.POINT_REDUCTION:
            self._layout.addWidget(self._lbl("Brush radius:"))
            self._layout.addWidget(self._num_spin(self._state.brush_size, 1.0, 80.0, 1.0, lambda v: setattr(self._state, "brush_size", v)))
            return True

        if tool == ToolType.MAGNET:
            self._layout.addWidget(self._lbl("Magnet radius:"))
            rad = float(getattr(self._state, "magnet_radius", 60.0))
            self._layout.addWidget(self._num_spin(rad, 5.0, 400.0, 5.0, lambda v: setattr(self._state, "magnet_radius", v)))
            chk = QCheckBox("Selected points only")
            chk.setChecked(bool(getattr(self._state, "magnet_selected_only", False)))
            chk.toggled.connect(lambda c: setattr(self._state, "magnet_selected_only", c))
            self._layout.addWidget(chk)
            return True

        if tool == ToolType.NOISE:
            self._layout.addWidget(self._lbl("Noise scale:"))
            self._layout.addWidget(self._num_spin(self._state.brush_size, 1.0, 80.0, 1.0, lambda v: setattr(self._state, "brush_size", v)))
            return True

        if tool == ToolType.DELETE_EDGE:
            return True

        if tool == ToolType.CURVATURE:
            self._build_curvature_options()
            return True

        if tool == ToolType.TRANSFORM_POINTS:
            self._add_peak_smooth_controls()
            self._layout.addWidget(self._btn("Split Curve", self._state.split_curve_on_selected_layer))
            weld = QCheckBox("Auto-weld")
            weld.setChecked(self._state.brush_auto_weld)
            weld.toggled.connect(lambda c: setattr(self._state, "brush_auto_weld", c))
            self._layout.addWidget(weld)
            sc_strk = QCheckBox("Scale Strokes")
            sc_strk.setToolTip("Scale stroke widths proportionally when resizing points")
            sc_strk.setChecked(bool(getattr(self._state, "scale_strokes_with_points", False)))
            sc_strk.toggled.connect(lambda c: setattr(self._state, "scale_strokes_with_points", c))
            self._layout.addWidget(sc_strk)
            sel_lyr = self._state.get_selected_layer()
            if (
                isinstance(sel_lyr, VectorLayer)
                and self._viewport is not None
                and self._viewport.get_selected_points_transform_info(sel_lyr) is not None
            ):
                self._add_point_transform_controls(sel_lyr)
            else:
                self._add_layer_transform_controls(sel_lyr)
            self._add_quick_fx_and_vector_menus()
            return True

        if tool in (ToolType.PERSPECTIVE_POINTS, ToolType.SHEAR_POINTS, ToolType.BEND_POINTS):
            self._add_peak_smooth_controls()
            return True

        if tool == ToolType.SELECT:
            self._add_quick_fx_and_vector_menus()
            return True

        if tool == ToolType.SCATTER_BRUSH:
            self._build_scatter_brush_options()
            return True

        if tool == ToolType.TEXT:
            self._build_text_tool_options()
            return True

        return False

    def _add_quick_fx_and_vector_menus(self, *, include_vector: bool = True) -> None:
        from PySide6.QtWidgets import QMenu
        from src.ui.components.quick_fx_presets import populate_quick_fx_menu, populate_quick_vector_menu

        def _open_fx_dlg() -> None:
            lyr = self._state.get_selected_layer()
            if lyr is None:
                return
            from src.ui.dialogs.layer_settings.dialog import LayerSettingsDialog
            LayerSettingsDialog(self._state, lyr, self.window(), initial_tab="effects").exec()

        from PySide6.QtCore import QSize
        from src.ui.modern_icons import make_studio_icon

        fx_btn = QPushButton("FX ▾")
        fx_btn.setIcon(make_studio_icon("fx_sparkles", size=12))
        fx_btn.setIconSize(QSize(12, 12))
        fx_btn.setFixedHeight(22)
        fx_btn.setToolTip("Quick 1-Click Shape & Layer FX presets (Sticker, Neon, Glass, Gradient, Shadow...)")
        fx_menu = QMenu(fx_btn)
        populate_quick_fx_menu(fx_menu, self._state, open_layer_fx_cb=_open_fx_dlg)
        fx_btn.setMenu(fx_menu)
        self._layout.addWidget(fx_btn)

        if include_vector:
            vec_btn = QPushButton("Vector ▾")
            vec_btn.setIcon(make_studio_icon("bolt", size=12))
            vec_btn.setIconSize(QSize(12, 12))
            vec_btn.setFixedHeight(22)
            vec_btn.setToolTip("Quick Vector actions (Boolean, Offset, Smooth/Peak, Repeat, Stroke Profile...)")
            vec_menu = QMenu(vec_btn)
            populate_quick_vector_menu(vec_menu, self._state, viewport=self._viewport)
            vec_btn.setMenu(vec_menu)
            self._layout.addWidget(vec_btn)

    def _build_curvature_options(self) -> None:
        lyr = self._state.get_selected_layer()
        grp_cb = QComboBox()
        grp_cb.addItem("Select Group", -1)
        if isinstance(lyr, VectorLayer):
            grp_cb.addItem("All Points", -2)
            for p_i, vp in enumerate(lyr.paths):
                grp_cb.addItem(f"{vp.name or f'Path {p_i + 1}'}", p_i)

        def _pick_group(idx: int) -> None:
            if not isinstance(lyr, VectorLayer) or self._viewport is None:
                return
            gid = grp_cb.itemData(idx)
            if gid == -2:
                self._viewport._selected_vector_points = {
                    (pi, pti) for pi, vp in enumerate(lyr.paths) for pti in range(len(vp.points))
                }
            elif isinstance(gid, int) and 0 <= gid < len(lyr.paths):
                self._viewport._selected_vector_points = {(gid, pti) for pti in range(len(lyr.paths[gid].points))}
            self._viewport.update()

        grp_cb.currentIndexChanged.connect(_pick_group)
        self._layout.addWidget(grp_cb)

        init_k = self._get_initial_curvature(lyr, default=0.3000)

        self._layout.addWidget(self._lbl("Curvature:"))
        curv_sl = self._make_curvature_slider(init_k)
        self._curv_slider = curv_sl
        self._layout.addWidget(curv_sl)

        curv_sp = self._num_spin(init_k, 0.0, 2.0, 0.05, lambda v: self._apply_curvature(v))
        curv_sp.setDecimals(4)
        curv_sp.setFixedWidth(74)
        self._curv_spin = curv_sp
        self._layout.addWidget(curv_sp)

        self._layout.addWidget(self._btn("⋀ Peak", lambda: self._apply_curvature(0.0)))
        self._layout.addWidget(self._btn("⋂ Smooth", lambda: self._apply_curvature(0.55)))

        def _toggle_sign_curv() -> None:
            cur_val = curv_sp.value()
            self._apply_curvature(0.0 if cur_val > 0.05 else 0.55)

        pm_btn = self._btn("+/-", _toggle_sign_curv)
        pm_btn.setToolTip("Toggle Peak / Smooth curvature")
        self._layout.addWidget(pm_btn)
        self._layout.addWidget(self._btn("Reset", lambda: self._apply_curvature(0.30)))

        bez_btn = QPushButton("⌒ Handles")
        bez_btn.setCheckable(True)
        bez_btn.setFixedHeight(22)
        bez_btn.setStyleSheet(
            "QPushButton { padding: 1px 8px; font-size: 11px; }"
            "QPushButton:checked { background: #1e6091; color: #ffffff; border: 1px solid #38bdf8; }"
        )
        bez_btn.setChecked(bool(getattr(self._state, "curvature_show_handles", True)))
        bez_btn.setToolTip("Show Bezier Handles")

        def _toggle_handles(checked: bool) -> None:
            self._state.curvature_show_handles = checked
            if self._viewport is not None:
                self._viewport.update()

        bez_btn.toggled.connect(_toggle_handles)
        self._layout.addWidget(bez_btn)

    def _build_text_tool_options(self) -> None:
        from PySide6.QtCore import QSize
        from src.core.presets.text_styles import TEXT_POP_MOTIONS
        from src.ui.modern_icons import make_studio_icon

        sel = self._state.get_selected_layer()
        add_txt_btn = self._btn("Add Text", lambda: (
            self._state.insert_text_or_speech_bubble("សួស្តី! Text", speech_bubble=False),
            self.rebuild(),
        ))
        add_txt_btn.setIcon(make_studio_icon("plus", size=12))
        add_txt_btn.setIconSize(QSize(12, 12))
        add_txt_btn.setToolTip("Insert a new Khmer / English Text Layer at current frame")
        self._layout.addWidget(add_txt_btn)

        def _open_text_styles(tab_idx: int = 0) -> None:
            from src.ui.dialogs.text_styles_dialog import TextStylesDialog
            cur_sel = self._state.get_selected_layer()
            dlg = TextStylesDialog(
                self._state,
                cur_sel if isinstance(cur_sel, TextLayer) else None,
                self.window(),
                initial_tab=tab_idx,
            )
            dlg.exec()
            self.rebuild()

        styles_btn = self._btn("Styles (18)", lambda: _open_text_styles(0))
        styles_btn.setIcon(make_studio_icon("fx_sparkles", size=12))
        styles_btn.setIconSize(QSize(12, 12))
        styles_btn.setToolTip("Open 18 Video Text Styles Gallery (3D Gold, Neon, Comic, Glass, Chrome...)")
        self._layout.addWidget(styles_btn)

        motions_btn = self._btn("Motions (12)", lambda: _open_text_styles(1))
        motions_btn.setIcon(make_studio_icon("bolt", size=12))
        motions_btn.setIconSize(QSize(12, 12))
        motions_btn.setToolTip("Open 12 Pop-In Motion Animations Gallery (Pop, Slam, Whip, Flip 3D, Focus...)")
        self._layout.addWidget(motions_btn)

        if not isinstance(sel, TextLayer):
            self._layout.addWidget(self._lbl("Click on Stage, 'Add Text', or 'Styles (18)' to create animated text"))
            return

        def _edit_txt(lyr=sel):
            from PySide6.QtWidgets import QInputDialog
            txt, ok = QInputDialog.getMultiLineText(self, "Edit Text", "Text (Khmer / English):", lyr.text)
            if ok:
                self._state.begin_undo_transaction("Edit Text")
                lyr.text = txt
                self._state.commit_undo_transaction()
                self._state.scene_dirty.emit()
        self._layout.addWidget(self._btn("Edit Text...", _edit_txt))

        fcb = QFontComboBox()
        fcb.setFixedHeight(22)
        fcb.setMaximumWidth(150)
        fcb.setCurrentFont(QFont(sel.font_family))
        fcb.currentFontChanged.connect(lambda f, lyr=sel: self._state.set_text_style_property(lyr, "font_family", f.family()))
        self._layout.addWidget(fcb)

        sz = QDoubleSpinBox()
        sz.setRange(8.0, 220.0)
        sz.setFixedHeight(22)
        sz.setPrefix("Size ")
        sz.setValue(sel.font_size)
        sz.valueChanged.connect(lambda v, lyr=sel: self._state.set_text_style_property(lyr, "font_size", v))
        self._layout.addWidget(sz)

        def _contrast_fg(hex_col: str) -> str:
            qc = QColor(hex_col)
            if not qc.isValid():
                return "#FFFFFF"
            lum = 0.299 * qc.red() + 0.587 * qc.green() + 0.114 * qc.blue()
            return "#0F172A" if lum > 145.0 else "#FFFFFF"

        def _pick_txt_col(lyr=sel):
            c = QColorDialog.getColor(QColor(lyr.text_color), self, "Text Color")
            if c.isValid():
                self._state.set_text_style_property(lyr, "text_color", c.name())
                self.rebuild()
        col_btn = QPushButton("Color")
        col_btn.setFixedHeight(22)
        col_btn.setStyleSheet(f"background: {sel.text_color}; color: {_contrast_fg(sel.text_color)}; font-weight: bold; padding: 0 6px; border: 1px solid #475569; border-radius: 0px;")
        col_btn.clicked.connect(_pick_txt_col)
        self._layout.addWidget(col_btn)

        def _pick_out_col(lyr=sel):
            c = QColorDialog.getColor(QColor(lyr.outline_color), self, "Outline Color")
            if c.isValid():
                self._state.set_text_style_property(lyr, "outline_color", c.name())
                self.rebuild()
        out_btn = QPushButton("Outline")
        out_btn.setFixedHeight(22)
        out_btn.setStyleSheet(f"background: {sel.outline_color}; color: {_contrast_fg(sel.outline_color)}; padding: 0 6px; border: 1px solid #475569; border-radius: 0px;")
        out_btn.clicked.connect(_pick_out_col)
        self._layout.addWidget(out_btn)

        bold_btn = self._btn("B", lambda chk=False, lyr=sel: (setattr(lyr, "bold", bool(chk)), self._state.scene_dirty.emit()))
        bold_btn.setCheckable(True)
        bold_btn.setChecked(bool(getattr(sel, "bold", True)))
        self._layout.addWidget(bold_btn)

        self._layout.addWidget(self._lbl("Motion:"))
        mot_cb = QComboBox()
        mot_cb.setFixedHeight(22)
        for m_id, m_lbl in [
            ("none", "None"),
            ("pop", "Pop Bounce"),
            ("zoom_punch", "Zoom Punch / Slam"),
            ("slide_up", "Slide Up Reveal"),
            ("slide_left_whip", "Slide Left Whip"),
            ("typing", "Typewriter Reveal"),
            ("elastic_stretch", "Elastic Stretch"),
            ("glitch", "Glitch Flash In"),
            ("flip_3d_x", "3D Flip X"),
            ("blur_focus", "Blur Focus In"),
            ("wave", "Wave Tilt / Swing"),
            ("bounce", "Drop Bounce"),
            ("rotate_spin", "Rotate Spin In"),
            ("word_pop", "Word Pop"),
            ("char_wave", "Char Wave"),
            ("type_bounce", "Type Bounce"),
            ("reveal_clip", "Reveal Clip"),
            ("fade", "Fade"),
        ]:
            mot_cb.addItem(m_lbl, m_id)
        cur_m = getattr(sel, "motion_mode", "typing")
        idx_m = mot_cb.findData(cur_m)
        if idx_m >= 0:
            mot_cb.setCurrentIndex(idx_m)
        mot_cb.currentIndexChanged.connect(lambda _i, cb=mot_cb, lyr=sel: (setattr(lyr, "motion_mode", str(cb.currentData())), self._state.scene_dirty.emit()))
        self._layout.addWidget(mot_cb)

        for lbl, al in [("Align L", "left"), ("Align C", "center"), ("Align R", "right")]:
            ab = self._btn(lbl, lambda _c=False, a=al, lyr=sel: (setattr(lyr, "align", a), self._state.scene_dirty.emit(), self.rebuild()))
            ab.setCheckable(True)
            ab.setChecked(getattr(sel, "align", "left") == al)
            self._layout.addWidget(ab)

        box_btn = self._btn(
            "Box",
            lambda chk=False, lyr=sel: (
                setattr(lyr, "box_enabled", bool(chk)),
                setattr(lyr, "anchor_mode", "top"),
                self._state.scene_dirty.emit(),
                self.rebuild(),
            ),
        )
        box_btn.setCheckable(True)
        box_btn.setChecked(bool(getattr(sel, "box_enabled", False)))
        box_btn.setToolTip("Toggle Smart Rounded Background Card behind Text")
        self._layout.addWidget(box_btn)

        self._layout.addWidget(self._lbl("Wrap W:"))
        wrap_sp = QDoubleSpinBox()
        wrap_sp.setRange(0.0, 1600.0)
        wrap_sp.setSingleStep(20.0)
        wrap_sp.setFixedHeight(22)
        wrap_sp.setSpecialValueText("Auto")
        wrap_sp.setValue(float(getattr(sel, "max_width", 0.0)))
        wrap_sp.setToolTip("Auto word-wrap width (0 = manual newlines only)")
        wrap_sp.valueChanged.connect(lambda v, lyr=sel: (setattr(lyr, "max_width", float(v)), self._state.scene_dirty.emit()))
        self._layout.addWidget(wrap_sp)

        self._layout.addWidget(self._lbl("Track:"))
        trk_sp = self._num_spin(float(getattr(sel, "letter_spacing", 0.0)), -10.0, 40.0, 0.5, lambda v, lyr=sel: (setattr(lyr, "letter_spacing", float(v)), self._state.scene_dirty.emit()))
        trk_sp.setSuffix("px")
        self._layout.addWidget(trk_sp)

        self._layout.addWidget(self._lbl("Line:"))
        ln_sp = self._num_spin(float(getattr(sel, "line_spacing", 1.2)), 0.6, 3.0, 0.1, lambda v, lyr=sel: (setattr(lyr, "line_spacing", float(v)), self._state.scene_dirty.emit()))
        ln_sp.setDecimals(1)
        self._layout.addWidget(ln_sp)

        self._layout.addWidget(self._lbl("Path:"))
        path_cb = QComboBox()
        path_cb.setFixedHeight(22)
        path_cb.addItem("(None)", "")
        def _walk_vecs(items):
            out = []
            for it in items:
                if isinstance(it, VectorLayer) and it.paths:
                    out.append(it)
                if getattr(it, "children", None):
                    out.extend(_walk_vecs(it.children))
            return out
        for vl in _walk_vecs(self._state.doc.layers):
            path_cb.addItem(vl.name, vl.id)
        cur_tp = str(getattr(sel, "text_path_layer_id", None) or "")
        idx_tp = path_cb.findData(cur_tp)
        if idx_tp >= 0:
            path_cb.setCurrentIndex(idx_tp)
        path_cb.currentIndexChanged.connect(lambda _i, cb=path_cb, lyr=sel: (setattr(lyr, "text_path_layer_id", str(cb.currentData()) or None), self._state.scene_dirty.emit()))
        self._layout.addWidget(path_cb)

        self._layout.addWidget(self._lbl("Offset:"))
        po_sp = self._num_spin(float(getattr(sel, "path_offset", 0.0)), -100.0, 100.0, 5.0, lambda v, lyr=sel: (setattr(lyr, "path_offset", float(v)), self._state.scene_dirty.emit()))
        po_sp.setSuffix("%")
        self._layout.addWidget(po_sp)

    def _flip_selection_or_layer(self, horiz: bool) -> None:
        lyr = self._state.get_selected_layer()
        sel_pts = set(getattr(self._viewport, "_selected_vector_points", set())) if self._viewport is not None else set()
        if self._state.active_tool == ToolType.TRANSFORM_POINTS and isinstance(lyr, VectorLayer) and sel_pts:
            coords: list[Vec2] = []
            for p_i, pt_i in sel_pts:
                if 0 <= p_i < len(lyr.paths) and 0 <= pt_i < len(lyr.paths[p_i].points):
                    coords.append(lyr.paths[p_i].points[pt_i].pos)
            if coords:
                own_tx = self._state.begin_undo_transaction("Flip Points H" if horiz else "Flip Points V")
                cx = (min(c.x for c in coords) + max(c.x for c in coords)) * 0.5
                cy = (min(c.y for c in coords) + max(c.y for c in coords)) * 0.5
                for p_i, pt_i in sel_pts:
                    if 0 <= p_i < len(lyr.paths) and 0 <= pt_i < len(lyr.paths[p_i].points):
                        pt = lyr.paths[p_i].points[pt_i]
                        if horiz:
                            pt.pos = Vec2(2.0 * cx - pt.pos.x, pt.pos.y)
                            if pt.handle_in is not None:
                                pt.handle_in = Vec2(2.0 * cx - pt.handle_in.x, pt.handle_in.y)
                            if pt.handle_out is not None:
                                pt.handle_out = Vec2(2.0 * cx - pt.handle_out.x, pt.handle_out.y)
                        else:
                            pt.pos = Vec2(pt.pos.x, 2.0 * cy - pt.pos.y)
                            if pt.handle_in is not None:
                                pt.handle_in = Vec2(pt.handle_in.x, 2.0 * cy - pt.handle_in.y)
                            if pt.handle_out is not None:
                                pt.handle_out = Vec2(pt.handle_out.x, 2.0 * cy - pt.handle_out.y)
                if own_tx:
                    self._state.commit_undo_transaction()
                if self._viewport is not None and hasattr(self._viewport, "_scene_rev"):
                    self._viewport._scene_rev += 1
                self._state.scene_dirty.emit()
                self._viewport.update()
                return
        self._state.flip_selected_layer(horiz)

    def _get_initial_curvature(self, lyr: Layer | None, default: float = 0.0) -> float:
        if isinstance(lyr, VectorLayer) and lyr.paths:
            sel_pts = self._viewport._selected_vector_points if self._viewport is not None else set()
            vals: list[float] = []
            if sel_pts:
                for pi, pti in sel_pts:
                    if 0 <= pi < len(lyr.paths) and 0 <= pti < len(lyr.paths[pi].points):
                        vals.append(get_point_curvature(lyr.paths[pi], pti))
            else:
                for vp in lyr.paths:
                    for pti in range(len(vp.points)):
                        vals.append(get_point_curvature(vp, pti))
            if vals:
                return sum(vals) / len(vals)
        return default

    def _make_curvature_slider(self, init_k: float) -> QSlider:
        from PySide6.QtWidgets import QSlider

        sl = QSlider(Qt.Orientation.Horizontal)
        sl.setRange(0, 150)
        sl.setSingleStep(5)
        sl.setPageStep(15)
        sl.setFixedWidth(84)
        sl.setValue(max(0, min(150, int(round(init_k * 100.0)))))
        sl.setToolTip("Drag to adjust Smooth / Curvature (0.00 - 1.50)")
        sl.valueChanged.connect(lambda iv: self._apply_curvature(float(iv) / 100.0))
        return sl

    def _add_peak_smooth_controls(self) -> None:
        self._layout.addWidget(self._btn("Peak", lambda: self._apply_curvature(0.0)))
        self._layout.addWidget(self._btn("Smooth", lambda: self._apply_curvature(1.0)))
        init_k = self._get_initial_curvature(self._state.get_selected_layer(), default=0.0)
        curv_sl = self._make_curvature_slider(init_k)
        self._curv_slider = curv_sl
        self._layout.addWidget(curv_sl)
        curv_sp = self._num_spin(init_k, 0.0, 1.5, 0.05, lambda v: self._apply_curvature(v))
        curv_sp.setFixedWidth(56)
        curv_sp.setToolTip("Smooth / Curvature amount (0.00 = Peak, 1.00 = Smooth)")
        self._curv_spin = curv_sp
        self._layout.addWidget(curv_sp)

    def _sync_curvature_controls(self, smooth: float) -> None:
        curv_sp = getattr(self, "_curv_spin", None)
        if curv_sp is not None:
            try:
                curv_sp.blockSignals(True)
                curv_sp.setValue(float(smooth))
            except RuntimeError:
                self._curv_spin = None
            finally:
                try:
                    curv_sp.blockSignals(False)
                except RuntimeError:
                    pass
        curv_sl = getattr(self, "_curv_slider", None)
        if curv_sl is not None:
            try:
                curv_sl.blockSignals(True)
                curv_sl.setValue(max(0, min(150, int(round(float(smooth) * 100.0)))))
            except RuntimeError:
                self._curv_slider = None
            finally:
                try:
                    curv_sl.blockSignals(False)
                except RuntimeError:
                    pass

    def _apply_curvature(self, smooth: float) -> None:
        if self._viewport is not None and self._viewport.apply_motion_keyframe_curvature(smooth):
            self._sync_curvature_controls(smooth)
            return
        layer = self._state.get_selected_layer()
        if not isinstance(layer, VectorLayer) or not layer.paths:
            return
        sel_pts = self._viewport._selected_vector_points if self._viewport is not None else set()
        self._state.begin_undo_transaction("Curvature")
        if sel_pts:
            for pi, pti in sel_pts:
                if 0 <= pi < len(layer.paths) and 0 <= pti < len(layer.paths[pi].points):
                    set_point_curvature(layer.paths[pi], pti, smooth)
        else:
            for vp in layer.paths:
                for i in range(len(vp.points)):
                    set_point_curvature(vp, i, smooth)
        self._state.commit_undo_transaction()
        self._sync_curvature_controls(smooth)
        self._state.scene_dirty.emit()

    def _build_scatter_brush_options(self) -> None:
        """Moho Pro Scatter Brush bar: Source (Clipboard / Grass / Rice), Spacing, Angle jitter, Scale jitter."""
        self._layout.addWidget(self._lbl("Source:"))
        src_cb = QComboBox()
        for sid, slbl in [("clipboard", "Clipboard (Ctrl+C)"), ("grass", "Grass Clump"), ("rice", "Rice Stalks")]:
            src_cb.addItem(slbl, sid)
        cur_src = str(getattr(self._state, "scatter_source", "clipboard"))
        idx = src_cb.findData(cur_src)
        if idx >= 0:
            src_cb.setCurrentIndex(idx)
        src_cb.currentIndexChanged.connect(lambda _i: setattr(self._state, "scatter_source", str(src_cb.currentData() or "clipboard")))
        self._layout.addWidget(src_cb)

        self._layout.addWidget(self._lbl("Spacing:"))
        self._layout.addWidget(
            self._num_spin(float(getattr(self._state, "scatter_spacing", 42.0)), 8.0, 400.0, 4.0, lambda v: setattr(self._state, "scatter_spacing", v))
        )
        self._layout.addWidget(self._lbl("Angle jitter:"))
        self._layout.addWidget(
            self._num_spin(float(getattr(self._state, "scatter_angle_jitter", 25.0)), 0.0, 180.0, 5.0, lambda v: setattr(self._state, "scatter_angle_jitter", v))
        )
        self._layout.addWidget(self._lbl("Scale jitter:"))
        self._layout.addWidget(
            self._num_spin(float(getattr(self._state, "scatter_scale_jitter", 0.35)), 0.0, 0.9, 0.05, lambda v: setattr(self._state, "scatter_scale_jitter", v))
        )
