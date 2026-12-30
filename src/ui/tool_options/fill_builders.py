"""Fill, Stroke, Shape Selection, Line Width, Exposure & Eyedropper option builders."""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QCheckBox, QComboBox, QPushButton

from src.core.interpolation.evaluator import evaluate_track
from src.core.model.layers import VectorLayer
from src.core.model.types import ToolType
from src.ui.icons import make_tool_icon


class FillToolOptionsMixin:
    """Option builders for Fill, Stroke, Line Width, Liquid Shapes & Eyedropper tools."""

    def _build_fill_tool_options(self, tool: ToolType) -> bool:
        if tool == ToolType.SELECT_SHAPE:
            self._build_select_shape_options()
            return True

        if tool == ToolType.LINE_WIDTH:
            self._build_line_width_options()
            return True

        if tool == ToolType.STROKE_EXPOSURE:
            lyr = self._state.get_selected_layer()
            cf = float(self._state.current_frame)
            cur_start = float(evaluate_track(lyr.tracks["stroke_start"], cf)) * 100.0 if (isinstance(lyr, VectorLayer) and "stroke_start" in lyr.tracks) else 0.0
            cur_exp = float(evaluate_track(lyr.tracks["stroke_exposure"], cf)) * 100.0 if (isinstance(lyr, VectorLayer) and "stroke_exposure" in lyr.tracks) else 100.0
            cur_off = float(evaluate_track(lyr.tracks["stroke_offset"], cf)) * 100.0 if (isinstance(lyr, VectorLayer) and "stroke_offset" in lyr.tracks) else 0.0
            self._layout.addWidget(self._lbl("Trim Start %:"))
            self._layout.addWidget(self._num_spin(cur_start, 0.0, 100.0, 5.0, lambda v: (
                self._state.set_layer_property_keyframe(lyr, "stroke_start", v / 100.0) if isinstance(lyr, VectorLayer) else None
            )))
            self._layout.addWidget(self._lbl("End %:"))
            self._layout.addWidget(self._num_spin(cur_exp, 0.0, 100.0, 5.0, lambda v: (
                self._state.set_layer_property_keyframe(lyr, "stroke_exposure", v / 100.0) if isinstance(lyr, VectorLayer) else None
            )))
            self._layout.addWidget(self._lbl("Offset %:"))
            self._layout.addWidget(self._num_spin(cur_off, -360.0, 360.0, 5.0, lambda v: (
                self._state.set_layer_property_keyframe(lyr, "stroke_offset", v / 100.0) if isinstance(lyr, VectorLayer) else None
            )))
            self._layout.addWidget(self._btn("Reset", lambda: (
                (
                    self._state.set_layer_property_keyframe(lyr, "stroke_start", 0.0),
                    self._state.set_layer_property_keyframe(lyr, "stroke_exposure", 1.0),
                    self._state.set_layer_property_keyframe(lyr, "stroke_offset", 0.0),
                ) if isinstance(lyr, VectorLayer) else None
            )))
            return True

        if tool == ToolType.CURVE_PROFILE:
            self._layout.addWidget(self._lbl("Curve Profile:"))
            for lbl, kind in [
                ("Uniform", "uniform"),
                ("ចុងតូច-កណ្តាលធំ", "taper_both"),
                ("Taper End", "taper_end"),
                ("Taper Start", "taper_start"),
                ("Random", "random"),
            ]:
                self._layout.addWidget(self._btn(lbl, lambda _=False, k=kind: self._apply_width_profile(k)))
            self._layout.addWidget(self._lbl("Offset:"))
            off_sp = self._num_spin(12.0, -60.0, 120.0, 2.0, lambda _v: None)
            off_sp.setSuffix(" px")
            self._layout.addWidget(off_sp)
            self._layout.addWidget(self._btn("+ Offset Path", lambda sp=off_sp: self._state.offset_selected_path(float(sp.value()), True)))
            self._layout.addWidget(self._btn("Copy Style", lambda: self._state.copy_selected_style()))
            self._layout.addWidget(self._btn("Paste Style", lambda: self._state.paste_style_to_selected()))
            return True

        if tool == ToolType.GRADIENT:
            self._build_gradient_options()
            return True

        if tool in (
            ToolType.PAINT_BUCKET,
            ToolType.CREATE_SHAPE,
            ToolType.EYEDROPPER,
            ToolType.HIDE_EDGE,
            ToolType.COLOR_POINTS,
        ):
            self._layout.addWidget(self._btn("Unite", lambda: self._state.boolean_merge_selected_layer("unite")))
            self._layout.addWidget(self._btn("Subtract", lambda: self._state.boolean_merge_selected_layer("subtract")))
            self._layout.addWidget(self._btn("Weld", self._state.weld_crossings_on_selected_layer))
            self._layout.addWidget(self._btn("Raise", lambda: self._state.reorder_selected_shape(1)))
            self._layout.addWidget(self._btn("Lower", lambda: self._state.reorder_selected_shape(-1)))
            return True

        return False

    def _build_gradient_options(self) -> None:
        """Interactive Gradient Tool bar: Type (Linear/Radial/Conical), Color Stops, + Add Color, Reverse, Reset."""
        from src.core.interpolation.evaluator import _lerp_hex_color
        from src.ui.components.color_widget import pick_color_with_alpha

        lyr = self._state.get_selected_layer()
        vp = None
        if isinstance(lyr, VectorLayer) and lyr.paths:
            idx = self._state.selected_path_idx
            vp = lyr.paths[idx] if (idx is not None and 0 <= idx < len(lyr.paths)) else lyr.paths[-1]

        st = vp.style if vp is not None else None
        gtype_cb = QComboBox()
        for gid, glbl in [("linear", "Linear"), ("radial", "Radial"), ("conical", "Conical")]:
            gtype_cb.addItem(glbl, gid)
        if st is not None:
            gi = gtype_cb.findData(getattr(st, "gradient_type", "linear"))
            if gi >= 0:
                gtype_cb.setCurrentIndex(gi)

        def _set_gtype(_i: int) -> None:
            if st is None or vp is None or lyr is None:
                return
            own_tx = self._state.begin_undo_transaction("Change Gradient Type")
            st.gradient_type = str(gtype_cb.currentData() or "linear")
            st.gradient_enabled = True
            st.fill_enabled = True
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()
            if self._viewport is not None:
                self._viewport.update()

        gtype_cb.currentIndexChanged.connect(_set_gtype)
        self._layout.addWidget(self._lbl("Type:"))
        self._layout.addWidget(gtype_cb)

        if st is not None and vp is not None and lyr is not None:
            if len(getattr(st, "gradient_stops", []) or []) < 2:
                st.gradient_stops = [(0.0, str(st.fill_color or "#FFFFFF")), (1.0, str(st.gradient_color2 or "#1E88E5"))]
            self._layout.addWidget(self._lbl("Stops:"))
            frame = float(self._state.current_frame)
            for idx_s, (t_pos, col_s) in enumerate(st.gradient_stops):
                sc_tr = lyr.point_tracks.get(f"{vp.id}:gradient_stop_{idx_s}:color")
                cur_c = str(evaluate_track(sc_tr, frame)) if sc_tr is not None else str(col_s)
                sw = QPushButton("")
                sw.setFixedSize(20, 20)
                sw.setToolTip(f"Stop {idx_s + 1} ({int(round(t_pos * 100))}%) — Click to edit color/transparency")
                from src.ui.theme import is_light_mode as _is_lt_g
                sw_bdr = "#475569" if _is_lt_g() else "#E2E8F0"
                sw.setStyleSheet(f"background-color: {cur_c}; border: 1.5px solid {sw_bdr}; border-radius: 0px;")

                def _edit_stop(_c=False, i_s=idx_s, c_now=cur_c) -> None:
                    hx = pick_color_with_alpha(c_now, self, f"Gradient Stop {i_s + 1} Color")
                    if hx is None:
                        return
                    own_tx = self._state.begin_undo_transaction("Edit Gradient Stop")
                    st.gradient_enabled = True
                    st.fill_enabled = True
                    st.gradient_stops[i_s] = (float(st.gradient_stops[i_s][0]), hx)
                    if i_s == 0:
                        st.fill_color = hx
                        self._state.set_shape_style_property(lyr, vp, "fill_color", hx)
                    if i_s == len(st.gradient_stops) - 1:
                        st.gradient_color2 = hx
                        self._state.set_shape_style_property(lyr, vp, "gradient_color2", hx)
                    self._state.set_shape_style_property(lyr, vp, f"gradient_stop_{i_s}:color", hx)
                    if own_tx:
                        self._state.commit_undo_transaction()
                    self._state.scene_dirty.emit()
                    self.rebuild()

                sw.clicked.connect(_edit_stop)
                self._layout.addWidget(sw)

            def _add_stop() -> None:
                stops = st.gradient_stops
                stops.sort(key=lambda s: float(s[0]))
                best_t = 0.5
                best_gap = -1.0
                for a_s, b_s in zip(stops, stops[1:]):
                    gap = float(b_s[0]) - float(a_s[0])
                    if gap > best_gap:
                        best_gap = gap
                        best_t = 0.5 * (float(a_s[0]) + float(b_s[0]))
                mid_col = _lerp_hex_color(stops[0][1], stops[-1][1], best_t)
                hx = pick_color_with_alpha(mid_col, self, "Add Gradient Color Stop")
                if hx is None:
                    return
                own_tx = self._state.begin_undo_transaction("Add Gradient Stop")
                st.gradient_enabled = True
                st.fill_enabled = True
                stops.append((best_t, hx))
                stops.sort(key=lambda s: float(s[0]))
                for ik, (pk, ck) in enumerate(stops):
                    self._state.set_shape_style_property(lyr, vp, f"gradient_stop_{ik}:color", str(ck))
                    self._state.set_shape_style_property(lyr, vp, f"gradient_stop_{ik}:pos", float(pk))
                if own_tx:
                    self._state.commit_undo_transaction()
                self._state.scene_dirty.emit()
                self.rebuild()

            def _remove_last_mid_stop() -> None:
                if len(st.gradient_stops) > 2:
                    own_tx = self._state.begin_undo_transaction("Remove Gradient Stop")
                    st.gradient_stops.pop(len(st.gradient_stops) // 2)
                    for ik, (pk, ck) in enumerate(st.gradient_stops):
                        self._state.set_shape_style_property(lyr, vp, f"gradient_stop_{ik}:color", str(ck))
                        self._state.set_shape_style_property(lyr, vp, f"gradient_stop_{ik}:pos", float(pk))
                    if own_tx:
                        self._state.commit_undo_transaction()
                    self._state.scene_dirty.emit()
                    self.rebuild()

            def _reverse_stops() -> None:
                own_tx = self._state.begin_undo_transaction("Reverse Gradient")
                st.gradient_stops = [(1.0 - float(p), c) for p, c in reversed(st.gradient_stops)]
                st.fill_color = st.gradient_stops[0][1]
                st.gradient_color2 = st.gradient_stops[-1][1]
                self._state.set_shape_style_property(lyr, vp, "fill_color", st.fill_color)
                self._state.set_shape_style_property(lyr, vp, "gradient_color2", st.gradient_color2)
                for ik, (pk, ck) in enumerate(st.gradient_stops):
                    self._state.set_shape_style_property(lyr, vp, f"gradient_stop_{ik}:color", str(ck))
                    self._state.set_shape_style_property(lyr, vp, f"gradient_stop_{ik}:pos", float(pk))
                if own_tx:
                    self._state.commit_undo_transaction()
                self._state.scene_dirty.emit()
                self.rebuild()

            def _reset_grad() -> None:
                own_tx = self._state.begin_undo_transaction("Reset Gradient")
                st.gradient_p1 = None
                st.gradient_p2 = None
                for k in ("gradient_p1x", "gradient_p1y", "gradient_p2x", "gradient_p2y"):
                    lyr.point_tracks.pop(f"{vp.id}:{k}", None)
                if own_tx:
                    self._state.commit_undo_transaction()
                self._state.scene_dirty.emit()
                if self._viewport is not None:
                    self._viewport.update()

            def _open_editor() -> None:
                from src.ui.components.style_dialogs import EffectSettingsDialog
                own_tx = self._state.begin_undo_transaction("Edit Gradient")
                dlg = EffectSettingsDialog("gradient", st, self._state, self)
                accepted = bool(dlg.exec())
                if own_tx:
                    self._state.commit_undo_transaction()
                if accepted:
                    self._state.scene_dirty.emit()
                    self.rebuild()

            self._layout.addWidget(self._btn("+ Add Color", _add_stop))
            self._layout.addWidget(self._btn("Editor...", _open_editor))
            if len(st.gradient_stops) > 2:
                self._layout.addWidget(self._btn("- Stop", _remove_last_mid_stop))
            self._layout.addWidget(self._btn("⇄ Reverse", _reverse_stops))
            self._layout.addWidget(self._btn("Reset", _reset_grad))

    def _build_line_width_options(self) -> None:
        lyr = self._state.get_selected_layer()
        sel_pts = set(getattr(self._viewport, "_selected_vector_points", set())) if self._viewport is not None else set()
        if not sel_pts and self._viewport is not None and getattr(self._viewport, "_active_vector_point", None) is not None:
            sel_pts = {self._viewport._active_vector_point}
        cur_w_pct = 100.0
        if isinstance(lyr, VectorLayer) and sel_pts:
            p0_i, pt0_i = next(iter(sel_pts))
            if 0 <= p0_i < len(lyr.paths) and 0 <= pt0_i < len(lyr.paths[p0_i].points):
                vp0 = lyr.paths[p0_i]
                kw0 = f"{vp0.id}:{pt0_i}:width"
                w_val = float(evaluate_track(lyr.point_tracks[kw0], float(self._state.current_frame))) if kw0 in lyr.point_tracks else vp0.points[pt0_i].width
                cur_w_pct = w_val * 100.0

        def _set_sel_width(pct: float) -> None:
            if not isinstance(lyr, VectorLayer):
                return
            w_norm = max(0.03, min(6.0, pct / 100.0))
            targets = sel_pts if sel_pts else {(p_i, pt_i) for p_i, vp in enumerate(lyr.paths) for pt_i in range(len(vp.points))}
            own_tx = self._state.begin_undo_transaction("Set Line Width")
            for p_i, pt_i in targets:
                self._state.set_vector_point_width(lyr, p_i, pt_i, w_norm, emit_dirty=False)
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()
            if self._viewport is not None:
                self._viewport.update()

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

        self._layout.addWidget(self._lbl("Width:"))
        w_sp = self._num_spin(cur_w_pct, 3.0, 1000.0, 10.0, _set_sel_width)
        w_sp.setSuffix("%")
        self._line_width_spin = w_sp
        self._layout.addWidget(w_sp)

        mag_chk = QCheckBox("Magnet mode")
        mag_chk.setChecked(bool(getattr(self._state, "line_width_magnet", False)))
        mag_sp = self._num_spin(float(getattr(self._state, "line_width_magnet_radius", 2.20)), 0.10, 10.0, 0.20, lambda v: setattr(self._state, "line_width_magnet_radius", float(v)))
        mag_sp.setDecimals(2)
        mag_sp.setEnabled(mag_chk.isChecked())
        mag_chk.toggled.connect(lambda c: (setattr(self._state, "line_width_magnet", c), mag_sp.setEnabled(c)))
        self._layout.addWidget(mag_chk)
        self._layout.addWidget(self._lbl("Magnet radius"))
        self._layout.addWidget(mag_sp)

        self._layout.addWidget(self._btn("Reset", lambda: _set_sel_width(100.0)))
        self._layout.addWidget(self._lbl("Profile:"))
        for lbl, kind in [
            ("Uniform", "uniform"),
            ("ចុងតូច-កណ្តាលធំ", "taper_both"),
            ("Taper End", "taper_end"),
            ("Taper Start", "taper_start"),
            ("Random", "random"),
        ]:
            self._layout.addWidget(self._btn(lbl, lambda _=False, k=kind: self._apply_width_profile(k)))
        self._layout.addWidget(self._lbl("Offset:"))
        off_sp = self._num_spin(12.0, -60.0, 120.0, 2.0, lambda _v: None)
        off_sp.setSuffix(" px")
        self._layout.addWidget(off_sp)
        self._layout.addWidget(self._btn("+ Offset Path", lambda sp=off_sp: self._state.offset_selected_path(float(sp.value()), True)))
        self._layout.addWidget(self._btn("Copy Style", lambda: self._state.copy_selected_style()))
        self._layout.addWidget(self._btn("Paste Style", lambda: self._state.paste_style_to_selected()))

    def _build_select_shape_options(self) -> None:
        """Moho Select Shape (Q) bar: Fill, Stroke, Width, Select All, Liquid Shapes, Blend, Order, Merge."""
        lyr = self._state.get_selected_layer()
        vp = None
        if isinstance(lyr, VectorLayer) and lyr.paths:
            idx = self._state.selected_path_idx
            vp = lyr.paths[idx] if (idx is not None and 0 <= idx < len(lyr.paths)) else lyr.paths[-1]

        st = vp.style if vp is not None else None
        fill_on = st.fill_enabled if st is not None else True
        fill_hex = st.fill_color if st is not None else self._state.active_fill_color
        stroke_on = st.stroke_enabled if st is not None else True
        stroke_hex = st.stroke_color if st is not None else self._state.active_stroke_color
        stroke_w = st.stroke_width if st is not None else self._state.brush_size

        f_chk = QCheckBox("Fill:")
        f_chk.setChecked(fill_on)
        f_chk.toggled.connect(lambda c: self._state.set_color_mode_on_selection("solid" if c else "none", "fill"))
        self._layout.addWidget(f_chk)

        f_sw = QPushButton()
        f_sw.setFixedSize(22, 22)
        f_sw.setStyleSheet(f"background-color: {fill_hex}; border: 1px solid #94a3b8; border-radius: 0px;")
        f_sw.clicked.connect(lambda: self._pick_shape_color("fill", fill_hex))
        self._layout.addWidget(f_sw)

        f_eye = QPushButton()
        f_eye.setIcon(make_tool_icon(ToolType.EYEDROPPER))
        f_eye.setIconSize(QSize(14, 14))
        f_eye.setFixedSize(22, 22)
        f_eye.setToolTip("Eyedropper (I)")
        f_eye.clicked.connect(lambda: self._state.set_tool(ToolType.EYEDROPPER))
        self._layout.addWidget(f_eye)

        s_chk = QCheckBox("Stroke:")
        s_chk.setChecked(stroke_on)
        s_chk.toggled.connect(lambda c: self._state.set_color_mode_on_selection("solid" if c else "none", "stroke"))
        self._layout.addWidget(s_chk)

        s_sw = QPushButton()
        s_sw.setFixedSize(22, 22)
        s_sw.setStyleSheet(f"background-color: {stroke_hex}; border: 1px solid #94a3b8; border-radius: 0px;")
        s_sw.clicked.connect(lambda: self._pick_shape_color("stroke", stroke_hex))
        self._layout.addWidget(s_sw)

        s_eye = QPushButton()
        s_eye.setIcon(make_tool_icon(ToolType.EYEDROPPER))
        s_eye.setIconSize(QSize(14, 14))
        s_eye.setFixedSize(22, 22)
        s_eye.setToolTip("Eyedropper (I)")
        s_eye.clicked.connect(lambda: self._state.set_tool(ToolType.EYEDROPPER))
        self._layout.addWidget(s_eye)

        self._add_stroke_size_stepper(stroke_w, lambda v: self._set_shape_width(v), label="Width:")

        def _select_all_shapes() -> None:
            if isinstance(lyr, VectorLayer) and lyr.paths:
                self._state.selected_path_indices = list(range(len(lyr.paths)))
                self._state.selected_path_idx = len(lyr.paths) - 1
                if hasattr(self._viewport, "_selected_vector_points"):
                    self._viewport._selected_vector_points = {
                        (pi, pti) for pi, p in enumerate(lyr.paths) for pti in range(len(p.points))
                    }
                self._state.selection_changed.emit()

        self._layout.addWidget(self._btn("Select All", _select_all_shapes))

        lasso_chk = QCheckBox("Lasso mode")
        lasso_chk.setChecked(bool(getattr(self._viewport, "_lasso_mode", False)))
        lasso_chk.toggled.connect(lambda c: setattr(self._viewport, "_lasso_mode", c))
        self._layout.addWidget(lasso_chk)

        if isinstance(lyr, VectorLayer) and lyr.paths:
            sel_set = {i for i in (getattr(self._state, "selected_path_indices", []) or []) if 0 <= i < len(lyr.paths)}
            if not sel_set and self._state.selected_path_idx is not None and 0 <= self._state.selected_path_idx < len(lyr.paths):
                sel_set = {self._state.selected_path_idx}
            op_tags = {"combine": "+", "subtract": "−", "intersect": "∩", "clip": "◫", "blend": "≈"}

            def _select_shape_pill(idx: int) -> None:
                from PySide6.QtWidgets import QApplication
                mods = QApplication.keyboardModifiers()
                if mods & Qt.KeyboardModifier.ShiftModifier:
                    cur = list(getattr(self._state, "selected_path_indices", []) or [])
                    if idx in cur:
                        cur.remove(idx)
                    else:
                        cur.append(idx)
                    self._state.selected_path_indices = cur
                    self._state.selected_path_idx = cur[-1] if cur else None
                else:
                    self._state.selected_path_indices = [idx]
                    self._state.selected_path_idx = idx
                self._state.selection_changed.emit()
                if self._viewport is not None:
                    self._viewport.update()

            self._layout.addWidget(self._lbl("Shapes:"))
            if len(lyr.paths) <= 6:
                for s_idx, sp in enumerate(lyr.paths):
                    if lyr.liquid_shapes_enabled:
                        tag = " Base" if s_idx == 0 else op_tags.get(getattr(sp, "liquid_op", "combine"), "+")
                        pill_txt = f"#{s_idx + 1}" if s_idx == 0 else f"#{s_idx + 1}{tag}"
                        role = "Base" if s_idx == 0 else getattr(sp, "liquid_op", "combine").title()
                    else:
                        pill_txt = f"#{s_idx + 1}"
                        role = "Normal"
                    sb = QPushButton(pill_txt)
                    sb.setCheckable(True)
                    sb.setChecked(s_idx in sel_set)
                    sb.setFixedHeight(22)
                    sb.setMinimumWidth(30)
                    sb.setToolTip(f"#{s_idx + 1}: {sp.name} [{role}] — Click to select, Shift+Click for multi-select")
                    sb.setStyleSheet(
                        "QPushButton { padding: 1px 6px; font-size: 11px; }"
                        "QPushButton:checked { background: #0284C7; color: #FFFFFF; border: 1px solid #7DD3FC; font-weight: 600; }"
                    )
                    sb.clicked.connect(lambda _c=False, i=s_idx: _select_shape_pill(i))
                    self._layout.addWidget(sb)
            else:
                sh_cb = QComboBox()
                sh_cb.setFixedHeight(22)
                sh_cb.setMinimumWidth(105)
                for s_idx, sp in enumerate(lyr.paths):
                    sh_cb.addItem(f"#{s_idx + 1} {sp.name}", s_idx)
                act_idx = self._state.selected_path_idx if (self._state.selected_path_idx is not None and 0 <= self._state.selected_path_idx < len(lyr.paths)) else len(lyr.paths) - 1
                sh_cb.blockSignals(True)
                sh_cb.setCurrentIndex(act_idx)
                sh_cb.blockSignals(False)
                sh_cb.currentIndexChanged.connect(lambda _i, cb=sh_cb: _select_shape_pill(int(cb.currentData() or 0)))
                self._layout.addWidget(sh_cb)

        def _liquid_icon(mode: str) -> QIcon:
            pm = QPixmap(16, 16)
            pm.fill(Qt.GlobalColor.transparent)
            p = QPainter(pm)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            r1 = QPainterPath()
            r1.addRect(QRectF(2.5, 2.5, 7.5, 7.5))
            r2 = QPainterPath()
            r2.addRect(QRectF(6.0, 6.0, 7.5, 7.5))
            from src.ui.theme import is_light_mode
            _lt_liq = is_light_mode()
            fg_hi = QColor("#1E293B" if _lt_liq else "#E2E8F0")
            fg_mid = QColor("#475569" if _lt_liq else "#CBD5E1")
            fg_lo = QColor("#64748B" if _lt_liq else "#94A3B8")
            fg_acc = QColor("#0284C7" if _lt_liq else "#38BDF8")
            if mode == "normal":
                p.setPen(QPen(fg_mid, 1.0))
                p.setBrush(fg_lo)
                p.drawPath(r1)
                p.setBrush(fg_hi)
                p.drawPath(r2)
            elif mode == "combine":
                p.setPen(QPen(fg_hi, 1.0))
                p.setBrush(fg_hi)
                p.drawPath(r1.united(r2))
            elif mode == "subtract":
                p.setPen(QPen(fg_hi, 1.0))
                p.setBrush(fg_hi)
                p.drawPath(r1.subtracted(r2))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(fg_lo, 1.0, Qt.PenStyle.DashLine))
                p.drawPath(r2)
            elif mode == "clip":
                p.setPen(QPen(fg_mid, 1.1))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(r1)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(fg_acc)
                p.drawPath(r1.intersected(r2))
                p.setPen(QPen(fg_lo, 0.9, Qt.PenStyle.DashLine))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(r2)
            else:
                p.setPen(QPen(fg_lo, 1.0))
                p.drawPath(r1)
                p.drawPath(r2)
                p.setBrush(fg_hi)
                p.drawPath(r1.intersected(r2))
            p.end()
            return QIcon(pm)

        cur_liq = (
            "normal"
            if (not isinstance(lyr, VectorLayer) or not lyr.liquid_shapes_enabled)
            else getattr(vp, "liquid_op", "combine")
        )
        for op_key, op_tip in [
            ("normal", "Normal Shape (Not Liquid — shapes render separately)"),
            ("combine", "Liquid Shapes: Add / Unite (#2+ merges into #1 Base)"),
            ("subtract", "Liquid Shapes: Subtract (#2+ cuts out of #1 Base)"),
            ("intersect", "Liquid Shapes: Intersect (keep overlap of #1 Base and #2+)"),
            ("clip", "Liquid Shapes: Clip / Mask (clip #2+ inside #1 Base)"),
        ]:
            lb = QPushButton()
            lb.setIcon(_liquid_icon(op_key))
            lb.setIconSize(QSize(16, 16))
            lb.setFixedSize(24, 22)
            lb.setCheckable(True)
            lb.setChecked(cur_liq == op_key)
            lb.setToolTip(op_tip)
            from src.ui.theme import is_light_mode
            _lt_lb = is_light_mode()
            lb.setStyleSheet(
                "QPushButton { padding: 0px; }"
                + (
                    "QPushButton:checked { background: #CCFBF1; border: 1px solid #0D9488; }"
                    if _lt_lb else
                    "QPushButton:checked { background: #1E3A3A; border: 1px solid #5EEAD4; }"
                )
            )
            lb.clicked.connect(lambda _c=False, op=op_key: self._apply_liquid_op(op))
            self._layout.addWidget(lb)

        self._layout.addWidget(self._lbl("Blend:"))
        cur_blend = 50.0 if (isinstance(lyr, VectorLayer) and lyr.liquid_shapes_enabled and vp is not None and getattr(vp, "liquid_op", "") == "blend") else 0.0
        blend_sp = self._num_spin(cur_blend, 0.0, 100.0, 5.0, lambda v: self._apply_liquid_op("blend" if v > 0 else "combine"))
        blend_sp.setDecimals(0)
        blend_sp.setSuffix("%")
        blend_sp.setFixedSize(56, 22)
        blend_sp.setEnabled(isinstance(lyr, VectorLayer) and lyr.liquid_shapes_enabled)
        self._layout.addWidget(blend_sp)

        self._layout.addWidget(self._icon_btn("down", "Lower Shape (Move toward #1 Base)", lambda: self._state.reorder_selected_shape(-1)))
        self._layout.addWidget(self._icon_btn("up", "Raise Shape (Move toward top)", lambda: self._state.reorder_selected_shape(1)))
        if isinstance(lyr, VectorLayer) and lyr.paths:
            cur_num = (self._state.selected_path_idx + 1) if (self._state.selected_path_idx is not None and 0 <= self._state.selected_path_idx < len(lyr.paths)) else len(lyr.paths)
            self._layout.addWidget(self._lbl(f"{cur_num} / {len(lyr.paths)}"))
        merge_btn = self._btn("Merge", lambda: self._state.boolean_merge_selected_layer("auto"))
        merge_btn.setToolTip("Merge / Bake shapes using active Liquid ops (or Unite in Normal mode)")
        self._layout.addWidget(merge_btn)

    def _pick_shape_color(self, target: str, cur_hex: str) -> None:
        from src.ui.components.color_widget import pick_color_with_alpha
        hx = pick_color_with_alpha(cur_hex, self, f"Pick {target.title()} Color")
        if hx is not None:
            self._state.apply_color_to_selection(hx, target=target)

    def _set_shape_width(self, val: float) -> None:
        self._state.active_stroke_width = float(val)
        self._state.apply_stroke_width_to_selection(val)

    def _apply_liquid_op(self, op: str) -> None:
        lyr = self._state.get_selected_layer()
        if not isinstance(lyr, VectorLayer) or not lyr.paths:
            return
        own_tx = self._state.begin_undo_transaction("Liquid Shape Op")
        if op == "normal":
            lyr.liquid_shapes_enabled = False
        else:
            lyr.liquid_shapes_enabled = True
            sel_ids = [i for i in (getattr(self._state, "selected_path_indices", []) or []) if 0 <= i < len(lyr.paths)]
            if not sel_ids:
                idx = self._state.selected_path_idx
                if idx is not None and 0 <= idx < len(lyr.paths):
                    sel_ids = [idx]
                else:
                    sel_ids = [len(lyr.paths) - 1]
            mod_ids = [i for i in sel_ids if i > 0]
            if not mod_ids and len(lyr.paths) >= 2:
                mod_ids = [1]
                self._state.selected_path_idx = 1
                self._state.selected_path_indices = [1]
            for i in mod_ids:
                lyr.paths[i].liquid_op = op
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.selection_changed.emit()
        self._state.scene_dirty.emit()
        self.rebuild()

    def _apply_width_profile(self, kind: str) -> None:
        self._state.apply_stroke_width_profile(kind)
        if self._viewport is not None:
            self._viewport.update()
