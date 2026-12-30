"""Freehand, Blob/Scatter brushes, Eraser, Point Reduction, Shape primitives, Shape Builder, Live Corners, and Text tools."""

from __future__ import annotations

import copy
import math
import random

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetricsF,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPen,
)
from PySide6.QtWidgets import QApplication, QPlainTextEdit

from src.core.math.vec2 import Vec2
from src.core.math.vector_ops import make_blob_contour, set_point_curvature, simplify_points_rdp
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import TextLayer, VectorLayer
from src.core.model.shapes import (
    VectorPath,
    VectorPoint,
    build_rounded_box_points,
    detect_box_corners,
    make_arrow_path,
    make_ellipse_path,
    make_line_path,
    make_named_shape_path,
    make_polygon_path,
    make_rectangle_path,
    make_star_path,
    make_triangle_path,
)
from src.core.model.types import InterpolationType, ShapeStyle, ToolType
from src.ui.viewport.tools.base import BaseViewportTool


class DrawBrushShapeMixin:
    """ViewportWidget mixin owning brush/shape builders, live corner widgets, and inline text editing."""

    def _ensure_inline_text_edit(self) -> QPlainTextEdit:
        if self._inline_text_edit is None:
            ed = QPlainTextEdit(self)
            ed.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            ed.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
            ed.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
            ed.setToolTip("Type directly on canvas • Ctrl+Enter or click outside to finish • Esc to cancel")
            ed.installEventFilter(self)
            ed.textChanged.connect(self._on_inline_text_changed)
            ed.hide()
            self._inline_text_edit = ed
        return self._inline_text_edit

    def _position_inline_text_editor(self) -> None:
        if self._inline_text_edit is None or self._editing_text_layer_id is None:
            return
        layer = self._state.doc.find_layer(self._editing_text_layer_id)
        if not isinstance(layer, TextLayer):
            self._commit_inline_text_edit(cancel=False)
            return
        from src.engine.rendering.text_renderer import compute_text_layer_local_rect

        frame = float(self._state.current_frame)
        local_rect = compute_text_layer_local_rect(layer, frame)
        world_qtf = self._get_layer_world_qtransform(layer, frame)
        view_qtf = self._get_view_qtransform()
        screen_rect = view_qtf.mapRect(world_qtf.mapRect(local_rect))
        world_scale = max(0.1, math.hypot(world_qtf.m11(), world_qtf.m12()))
        eff_pt = max(11.0, min(96.0, float(layer.font_size) * world_scale * max(0.1, self._view_zoom)))
        font = QFont(layer.font_family or "Khmer OS Battambang")
        if not font.exactMatch():
            font = QFont("Khmer OS Battambang")
        font.setPointSizeF(eff_pt)
        font.setBold(bool(getattr(layer, "bold", True)))
        font.setItalic(bool(getattr(layer, "italic", False)))
        ed = self._inline_text_edit
        ed.setFont(font)
        fm = QFontMetricsF(font)
        raw_text = ed.toPlainText() or "Text"
        lines = raw_text.splitlines() or ["Text"]
        max_line_w = max(float(fm.horizontalAdvance(ln)) for ln in lines)
        text_h = len(lines) * float(fm.height()) * max(1.0, float(getattr(layer, "line_spacing", 1.2)))
        pad_w = 48
        pad_h = 28
        max_avail_w = max(160, self.width() - 16)
        max_avail_h = max(48, self.height() - 16)
        box_w = min(max_avail_w, max(160, int(max(screen_rect.width(), max_line_w)) + pad_w))
        box_h = min(max_avail_h, max(48, int(max(screen_rect.height(), text_h)) + pad_h))
        x = max(8, min(self.width() - box_w - 8, int(round(screen_rect.left())) - 6))
        y = max(8, min(self.height() - box_h - 8, int(round(screen_rect.top())) - 6))
        ed.setGeometry(x, y, box_w, box_h)

    def _begin_inline_text_edit(self, layer: TextLayer) -> None:
        if self._editing_text_layer_id is not None and self._editing_text_layer_id != layer.id:
            self._commit_inline_text_edit(cancel=False)
        if self._state.selected_layer_id != layer.id:
            self._state.select_layer(layer.id)
        ed = self._ensure_inline_text_edit()
        self._editing_text_layer_id = layer.id
        self._inline_text_orig = str(layer.text or "")
        col = str(getattr(layer, "text_color", "#FFFFFF") or "#FFFFFF")
        ed.setStyleSheet(
            f"QPlainTextEdit {{ background: rgba(15, 23, 42, 0.90); color: {col}; "
            "border: 2px solid #38BDF8; border-radius: 0px; padding: 4px 6px; }}"
        )
        max_w = float(getattr(layer, "max_width", 0.0) or 0.0)
        ed.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth if max_w > 20.0 else QPlainTextEdit.LineWrapMode.NoWrap)
        self._inline_text_syncing = True
        ed.setPlainText(self._inline_text_orig)
        self._inline_text_syncing = False
        self._position_inline_text_editor()
        ed.selectAll()
        ed.show()
        ed.raise_()
        ed.setFocus()
        self.update()

    def _on_inline_text_changed(self) -> None:
        if self._inline_text_syncing or self._editing_text_layer_id is None or self._inline_text_edit is None:
            return
        layer = self._state.doc.find_layer(self._editing_text_layer_id)
        if not isinstance(layer, TextLayer):
            return
        layer.text = self._inline_text_edit.toPlainText()
        self._position_inline_text_editor()
        self._scene_rev += 1
        self._stage_cache_pm = None
        self._state.scene_dirty.emit()
        self.update()

    def _commit_inline_text_edit(self, cancel: bool = False) -> None:
        if self._editing_text_layer_id is None:
            return
        lid = self._editing_text_layer_id
        orig = self._inline_text_orig
        new_txt = orig if cancel else (self._inline_text_edit.toPlainText() if self._inline_text_edit is not None else orig)
        self._editing_text_layer_id = None
        if self._inline_text_edit is not None:
            self._inline_text_syncing = True
            self._inline_text_edit.hide()
            self._inline_text_syncing = False
        layer = self._state.doc.find_layer(lid)
        if isinstance(layer, TextLayer):
            if cancel:
                if layer.text != orig:
                    layer.text = orig
                    self._scene_rev += 1
                    self._stage_cache_pm = None
                    self._state.scene_dirty.emit()
            elif new_txt != orig:
                layer.text = orig
                self._state.begin_undo_transaction("Edit Text")
                layer.text = new_txt
                self._state.commit_undo_transaction()
                self._scene_rev += 1
                self._stage_cache_pm = None
                self._state.document_changed.emit()
                self._state.scene_dirty.emit()
        self.setFocus()
        self.update()

    def _handle_inline_text_key_event(self, obj, ev) -> bool:
        if obj is getattr(self, "_inline_text_edit", None) and ev.type() == QEvent.Type.KeyPress:
            if ev.key() == Qt.Key.Key_Escape:
                self._commit_inline_text_edit(cancel=True)
                return True
            if (ev.modifiers() & Qt.KeyboardModifier.ControlModifier) and ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self._commit_inline_text_edit(cancel=False)
                return True
        return False

    def _eval_animated_path_for_corners(self, layer: VectorLayer, vp: VectorPath, frame: float) -> VectorPath:
        """Build a temporary local-space VectorPath evaluated at *frame* (including point tracks & bone deformation)."""
        if frame <= 0.0 and not getattr(layer, "point_tracks", None):
            return vp
        pts: list[VectorPoint] = []
        for i, pt in enumerate(vp.points):
            lp = self._vector_point_local_pos(layer, vp, i, frame)
            h_in_q = self._deform_handle_local(layer, vp, i, pt.handle_in, frame) if pt.handle_in is not None else None
            h_out_q = self._deform_handle_local(layer, vp, i, pt.handle_out, frame) if pt.handle_out is not None else None
            pts.append(
                VectorPoint(
                    pos=Vec2(lp.x(), lp.y()),
                    handle_in=Vec2(h_in_q.x(), h_in_q.y()) if h_in_q is not None else None,
                    handle_out=Vec2(h_out_q.x(), h_out_q.y()) if h_out_q is not None else None,
                )
            )
        return VectorPath(id=vp.id, points=pts, closed=vp.closed, subpaths=vp.subpaths, triangles=vp.triangles)

    def _apply_rounded_box_at_current_frame(
        self,
        layer: VectorLayer,
        p_idx: int,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        new_radii: tuple[float, float, float, float],
    ) -> None:
        """Apply rounded box corners cleanly at Frame 0 or keyframed onto point_tracks at Frame > 0."""
        vp = layer.paths[p_idx]
        cur_f = int(self._state.current_frame)
        prefix = f"{vp.id}:"
        has_pt_tracks = any(k.startswith(prefix) for k in getattr(layer, "point_tracks", {}))
        if cur_f == 0 and not has_pt_tracks:
            vp.points = build_rounded_box_points(x0, y0, x1, y1, new_radii)
            vp.closed = True
            return

        eff_radii = tuple(max(0.8, float(r)) for r in new_radii)
        new_pts = build_rounded_box_points(x0, y0, x1, y1, eff_radii)

        if len(new_pts) != len(vp.points):
            kf_frames: set[int] = {0, cur_f}
            for k, tr in list(layer.point_tracks.items()):
                if k.startswith(prefix):
                    kf_frames.update(tr.keyframe_frames())
            per_frame_pts: dict[int, list[VectorPoint]] = {}
            for kf_f in sorted(kf_frames):
                ev_p = self._eval_animated_path_for_corners(layer, vp, float(kf_f))
                det = detect_box_corners(ev_p)
                if det is not None:
                    bx0, by0, bx1, by1, old_r = det
                else:
                    bx0, by0, bx1, by1, old_r = x0, y0, x1, y1, new_radii
                r_use = eff_radii if kf_f == cur_f else tuple(max(0.8, float(r)) for r in old_r)
                per_frame_pts[kf_f] = build_rounded_box_points(bx0, by0, bx1, by1, r_use)

            for k in [k for k in layer.point_tracks if k.startswith(prefix)]:
                del layer.point_tracks[k]
            rest_pts = per_frame_pts[0]
            vp.points = rest_pts
            vp.closed = True
            for i, rpt in enumerate(rest_pts):
                tx = KeyframeTrack(f"{vp.id}:{i}:x", rpt.pos.x)
                ty = KeyframeTrack(f"{vp.id}:{i}:y", rpt.pos.y)
                for kf_f, fpts in sorted(per_frame_pts.items()):
                    if i < len(fpts):
                        tx.set_keyframe(kf_f, fpts[i].pos.x, InterpolationType.SMOOTH)
                        ty.set_keyframe(kf_f, fpts[i].pos.y, InterpolationType.SMOOTH)
                layer.point_tracks[tx.property_name] = tx
                layer.point_tracks[ty.property_name] = ty
                for h_attr, kind in (("handle_in", "hin"), ("handle_out", "hout")):
                    rh = getattr(rpt, h_attr)
                    if rh is None:
                        continue
                    tdx = KeyframeTrack(f"{vp.id}:{i}:{kind}_dx", rh.x - rpt.pos.x)
                    tdy = KeyframeTrack(f"{vp.id}:{i}:{kind}_dy", rh.y - rpt.pos.y)
                    for kf_f, fpts in sorted(per_frame_pts.items()):
                        if i < len(fpts):
                            fh = getattr(fpts[i], h_attr) or fpts[i].pos
                            tdx.set_keyframe(kf_f, fh.x - fpts[i].pos.x, InterpolationType.SMOOTH)
                            tdy.set_keyframe(kf_f, fh.y - fpts[i].pos.y, InterpolationType.SMOOTH)
                    layer.point_tracks[tdx.property_name] = tdx
                    layer.point_tracks[tdy.property_name] = tdy
            return

        for pt_i, npt in enumerate(new_pts):
            self._state.set_vector_point_pos(layer, p_idx, pt_i, npt.pos, emit_dirty=False)
            self._state.set_vector_point_handles(layer, p_idx, pt_i, npt.handle_in, npt.handle_out, emit_dirty=False)
        vp.closed = True

    def _get_live_corner_box_info(self) -> dict | None:
        """Return target box rect, per-corner radii, and 4 stage-space ⊙ widget positions if eligible."""
        if self._state.active_tool not in (
            ToolType.TRANSFORM,
            ToolType.TRANSFORM_POINTS,
            ToolType.SELECT,
            ToolType.RECTANGLE,
            ToolType.DRAW_SHAPE,
        ):
            return None
        if self._state.selected_bone_id or len(self._state.selected_layer_ids or []) > 1:
            return None
        if getattr(self, "_multi_tf_start", None):
            return None

        frame = float(self._state.current_frame)
        drag = self._live_corner_drag
        if drag is not None:
            layer = self._state.doc.find_layer(drag["layer_id"])
            if not isinstance(layer, VectorLayer) or not layer.visible or layer.locked:
                return None
            p_idx = int(drag["path_idx"])
            if not (0 <= p_idx < len(layer.paths)):
                return None
            x0, y0, x1, y1 = drag["rect"]
            radii = tuple(drag["current_radii"])
        else:
            layer = self._state.get_selected_layer()
            if not isinstance(layer, VectorLayer) or not layer.visible or layer.locked or not layer.paths:
                return None
            p_idx: int | None = None
            sp = self._state.selected_path_idx
            if sp is not None and 0 <= sp < len(layer.paths):
                p_idx = sp
            elif self._selected_vector_points:
                p_set = {pi for (pi, _pti) in self._selected_vector_points if 0 <= pi < len(layer.paths)}
                if len(p_set) == 1:
                    p_idx = next(iter(p_set))
            if p_idx is None:
                ep = self._editing_path_idx
                if ep is not None and 0 <= ep < len(layer.paths):
                    p_idx = ep
                elif len(layer.paths) == 1:
                    p_idx = 0
            if p_idx is None:
                return None
            eval_vp = self._eval_animated_path_for_corners(layer, layer.paths[p_idx], frame)
            detected = detect_box_corners(eval_vp)
            if detected is None:
                return None
            x0, y0, x1, y1, radii = detected

        qtf = self._get_layer_world_qtransform(layer, frame)
        p_tl = qtf.map(QPointF(x0, y0))
        p_tr = qtf.map(QPointF(x1, y0))
        p_bl = qtf.map(QPointF(x0, y1))
        w_px = math.hypot(p_tr.x() - p_tl.x(), p_tr.y() - p_tl.y()) * self._view_zoom
        h_px = math.hypot(p_bl.x() - p_tl.x(), p_bl.y() - p_tl.y()) * self._view_zoom
        if drag is None and (w_px < 32.0 or h_px < 32.0):
            return None

        bw = max(1e-4, x1 - x0)
        bh = max(1e-4, y1 - y0)
        sx_eff = max(0.05, w_px / bw)
        sy_eff = max(0.05, h_px / bh)

        corners = (
            (x0, y0, 1.0, 1.0),
            (x1, y0, -1.0, 1.0),
            (x1, y1, -1.0, -1.0),
            (x0, y1, 1.0, -1.0),
        )
        widgets: list[tuple[int, QPointF, QPointF, tuple[float, float]]] = []
        for c_idx, (cx, cy, dx, dy) in enumerate(corners):
            r_i = float(radii[c_idx])
            inset_x = min(bw * 0.40, max(14.0 / sx_eff, r_i))
            inset_y = min(bh * 0.40, max(14.0 / sy_eff, r_i))
            loc = QPointF(cx + dx * inset_x, cy + dy * inset_y)
            widgets.append((c_idx, qtf.map(loc), loc, (dx, dy)))

        return {
            "layer": layer,
            "path_idx": p_idx,
            "rect": (x0, y0, x1, y1),
            "radii": radii,
            "qtf": qtf,
            "widgets": widgets,
        }

    def _hit_test_live_corner_widget(self, stage_pt: Vec2 | None) -> dict | None:
        if stage_pt is None:
            return None
        info = self._get_live_corner_box_info()
        if info is None:
            return None
        tol = 10.0 / max(0.1, self._view_zoom)
        best_d = tol
        best_idx: int | None = None
        for c_idx, st_pt, _loc, _dir in info["widgets"]:
            d = math.hypot(stage_pt.x - st_pt.x(), stage_pt.y - st_pt.y())
            if d <= best_d:
                best_d = d
                best_idx = c_idx
        if best_idx is None:
            return None
        return {**info, "corner_idx": best_idx}

    def _start_live_corner_drag(
        self,
        hit: dict,
        stage_pt: Vec2,
        modifiers: Qt.KeyboardModifier = Qt.KeyboardModifier.NoModifier,
    ) -> None:
        inv_qtf, ok = hit["qtf"].inverted()
        if not ok:
            return
        layer: VectorLayer = hit["layer"]
        p_idx = int(hit["path_idx"])
        c_idx = int(hit["corner_idx"])
        start_local = inv_qtf.map(QPointF(stage_pt.x, stage_pt.y))
        dir_xy = next((w[3] for w in hit["widgets"] if w[0] == c_idx), (1.0, 1.0))
        vp = layer.paths[p_idx]
        n_pts = len(vp.points)
        sel_in_p = {pt_i for (pi, pt_i) in self._selected_vector_points if pi == p_idx}
        had_all_pts_selected = n_pts > 0 and len(sel_in_p) == n_pts
        if self._state.active_tool in (ToolType.TRANSFORM_POINTS, ToolType.SELECT):
            self._editing_vector_layer_id = layer.id
        self._live_corner_drag = {
            "layer_id": layer.id,
            "path_idx": p_idx,
            "corner_idx": c_idx,
            "rect": hit["rect"],
            "start_radii": hit["radii"],
            "current_radii": hit["radii"],
            "start_local": start_local,
            "start_screen": self._drag_start_screen,
            "dir": dir_xy,
            "moved": False,
            "modifiers_at_press": modifiers,
            "single": False,
            "affected_corners": None,
            "had_all_pts_selected": had_all_pts_selected,
        }

    def _update_live_corner_drag(
        self,
        stage_pt: Vec2,
        modifiers: Qt.KeyboardModifier,
        screen_pos: QPointF | None = None,
    ) -> None:
        drag = self._live_corner_drag
        if drag is None:
            return
        layer = self._state.doc.find_layer(drag["layer_id"])
        p_idx = int(drag["path_idx"])
        if not isinstance(layer, VectorLayer) or not (0 <= p_idx < len(layer.paths)):
            return
        vp = layer.paths[p_idx]
        inv_qtf, ok = self._get_layer_world_qtransform(layer, float(self._state.current_frame)).inverted()
        if not ok:
            return
        cur_local = inv_qtf.map(QPointF(stage_pt.x, stage_pt.y))
        start_local: QPointF = drag["start_local"]

        if not drag.get("moved", False):
            start_scr = drag.get("start_screen")
            if screen_pos is not None and start_scr is not None:
                move_px = math.hypot(screen_pos.x() - start_scr.x(), screen_pos.y() - start_scr.y())
            else:
                move_px = math.hypot(cur_local.x() - start_local.x(), cur_local.y() - start_local.y()) * self._view_zoom
            if move_px < 3.0:
                return
            drag["moved"] = True

        dx_l = cur_local.x() - start_local.x()
        dy_l = cur_local.y() - start_local.y()
        dir_x, dir_y = drag["dir"]
        dr = 0.5 * (dx_l * dir_x + dy_l * dir_y)

        x0, y0, x1, y1 = drag["rect"]
        max_r = max(0.0, min(x1 - x0, y1 - y0) * 0.5 - 0.5)
        c_idx = int(drag["corner_idx"])
        start_radii = drag["start_radii"]
        r_new = max(0.0, min(max_r, float(start_radii[c_idx]) + dr))
        if modifiers & Qt.KeyboardModifier.ShiftModifier:
            r_new = min(max_r, round(r_new / 5.0) * 5.0)

        target = (drag["layer_id"], p_idx)
        active_set = set(self._active_live_corners) if self._active_live_corner_target == target else set()
        alt_single = bool(modifiers & Qt.KeyboardModifier.AltModifier)

        if c_idx in active_set:
            new_radii_list = list(start_radii)
            for ci in active_set:
                ri = max(0.0, min(max_r, float(start_radii[ci]) + dr))
                if modifiers & Qt.KeyboardModifier.ShiftModifier:
                    ri = min(max_r, round(ri / 5.0) * 5.0)
                new_radii_list[ci] = ri
            new_radii = (
                float(new_radii_list[0]),
                float(new_radii_list[1]),
                float(new_radii_list[2]),
                float(new_radii_list[3]),
            )
            drag["single"] = False
            drag["affected_corners"] = sorted(active_set)
        elif alt_single:
            new_radii_list = list(start_radii)
            new_radii_list[c_idx] = r_new
            new_radii = (
                float(new_radii_list[0]),
                float(new_radii_list[1]),
                float(new_radii_list[2]),
                float(new_radii_list[3]),
            )
            drag["single"] = True
            drag["affected_corners"] = [c_idx]
        else:
            if active_set:
                self._active_live_corners.clear()
                self._active_live_corner_target = None
            new_radii = (r_new, r_new, r_new, r_new)
            drag["single"] = False
            drag["affected_corners"] = [0, 1, 2, 3]

        self._apply_rounded_box_at_current_frame(layer, p_idx, x0, y0, x1, y1, new_radii)

        n_new = len(vp.points)
        if drag.get("had_all_pts_selected"):
            kept = {(pi, pti) for (pi, pti) in self._selected_vector_points if pi != p_idx}
            kept.update((p_idx, i) for i in range(n_new))
            self._selected_vector_points = kept
        else:
            self._selected_vector_points = {
                (pi, pti) for (pi, pti) in self._selected_vector_points if pi != p_idx or pti < n_new
            }
        if self._active_vector_point is not None and self._active_vector_point[0] == p_idx:
            if self._active_vector_point[1] >= n_new:
                self._active_vector_point = None

        drag["current_radii"] = new_radii
        self._state.scene_dirty.emit()
        self.update()

    def _apply_live_corner_radius(self, layer: VectorLayer, stage_pt: Vec2) -> None:
        """Round corners of the target VectorPath live when dragging an Illustrator ⊙ corner widget."""
        idx = self._state.selected_path_idx
        p_idx = idx if (idx is not None and 0 <= idx < len(layer.paths)) else 0
        vp = layer.paths[p_idx]
        if not vp.points:
            return
        if self._radius_start_rect is None:
            ev_vp = self._eval_animated_path_for_corners(layer, vp, float(self._state.current_frame))
            xs = [pt.pos.x for pt in ev_vp.points]
            ys = [pt.pos.y for pt in ev_vp.points]
            self._radius_start_rect = (min(xs), min(ys), max(xs), max(ys))
        x0, y0, x1, y1 = self._radius_start_rect
        w, h = max(2.0, x1 - x0), max(2.0, y1 - y0)
        dist = math.hypot(stage_pt.x - self._drag_start_stage.x, stage_pt.y - self._drag_start_stage.y)
        r = max(0.0, min(min(w, h) / 2.0 - 0.5, dist))
        self._apply_rounded_box_at_current_frame(layer, p_idx, x0, y0, x1, y1, (r, r, r, r))
        self._state.scene_dirty.emit()

    @staticmethod
    def _build_blob_stroke_qpath(local_pts: list[Vec2], radius: float) -> QPainterPath:
        if len(local_pts) == 1:
            qp = QPainterPath()
            qp.addEllipse(QPointF(local_pts[0].x, local_pts[0].y), radius, radius)
            return qp
        stroke_p = QPainterPath()
        stroke_p.moveTo(local_pts[0].x, local_pts[0].y)
        for p_l in local_pts[1:]:
            stroke_p.lineTo(p_l.x, p_l.y)
        stroker = QPainterPathStroker()
        stroker.setWidth(radius * 2.0)
        stroker.setCapStyle(Qt.PenCapStyle.RoundCap)
        stroker.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        return stroker.createStroke(stroke_p).simplified()

    @staticmethod
    def _qpolygon_to_vector_path(
        poly,
        name: str,
        style: ShapeStyle,
        min_step: float = 3.5,
        curvature: float = 0.391379,
        preserve_corners: bool = False,
    ) -> VectorPath | None:
        raw_p = [Vec2(q.x(), q.y()) for q in list(poly)[:-1]]
        if len(raw_p) < 3:
            return None
        if min_step > 0.0:
            simp = [raw_p[0]]
            for rp in raw_p[1:]:
                if simp[-1].distance_to(rp) >= min_step:
                    simp.append(rp)
        else:
            simp = raw_p
        if len(simp) < 3:
            return None
        pts = [VectorPoint(v) for v in simp]
        if preserve_corners and len(pts) > 4:
            reduced = simplify_points_rdp(pts, 1.4)
            if len(reduced) >= 3:
                pts = reduced
        vp = VectorPath(name=name, points=pts, closed=True, style=style)
        n = len(vp.points)
        for pi in range(n):
            c_val = curvature
            if preserve_corners and n >= 3:
                p_prev = vp.points[(pi - 1) % n].pos
                p_curr = vp.points[pi].pos
                p_next = vp.points[(pi + 1) % n].pos
                d1x, d1y = p_curr.x - p_prev.x, p_curr.y - p_prev.y
                d2x, d2y = p_next.x - p_curr.x, p_next.y - p_curr.y
                len1 = math.hypot(d1x, d1y)
                len2 = math.hypot(d2x, d2y)
                if len1 > 1e-4 and len2 > 1e-4:
                    dot = (d1x * d2x + d1y * d2y) / (len1 * len2)
                    # Keep sharp corners (Peak=0) on >~32 deg turns or long straight edges
                    if dot < 0.85 or (max(len1, len2) > 28.0 and dot < 0.97):
                        c_val = 0.0
            set_point_curvature(vp, pi, c_val)
        return vp

    @staticmethod
    def _fit_cubic_bezier_segment(
        pts: list[Vec2],
        t_hat1: Vec2,
        t_hat2: Vec2,
    ) -> tuple[Vec2, Vec2, float, int]:
        """Least-squares fit of a single cubic Bezier to pts[0..n-1] with end tangents t_hat1, t_hat2."""
        n = len(pts)
        # Chord-length parameterization
        u = [0.0]
        for k in range(1, n):
            u.append(u[-1] + pts[k].distance_to(pts[k - 1]))
        total_len = u[-1]
        if total_len < 1e-6:
            return pts[0], pts[-1], 0.0, n // 2
        u = [val / total_len for val in u]

        p0, p3 = pts[0], pts[-1]
        c00 = c01 = c11 = x0 = x1 = 0.0
        for k in range(n):
            uk = u[k]
            mu = 1.0 - uk
            b0 = mu * mu * mu
            b1 = 3.0 * uk * mu * mu
            b2 = 3.0 * uk * uk * mu
            b3 = uk * uk * uk
            a1x, a1y = t_hat1.x * b1, t_hat1.y * b1
            a2x, a2y = t_hat2.x * b2, t_hat2.y * b2
            c00 += a1x * a1x + a1y * a1y
            c01 += a1x * a2x + a1y * a2y
            c11 += a2x * a2x + a2y * a2y
            bx = p0.x * (b0 + b1) + p3.x * (b2 + b3)
            by = p0.y * (b0 + b1) + p3.y * (b2 + b3)
            rx, ry = pts[k].x - bx, pts[k].y - by
            x0 += rx * a1x + ry * a1y
            x1 += rx * a2x + ry * a2y

        det = c00 * c11 - c01 * c01
        if abs(det) > 1e-9:
            alpha1 = (x0 * c11 - x1 * c01) / det
            alpha2 = (c00 * x1 - c01 * x0) / det
        else:
            alpha1 = alpha2 = total_len / 3.0

        seg_d = p0.distance_to(p3)
        eps_len = max(1e-6, seg_d * 1e-6)
        if alpha1 < eps_len or alpha2 < eps_len:
            alpha1 = alpha2 = seg_d / 3.0

        c1 = Vec2(p0.x + t_hat1.x * alpha1, p0.y + t_hat1.y * alpha1)
        c2 = Vec2(p3.x + t_hat2.x * alpha2, p3.y + t_hat2.y * alpha2)

        max_err = 0.0
        split_idx = n // 2
        for k in range(1, n - 1):
            uk = u[k]
            mu = 1.0 - uk
            qx = (
                mu * mu * mu * p0.x
                + 3.0 * uk * mu * mu * c1.x
                + 3.0 * uk * uk * mu * c2.x
                + uk * uk * uk * p3.x
            )
            qy = (
                mu * mu * mu * p0.y
                + 3.0 * uk * mu * mu * c1.y
                + 3.0 * uk * uk * mu * c2.y
                + uk * uk * uk * p3.y
            )
            err = math.hypot(pts[k].x - qx, pts[k].y - qy)
            if err > max_err:
                max_err = err
                split_idx = k
        return c1, c2, max_err, split_idx

    @classmethod
    def _fit_bezier_run(
        cls,
        pts: list[Vec2],
        t_hat1: Vec2,
        t_hat2: Vec2,
        tol: float = 1.6,
        depth: int = 0,
    ) -> list[tuple[Vec2, Vec2, Vec2, Vec2]]:
        """Recursively fit minimal cubic Bezier segments (p0, c1, c2, p3) to pts."""
        if len(pts) <= 2:
            p0, p3 = pts[0], pts[-1]
            return [(p0, p0, p3, p3)]
        # Straight-line check first: avoid curved handles on flat segments
        p0, p3 = pts[0], pts[-1]
        dx, dy = p3.x - p0.x, p3.y - p0.y
        seg_len = math.hypot(dx, dy)
        if seg_len > 1e-4:
            max_line_err = max(
                abs((p.x - p0.x) * dy - (p.y - p0.y) * dx) / seg_len
                for p in pts[1:-1]
            )
            if max_line_err <= 0.65:
                return [(p0, p0, p3, p3)]

        c1, c2, max_err, split_idx = cls._fit_cubic_bezier_segment(pts, t_hat1, t_hat2)
        if max_err <= tol or depth >= 4 or len(pts) <= 4:
            return [(p0, c1, c2, p3)]

        split_idx = max(1, min(len(pts) - 2, split_idx))
        # Center tangent at split point
        tx = pts[split_idx + 1].x - pts[split_idx - 1].x
        ty = pts[split_idx + 1].y - pts[split_idx - 1].y
        t_len = math.hypot(tx, ty)
        if t_len > 1e-6:
            t_mid_out = Vec2(tx / t_len, ty / t_len)
            t_mid_in = Vec2(-t_mid_out.x, -t_mid_out.y)
        else:
            t_mid_in = t_hat2
            t_mid_out = t_hat1

        left = cls._fit_bezier_run(pts[: split_idx + 1], t_hat1, t_mid_in, tol, depth + 1)
        right = cls._fit_bezier_run(pts[split_idx:], t_mid_out, t_hat2, tol, depth + 1)
        return left + right

    @classmethod
    def _qpath_to_vector_paths(
        cls,
        qpath: QPainterPath,
        name: str,
        style: ShapeStyle,
    ) -> list[VectorPath]:
        """Convert a QPainterPath into closed VectorPaths with minimal points & smooth Bezier handles."""
        # Extract dense subpaths first (handles both LineTo and CurveTo from Qt)
        subpaths: list[list[Vec2]] = []
        cur: list[Vec2] = []
        count = qpath.elementCount()
        i = 0
        while i < count:
            el = qpath.elementAt(i)
            t = el.type
            if t == QPainterPath.ElementType.MoveToElement:
                if len(cur) >= 3:
                    subpaths.append(cur)
                cur = [Vec2(el.x, el.y)]
            elif t == QPainterPath.ElementType.LineToElement and cur:
                p = Vec2(el.x, el.y)
                if p.distance_to(cur[-1]) >= 0.5:
                    cur.append(p)
            elif t == QPainterPath.ElementType.CurveToElement and cur and i + 2 < count:
                c1 = Vec2(el.x, el.y)
                el_c2 = qpath.elementAt(i + 1)
                el_end = qpath.elementAt(i + 2)
                c2 = Vec2(el_c2.x, el_c2.y)
                end_pt = Vec2(el_end.x, el_end.y)
                p0 = cur[-1]
                i += 2
                # Sample cubic at 8 steps so corner/curve fitter sees smooth geometry
                for s in range(1, 9):
                    u = s / 8.0
                    mu = 1.0 - u
                    qx = mu**3 * p0.x + 3 * u * mu**2 * c1.x + 3 * u**2 * mu * c2.x + u**3 * end_pt.x
                    qy = mu**3 * p0.y + 3 * u * mu**2 * c1.y + 3 * u**2 * mu * c2.y + u**3 * end_pt.y
                    qp = Vec2(qx, qy)
                    if qp.distance_to(cur[-1]) >= 0.5:
                        cur.append(qp)
            i += 1
        if len(cur) >= 3:
            subpaths.append(cur)

        result: list[VectorPath] = []
        for raw_pts in subpaths:
            # Drop duplicate closing vertex if present
            if len(raw_pts) >= 4 and raw_pts[-1].distance_to(raw_pts[0]) < 0.75:
                raw_pts = raw_pts[:-1]
            n = len(raw_pts)
            if n < 3:
                continue

            # Detect sharp corners using local incoming/outgoing tangents (~2.2px window)
            def _tangent_at(idx: int, step_dir: int) -> Vec2:
                acc_x = acc_y = 0.0
                dist_sum = 0.0
                k = idx
                for _ in range(min(3, n - 1)):
                    nxt = (k + step_dir) % n
                    dx = raw_pts[nxt].x - raw_pts[k].x
                    dy = raw_pts[nxt].y - raw_pts[k].y
                    d = math.hypot(dx, dy)
                    acc_x += dx
                    acc_y += dy
                    dist_sum += d
                    k = nxt
                    if dist_sum >= 2.2:
                        break
                mag = math.hypot(acc_x, acc_y)
                return Vec2(acc_x / mag, acc_y / mag) if mag > 1e-6 else Vec2(1.0, 0.0)

            corners: list[int] = []
            for idx in range(n):
                t_in = _tangent_at(idx, -1)   # points backwards from corner
                t_out = _tangent_at(idx, 1)   # points forwards from corner
                # Smooth continuation => t_in and t_out point in opposite directions (dot ≈ -1.0)
                dot = t_in.x * t_out.x + t_in.y * t_out.y
                if dot > -0.82:  # angle deviation > ~35°
                    corners.append(idx)

            if not corners:
                corners = [0, n // 2]

            # Build VectorPoints from fitted runs between consecutive corners
            vpts: list[VectorPoint] = []
            num_c = len(corners)
            for ci in range(num_c):
                c_start = corners[ci]
                c_end = corners[(ci + 1) % num_c]
                run: list[Vec2] = []
                k = c_start
                while True:
                    run.append(raw_pts[k])
                    if k == c_end and len(run) > 1:
                        break
                    k = (k + 1) % n

                d_start = Vec2(run[1].x - run[0].x, run[1].y - run[0].y)
                m1 = math.hypot(d_start.x, d_start.y)
                t_hat1 = Vec2(d_start.x / m1, d_start.y / m1) if m1 > 1e-6 else Vec2(1.0, 0.0)

                d_end = Vec2(run[-2].x - run[-1].x, run[-2].y - run[-1].y)
                m2 = math.hypot(d_end.x, d_end.y)
                t_hat2 = Vec2(d_end.x / m2, d_end.y / m2) if m2 > 1e-6 else Vec2(-1.0, 0.0)

                beziers = cls._fit_bezier_run(run, t_hat1, t_hat2, tol=1.6)
                for seg_i, (p0, c1, c2, p3) in enumerate(beziers):
                    is_straight = c1.distance_to(p0) < 0.5 and c2.distance_to(p3) < 0.5
                    if not vpts:
                        vpts.append(VectorPoint(p0, handle_out=None if is_straight else c1))
                    else:
                        vpts[-1].handle_out = None if is_straight else c1
                    if ci == num_c - 1 and seg_i == len(beziers) - 1:
                        vpts[0].handle_in = None if is_straight else c2
                    else:
                        vpts.append(VectorPoint(p3, handle_in=None if is_straight else c2))

            if len(vpts) >= 3:
                result.append(
                    VectorPath(
                        name=name,
                        points=vpts,
                        closed=True,
                        style=copy.deepcopy(style),
                    )
                )
        return result

    @staticmethod
    def _constrain_shape_points(p0: Vec2, p1: Vec2, modifiers: Qt.KeyboardModifier) -> tuple[Vec2, Vec2]:
        dx, dy = p1.x - p0.x, p1.y - p0.y
        if modifiers & Qt.KeyboardModifier.ShiftModifier:
            side = max(abs(dx), abs(dy))
            dx = side if dx >= 0 else -side
            dy = side if dy >= 0 else -side
            p1 = Vec2(p0.x + dx, p0.y + dy)
        if modifiers & Qt.KeyboardModifier.AltModifier:
            p0 = Vec2(p0.x - dx, p0.y - dy)
        return p0, p1

    def _build_draw_shape(
        self,
        p0: Vec2,
        p1: Vec2,
        *,
        kind_override: str | None = None,
        mutate_layer: bool = True,
    ) -> VectorPath | None:
        kind = kind_override if kind_override is not None else getattr(self._state, "draw_shape_kind", "rectangle")
        st = self._current_style()
        x, y = min(p0.x, p1.x), min(p0.y, p1.y)
        w, h = abs(p1.x - p0.x), abs(p1.y - p0.y)
        if kind == "line":
            return make_line_path(p0, p1, st) if p0.distance_to(p1) > 4.0 else None
        if w < 4.0 or h < 4.0:
            return None
        cx, cy = (p0.x + p1.x) / 2.0, (p0.y + p1.y) / 2.0
        rx, ry = w / 2.0, h / 2.0
        if kind == "blur_glass":
            if mutate_layer:
                lyr = self._state.get_selected_layer()
                if isinstance(lyr, VectorLayer):
                    lyr.backdrop_blur = 18.0
                    if lyr.name.startswith("Vector") or lyr.name == "Layer 1":
                        lyr.name = "Blur Glass"
            st = ShapeStyle(fill_enabled=False, stroke_enabled=True, stroke_color="#94A3B8", stroke_width=1.5)
        builders = {
            "rectangle": lambda: make_rectangle_path(x, y, w, h, st),
            "blur_glass": lambda: make_rectangle_path(x, y, w, h, st),
            "ellipse": lambda: make_ellipse_path(cx, cy, rx, ry, st),
            "polygon": lambda: make_polygon_path(cx, cy, rx, ry, sides=int(getattr(self._state, "draw_polygon_sides", 6)), style=st),
            "triangle": lambda: make_triangle_path(x, y, w, h, st),
            "star": lambda: make_star_path(cx, cy, rx, ry, spikes=int(getattr(self._state, "draw_star_points", 5)), inner_ratio=float(getattr(self._state, "draw_star_inner_ratio", 0.45)), style=st),
            "arrow": lambda: make_arrow_path(x, y, w, h, st),
        }
        return builders[kind]() if kind in builders else make_named_shape_path(kind, x, y, w, h, st)

    def _erase_vector_near(self, stage_pt: Vec2) -> None:
        layer = self._state.get_selected_layer()
        if not isinstance(layer, VectorLayer):
            return
        inv, ok = self._get_layer_world_qtransform(layer, float(self._state.current_frame)).inverted()
        if not ok:
            return
        loc = inv.map(QPointF(stage_pt.x, stage_pt.y))
        lp = Vec2(loc.x(), loc.y())
        rad = max(12.0, self._state.brush_size * 1.8)
        changed = False
        new_paths: list[VectorPath] = []
        for vp in layer.paths:
            kept = [pt for pt in vp.points if pt.pos.distance_to(lp) > rad]
            if len(kept) != len(vp.points):
                changed = True
            if len(kept) >= 2:
                vp.points = kept
                new_paths.append(vp)
        if changed:
            layer.paths = new_paths
            self._scene_rev += 1
            self._state.scene_dirty.emit()
            self.update()

    def _reduce_points_near(self, stage_pt: Vec2) -> None:
        layer = self._state.get_selected_layer()
        if not isinstance(layer, VectorLayer):
            return
        inv, ok = self._get_layer_world_qtransform(layer, float(self._state.current_frame)).inverted()
        if not ok:
            return
        loc = inv.map(QPointF(stage_pt.x, stage_pt.y))
        lp = Vec2(loc.x(), loc.y())
        tol = max(3.5, self._state.brush_size * 0.65)
        changed = False
        for vp in layer.paths:
            if len(vp.points) > 3 and any(pt.pos.distance_to(lp) <= 26.0 for pt in vp.points):
                reduced = simplify_points_rdp(vp.points, tol)
                if len(reduced) < len(vp.points):
                    vp.points = reduced
                    changed = True
        if changed:
            self._scene_rev += 1
            self._state.scene_dirty.emit()
            self.update()


class BrushShapeTool(BaseViewportTool):
    """Handles Brush, Blob Brush, Scatter Brush, Eraser, Point Reduction, Shape primitives, Shape Builder, and Text."""

    handled_tools = (
        ToolType.BRUSH,
        ToolType.BLOB_BRUSH,
        ToolType.SCATTER_BRUSH,
        ToolType.ERASER,
        ToolType.POINT_REDUCTION,
        ToolType.RECTANGLE,
        ToolType.ELLIPSE,
        ToolType.DRAW_SHAPE,
        ToolType.SHAPE_BUILDER,
        ToolType.TEXT,
    )

    def on_hover(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.SHAPE_BUILDER:
            lyr_sb = vp._get_editable_vector_layer()
            hov_i = None
            if isinstance(lyr_sb, VectorLayer) and lyr_sb.paths:
                f_sb = float(self.state.current_frame)
                inv_sb, ok_sb = vp._get_layer_world_qtransform(lyr_sb, f_sb).inverted()
                if ok_sb:
                    loc_sb = inv_sb.map(QPointF(stage_pt.x, stage_pt.y))
                    for pi in range(len(lyr_sb.paths) - 1, -1, -1):
                        if vp._build_animated_local_qpath(lyr_sb, lyr_sb.paths[pi], f_sb).contains(loc_sb):
                            hov_i = pi
                            break
            if hov_i != vp._sb_hover_idx:
                vp._sb_hover_idx = hov_i
                vp._sb_subtract_mode = bool(event.modifiers() & Qt.KeyboardModifier.AltModifier)
                vp.update()
            return True
        if tool in (ToolType.BRUSH, ToolType.BLOB_BRUSH, ToolType.ERASER, ToolType.POINT_REDUCTION):
            vp._apply_tool_cursor()
            vp.update()
            return True
        return False

    def on_press(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        frame = float(self.state.current_frame)
        if tool == ToolType.TEXT:
            vp._set_dragging(False)
            sel_lyr = self.state.get_selected_layer()
            if isinstance(sel_lyr, TextLayer) and sel_lyr.visible and not sel_lyr.locked:
                srect = vp._compute_layer_bounds(sel_lyr, frame)
                if srect is not None and srect.adjusted(-10, -10, 10, 10).contains(QPointF(stage_pt.x, stage_pt.y)):
                    vp._begin_inline_text_edit(sel_lyr)
                    return True
            hit_t = vp._pick_layer_at(stage_pt)
            if isinstance(hit_t, TextLayer) and not hit_t.locked:
                vp._begin_inline_text_edit(hit_t)
                return True
            from src.ui.components.insert_text_dialog import InsertTextDialog
            InsertTextDialog(self.state, pos=stage_pt, parent=vp).exec()
            vp.update()
            return True

        if tool in (ToolType.BRUSH, ToolType.BLOB_BRUSH, ToolType.SCATTER_BRUSH, ToolType.ERASER, ToolType.POINT_REDUCTION):
            vp._prev_stage_pt = stage_pt
            p0 = vp._last_tablet_pressure if vp._last_tablet_pressure is not None else 0.65
            vp._brush_temp_mode = None
            if tool == ToolType.BRUSH and (event.modifiers() & Qt.KeyboardModifier.ControlModifier):
                vp._brush_temp_mode = "erase"
                vp._brush_points = []
                vp._brush_pressures = []
                vp._erase_vector_near(stage_pt)
            elif tool == ToolType.BLOB_BRUSH and (event.modifiers() & Qt.KeyboardModifier.ControlModifier):
                vp._brush_temp_mode = "blob_erase"
                vp._brush_points = [stage_pt]
                vp._brush_pressures = [p0]
                vp._brush_raw_pt = stage_pt
            elif tool in (ToolType.BRUSH, ToolType.BLOB_BRUSH) and (event.modifiers() & Qt.KeyboardModifier.AltModifier):
                vp._brush_temp_mode = "resize"
                vp._brush_resize_start = float(self.state.brush_size)
                vp._brush_points = []
                vp._brush_pressures = []
            else:
                vp._brush_points = [stage_pt]
                vp._brush_pressures = [p0]
                vp._brush_raw_pt = stage_pt
            if tool == ToolType.POINT_REDUCTION:
                vp._reduce_points_near(stage_pt)
            return True

        if tool == ToolType.SHAPE_BUILDER:
            layer = vp._get_editable_vector_layer() or vp._pick_layer_at(stage_pt)
            if isinstance(layer, VectorLayer):
                self.state.select_layer(layer.id)
                vp._sb_layer_id = layer.id
                vp._sb_subtract_mode = bool(event.modifiers() & Qt.KeyboardModifier.AltModifier)
                inv, ok_inv = vp._get_layer_world_qtransform(layer, frame).inverted()
                hit_idx = None
                if ok_inv:
                    loc = inv.map(QPointF(stage_pt.x, stage_pt.y))
                    for pi in range(len(layer.paths) - 1, -1, -1):
                        if vp._build_animated_local_qpath(layer, layer.paths[pi], frame).contains(loc):
                            hit_idx = pi
                            break
                vp._sb_path_indices = [hit_idx] if hit_idx is not None else []
            vp.update()
            return True

        return False

    def on_move(self, event: QMouseEvent, stage_pt: Vec2, delta_stage: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool in (ToolType.RECTANGLE, ToolType.ELLIPSE, ToolType.DRAW_SHAPE):
            p0_s, p1_s = vp._snap_draw_shape_points(
                vp._drag_start_stage, stage_pt, event.modifiers(), update_guides=True
            )
            vp._hud_text = f"{int(round(abs(p1_s.x - p0_s.x)))} × {int(round(abs(p1_s.y - p0_s.y)))} px"
            vp.update()
            return True

        if tool in (ToolType.BRUSH, ToolType.BLOB_BRUSH, ToolType.SCATTER_BRUSH, ToolType.ERASER):
            if tool in (ToolType.BRUSH, ToolType.BLOB_BRUSH) and getattr(vp, "_brush_temp_mode", None) == "erase":
                vp._erase_vector_near(stage_pt)
                return True
            if tool in (ToolType.BRUSH, ToolType.BLOB_BRUSH) and getattr(vp, "_brush_temp_mode", None) == "resize":
                dx_scr = event.position().x() - vp._drag_start_screen.x()
                base_w = float(getattr(vp, "_brush_resize_start", self.state.brush_size))
                self.state.brush_size = max(1.0, min(300.0, round(base_w + dx_scr * 0.35, 1)))
                vp.update()
                return True
            vp._brush_raw_pt = stage_pt
            p_val = vp._last_tablet_pressure if vp._last_tablet_pressure is not None else 0.72
            if tool in (ToolType.BRUSH, ToolType.BLOB_BRUSH) and (event.modifiers() & Qt.KeyboardModifier.ShiftModifier) and vp._brush_points:
                anchor = vp._brush_points[0]
                dx_s, dy_s = stage_pt.x - anchor.x, stage_pt.y - anchor.y
                dist_s = math.hypot(dx_s, dy_s)
                end_pt = stage_pt
                if dist_s > 4.0:
                    ang = math.atan2(dy_s, dx_s)
                    snap_ang = round(ang / (math.pi / 4.0)) * (math.pi / 4.0)
                    if abs(ang - snap_ang) <= math.radians(10.0):
                        end_pt = Vec2(anchor.x + math.cos(snap_ang) * dist_s, anchor.y + math.sin(snap_ang) * dist_s)
                vp._brush_points = [anchor, end_pt]
                vp._brush_pressures = [vp._brush_pressures[0] if vp._brush_pressures else p_val, p_val]
                vp.update()
                return True
            if vp._brush_points:
                if vp._brush_points[-1].distance_to(stage_pt) > 2.2:
                    vp._brush_points.append(stage_pt)
                    vp._brush_pressures.append(p_val)
                    smooth_pct = max(0.0, min(100.0, float(getattr(self.state, "brush_smoothing", 40.0))))
                    if (
                        tool in (ToolType.BRUSH, ToolType.BLOB_BRUSH)
                        and smooth_pct > 1.0
                        and getattr(vp, "_brush_temp_mode", None) != "blob_erase"
                        and len(vp._brush_points) > 2
                    ):
                        s01 = smooth_pct / 100.0
                        sv = s01 * 0.6
                        anti_sv = 1.0 - sv
                        win = max(2, int(round(2.0 + s01 * 8.0)))
                        n_bp = len(vp._brush_points)
                        for w_i in range(win):
                            j = n_bp - 2 - w_i
                            if j > 0:
                                cur_p = vp._brush_points[j]
                                prev_p = vp._brush_points[j - 1]
                                vp._brush_points[j] = Vec2(
                                    cur_p.x * anti_sv + prev_p.x * sv,
                                    cur_p.y * anti_sv + prev_p.y * sv,
                                )
            else:
                vp._brush_points.append(stage_pt)
                vp._brush_pressures.append(p_val)
            vp.update()
            return True

        if tool == ToolType.POINT_REDUCTION:
            vp._reduce_points_near(stage_pt)
            return True

        if tool == ToolType.SHAPE_BUILDER and vp._sb_layer_id:
            lyr_sb = self.state.doc.find_layer(vp._sb_layer_id)
            if isinstance(lyr_sb, VectorLayer) and lyr_sb.paths:
                f_sb = float(self.state.current_frame)
                inv_sb, ok_sb = vp._get_layer_world_qtransform(lyr_sb, f_sb).inverted()
                if ok_sb:
                    loc_sb = inv_sb.map(QPointF(stage_pt.x, stage_pt.y))
                    for pi in range(len(lyr_sb.paths) - 1, -1, -1):
                        if vp._build_animated_local_qpath(lyr_sb, lyr_sb.paths[pi], f_sb).contains(loc_sb):
                            if pi not in vp._sb_path_indices:
                                vp._sb_path_indices.append(pi)
                            break
            vp._sb_subtract_mode = bool(event.modifiers() & Qt.KeyboardModifier.AltModifier)
            vp.update()
            return True

        return False

    def on_release(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool in (ToolType.RECTANGLE, ToolType.ELLIPSE, ToolType.DRAW_SHAPE) and (event.position() - vp._drag_start_screen).manhattanLength() < 5.0:
            deep = vp._pick_deepest_vector_at(stage_pt)
            if deep is not None:
                v_layer, p_idx = deep
                self.state.selected_path_idx = p_idx
                self.state.selected_path_indices = [p_idx]
                self.state._shape_tree_picked = (v_layer.id, p_idx)
                self.state.select_layer(v_layer.id)
                self.state.set_tool(ToolType.TRANSFORM_POINTS)
        elif tool == ToolType.RECTANGLE:
            p0, p1 = vp._snap_draw_shape_points(vp._drag_start_stage, stage_pt, event.modifiers(), update_guides=False)
            w, h = abs(p1.x - p0.x), abs(p1.y - p0.y)
            if w > 4 and h > 4:
                shape = make_rectangle_path(min(p0.x, p1.x), min(p0.y, p1.y), w, h, vp._current_style())
                self.state.add_shape(vp._transform_path_stage_to_target_local(shape))
        elif tool == ToolType.ELLIPSE:
            p0, p1 = vp._snap_draw_shape_points(vp._drag_start_stage, stage_pt, event.modifiers(), update_guides=False)
            cx, cy = (p0.x + p1.x) / 2.0, (p0.y + p1.y) / 2.0
            rx, ry = abs(p1.x - p0.x) / 2.0, abs(p1.y - p0.y) / 2.0
            if rx > 3 and ry > 3:
                shape = make_ellipse_path(cx, cy, rx, ry, vp._current_style())
                self.state.add_shape(vp._transform_path_stage_to_target_local(shape))
        elif tool == ToolType.DRAW_SHAPE:
            p0, p1 = vp._snap_draw_shape_points(vp._drag_start_stage, stage_pt, event.modifiers(), update_guides=False)
            shape = vp._build_draw_shape(p0, p1)
            if shape is not None:
                self.state.add_shape(vp._transform_path_stage_to_target_local(shape))
        elif tool == ToolType.BLOB_BRUSH and len(vp._brush_points) >= 1 and getattr(vp, "_brush_temp_mode", None) == "blob_erase":
            self._finish_blob_erase()
        elif tool == ToolType.BLOB_BRUSH and len(vp._brush_points) >= 1 and not getattr(vp, "_brush_temp_mode", None):
            self._finish_blob_brush()
        elif tool == ToolType.SCATTER_BRUSH and len(vp._brush_points) >= 1:
            self._finish_scatter_brush()
        elif tool == ToolType.BRUSH and len(vp._brush_points) >= 1 and not getattr(vp, "_brush_temp_mode", None):
            self._finish_brush(event)
        elif tool in (ToolType.BRUSH, ToolType.BLOB_BRUSH) and getattr(vp, "_brush_temp_mode", None):
            was_resize = vp._brush_temp_mode == "resize"
            vp._brush_temp_mode = None
            vp._brush_points.clear()
            vp._brush_pressures.clear()
            vp._brush_raw_pt = None
            if was_resize:
                self.state.tool_changed.emit(tool)
        elif tool == ToolType.SHAPE_BUILDER:
            lid = getattr(vp, "_sb_layer_id", None)
            indices = list(getattr(vp, "_sb_path_indices", []))
            is_sub = bool(getattr(vp, "_sb_subtract_mode", False)) or bool(event.modifiers() & Qt.KeyboardModifier.AltModifier)
            vp._sb_layer_id = None
            vp._sb_path_indices = []
            vp._sb_subtract_mode = False
            lyr_sb = self.state.doc.find_layer(lid) if lid else None
            if isinstance(lyr_sb, VectorLayer) and indices:
                from src.ui.components.shape_builder import shape_builder_merge, shape_builder_subtract
                if is_sub:
                    shape_builder_subtract(self.state, lyr_sb, indices[0])
                elif len(indices) >= 2:
                    shape_builder_merge(self.state, lyr_sb, indices)
            vp.update()
        elif tool == ToolType.ERASER and len(vp._brush_points) >= 1:
            self._finish_eraser()
        elif tool == ToolType.POINT_REDUCTION:
            vp._brush_points.clear()
            vp._brush_pressures.clear()
        return False

    def _finish_eraser(self) -> None:
        """Carve closed filled shapes with the eraser stroke and erase open-path points."""
        vp = self._vp
        local_pts = [vp._stage_to_target_vector_local(p) for p in vp._brush_points]
        rad = max(3.5, self.state.brush_size * 0.65)
        if len(local_pts) > 2:
            local_pts = [p.pos for p in simplify_points_rdp([VectorPoint(p) for p in local_pts], max(1.2, rad * 0.08))]
        er_qp = vp._build_blob_stroke_qpath(local_pts, rad)
        vlayer = vp._get_editable_vector_layer()
        if vlayer is not None and vlayer.paths:
            f_cur = float(self.state.current_frame)
            new_paths: list[VectorPath] = []
            changed = False
            for ex_vp in vlayer.paths:
                if ex_vp.closed and ex_vp.style.fill_enabled:
                    ex_qp = vp._build_animated_local_qpath(vlayer, ex_vp, f_cur)
                    if ex_qp.intersects(er_qp):
                        sub = ex_qp.subtracted(er_qp).simplified()
                        changed = True
                        new_paths.extend(vp._qpath_to_vector_paths(sub, ex_vp.name, ex_vp.style))
                        continue
                else:
                    kept = [pt for pt in ex_vp.points if all(pt.pos.distance_to(lp) > rad for lp in local_pts)]
                    if len(kept) != len(ex_vp.points):
                        changed = True
                        if len(kept) >= 2:
                            ex_vp.points = kept
                            new_paths.append(ex_vp)
                        continue
                new_paths.append(ex_vp)
            if changed:
                vlayer.paths = new_paths
                vp._scene_rev += 1
                self.state.scene_dirty.emit()
        vp._brush_points.clear()
        vp._brush_pressures.clear()
        vp._brush_raw_pt = None

    def _finish_blob_erase(self) -> None:
        vp = self._vp
        local_pts = [vp._stage_to_target_vector_local(p) for p in vp._brush_points]
        rad = max(5.0, self.state.brush_size * 0.9)
        er_qp = vp._build_blob_stroke_qpath(local_pts, rad)
        vlayer = vp._get_editable_vector_layer()
        if vlayer is not None and vlayer.paths:
            f_cur = float(self.state.current_frame)
            new_paths: list[VectorPath] = []
            changed = False
            for ex_vp in vlayer.paths:
                if ex_vp.closed and ex_vp.style.fill_enabled:
                    ex_qp = vp._build_animated_local_qpath(vlayer, ex_vp, f_cur)
                    if ex_qp.intersects(er_qp):
                        sub = ex_qp.subtracted(er_qp).simplified()
                        changed = True
                        for poly in sub.toSubpathPolygons():
                            vp_sub = vp._qpolygon_to_vector_path(
                                poly, ex_vp.name, copy.deepcopy(ex_vp.style), min_step=2.5, preserve_corners=True
                            )
                            if vp_sub is not None:
                                new_paths.append(vp_sub)
                        continue
                new_paths.append(ex_vp)
            if changed:
                vlayer.paths = new_paths
                vp._scene_rev += 1
                self.state.scene_dirty.emit()
        vp._brush_temp_mode = None
        vp._brush_points.clear()
        vp._brush_pressures.clear()
        vp._brush_raw_pt = None

    def _finish_blob_brush(self) -> None:
        vp = self._vp
        local_pts = [vp._stage_to_target_vector_local(p) for p in vp._brush_points]
        st_blob = vp._current_style()
        st_blob.fill_enabled = True
        st_blob.stroke_enabled = bool(getattr(self.state, "draw_auto_stroke", False))
        st_blob.opacity = max(0.05, min(1.0, float(getattr(self.state, "brush_opacity", 1.0))))
        rad = max(5.0, self.state.brush_size * 0.9)
        new_blob = None
        if len(local_pts) > 1:
            polys = vp._build_blob_stroke_qpath(local_pts, rad).toSubpathPolygons()
            if polys:
                new_blob = vp._qpolygon_to_vector_path(polys[0], "BlobShape", st_blob, min_step=4.0)
        if new_blob is None:
            new_blob = make_blob_contour(local_pts, rad, st_blob)

        merged_done = False
        vlayer = vp._get_editable_vector_layer()
        if vlayer is not None and vlayer.paths:
            f_cur = float(self.state.current_frame)
            new_qp = vp._build_animated_local_qpath(vlayer, new_blob, f_cur)
            for idx_ex in range(len(vlayer.paths) - 1, -1, -1):
                ex_vp = vlayer.paths[idx_ex]
                if (
                    ex_vp.closed
                    and ex_vp.style.fill_enabled
                    and ex_vp.style.fill_color.lower() == st_blob.fill_color.lower()
                ):
                    ex_qp = vp._build_animated_local_qpath(vlayer, ex_vp, f_cur)
                    if ex_qp.intersects(new_qp):
                        uni = ex_qp.united(new_qp).simplified()
                        polys = uni.toSubpathPolygons()
                        if polys:
                            merged_vp = vp._qpolygon_to_vector_path(polys[0], ex_vp.name, ex_vp.style, min_step=0.0, curvature=0.35)
                            if merged_vp is not None:
                                ex_vp.points = merged_vp.points
                                ex_vp.closed = True
                                vp._scene_rev += 1
                                self.state.scene_dirty.emit()
                                merged_done = True
                                break
        if not merged_done:
            self.state.add_shape(new_blob)
        vp._brush_points.clear()
        vp._brush_pressures.clear()
        vp._brush_raw_pt = None

    def _finish_scatter_brush(self) -> None:
        vp = self._vp
        local_pts = [vp._stage_to_target_vector_local(p) for p in vp._brush_points]
        spacing = max(8.0, float(getattr(self.state, "scatter_spacing", 42.0)))
        ang_jit = float(getattr(self.state, "scatter_angle_jitter", 25.0))
        sc_jit = float(getattr(self.state, "scatter_scale_jitter", 0.35))
        src_mode = str(getattr(self.state, "scatter_source", "clipboard"))

        stamps = [local_pts[0]]
        for pt in local_pts[1:]:
            if stamps[-1].distance_to(pt) >= spacing:
                stamps.append(pt)

        templates: list[VectorPath] = []
        if src_mode == "clipboard" and self.state._copied_shapes:
            templates = list(self.state._copied_shapes)
        if not templates:
            if src_mode == "rice":
                st_stalk = ShapeStyle(fill_color="#65A30D", fill_enabled=True, stroke_color="#365314", stroke_width=1.5, stroke_enabled=True)
                st_grain = ShapeStyle(fill_color="#EAB308", fill_enabled=True, stroke_color="#854D0E", stroke_width=1.2, stroke_enabled=True)
                templates = [
                    VectorPath(name="RiceStalk", points=[VectorPoint(Vec2(-2, 0)), VectorPoint(Vec2(1, -28)), VectorPoint(Vec2(5, -46)), VectorPoint(Vec2(2, 0))], closed=True, style=st_stalk),
                    VectorPath(name="RiceHead", points=[VectorPoint(Vec2(3, -44)), VectorPoint(Vec2(13, -52)), VectorPoint(Vec2(18, -42)), VectorPoint(Vec2(8, -36))], closed=True, style=st_grain),
                ]
            else:
                st_grass = ShapeStyle(fill_color="#22C55E", fill_enabled=True, stroke_color="#14532D", stroke_width=1.5, stroke_enabled=True)
                templates = [
                    VectorPath(name="GrassBladeL", points=[VectorPoint(Vec2(-6, 0)), VectorPoint(Vec2(-14, -28)), VectorPoint(Vec2(-3, -4))], closed=True, style=st_grass),
                    VectorPath(name="GrassBladeC", points=[VectorPoint(Vec2(-2, 0)), VectorPoint(Vec2(2, -38)), VectorPoint(Vec2(4, 0))], closed=True, style=st_grass),
                    VectorPath(name="GrassBladeR", points=[VectorPoint(Vec2(3, 0)), VectorPoint(Vec2(15, -26)), VectorPoint(Vec2(7, 0))], closed=True, style=st_grass),
                ]

        all_pts = [pt.pos for sh in templates for pt in sh.points]
        cx = sum(p.x for p in all_pts) / max(1, len(all_pts))
        cy = sum(p.y for p in all_pts) / max(1, len(all_pts))
        center = Vec2(cx, cy)

        for sp_pt in stamps:
            ang = random.uniform(-ang_jit, ang_jit)
            sc = max(0.2, 1.0 + random.uniform(-sc_jit, sc_jit))
            for tpl in templates:
                sh = copy.deepcopy(tpl)
                sh.id = VectorPath().id
                for pt in sh.points:
                    pt.pos = sp_pt + ((pt.pos - center) * sc).rotated_deg(ang)
                    if pt.handle_in is not None:
                        pt.handle_in = sp_pt + ((pt.handle_in - center) * sc).rotated_deg(ang)
                    if pt.handle_out is not None:
                        pt.handle_out = sp_pt + ((pt.handle_out - center) * sc).rotated_deg(ang)
                self.state.add_shape(sh)
        vp._brush_points.clear()
        vp._brush_pressures.clear()

    def _finish_brush(self, event: QMouseEvent) -> None:
        vp = self._vp
        raw_stage = list(vp._brush_points)
        raw_press = list(vp._brush_pressures)
        if vp._brush_raw_pt is not None and raw_stage[-1].distance_to(vp._brush_raw_pt) > 2.5 and not (event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
            raw_stage.append(vp._brush_raw_pt)
            raw_press.append(raw_press[-1] if raw_press else 0.7)
        local_raw = [vp._stage_to_target_vector_local(p) for p in raw_stage]
        if len(local_raw) == 1:
            local_raw.append(local_raw[0] + Vec2(0.5, 0.0))
            if raw_press:
                raw_press.append(raw_press[-1])
        smooth_pct = max(0.0, min(100.0, float(getattr(self.state, "brush_smoothing", 40.0))))
        kept_idx = list(range(len(local_raw)))
        if smooth_pct > 0.0 and len(local_raw) > 3 and not (event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
            eps = 0.15 + (smooth_pct / 100.0) * 2.2

            def _rdp_idx(seq_i: list[int]) -> list[int]:
                if len(seq_i) < 3:
                    return seq_i
                a, b = local_raw[seq_i[0]], local_raw[seq_i[-1]]
                ab = b - a
                ab_len = ab.length()
                best_k, best_d = 0, -1.0
                for k in range(1, len(seq_i) - 1):
                    p = local_raw[seq_i[k]]
                    d = p.distance_to(a) if ab_len < 1e-6 else abs(ab.x * (a.y - p.y) - (a.x - p.x) * ab.y) / ab_len
                    if d > best_d:
                        best_d, best_k = d, k
                if best_d > eps:
                    left = _rdp_idx(seq_i[: best_k + 1])
                    right = _rdp_idx(seq_i[best_k:])
                    return left[:-1] + right
                return [seq_i[0], seq_i[-1]]

            kept_idx = _rdp_idx(kept_idx)

        auto_weld = bool(getattr(self.state, "brush_auto_weld", True))
        auto_fill = bool(getattr(self.state, "draw_auto_fill", False))
        auto_stroke = bool(getattr(self.state, "draw_auto_stroke", True))
        use_taper = bool(getattr(self.state, "brush_taper", True))
        b_opacity = max(0.05, min(1.0, float(getattr(self.state, "brush_opacity", 1.0))))
        has_real_pressure = vp._last_tablet_pressure is not None

        if (use_taper or has_real_pressure) and len(kept_idx) == 2 and local_raw[kept_idx[0]].distance_to(local_raw[kept_idx[1]]) > 24.0:
            p_start = local_raw[kept_idx[0]]
            p_end = local_raw[kept_idx[1]]
            pr_s = raw_press[kept_idx[0]] if raw_press else 0.72
            pr_e = raw_press[kept_idx[-1]] if raw_press else 0.72
            src_seq = [
                (0.0, p_start, pr_s),
                (0.18, p_start.lerp(p_end, 0.18), pr_s * 0.65 + pr_e * 0.35),
                (0.50, p_start.lerp(p_end, 0.50), (pr_s + pr_e) * 0.5),
                (0.82, p_start.lerp(p_end, 0.82), pr_s * 0.35 + pr_e * 0.65),
                (1.0, p_end, pr_e),
            ]
        else:
            n_kept = len(kept_idx)
            src_seq = [
                (
                    out_i / max(1, n_kept - 1),
                    local_raw[src_i],
                    raw_press[min(src_i, len(raw_press) - 1)] if raw_press else 0.72,
                )
                for out_i, src_i in enumerate(kept_idx)
            ]

        pts: list[VectorPoint] = []
        for u, p_loc, pr in src_seq:
            w_mult = max(0.25, min(1.45, 0.35 + pr * 0.92)) if has_real_pressure else 1.0
            if use_taper and len(src_seq) >= 3:
                taper_zone = 0.18
                if u < taper_zone:
                    w_mult *= 0.22 + 0.78 * math.sin((u / taper_zone) * math.pi * 0.5)
                elif u > (1.0 - taper_zone):
                    w_mult *= 0.22 + 0.78 * math.sin(((1.0 - u) / taper_zone) * math.pi * 0.5)
            pt_op = max(0.15, min(1.0, (0.45 + pr * 0.6) if (has_real_pressure and getattr(self.state, "brush_opacity_mode", "pressure") == "pressure") else 1.0))
            pts.append(VectorPoint(p_loc, width=w_mult, opacity=pt_op))

        is_closed = auto_weld and len(pts) >= 3 and pts[0].pos.distance_to(pts[-1].pos) <= max(18.0, self.state.brush_size * 2.2)
        if is_closed and pts[0].pos.distance_to(pts[-1].pos) <= 6.0 and len(pts) > 3:
            pts.pop()
        if auto_weld and not is_closed and len(pts) >= 2:
            vlayer_w = vp._get_editable_vector_layer()
            if vlayer_w is not None and vlayer_w.paths:
                snap_r = max(14.0, self.state.brush_size * 1.8)
                for end_idx in (0, -1):
                    best_d = snap_r
                    best_p = None
                    for ex_vp in vlayer_w.paths:
                        if not ex_vp.closed and len(ex_vp.points) >= 2:
                            for ep in (ex_vp.points[0].pos, ex_vp.points[-1].pos):
                                d = pts[end_idx].pos.distance_to(ep)
                                if d < best_d:
                                    best_d = d
                                    best_p = ep
                    if best_p is not None:
                        pts[end_idx].pos = Vec2(best_p.x, best_p.y)
        st = vp._current_style()
        st.fill_enabled = auto_fill
        st.stroke_enabled = auto_stroke
        st.stroke_width = self.state.brush_size
        st.opacity = b_opacity
        vp_new = VectorPath(name="BrushStroke", points=pts, closed=is_closed, style=st)
        if smooth_pct > 0.0 and len(vp_new.points) >= 3:
            for pi in range(len(vp_new.points)):
                if is_closed or (0 < pi < len(vp_new.points) - 1):
                    set_point_curvature(vp_new, pi, 0.5)
        for sym_p in self.state.apply_symmetry_paths(vp_new):
            self.state.add_shape(sym_p)
        vp._brush_points.clear()
        vp._brush_pressures.clear()
        vp._brush_raw_pt = None

    def draw_preview(self, painter: QPainter, tool: ToolType) -> None:
        vp = self._vp
        if vp._dragging and tool in (ToolType.RECTANGLE, ToolType.ELLIPSE, ToolType.DRAW_SHAPE):
            p0, p1 = vp._snap_draw_shape_points(
                vp._drag_start_stage, vp._drag_curr_stage, QApplication.keyboardModifiers(), update_guides=False
            )
            rect = QRectF(min(p0.x, p1.x), min(p0.y, p1.y), abs(p1.x - p0.x), abs(p1.y - p0.y))
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            kind = "ellipse" if tool == ToolType.ELLIPSE else (
                getattr(self.state, "draw_shape_kind", "rectangle") if tool == ToolType.DRAW_SHAPE else "rectangle"
            )
            vp_prev = vp._build_draw_shape(p0, p1, kind_override=kind, mutate_layer=False)
            if vp_prev is not None and vp_prev.points:
                qp = QPainterPath()
                pts_p = vp_prev.points
                n_p = len(pts_p)
                qp.moveTo(QPointF(pts_p[0].pos.x, pts_p[0].pos.y))
                for i in range(1, n_p):
                    prev_pt, cur_pt = pts_p[i - 1], pts_p[i]
                    c1 = prev_pt.handle_out if prev_pt.handle_out is not None else prev_pt.pos
                    c2 = cur_pt.handle_in if cur_pt.handle_in is not None else cur_pt.pos
                    qp.cubicTo(QPointF(c1.x, c1.y), QPointF(c2.x, c2.y), QPointF(cur_pt.pos.x, cur_pt.pos.y))
                if vp_prev.closed and n_p > 1:
                    prev_pt, cur_pt = pts_p[-1], pts_p[0]
                    c1 = prev_pt.handle_out if prev_pt.handle_out is not None else prev_pt.pos
                    c2 = cur_pt.handle_in if cur_pt.handle_in is not None else cur_pt.pos
                    qp.cubicTo(QPointF(c1.x, c1.y), QPointF(c2.x, c2.y), QPointF(cur_pt.pos.x, cur_pt.pos.y))
                    qp.closeSubpath()
                st_p = vp_prev.style
                if kind == "blur_glass":
                    painter.setBrush(QBrush(QColor(148, 163, 184, 72)))
                    painter.setPen(QPen(QColor("#94A3B8"), 1.5 / max(0.1, vp._view_zoom), Qt.PenStyle.DashLine))
                    painter.drawPath(qp)
                elif st_p.fill_enabled or st_p.stroke_enabled:
                    if st_p.fill_enabled and vp_prev.closed:
                        fc = QColor(st_p.fill_color)
                        fc.setAlpha(int(round(max(0.0, min(1.0, float(st_p.opacity))) * 255)))
                        painter.setBrush(QBrush(fc))
                    else:
                        painter.setBrush(Qt.BrushStyle.NoBrush)
                    if st_p.stroke_enabled and st_p.stroke_width > 0.0:
                        sc = QColor(st_p.stroke_color)
                        sc.setAlpha(int(round(max(0.0, min(1.0, float(st_p.opacity))) * 255)))
                        painter.setPen(QPen(sc, float(st_p.stroke_width), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                    else:
                        painter.setPen(Qt.PenStyle.NoPen)
                    painter.drawPath(qp)
                else:
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.setPen(QPen(QColor("#38BDF8"), 1.5 / max(0.1, vp._view_zoom), Qt.PenStyle.DashLine))
                    painter.drawPath(qp)
            else:
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(QColor("#38BDF8"), 1.5 / max(0.1, vp._view_zoom), Qt.PenStyle.DashLine))
                if kind == "line":
                    painter.drawLine(QPointF(p0.x, p0.y), QPointF(p1.x, p1.y))
                else:
                    painter.drawRect(rect)
            painter.restore()
        elif vp._dragging and tool in (ToolType.BRUSH, ToolType.BLOB_BRUSH, ToolType.SCATTER_BRUSH, ToolType.ERASER) and len(vp._brush_points) >= 2:
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            is_blob_t = tool == ToolType.BLOB_BRUSH
            is_blob_er = (tool == ToolType.ERASER) or (is_blob_t and getattr(vp, "_brush_temp_mode", None) == "blob_erase")
            b_op = 0.45 if is_blob_er else max(0.05, min(1.0, float(getattr(self.state, "brush_opacity", 1.0))))
            b_preset = str(getattr(self.state, "brush_preset", "ink") or "ink")
            pts = vp._brush_points
            sym_mode = getattr(self.state, "symmetry_mode", "off")
            def _draw_smooth_pts(pt_list: list[Vec2]) -> None:
                qp = QPainterPath()
                qp.moveTo(pt_list[0].x, pt_list[0].y)
                if len(pt_list) == 2:
                    qp.lineTo(pt_list[1].x, pt_list[1].y)
                else:
                    for i in range(1, len(pt_list) - 1):
                        mid_x = (pt_list[i].x + pt_list[i + 1].x) * 0.5
                        mid_y = (pt_list[i].y + pt_list[i + 1].y) * 0.5
                        qp.quadTo(pt_list[i].x, pt_list[i].y, mid_x, mid_y)
                    qp.lineTo(pt_list[-1].x, pt_list[-1].y)
                painter.drawPath(qp)

            if tool == ToolType.BRUSH and not is_blob_er and b_preset not in ("", "none", "solid") and len(pts) <= 90:
                from src.engine.renderer import _draw_variable_brush_stroke
                pressures = getattr(vp, "_brush_pressures", [])
                use_p = bool(getattr(self.state, "brush_use_pressure", True))
                live_pts = []
                for idx_p, pt_p in enumerate(pts):
                    pr = pressures[idx_p] if (use_p and idx_p < len(pressures)) else 1.0
                    live_pts.append(VectorPoint(pt_p, width=max(0.2, min(1.8, float(pr) * 1.15))))
                st_live = ShapeStyle(
                    fill_enabled=False,
                    stroke_enabled=True,
                    stroke_color=self.state.active_stroke_color,
                    stroke_width=max(1.5, float(self.state.brush_size)),
                    opacity=b_op,
                    brush_preset=b_preset,
                )
                vp_live = VectorPath(points=live_pts, closed=False, style=st_live)
                _draw_variable_brush_stroke(painter, vp_live, None, None, None, 0.0)
                if sym_mode != "off":
                    pcol = QColor(self.state.active_stroke_color)
                    pcol.setAlphaF(b_op)
                    painter.setPen(QPen(pcol, max(2.0, self.state.brush_size), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    for sym_vp in self.state.apply_symmetry_paths(vp_live)[1:]:
                        _draw_smooth_pts([sp.pos for sp in sym_vp.points])
            else:
                pcol = QColor("#EF4444" if is_blob_er else (self.state.active_fill_color if is_blob_t else self.state.active_stroke_color))
                pcol.setAlphaF(b_op)
                if tool == ToolType.ERASER:
                    pen_w = max(3.5, self.state.brush_size * 0.65) * 2.0
                elif is_blob_t:
                    pen_w = max(10.0, self.state.brush_size * 1.8)
                else:
                    pen_w = max(2.0, self.state.brush_size)
                painter.setPen(QPen(pcol, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                _draw_smooth_pts(pts)
                if not is_blob_er and sym_mode != "off":
                    sym_src = VectorPath(points=[VectorPoint(p) for p in pts], closed=False, style=ShapeStyle())
                    for sym_vp in self.state.apply_symmetry_paths(sym_src)[1:]:
                        _draw_smooth_pts([sp.pos for sp in sym_vp.points])
            raw_pt = getattr(vp, "_brush_raw_pt", None)
            if raw_pt is not None and pts[-1].distance_to(raw_pt) > 4.0:
                t_pen = QPen(QColor("#38BDF8"), 1.1, Qt.PenStyle.DashLine)
                t_pen.setCosmetic(True)
                painter.setPen(t_pen)
                painter.drawLine(QPointF(pts[-1].x, pts[-1].y), QPointF(raw_pt.x, raw_pt.y))
            painter.restore()

        if vp._hover_stage_pt is not None and tool in (
            ToolType.BRUSH,
            ToolType.BLOB_BRUSH,
            ToolType.ERASER,
            ToolType.POINT_REDUCTION,
        ):
            temp_mode = getattr(vp, "_brush_temp_mode", None)
            is_brush_like = tool in (ToolType.BRUSH, ToolType.BLOB_BRUSH)
            is_resize = vp._dragging and is_brush_like and temp_mode == "resize"
            is_erase = (tool == ToolType.ERASER) or (is_brush_like and temp_mode in ("erase", "blob_erase"))
            if is_erase:
                rad = max(3.5, self.state.brush_size * 0.65)
            elif tool == ToolType.BLOB_BRUSH:
                rad = max(5.0, self.state.brush_size * 0.9)
            elif tool == ToolType.POINT_REDUCTION:
                rad = max(12.0, self.state.brush_size * 1.8)
            else:
                rad = max(1.5, self.state.brush_size * 0.5)
            hp = vp._drag_start_stage if is_resize else vp._hover_stage_pt
            painter.save()
            outer_pen = QPen(QColor("#0F172A"), 1.6)
            outer_pen.setCosmetic(True)
            painter.setPen(outer_pen)
            if is_resize:
                preview_fill = QColor(self.state.active_fill_color if tool == ToolType.BLOB_BRUSH else self.state.active_stroke_color)
                preview_fill.setAlpha(95)
                painter.setBrush(preview_fill)
            else:
                painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(hp.x, hp.y), rad, rad)
            inner_col = "#EF4444" if is_erase else "#38BDF8"
            inner_pen = QPen(QColor(inner_col), 1.1, Qt.PenStyle.DashLine if is_erase else Qt.PenStyle.SolidLine)
            inner_pen.setCosmetic(True)
            painter.setPen(inner_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(hp.x, hp.y), rad, rad)
            if tool in (ToolType.BRUSH, ToolType.BLOB_BRUSH, ToolType.ERASER):
                inv_z_c = 1.0 / max(0.1, vp._view_zoom)
                ch = 4.0 * inv_z_c
                painter.drawLine(QPointF(hp.x - ch, hp.y), QPointF(hp.x + ch, hp.y))
                if not is_erase:
                    painter.drawLine(QPointF(hp.x, hp.y - ch), QPointF(hp.x, hp.y + ch))
            if is_resize:
                inv_z_c = 1.0 / max(0.1, vp._view_zoom)
                painter.translate(hp.x + rad + 12.0 * inv_z_c, hp.y - 12.0 * inv_z_c)
                painter.scale(inv_z_c, inv_z_c)
                painter.setPen(QPen(QColor("#38BDF8"), 1.0))
                painter.setBrush(QColor(15, 23, 42, 220))
                painter.drawRect(QRectF(0.0, 0.0, 96.0, 24.0))
                painter.setPen(QColor("#F8FAFC"))
                painter.drawText(QRectF(0.0, 0.0, 96.0, 24.0), Qt.AlignmentFlag.AlignCenter, f"Size: {self.state.brush_size:.0f} px")
            painter.restore()
