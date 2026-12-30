"""2D & 3D Camera viewport navigation tools and focus-on-layer mixin."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QMouseEvent

from src.core.interpolation.evaluator import evaluate_camera, evaluate_layer_transform
from src.core.math.proj3d import DEFAULT_FOV, project_point_3d
from src.core.math.vec2 import Vec2
from src.core.model.layers import Layer, VectorLayer
from src.core.model.types import ToolType
from src.ui.viewport.tools.base import BaseViewportTool


class CameraToolMixin:
    """ViewportWidget mixin owning 2D/3D camera layer-focus helper."""

    def focus_camera_on_layer(self, layer: Layer | None = None, auto_zoom: bool = True) -> bool:
        """Center and optionally frame the 3D camera onto `layer` (or the selected layer)."""
        if layer is None:
            layer = self._state.get_selected_layer()
        if layer is None:
            return False
        doc = self._state.doc
        frame = float(self._state.current_frame)
        cx, cy = doc.width / 2.0, doc.height / 2.0
        qtf = self._get_layer_world_qtransform(layer, frame)
        tf = evaluate_layer_transform(layer, frame)
        bounds: QRectF | None = None
        if isinstance(layer, VectorLayer) and layer.paths:
            for vp in layer.paths:
                if int(frame + 1e-6) < getattr(vp, "start_frame", 0) or not vp.points:
                    continue
                qp = self._build_animated_local_qpath(layer, vp, frame)
                if not qp.isEmpty():
                    r = qtf.map(qp).boundingRect()
                    bounds = r if bounds is None else bounds.united(r)
        if bounds is not None and not bounds.isEmpty():
            tx, ty = bounds.center().x(), bounds.center().y()
            bw, bh = max(20.0, bounds.width()), max(20.0, bounds.height())
        else:
            origin_pt = qtf.map(QPointF(float(getattr(layer, "origin_x", 0.0)), float(getattr(layer, "origin_y", 0.0))))
            tx, ty = origin_pt.x(), origin_pt.y()
            bw, bh = 220.0, 220.0
        cam = evaluate_camera(doc, frame)
        px, py, _ = project_point_3d(tx, ty, float(tf.z), cx, cy, cam.yaw_y, cam.pitch_x, DEFAULT_FOV)
        own_tx = self._state.begin_undo_transaction(f"Focus Camera on {layer.name}")
        self._state.set_camera_property_keyframe("x", px - cx, emit_dirty=False)
        self._state.set_camera_property_keyframe("y", py - cy, emit_dirty=False)
        if auto_zoom:
            fit_zoom = max(0.35, min(3.5, min((doc.width * 0.55) / bw, (doc.height * 0.55) / bh)))
            self._state.set_camera_property_keyframe("zoom", fit_zoom, emit_dirty=False)
        if own_tx:
            self._state.commit_undo_transaction()
        self._hud_text = f"Focused Camera: {layer.name}"
        self._scene_rev += 1
        self._state.scene_dirty.emit()
        self.update()
        return True


class CameraTool(BaseViewportTool):
    """Handles 2D/3D Camera tools (Track, Zoom, Roll, Pan/Tilt, Orbit, Dolly, Focus, Fly)."""

    handled_tools = (
        ToolType.CAMERA,
        ToolType.ZOOM_CAMERA,
        ToolType.ROLL_CAMERA,
        ToolType.PANTILT_CAMERA,
        ToolType.ORBIT_CAMERA,
        ToolType.DOLLY_CAMERA,
        ToolType.FOCUS_CAMERA,
        ToolType.FLY_CAMERA,
    )

    def on_press(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.FOCUS_CAMERA:
            hit = vp._pick_layer_at(stage_pt)
            if hit is not None:
                self.state.select_layer(hit.id)
                vp.focus_camera_on_layer(hit, auto_zoom=True)
            elif self.state.get_selected_layer() is not None and not (event.modifiers() & Qt.KeyboardModifier.AltModifier):
                vp._hud_text = "Drag to orbit 3D camera around view (click a layer to focus)"
            vp.update()
            return True
        return False

    def on_move(self, event: QMouseEvent, stage_pt: Vec2, delta_stage: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        cam = evaluate_camera(self.state.doc, float(self.state.current_frame))
        if tool == ToolType.PANTILT_CAMERA:
            axis_mode = str(getattr(self.state, "camera_orbit_axis", "free"))
            if axis_mode == "pan":
                self.state.set_camera_property_keyframe("x", cam.x - delta_stage.x / max(0.1, cam.zoom), emit_dirty=False)
                self.state.set_camera_property_keyframe("y", cam.y - delta_stage.y / max(0.1, cam.zoom), emit_dirty=False)
                vp._hud_text = f"Pan/Tilt Move  X: {cam.x:.0f}  Y: {cam.y:.0f}"
            elif axis_mode == "roll":
                new_rot = cam.rotation + delta_stage.x * 0.25
                self.state.set_camera_property_keyframe("rotation", new_rot, emit_dirty=False)
                vp._hud_text = f"Pan/Tilt Roll  Z: {new_rot:.1f}°"
            else:
                new_yaw = cam.yaw_y if axis_mode == "x" else ((cam.yaw_y + delta_stage.x * 0.25 + 180.0) % 360.0) - 180.0
                new_pitch = cam.pitch_x if axis_mode == "y" else max(-89.0, min(89.0, cam.pitch_x + delta_stage.y * 0.20))
                if axis_mode != "x":
                    self.state.set_camera_property_keyframe("yaw_y", new_yaw, emit_dirty=False)
                if axis_mode != "y":
                    self.state.set_camera_property_keyframe("pitch_x", new_pitch, emit_dirty=False)
                vp._hud_text = f"Pan/Tilt Cam  Yaw: {new_yaw:.1f}°  Pitch: {new_pitch:.1f}°"
        elif tool == ToolType.ORBIT_CAMERA:
            axis_mode = str(getattr(self.state, "camera_orbit_axis", "free"))
            if (event.modifiers() & Qt.KeyboardModifier.ShiftModifier) or axis_mode == "pan":
                self.state.set_camera_property_keyframe("x", cam.x - delta_stage.x / max(0.1, cam.zoom), emit_dirty=False)
                self.state.set_camera_property_keyframe("y", cam.y - delta_stage.y / max(0.1, cam.zoom), emit_dirty=False)
                vp._hud_text = f"Orbit Cam Pan  X: {cam.x:.0f}  Y: {cam.y:.0f}"
            elif event.modifiers() & Qt.KeyboardModifier.AltModifier:
                new_zoom = max(0.05, min(100.0, cam.zoom * (1.0 - delta_stage.y * 0.005)))
                self.state.set_camera_property_keyframe("zoom", new_zoom, emit_dirty=False)
                vp._hud_text = f"Orbit Cam Zoom: {new_zoom:.2f}x"
            elif axis_mode == "roll":
                new_rot = cam.rotation + delta_stage.x * 0.25
                self.state.set_camera_property_keyframe("rotation", new_rot, emit_dirty=False)
                vp._hud_text = f"3D Orbit Roll  Z: {new_rot:.1f}°"
            else:
                new_yaw = cam.yaw_y if axis_mode == "x" else ((cam.yaw_y + delta_stage.x * 0.28 + 180.0) % 360.0) - 180.0
                new_pitch = cam.pitch_x if axis_mode == "y" else max(-89.0, min(89.0, cam.pitch_x + delta_stage.y * 0.25))
                if axis_mode != "x":
                    self.state.set_camera_property_keyframe("yaw_y", new_yaw, emit_dirty=False)
                if axis_mode != "y":
                    self.state.set_camera_property_keyframe("pitch_x", new_pitch, emit_dirty=False)
                vp._hud_text = f"3D Orbit Cam  Yaw: {new_yaw:.1f}°  Pitch: {new_pitch:.1f}°"
        elif tool == ToolType.DOLLY_CAMERA:
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                self.state.set_camera_property_keyframe("x", cam.x - delta_stage.x / max(0.1, cam.zoom), emit_dirty=False)
                self.state.set_camera_property_keyframe("y", cam.y - delta_stage.y / max(0.1, cam.zoom), emit_dirty=False)
                vp._hud_text = f"Dolly Strafe  X: {cam.x:.0f}  Y: {cam.y:.0f}"
            else:
                new_zoom = max(0.05, min(100.0, cam.zoom * (1.0 - delta_stage.y * 0.006)))
                self.state.set_camera_property_keyframe("zoom", new_zoom, emit_dirty=False)
                vp._hud_text = f"3D Dolly Depth: {new_zoom:.2f}x"
        elif tool == ToolType.FOCUS_CAMERA:
            if event.modifiers() & Qt.KeyboardModifier.AltModifier:
                new_zoom = max(0.05, min(100.0, cam.zoom * (1.0 - delta_stage.y * 0.005)))
                self.state.set_camera_property_keyframe("zoom", new_zoom, emit_dirty=False)
                vp._hud_text = f"Focus Zoom: {new_zoom:.2f}x"
            else:
                new_yaw = ((cam.yaw_y + delta_stage.x * 0.28 + 180.0) % 360.0) - 180.0
                new_pitch = max(-89.0, min(89.0, cam.pitch_x + delta_stage.y * 0.25))
                self.state.set_camera_property_keyframe("yaw_y", new_yaw, emit_dirty=False)
                self.state.set_camera_property_keyframe("pitch_x", new_pitch, emit_dirty=False)
                vp._hud_text = f"Focus Orbit  Yaw: {new_yaw:.1f}°  Pitch: {new_pitch:.1f}°"
        elif tool == ToolType.FLY_CAMERA:
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                self.state.set_camera_property_keyframe("x", cam.x - delta_stage.x / max(0.1, cam.zoom), emit_dirty=False)
                self.state.set_camera_property_keyframe("y", cam.y - delta_stage.y / max(0.1, cam.zoom), emit_dirty=False)
                vp._hud_text = f"3D Fly Elevate  X: {cam.x:.0f}  Y: {cam.y:.0f}"
            else:
                new_yaw = ((cam.yaw_y + delta_stage.x * 0.22 + 180.0) % 360.0) - 180.0
                new_zoom = max(0.05, min(100.0, cam.zoom * (1.0 - delta_stage.y * 0.005)))
                self.state.set_camera_property_keyframe("yaw_y", new_yaw, emit_dirty=False)
                self.state.set_camera_property_keyframe("zoom", new_zoom, emit_dirty=False)
                vp._hud_text = f"3D Fly  Yaw: {new_yaw:.1f}°  Zoom: {new_zoom:.2f}x"
        elif tool == ToolType.ROLL_CAMERA:
            self.state.set_camera_property_keyframe("rotation", cam.rotation + delta_stage.x * 0.25, emit_dirty=False)
        elif tool == ToolType.ZOOM_CAMERA:
            self.state.set_camera_property_keyframe("zoom", max(0.001, min(1000.0, cam.zoom * (1.0 - delta_stage.y * 0.004))), emit_dirty=False)
        else:
            if event.modifiers() & Qt.KeyboardModifier.AltModifier:
                new_zoom = max(0.05, min(100.0, cam.zoom * (1.0 - delta_stage.y * 0.004)))
                self.state.set_camera_property_keyframe("zoom", new_zoom, emit_dirty=False)
                vp._hud_text = f"Camera Dolly Zoom: {new_zoom:.2f}x"
            else:
                dx_c, dy_c = delta_stage.x, delta_stage.y
                if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                    tot = stage_pt - vp._drag_start_stage
                    if abs(tot.x) >= abs(tot.y):
                        dy_c = 0.0
                    else:
                        dx_c = 0.0
                self.state.set_camera_property_keyframe("x", cam.x - dx_c / max(0.1, cam.zoom), emit_dirty=False)
                self.state.set_camera_property_keyframe("y", cam.y - dy_c / max(0.1, cam.zoom), emit_dirty=False)
        vp._scene_rev += 1
        vp.update()
        return True

    def on_release(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        self.state.scene_dirty.emit()
        return False
