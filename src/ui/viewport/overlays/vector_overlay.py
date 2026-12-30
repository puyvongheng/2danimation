"""Vector point, handle, selection frame, shape-checker, live-corner, image, and bind overlays."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QTransform
from PySide6.QtWidgets import QApplication

from src.core.interpolation.evaluator import evaluate_camera, evaluate_layer_transform
from src.core.math.vec2 import Vec2
from src.core.model.layers import BoneLayer, ImageLayer, VectorLayer
from src.core.model.types import ToolType
from src.ui.components.transform_box import MohoTransformBox

if TYPE_CHECKING:
    from src.ui.viewport.widget import ViewportWidget


class VectorOverlay:
    """Renders interactive vector points, Bezier handles, selection frames, shape badges, corners, and image masks."""

    def __init__(self, viewport: ViewportWidget) -> None:
        self._vp = viewport

    def draw_bound_overlay(self, painter: QPainter) -> None:
        """When Bind Points (I) + Show Bound is active, highlight all bound objects and points on canvas."""
        vp = self._vp
        if vp._state.active_tool != ToolType.BIND_POINTS or not vp._show_bound_overlay:
            return
        bl = vp._find_active_bone_layer()
        if not isinstance(bl, BoneLayer):
            return
        frame = float(vp._state.current_frame)
        sel_bid = vp._state.selected_bone_id
        editable_vl = vp._get_editable_vector_layer()
        inv_zoom = 1.0 / max(0.1, vp._view_zoom)
        r = 3.2 * inv_zoom
        bone_names = {b.id: b.name for b in bl.bones}

        def _walk(layers):
            for lyr in layers:
                yield lyr
                ch = getattr(lyr, "children", None)
                if ch:
                    yield from _walk(ch)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        for lyr in _walk(vp._state.doc.layers):
            if isinstance(lyr, BoneLayer) or not lyr.visible:
                continue
            if lyr.bound_bone_id:
                is_active_bone = (sel_bid is None) or (lyr.bound_bone_id == sel_bid)
                rect = vp._compute_layer_bounds(lyr, frame)
                if rect is not None:
                    col = QColor("#FACC15") if is_active_bone else QColor("#4ADE80")
                    pen = QPen(col, 1.8 if is_active_bone else 1.2, Qt.PenStyle.DashLine)
                    pen.setCosmetic(True)
                    painter.setPen(pen)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawRect(rect)
                    bname = bone_names.get(lyr.bound_bone_id, lyr.bound_bone_id)
                    painter.setPen(col)
                    painter.drawText(rect.topLeft() + QPointF(4 * inv_zoom, -4 * inv_zoom), f"{lyr.name} -> {bname}")

            if isinstance(lyr, VectorLayer) and lyr is not editable_vl:
                qtf = vp._get_layer_world_qtransform(lyr, frame)
                for _p_idx, vpath in enumerate(lyr.paths):
                    for pt_idx, pt in enumerate(vpath.points):
                        if not pt.bone_weights:
                            continue
                        is_sel_bone_pt = bool(sel_bid and pt.bone_weights.get(sel_bid, 0.0) > 0.0)
                        col = QColor("#FACC15") if is_sel_bone_pt else QColor("#4ADE80")
                        wp = qtf.map(vp._vector_point_local_pos(lyr, vpath, pt_idx, frame))
                        pt_pen = QPen(QColor("#0F172A"), 0.8)
                        pt_pen.setCosmetic(True)
                        painter.setPen(pt_pen)
                        painter.setBrush(col)
                        painter.drawEllipse(wp, r, r)
        painter.restore()

    def draw_shape_builder_overlay(self, painter: QPainter) -> None:
        vp = self._vp
        if vp._state.active_tool != ToolType.SHAPE_BUILDER:
            return
        lid = getattr(vp, "_sb_layer_id", None) or vp._state.selected_layer_id
        layer = vp._state.doc.find_layer(lid) if lid else None
        if not isinstance(layer, VectorLayer) or not layer.paths:
            return
        frame = float(vp._state.current_frame)
        qtf = vp._get_layer_world_qtransform(layer, frame)
        painter.save()
        painter.setTransform(qtf, True)
        touched = set(getattr(vp, "_sb_path_indices", []))
        hov = getattr(vp, "_sb_hover_idx", None)
        if hov is not None:
            touched.add(hov)
        sub = bool(getattr(vp, "_sb_subtract_mode", False))
        for idx in touched:
            if 0 <= idx < len(layer.paths):
                qp = vp._build_animated_local_qpath(layer, layer.paths[idx], frame)
                col = QColor(239, 68, 68, 85) if sub else QColor(34, 197, 94, 85)
                bcol = QColor("#EF4444") if sub else QColor("#22C55E")
                painter.setPen(QPen(bcol, 2.2 / max(0.1, vp._view_zoom)))
                painter.setBrush(col)
                painter.drawPath(qp)
        painter.restore()

    def draw_image_special_overlay(self, painter: QPainter) -> None:
        vp = self._vp
        tool = vp._state.active_tool
        layer = vp._state.get_selected_layer()
        if not isinstance(layer, ImageLayer) or not layer.visible:
            return
        inv_zoom = 1.0 / max(0.1, vp._view_zoom)
        if tool == ToolType.CROP_IMAGE:
            pts = vp._image_crop_handles(layer, float(vp._state.current_frame))
            painter.save()
            painter.setPen(QPen(QColor("#F97316"), 1.6 * inv_zoom))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            poly = QPolygonF([pts["TL"], pts["TR"], pts["BR"], pts["BL"]])
            painter.drawPolygon(poly)
            r = 5.5 * inv_zoom
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            painter.setPen(QPen(QColor("#EF4444"), 1.8 * inv_zoom))
            for hp in pts.values():
                painter.drawEllipse(hp, r, r)
            painter.restore()
        elif tool == ToolType.IMAGE_MASK:
            if vp._hover_stage_pt is None:
                return
            alt_held = bool(QApplication.keyboardModifiers() & Qt.KeyboardModifier.AltModifier)
            is_restore = (vp._image_mask_mode == "restore") ^ alt_held
            c = QColor("#22C55E") if is_restore else QColor("#EF4444")
            painter.save()
            rad = max(2.0, float(vp._image_mask_radius))
            soft = max(0.0, min(1.0, float(vp._image_mask_softness)))
            pt_c = QPointF(vp._hover_stage_pt.x, vp._hover_stage_pt.y)
            painter.setPen(QPen(QColor(15, 23, 42, 170), 2.8 * inv_zoom))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(pt_c, rad, rad)
            painter.setPen(QPen(c, 1.5 * inv_zoom))
            painter.drawEllipse(pt_c, rad, rad)
            inner_r = rad * max(0.0, 1.0 - soft)
            if inner_r > 2.0 and soft > 0.04:
                painter.setPen(QPen(QColor(255, 255, 255, 190), 1.1 * inv_zoom, Qt.PenStyle.DashLine))
                painter.drawEllipse(pt_c, inner_r, inner_r)
            painter.restore()

    def draw_selection_frame(self, painter: QPainter) -> None:
        vp = self._vp
        layer = vp._state.get_selected_layer()
        if layer is None or not layer.visible:
            return
        if vp._state.active_tool == ToolType.SET_ORIGIN:
            inv_zoom = 1.0 / max(0.1, vp._view_zoom)
            ltf = evaluate_layer_transform(layer, float(vp._state.current_frame))
            pqtf = vp._get_parent_world_qtransform(layer, float(vp._state.current_frame))
            orig_pt = pqtf.map(QPointF(ltf.x + layer.origin_x, ltf.y + layer.origin_y))
            MohoTransformBox.draw_origin_crosshair(painter, orig_pt, inv_zoom, arm_px=34.0)
            return
        if vp._state.active_tool not in (
            ToolType.TRANSFORM,
            ToolType.ROTATE_LAYER_XY,
            ToolType.SHEAR_LAYER,
        ):
            return
        frame = float(vp._state.current_frame)
        sbox = vp._compute_selection_box(frame)
        if sbox is None:
            return
        bounds, world_rot, sel_layers = sbox
        doc = vp._state.doc
        cam = evaluate_camera(doc, frame)
        cx, cy = doc.width / 2.0, doc.height / 2.0
        inv_zoom = 1.0 / max(0.1, vp._view_zoom * max(0.1, cam.zoom))
        painter.save()
        painter.translate(cx, cy)
        painter.scale(cam.zoom, cam.zoom)
        painter.rotate(-cam.rotation)
        painter.translate(-cx - cam.x, -cy - cam.y)
        if len(sel_layers) >= 2:
            painter.save()
            painter.setPen(QPen(QColor(255, 42, 133, 120), 1.0 * inv_zoom, Qt.PenStyle.DashLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for sl in sel_layers:
                sb = vp._compute_layer_bounds(sl, frame)
                if sb is not None:
                    painter.drawRect(sb)
            painter.restore()
            MohoTransformBox.draw(painter, bounds, inv_zoom, rot_deg=0.0, center_pt=bounds.center())
            painter.restore()
            return
        ltf = evaluate_layer_transform(layer, frame)
        if abs(layer.origin_x) > 1e-4 or abs(layer.origin_y) > 1e-4:
            pqtf = vp._get_parent_world_qtransform(layer, frame)
            cx_w = pqtf.map(QPointF(ltf.x + layer.origin_x, ltf.y + layer.origin_y))
            if abs(world_rot) > 1e-4:
                bc = bounds.center()
                rad = math.radians(-world_rot)
                dx, dy = cx_w.x() - bc.x(), cx_w.y() - bc.y()
                cx_pt = QPointF(bc.x() + dx * math.cos(rad) - dy * math.sin(rad), bc.y() + dx * math.sin(rad) + dy * math.cos(rad))
            else:
                cx_pt = cx_w
        else:
            cx_pt = bounds.center()
        MohoTransformBox.draw(painter, bounds, inv_zoom, rot_deg=world_rot, center_pt=cx_pt)
        painter.restore()

    def draw_shape_checker_selection(self, painter: QPainter) -> None:
        vp = self._vp
        tool = vp._state.active_tool
        if tool != ToolType.SELECT_SHAPE:
            vp._shape_badge_rects.clear()
        if tool not in (
            ToolType.SELECT_SHAPE,
            ToolType.CREATE_SHAPE,
            ToolType.DELETE_SHAPE,
        ):
            return
        layer = vp._state.get_selected_layer()
        if not isinstance(layer, VectorLayer) or not layer.visible or not layer.paths:
            vp._shape_badge_rects.clear()
            return
        is_select_shape = (tool == ToolType.SELECT_SHAPE)
        checker_on = bool(getattr(vp._state, "checker_selection", True))
        if not is_select_shape and not checker_on:
            return
        indices = list(getattr(vp._state, "selected_path_indices", []))
        if not indices and vp._state.selected_path_idx is not None:
            indices = [vp._state.selected_path_idx]
        valid_indices = [i for i in indices if 0 <= i < len(layer.paths)]
        valid_set = set(valid_indices)
        if not valid_indices and not is_select_shape:
            return
        frame = float(vp._state.current_frame)

        checker_brush = None
        inv_zoom = 1.0 / max(0.1, vp._view_zoom)
        if checker_on and valid_indices:
            if vp._checker_brush is None:
                tile = 4
                pm = QPixmap(tile * 2, tile * 2)
                pm.fill(Qt.GlobalColor.transparent)
                tp = QPainter(pm)
                tp.fillRect(0, 0, tile, tile, QColor(255, 255, 255, 80))
                tp.fillRect(tile, tile, tile, tile, QColor(255, 255, 255, 80))
                tp.fillRect(tile, 0, tile, tile, QColor(25, 30, 38, 80))
                tp.fillRect(0, tile, tile, tile, QColor(25, 30, 38, 80))
                tp.end()
                vp._checker_brush = QBrush(pm)
            checker_brush = QBrush(vp._checker_brush)
            checker_brush.setTransform(QTransform.fromScale(inv_zoom, inv_zoom))

        qtf = vp._get_layer_world_qtransform(layer, frame)
        draw_indices = range(len(layer.paths)) if is_select_shape else valid_indices
        badge_items: list[tuple[int, str, QPointF]] = []
        op_syms = {"combine": "+", "subtract": "−", "intersect": "∩", "clip": "◫", "blend": "≈"}
        ghost_cols = {
            "subtract": "#FB7185",
            "intersect": "#FACC15",
            "clip": "#38BDF8",
            "blend": "#5EEAD4",
            "combine": "#94A3B8",
        }

        for p_idx in draw_indices:
            vpath = layer.paths[p_idx]
            if int(frame + 1e-6) < getattr(vpath, "start_frame", 0) or len(vpath.points) < 2:
                continue
            qp = qtf.map(vp._build_animated_local_qpath(layer, vpath, frame))

            is_sel = p_idx in valid_set
            painter.save()
            if is_sel and checker_brush is not None:
                if vpath.style.fill_enabled and vpath.closed:
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(checker_brush)
                    painter.drawPath(qp)
                if vpath.style.stroke_enabled:
                    cpen = QPen(checker_brush, max(2.0, vpath.style.stroke_width))
                    cpen.setCapStyle(Qt.PenCapStyle.RoundCap)
                    cpen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                    painter.setPen(cpen)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawPath(qp)
            if is_select_shape and is_sel:
                hl_pen = QPen(QColor("#38BDF8"), 2.2 * inv_zoom)
                hl_pen.setCosmetic(True)
                painter.setPen(hl_pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPath(qp)
            elif is_select_shape and layer.liquid_shapes_enabled and p_idx > 0:
                op_name = getattr(vpath, "liquid_op", "combine")
                gpen = QPen(QColor(ghost_cols.get(op_name, "#94A3B8")), 1.6 * inv_zoom, Qt.PenStyle.DashLine)
                gpen.setCosmetic(True)
                painter.setPen(gpen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPath(qp)
            painter.restore()

            if is_select_shape:
                if layer.liquid_shapes_enabled:
                    lbl = "#1 Base" if p_idx == 0 else f"#{p_idx + 1} {op_syms.get(getattr(vpath, 'liquid_op', 'combine'), '+')}"
                else:
                    lbl = f"#{p_idx + 1}"
                badge_items.append((p_idx, lbl, qp.boundingRect().center()))

        if is_select_shape:
            vp._shape_badge_rects.clear()
            if badge_items:
                painter.save()
                world_xf = painter.worldTransform()
                painter.setWorldMatrixEnabled(False)
                font = painter.font()
                font.setPixelSize(11)
                font.setBold(True)
                painter.setFont(font)
                fm = painter.fontMetrics()
                placed_pts: list[QPointF] = []
                for p_idx, lbl, w_center in badge_items:
                    scr = world_xf.map(w_center)
                    while any(abs(scr.x() - px) < 42.0 and abs(scr.y() - py) < 24.0 for px, py in ((pt.x(), pt.y()) for pt in placed_pts)):
                        scr = QPointF(scr.x(), scr.y() + 24.0)
                    placed_pts.append(scr)
                    tw = fm.horizontalAdvance(lbl)
                    th = fm.height()
                    bw = tw + 14.0
                    bh = th + 6.0
                    pill = QRectF(scr.x() - bw * 0.5, scr.y() - bh * 0.5, bw, bh)
                    is_sel = p_idx in valid_set
                    painter.setBrush(QColor("#0284C7") if is_sel else QColor(15, 23, 42, 215))
                    painter.setPen(QPen(QColor("#E0F2FE"), 1.5) if is_sel else QPen(QColor("#64748B"), 1.0))
                    painter.drawRoundedRect(pill, 6.0, 6.0)
                    painter.setPen(QColor("#FFFFFF") if is_sel else QColor("#E2E8F0"))
                    painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, lbl)
                    vp._shape_badge_rects.append((p_idx, pill))
                painter.restore()

    def draw_vector_edit_points(self, painter: QPainter) -> None:
        vp = self._vp
        layer = vp._get_editable_vector_layer()
        if layer is None:
            return
        frame = float(vp._state.current_frame)
        qtf = vp._get_layer_world_qtransform(layer, frame)
        inv_zoom = 1.0 / max(0.1, vp._view_zoom)
        pt_scale = max(0.32, min(1.0, max(0.05, vp._view_zoom) ** 0.6))
        tool = vp._state.active_tool
        is_mesh_bind = bool(getattr(layer, "mesh_enabled", False) and tool == ToolType.BIND_POINTS)
        r = (3.6 if is_mesh_bind else 2.4) * inv_zoom * pt_scale
        r_sel = (4.6 if is_mesh_bind else 3.2) * inv_zoom * pt_scale
        total_pts = sum(len(p.points) for p in layer.paths)
        dense_layer = total_pts > 800
        ultra_dense = (total_pts > 1600) and (
            vp._editing_path_idx is None and vp._state.selected_path_idx is None
        )
        painter.save()
        active_pidx = vp._editing_path_idx if vp._editing_path_idx is not None else vp._state.selected_path_idx
        if active_pidx is not None and not (0 <= active_pidx < len(layer.paths)):
            active_pidx = None
        wire_halo_pen = QPen(QColor(15, 23, 42, 115), 2.5)
        wire_halo_pen.setCosmetic(True)
        wire_pen = QPen(QColor("#0EA5E9"), 1.25)
        wire_pen.setCosmetic(True)

        box_mode = (
            tool == ToolType.TRANSFORM_POINTS
            and len(vp._selected_vector_points) >= 2
        )
        moho_red = QColor("#F43F5E")
        moho_outline = QColor("#0F172A")
        pt_accent = QColor("#0EA5E9")
        show_handles = (
            tool in (ToolType.TRANSFORM_POINTS, ToolType.PEN)
            or (tool == ToolType.CURVATURE and getattr(vp._state, "curvature_show_handles", True))
        )
        # On ultra-dense vectors (e.g. 3k-10k+ pt trees), batch wireframes into 1 drawPath call
        # and avoid drawing thousands of overlapping unselected Bezier handles & sub-pixel dots.
        batched_wire = QPainterPath() if ultra_dense else None
        has_dyn_layer = bool(
            layer.point_tracks
            or getattr(layer, "mesh_layer_id", None)
            or (getattr(layer, "puppet_mesh", None) and getattr(layer.puppet_mesh, "enabled", False) and getattr(layer.puppet_mesh, "pins", None))
            or vp._geom._layer_has_bone_weights(layer, frame)
        )
        min_dot_gap_sq = (6.0 * inv_zoom) ** 2 if ultra_dense else 0.0

        for p_idx, vpath in enumerate(layer.paths):
            if active_pidx is not None and p_idx != active_pidx:
                continue
            if int(frame + 1e-6) < getattr(vpath, "start_frame", 0):
                continue
            if has_dyn_layer:
                lpos_list = [vp._vector_point_local_pos(layer, vpath, i, frame) for i in range(len(vpath.points))]
                pts_w = [qtf.map(lp) for lp in lpos_list]
            else:
                lpos_list = [QPointF(pt.pos.x, pt.pos.y) for pt in vpath.points]
                pts_w = [qtf.map(lp) for lp in lpos_list]
            if len(vpath.points) >= 2:
                tris = getattr(vpath, "triangles", None)
                if tris:
                    painter.setPen(wire_pen)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    seen_e: set[tuple[int, int]] = set()
                    n_pw = len(pts_w)
                    for a, b, c in tris:
                        if a >= n_pw or b >= n_pw or c >= n_pw:
                            continue
                        for u, v in ((a, b), (b, c), (c, a)):
                            e = (u, v) if u < v else (v, u)
                            if e not in seen_e:
                                seen_e.add(e)
                                painter.drawLine(pts_w[u], pts_w[v])
                else:
                    qp = batched_wire if batched_wire is not None else QPainterPath()
                    qp.moveTo(pts_w[0])
                    for i in range(1, len(vpath.points)):
                        prev, cur = vpath.points[i - 1], vpath.points[i]
                        if prev.handle_out is None and cur.handle_in is None:
                            qp.lineTo(pts_w[i])
                        else:
                            if has_dyn_layer:
                                c1 = qtf.map(vp._deform_handle_local(layer, vpath, i - 1, prev.handle_out, frame)) if prev.handle_out is not None else pts_w[i - 1]
                                c2 = qtf.map(vp._deform_handle_local(layer, vpath, i, cur.handle_in, frame)) if cur.handle_in is not None else pts_w[i]
                            else:
                                c1 = qtf.map(QPointF(prev.handle_out.x, prev.handle_out.y)) if prev.handle_out is not None else pts_w[i - 1]
                                c2 = qtf.map(QPointF(cur.handle_in.x, cur.handle_in.y)) if cur.handle_in is not None else pts_w[i]
                            qp.cubicTo(c1, c2, pts_w[i])
                    if vpath.closed:
                        prev, cur = vpath.points[-1], vpath.points[0]
                        if prev.handle_out is None and cur.handle_in is None:
                            qp.lineTo(pts_w[0])
                        else:
                            if has_dyn_layer:
                                c1 = qtf.map(vp._deform_handle_local(layer, vpath, len(vpath.points) - 1, prev.handle_out, frame)) if prev.handle_out is not None else pts_w[-1]
                                c2 = qtf.map(vp._deform_handle_local(layer, vpath, 0, cur.handle_in, frame)) if cur.handle_in is not None else pts_w[0]
                            else:
                                c1 = qtf.map(QPointF(prev.handle_out.x, prev.handle_out.y)) if prev.handle_out is not None else pts_w[-1]
                                c2 = qtf.map(QPointF(cur.handle_in.x, cur.handle_in.y)) if cur.handle_in is not None else pts_w[0]
                            qp.cubicTo(c1, c2, pts_w[0])
                        qp.closeSubpath()
                    if batched_wire is None:
                        painter.setBrush(Qt.BrushStyle.NoBrush)
                        painter.setPen(wire_halo_pen)
                        painter.drawPath(qp)
                        painter.setPen(wire_pen)
                        painter.drawPath(qp)

            if batched_wire is not None and len(vpath.points) >= 2 and not getattr(vpath, "triangles", None):
                pass
            pt_pen = QPen(moho_outline, 1.1 if is_mesh_bind else 0.7)
            pt_pen.setCosmetic(True)
            sel_bid = vp._state.selected_bone_id if tool == ToolType.BIND_POINTS else None
            last_dot: QPointF | None = None
            for pt_idx, pt in enumerate(vpath.points):
                lpos_pt = lpos_list[pt_idx]
                wp = pts_w[pt_idx]
                is_sel_pt = (p_idx, pt_idx) in vp._selected_vector_points or vp._active_vector_point == (p_idx, pt_idx)

                if box_mode and is_sel_pt:
                    continue

                if show_handles and (not ultra_dense or is_sel_pt) and (pt.handle_in is not None or pt.handle_out is not None):
                    q_hin = vp._deform_handle_local(layer, vpath, pt_idx, pt.handle_in, frame) if (has_dyn_layer and pt.handle_in is not None) else (QPointF(pt.handle_in.x, pt.handle_in.y) if pt.handle_in is not None else lpos_pt)
                    q_hout = vp._deform_handle_local(layer, vpath, pt_idx, pt.handle_out, frame) if (has_dyn_layer and pt.handle_out is not None) else (QPointF(pt.handle_out.x, pt.handle_out.y) if pt.handle_out is not None else lpos_pt)
                    h_in = Vec2(q_hin.x(), q_hin.y())
                    h_out = Vec2(q_hout.x(), q_hout.y())
                    has_in = h_in.distance_to(Vec2(lpos_pt.x(), lpos_pt.y())) > 1.0
                    has_out = h_out.distance_to(Vec2(lpos_pt.x(), lpos_pt.y())) > 1.0
                    if has_in or has_out:
                        h_halo = QPen(QColor(15, 23, 42, 130 if is_sel_pt else 80), 2.2)
                        h_halo.setCosmetic(True)
                        hpen = QPen(QColor("#F8FAFC") if is_sel_pt else QColor(203, 213, 225, 160), 1.1)
                        hpen.setCosmetic(True)
                        for p_cur in (h_halo, hpen):
                            painter.setPen(p_cur)
                            if has_in:
                                painter.drawLine(qtf.map(QPointF(h_in.x, h_in.y)), wp)
                            if has_out:
                                painter.drawLine(wp, qtf.map(QPointF(h_out.x, h_out.y)))
                        hdot_pen = QPen(moho_outline, 0.9)
                        hdot_pen.setCosmetic(True)
                        painter.setPen(hdot_pen)
                        painter.setBrush(moho_red if is_sel_pt else QColor("#FFFFFF"))
                        hr = r_sel * 0.85 if is_sel_pt else r * 0.78
                        # Sharp diamond handle tips (distinct from square anchor points!)
                        for flag, hv in ((has_in, h_in), (has_out, h_out)):
                            if flag:
                                hp = qtf.map(QPointF(hv.x, hv.y))
                                d_poly = QPolygonF([
                                    QPointF(hp.x(), hp.y() - hr),
                                    QPointF(hp.x() + hr, hp.y()),
                                    QPointF(hp.x(), hp.y() + hr),
                                    QPointF(hp.x() - hr, hp.y()),
                                ])
                                painter.drawPolygon(d_poly)

                if ultra_dense and not is_sel_pt and tool != ToolType.BIND_POINTS and tool != ToolType.MAGNET:
                    if last_dot is not None:
                        dx_d = wp.x() - last_dot.x()
                        dy_d = wp.y() - last_dot.y()
                        if (dx_d * dx_d + dy_d * dy_d) < min_dot_gap_sq:
                            continue
                    last_dot = wp

                if tool == ToolType.BIND_POINTS:
                    if is_sel_pt:
                        dot_fill, dot_rim = moho_red, QColor("#FFFFFF")
                    elif sel_bid and pt.bone_weights.get(sel_bid, 0.0) > 0.0:
                        dot_fill, dot_rim = QColor("#FACC15"), moho_outline
                    elif pt.bone_weights:
                        dot_fill, dot_rim = QColor("#22C55E"), moho_outline
                    else:
                        dot_fill, dot_rim = QColor("#F8FAFC" if is_mesh_bind else "#94A3B8"), moho_outline
                    rad = r_sel if is_sel_pt else r
                elif tool == ToolType.MAGNET and vp._hover_stage_pt is not None:
                    mag_r = float(getattr(vp._state, "magnet_radius", 60.0))
                    in_mag = math.hypot(wp.x() - vp._hover_stage_pt.x, wp.y() - vp._hover_stage_pt.y) <= mag_r
                    is_hl = is_sel_pt or in_mag
                    dot_fill = moho_red if is_hl else QColor("#FFFFFF")
                    dot_rim = QColor("#FFFFFF") if is_hl else pt_accent
                    rad = r_sel if is_hl else r
                else:
                    # Modern Figma/Studio anchors: white-filled square with crisp sky border; selected = coral square!
                    dot_fill = moho_red if is_sel_pt else QColor("#FFFFFF")
                    dot_rim = QColor("#FFFFFF") if is_sel_pt else pt_accent
                    rad = r_sel if is_sel_pt else r
                if dense_layer and not is_sel_pt and vp._view_zoom < 0.70 and (pt_idx % 2 != 0):
                    continue
                if is_sel_pt:
                    spen_h = QPen(moho_outline, 2.6)
                    spen_h.setCosmetic(True)
                    painter.setPen(spen_h)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawRect(QRectF(wp.x() - rad, wp.y() - rad, rad * 2.0, rad * 2.0))
                ap_pen = QPen(dot_rim, 1.4 if is_sel_pt else 1.25)
                ap_pen.setCosmetic(True)
                painter.setPen(ap_pen)
                painter.setBrush(dot_fill)
                painter.drawRect(QRectF(wp.x() - rad, wp.y() - rad, rad * 2.0, rad * 2.0))
        if batched_wire is not None and not batched_wire.isEmpty():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(wire_halo_pen)
            painter.drawPath(batched_wire)
            painter.setPen(wire_pen)
            painter.drawPath(batched_wire)
        painter.restore()

    def draw_point_transform_box(self, painter: QPainter) -> None:
        """Draw Moho Transform Points (T) 9-circle coral-red bounding frame around selected points."""
        vp = self._vp
        if vp._state.active_tool != ToolType.TRANSFORM_POINTS:
            return
        layer = vp._get_editable_vector_layer()
        if layer is None or len(vp._selected_vector_points) < 2:
            return
        frame = float(vp._state.current_frame)
        inv_zoom = 1.0 / max(0.1, vp._view_zoom)

        if vp._pt_box_handle == "ROT" and vp._pt_box_start_bounds is not None:
            base_box = vp._pt_box_start_bounds
            rot_deg = vp._pt_box_rot_deg
            delta_deg = rot_deg - vp._pt_box_base_rot_deg
            if vp._pt_box_pivot is not None and abs(delta_deg) > 1e-6:
                ncx, ncy = vp._rotate_xy_deg(
                    base_box.center().x(), base_box.center().y(),
                    vp._pt_box_pivot.x, vp._pt_box_pivot.y, delta_deg,
                )
                raw_box = QRectF(ncx - base_box.width() * 0.5, ncy - base_box.height() * 0.5, base_box.width(), base_box.height())
            else:
                raw_box = base_box
        else:
            obb = vp._selected_points_oriented_box(layer, frame)
            if obb is None:
                return
            raw_box, rot_deg = obb

        pending_uv = getattr(vp._state, "_pending_pivot_uv", None)
        if pending_uv is not None and pending_uv[0] == layer.id:
            vp._state._pending_pivot_uv = None
            _, pu, pv = pending_uv
            lx_p = raw_box.left() + pu * raw_box.width()
            ly_p = raw_box.top() + pv * raw_box.height()
            bc = raw_box.center()
            wx_p, wy_p = vp._rotate_xy_deg(lx_p, ly_p, bc.x(), bc.y(), rot_deg)
            vp._pt_box_pivot = Vec2(wx_p, wy_p)

        if vp._pt_box_pivot is not None:
            if abs(rot_deg) > 1e-4:
                bc = raw_box.center()
                px, py = vp._rotate_xy_deg(vp._pt_box_pivot.x, vp._pt_box_pivot.y, bc.x(), bc.y(), -rot_deg)
                center_pt = QPointF(px, py)
            else:
                center_pt = QPointF(vp._pt_box_pivot.x, vp._pt_box_pivot.y)
        else:
            center_pt = None
        MohoTransformBox.draw(painter, raw_box, inv_zoom, rot_deg=rot_deg, center_pt=center_pt)

    def draw_live_corner_widgets(self, painter: QPainter) -> None:
        """Draw Adobe Illustrator / Photoshop style 4 live corner-radius handles on box shapes."""
        vp = self._vp
        if vp._dragging and vp._live_corner_drag is None:
            return
        info = vp._get_live_corner_box_info()
        if info is None:
            return

        inv_zoom = 1.0 / max(0.1, vp._view_zoom)
        pt_scale = max(0.32, min(1.0, max(0.05, vp._view_zoom) ** 0.6))
        sc = inv_zoom * pt_scale
        drag = vp._live_corner_drag
        active_idx = drag["corner_idx"] if drag is not None else None
        hover_idx = vp._hover_live_corner
        target = (info["layer"].id, info["path_idx"])
        active_set = vp._active_live_corners if vp._active_live_corner_target == target else set()

        painter.save()
        for c_idx, st_pt, _loc, _dir in info["widgets"]:
            is_sel = c_idx in active_set
            is_hi = (c_idx == active_idx) or (c_idx == hover_idx)
            if is_sel:
                r_outer = 6.4 * sc
                r_inner = 2.1 * sc
                ring_col = QColor("#F59E0B")
                halo_pen = QPen(QColor(15, 23, 42, 170), 3.0 * sc)
                ring_pen = QPen(ring_col, 2.2 * sc)
                fill_col = QColor("#FFFFFF")
            elif active_set:
                r_outer = (5.0 if is_hi else 4.2) * sc
                r_inner = 1.4 * sc
                ring_col = QColor("#06B6D4") if is_hi else QColor(2, 132, 199, 135)
                halo_pen = QPen(QColor(15, 23, 42, 80), 2.2 * sc)
                ring_pen = QPen(ring_col, 1.3 * sc)
                fill_col = QColor(255, 255, 255, 195 if not is_hi else 245)
            else:
                r_outer = (5.6 if is_hi else 4.8) * sc
                r_inner = 1.7 * sc
                ring_col = QColor("#06B6D4") if is_hi else QColor("#0284C7")
                halo_pen = QPen(QColor(15, 23, 42, 110), 2.6 * sc)
                ring_pen = QPen(ring_col, 1.5 * sc)
                fill_col = QColor("#FFFFFF")

            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(halo_pen)
            painter.drawEllipse(st_pt, r_outer, r_outer)
            painter.setBrush(fill_col)
            painter.setPen(ring_pen)
            painter.drawEllipse(st_pt, r_outer, r_outer)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(ring_col)
            painter.drawEllipse(st_pt, r_inner, r_inner)

        if drag is not None and drag.get("moved") and active_idx is not None:
            active_widget = next((w for w in info["widgets"] if w[0] == active_idx), None)
            if active_widget is not None:
                labels = ("TL", "TR", "BR", "BL")
                r_val = float(info["radii"][active_idx])
                affected = drag.get("affected_corners")
                if affected and len(affected) < 4:
                    tag = "+".join(labels[i] for i in affected)
                    txt = f"{tag}: {r_val:.0f} px (Alt)" if drag.get("single") else f"{tag}: {r_val:.0f} px"
                else:
                    txt = (
                        f"{labels[active_idx]}: {r_val:.0f} px (Alt)"
                        if drag.get("single")
                        else f"R: {r_val:.0f} px"
                    )
                pill_border = QColor("#F59E0B") if (affected and len(affected) < 4 and not drag.get("single")) else QColor("#38BDF8")
                scr_pt = painter.worldTransform().map(active_widget[1])
                painter.setWorldMatrixEnabled(False)
                font = painter.font()
                font.setPixelSize(11)
                font.setBold(True)
                painter.setFont(font)
                fm = painter.fontMetrics()
                tw = fm.horizontalAdvance(txt)
                th = fm.height()
                pill = QRectF(scr_pt.x() + 12.0, scr_pt.y() - th - 10.0, tw + 14.0, th + 6.0)
                painter.setBrush(QColor(15, 23, 42, 225))
                painter.setPen(QPen(pill_border, 1.0))
                painter.drawRoundedRect(pill, 4.0, 4.0)
                painter.setPen(QColor("#F8FAFC"))
                painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, txt)
        painter.restore()
