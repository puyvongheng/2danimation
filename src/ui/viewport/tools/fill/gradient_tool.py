"""Interactive on-canvas Gradient Tool (Linear / Radial / Conical handles + multi-stop editing)."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import QMessageBox

from src.core.interpolation.evaluator import evaluate_track
from src.core.math.vec2 import Vec2
from src.core.model.layers import VectorLayer
from src.core.model.shapes import VectorPath
from src.core.model.types import ToolType
from src.ui.viewport.tools.base import BaseViewportTool


class GradientTool(BaseViewportTool):
    """Drag on canvas to position Linear/Radial gradient handles and add/edit multiple color stops."""

    handled_tools = (ToolType.GRADIENT,)

    def __init__(self, viewport) -> None:
        super().__init__(viewport)
        self._drag_mode: str | None = None  # "p1", "p2", "stop", "new_line"
        self._drag_stop_idx: int = -1
        self._selected_stop_idx: int = 0
        self._target_path_idx: int | None = None

    def _active_vector_and_path(self) -> tuple[VectorLayer | None, VectorPath | None, int | None]:
        lyr = self.state.get_selected_layer()
        if not isinstance(lyr, VectorLayer) or not lyr.paths:
            return None, None, None
        pidx = self._target_path_idx if self._target_path_idx is not None else self.state.selected_path_idx
        if pidx is not None and 0 <= pidx < len(lyr.paths):
            return lyr, lyr.paths[pidx], pidx
        return lyr, lyr.paths[-1], len(lyr.paths) - 1

    @staticmethod
    def _ensure_stops(vp: VectorPath) -> list[tuple[float, str]]:
        st = vp.style
        if len(getattr(st, "gradient_stops", []) or []) < 2:
            st.gradient_stops = [(0.0, str(st.fill_color or "#FFFFFF")), (1.0, str(st.gradient_color2 or "#1E88E5"))]
        return st.gradient_stops

    def _stage_to_local(self, lyr: VectorLayer, stage_pt: Vec2, frame: float) -> Vec2:
        qtf = self.vp._get_layer_world_qtransform(lyr, frame)
        inv, ok = qtf.inverted()
        if ok:
            lp = inv.map(QPointF(float(stage_pt.x), float(stage_pt.y)))
            return Vec2(float(lp.x()), float(lp.y()))
        return stage_pt

    def _get_p1_p2(self, lyr: VectorLayer, vp: VectorPath, frame: float) -> tuple[QPointF, QPointF]:
        st = vp.style
        p1x_tr = lyr.point_tracks.get(f"{vp.id}:gradient_p1x")
        p1y_tr = lyr.point_tracks.get(f"{vp.id}:gradient_p1y")
        p2x_tr = lyr.point_tracks.get(f"{vp.id}:gradient_p2x")
        p2y_tr = lyr.point_tracks.get(f"{vp.id}:gradient_p2y")
        if (st.gradient_p1 is not None and st.gradient_p2 is not None) or (p1x_tr is not None and p2x_tr is not None):
            x1 = float(evaluate_track(p1x_tr, frame)) if p1x_tr is not None else float(st.gradient_p1[0])
            y1 = float(evaluate_track(p1y_tr, frame)) if p1y_tr is not None else float(st.gradient_p1[1])
            x2 = float(evaluate_track(p2x_tr, frame)) if p2x_tr is not None else float(st.gradient_p2[0])
            y2 = float(evaluate_track(p2y_tr, frame)) if p2y_tr is not None else float(st.gradient_p2[1])
            return QPointF(x1, y1), QPointF(x2, y2)
        if not vp.points:
            return QPointF(200.0, 200.0), QPointF(400.0, 200.0)
        xs = [pt.pos.x for pt in vp.points]
        ys = [pt.pos.y for pt in vp.points]
        cx, cy = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys))
        half = max(30.0, 0.5 * max(max(xs) - min(xs), max(ys) - min(ys)))
        ang_tr = lyr.point_tracks.get(f"{vp.id}:gradient_angle")
        ang = float(evaluate_track(ang_tr, frame)) if ang_tr is not None else float(st.gradient_angle)
        rad = math.radians(ang)
        dx, dy = math.cos(rad) * half, math.sin(rad) * half
        if getattr(st, "gradient_type", "linear") == "radial":
            return QPointF(cx, cy), QPointF(cx + half, cy)
        return QPointF(cx - dx, cy - dy), QPointF(cx + dx, cy + dy)

    def _set_p1_p2(self, lyr: VectorLayer, vp: VectorPath, p1: QPointF, p2: QPointF) -> None:
        st = vp.style
        st.fill_enabled = True
        st.gradient_enabled = True
        st.gradient_p1 = (float(p1.x()), float(p1.y()))
        st.gradient_p2 = (float(p2.x()), float(p2.y()))
        st.gradient_angle = math.degrees(math.atan2(p2.y() - p1.y(), p2.x() - p1.x()))
        self.state.set_shape_style_property(lyr, vp, "gradient_enabled", True)
        self.state.set_shape_style_property(lyr, vp, "gradient_p1x", float(p1.x()))
        self.state.set_shape_style_property(lyr, vp, "gradient_p1y", float(p1.y()))
        self.state.set_shape_style_property(lyr, vp, "gradient_p2x", float(p2.x()))
        self.state.set_shape_style_property(lyr, vp, "gradient_p2y", float(p2.y()))
        self.state.set_shape_style_property(lyr, vp, "gradient_angle", float(st.gradient_angle))

    def _pick_stop_color(self, lyr: VectorLayer, vp: VectorPath, idx: int) -> None:
        from src.ui.components.color_widget import pick_color_with_alpha

        stops = self._ensure_stops(vp)
        if not (0 <= idx < len(stops)):
            return
        frame = float(self.state.current_frame)
        tr = lyr.point_tracks.get(f"{vp.id}:gradient_stop_{idx}:color")
        cur_col = str(evaluate_track(tr, frame)) if tr is not None else str(stops[idx][1])
        hx = pick_color_with_alpha(cur_col, self.vp, f"Gradient Stop {idx + 1} Color")
        if hx is None:
            return
        pos_s = float(stops[idx][0])
        stops[idx] = (pos_s, hx)
        if idx == 0:
            vp.style.fill_color = hx
            self.state.set_shape_style_property(lyr, vp, "fill_color", hx)
        if idx == len(stops) - 1:
            vp.style.gradient_color2 = hx
            self.state.set_shape_style_property(lyr, vp, "gradient_color2", hx)
        self.state.set_shape_style_property(lyr, vp, f"gradient_stop_{idx}:color", hx)
        self.state.set_shape_style_property(lyr, vp, f"gradient_stop_{idx}:pos", pos_s)
        self.state.scene_dirty.emit()
        self.vp.update()

    def on_press(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType | None = None) -> bool:
        if event.button() != Qt.MouseButton.LeftButton:
            return False
        vp_w = self.vp
        lyr, vp, pidx = self._active_vector_and_path()
        if lyr is None or vp is None:
            QMessageBox.information(vp_w, "Gradient Tool", "Select a Vector Layer with a shape first.")
            return True
        if lyr.locked:
            return True

        frame = float(self.state.current_frame)
        loc = self._stage_to_local(lyr, stage_pt, frame)
        stops = self._ensure_stops(vp)
        p1, p2 = self._get_p1_p2(lyr, vp, frame)
        tol = 12.0 / max(0.1, vp_w._view_zoom)

        # 1. Hit-test existing stop handles on gradient line
        if vp.style.gradient_enabled:
            for idx_s, (t_pos, _col) in enumerate(stops):
                sp_tr = lyr.point_tracks.get(f"{vp.id}:gradient_stop_{idx_s}:pos")
                t_eff = float(evaluate_track(sp_tr, frame)) if sp_tr is not None else float(t_pos)
                hx = p1.x() + (p2.x() - p1.x()) * t_eff
                hy = p1.y() + (p2.y() - p1.y()) * t_eff
                if math.hypot(loc.x - hx, loc.y - hy) <= tol:
                    self._selected_stop_idx = idx_s
                    self._drag_stop_idx = idx_s
                    self._target_path_idx = pidx
                    if idx_s == 0:
                        self._drag_mode = "p1"
                    elif idx_s == len(stops) - 1:
                        self._drag_mode = "p2"
                    else:
                        self._drag_mode = "stop"
                    self.state.begin_undo_transaction("Edit Gradient")
                    vp_w._dragging = True
                    self.state.is_interacting = True
                    vp_w.update()
                    return True

            # 2. Click on gradient line (away from endpoints) -> add new color stop!
            vx, vy = p2.x() - p1.x(), p2.y() - p1.y()
            l2 = vx * vx + vy * vy
            if l2 > 16.0:
                t_proj = ((loc.x - p1.x()) * vx + (loc.y - p1.y()) * vy) / l2
                if 0.04 < t_proj < 0.96:
                    px_l = p1.x() + vx * t_proj
                    py_l = p1.y() + vy * t_proj
                    if math.hypot(loc.x - px_l, loc.y - py_l) <= tol * 0.85:
                        from src.core.interpolation.evaluator import _lerp_hex_color
                        sorted_s = sorted(stops, key=lambda s: float(s[0]))
                        new_col = sorted_s[0][1]
                        for a_s, b_s in zip(sorted_s, sorted_s[1:]):
                            if a_s[0] <= t_proj <= b_s[0]:
                                span = max(1e-4, b_s[0] - a_s[0])
                                new_col = _lerp_hex_color(a_s[1], b_s[1], (t_proj - a_s[0]) / span)
                                break
                        own_tx = self.state.begin_undo_transaction("Add Gradient Stop")
                        stops.append((float(t_proj), new_col))
                        stops.sort(key=lambda s: float(s[0]))
                        new_idx = next(i for i, s in enumerate(stops) if abs(s[0] - t_proj) < 1e-5)
                        self._selected_stop_idx = new_idx
                        for idx_k, (p_k, c_k) in enumerate(stops):
                            self.state.set_shape_style_property(lyr, vp, f"gradient_stop_{idx_k}:color", str(c_k))
                            self.state.set_shape_style_property(lyr, vp, f"gradient_stop_{idx_k}:pos", float(p_k))
                        self._pick_stop_color(lyr, vp, new_idx)
                        if own_tx:
                            self.state.commit_undo_transaction()
                        return True

        # 3. Check if clicking a specific shape to target it, then drag new gradient line
        deep = vp_w._pick_deepest_vector_at(stage_pt, allow_open_interior=True)
        if deep is not None and deep[0].id == lyr.id:
            picked_idx = deep[1]
            self._target_path_idx = picked_idx
            self.state.selected_path_idx = picked_idx
            vp = lyr.paths[picked_idx]
        else:
            self._target_path_idx = pidx

        self._ensure_stops(vp)
        self._drag_mode = "new_line"
        self.state.begin_undo_transaction("Gradient Drag")
        vp_w._dragging = True
        self.state.is_interacting = True
        p_loc = QPointF(loc.x, loc.y)
        self._set_p1_p2(lyr, vp, p_loc, QPointF(p_loc.x() + 4.0, p_loc.y()))
        self.state.scene_dirty.emit()
        vp_w.update()
        return True

    def on_double_click(self, event: QMouseEvent, stage_pt: Vec2) -> bool:
        lyr, vp, _ = self._active_vector_and_path()
        if lyr is None or vp is None or not vp.style.gradient_enabled:
            return False
        frame = float(self.state.current_frame)
        loc = self._stage_to_local(lyr, stage_pt, frame)
        stops = self._ensure_stops(vp)
        p1, p2 = self._get_p1_p2(lyr, vp, frame)
        tol = 13.0 / max(0.1, self.vp._view_zoom)
        for idx_s, (t_pos, _col) in enumerate(stops):
            sp_tr = lyr.point_tracks.get(f"{vp.id}:gradient_stop_{idx_s}:pos")
            t_eff = float(evaluate_track(sp_tr, frame)) if sp_tr is not None else float(t_pos)
            hx = p1.x() + (p2.x() - p1.x()) * t_eff
            hy = p1.y() + (p2.y() - p1.y()) * t_eff
            if math.hypot(loc.x - hx, loc.y - hy) <= tol:
                self._selected_stop_idx = idx_s
                self._pick_stop_color(lyr, vp, idx_s)
                return True
        return False

    def on_move(self, event: QMouseEvent, stage_pt: Vec2, delta_stage: Vec2 | None = None, tool: ToolType | None = None) -> bool:
        if not self.vp._dragging or self._drag_mode is None:
            return False
        lyr, vp, _ = self._active_vector_and_path()
        if lyr is None or vp is None:
            return True
        frame = float(self.state.current_frame)
        loc = self._stage_to_local(lyr, stage_pt, frame)
        p1, p2 = self._get_p1_p2(lyr, vp, frame)
        if self._drag_mode == "p1":
            self._set_p1_p2(lyr, vp, QPointF(loc.x, loc.y), p2)
        elif self._drag_mode in ("p2", "new_line"):
            self._set_p1_p2(lyr, vp, p1, QPointF(loc.x, loc.y))
        elif self._drag_mode == "stop":
            stops = self._ensure_stops(vp)
            if 0 < self._drag_stop_idx < len(stops) - 1:
                vx, vy = p2.x() - p1.x(), p2.y() - p1.y()
                l2 = max(1e-4, vx * vx + vy * vy)
                t_new = max(0.02, min(0.98, ((loc.x - p1.x()) * vx + (loc.y - p1.y()) * vy) / l2))
                stops[self._drag_stop_idx] = (t_new, stops[self._drag_stop_idx][1])
                self.state.set_shape_style_property(lyr, vp, f"gradient_stop_{self._drag_stop_idx}:pos", t_new)
        self.state.scene_dirty.emit()
        self.vp.update()
        return True

    def on_release(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType | None = None) -> bool:
        if self._drag_mode is not None:
            self._drag_mode = None
            self._drag_stop_idx = -1
            self.vp._dragging = False
            self.state.is_interacting = False
            self.state.commit_undo_transaction()
            self.state.scene_dirty.emit()
            self.vp.update()
            return True
        return False

    def draw_overlay(self, painter: QPainter) -> None:
        """Draw Illustrator/Photoshop-style gradient line, radial ring, and color stop handles."""
        lyr, vp, _ = self._active_vector_and_path()
        if lyr is None or vp is None:
            return
        frame = float(self.state.current_frame)
        p1, p2 = self._get_p1_p2(lyr, vp, frame)
        stops = self._ensure_stops(vp)
        qtf = self.vp._get_layer_world_qtransform(lyr, frame)
        w1 = qtf.map(p1)
        w2 = qtf.map(p2)
        inv_z = 1.0 / max(0.1, self.vp._view_zoom)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        if getattr(vp.style, "gradient_type", "linear") == "radial":
            rad = max(4.0, math.hypot(w2.x() - w1.x(), w2.y() - w1.y()))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor("#0F172A"), 3.2 * inv_z))
            painter.drawEllipse(w1, rad, rad)
            painter.setPen(QPen(QColor("#FFFFFF"), 1.6 * inv_z))
            painter.drawEllipse(w1, rad, rad)

        # Gradient axis line
        painter.setPen(QPen(QColor("#0F172A"), 3.2 * inv_z))
        painter.drawLine(w1, w2)
        painter.setPen(QPen(QColor("#FFFFFF"), 1.6 * inv_z))
        painter.drawLine(w1, w2)

        # Evaluate animated stop positions once for midpoint diamonds and stop circles
        eff_stops: list[tuple[float, str]] = []
        for idx_s, (t_pos, col_hex) in enumerate(stops):
            sp_tr = lyr.point_tracks.get(f"{vp.id}:gradient_stop_{idx_s}:pos")
            sc_tr = lyr.point_tracks.get(f"{vp.id}:gradient_stop_{idx_s}:color")
            t_eff = float(evaluate_track(sp_tr, frame)) if sp_tr is not None else float(t_pos)
            c_eff = str(evaluate_track(sc_tr, frame)) if sc_tr is not None else str(col_hex)
            eff_stops.append((t_eff, c_eff))

        # Midpoint diamond indicators between stops
        sorted_idx = sorted(range(len(eff_stops)), key=lambda i: eff_stops[i][0])
        for a_i, b_i in zip(sorted_idx, sorted_idx[1:]):
            tm = 0.5 * (eff_stops[a_i][0] + eff_stops[b_i][0])
            mx = w1.x() + (w2.x() - w1.x()) * tm
            my = w1.y() + (w2.y() - w1.y()) * tm
            d = 4.2 * inv_z
            painter.setBrush(QBrush(QColor("#F8FAFC")))
            painter.setPen(QPen(QColor("#0F172A"), 1.2 * inv_z))
            painter.drawPolygon([QPointF(mx, my - d), QPointF(mx + d, my), QPointF(mx, my + d), QPointF(mx - d, my)])

        # Color stop circles
        for idx_s, (t_eff, col_str) in enumerate(eff_stops):
            c_eff = QColor(col_str)
            hx = w1.x() + (w2.x() - w1.x()) * t_eff
            hy = w1.y() + (w2.y() - w1.y()) * t_eff
            r = (7.0 if idx_s == self._selected_stop_idx else 5.8) * inv_z
            painter.setBrush(QBrush(c_eff))
            painter.setPen(QPen(QColor("#38BDF8") if idx_s == self._selected_stop_idx else QColor("#FFFFFF"), 2.4 * inv_z))
            painter.drawEllipse(QPointF(hx, hy), r, r)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor("#0F172A"), 1.0 * inv_z))
            painter.drawEllipse(QPointF(hx, hy), r + 1.0 * inv_z, r + 1.0 * inv_z)

        painter.restore()
