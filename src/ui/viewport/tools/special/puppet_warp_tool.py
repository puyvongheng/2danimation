"""Photoshop-style Puppet Warp Mesh & Pin viewport tool and ViewportWidget mixin."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QMouseEvent, QPainter

from src.core.math.vec2 import Vec2
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import BoneLayer, ImageLayer, Layer, PuppetPin, VectorLayer
from src.core.model.types import InterpolationType, ToolType
from src.core.rigging.puppet_warp import (
    build_puppet_mesh_for_layer,
    eval_puppet_pin_state,
    point_in_puppet_mesh,
    unwarp_point_to_puppet_rest,
)
from src.core.rigging.solver import BoneWorldPose, collect_wind_layers_for_target, solve_bone_layer_poses
from src.ui.viewport.tools.base import BaseViewportTool

_UNSET = object()


class PuppetWarpMixin:
    """ViewportWidget mixin owning Puppet Warp mesh creation, pin editing, and overlay hook."""

    def _get_puppet_target_layer(
        self,
        auto_pick_stage_pt: Vec2 | None = None,
        *,
        ensure_mesh: bool = True,
    ) -> Layer | None:
        layer = self._state.get_selected_layer()
        if isinstance(layer, VectorLayer) and getattr(layer, "mesh_enabled", False):
            owner = self._state._find_puppet_mesh_owner(layer.id)
            if owner is not None:
                layer = owner
        if isinstance(layer, BoneLayer):
            if auto_pick_stage_pt is not None:
                picked = self._pick_layer_at(auto_pick_stage_pt)
                if isinstance(picked, (ImageLayer, VectorLayer)) and not getattr(picked, "mesh_enabled", False):
                    self._state.select_layer(picked.id)
                    layer = picked
            if isinstance(layer, BoneLayer):
                resolved, _ = self._state._resolve_puppet_target_and_bone_layer(layer.id)
                if resolved is not None:
                    layer = resolved
        if not isinstance(layer, (ImageLayer, VectorLayer)) or getattr(layer, "mesh_enabled", False):
            if auto_pick_stage_pt is not None:
                picked = self._pick_layer_at(auto_pick_stage_pt)
                if isinstance(picked, (ImageLayer, VectorLayer)) and not getattr(picked, "mesh_enabled", False):
                    self._state.select_layer(picked.id)
                    layer = picked
        if not isinstance(layer, (ImageLayer, VectorLayer)) or getattr(layer, "mesh_enabled", False):
            return None
        if ensure_mesh and (getattr(layer, "puppet_mesh", None) is None or not layer.puppet_mesh.rest_points):
            layer.puppet_mesh = build_puppet_mesh_for_layer(layer)
        if ensure_mesh:
            self._state.ensure_puppet_companion_mesh_layer(layer.id)
        return layer

    def _get_puppet_bone_poses(
        self,
        layer: Layer,
        frame: float,
    ) -> tuple[dict[str, BoneWorldPose] | None, dict[str, BoneWorldPose] | None]:
        bl = self._state._find_enclosing_bone_layer(layer.id)
        if not isinstance(bl, BoneLayer) or not bl.bones:
            return None, None
        rest = solve_bone_layer_poses(bl, frame, use_rest_pose=True)
        w_sc = collect_wind_layers_for_target(self._state.doc.layers, bl.id)
        curr = solve_bone_layer_poses(bl, frame, use_rest_pose=False, wind_layers=w_sc or None)
        return rest, curr

    def rebuild_puppet_mesh(
        self,
        *,
        density: str | None = None,
        expansion: float | None = None,
        mode: str | None = None,
        reset_pins: bool = False,
    ) -> bool:
        """Rebuild the PuppetMesh on the active layer (changing density or expansion non-destructively)."""
        layer = self._get_puppet_target_layer(ensure_mesh=False)
        if layer is None or layer.locked:
            return False
        old_pm = getattr(layer, "puppet_mesh", None)
        use_density = density if density is not None else (old_pm.density if old_pm is not None else "normal")
        use_exp = float(expansion) if expansion is not None else (old_pm.expansion if old_pm is not None else 4.0)
        use_mode = mode if mode is not None else (old_pm.mode if old_pm is not None else "normal")
        use_show = old_pm.show_mesh if old_pm is not None else True
        keep_pins = [] if (reset_pins or old_pm is None) else old_pm.pins

        self._state.begin_undo_transaction("Rebuild Puppet Mesh")
        layer.puppet_mesh = build_puppet_mesh_for_layer(
            layer,
            density=use_density,
            expansion=use_exp,
            mode=use_mode,
            show_mesh=use_show,
            preserve_pins=keep_pins,
        )
        self._state.sync_puppet_companion_mesh_layer(layer.id)
        self._state.commit_undo_transaction()
        self._scene_rev += 1
        self._clear_frame_lru_cache()
        self._state.scene_dirty.emit()
        self._state.selection_changed.emit()
        self.update()
        return True

    def delete_selected_puppet_pin(self) -> bool:
        """Remove currently selected Puppet Warp pin (and its animation tracks)."""
        if self._state.active_tool != ToolType.PUPPET_WARP:
            return False
        pin_id = getattr(self, "_active_puppet_pin_id", None)
        if not pin_id:
            return False
        layer = self._get_puppet_target_layer(ensure_mesh=False)
        pm = getattr(layer, "puppet_mesh", None) if layer is not None else None
        if layer is None or layer.locked or pm is None:
            return False
        idx = next((i for i, p in enumerate(pm.pins) if p.id == pin_id), None)
        if idx is None:
            return False
        self._state.begin_undo_transaction("Delete Puppet Pin")
        pm.pins.pop(idx)
        for suffix in ("x", "y", "rot", "depth"):
            layer.tracks.pop(f"puppet:{pin_id}:{suffix}", None)
        self._active_puppet_pin_id = pm.pins[-1].id if pm.pins else None
        self._state.commit_undo_transaction()
        self._scene_rev += 1
        self._clear_frame_lru_cache()
        self._state.scene_dirty.emit()
        self._state.selection_changed.emit()
        self.update()
        return True

    def reset_puppet_pins(self, *, clear_pins: bool = False) -> bool:
        """Reset all puppet pins back to rest pose (or clear all pins when *clear_pins* is True)."""
        layer = self._get_puppet_target_layer(ensure_mesh=False)
        pm = getattr(layer, "puppet_mesh", None) if layer is not None else None
        if layer is None or layer.locked or pm is None:
            return False
        self._state.begin_undo_transaction("Clear Puppet Pins" if clear_pins else "Reset Puppet Warp")
        if clear_pins:
            for p in pm.pins:
                for suffix in ("x", "y", "rot", "depth"):
                    layer.tracks.pop(f"puppet:{p.id}:{suffix}", None)
            pm.pins.clear()
            self._active_puppet_pin_id = None
        else:
            fr = int(self._state.current_frame)
            for p in pm.pins:
                if fr == 0:
                    p.x = float(p.rest_x)
                    p.y = float(p.rest_y)
                    p.rotation = 0.0
                    p.depth = 0.0
                    for suffix in ("x", "y", "rot", "depth"):
                        layer.tracks.pop(f"puppet:{p.id}:{suffix}", None)
                else:
                    self._set_puppet_track(layer, p, "x", p.rest_x, fr)
                    self._set_puppet_track(layer, p, "y", p.rest_y, fr)
                    self._set_puppet_track(layer, p, "rot", 0.0, fr)
                    self._set_puppet_track(layer, p, "depth", 0.0, fr)
        self._state.commit_undo_transaction()
        self._scene_rev += 1
        self._clear_frame_lru_cache()
        self._state.scene_dirty.emit()
        self._state.selection_changed.emit()
        self.update()
        return True

    @staticmethod
    def _set_puppet_track(layer: Layer, pin: PuppetPin, prop: str, val: float, fr: int) -> None:
        attr_map = {"x": "x", "y": "y", "rot": "rotation", "depth": "depth"}
        attr = attr_map[prop]
        old_val = float(getattr(pin, attr))
        if fr == 0:
            setattr(pin, attr, float(val))
        tname = f"puppet:{pin.id}:{prop}"
        trk = layer.tracks.get(tname)
        if trk is None and (fr > 0 or tname in layer.tracks):
            trk = KeyframeTrack(tname, old_val)
            layer.tracks[tname] = trk
        if trk is not None:
            if fr == 0:
                trk.default_value = float(val)
            elif not trk.keyframes:
                trk.set_keyframe(0, old_val, InterpolationType.SMOOTH)
            if fr > 0 or trk.keyframes:
                trk.set_keyframe(fr, float(val), InterpolationType.SMOOTH)

    def set_puppet_pin_values(
        self,
        pin_id: str,
        *,
        x: float | None = None,
        y: float | None = None,
        rotation: float | None = None,
        depth: float | None = None,
        bound_bone_id: str | None | object = _UNSET,
        emit_dirty: bool = True,
    ) -> bool:
        """Set position/rotation/depth/bound_bone of a PuppetPin (auto-keyframed on frame > 0)."""
        layer = self._get_puppet_target_layer(ensure_mesh=False)
        pm = getattr(layer, "puppet_mesh", None) if layer is not None else None
        if layer is None or layer.locked or pm is None:
            return False
        pin = next((p for p in pm.pins if p.id == pin_id), None)
        if pin is None:
            return False
        fr = int(self._state.current_frame)
        if x is not None:
            self._set_puppet_track(layer, pin, "x", float(x), fr)
        if y is not None:
            self._set_puppet_track(layer, pin, "y", float(y), fr)
        if rotation is not None:
            self._set_puppet_track(layer, pin, "rot", float(rotation), fr)
        if depth is not None:
            self._set_puppet_track(layer, pin, "depth", float(depth), fr)
        if bound_bone_id is not _UNSET:
            pin.bound_bone_id = str(bound_bone_id) if bound_bone_id else None
            if pin.bound_bone_id:
                enclosing = self._state._find_enclosing_bone_layer(layer.id)
                bl = self._state._find_bone_layer_for_layer(layer)
                if bl is not None and enclosing is None:
                    self._state.move_layer_into(layer.id, bl.id)
                layer.bound_bone_id = None
        self._scene_rev += 1
        self._clear_frame_lru_cache()
        if emit_dirty:
            self._state.scene_dirty.emit()
        self.update()
        return True

    def _hit_test_puppet_pin(self, layer: Layer, stage_pt: Vec2, frame: float) -> PuppetPin | None:
        pm = getattr(layer, "puppet_mesh", None)
        if pm is None or not pm.pins:
            return None
        qtf = self._get_layer_world_qtransform(layer, frame)
        rest_poses, curr_poses = self._get_puppet_bone_poses(layer, frame)
        tol = 13.0 / max(0.1, self._view_zoom)
        best_d = tol
        best_pin: PuppetPin | None = None
        for pin in reversed(pm.pins):
            px, py, _, _ = eval_puppet_pin_state(layer, pin, frame, rest_poses=rest_poses, curr_poses=curr_poses)
            wp = qtf.map(QPointF(px, py))
            d = math.hypot(stage_pt.x - wp.x(), stage_pt.y - wp.y())
            if d <= best_d:
                best_d = d
                best_pin = pin
        return best_pin

    def _draw_puppet_warp_overlay(self, painter: QPainter) -> None:
        self._puppet_overlay.draw_puppet_overlay(painter)


class PuppetWarpTool(BaseViewportTool):
    """Handles Photoshop-style Puppet Warp canvas interaction (drop, drag, rotate pins)."""

    handled_tools = (ToolType.PUPPET_WARP,)

    def on_hover(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        layer = vp._get_puppet_target_layer(ensure_mesh=True)
        if layer is None:
            return False
        frame = float(self.state.current_frame)
        hit_pin = vp._hit_test_puppet_pin(layer, stage_pt, frame)
        new_hov = hit_pin.id if hit_pin is not None else None
        if new_hov != getattr(vp, "_hover_puppet_pin_id", None):
            vp._hover_puppet_pin_id = new_hov
            vp.update()
        if hit_pin is not None:
            vp.setCursor(Qt.CursorShape.PointingHandCursor)
            return True
        vp._apply_tool_cursor()
        return True

    def on_press(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        layer = vp._get_puppet_target_layer(stage_pt, ensure_mesh=True)
        if layer is None or layer.locked or layer.puppet_mesh is None:
            return True
        pm = layer.puppet_mesh
        pm.enabled = True
        frame = float(self.state.current_frame)
        hit_pin = vp._hit_test_puppet_pin(layer, stage_pt, frame)
        rest_poses, curr_poses = vp._get_puppet_bone_poses(layer, frame)
        if hit_pin is not None:
            vp._active_puppet_pin_id = hit_pin.id
            px, py, prot, _ = eval_puppet_pin_state(layer, hit_pin, frame, rest_poses=rest_poses, curr_poses=curr_poses)
            vp._puppet_pin_start = (px, py, prot)
            vp._puppet_drag_mode = "rot" if (event.modifiers() & Qt.KeyboardModifier.AltModifier) else "move"
            self.state.selection_changed.emit()
            vp.update()
            return True

        qtf = vp._get_layer_world_qtransform(layer, frame)
        inv_q, ok = qtf.inverted()
        if not ok:
            return True
        loc_q = inv_q.map(QPointF(stage_pt.x, stage_pt.y))
        loc_v = Vec2(float(loc_q.x()), float(loc_q.y()))

        # Allow clicking inside the mesh (or anywhere on the layer if placing the very first pin)
        if pm.pins and not point_in_puppet_mesh(layer, loc_v, frame, pad=36.0, rest_poses=rest_poses, curr_poses=curr_poses):
            return True

        rx, ry = unwarp_point_to_puppet_rest(layer, loc_v, frame, rest_poses=rest_poses, curr_poses=curr_poses)
        new_pin = PuppetPin(rest_x=rx, rest_y=ry, x=loc_v.x, y=loc_v.y)
        pm.pins.append(new_pin)
        if int(self.state.current_frame) > 0:
            vp.set_puppet_pin_values(new_pin.id, x=loc_v.x, y=loc_v.y, emit_dirty=False)
        vp._active_puppet_pin_id = new_pin.id
        vp._puppet_pin_start = (loc_v.x, loc_v.y, 0.0)
        vp._puppet_drag_mode = "move"
        vp._hud_text = "Pin Added — Drag to Straighten/Warp • Alt+Drag to Rotate • Del to Remove"
        self.state.selection_changed.emit()
        vp.update()
        return True

    def on_move(self, event: QMouseEvent, stage_pt: Vec2, delta_stage: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        layer = vp._get_puppet_target_layer(ensure_mesh=False)
        pin_id = getattr(vp, "_active_puppet_pin_id", None)
        mode = getattr(vp, "_puppet_drag_mode", None)
        if layer is None or layer.locked or not pin_id or not mode:
            return True
        frame = float(self.state.current_frame)
        qtf = vp._get_layer_world_qtransform(layer, frame)
        inv_q, ok = qtf.inverted()
        if not ok:
            return True
        loc_cur = inv_q.map(QPointF(stage_pt.x, stage_pt.y))
        loc_start = inv_q.map(QPointF(vp._drag_start_stage.x, vp._drag_start_stage.y))
        sx0, sy0, _rot0 = getattr(vp, "_puppet_pin_start", (loc_cur.x(), loc_cur.y(), 0.0))

        if mode == "rot":
            ang = math.degrees(math.atan2(loc_cur.y() - sy0, loc_cur.x() - sx0))
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                ang = round(ang / 15.0) * 15.0
            vp.set_puppet_pin_values(pin_id, rotation=round(ang, 1), emit_dirty=False)
            vp._hud_text = f"Pin Rotation: {ang:.1f}°"
        else:
            dx = float(loc_cur.x() - loc_start.x())
            dy = float(loc_cur.y() - loc_start.y())
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                if abs(dx) >= abs(dy):
                    dy = 0.0
                else:
                    dx = 0.0
            nx = round(sx0 + dx, 1)
            ny = round(sy0 + dy, 1)
            vp.set_puppet_pin_values(pin_id, x=nx, y=ny, emit_dirty=False)
            vp._hud_text = f"Puppet Pin  dx: {dx:+.0f}  dy: {dy:+.0f}"
        vp.update()
        return True

    def on_release(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if getattr(vp, "_puppet_drag_mode", None) is not None:
            vp._puppet_drag_mode = None
            vp._scene_rev += 1
            vp._clear_frame_lru_cache()
            self.state.scene_dirty.emit()
            self.state.selection_changed.emit()
        return False
