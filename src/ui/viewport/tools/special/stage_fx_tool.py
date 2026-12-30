"""Special stage effects viewport tools (Stage Light Spotlight & Wind Field)."""

from __future__ import annotations

import math

from PySide6.QtCore import Qt
from PySide6.QtGui import QMouseEvent

from src.core.interpolation.evaluator import evaluate_layer_transform, evaluate_track
from src.core.math.vec2 import Vec2
from src.core.model.keyframes import Keyframe, KeyframeTrack
from src.core.model.layers import Layer, LightLayer, WindLayer
from src.core.model.types import InterpolationType, ToolType
from src.ui.viewport.tools.base import BaseViewportTool


class StageFxMixin:
    """ViewportWidget mixin owning stage Light discovery and Wind Field press picking."""

    def _find_any_light_layer(self) -> LightLayer | None:
        """Return selected LightLayer if active, else the topmost nested or root LightLayer."""
        sel = self._state.get_selected_layer()
        if isinstance(sel, LightLayer):
            return sel

        def _walk(layers_list: list[Layer]) -> LightLayer | None:
            for item in reversed(layers_list):
                if isinstance(item, LightLayer):
                    return item
                children = getattr(item, "children", None)
                if children:
                    hit = _walk(children)
                    if hit is not None:
                        return hit
            return None

        return _walk(self._state.doc.layers)

    def _press_wind_field(self, event: QMouseEvent, stage_pt: Vec2) -> None:
        fr = float(self._state.current_frame)
        picked_w: WindLayer | None = None
        sel_l = self._state.get_selected_layer()
        if isinstance(sel_l, WindLayer):
            tf_s = evaluate_layer_transform(sel_l, fr)
            r_s = max(48.0, float(getattr(sel_l, "wind_radius", 280.0)))
            if stage_pt.distance_to(Vec2(tf_s.x, tf_s.y)) <= max(r_s, 60.0) or (
                event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier)
            ):
                picked_w = sel_l
        if picked_w is None:
            def _walk_w(ls: list[Layer]):
                for it in ls:
                    if isinstance(it, WindLayer) and it.visible:
                        yield it
                    if getattr(it, "children", None):
                        yield from _walk_w(it.children)

            best_wd = 1e9
            for wl in _walk_w(self._state.doc.layers):
                wtf = evaluate_layer_transform(wl, fr)
                d_w = stage_pt.distance_to(Vec2(wtf.x, wtf.y))
                r_w = max(48.0, float(getattr(wl, "wind_radius", 280.0)))
                if d_w <= max(r_w, 60.0) and d_w < best_wd:
                    best_wd = d_w
                    picked_w = wl
        if picked_w is None:
            picked_w = self._state.add_wind_layer(x=stage_pt.x, y=stage_pt.y, angle=0.0, strength=45.0, radius=260.0)
            self._wind_drag_mode = "aim"
        else:
            self._state.select_layer(picked_w.id)
            wtf = evaluate_layer_transform(picked_w, fr)
            d_center = stage_pt.distance_to(Vec2(wtf.x, wtf.y))
            if event.modifiers() & Qt.KeyboardModifier.AltModifier:
                self._wind_drag_mode = "radius"
            elif (event.modifiers() & Qt.KeyboardModifier.ControlModifier) or d_center <= (22.0 / max(0.2, self._view_zoom)):
                self._wind_drag_mode = "move"
                self._wind_start_xy = (wtf.x, wtf.y)
            else:
                self._wind_drag_mode = "aim"
        self._wind_drag_layer_id = picked_w.id
        self.update()


class StageFxTool(BaseViewportTool):
    """Handles Stage Light (spotlight position/aim) and Wind Field (directional flow) tools."""

    handled_tools = (
        ToolType.LIGHT,
        ToolType.WIND_FIELD,
    )

    @staticmethod
    def _set_wind_track(layer: WindLayer, attr: str, val: float, fr: int) -> None:
        old_base = float(getattr(layer, attr, val))
        setattr(layer, attr, float(val))
        trk = layer.tracks.get(attr)
        if trk is None:
            trk = KeyframeTrack(attr, old_base)
            layer.tracks[attr] = trk
        if fr == 0:
            trk.default_value = float(val)
        else:
            if not trk.keyframes:
                trk.set_keyframe(0, old_base)
            kf = next((k for k in trk.keyframes if k.frame == fr), None)
            if kf is not None:
                kf.value = float(val)
            else:
                trk.keyframes.append(Keyframe(frame=fr, value=float(val)))
                trk.keyframes.sort(key=lambda k: k.frame)

    def on_press(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        if tool == ToolType.WIND_FIELD:
            self._vp._press_wind_field(event, stage_pt)
            return True
        return False

    def on_move(self, event: QMouseEvent, stage_pt: Vec2, delta_stage: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.LIGHT:
            lyr = vp._find_any_light_layer()
            if isinstance(lyr, LightLayer):
                fr = int(self.state.current_frame)
                lx = float(evaluate_track(lyr.tracks["light_x"], float(fr))) if "light_x" in lyr.tracks and lyr.tracks["light_x"].keyframes else lyr.light_x
                ly = float(evaluate_track(lyr.tracks["light_y"], float(fr))) if "light_y" in lyr.tracks and lyr.tracks["light_y"].keyframes else lyr.light_y
                if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                    dx, dy = stage_pt.x - lx, stage_pt.y - ly
                    ang = round(math.degrees(math.atan2(-dy, dx)), 1)
                    rad = round(max(40.0, min(900.0, math.hypot(dx, dy) / 0.55)), 1)
                    updates = (("direction_deg", ang), ("radius", rad))
                else:
                    updates = (("light_x", round(stage_pt.x, 1)), ("light_y", round(stage_pt.y, 1)))
                for attr, val in updates:
                    trk = lyr.tracks.get(attr)
                    if fr > 0 or (trk is not None and trk.keyframes):
                        base = getattr(lyr, attr, val)
                        if trk is None:
                            trk = KeyframeTrack(attr, base)
                            lyr.tracks[attr] = trk
                        if fr > 0 and not trk.keyframes:
                            trk.set_keyframe(0, base, InterpolationType.SMOOTH)
                        trk.set_keyframe(fr, val, InterpolationType.SMOOTH)
                    if fr == 0:
                        setattr(lyr, attr, val)
                vp._scene_rev += 1
                self.state.scene_dirty.emit()
                vp.update()
            return True

        if tool == ToolType.WIND_FIELD:
            wl_id = getattr(vp, "_wind_drag_layer_id", None)
            wl = self.state.doc.find_layer(wl_id) if wl_id else self.state.get_selected_layer()
            if isinstance(wl, WindLayer) and not wl.locked:
                fr = int(self.state.current_frame)
                mode = getattr(vp, "_wind_drag_mode", "aim")
                if mode == "move":
                    sx0, sy0 = getattr(vp, "_wind_start_xy", (0.0, 0.0))
                    nx = round(sx0 + (stage_pt.x - vp._drag_start_stage.x), 1)
                    ny = round(sy0 + (stage_pt.y - vp._drag_start_stage.y), 1)
                    self.state.set_layer_property_keyframe(wl, "x", nx, emit_dirty=False)
                    self.state.set_layer_property_keyframe(wl, "y", ny, emit_dirty=False)
                    vp._hud_text = f"Wind Move  X: {nx:.0f}  Y: {ny:.0f}"
                elif mode == "radius":
                    wtf = evaluate_layer_transform(wl, float(fr))
                    rad = round(max(30.0, min(2000.0, stage_pt.distance_to(Vec2(wtf.x, wtf.y)))), 0)
                    self._set_wind_track(wl, "wind_radius", rad, fr)
                    vp._hud_text = f"Wind Radius: {rad:.0f} px"
                else:
                    dx = stage_pt.x - vp._drag_start_stage.x
                    dy = stage_pt.y - vp._drag_start_stage.y
                    ang = math.degrees(math.atan2(-dy, dx))
                    if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                        ang = round(ang / 15.0) * 15.0
                    strength = round(max(0.0, min(200.0, math.hypot(dx, dy) / 1.5)), 1)
                    self._set_wind_track(wl, "wind_angle", round(ang, 1), fr)
                    self._set_wind_track(wl, "wind_strength", strength, fr)
                    vp._hud_text = f"Wind ខ្យល់: {ang:.1f}°  Str: {strength:.1f}"
                vp._scene_rev += 1
                vp._clear_frame_lru_cache()
                self.state.scene_dirty.emit()
                vp.update()
            return True

        return False

    def on_release(self, event: QMouseEvent, stage_pt: Vec2, tool: ToolType) -> bool:
        vp = self._vp
        if tool == ToolType.LIGHT:
            self.state.scene_dirty.emit()
            return False
        if tool == ToolType.WIND_FIELD:
            vp._wind_drag_layer_id = None
            vp._scene_rev += 1
            vp._clear_frame_lru_cache()
            self.state.selection_changed.emit()
        return False
