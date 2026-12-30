"""Alignment, keyframe setters, camera/3D primitives, and project workspace management."""
from __future__ import annotations

from src.core.interpolation.evaluator import evaluate_layer_transform
from src.core.model.document import Document
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import ImageLayer
from src.core.model.layers import Layer
from src.core.model.layers import VectorLayer
from src.core.model.layers import VideoLayer
from src.core.model.types import InterpolationType


class Scene3DProjectOpsMixin:
    """Alignment, keyframe setters, camera/3D primitives, and project workspace management."""

    def _estimate_layer_box_fallback(self, layer: Layer, frame: float) -> tuple[float, float, float, float]:
        """Return (left, top, right, bottom) in stage space using pure-core math fallback."""
        from src.core.interpolation.evaluator import evaluate_layer_transform
        tf = evaluate_layer_transform(layer, frame)
        if isinstance(layer, VectorLayer) and layer.paths:
            xs = [pt.pos.x for p in layer.paths for pt in p.points]
            ys = [pt.pos.y for p in layer.paths for pt in p.points]
            if xs and ys:
                return (min(xs) + tf.x, min(ys) + tf.y, max(xs) + tf.x, max(ys) + tf.y)
        if isinstance(layer, (ImageLayer, VideoLayer)):
            return (tf.x, tf.y, tf.x + float(layer.width) * tf.scale_x, tf.y + float(layer.height) * tf.scale_y)
        return (tf.x - 40.0, tf.y - 20.0, tf.x + 40.0, tf.y + 20.0)

    def _selected_editable_layers(self) -> list[Layer]:
        ids = list(self.selected_layer_ids) if getattr(self, "selected_layer_ids", None) else []
        if not ids and self.selected_layer_id:
            ids = [self.selected_layer_id]
        out: list[Layer] = []
        for lid in ids:
            lyr = self.doc.find_layer(lid)
            if lyr is not None and not lyr.locked:
                out.append(lyr)
        return out

    def align_selected_layers(self, mode: str, bounds_provider=None, align_to_stage: bool = False) -> bool:
        """Align 1 layer (or all when align_to_stage=True) to Stage, or 2+ layers to their shared bounding box."""
        layers = self._selected_editable_layers()
        if not layers:
            return False
        mode_map = {"hcenter": "center_x", "vcenter": "center_y"}
        mode = mode_map.get(mode, mode)
        cf = float(self.current_frame)

        def _box(lyr: Layer) -> tuple[float, float, float, float]:
            if bounds_provider is not None:
                r = bounds_provider(lyr, cf)
                if r is not None:
                    return (float(r.left()), float(r.top()), float(r.right()), float(r.bottom()))
            return self._estimate_layer_box_fallback(lyr, cf)

        boxes = [_box(l) for l in layers]
        if align_to_stage or len(layers) == 1:
            ref_l, ref_t, ref_r, ref_b = 0.0, 0.0, float(self.doc.width), float(self.doc.height)
        else:
            ref_l = min(b[0] for b in boxes)
            ref_t = min(b[1] for b in boxes)
            ref_r = max(b[2] for b in boxes)
            ref_b = max(b[3] for b in boxes)
        ref_cx = 0.5 * (ref_l + ref_r)
        ref_cy = 0.5 * (ref_t + ref_b)

        own_tx = self._undo_tx is None
        if own_tx:
            self.begin_undo_transaction(f"Align {mode}")
        from src.core.interpolation.evaluator import evaluate_layer_transform
        for lyr, (bl, bt, br, bb) in zip(layers, boxes):
            tf = evaluate_layer_transform(lyr, cf)
            dx = dy = 0.0
            if mode == "left":
                dx = ref_l - bl
            elif mode == "center_x":
                dx = ref_cx - 0.5 * (bl + br)
            elif mode == "right":
                dx = ref_r - br
            elif mode == "top":
                dy = ref_t - bt
            elif mode == "center_y":
                dy = ref_cy - 0.5 * (bt + bb)
            elif mode == "bottom":
                dy = ref_b - bb
            if abs(dx) > 1e-4:
                self.set_layer_property_keyframe(lyr, "x", tf.x + dx, emit_dirty=False)
            if abs(dy) > 1e-4:
                self.set_layer_property_keyframe(lyr, "y", tf.y + dy, emit_dirty=False)
        if own_tx:
            self.commit_undo_transaction()
        self.scene_dirty.emit()
        return True

    def distribute_selected_layers(self, axis: str = "h", bounds_provider=None) -> bool:
        """Evenly distribute 3+ selected layers horizontally ('h') or vertically ('v')."""
        layers = self._selected_editable_layers()
        if len(layers) < 3:
            return False
        cf = float(self.current_frame)

        def _box(lyr: Layer) -> tuple[float, float, float, float]:
            if bounds_provider is not None:
                r = bounds_provider(lyr, cf)
                if r is not None:
                    return (float(r.left()), float(r.top()), float(r.right()), float(r.bottom()))
            return self._estimate_layer_box_fallback(lyr, cf)

        items = [(l, _box(l)) for l in layers]
        if axis == "h":
            items.sort(key=lambda it: 0.5 * (it[1][0] + it[1][2]))
            c_start = 0.5 * (items[0][1][0] + items[0][1][2])
            c_end = 0.5 * (items[-1][1][0] + items[-1][1][2])
        else:
            items.sort(key=lambda it: 0.5 * (it[1][1] + it[1][3]))
            c_start = 0.5 * (items[0][1][1] + items[0][1][3])
            c_end = 0.5 * (items[-1][1][1] + items[-1][1][3])

        own_tx = self._undo_tx is None
        if own_tx:
            self.begin_undo_transaction(f"Distribute {axis.upper()}")
        from src.core.interpolation.evaluator import evaluate_layer_transform
        n = len(items)
        for i, (lyr, (bl, bt, br, bb)) in enumerate(items):
            target_c = c_start + (c_end - c_start) * (i / float(n - 1))
            tf = evaluate_layer_transform(lyr, cf)
            if axis == "h":
                dx = target_c - 0.5 * (bl + br)
                if abs(dx) > 1e-4:
                    self.set_layer_property_keyframe(lyr, "x", tf.x + dx, emit_dirty=False)
            else:
                dy = target_c - 0.5 * (bt + bb)
                if abs(dy) > 1e-4:
                    self.set_layer_property_keyframe(lyr, "y", tf.y + dy, emit_dirty=False)
        if own_tx:
            self.commit_undo_transaction()
        self.scene_dirty.emit()
        return True

    def flip_selected_layer(self, horizontal: bool = True) -> bool:
        """Flip the selected layer horizontally or vertically (scale_x / scale_y)."""
        from src.core.interpolation.evaluator import evaluate_track
        layer = self.get_selected_layer()
        if layer is None:
            return False
        prop = "scale_x" if horizontal else "scale_y"
        cur = float(evaluate_track(layer.tracks[prop], float(self.current_frame)))
        self.set_layer_property_keyframe(layer, prop, -cur)
        return True

    def set_layer_property_keyframe(
        self,
        layer: Layer,
        prop: str,
        value: float,
        emit_dirty: bool = True,
        *,
        _sync_partner: bool = True,
    ) -> None:
        if prop not in layer.tracks:
            default = 1.0 if prop in ("scale_x", "scale_y", "opacity", "stroke_exposure") else 0.0
            layer.tracks[prop] = KeyframeTrack(prop, default)
        track = layer.tracks[prop]
        if self.current_frame == 0:
            track.default_value = value
            if track.keyframes:
                track.set_keyframe(0, value, InterpolationType.SMOOTH)
        else:
            if not track.keyframes:
                track.set_keyframe(0, track.default_value, InterpolationType.SMOOTH)
            track.set_keyframe(self.current_frame, value, InterpolationType.SMOOTH)
        # Keep linked companion warp mesh & owner locked together whenever moved/scaled/rotated
        if _sync_partner and prop in ("x", "y", "z", "rotation", "rotate_x", "rotate_y", "scale_x", "scale_y"):
            partner: Layer | None = None
            mid = getattr(layer, "mesh_layer_id", None)
            if mid:
                cand = self.doc.find_layer(mid)
                if isinstance(cand, VectorLayer) and getattr(cand, "mesh_enabled", False):
                    partner = cand
            elif isinstance(layer, VectorLayer) and getattr(layer, "mesh_enabled", False):
                partner = self._find_puppet_mesh_owner(layer.id)
            if partner is not None and partner.id != layer.id:
                partner.origin_x = float(getattr(layer, "origin_x", 0.0))
                partner.origin_y = float(getattr(layer, "origin_y", 0.0))
                self.set_layer_property_keyframe(partner, prop, value, emit_dirty=False, _sync_partner=False)
        if emit_dirty:
            self.scene_dirty.emit()

    def set_camera_property_keyframe(self, prop: str, value: float, emit_dirty: bool = True) -> None:
        if prop not in self.doc.camera_tracks:
            default = 1.0 if prop == "zoom" else 0.0
            self.doc.camera_tracks[prop] = KeyframeTrack(prop, default)
        track = self.doc.camera_tracks[prop]
        if self.current_frame == 0:
            track.default_value = value
            if track.keyframes:
                track.set_keyframe(0, value, InterpolationType.SMOOTH)
        else:
            if not track.keyframes or all(kf.frame != 0 for kf in track.keyframes):
                track.set_keyframe(0, track.default_value, InterpolationType.SMOOTH)
            track.set_keyframe(self.current_frame, value, InterpolationType.SMOOTH)
        if emit_dirty:
            self.scene_dirty.emit()

    def apply_camera_preset(self, kind: str, duration: int = 24) -> bool:
        """Apply a 1-click Camera Motion preset at the current playhead frame."""
        from src.core.interpolation.evaluator import evaluate_track
        doc = self.doc
        f0 = int(self.current_frame)
        f1 = min(max(f0 + 4, doc.total_frames - 1), f0 + max(6, int(duration)))

        tr_x = doc.camera_tracks.setdefault("x", KeyframeTrack("x", 0.0))
        tr_y = doc.camera_tracks.setdefault("y", KeyframeTrack("y", 0.0))
        tr_z = doc.camera_tracks.setdefault("zoom", KeyframeTrack("zoom", 1.0))
        tr_r = doc.camera_tracks.setdefault("rotation", KeyframeTrack("rotation", 0.0))
        tr_n = doc.camera_tracks.setdefault("noise_amp", KeyframeTrack("noise_amp", 0.0))

        cur_x = float(evaluate_track(tr_x, float(f0)))
        cur_y = float(evaluate_track(tr_y, float(f0)))
        cur_z = float(evaluate_track(tr_z, float(f0)))

        own_tx = self._undo_tx is None
        if own_tx:
            self.begin_undo_transaction(f"Camera Preset: {kind}")

        if kind == "zoom_in":
            tr_z.set_keyframe(f0, cur_z, InterpolationType.EASE_IN_OUT)
            tr_z.set_keyframe(f1, round(min(4.0, cur_z * 1.28), 3), InterpolationType.SMOOTH)
        elif kind == "zoom_out":
            tr_z.set_keyframe(f0, cur_z, InterpolationType.EASE_IN_OUT)
            tr_z.set_keyframe(f1, round(max(0.4, cur_z * 0.78), 3), InterpolationType.SMOOTH)
        elif kind == "pan_left":
            tr_x.set_keyframe(f0, cur_x, InterpolationType.EASE_IN_OUT)
            tr_x.set_keyframe(f1, cur_x - float(doc.width) * 0.22, InterpolationType.SMOOTH)
        elif kind == "pan_right":
            tr_x.set_keyframe(f0, cur_x, InterpolationType.EASE_IN_OUT)
            tr_x.set_keyframe(f1, cur_x + float(doc.width) * 0.22, InterpolationType.SMOOTH)
        elif kind == "shake_hit":
            f_end = min(doc.total_frames - 1, f0 + min(12, max(6, int(duration))))
            mid = f0 + max(2, (f_end - f0) // 2)
            tr_x.set_keyframe(f0, cur_x, InterpolationType.NOISY)
            tr_x.set_keyframe(mid, cur_x + 18.0, InterpolationType.NOISY)
            tr_x.set_keyframe(f_end, cur_x, InterpolationType.SMOOTH)
            tr_y.set_keyframe(f0, cur_y, InterpolationType.NOISY)
            tr_y.set_keyframe(mid, cur_y - 14.0, InterpolationType.NOISY)
            tr_y.set_keyframe(f_end, cur_y, InterpolationType.SMOOTH)
            tr_r.set_keyframe(f0, 0.0, InterpolationType.NOISY)
            tr_r.set_keyframe(mid, 2.2, InterpolationType.NOISY)
            tr_r.set_keyframe(f_end, 0.0, InterpolationType.SMOOTH)
        elif kind == "handheld":
            tr_n.set_keyframe(f0, 8.0, InterpolationType.SMOOTH)
            tr_n.set_keyframe(f1, 0.0, InterpolationType.SMOOTH)
        elif kind == "reset":
            tr_x.set_keyframe(f0, 0.0, InterpolationType.SMOOTH)
            tr_y.set_keyframe(f0, 0.0, InterpolationType.SMOOTH)
            tr_z.set_keyframe(f0, 1.0, InterpolationType.SMOOTH)
            tr_r.set_keyframe(f0, 0.0, InterpolationType.SMOOTH)
            tr_n.set_keyframe(f0, 0.0, InterpolationType.SMOOTH)
        else:
            if own_tx:
                self.commit_undo_transaction()
            return False

        if own_tx:
            self.commit_undo_transaction()
        self.scene_dirty.emit()
        return True

    def apply_scene_transition(self, kind: str, duration: int = 12) -> bool:
        """Apply a 1-click keyframed transition at the current playhead to the selected layer."""
        layer = self.get_selected_layer()
        if layer is None or layer.locked:
            return False
        f0 = int(self.current_frame)
        f1 = min(max(f0 + 2, self.doc.total_frames - 1), f0 + max(4, int(duration)))
        from src.core.interpolation.evaluator import evaluate_layer_transform
        tf = evaluate_layer_transform(layer, float(f0))
        dw = float(self.doc.width)
        dh = float(self.doc.height)

        own_tx = self._undo_tx is None
        if own_tx:
            self.begin_undo_transaction(f"Transition: {kind}")

        op = layer.tracks["opacity"]
        tx = layer.tracks["x"]
        ty = layer.tracks["y"]
        sx = layer.tracks["scale_x"]
        sy = layer.tracks["scale_y"]

        if kind == "fade_in":
            op.set_keyframe(f0, 0.0, InterpolationType.EASE_OUT)
            op.set_keyframe(f1, 1.0, InterpolationType.SMOOTH)
        elif kind == "fade_out":
            op.set_keyframe(f0, 1.0, InterpolationType.EASE_IN)
            op.set_keyframe(f1, 0.0, InterpolationType.STEP)
        elif kind == "whip_left":
            tx.set_keyframe(f0, tf.x + dw * 0.85, InterpolationType.BACK_OUT)
            tx.set_keyframe(f1, tf.x, InterpolationType.SMOOTH)
            op.set_keyframe(f0, 0.0, InterpolationType.EASE_OUT)
            op.set_keyframe(min(f1, f0 + 4), 1.0, InterpolationType.LINEAR)
        elif kind == "whip_right":
            tx.set_keyframe(f0, tf.x - dw * 0.85, InterpolationType.BACK_OUT)
            tx.set_keyframe(f1, tf.x, InterpolationType.SMOOTH)
            op.set_keyframe(f0, 0.0, InterpolationType.EASE_OUT)
            op.set_keyframe(min(f1, f0 + 4), 1.0, InterpolationType.LINEAR)
        elif kind == "slide_up":
            ty.set_keyframe(f0, tf.y + dh * 0.45, InterpolationType.BACK_OUT)
            ty.set_keyframe(f1, tf.y, InterpolationType.SMOOTH)
            op.set_keyframe(f0, 0.0, InterpolationType.EASE_OUT)
            op.set_keyframe(f1, 1.0, InterpolationType.SMOOTH)
        elif kind == "zoom_burst":
            sx.set_keyframe(f0, 0.15, InterpolationType.ELASTIC)
            sx.set_keyframe(f1, tf.scale_x, InterpolationType.SMOOTH)
            sy.set_keyframe(f0, 0.15, InterpolationType.ELASTIC)
            sy.set_keyframe(f1, tf.scale_y, InterpolationType.SMOOTH)
            op.set_keyframe(f0, 0.0, InterpolationType.EASE_OUT)
            op.set_keyframe(min(f1, f0 + 4), 1.0, InterpolationType.LINEAR)
        elif kind == "glitch_cut":
            mid = f0 + max(2, (f1 - f0) // 2)
            tx.set_keyframe(f0, tf.x - 28.0, InterpolationType.NOISY)
            tx.set_keyframe(mid, tf.x + 24.0, InterpolationType.NOISY)
            tx.set_keyframe(f1, tf.x, InterpolationType.SMOOTH)
            op.set_keyframe(f0, 0.35, InterpolationType.STEP)
            op.set_keyframe(f0 + 2, 1.0, InterpolationType.STEP)
            op.set_keyframe(mid, 0.5, InterpolationType.STEP)
            op.set_keyframe(f1, 1.0, InterpolationType.SMOOTH)
        else:
            if own_tx:
                self.commit_undo_transaction()
            return False

        if own_tx:
            self.commit_undo_transaction()
        self.scene_dirty.emit()
        return True

    def reset_view_3d(self) -> None:
        """Reset 3D Orbit preview back to straight Front 2D view without touching Render Camera."""
        self.view_3d_enabled = False
        self.view_3d_progress = 0.0
        self.view_3d_yaw = 0.0
        self.view_3d_pitch = 0.0
        self.view_3d_explode = 0.0
        self.scene_dirty.emit()
        self.selection_changed.emit()

    def set_view_3d_orbit(self, yaw: float, pitch: float, enable: bool = True) -> None:
        """Set Viewport 3D Orbit preview angles (full 360-deg yaw and pitch) independently of Render Camera."""
        wrapped_yaw = ((float(yaw) + 180.0) % 360.0) - 180.0
        wrapped_pitch = ((float(pitch) + 180.0) % 360.0) - 180.0
        self.view_3d_yaw = wrapped_yaw
        self.view_3d_pitch = wrapped_pitch
        self.view_3d_enabled = bool(enable)
        self.view_3d_progress = 1.0 if enable else 0.0

    def apply_exploded_z_to_layers(self, spacing: float = 100.0) -> bool:
        """Assign evenly spaced Z depths (0, spacing, 2*spacing, ...) to top-level unlocked layers."""
        targets = [lyr for lyr in self.doc.layers if lyr.visible and not lyr.locked]
        if not targets:
            return False
        own_tx = self.begin_undo_transaction("Apply Exploded Z")
        for idx, lyr in enumerate(targets):
            self.set_layer_property_keyframe(lyr, "z", float(idx) * float(spacing), emit_dirty=False)
        self.view_3d_explode = 0.0
        if own_tx:
            self.commit_undo_transaction()
        self.scene_dirty.emit()
        self.selection_changed.emit()
        return True

    def add_vector_3d_box(self, size: float = 220.0) -> list[VectorLayer]:
        """Create a 6-sided 3D Box built from editable Vector layers (Front, Back, Left/Right parallel to Z, Top/Bottom)."""
        from src.core.model.shapes import make_rectangle_path
        from src.core.model.types import ShapeStyle

        cx = float(self.doc.width) * 0.5
        cy = float(self.doc.height) * 0.5
        s = max(40.0, float(size))
        h = s * 0.5
        specs = [
            ("Box_Back", 0.0, 0.0, -h, 0.0, 180.0, "#1E40AF"),
            ("Box_Bottom (កម្រាល)", 0.0, h, 0.0, 90.0, 0.0, "#0F766E"),
            ("Box_Left (ស្រប Z)", -h, 0.0, 0.0, 0.0, -90.0, "#0284C7"),
            ("Box_Right (ស្រប Z)", h, 0.0, 0.0, 0.0, 90.0, "#0EA5E9"),
            ("Box_Top", 0.0, -h, 0.0, -90.0, 0.0, "#7DD3FC"),
            ("Box_Front", 0.0, 0.0, h, 0.0, 0.0, "#38BDF8"),
        ]
        created: list[VectorLayer] = []
        own_tx = self.begin_undo_transaction("Add 3D Vector Box (6 Sides)")
        for name, dx, dy, dz, rx, ry, col in specs:
            vl = VectorLayer(name=name)
            vl.origin_x = cx
            vl.origin_y = cy
            vl.tracks["x"].default_value = dx
            vl.tracks["y"].default_value = dy
            vl.tracks["z"].default_value = dz
            vl.tracks["rotate_x"].default_value = rx
            vl.tracks["rotate_y"].default_value = ry
            st = ShapeStyle(fill_color=col, stroke_color="#0F172A", stroke_width=3.0)
            vl.paths.append(make_rectangle_path(cx - h, cy - h, s, s, st, name))
            self.doc.layers.append(vl)
            created.append(vl)
        if created:
            self.select_layer(created[-1].id)
        self.view_3d_enabled = True
        self.view_3d_progress = 1.0
        if abs(self.view_3d_yaw) < 1.0 and abs(self.view_3d_pitch) < 1.0:
            self.view_3d_yaw = -28.0
            self.view_3d_pitch = 22.0
        if own_tx:
            self.commit_undo_transaction()
        self.document_changed.emit()
        self.scene_dirty.emit()
        return created

    def add_primitive_mesh3d_layer(
        self,
        kind: str = "house",
        x: float | None = None,
        y: float | None = None,
        z: float = 0.0,
        scale_px: float = 55.0,
        color: str | None = None,
    ):
        """Create a real Moho-style Mesh3DLayer directly inside the main scene."""
        from src.core.model.layers import Mesh3DLayer
        from src.core.rigging.scene3d import create_primitive_mesh3d_data

        name, verts, faces, face_colors, base_col = create_primitive_mesh3d_data(kind, scale_px=scale_px, color=color)
        lyr = Mesh3DLayer(
            name=name,
            vertices=verts,
            faces=faces,
            face_color=base_col,
            face_colors=face_colors,
        )
        px = (self.doc.width * 0.5) if x is None else float(x)
        py = (self.doc.height * 0.5) if y is None else float(y)
        lyr.tracks["x"].default_value = px
        lyr.tracks["y"].default_value = py
        lyr.tracks["z"].default_value = float(z)
        lyr.tracks["rotate_x"].default_value = 18.0
        lyr.tracks["rotate_y"].default_value = -25.0
        own_tx = self.begin_undo_transaction(f"Add {name}")
        self.doc.layers.append(lyr)
        self.select_layer(lyr.id)
        if own_tx:
            self.commit_undo_transaction()
        self.document_changed.emit()
        self.scene_dirty.emit()
        return lyr

    def extrude_selected_vector_to_mesh3d(self, depth_px: float = 80.0):
        """Convert selected 2D VectorLayer shape into a true rotatable 3D Mesh3DLayer in place."""
        from src.core.model.layers import Mesh3DLayer, VectorLayer
        from src.core.rigging.scene3d import extrude_polygon_to_mesh3d_data

        lyr = self.get_selected_layer()
        if not isinstance(lyr, VectorLayer) or not lyr.paths:
            return None
        vp = lyr.paths[self.selected_path_idx] if (self.selected_path_idx is not None and 0 <= self.selected_path_idx < len(lyr.paths)) else lyr.paths[0]
        if len(vp.points) < 3:
            return None
        pts = [(pt.pos.x, pt.pos.y) for pt in vp.points]
        col = getattr(vp.style, "fill_color", "#38BDF8") or "#38BDF8"
        verts, faces, face_colors = extrude_polygon_to_mesh3d_data(pts, depth_px=depth_px, color=col)
        if not verts or not faces:
            return None
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        ltf = evaluate_layer_transform(lyr, float(self.current_frame))
        m_lyr = Mesh3DLayer(
            name=f"3D: {lyr.name}",
            vertices=verts,
            faces=faces,
            face_color=col,
            face_colors=face_colors,
        )
        m_lyr.tracks["x"].default_value = ltf.x + (min(xs) + max(xs)) * 0.5
        m_lyr.tracks["y"].default_value = ltf.y + (min(ys) + max(ys)) * 0.5
        m_lyr.tracks["z"].default_value = ltf.z
        m_lyr.tracks["rotate_x"].default_value = ltf.rotate_x
        m_lyr.tracks["rotate_y"].default_value = ltf.rotate_y
        own_tx = self.begin_undo_transaction("Extrude Vector to 3D Mesh")
        self.doc.layers.append(m_lyr)
        self.select_layer(m_lyr.id)
        if own_tx:
            self.commit_undo_transaction()
        self.document_changed.emit()
        self.scene_dirty.emit()
        return m_lyr

    def apply_vector_3d_materials(
        self,
        mode: str = "extrude",
        depth_px: float = 80.0,
        bevel_size: float = 10.0,
        bevel_shape: str = "round",
        revolve_angle: float = 360.0,
        revolve_axis: str = "left",
        inflate_both_sides: bool = True,
        twist_deg: float = 0.0,
        taper: float = 0.0,
        material_preset: str = "plastic",
        roughness: float = 0.35,
        metallic: float = 0.0,
        light_azimuth: float = 35.0,
        light_elevation: float = 55.0,
        light_intensity: float = 1.0,
        cast_shadow: bool = False,
        map_art_path: str = "",
    ):
        """Convert selected 2D VectorLayer into a 3D Mesh3DLayer (Extrude & Bevel / Revolve / Inflate + Materials)."""
        from src.core.model.layers import Mesh3DLayer, VectorLayer
        from src.core.rigging.vector_3d_materials import (
            build_extrude_bevel_mesh,
            build_inflate_mesh,
            build_revolve_mesh,
        )

        lyr = self.get_selected_layer()
        if not isinstance(lyr, VectorLayer) or not lyr.paths:
            return None
        vp = (
            lyr.paths[self.selected_path_idx]
            if (self.selected_path_idx is not None and 0 <= self.selected_path_idx < len(lyr.paths))
            else lyr.paths[0]
        )
        if len(vp.points) < 2:
            return None
        pts = [(pt.pos.x, pt.pos.y) for pt in vp.points]
        col = getattr(vp.style, "fill_color", "#38BDF8") or "#38BDF8"
        m_key = str(mode or "extrude").lower()
        if m_key == "revolve":
            verts, faces, face_colors = build_revolve_mesh(
                pts,
                angle_deg=revolve_angle,
                axis_side=revolve_axis,
                twist_deg=twist_deg,
                taper=taper,
                color=col,
            )
            tag = "Revolve"
        elif m_key == "inflate":
            verts, faces, face_colors = build_inflate_mesh(
                pts,
                depth_px=depth_px,
                both_sides=inflate_both_sides,
                twist_deg=twist_deg,
                taper=taper,
                color=col,
            )
            tag = "Inflate"
        else:
            verts, faces, face_colors = build_extrude_bevel_mesh(
                pts,
                depth_px=depth_px,
                bevel_size=bevel_size,
                bevel_shape=bevel_shape,
                twist_deg=twist_deg,
                taper=taper,
                color=col,
            )
            tag = "Extrude"
        if not verts or not faces:
            return None

        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        ltf = evaluate_layer_transform(lyr, float(self.current_frame))
        m_lyr = Mesh3DLayer(
            name=f"3D {tag}: {lyr.name}",
            vertices=verts,
            faces=faces,
            face_color=col,
            face_colors=face_colors,
            material_preset=material_preset,
            roughness=roughness,
            metallic=metallic,
            light_azimuth=light_azimuth,
            light_elevation=light_elevation,
            light_intensity=light_intensity,
            cast_shadow=cast_shadow,
            map_art_path=map_art_path,
        )
        m_lyr.tracks["x"].default_value = ltf.x + (min(xs) + max(xs)) * 0.5
        m_lyr.tracks["y"].default_value = ltf.y + (min(ys) + max(ys)) * 0.5
        m_lyr.tracks["z"].default_value = ltf.z
        m_lyr.tracks["rotate_x"].default_value = ltf.rotate_x
        m_lyr.tracks["rotate_y"].default_value = ltf.rotate_y
        own_tx = self.begin_undo_transaction(f"3D & Materials ({tag})")
        self.doc.layers.append(m_lyr)
        self.select_layer(m_lyr.id)
        if own_tx:
            self.commit_undo_transaction()
        self.document_changed.emit()
        self.scene_dirty.emit()
        return m_lyr

    def get_project_folder(self):
        """Return active saved project folder, or an OS temp workspace when the project is still unsaved."""
        import tempfile
        from pathlib import Path
        from src.core.serialization.project_io import ensure_project_workspace

        cur = getattr(self, "current_file_path", None)
        if cur is not None:
            cp = Path(cur)
            if cp.parent.exists() or cp.suffix.lower() == ".anim":
                return ensure_project_workspace(self.doc.name, folder=cp.parent)
        scratch_dir = Path(tempfile.gettempdir()) / "2danimation_unsaved"
        return ensure_project_workspace(self.doc.name, folder=scratch_dir)

    def get_project_asset_dir(self, kind: str = "voice"):
        """Return <project_folder>/<kind>/ for saved projects, or an OS temp asset dir for unsaved projects."""
        import tempfile
        from pathlib import Path
        from src.core.serialization.project_io import get_project_asset_dir

        cur = getattr(self, "current_file_path", None)
        if cur is not None:
            folder = Path(cur).parent
        else:
            folder = Path(tempfile.gettempdir()) / "2danimation_unsaved"
        return get_project_asset_dir(self.doc.name, kind=kind, folder=folder)

    def _copy_asset_into_project_dir(self, src_path, dest_dir):
        """Copy an external asset file into the project subfolder unless it already lives there."""
        import shutil
        from pathlib import Path

        src = Path(src_path)
        dst_dir = Path(dest_dir)
        dst_dir.mkdir(parents=True, exist_ok=True)
        try:
            if src.resolve().parent == dst_dir.resolve():
                return src
        except Exception:
            pass
        candidate = dst_dir / src.name
        if candidate.exists():
            try:
                if candidate.stat().st_size == src.stat().st_size:
                    return candidate
            except Exception:
                pass
            idx = 2
            while (dst_dir / f"{src.stem}_{idx}{src.suffix}").exists():
                idx += 1
            candidate = dst_dir / f"{src.stem}_{idx}{src.suffix}"
        try:
            shutil.copy2(str(src), str(candidate))
            return candidate
        except Exception:
            return src

    def suggest_new_project_name(self, base_idx: int = 1) -> str:
        """Suggest a non-colliding project folder name under projects/."""
        from src.core.serialization.project_io import get_project_folder

        idx = max(1, int(base_idx))
        while get_project_folder(f"Project {idx}").exists():
            idx += 1
        return f"Project {idx}"

    def create_project_workspace(self, title: str | None = None, doc: Document | None = None):
        """Create projects/<title>/ with voice/, mp3/, video/, images/ subfolders and <title>.anim."""
        from src.core.serialization.project_io import (
            ensure_project_workspace,
            get_default_project_file,
            sanitize_project_folder_name,
            save_project,
        )

        safe_title = sanitize_project_folder_name(title or self.suggest_new_project_name())
        if doc is None:
            doc = Document(name=safe_title)
            doc.layers = [VectorLayer(name="Vector Layer")]
        else:
            doc.name = safe_title
        ensure_project_workspace(safe_title)
        anim_path = get_default_project_file(safe_title)
        save_project(doc, anim_path)
        self.doc_file_paths[doc.id] = anim_path
        self.current_file_path = anim_path
        return doc, anim_path
