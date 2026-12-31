"""Vector paths, styling, brushes, booleans, text/presets, and mesh creation."""
from __future__ import annotations

import copy

from src.core.math.vec2 import Vec2
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import BoneLayer
from src.core.model.layers import GroupLayer
from src.core.model.layers import Layer
from src.core.model.layers import VectorLayer
from src.core.model.shapes import VectorPath
from src.core.model.shapes import VectorPoint
from src.core.model.types import InterpolationType
from src.core.model.types import ToolType
from src.state.studio_state.commands import _AddShapeCommand


class VectorOpsMixin:
    """Vector paths, styling, brushes, booleans, text/presets, and mesh creation."""

    def add_shape(self, path: VectorPath) -> None:
        layer = self.ensure_vector_layer()
        if not layer.paths:
            self._align_layer_to_active_camera_plane(layer)
        if isinstance(self.get_selected_layer(), VectorLayer) and self.current_frame > 0 and getattr(path, "start_frame", 0) == 0:
            path.start_frame = self.current_frame
        self.undo_stack.push(_AddShapeCommand(layer, path, self))

    def apply_stroke_width_profile(self, kind: str = "taper_both") -> int:
        """Apply a variable-width stroke profile (uniform, taper_both, taper_end, taper_start, random) to selected layer/path."""
        import math
        import random
        layer = self.get_selected_layer()
        if not isinstance(layer, VectorLayer) or not layer.paths:
            return 0
        paths = (
            [layer.paths[self.selected_path_idx]]
            if (self.selected_path_idx is not None and 0 <= self.selected_path_idx < len(layer.paths))
            else layer.paths
        )
        cnt = 0
        for vp in paths:
            n = len(vp.points)
            if n < 2:
                continue
            for idx, pt in enumerate(vp.points):
                t = idx / max(1, n - 1)
                if kind == "uniform":
                    pt.width = 1.0
                elif kind == "taper_both":
                    pt.width = round(0.10 + 2.10 * math.sin(math.pi * t), 3)
                elif kind == "taper_end":
                    pt.width = round(2.0 - 1.90 * t, 3)
                elif kind == "taper_start":
                    pt.width = round(0.10 + 1.90 * t, 3)
                elif kind == "random":
                    pt.width = round(random.uniform(0.25, 2.2), 3)
                cnt += 1
        if cnt:
            self.scene_dirty.emit()
        return cnt

    def delete_edge_at(self, layer: VectorLayer, path_idx: int, seg_idx: int) -> bool:
        """Remove/hide a stroke edge cleanly without breaking closed filled shapes."""
        if not (0 <= path_idx < len(layer.paths)):
            return False
        vp = layer.paths[path_idx]
        n = len(vp.points)
        if n < 2 or not (0 <= seg_idx < n):
            return False
        if vp.closed and vp.style.fill_enabled:
            return self.toggle_hide_edge(layer, path_idx, seg_idx)
        if vp.closed:
            split = (seg_idx + 1) % n
            vp.points = vp.points[split:] + vp.points[:split]
            vp.closed = False
            vp.style.fill_enabled = False
        else:
            if seg_idx >= n - 1:
                return False
            left_pts = vp.points[: seg_idx + 1]
            right_pts = vp.points[seg_idx + 1 :]
            new_paths: list[VectorPath] = []
            if len(left_pts) >= 2:
                new_paths.append(VectorPath(name=vp.name, points=left_pts, closed=False, style=vp.style))
            if len(right_pts) >= 2:
                new_paths.append(VectorPath(name=f"{vp.name}_2", points=right_pts, closed=False, style=vp.style))
            layer.paths[path_idx : path_idx + 1] = new_paths
        self.scene_dirty.emit()
        return True

    def insert_point_on_segment(self, layer: VectorLayer, path_idx: int, seg_idx: int, t: float = 0.5) -> int | None:
        """Insert a point at parameter `t` on segment `seg_idx` of `layer.paths[path_idx]`, preserving Bezier curvature."""
        if not (0 <= path_idx < len(layer.paths)):
            return None
        vp = layer.paths[path_idx]
        n = len(vp.points)
        max_seg = n if vp.closed else n - 1
        if n < 2 or not (0 <= seg_idx < max_seg):
            return None
        t = max(0.05, min(0.95, float(t)))
        j = (seg_idx + 1) % n
        pa, pb = vp.points[seg_idx], vp.points[j]
        if pa.handle_out is not None or pb.handle_in is not None:
            p0 = pa.pos
            p1 = pa.handle_out if pa.handle_out is not None else pa.pos
            p2 = pb.handle_in if pb.handle_in is not None else pb.pos
            p3 = pb.pos
            q0 = p0 * (1.0 - t) + p1 * t
            q1 = p1 * (1.0 - t) + p2 * t
            q2 = p2 * (1.0 - t) + p3 * t
            r0 = q0 * (1.0 - t) + q1 * t
            r1 = q1 * (1.0 - t) + q2 * t
            s = r0 * (1.0 - t) + r1 * t
            pa.handle_out = q0
            pb.handle_in = q2
            new_pt = VectorPoint(pos=s, handle_in=r0, handle_out=r1, width=(pa.width + pb.width) * 0.5)
        else:
            new_pos = pa.pos * (1.0 - t) + pb.pos * t
            new_pt = VectorPoint(pos=new_pos, width=(pa.width + pb.width) * 0.5)
        if vp.hidden_edges:
            shifted: list[int] = []
            for hs in vp.hidden_edges:
                if hs > seg_idx:
                    shifted.append(hs + 1)
                else:
                    shifted.append(hs)
                    if hs == seg_idx:
                        shifted.append(seg_idx + 1)
            vp.hidden_edges = shifted
        insert_idx = seg_idx + 1
        vp.points.insert(insert_idx, new_pt)
        self.scene_dirty.emit()
        return insert_idx

    def set_shape_style_property(self, layer: VectorLayer, vp: VectorPath, prop: str, value) -> None:
        """Set a VectorPath style property at current_frame (keyframes from current_frame when frame > 0)."""
        tkey = f"{vp.id}:{prop}"
        if isinstance(value, bool):
            val_store = 1.0 if value else 0.0
            interp = InterpolationType.STEP
        else:
            val_store = value
            is_color = isinstance(value, str) and value.startswith("#")
            interp = InterpolationType.SMOOTH if (is_color or not isinstance(value, str)) else InterpolationType.STEP

        def _rest_value():
            if hasattr(vp.style, prop):
                rv = getattr(vp.style, prop)
                return (1.0 if rv else 0.0) if isinstance(rv, bool) else rv
            if prop.startswith("gradient_stop_") and ":" in prop:
                head, field_k = prop.split(":", 1)
                try:
                    idx_s = int(head.split("_")[-1])
                    stops = getattr(vp.style, "gradient_stops", []) or []
                    if 0 <= idx_s < len(stops):
                        return float(stops[idx_s][0]) if field_k == "pos" else str(stops[idx_s][1])
                except Exception:
                    pass
            if prop in ("gradient_p1x", "gradient_p1y") and getattr(vp.style, "gradient_p1", None) is not None:
                return float(vp.style.gradient_p1[0 if prop.endswith("x") else 1])
            if prop in ("gradient_p2x", "gradient_p2y") and getattr(vp.style, "gradient_p2", None) is not None:
                return float(vp.style.gradient_p2[0 if prop.endswith("x") else 1])
            return val_store

        if self.current_frame == 0:
            if hasattr(vp.style, prop):
                setattr(vp.style, prop, value)
            if tkey in layer.point_tracks:
                layer.point_tracks[tkey].default_value = val_store
                layer.point_tracks[tkey].set_keyframe(0, val_store, interp)
        else:
            if tkey not in layer.point_tracks:
                rv = _rest_value()
                layer.point_tracks[tkey] = KeyframeTrack(tkey, rv)
                layer.point_tracks[tkey].set_keyframe(0, rv, interp)
            layer.point_tracks[tkey].set_keyframe(self.current_frame, val_store, interp)

    def apply_color_to_selection(
        self,
        hex_color: str,
        target: str = "fill",
        layer: VectorLayer | None = None,
        path_idx: int | None = None,
    ) -> bool:
        """Apply fill or stroke color to a specific shape, selected shape, or active VectorLayer (keyframed at current_frame)."""
        if target == "stroke":
            self.active_stroke_color = hex_color
            self.active_stroke_mode = "solid"
        else:
            self.active_fill_color = hex_color
            self.active_fill_mode = "solid"
        lyr = layer if layer is not None else self.get_selected_layer()
        if not isinstance(lyr, VectorLayer) or not lyr.paths:
            return False
        if path_idx is not None and 0 <= path_idx < len(lyr.paths):
            targets = [lyr.paths[path_idx]]
        elif self.selected_path_indices:
            targets = [lyr.paths[i] for i in self.selected_path_indices if 0 <= i < len(lyr.paths)] or lyr.paths
        else:
            idx = self.selected_path_idx
            targets = [lyr.paths[idx]] if (idx is not None and 0 <= idx < len(lyr.paths)) else lyr.paths
        own_tx = self.begin_undo_transaction(f"Change {target.title()} Color")
        for vp in targets:
            if target == "stroke":
                vp.style.stroke_enabled = True
                self.set_shape_style_property(lyr, vp, "stroke_color", hex_color)
            else:
                if len(vp.points) >= 3 and not vp.closed:
                    vp.closed = True
                self.set_shape_style_property(lyr, vp, "fill_enabled", True)
                self.set_shape_style_property(lyr, vp, "fill_color", hex_color)
                if vp.style.gradient_enabled or f"{vp.id}:gradient_enabled" in lyr.point_tracks:
                    self.set_shape_style_property(lyr, vp, "gradient_enabled", False)
                    self.set_shape_style_property(lyr, vp, "gradient_color2", hex_color)
                    for idx_s in range(len(getattr(vp.style, "gradient_stops", []) or [])):
                        self.set_shape_style_property(lyr, vp, f"gradient_stop_{idx_s}:color", hex_color)
        if own_tx:
            self.commit_undo_transaction()
        self.scene_dirty.emit()
        return True

    def apply_stroke_width_to_selection(
        self,
        width: float,
        layer: VectorLayer | None = None,
        path_idx: int | None = None,
    ) -> bool:
        """Apply stroke width to selected shape(s) or active VectorLayer and update active default."""
        w = max(0.0, min(200.0, float(width)))
        self.active_stroke_width = w
        lyr = layer if layer is not None else self.get_selected_layer()
        if not isinstance(lyr, VectorLayer) or not lyr.visible or lyr.locked or not lyr.paths:
            return False
        if path_idx is not None and 0 <= path_idx < len(lyr.paths):
            targets = [lyr.paths[path_idx]]
        elif self.selected_path_indices:
            targets = [lyr.paths[i] for i in self.selected_path_indices if 0 <= i < len(lyr.paths)] or lyr.paths
        else:
            idx = self.selected_path_idx
            targets = [lyr.paths[idx]] if (idx is not None and 0 <= idx < len(lyr.paths)) else lyr.paths
        own_tx = self.begin_undo_transaction("Change Stroke Size")
        for vp in targets:
            vp.style.stroke_width = w
            vp.style.stroke_enabled = (w > 0.0)
        if own_tx:
            self.commit_undo_transaction()
        self.scene_dirty.emit()
        return True

    def swap_fill_and_stroke(self) -> None:
        """Swap active fill and stroke colors and apply to selected VectorLayer shapes."""
        self.active_fill_color, self.active_stroke_color = (
            self.active_stroke_color,
            self.active_fill_color,
        )
        self.active_fill_mode, self.active_stroke_mode = (
            getattr(self, "active_stroke_mode", "solid"),
            "solid" if getattr(self, "active_fill_mode", "solid") == "gradient" else getattr(self, "active_fill_mode", "solid"),
        )
        lyr = self.get_selected_layer()
        if isinstance(lyr, VectorLayer) and lyr.paths:
            idx = self.selected_path_idx
            targets = [lyr.paths[idx]] if (idx is not None and 0 <= idx < len(lyr.paths)) else lyr.paths
            own_tx = self.begin_undo_transaction("Swap Fill & Stroke")
            for vp in targets:
                vp.style.fill_color, vp.style.stroke_color = (
                    vp.style.stroke_color,
                    vp.style.fill_color,
                )
                vp.style.fill_enabled, vp.style.stroke_enabled = (
                    vp.style.stroke_enabled,
                    vp.style.fill_enabled,
                )
                vp.style.gradient_enabled = False
            if own_tx:
                self.commit_undo_transaction()
        self.scene_dirty.emit()

    def reset_default_colors(self) -> None:
        """Reset active fill to white and stroke to black (Illustrator 'D' default)."""
        self.active_fill_color = "#ffffff"
        self.active_stroke_color = "#000000"
        lyr = self.get_selected_layer()
        if isinstance(lyr, VectorLayer) and lyr.paths:
            idx = self.selected_path_idx
            targets = [lyr.paths[idx]] if (idx is not None and 0 <= idx < len(lyr.paths)) else lyr.paths
            own_tx = self.begin_undo_transaction("Default Fill & Stroke")
            for vp in targets:
                vp.style.fill_color = "#ffffff"
                vp.style.stroke_color = "#000000"
                vp.style.fill_enabled = True
                vp.style.stroke_enabled = True
                vp.style.gradient_enabled = False
            if own_tx:
                self.commit_undo_transaction()
        self.scene_dirty.emit()

    def set_color_mode_on_selection(self, mode: str, target: str = "fill") -> None:
        """Apply 'solid', 'gradient', or 'none' mode to the active fill/stroke target."""
        if target == "stroke" and mode != "gradient":
            self.active_stroke_mode = mode
        else:
            self.active_fill_mode = mode
        lyr = self.get_selected_layer()
        if isinstance(lyr, VectorLayer) and lyr.paths:
            idx = self.selected_path_idx
            targets = [lyr.paths[idx]] if (idx is not None and 0 <= idx < len(lyr.paths)) else lyr.paths
            own_tx = self.begin_undo_transaction(f"Set {target.title()} {mode.title()}")
            for vp in targets:
                if mode == "none":
                    if target == "stroke":
                        self.set_shape_style_property(lyr, vp, "stroke_enabled", False)
                    else:
                        self.set_shape_style_property(lyr, vp, "fill_enabled", False)
                elif mode == "gradient":
                    self.set_shape_style_property(lyr, vp, "fill_enabled", True)
                    self.set_shape_style_property(lyr, vp, "gradient_enabled", True)
                else:  # solid
                    if target == "stroke":
                        self.set_shape_style_property(lyr, vp, "stroke_enabled", True)
                        self.set_shape_style_property(lyr, vp, "stroke_color", self.active_stroke_color)
                    else:
                        self.set_shape_style_property(lyr, vp, "fill_enabled", True)
                        self.set_shape_style_property(lyr, vp, "gradient_enabled", False)
                        self.set_shape_style_property(lyr, vp, "fill_color", self.active_fill_color)
                        self.set_shape_style_property(lyr, vp, "gradient_color2", self.active_fill_color)
                        for idx_s in range(len(getattr(vp.style, "gradient_stops", []) or [])):
                            self.set_shape_style_property(lyr, vp, f"gradient_stop_{idx_s}:color", self.active_fill_color)
            if own_tx:
                self.commit_undo_transaction()
        self.scene_dirty.emit()

    def toggle_hide_edge(self, layer: VectorLayer, path_idx: int, seg_idx: int) -> bool:
        """Toggle visibility of a single outline segment (Moho Hide Edge — animated with STEP keyframes at frame > 0)."""
        if not (0 <= path_idx < len(layer.paths)):
            return False
        vp = layer.paths[path_idx]
        cur_f = int(self.current_frame)
        trk_key = f"{vp.id}:{seg_idx}:hide_edge"
        if cur_f <= 0:
            if seg_idx in vp.hidden_edges:
                vp.hidden_edges.remove(seg_idx)
                new_val = 0.0
            else:
                vp.hidden_edges.append(seg_idx)
                new_val = 1.0
            if trk_key in layer.point_tracks:
                layer.point_tracks[trk_key].default_value = new_val
                layer.point_tracks[trk_key].set_keyframe(0, new_val, InterpolationType.STEP)
        else:
            from src.core.interpolation.evaluator import evaluate_track
            base_hidden = 1.0 if seg_idx in vp.hidden_edges else 0.0
            tr = layer.point_tracks.get(trk_key)
            if tr is None:
                tr = KeyframeTrack(trk_key, base_hidden)
                tr.set_keyframe(0, base_hidden, InterpolationType.STEP)
                layer.point_tracks[trk_key] = tr
            cur_val = float(evaluate_track(tr, float(cur_f)))
            new_val = 0.0 if cur_val >= 0.5 else 1.0
            tr.set_keyframe(cur_f, new_val, InterpolationType.STEP)
        self.scene_dirty.emit()
        return True

    def set_vector_point_handles(
        self,
        layer: VectorLayer,
        path_idx: int,
        pt_idx: int,
        handle_in: Vec2 | None,
        handle_out: Vec2 | None,
        emit_dirty: bool = True,
    ) -> None:
        """Set Bezier handle_in / handle_out in local coords (keyframed as relative offsets at frame > 0)."""
        if path_idx < 0 or path_idx >= len(layer.paths):
            return
        vpath = layer.paths[path_idx]
        if pt_idx < 0 or pt_idx >= len(vpath.points):
            return
        pt = vpath.points[pt_idx]
        from src.core.interpolation.evaluator import evaluate_track
        f_cur = float(self.current_frame)
        if self.current_frame == 0:
            if handle_in is not None:
                pt.handle_in = handle_in
                dx, dy = handle_in.x - pt.pos.x, handle_in.y - pt.pos.y
                for suf, val in (("hin_dx", dx), ("hin_dy", dy)):
                    k = f"{vpath.id}:{pt_idx}:{suf}"
                    if k in layer.point_tracks:
                        layer.point_tracks[k].default_value = val
            if handle_out is not None:
                pt.handle_out = handle_out
                dx, dy = handle_out.x - pt.pos.x, handle_out.y - pt.pos.y
                for suf, val in (("hout_dx", dx), ("hout_dy", dy)):
                    k = f"{vpath.id}:{pt_idx}:{suf}"
                    if k in layer.point_tracks:
                        layer.point_tracks[k].default_value = val
        else:
            tx = layer.point_tracks.get(f"{vpath.id}:{pt_idx}:x")
            ty = layer.point_tracks.get(f"{vpath.id}:{pt_idx}:y")
            cur_px = float(evaluate_track(tx, f_cur)) if tx is not None else pt.pos.x
            cur_py = float(evaluate_track(ty, f_cur)) if ty is not None else pt.pos.y
            for kind, h_val, rest_h in (("hin", handle_in, pt.handle_in), ("hout", handle_out, pt.handle_out)):
                if h_val is None or rest_h is None:
                    continue
                r_dx, r_dy = rest_h.x - pt.pos.x, rest_h.y - pt.pos.y
                n_dx, n_dy = h_val.x - cur_px, h_val.y - cur_py
                for suf, r_v, n_v in ((f"{kind}_dx", r_dx, n_dx), (f"{kind}_dy", r_dy, n_dy)):
                    key = f"{vpath.id}:{pt_idx}:{suf}"
                    tr = layer.point_tracks.get(key)
                    if tr is None:
                        tr = KeyframeTrack(key, r_v)
                        tr.set_keyframe(0, r_v, InterpolationType.SMOOTH)
                        layer.point_tracks[key] = tr
                    elif not tr.keyframes:
                        tr.set_keyframe(0, r_v, InterpolationType.SMOOTH)
                    tr.set_keyframe(int(self.current_frame), n_v, InterpolationType.SMOOTH)
        if emit_dirty:
            self.scene_dirty.emit()

    def set_vector_point_pos(self, layer: VectorLayer, path_idx: int, pt_idx: int, pos: Vec2, emit_dirty: bool = True) -> None:
        if path_idx < 0 or path_idx >= len(layer.paths):
            return
        vpath = layer.paths[path_idx]
        if pt_idx < 0 or pt_idx >= len(vpath.points):
            return
        pt = vpath.points[pt_idx]
        kx = f"{vpath.id}:{pt_idx}:x"
        ky = f"{vpath.id}:{pt_idx}:y"
        if self.current_frame == 0:
            delta = pos - pt.pos
            pt.pos = pos
            if pt.handle_in is not None:
                pt.handle_in = pt.handle_in + delta
            if pt.handle_out is not None:
                pt.handle_out = pt.handle_out + delta
            if kx in layer.point_tracks:
                layer.point_tracks[kx].default_value = pos.x
            if ky in layer.point_tracks:
                layer.point_tracks[ky].default_value = pos.y
        else:
            if kx not in layer.point_tracks:
                tx = KeyframeTrack(kx, pt.pos.x)
                if self.current_frame > 0:
                    tx.set_keyframe(0, pt.pos.x, InterpolationType.SMOOTH)
                layer.point_tracks[kx] = tx
            if ky not in layer.point_tracks:
                ty = KeyframeTrack(ky, pt.pos.y)
                if self.current_frame > 0:
                    ty.set_keyframe(0, pt.pos.y, InterpolationType.SMOOTH)
                layer.point_tracks[ky] = ty
            if self.current_frame == 0:
                pt.pos = pos
                layer.point_tracks[kx].default_value = pos.x
                layer.point_tracks[ky].default_value = pos.y
            elif not layer.point_tracks[kx].keyframes:
                layer.point_tracks[kx].set_keyframe(0, pt.pos.x, InterpolationType.SMOOTH)
            if self.current_frame > 0 and not layer.point_tracks[ky].keyframes:
                layer.point_tracks[ky].set_keyframe(0, pt.pos.y, InterpolationType.SMOOTH)
            layer.point_tracks[kx].set_keyframe(self.current_frame, pos.x, InterpolationType.SMOOTH)
            layer.point_tracks[ky].set_keyframe(self.current_frame, pos.y, InterpolationType.SMOOTH)
        if emit_dirty:
            self.scene_dirty.emit()

    def set_vector_point_width(
        self,
        layer: VectorLayer,
        path_idx: int,
        pt_idx: int,
        width: float,
        emit_dirty: bool = True,
    ) -> None:
        if path_idx < 0 or path_idx >= len(layer.paths):
            return
        vpath = layer.paths[path_idx]
        if pt_idx < 0 or pt_idx >= len(vpath.points):
            return
        pt = vpath.points[pt_idx]
        w = max(0.03, min(10.0, float(width)))
        kw = f"{vpath.id}:{pt_idx}:width"
        if self.current_frame == 0 and kw not in layer.point_tracks:
            pt.width = w
        else:
            if kw not in layer.point_tracks:
                tr = KeyframeTrack(kw, pt.width)
                tr.set_keyframe(0, pt.width, InterpolationType.SMOOTH)
                layer.point_tracks[kw] = tr
            if self.current_frame == 0:
                pt.width = w
                layer.point_tracks[kw].default_value = w
            layer.point_tracks[kw].set_keyframe(self.current_frame, w, InterpolationType.SMOOTH)
        if emit_dirty:
            self.scene_dirty.emit()

    def reset_vector_to_default(self, layer: VectorLayer, path_idx: int | None = None) -> None:
        paths = [layer.paths[path_idx]] if (path_idx is not None and 0 <= path_idx < len(layer.paths)) else layer.paths
        for vpath in paths:
            for idx, pt in enumerate(vpath.points):
                kx = f"{vpath.id}:{idx}:x"
                ky = f"{vpath.id}:{idx}:y"
                if self.current_frame == 0:
                    layer.point_tracks.pop(kx, None)
                    layer.point_tracks.pop(ky, None)
                else:
                    if kx not in layer.point_tracks:
                        layer.point_tracks[kx] = KeyframeTrack(kx, pt.pos.x)
                    if ky not in layer.point_tracks:
                        layer.point_tracks[ky] = KeyframeTrack(ky, pt.pos.y)
                    layer.point_tracks[kx].set_keyframe(self.current_frame, pt.pos.x, InterpolationType.SMOOTH)
                    layer.point_tracks[ky].set_keyframe(self.current_frame, pt.pos.y, InterpolationType.SMOOTH)
        self.scene_dirty.emit()

    def offset_selected_path(self, offset_px: float = 12.0, sticker_outline: bool = True) -> VectorPath | None:
        """Create an expanded/shrunk Offset Path around the selected VectorLayer path (Sticker Outline)."""
        from src.core.math.vector_ops import offset_vector_path
        lyr = self.get_selected_layer()
        if not isinstance(lyr, VectorLayer) or not lyr.paths:
            return None
        idx = self.selected_path_idx if (self.selected_path_idx is not None and 0 <= self.selected_path_idx < len(lyr.paths)) else 0
        src_p = lyr.paths[idx]
        self.begin_undo_transaction("Offset Path")
        off_p = offset_vector_path(src_p, offset_px)
        if sticker_outline and offset_px > 0:
            off_p.style.fill_enabled = True
            off_p.style.fill_color = "#FFFFFF"
            off_p.style.stroke_enabled = True
            off_p.style.stroke_color = "#1E293B"
            off_p.style.stroke_width = 2.0
            lyr.paths.insert(idx, off_p)
        else:
            lyr.paths.append(off_p)
        self.commit_undo_transaction()
        self.scene_dirty.emit()
        return off_p

    def set_repeat_mode(self, mode: str) -> None:
        lyr = self.get_selected_layer()
        if lyr is None:
            return
        self.begin_undo_transaction(f"Repeat {mode.title()}")
        lyr.repeat_mode = mode
        self.commit_undo_transaction()
        self.selection_changed.emit()
        self.scene_dirty.emit()

    def step_and_repeat(self) -> Layer | None:
        """Duplicate selected layer and apply the last transform delta (Ctrl+Shift+Alt+T)."""
        import copy as _cp
        import uuid as _uuid
        lyr = self.get_selected_layer()
        if lyr is None:
            return None
        self.begin_undo_transaction("Step and Repeat")
        dup = _cp.deepcopy(lyr)
        dup.id = _uuid.uuid4().hex[:8]
        dup.name = f"{lyr.name} (Copy)"
        dx, dy, drot, dsx, dsy = self.last_transform_delta
        for key, dv, is_mul in [
            ("x", dx, False),
            ("y", dy, False),
            ("rotation", drot, False),
            ("scale_x", dsx, True),
            ("scale_y", dsy, True),
        ]:
            tr = dup.tracks.get(key)
            if tr is not None:
                cur = float(tr.default_value or (1.0 if is_mul else 0.0))
                tr.default_value = (cur * dv) if is_mul else (cur + dv)
        self.doc.layers.append(dup)
        self.select_layer(dup.id)
        self.commit_undo_transaction()
        self.document_changed.emit()
        self.scene_dirty.emit()
        return dup

    def apply_symmetry_paths(self, path: VectorPath) -> list[VectorPath]:
        """Generate mirrored / mandala symmetric copies of a VectorPath around stage center."""
        import copy as _cp
        import math as _m
        import uuid as _uuid
        mode = getattr(self, "symmetry_mode", "off")
        if mode == "off":
            return [path]
        cx = self.doc.width * 0.5
        cy = self.doc.height * 0.5

        def _xform_pt(p: Vec2, fn) -> Vec2:
            nx, ny = fn(p.x, p.y)
            return Vec2(nx, ny)

        def _clone(fn) -> VectorPath:
            cp = _cp.deepcopy(path)
            cp.id = _uuid.uuid4().hex[:8]
            for vp in cp.points:
                vp.pos = _xform_pt(vp.pos, fn)
                if vp.handle_in is not None:
                    vp.handle_in = _xform_pt(vp.handle_in, fn)
                if vp.handle_out is not None:
                    vp.handle_out = _xform_pt(vp.handle_out, fn)
            return cp

        out = [path]
        if mode in ("mirror_x", "quad"):
            out.append(_clone(lambda x, y: (2.0 * cx - x, y)))
        if mode in ("mirror_y", "quad"):
            out.append(_clone(lambda x, y: (x, 2.0 * cy - y)))
        if mode == "quad":
            out.append(_clone(lambda x, y: (2.0 * cx - x, 2.0 * cy - y)))
        if mode.startswith("mandala_"):
            n = max(3, int(mode.split("_")[1]))
            for i in range(1, n):
                ang = 2.0 * _m.pi * (i / n)
                ca, sa = _m.cos(ang), _m.sin(ang)
                out.append(_clone(lambda x, y, c=ca, s=sa: (cx + (x - cx) * c - (y - cy) * s, cy + (x - cx) * s + (y - cy) * c)))
        return out

    def move_vector_path(
        self,
        src_layer_id: str,
        src_idx: int,
        tgt_layer_id: str,
        tgt_idx: int | None = None,
        position: str = "above",
    ) -> bool:
        """Reorder a VectorPath up/down inside its VectorLayer or move it to another VectorLayer."""
        src_layer = self.doc.find_layer(src_layer_id)
        tgt_layer = self.doc.find_layer(tgt_layer_id)
        if not isinstance(src_layer, VectorLayer) or not isinstance(tgt_layer, VectorLayer):
            return False
        if src_layer.locked or tgt_layer.locked:
            return False
        if src_idx < 0 or src_idx >= len(src_layer.paths):
            return False
        if src_layer is tgt_layer and tgt_idx is not None and src_idx == tgt_idx:
            return False

        own_tx = self._undo_tx is None
        if own_tx:
            self.begin_undo_transaction("Reorder Vector Shape")

        moved_path = src_layer.paths.pop(src_idx)
        if tgt_idx is None:
            ins_idx = len(tgt_layer.paths) if position != "below" else 0
        else:
            adj_tgt = tgt_idx - 1 if (src_layer is tgt_layer and src_idx < tgt_idx) else tgt_idx
            # Tree shows reversed(paths): visually 'above' = higher index, 'below' = lower index
            ins_idx = adj_tgt + 1 if position == "above" else adj_tgt
        ins_idx = max(0, min(len(tgt_layer.paths), ins_idx))
        tgt_layer.paths.insert(ins_idx, moved_path)

        if own_tx:
            self.commit_undo_transaction()
        self.selected_layer_id = tgt_layer.id
        self.selected_layer_ids = [tgt_layer.id]
        self.selected_path_idx = ins_idx
        self.selection_changed.emit()
        self.document_changed.emit()
        self.scene_dirty.emit()
        return True

    def toggle_selected_path_closed(self, closed: bool | None = None) -> bool:
        """Open (split) or close (weld/join) the active path in the selected VectorLayer."""
        layer = self.get_selected_layer()
        if not isinstance(layer, VectorLayer) or not layer.paths:
            return False
        path = layer.paths[-1]
        new_closed = (not path.closed) if closed is None else bool(closed)
        if path.closed == new_closed:
            return True
        own_tx = self.begin_undo_transaction("Close Path" if new_closed else "Open Path")
        path.closed = new_closed
        if own_tx:
            self.commit_undo_transaction()
        self.scene_dirty.emit()
        return True

    def split_curve_on_selected_layer(self, subdivisions: int = 2) -> int:
        """Subdivide every segment of all paths in the selected VectorLayer for smoother bone bending."""
        from src.core.model.shapes import VectorPoint
        layer = self.get_selected_layer()
        if not isinstance(layer, VectorLayer) or not layer.paths:
            return 0
        sub = max(2, min(8, subdivisions))
        added = 0
        for path in layer.paths:
            pts = path.points
            if len(pts) < 2:
                continue
            new_pts: list[VectorPoint] = []
            seg_count = len(pts) if path.closed else len(pts) - 1
            for i in range(seg_count):
                p0 = pts[i]
                p1 = pts[(i + 1) % len(pts)]
                new_pts.append(p0)
                for s in range(1, sub):
                    t = s / float(sub)
                    pos = p0.pos * (1.0 - t) + p1.pos * t
                    new_pts.append(VectorPoint(pos=pos, width=(p0.width + p1.width) * 0.5))
                    added += 1
            if not path.closed:
                new_pts.append(pts[-1])
            path.points = new_pts
        if added:
            self.scene_dirty.emit()
        return added

    def reorder_selected_shape(self, delta: int) -> bool:
        """Raise (+1 / +inf) or lower (-1 / -inf) the selected shape inside the active VectorLayer."""
        layer = self.get_selected_layer()
        if not isinstance(layer, VectorLayer) or len(layer.paths) < 2:
            return False
        idx = self.selected_path_idx
        if idx is None and self.selected_path_indices:
            idx = self.selected_path_indices[-1]
        if idx is None or not (0 <= idx < len(layer.paths)):
            idx = len(layer.paths) - 1
        new_idx = max(0, min(len(layer.paths) - 1, idx + delta))
        if new_idx == idx:
            return False
        self.begin_undo_transaction("Reorder Shape")
        p = layer.paths.pop(idx)
        layer.paths.insert(new_idx, p)
        self.selected_path_idx = new_idx
        self.selected_path_indices = [new_idx]
        self.commit_undo_transaction()
        self.selection_changed.emit()
        self.scene_dirty.emit()
        return True

    def weld_crossings_on_selected_layer(self) -> int:
        """Detect segment intersections in the selected VectorLayer and insert crossing points."""
        from src.core.model.shapes import VectorPoint
        layer = self.get_selected_layer()
        if not isinstance(layer, VectorLayer) or not layer.paths:
            return 0
        added = 0
        for p_idx, path in enumerate(layer.paths):
            pts = path.points
            n = len(pts)
            if n < 2:
                continue
            segs = [(i, (i + 1) % n) for i in range(n if path.closed else n - 1)]
            for other_idx, other_path in enumerate(layer.paths):
                opts = other_path.points
                on = len(opts)
                if on < 2:
                    continue
                osegs = [(j, (j + 1) % on) for j in range(on if other_path.closed else on - 1)]
                for i0, i1 in segs:
                    a, b = pts[i0].pos, pts[i1].pos
                    for j0, j1 in osegs:
                        if p_idx == other_idx and (j0 in (i0, i1) or j1 in (i0, i1)):
                            continue
                        c, d = opts[j0].pos, opts[j1].pos
                        denom = (b.x - a.x) * (d.y - c.y) - (b.y - a.y) * (d.x - c.x)
                        if abs(denom) < 1e-6:
                            continue
                        t = ((c.x - a.x) * (d.y - c.y) - (c.y - a.y) * (d.x - c.x)) / denom
                        u = ((c.x - a.x) * (b.y - a.y) - (c.y - a.y) * (b.x - a.x)) / denom
                        if 0.05 < t < 0.95 and 0.05 < u < 0.95:
                            ix = a.x + t * (b.x - a.x)
                            iy = a.y + t * (b.y - a.y)
                            pt_pos = Vec2(ix, iy)
                            if all((p.pos - pt_pos).length() > 3.0 for p in pts):
                                pts.insert(i0 + 1, VectorPoint(pos=pt_pos, handle_in=pt_pos, handle_out=pt_pos))
                                added += 1
                                break
                    if added >= 32:
                        break
        if added:
            self.scene_dirty.emit()
        return added

    def boolean_merge_selected_layer(self, op: str = "unite") -> bool:
        """Apply Photoshop/Illustrator Pathfinder boolean ('unite', 'subtract', 'intersect', 'exclude', 'auto')
        across 2+ selected VectorLayers OR 2+ paths inside the selected VectorLayer."""
        from PySide6.QtGui import QPainterPath
        from src.core.model.shapes import VectorPoint

        def _vp_to_qp(vp: VectorPath) -> QPainterPath:
            qp = QPainterPath()
            pts = vp.points
            if not pts:
                return qp
            qp.moveTo(pts[0].pos.x, pts[0].pos.y)
            n = len(pts)
            seg_c = n if vp.closed else n - 1
            for i in range(seg_c):
                p0, p1 = pts[i], pts[(i + 1) % n]
                h_out = p0.handle_out if p0.handle_out is not None else p0.pos
                h_in = p1.handle_in if p1.handle_in is not None else p1.pos
                qp.cubicTo(h_out.x, h_out.y, h_in.x, h_in.y, p1.pos.x, p1.pos.y)
            if vp.closed:
                qp.closeSubpath()
            return qp

        # 1) Multi-layer Pathfinder: 2+ VectorLayers selected in Layers panel / canvas
        sel_vlayers = [l for l in self.get_selected_object_layers() if isinstance(l, VectorLayer) and l.paths]
        if len(sel_vlayers) >= 2:
            # Order bottom-to-top in document paint order so bottom layer is Base
            order_map: dict[str, int] = {}
            def _index_layers(items: list[Layer]) -> None:
                for it in items:
                    order_map[it.id] = len(order_map)
                    if it.children:
                        _index_layers(it.children)
            _index_layers(self.doc.layers)
            sel_vlayers.sort(key=lambda l: order_map.get(l.id, 0))

            frame = float(self.current_frame)
            def _layer_world_qpath(vl: VectorLayer) -> QPainterPath:
                qtf = self._compute_layer_world_qtransform(vl.id, frame)
                acc = QPainterPath()
                for vp in vl.paths:
                    acc = acc.united(qtf.map(_vp_to_qp(vp)))
                return acc

            base_lyr = sel_vlayers[0]
            res = _layer_world_qpath(base_lyr)
            eff_op = "unite" if op == "auto" else op
            for other_lyr in sel_vlayers[1:]:
                nxt = _layer_world_qpath(other_lyr)
                if eff_op == "subtract":
                    res = res.subtracted(nxt)
                elif eff_op in ("intersect", "clip"):
                    res = res.intersected(nxt)
                elif eff_op == "exclude":
                    res = res.united(nxt).subtracted(res.intersected(nxt))
                else:
                    res = res.united(nxt)

            base_qtf = self._compute_layer_world_qtransform(base_lyr.id, frame)
            inv_base, ok_inv = base_qtf.inverted()
            local_res = inv_base.map(res) if ok_inv else res
            polys = local_res.toSubpathPolygons()
            if not polys:
                return False
            base_style = copy.deepcopy(base_lyr.paths[0].style)
            new_paths: list[VectorPath] = []
            for idx, poly in enumerate(polys):
                if len(poly) < 3:
                    continue
                pts = [
                    VectorPoint(pos=Vec2(p.x(), p.y()), handle_in=Vec2(p.x(), p.y()), handle_out=Vec2(p.x(), p.y()))
                    for p in poly
                ]
                if len(pts) > 2 and pts[0].pos.distance_to(pts[-1].pos) < 0.5:
                    pts.pop()
                new_paths.append(VectorPath(name=f"Merged_{idx + 1}", points=pts, closed=True, style=copy.deepcopy(base_style)))
            if not new_paths:
                return False

            own_tx = self.begin_undo_transaction(f"Pathfinder {eff_op.title()} Layers")
            base_lyr.paths = new_paths
            base_lyr.liquid_shapes_enabled = False
            drop_ids = {l.id for l in sel_vlayers[1:]}

            def _prune(items: list[Layer]) -> list[Layer]:
                out_l: list[Layer] = []
                for it in items:
                    if it.id in drop_ids:
                        continue
                    if it.children:
                        it.children = _prune(it.children)
                    out_l.append(it)
                return out_l

            self.doc.layers = _prune(self.doc.layers)
            self.selected_layer_id = base_lyr.id
            self.selected_layer_ids = [base_lyr.id]
            self.selected_path_idx = len(new_paths) - 1
            self.selected_path_indices = list(range(len(new_paths)))
            if own_tx:
                self.commit_undo_transaction()
            self.document_changed.emit()
            self.selection_changed.emit()
            self.scene_dirty.emit()
            return True

        # 2) Single VectorLayer Pathfinder: 2+ shapes inside the selected layer
        layer = self.get_selected_layer()
        if not isinstance(layer, VectorLayer) or len(layer.paths) < 2:
            return False

        valid_sel = sorted({i for i in (getattr(self, "selected_path_indices", []) or []) if 0 <= i < len(layer.paths)})
        if 2 <= len(valid_sel) < len(layer.paths):
            target_indices = valid_sel
        else:
            target_indices = list(range(len(layer.paths)))
        target_set = set(target_indices)

        res = _vp_to_qp(layer.paths[target_indices[0]])
        for idx in target_indices[1:]:
            vp = layer.paths[idx]
            nxt = _vp_to_qp(vp)
            eff_op = (getattr(vp, "liquid_op", "combine") if layer.liquid_shapes_enabled else "unite") if op == "auto" else op
            if eff_op == "subtract":
                res = res.subtracted(nxt)
            elif eff_op in ("intersect", "clip"):
                res = res.intersected(nxt)
            elif eff_op == "exclude":
                res = res.united(nxt).subtracted(res.intersected(nxt))
            else:
                res = res.united(nxt)

        polys = res.toSubpathPolygons()
        if not polys:
            return False
        base_style = layer.paths[target_indices[0]].style
        new_paths: list[VectorPath] = []
        for idx, poly in enumerate(polys):
            if len(poly) < 3:
                continue
            pts = [
                VectorPoint(pos=Vec2(p.x(), p.y()), handle_in=Vec2(p.x(), p.y()), handle_out=Vec2(p.x(), p.y()))
                for p in poly
            ]
            # Remove duplicate closing point if Qt appended start==end
            if len(pts) > 2 and pts[0].pos.distance_to(pts[-1].pos) < 0.5:
                pts.pop()
            new_paths.append(VectorPath(name=f"Merged_{idx + 1}", points=pts, closed=True, style=base_style))
        if not new_paths:
            return False

        own_tx = self.begin_undo_transaction("Merge Shapes")
        orig_count = len(layer.paths)
        insert_at = target_indices[0]
        final_paths: list[VectorPath] = []
        inserted = False
        for i, p in enumerate(layer.paths):
            if i == insert_at:
                final_paths.extend(new_paths)
                inserted = True
            if i not in target_set:
                final_paths.append(p)
        if not inserted:
            final_paths.extend(new_paths)
        layer.paths = final_paths
        if len(target_indices) == orig_count or len(final_paths) < 2:
            layer.liquid_shapes_enabled = False
        first_merged = min(insert_at, len(final_paths) - 1)
        merged_range = list(range(first_merged, min(len(final_paths), first_merged + len(new_paths))))
        self.selected_path_idx = merged_range[-1] if merged_range else None
        self.selected_path_indices = merged_range
        if own_tx:
            self.commit_undo_transaction()
        self.selection_changed.emit()
        self.scene_dirty.emit()
        return True

    def copy_selected_style(self) -> bool:
        """Copy ShapeStyle (fill, stroke, opacity, glow, shadow) from the selected VectorLayer."""
        import copy as _copy
        layer = self.get_selected_layer()
        if not isinstance(layer, VectorLayer) or not layer.paths:
            return False
        self._copied_style = _copy.deepcopy(layer.paths[-1].style)
        return True

    def paste_style_to_selected(self) -> bool:
        """Paste the copied ShapeStyle onto all paths of the selected VectorLayer."""
        import copy as _copy
        if self._copied_style is None:
            return False
        layer = self.get_selected_layer()
        if not isinstance(layer, VectorLayer) or not layer.paths:
            return False
        own_tx = self.begin_undo_transaction("Paste Shape Style")
        for path in layer.paths:
            path.style = _copy.deepcopy(self._copied_style)
        if own_tx:
            self.commit_undo_transaction()
        self.scene_dirty.emit()
        return True

    def create_warp_mesh_layer(self) -> VectorLayer | None:
        """Moho Draw -> Create Mesh Layer: create '{layer.name} (Warp)' directly above selected layer."""
        layer = self.get_selected_layer()
        if layer is None or isinstance(layer, BoneLayer):
            return None
        own_tx = self.begin_undo_transaction("Create Warp Mesh Layer")
        mesh = self.triangulate_2d_mesh()
        if mesh is None:
            if own_tx:
                self._undo_tx = None
            return None
        mesh.name = f"{layer.name} (Warp)"
        layer.mesh_layer_id = mesh.id
        self.selected_layer_id = mesh.id
        self.selected_layer_ids = [mesh.id]
        self.selected_path_idx = None
        self.selected_path_indices = []
        self.selected_bone_id = None
        self.selected_bone_ids = []
        if own_tx:
            self.commit_undo_transaction()
        self.document_changed.emit()
        self.selection_changed.emit()
        self.scene_dirty.emit()
        return mesh

    def convert_selected_to_mesh_mask(self, kind: str = "quad") -> VectorLayer | None:
        """Convert selected ImageLayer or VectorLayer into a 4-point Quad Mesh or TriMesh."""
        layer = self.get_selected_layer()
        if layer is None or isinstance(layer, BoneLayer):
            return None
        if kind == "tri":
            own_tx = self.begin_undo_transaction("Create TriMesh Mask")
            mesh = self.triangulate_2d_mesh()
            if mesh is not None:
                layer.mesh_layer_id = mesh.id
                if own_tx:
                    self.commit_undo_transaction()
                self.scene_dirty.emit()
            elif own_tx:
                self._undo_tx = None
            return mesh

        from src.core.rigging.mesh import create_auto_quad_mesh_for_layer
        own_tx = self.begin_undo_transaction("Convert to Quad Mesh Mask")
        mesh_layer = create_auto_quad_mesh_for_layer(layer)
        layer.mesh_layer_id = mesh_layer.id

        def _replace(lst: list[Layer]) -> bool:
            for i, item in enumerate(lst):
                if item.id == layer.id:
                    grp = GroupLayer(name=f"Mesh Group ({layer.name})", children=[layer, mesh_layer])
                    lst[i] = grp
                    return True
                if getattr(item, "children", None) and _replace(item.children):
                    return True
            return False

        if not _replace(self.doc.layers):
            self.doc.layers.append(mesh_layer)
        self.selected_layer_id = mesh_layer.id
        self.selected_layer_ids = [mesh_layer.id]
        self.selected_path_idx = None
        self.selected_path_indices = []
        self.selected_bone_id = None
        self.selected_bone_ids = []
        if own_tx:
            self.commit_undo_transaction()
        self.document_changed.emit()
        self.selection_changed.emit()
        self.scene_dirty.emit()
        return mesh_layer

    def triangulate_2d_mesh(self) -> VectorLayer | None:
        """Create a 4x4 Smart Warp mesh directly above the selected ImageLayer or VectorLayer."""
        import copy as _copy
        from src.core.rigging.mesh import create_grid_mesh_for_layer
        layer = self.get_selected_layer()
        if layer is None or isinstance(layer, BoneLayer):
            return None
        own_tx = self.begin_undo_transaction("Triangulate 2D Mesh")
        mesh = create_grid_mesh_for_layer(layer, cols=4, rows=4)
        mesh.name = f"🔺 TriMesh: {layer.name}"
        mesh.bound_bone_id = layer.bound_bone_id
        mesh.origin_x = layer.origin_x
        mesh.origin_y = layer.origin_y
        for k in ("x", "y", "rotation", "scale_x", "scale_y"):
            if k in layer.tracks and k in mesh.tracks:
                mesh.tracks[k].default_value = layer.tracks[k].default_value
                mesh.tracks[k].keyframes = _copy.deepcopy(layer.tracks[k].keyframes)
        layer.mesh_layer_id = mesh.id
        self._insert_layer_at_active(mesh)
        self.select_layer(mesh.id)
        self.set_tool(ToolType.TRANSFORM_POINTS)
        if own_tx:
            self.commit_undo_transaction()
        self.document_changed.emit()
        self.scene_dirty.emit()
        return mesh

    def set_text_style_property(self, layer:TextLayer, prop: str, value) -> None:
        """Update a TextLayer style property (font_family, font_size, text_color, outline_color) from current_frame."""
        self.begin_undo_transaction(f"Text {prop}")
        if self.current_frame == 0:
            setattr(layer, prop, value)
            if prop in layer.tracks:
                layer.tracks[prop].default_value = value
        else:
            interp = InterpolationType.STEP if isinstance(value, str) else InterpolationType.SMOOTH
            if prop not in layer.tracks:
                layer.tracks[prop] = KeyframeTrack(prop, getattr(layer, prop))
                layer.tracks[prop].set_keyframe(0, getattr(layer, prop), interp)
            layer.tracks[prop].set_keyframe(self.current_frame, value, interp)
        self.commit_undo_transaction()
        self.scene_dirty.emit()

    def insert_text_or_speech_bubble(self, text: str, speech_bubble: bool = False) -> Layer:
        """Insert a Khmer/Unicode TextLayer, optionally wrapped in a cartoon Speech Bubble."""
        from src.core.model.layers import TextLayer
        from src.core.model.shapes import VectorPoint
        from src.core.model.types import ShapeStyle
        txt = TextLayer(
            name=f"Text: {text[:16]}",
            text=text,
            typing_start_frame=int(self.current_frame),
        )
        txt.tracks["x"].default_value = self.doc.width * 0.5 - 120.0
        txt.tracks["y"].default_value = self.doc.height * 0.35
        if not speech_bubble:
            self.doc.layers.append(txt)
            self.select_layer(txt.id)
            self.document_changed.emit()
            self.scene_dirty.emit()
            return txt
        grp = GroupLayer(name=f"Speech: {text[:14]}")
        bubble = VectorLayer(name="Bubble")
        cx, cy = self.doc.width * 0.5, self.doc.height * 0.35
        bw, bh = max(160.0, min(520.0, len(text) * 14.0 + 60.0)), 96.0
        raw_pts = [
            Vec2(cx - bw * 0.5, cy - bh * 0.5),
            Vec2(cx + bw * 0.5, cy - bh * 0.5),
            Vec2(cx + bw * 0.5, cy + bh * 0.5),
            Vec2(cx - bw * 0.12, cy + bh * 0.5),
            Vec2(cx - bw * 0.28, cy + bh * 0.85),
            Vec2(cx - bw * 0.30, cy + bh * 0.5),
            Vec2(cx - bw * 0.5, cy + bh * 0.5),
        ]
        bpath = VectorPath(
            name="SpeechBubble",
            points=[VectorPoint(pos=p, handle_in=p, handle_out=p) for p in raw_pts],
            closed=True,
            style=ShapeStyle(fill_color="#FFFFFF", stroke_color="#1A1A2E", stroke_width=3.5),
        )
        bubble.paths.append(bpath)
        txt.text_color = "#1A1A2E"
        txt.outline_width = 0.0
        txt.font_size = 28.0
        txt.tracks["x"].default_value = cx - bw * 0.42
        txt.tracks["y"].default_value = cy + 8.0
        grp.children = [bubble, txt]
        self.doc.layers.append(grp)
        self.select_layer(grp.id)
        self.document_changed.emit()
        self.scene_dirty.emit()
        return grp

    def insert_design_preset(self, preset_id: str) -> Layer:
        """Insert a Pro Motion Design preset (glass card, lower-third, badge, bar chart, etc.) at current frame."""
        from src.core.presets.design_library import build_design_preset_layer

        layer = build_design_preset_layer(
            preset_id,
            start_frame=max(0, int(self.current_frame)),
            doc_w=max(320, int(self.doc.width)),
            doc_h=max(240, int(self.doc.height)),
        )
        self._insert_layer_at_active(layer)
        self.select_layer(layer.id)
        self.document_changed.emit()
        self.scene_dirty.emit()
        return layer

    def insert_vector_icon(self, icon_id: str, color: str | None = None, size: float = 110.0) -> VectorLayer:
        """Insert a crisp vector icon centered on stage at current frame."""
        from src.core.presets.design_library import build_vector_icon_layer

        fill = color or str(getattr(self, "active_fill_color", "#38BDF8") or "#38BDF8")
        cx = float(self.doc.width) * 0.5
        cy = float(self.doc.height) * 0.5
        layer = build_vector_icon_layer(icon_id, cx=cx, cy=cy, size=size, color=fill)
        self._insert_layer_at_active(layer)
        self.select_layer(layer.id)
        self.document_changed.emit()
        self.scene_dirty.emit()
        return layer

    def apply_color_theme(self, theme_id: str) -> dict[str, str] | None:
        """Apply a curated pro palette to stage background and active fill/stroke colors."""
        from src.core.presets.design_library import COLOR_THEMES

        pal = COLOR_THEMES.get(theme_id)
        if not pal:
            return None
        self.set_background_color(pal["bg"], label=f"Apply Theme {theme_id}")
        if hasattr(self, "active_fill_color"):
            self.active_fill_color = pal["accent"]
        if hasattr(self, "active_stroke_color"):
            self.active_stroke_color = pal["text"]
        self.document_changed.emit()
        self.scene_dirty.emit()
        return dict(pal)
