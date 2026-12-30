"""Bone reparenting arrows, Force/Wind compass, particle emitter area, and light gizmo overlays."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen, QPolygonF

from src.core.interpolation.evaluator import evaluate_layer_transform, evaluate_track
from src.core.model.layers import BoneLayer, LightLayer, ParticleLayer
from src.core.model.types import ToolType
from src.core.rigging.solver import get_bone_parent_at_frame, solve_bone_layer_poses

if TYPE_CHECKING:
    from src.ui.viewport.widget import ViewportWidget


class BoneOverlay:
    """Renders rigging reparent arrows, Force compass, Particle emitter outlines, and Light gizmo."""

    def __init__(self, viewport: ViewportWidget) -> None:
        self._vp = viewport

    def draw_particle_emitter_overlay(self, painter: QPainter) -> None:
        vp = self._vp
        layer = vp._state.get_selected_layer()
        if not isinstance(layer, ParticleLayer):
            return
        tf = evaluate_layer_transform(layer, float(vp._state.current_frame))
        ew = max(10.0, float(getattr(layer, "emitter_width", 1280.0)))
        eh = max(10.0, float(getattr(layer, "emitter_height", 0.0)))
        ed = max(0.0, float(getattr(layer, "emitter_depth", 0.25)))
        inv_zoom = 1.0 / max(0.1, vp._view_zoom)
        painter.save()
        painter.translate(tf.x + layer.origin_x, tf.y + layer.origin_y)
        painter.rotate(tf.rotation)
        painter.scale(tf.scale_x, tf.scale_y)
        painter.setPen(QPen(QColor(56, 189, 248, 210), 1.4 * inv_zoom))
        painter.setBrush(QColor(56, 189, 248, 18))
        depth_h = max(24.0, eh, ew * min(0.45, ed * 0.5))
        vis_ch = [ch for ch in (getattr(layer, "children", None) or []) if ch.visible]
        has_vis_ch = bool(vis_ch)
        if has_vis_ch and bool(getattr(layer, "tile_mode", False)):
            from src.engine.rendering.particles import _child_local_width
            cw_max = max(_child_local_width(ch, float(vp._state.current_frame)) for ch in vis_ch)
            cnt = max(1, min(5000, int(getattr(layer, "particle_count", 60))))
            step = max(1.0, cw_max + float(getattr(layer, "tile_margin", 0.0)))
            ew = max(10.0, (cnt - 1) * step + cw_max)
        x_left = 0.0 if (not has_vis_ch and getattr(layer, "particle_preset", "rain") in ("rain", "snow", "birds")) else -ew * 0.5
        painter.drawEllipse(QRectF(x_left, -depth_h * 0.5, ew, depth_h))
        if eh > 10.0:
            painter.setPen(QPen(QColor(56, 189, 248, 120), 1.0 * inv_zoom, Qt.PenStyle.DashLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(QRectF(x_left, -eh * 0.5, ew, eh))
        painter.restore()

    def draw_light_gizmo(self, painter: QPainter) -> None:
        vp = self._vp
        lyr = vp._state.get_selected_layer()
        if not isinstance(lyr, LightLayer) and vp._state.active_tool != ToolType.LIGHT:
            return
        if not isinstance(lyr, LightLayer):
            lyr = vp._find_any_light_layer()
        if not isinstance(lyr, LightLayer):
            return
        f = float(vp._state.current_frame)

        def _lv(a: str, d: float) -> float:
            t = lyr.tracks.get(a)
            return float(evaluate_track(t, f)) if (t is not None and t.keyframes) else float(getattr(lyr, a, d))

        lx, ly = _lv("light_x", 480.0), _lv("light_y", 360.0)
        rad = max(20.0, _lv("radius", 280.0))
        ang = _lv("direction_deg", 0.0)
        cone = _lv("cone_angle", 120.0)
        inv_z = 1.0 / max(0.1, vp._view_zoom)
        qtf = vp._get_layer_world_qtransform(lyr, f)
        p0 = qtf.map(QPointF(lx, ly))
        ar = math.radians(ang)
        p1 = qtf.map(QPointF(lx + math.cos(ar) * rad * 0.55, ly - math.sin(ar) * rad * 0.55))
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(QPen(QColor("#FBBF24"), 1.6 * inv_z, Qt.PenStyle.DashLine))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(p0, 12.0 * inv_z, 12.0 * inv_z)
        if cone < 355.0:
            painter.drawLine(p0, p1)
            painter.setBrush(QBrush(QColor("#FBBF24")))
            painter.drawEllipse(p1, 5.0 * inv_z, 5.0 * inv_z)
        painter.restore()

    def draw_force_gizmo(self, painter: QPainter) -> None:
        vp = self._vp
        if vp._state.active_tool != ToolType.FORCE:
            return
        layer = vp._find_active_bone_layer()
        if not isinstance(layer, BoneLayer):
            return
        fr = float(vp._state.current_frame)
        tf = evaluate_layer_transform(layer, fr)
        if vp._dragging:
            cx, cy = vp._drag_start_stage.x, vp._drag_start_stage.y
        elif layer.bones:
            poses = solve_bone_layer_poses(layer, fr)
            pts = [p.origin for p in poses.values()] + [p.tip for p in poses.values()]
            if pts:
                cx = tf.x + sum(p.x for p in pts) / len(pts)
                cy = tf.y + sum(p.y for p in pts) / len(pts)
            else:
                cx, cy = vp._state.doc.width * 0.5, vp._state.doc.height * 0.5
        else:
            cx, cy = vp._state.doc.width * 0.5, vp._state.doc.height * 0.5
        force_on = bool(getattr(layer, "force_enabled", False))
        w_dir = evaluate_track(layer.tracks["wind_direction"], fr) if "wind_direction" in layer.tracks else 0.0
        w_str = evaluate_track(layer.tracks["wind_strength"], fr) if ("wind_strength" in layer.tracks and force_on) else 0.0
        g_str = evaluate_track(layer.tracks["gravity_strength"], fr) if ("gravity_strength" in layer.tracks and force_on) else 0.0
        g_dir = evaluate_track(layer.tracks["gravity_direction"], fr) if "gravity_direction" in layer.tracks else 270.0
        inv_zoom = 1.0 / max(0.1, vp._view_zoom)
        painter.save()
        r = max(24.0, min(180.0, w_str * 1.4)) if w_str > 0.5 else 24.0
        painter.setPen(QPen(QColor(56, 189, 248, 180 if w_str > 0.5 else 95), 1.6 * inv_zoom, Qt.PenStyle.DashLine))
        painter.setBrush(QColor(56, 189, 248, 28 if w_str > 0.5 else 10))
        painter.drawEllipse(QPointF(cx, cy), r, r)
        ah = 10.0 * inv_zoom
        if w_str > 0.5:
            w_rad = math.radians(w_dir)
            wx, wy = cx + math.cos(w_rad) * r, cy - math.sin(w_rad) * r
            painter.setPen(QPen(QColor("#38BDF8"), 2.6 * inv_zoom))
            painter.drawLine(QPointF(cx, cy), QPointF(wx, wy))
            for da in (150.0, -150.0):
                ar = math.radians(w_dir + da)
                painter.drawLine(QPointF(wx, wy), QPointF(wx + math.cos(ar) * ah, wy - math.sin(ar) * ah))
        if g_str > 0.5:
            gr = max(24.0, min(160.0, g_str * 1.2))
            g_rad = math.radians(g_dir)
            gx, gy = cx + math.cos(g_rad) * gr, cy - math.sin(g_rad) * gr
            painter.setPen(QPen(QColor("#FBBF24"), 2.2 * inv_zoom))
            painter.drawLine(QPointF(cx, cy), QPointF(gx, gy))
            for da in (150.0, -150.0):
                ar = math.radians(g_dir + da)
                painter.drawLine(QPointF(gx, gy), QPointF(gx + math.cos(ar) * ah, gy - math.sin(ar) * ah))
        painter.restore()

    def draw_reparent_arrows(self, painter: QPainter) -> None:
        vp = self._vp
        if vp._state.active_tool != ToolType.REPARENT_BONE:
            return
        layer = vp._find_active_bone_layer()
        if not isinstance(layer, BoneLayer):
            return
        frame = float(vp._state.current_frame)
        poses = solve_bone_layer_poses(layer, frame)
        qtf = vp._get_layer_world_qtransform(layer, frame)
        inv_zoom = 1.0 / max(0.1, vp._view_zoom)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        def _bone_mid(bp) -> QPointF:
            return qtf.map(QPointF((bp.origin.x + bp.tip.x) * 0.5, (bp.origin.y + bp.tip.y) * 0.5))

        def _draw_arrow_seg(p_from: QPointF, p_to: QPointF, col: QColor, width: float = 1.0) -> None:
            dx = p_to.x() - p_from.x()
            dy = p_to.y() - p_from.y()
            dist = math.hypot(dx, dy)
            if dist < 2.0:
                return
            ux, uy = dx / dist, dy / dist
            nx, ny = -uy, ux
            head_len = min(8.0 * inv_zoom, dist * 0.42)
            head_w = min(3.0 * inv_zoom, dist * 0.20)
            tip = p_to
            base_x = tip.x() - ux * head_len
            base_y = tip.y() - uy * head_len
            tri = QPolygonF([
                tip,
                QPointF(base_x + nx * head_w, base_y + ny * head_w),
                QPointF(base_x - nx * head_w, base_y - ny * head_w),
            ])

            pen = QPen(col, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.drawLine(p_from, QPointF(base_x, base_y))

            painter.setBrush(col)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPolygon(tri)

        for bid, pose in poses.items():
            pid = get_bone_parent_at_frame(layer, bid, frame)
            if not pid or pid not in poses:
                continue
            ppose = poses[pid]
            c_pt = _bone_mid(pose)
            p_pt = _bone_mid(ppose)
            is_sel = bid == vp._state.selected_bone_id or bid in (vp._state.selected_bone_ids or ())
            col = QColor("#FF1A1A") if is_sel else QColor("#EF4444")
            _draw_arrow_seg(c_pt, p_pt, col, 1.3 if is_sel else 1.0)

        if vp._dragging and vp._reparent_child_id and vp._reparent_child_id in poses:
            sel_ids = list(vp._state.selected_bone_ids or ())
            drag_ids = sel_ids if (vp._reparent_child_id in sel_ids and len(sel_ids) > 1) else [vp._reparent_child_id]
            for d_id in drag_ids:
                if d_id in poses:
                    _draw_arrow_seg(_bone_mid(poses[d_id]), QPointF(vp._drag_curr_stage.x, vp._drag_curr_stage.y), QColor("#FF1A1A"), 1.3)

        painter.restore()
