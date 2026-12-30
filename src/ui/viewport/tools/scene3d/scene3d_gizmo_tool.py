"""3D Scene viewport tools (Move/Z-Depth, Add Mesh, Extrude, 3D Rotate, 3D Orbit) and X/Y/Z Axis Gizmo mixin."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QMouseEvent, QTransform
from PySide6.QtWidgets import QApplication

from src.core.interpolation.evaluator import evaluate_camera, evaluate_layer_transform
from src.core.math.proj3d import DEFAULT_FOV, project_point_3d
from src.core.math.vec2 import Vec2
from src.core.model.layers import Layer, Mesh3DLayer, VectorLayer
from src.core.model.types import ToolType
from src.ui.viewport.tools.base import BaseViewportTool


class Scene3DToolMixin:
    """ViewportWidget mixin owning 3D X/Y/Z axis gizmo geometry, hit-testing, and axis dragging."""

    def _get_3d_axis_gizmo_geometry(self) -> dict | None:
        """Return projected 2D origin & Red/Green/Blue X/Y/Z axis handle geometry for selected layer in 3D view or 3D Move tool."""
        is_3d_view = bool(self._state.view_3d_enabled and self._state.view_3d_progress > 0.08)
        if not is_3d_view and self._state.active_tool != ToolType.SCENE3D_SELECT:
            return None
        layer = self._state.get_selected_layer()
        if layer is None or not layer.visible or layer.locked:
            return None
        doc = self._state.doc
        cx, cy = float(doc.width) * 0.5, float(doc.height) * 0.5
        frame = float(self._state.current_frame)
        v3d_p = max(0.0, min(1.0, float(self._state.view_3d_progress))) if is_3d_view else 0.0

        def _contains_id(node: Layer, target_id: str) -> bool:
            if node.id == target_id:
                return True
            return any(_contains_id(c, target_id) for c in getattr(node, "children", []))

        root_idx = 0
        for i, rlyr in enumerate(doc.layers):
            if _contains_id(rlyr, layer.id):
                root_idx = i
                break

        n_layers = max(1, len(doc.layers))
        explode_k = max(0.0, float(getattr(self._state, "view_3d_explode", 0.0))) * 160.0 * v3d_p
        tf = evaluate_layer_transform(layer, frame)
        z_eff = tf.z + (root_idx - (n_layers - 1) * 0.5) * explode_k

        qtf_2d = self._get_layer_world_qtransform(layer, frame)
        if isinstance(layer, VectorLayer) and not layer.paths and abs(layer.origin_x) < 1e-3 and abs(layer.origin_y) < 1e-3:
            w_c = qtf_2d.map(QPointF(cx, cy))
        elif isinstance(layer, Mesh3DLayer):
            w_c = QPointF(cx + tf.x, cy + tf.y)
        else:
            loc_c = self._layer_local_center_offset(layer, frame)
            w_c = qtf_2d.map(loc_c)
        ax, ay, az = float(w_c.x()), float(w_c.y()), float(z_eff)
        if not isinstance(layer, Mesh3DLayer) and (abs(tf.rotate_x) > 1e-4 or abs(tf.rotate_y) > 1e-4):
            px0 = layer.origin_x if abs(layer.origin_x) > 1e-3 else cx
            py0 = layer.origin_y if abs(layer.origin_y) > 1e-3 else cy
            piv_x, piv_y = px0 + tf.x, py0 + tf.y
            dx, dy = ax - piv_x, ay - piv_y
            lrx, lry = math.radians(tf.rotate_x), math.radians(tf.rotate_y)
            lcx, lsx = math.cos(lrx), math.sin(lrx)
            lcy, lsy = math.cos(lry), math.sin(lry)
            x1 = dx * lcy
            z1 = -dx * lsy
            y2 = dy * lcx - z1 * lsx
            z2 = dy * lsx + z1 * lcx
            ax, ay, az = piv_x + x1, piv_y + y2, z_eff + z2

        cam = evaluate_camera(doc, frame)
        eff_yaw = (cam.yaw_y + (self._state.view_3d_yaw * v3d_p)) if (is_3d_view or abs(cam.yaw_y) > 1e-4) else 0.0
        eff_pitch = (cam.pitch_x + (self._state.view_3d_pitch * v3d_p)) if (is_3d_view or abs(cam.pitch_x) > 1e-4) else 0.0
        cam_qtf = QTransform()
        cam_qtf.translate(cx, cy)
        cam_qtf.scale(cam.zoom, cam.zoom)
        cam_qtf.rotate(-cam.rotation)
        cam_qtf.translate(-cx - cam.x, -cy - cam.y)

        def _proj(wx: float, wy: float, wz: float) -> QPointF:
            px, py, _ = project_point_3d(wx, wy, wz, cx, cy, eff_yaw, eff_pitch, DEFAULT_FOV)
            return cam_qtf.map(QPointF(px, py))

        axis_len_3d = 90.0 / max(0.25, min(2.5, self._view_zoom))
        o_pt = _proj(ax, ay, az)
        axes_spec = (
            ("x", _proj(ax + axis_len_3d, ay, az), QColor("#EF4444"), "X", 1.0),
            ("y", _proj(ax, ay - axis_len_3d, az), QColor("#22C55E"), "Y", -1.0),
            ("z", _proj(ax, ay, az + axis_len_3d), QColor("#38BDF8"), "Z", 1.0),
        )
        axes = {}
        for key, tip, col, lbl, sign in axes_spec:
            dx = tip.x() - o_pt.x()
            dy = tip.y() - o_pt.y()
            alen = math.hypot(dx, dy)
            ux, uy = (dx / alen, dy / alen) if alen > 1e-4 else (1.0, 0.0)
            axes[key] = {
                "tip": tip,
                "color": col,
                "label": lbl,
                "dir2d": (ux, uy),
                "len2d": alen,
                "scale": (axis_len_3d / max(12.0, alen)) * sign,
            }
        return {"layer": layer, "origin": o_pt, "axes": axes, "tf": tf, "z_eff": z_eff}

    def _get_3d_rotate_rings_geometry(self) -> dict | None:
        """Build 3D Trackball / Gimbal rotation rings (X Red, Y Green, Z Cyan) for SCENE3D_ROTATE."""
        if self._state.active_tool != ToolType.SCENE3D_ROTATE:
            return None
        layer = self._state.get_selected_layer()
        if layer is None or not layer.visible or layer.locked:
            return None
        doc = self._state.doc
        cx, cy = float(doc.width) * 0.5, float(doc.height) * 0.5
        frame = float(self._state.current_frame)
        v3d_p = max(0.0, min(1.0, float(self._state.view_3d_progress))) if self._state.view_3d_enabled else 0.0

        def _contains_id(node: Layer, target_id: str) -> bool:
            return node.id == target_id or any(_contains_id(c, target_id) for c in getattr(node, "children", []))

        root_idx = 0
        for i, rlyr in enumerate(doc.layers):
            if _contains_id(rlyr, layer.id):
                root_idx = i
                break
        n_layers = max(1, len(doc.layers))
        explode_k = max(0.0, float(getattr(self._state, "view_3d_explode", 0.0))) * 160.0 * v3d_p
        tf = evaluate_layer_transform(layer, frame)
        z_eff = tf.z + (root_idx - (n_layers - 1) * 0.5) * explode_k

        qtf_2d = self._get_layer_world_qtransform(layer, frame)
        if isinstance(layer, VectorLayer) and not layer.paths and abs(layer.origin_x) < 1e-3 and abs(layer.origin_y) < 1e-3:
            w_c = qtf_2d.map(QPointF(cx, cy))
        elif isinstance(layer, Mesh3DLayer):
            w_c = QPointF(cx + tf.x, cy + tf.y)
        else:
            w_c = qtf_2d.map(self._layer_local_center_offset(layer, frame))
        ax, ay, az = float(w_c.x()), float(w_c.y()), float(z_eff)

        lrx, lry = math.radians(tf.rotate_x), math.radians(tf.rotate_y)
        lcx, lsx = math.cos(lrx), math.sin(lrx)
        lcy, lsy = math.cos(lry), math.sin(lry)
        if not isinstance(layer, Mesh3DLayer) and (abs(tf.rotate_x) > 1e-4 or abs(tf.rotate_y) > 1e-4):
            px0 = layer.origin_x if abs(layer.origin_x) > 1e-3 else cx
            py0 = layer.origin_y if abs(layer.origin_y) > 1e-3 else cy
            piv_x, piv_y = px0 + tf.x, py0 + tf.y
            dx, dy = ax - piv_x, ay - piv_y
            y2 = dy * lcx
            z1 = dy * lsx
            x1 = dx * lcy + z1 * lsy
            z2 = -dx * lsy + z1 * lcy
            ax, ay, az = piv_x + x1, piv_y + y2, z_eff + z2

        cam = evaluate_camera(doc, frame)
        eff_yaw = (cam.yaw_y + (self._state.view_3d_yaw * v3d_p)) if v3d_p > 1e-4 or abs(cam.yaw_y) > 1e-4 else 0.0
        eff_pitch = (cam.pitch_x + (self._state.view_3d_pitch * v3d_p)) if v3d_p > 1e-4 or abs(cam.pitch_x) > 1e-4 else 0.0
        cam_qtf = QTransform()
        cam_qtf.translate(cx, cy)
        cam_qtf.scale(cam.zoom, cam.zoom)
        cam_qtf.rotate(-cam.rotation)
        cam_qtf.translate(-cx - cam.x, -cy - cam.y)

        def _proj_vec(lx: float, ly: float, lz: float) -> QPointF:
            y1 = ly * lcx - lz * lsx
            z1 = ly * lsx + lz * lcx
            x2 = lx * lcy + z1 * lsy
            z2 = -lx * lsy + z1 * lcy
            px, py, _ = project_point_3d(ax + x2, ay + y1, az + z2, cx, cy, eff_yaw, eff_pitch, DEFAULT_FOV)
            return cam_qtf.map(QPointF(px, py))

        rad = 72.0 / max(0.15, float(self._view_zoom))
        o_pt = _proj_vec(0.0, 0.0, 0.0)
        n_seg = 40
        ring_x: list[QPointF] = []
        ring_y: list[QPointF] = []
        ring_z: list[QPointF] = []
        for si in range(n_seg + 1):
            th = (si / float(n_seg)) * math.tau
            ct, st_v = math.cos(th), math.sin(th)
            ring_x.append(_proj_vec(0.0, rad * ct, rad * st_v))
            ring_y.append(_proj_vec(rad * ct, 0.0, rad * st_v))
            ring_z.append(_proj_vec(rad * 1.12 * ct, rad * 1.12 * st_v, 0.0))

        return {
            "layer": layer,
            "origin": o_pt,
            "radius": rad,
            "rings": {"x": ring_x, "y": ring_y, "z": ring_z},
        }

    def _hit_test_3d_rotate_rings(self, stage_pt: Vec2 | None) -> str | None:
        if stage_pt is None:
            return None
        geom = self._get_3d_rotate_rings_geometry()
        if geom is None:
            return None
        tol = 10.0 / max(0.15, float(self._view_zoom))
        best_d = tol
        best_ax: str | None = None
        sx, sy = float(stage_pt.x), float(stage_pt.y)
        for key in ("z", "x", "y"):
            pts = geom["rings"][key]
            for i in range(len(pts) - 1):
                p0, p1 = pts[i], pts[i + 1]
                vx, vy = p1.x() - p0.x(), p1.y() - p0.y()
                l2 = vx * vx + vy * vy
                if l2 < 1e-6:
                    continue
                t = max(0.0, min(1.0, ((sx - p0.x()) * vx + (sy - p0.y()) * vy) / l2))
                d = math.hypot(sx - (p0.x() + t * vx), sy - (p0.y() + t * vy))
                if d <= best_d:
                    best_d = d
                    best_ax = key
        if best_ax is not None:
            return best_ax
        o_pt: QPointF = geom["origin"]
        if math.hypot(sx - o_pt.x(), sy - o_pt.y()) <= geom["radius"] * 1.18:
            return "free"
        return None

    def _hit_test_3d_axis_gizmo(self, stage_pt: Vec2 | None) -> dict | None:
        if stage_pt is None:
            return None
        geom = self._get_3d_axis_gizmo_geometry()
        if geom is None:
            return None
        o_pt: QPointF = geom["origin"]
        tol = 12.0 / max(0.1, self._view_zoom)
        best_dist = tol
        best_res: dict | None = None
        for key in ("z", "x", "y"):
            ax = geom["axes"][key]
            tip: QPointF = ax["tip"]
            vx, vy = tip.x() - o_pt.x(), tip.y() - o_pt.y()
            l2 = vx * vx + vy * vy
            if l2 < 4.0:
                continue
            t = max(0.15, min(1.12, ((stage_pt.x - o_pt.x()) * vx + (stage_pt.y - o_pt.y()) * vy) / l2))
            px, py = o_pt.x() + t * vx, o_pt.y() + t * vy
            d = math.hypot(stage_pt.x - px, stage_pt.y - py)
            if d <= best_dist:
                best_dist = d
                best_res = {"axis": key, "layer": geom["layer"], "dir2d": ax["dir2d"], "scale": ax["scale"]}
        return best_res

    def _update_3d_axis_drag(self, stage_pt: Vec2) -> None:
        drag = self._gizmo_3d_drag
        if drag is None:
            return
        lyr = self._state.doc.find_layer(drag["layer_id"])
        if lyr is None or lyr.locked:
            return
        ux, uy = drag["dir2d"]
        proj_px = (stage_pt.x - self._drag_start_stage.x) * ux + (stage_pt.y - self._drag_start_stage.y) * uy
        new_val = float(drag["start_val"]) + proj_px * float(drag["scale"])
        axis = drag["axis"]
        tf_now = evaluate_layer_transform(lyr, float(self._state.current_frame))
        ctrl_off = bool(QApplication.keyboardModifiers() & Qt.KeyboardModifier.ControlModifier)
        nx, ny, nz = tf_now.x, tf_now.y, tf_now.z
        if axis == "x":
            nx, _, _ = self._snap_3d_layer_move(lyr, new_val, ny, nz, snap_x=True, snap_y=False, snap_z=False, disabled=ctrl_off)
            new_val = nx
        elif axis == "y":
            _, ny, _ = self._snap_3d_layer_move(lyr, nx, new_val, nz, snap_x=False, snap_y=True, snap_z=False, disabled=ctrl_off)
            new_val = ny
        elif axis == "z":
            _, _, nz = self._snap_3d_layer_move(lyr, nx, ny, new_val, snap_x=False, snap_y=False, snap_z=True, disabled=ctrl_off)
            new_val = nz
        drag["cur_val"] = new_val
        self._state.set_layer_property_keyframe(lyr, axis, new_val, emit_dirty=False)
        self._hud_text = f"3D {axis.upper()}: {new_val:.1f}"
        self._scene_rev += 1
        self._state.live_transform_changed.emit()
        self.update()


class Scene3DTool(BaseViewportTool):
    """Handles 3D Scene tools (Move/Z-Depth, Add 3D Mesh, Extrude 3D, 3D Rotate, 3D Orbit)."""

    handled_tools = (
        ToolType.SCENE3D_ADD_MESH,
        ToolType.SCENE3D_EXTRUDE,
        ToolType.SCENE3D_SELECT,
        ToolType.SCENE3D_ROTATE,
        ToolType.SCENE3D_ORBIT,
    )

    def on_hover(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        if tool == ToolType.SCENE3D_ROTATE:
            vp = self._vp
            new_ax = vp._hit_test_3d_rotate_rings(stage_pt)
            if new_ax != getattr(vp, "_rot3d_hover_axis", None):
                vp._rot3d_hover_axis = new_ax
                vp.update()
            if new_ax is not None:
                vp.setCursor(Qt.CursorShape.OpenHandCursor)
                return True
        return False

    def on_press(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        frame = float(self.state.current_frame)
        if tool == ToolType.SCENE3D_ORBIT:
            vp._begin_3d_orbit(event.position())
            return True

        if tool == ToolType.SCENE3D_ROTATE:
            layer = self.state.get_selected_layer()
            if layer is not None and not layer.locked:
                ax_hit = vp._hit_test_3d_rotate_rings(stage_pt) or "free"
                vp._rot3d_active_axis = ax_hit
                geom = vp._get_3d_rotate_rings_geometry()
                vp._rot3d_origin = geom["origin"] if geom is not None else QPointF(stage_pt.x, stage_pt.y)
                vp._rot3d_prev_ang = math.atan2(stage_pt.y - vp._rot3d_origin.y(), stage_pt.x - vp._rot3d_origin.x())
            return True

        if tool == ToolType.SCENE3D_ADD_MESH:
            self.state.add_primitive_mesh3d_layer(
                getattr(self.state, "mesh3d_active_kind", "house"),
                x=stage_pt.x,
                y=stage_pt.y,
            )
            vp._set_dragging(False)
            return True

        if tool == ToolType.SCENE3D_EXTRUDE:
            layer = self.state.get_selected_layer()
            if layer is not None and not isinstance(layer, Mesh3DLayer) and not layer.locked:
                ex_d = float(getattr(layer, "extrude_3d_depth", 0.0) or 0.0)
                if isinstance(layer, VectorLayer) and getattr(layer, "vector_3d_mode", "none") == "extrude":
                    ex_d = max(ex_d, float(getattr(layer, "vector_3d_depth", 0.0) or 0.0))
                vp._extrude3d_start_depth = ex_d
            return True

        if tool == ToolType.SCENE3D_SELECT:
            layer = self.state.get_selected_layer()
            if layer is not None and not layer.locked:
                ltf = evaluate_layer_transform(layer, frame)
                vp._scene3d_sel_start = (ltf.x, ltf.y, ltf.z)
            return True

        return False

    def on_move(self, event: QMouseEvent, stage_pt: Vec2, delta_stage: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.SCENE3D_ORBIT:
            vp._step_3d_orbit(event.position())
            return True

        if tool == ToolType.SCENE3D_ROTATE:
            layer = self.state.get_selected_layer()
            if layer is not None and not layer.locked:
                tf = evaluate_layer_transform(layer, float(self.state.current_frame))
                ax_mode = getattr(vp, "_rot3d_active_axis", "free")
                if event.modifiers() & Qt.KeyboardModifier.AltModifier:
                    fac = max(0.2, min(4.0, 1.0 - delta_stage.y * 0.005))
                    self.state.set_layer_property_keyframe(layer, "scale_x", tf.scale_x * fac, emit_dirty=False)
                    self.state.set_layer_property_keyframe(layer, "scale_y", tf.scale_y * fac, emit_dirty=False)
                    vp._hud_text = f"3D Scale  X: {tf.scale_x * fac * 100:.0f}%"
                elif ax_mode == "z":
                    o_pt = getattr(vp, "_rot3d_origin", QPointF(stage_pt.x, stage_pt.y))
                    cur_ang = math.atan2(stage_pt.y - o_pt.y(), stage_pt.x - o_pt.x())
                    prev_ang = getattr(vp, "_rot3d_prev_ang", cur_ang)
                    d_deg = math.degrees(cur_ang - prev_ang)
                    if d_deg > 180.0:
                        d_deg -= 360.0
                    elif d_deg < -180.0:
                        d_deg += 360.0
                    vp._rot3d_prev_ang = cur_ang
                    new_rz = tf.rotation + d_deg
                    self.state.set_layer_property_keyframe(layer, "rotation", new_rz, emit_dirty=False)
                    vp._hud_text = f"3D Rotate [Z Roll]  Angle: {new_rz:.1f}°"
                elif ax_mode == "x":
                    new_rx = tf.rotate_x - delta_stage.y * 0.45
                    self.state.set_layer_property_keyframe(layer, "rotate_x", new_rx, emit_dirty=False)
                    vp._hud_text = f"3D Rotate [X Only]  RotX: {new_rx:.1f}°"
                elif ax_mode == "y":
                    new_ry = tf.rotate_y + delta_stage.x * 0.45
                    self.state.set_layer_property_keyframe(layer, "rotate_y", new_ry, emit_dirty=False)
                    vp._hud_text = f"3D Rotate [Y Only]  RotY: {new_ry:.1f}°"
                else:
                    new_ry = tf.rotate_y + delta_stage.x * 0.45
                    new_rx = tf.rotate_x - delta_stage.y * 0.45
                    self.state.set_layer_property_keyframe(layer, "rotate_y", new_ry, emit_dirty=False)
                    self.state.set_layer_property_keyframe(layer, "rotate_x", new_rx, emit_dirty=False)
                    vp._hud_text = f"3D Rotate [Free]  RotX: {new_rx:.1f}°  RotY: {new_ry:.1f}°"
                vp._scene_rev += 1
                self.state.live_transform_changed.emit()
                vp.update()
            return True

        if tool == ToolType.SCENE3D_EXTRUDE:
            layer = self.state.get_selected_layer()
            if layer is not None and not isinstance(layer, Mesh3DLayer) and not layer.locked:
                base_d = getattr(vp, "_extrude3d_start_depth", 0.0)
                dy_total = stage_pt.y - vp._drag_start_stage.y
                new_d = round(max(0.0, min(500.0, base_d - dy_total * 0.4)), 1)
                layer.extrude_3d_depth = new_d
                if isinstance(layer, VectorLayer):
                    layer.vector_3d_mode = "extrude" if new_d > 0.2 else "none"
                    layer.vector_3d_depth = new_d
                vp._hud_text = f"Thick Z: {new_d:.1f} px"
                vp._scene_rev += 1
                vp.update()
            return True

        if tool == ToolType.SCENE3D_SELECT:
            layer = self.state.get_selected_layer()
            if layer is not None and not layer.locked and hasattr(vp, "_scene3d_sel_start"):
                sx0, sy0, sz0 = vp._scene3d_sel_start
                dx_tot = stage_pt.x - vp._drag_start_stage.x
                dy_tot = stage_pt.y - vp._drag_start_stage.y
                ctrl_off = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
                if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                    raw_z = round(sz0 - dy_tot * 1.2, 1)
                    _, _, snap_z = vp._snap_3d_layer_move(
                        layer, sx0, sy0, raw_z, snap_x=False, snap_y=False, snap_z=True, disabled=ctrl_off
                    )
                    self.state.set_layer_property_keyframe(layer, "z", snap_z, emit_dirty=False)
                    vp._hud_text = f"3D Z: {snap_z:.1f}"
                else:
                    snap_x, snap_y, _ = vp._snap_3d_layer_move(
                        layer, round(sx0 + dx_tot, 1), round(sy0 + dy_tot, 1), sz0,
                        snap_x=True, snap_y=True, snap_z=False, disabled=ctrl_off,
                    )
                    self.state.set_layer_property_keyframe(layer, "x", snap_x, emit_dirty=False)
                    self.state.set_layer_property_keyframe(layer, "y", snap_y, emit_dirty=False)
                    vp._hud_text = f"3D Move  X: {snap_x:.1f}  Y: {snap_y:.1f}"
                vp._scene_rev += 1
                self.state.live_transform_changed.emit()
                vp.update()
            return True

        return False

    def on_release(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        if tool == ToolType.SCENE3D_ORBIT:
            self._vp._end_3d_orbit()
            return False
        if tool in (ToolType.SCENE3D_ROTATE, ToolType.SCENE3D_EXTRUDE, ToolType.SCENE3D_SELECT):
            if tool == ToolType.SCENE3D_ROTATE:
                self._vp._rot3d_active_axis = None
            elif tool == ToolType.SCENE3D_SELECT:
                self._vp._scene3d_sel_start = None
            self.state.scene_dirty.emit()
        return False
