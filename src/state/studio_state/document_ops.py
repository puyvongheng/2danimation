"""Document, selection, tool routing, undo transaction & layer tree operations."""
from __future__ import annotations

import copy

from src.core.model.document import Document
from src.core.model.layers import AudioVisualizerLayer
from src.core.model.layers import BoneLayer
from src.core.model.layers import FilterLayer
from src.core.model.layers import GroupLayer
from src.core.model.layers import ImageLayer
from src.core.model.layers import Layer
from src.core.model.layers import ParticleLayer
from src.core.model.layers import SubtitleLayer
from src.core.model.layers import SwitchLayer
from src.core.model.layers import VectorLayer
from src.core.model.layers import VideoLayer
from src.core.model.layers import WindLayer
from src.core.model.types import InterpolationType
from src.core.model.types import ToolType
from src.state.studio_state.commands import (
    _AudioTracksSnapshotCommand,
    _BgColorCommand,
    _DocSnapshotCommand,
    _SubtitlesSnapshotCommand,
)


class DocumentLayerMixin:
    """Document, selection, tool routing, undo transaction & layer tree operations."""

    def begin_undo_transaction(self, label: str = "Edit") -> bool:
        """Capture a document snapshot before a gesture or multi-step edit."""
        if self._undo_tx is not None:
            return False
        snap = (copy.deepcopy(self.doc.layers), copy.deepcopy(self.doc.camera_tracks))
        self._undo_tx = (label, self.undo_stack.count(), snap)
        return True

    def commit_undo_transaction(self, label: str | None = None) -> None:
        """Push a snapshot Undo command if the document changed and no inner command was pushed."""
        tx = self._undo_tx
        self._undo_tx = None
        if tx is None:
            return
        tx_label, prev_count, before = tx
        if self.undo_stack.count() != prev_count:
            return
        after = (copy.deepcopy(self.doc.layers), copy.deepcopy(self.doc.camera_tracks))
        if before != after:
            self.undo_stack.push(_DocSnapshotCommand(self, label or tx_label, before, after))

    def set_background_color(self, color: str, label: str = "Change Stage Background") -> bool:
        """Set document stage background color with lightweight Undo/Redo support."""
        prev = str(self.doc.background_color)
        new_col = str(color)
        if prev == new_col:
            return False
        self.doc.background_color = new_col
        self.undo_stack.push(_BgColorCommand(self, label, prev, new_col))
        self.document_changed.emit()
        self.scene_dirty.emit()
        return True

    def snapshot_subtitles(self) -> tuple:
        """Capture lightweight snapshot of document subtitles and cue metadata."""
        return (
            list(self.doc.subtitles),
            dict(self.doc.subtitle_speakers),
            dict(self.doc.subtitle_switches),
            dict(self.doc.subtitle_voices),
        )

    def push_subtitles_undo(self, before: tuple, label: str = "Edit Subtitles") -> bool:
        """Push a lightweight Undo/Redo command if subtitle data changed."""
        after = self.snapshot_subtitles()
        if before == after:
            return False
        self.undo_stack.push(_SubtitlesSnapshotCommand(self, label, before, after))
        return True

    def snapshot_audio_tracks(self) -> list:
        """Capture lightweight snapshot of document audio tracks."""
        return copy.deepcopy(self.doc.audio_tracks)

    def push_audio_tracks_undo(self, before: list, label: str = "Edit Audio Tracks") -> bool:
        """Push a lightweight Undo/Redo command if audio tracks changed."""
        after = self.snapshot_audio_tracks()
        if before == after:
            return False
        self.undo_stack.push(_AudioTracksSnapshotCommand(self, label, before, after))
        return True

    def set_document(self, doc: Document) -> None:
        self.doc = doc
        self.current_file_path = self.doc_file_paths.get(doc.id)
        self.current_frame = 0
        self.selected_layer_id = doc.layers[-1].id if doc.layers else None
        self.selected_layer_ids = [self.selected_layer_id] if self.selected_layer_id else []
        self.selected_bone_id = None
        self.selected_bone_ids = []
        self.selected_path_idx = None
        self.selected_path_indices = []
        self.undo_stack.clear()
        try:
            from src.engine.rendering.media_cache import clear_all_render_caches
            clear_all_render_caches(include_video_caps=False, include_puppet=True)
        except Exception:
            pass
        self._sync_tool_for_selected_layer()
        self.document_changed.emit()
        self.frame_changed.emit(0)
        self.selection_changed.emit()
        self.scene_dirty.emit()

    def set_frame(self, frame: int) -> None:
        clamped = max(0, min(self.doc.total_frames - 1, frame))
        if clamped != self.current_frame:
            prev = self.current_frame
            self.current_frame = clamped
            if clamped > 0 and prev == 0 and self.active_tool in self.FRAME0_ONLY_TOOLS:
                self.set_tool(self.active_tool)
            self.frame_changed.emit(clamped)

    def set_tool(self, tool: ToolType) -> None:
        if self.current_frame > 0 and tool in self.FRAME0_ONLY_TOOLS:
            if not (tool in self.FRAME0_ONLY_DRAW_TOOLS and self._is_fbf_context()):
                tool = ToolType.POSE_BONE if tool in self.FRAME0_ONLY_BONE_TOOLS else ToolType.TRANSFORM_POINTS
        if tool != self.active_tool:
            self.active_tool = tool
            self.tool_changed.emit(tool)
        if tool == ToolType.SCENE3D_ORBIT and not self.view_3d_enabled:
            self.view_3d_enabled = True
            self.view_3d_progress = 1.0
            self.scene_dirty.emit()
        if tool in (
            ToolType.ADD_BONE,
            ToolType.SELECT_BONE,
            ToolType.REPARENT_BONE,
            ToolType.BONE_STRENGTH,
            ToolType.OFFSET_BONE,
            ToolType.POSE_BONE,
            ToolType.IK_POSE,
        ):
            sel = self.get_selected_layer()
            if not isinstance(sel, BoneLayer):
                bone_owner = self._find_enclosing_bone_layer(sel.id if sel else None)
                if bone_owner is None:
                    bone_owner = next((l for l in self.doc.layers if isinstance(l, BoneLayer)), None)
                if bone_owner is not None:
                    self.select_layer(bone_owner.id)
        elif tool == ToolType.PUPPET_WARP:
            self.ensure_puppet_companion_mesh_layer()
        elif tool == ToolType.BIND_POINTS:
            sel = self.get_selected_layer()
            if sel is not None and not isinstance(sel, VectorLayer) and getattr(sel, "mesh_layer_id", None):
                m_lyr = self.doc.find_layer(sel.mesh_layer_id)
                if isinstance(m_lyr, VectorLayer) and getattr(m_lyr, "mesh_enabled", False):
                    self._place_companion_mesh_above_owner(sel, m_lyr)
                    self._sync_companion_mesh_transform(sel, m_lyr)
                    self.select_layer(m_lyr.id)
                    sel = m_lyr
            bone_owner = self._find_enclosing_bone_layer(sel.id if sel else None)
            if bone_owner is None:
                bone_owner = next((l for l in self.doc.layers if isinstance(l, BoneLayer) and l.bones), None)
            if bone_owner is not None and bone_owner.bones:
                if not self.selected_bone_id or not any(b.id == self.selected_bone_id for b in bone_owner.bones):
                    self.select_bone(bone_owner.bones[0].id)
        self.scene_dirty.emit()

    def _is_fbf_context(self) -> bool:
        """True when the selected layer is a SwitchLayer (FBF) or a child inside one."""
        sel = self.get_selected_layer()
        if isinstance(sel, SwitchLayer):
            return True
        if sel is not None:
            def _parent_is_switch(items: list[Layer]) -> bool:
                for it in items:
                    if isinstance(it, SwitchLayer) and any(c.id == sel.id for c in it.children):
                        return True
                    if it.children and _parent_is_switch(it.children):
                        return True
                return False
            return _parent_is_switch(self.doc.layers)
        return False

    def _find_enclosing_bone_layer(self, layer_id: str | None) -> BoneLayer | None:
        if not layer_id:
            return None

        def _dfs(items: list[Layer], current_bone: BoneLayer | None) -> BoneLayer | None:
            for lyr in items:
                next_bone = lyr if isinstance(lyr, BoneLayer) else current_bone
                if lyr.id == layer_id:
                    return next_bone
                res = _dfs(lyr.children, next_bone)
                if res is not None:
                    return res
            return None

        return _dfs(self.doc.layers, None)

    def _sync_tool_for_selected_layer(self) -> None:
        """Keep active_tool aligned with visible toolbar sections so no hidden tool stays orphaned."""
        draw_only = {
            ToolType.SELECT, ToolType.TRANSFORM_POINTS, ToolType.PEN, ToolType.CURVATURE,
            ToolType.BRUSH, ToolType.DRAW_SHAPE, ToolType.RECTANGLE, ToolType.ELLIPSE,
            ToolType.BLOB_BRUSH, ToolType.SCATTER_BRUSH, ToolType.ERASER, ToolType.POINT_REDUCTION,
            ToolType.DELETE_EDGE, ToolType.MAGNET, ToolType.PERSPECTIVE_POINTS, ToolType.SHEAR_POINTS,
            ToolType.BEND_POINTS, ToolType.NOISE, ToolType.TEXT, ToolType.SELECT_SHAPE,
            ToolType.PAINT_BUCKET, ToolType.CREATE_SHAPE, ToolType.DELETE_SHAPE, ToolType.EYEDROPPER,
            ToolType.LINE_WIDTH, ToolType.HIDE_EDGE, ToolType.STROKE_EXPOSURE, ToolType.CURVE_PROFILE,
            ToolType.COLOR_POINTS, ToolType.SHAPE_BUILDER,
        }
        bone_only = {
            ToolType.ADD_BONE, ToolType.SKETCH_BONES, ToolType.SELECT_BONE, ToolType.REPARENT_BONE,
            ToolType.BONE_STRENGTH, ToolType.OFFSET_BONE, ToolType.BIND_POINTS, ToolType.POSE_BONE,
            ToolType.IK_POSE, ToolType.FORCE,
        }
        sel = self.get_selected_layer()
        new_tool: ToolType | None = None
        if sel is None:
            if self.active_tool in draw_only or self.active_tool in bone_only:
                new_tool = ToolType.TRANSFORM
        elif isinstance(sel, BoneLayer):
            if self.active_tool in draw_only:
                new_tool = ToolType.SELECT_BONE if sel.bones else ToolType.ADD_BONE
        elif not isinstance(sel, VectorLayer):
            if self.active_tool in draw_only:
                new_tool = ToolType.TRANSFORM
            elif self._find_bone_layer_for_layer(sel) is None and self.active_tool in bone_only:
                new_tool = ToolType.TRANSFORM
        else:
            if self._find_bone_layer_for_layer(sel) is None and self.active_tool in bone_only:
                new_tool = ToolType.SELECT
        if new_tool is not None and new_tool != self.active_tool:
            self.active_tool = new_tool
            self.tool_changed.emit(new_tool)

    def select_layer(self, layer_id: str | None) -> None:
        if layer_id != self.selected_layer_id:
            self.selected_path_idx = None
            self.selected_path_indices = []
        self.selected_layer_id = layer_id
        self.selected_layer_ids = [layer_id] if layer_id else []
        enclosing_bone = self._find_enclosing_bone_layer(layer_id) if layer_id else None
        if enclosing_bone is None or (
            self.selected_bone_id and enclosing_bone.get_bone(self.selected_bone_id) is None
        ):
            self.selected_bone_id = None
            self.selected_bone_ids = []
        self._sync_tool_for_selected_layer()
        self.selection_changed.emit()
        self.scene_dirty.emit()

    def get_selected_object_layers(self) -> list[Layer]:
        """Return all currently selected non-BoneLayer layers (supports multi-selection)."""
        ids = list(self.selected_layer_ids or ([self.selected_layer_id] if self.selected_layer_id else []))
        out: list[Layer] = []
        seen: set[str] = set()
        for lid in ids:
            if lid in seen:
                continue
            seen.add(lid)
            lyr = self.doc.find_layer(lid)
            if lyr is not None and not isinstance(lyr, BoneLayer):
                out.append(lyr)
        return out

    def get_selected_layer(self) -> Layer | None:
        if not self.selected_layer_id:
            return None
        return self.doc.find_layer(self.selected_layer_id)

    def add_layer(self, layer_kind: str) -> Layer:
        if layer_kind == "vector":
            layer: Layer = VectorLayer(name=f"Vector {len(self.doc.layers) + 1}")
        elif layer_kind == "bone":
            layer = BoneLayer(name=f"Bone Rig {len(self.doc.layers) + 1}")
        elif layer_kind == "switch":
            layer = SwitchLayer(name=f"Switch {len(self.doc.layers) + 1}")
        elif layer_kind == "group":
            layer = GroupLayer(name=f"Group {len(self.doc.layers) + 1}")
        elif layer_kind == "audio_visualizer":
            cx_d = float(self.doc.width) * 0.5
            cy_d = float(self.doc.height) * 0.5
            layer = AudioVisualizerLayer(
                name=f"Audio Spectrum {len(self.doc.layers) + 1}",
                origin_x=cx_d,
                origin_y=cy_d,
            )
        elif layer_kind == "wind":
            cx_d = float(self.doc.width) * 0.5
            cy_d = float(self.doc.height) * 0.5
            layer = WindLayer(name=f"Wind ខ្យល់ {len(self.doc.layers) + 1}")
            layer.tracks["x"].default_value = cx_d
            layer.tracks["y"].default_value = cy_d
        else:
            layer = ImageLayer(name=f"Image {len(self.doc.layers) + 1}")
        self._align_layer_to_active_camera_plane(layer)
        sel = self.get_selected_layer()
        if layer_kind == "vector" and isinstance(sel, (VideoLayer, ImageLayer)):
            total = max(1, self.doc.total_frames)
            fps = max(1, self.doc.fps)
            if any(isinstance(l, VideoLayer) for l in self.doc.layers) and total > fps * 10:
                cs = max(0, self.current_frame)
                layer.clip_start_frame = cs
                layer.clip_end_frame = min(total - 1, cs + fps * 5)
            self.doc.layers.append(layer)
        else:
            self._insert_layer_at_active(layer)
        self.select_layer(layer.id)
        self.document_changed.emit()
        self.scene_dirty.emit()
        return layer

    def _align_layer_to_active_camera_plane(self, layer: Layer) -> None:
        """Align a newly created/empty layer to face the current 3D camera / 3D orbit view plane."""
        from src.core.interpolation.evaluator import evaluate_camera
        cam = evaluate_camera(self.doc, float(self.current_frame))
        v3d_p = max(0.0, min(1.0, float(getattr(self, "view_3d_progress", 0.0)))) if getattr(self, "view_3d_enabled", False) else 0.0
        eff_yaw = float(cam.yaw_y) + float(getattr(self, "view_3d_yaw", 0.0)) * v3d_p
        eff_pitch = float(cam.pitch_x) + float(getattr(self, "view_3d_pitch", 0.0)) * v3d_p
        if abs(eff_yaw) <= 1e-4 and abs(eff_pitch) <= 1e-4:
            return
        rx_tr = layer.tracks.get("rotate_x")
        ry_tr = layer.tracks.get("rotate_y")
        if rx_tr is None or ry_tr is None:
            return
        if abs(rx_tr.default_value) > 1e-4 or abs(ry_tr.default_value) > 1e-4:
            return
        if rx_tr.keyframes or ry_tr.keyframes:
            return
        if abs(layer.origin_x) < 1e-4 and abs(layer.origin_y) < 1e-4:
            layer.origin_x = float(self.doc.width) * 0.5
            layer.origin_y = float(self.doc.height) * 0.5
        ry_tr.default_value = round(-eff_yaw, 3)
        rx_tr.default_value = round(-eff_pitch, 3)

    def _insert_layer_at_active(self, new_layer: Layer, allow_into_container: bool = False) -> None:
        """Insert *new_layer* inside the active container (if allowed) or right above the active layer in its parent."""
        sel_id = self.selected_layer_id
        if sel_id:
            if allow_into_container:
                sel = self.doc.find_layer(sel_id)
                if isinstance(sel, (BoneLayer, GroupLayer, SwitchLayer, ParticleLayer, WindLayer)) and not isinstance(new_layer, BoneLayer):
                    sel.children.append(new_layer)
                    return

            def _find_list(layers: list[Layer]) -> tuple[list[Layer], int] | None:
                for i, lyr in enumerate(layers):
                    if lyr.id == sel_id:
                        return (layers, i)
                    ch = getattr(lyr, "children", None)
                    if ch:
                        res = _find_list(ch)
                        if res is not None:
                            return res
                return None

            found = _find_list(self.doc.layers)
            if found is not None:
                lst, idx = found
                lst.insert(idx + 1, new_layer)
                return
        self.doc.layers.append(new_layer)

    def add_wind_layer(
        self,
        x: float | None = None,
        y: float | None = None,
        angle: float = 0.0,
        strength: float = 65.0,
        radius: float = 280.0,
    ) -> WindLayer:
        """Create and select a directional Wind Field layer at `(x, y)` (default stage center)."""
        wx = float(self.doc.width) * 0.5 if x is None else float(x)
        wy = float(self.doc.height) * 0.5 if y is None else float(y)
        layer = WindLayer(
            name=f"Wind ខ្យល់ {len(self.doc.layers) + 1}",
            wind_angle=float(angle),
            wind_strength=float(strength),
            wind_radius=max(30.0, float(radius)),
        )
        layer.tracks["x"].default_value = wx
        layer.tracks["y"].default_value = wy
        self.doc.layers.append(layer)
        self.select_layer(layer.id)
        self.document_changed.emit()
        self.scene_dirty.emit()
        return layer

    def add_25d_parallax_background(self) -> list[VectorLayer]:
        """Create a 5-plane 2.5D depth-separated background/foreground stack for Camera parallax."""
        from src.core.math.vec2 import Vec2
        from src.core.model.shapes import ShapeStyle, VectorPath, VectorPoint, make_rectangle_path

        w = float(self.doc.width or 1280)
        h = float(self.doc.height or 720)
        pad_x = w * 0.35

        def _poly(pts: list[tuple[float, float]], fill_hex: str, name: str) -> VectorPath:
            st = ShapeStyle(fill_enabled=True, fill_color=fill_hex, stroke_enabled=False)
            return VectorPath(
                name=name,
                closed=True,
                points=[VectorPoint(Vec2(px, py)) for px, py in pts],
                style=st,
            )

        sky_st = ShapeStyle(fill_enabled=True, fill_color="#1E3A5F", stroke_enabled=False)
        sky_rect = make_rectangle_path(-pad_x, -h * 0.25, w + pad_x * 2.0, h * 1.5, sky_st)
        sky_rect.name = "Sky Backdrop"

        far_mtn = _poly(
            [
                (-pad_x, h * 1.15),
                (-pad_x, h * 0.62),
                (w * 0.12, h * 0.36),
                (w * 0.36, h * 0.56),
                (w * 0.62, h * 0.28),
                (w * 0.88, h * 0.52),
                (w + pad_x, h * 0.38),
                (w + pad_x, h * 1.15),
            ],
            "#2B4C7E",
            "Far Mountains",
        )
        mid_hills = _poly(
            [
                (-pad_x, h * 1.15),
                (-pad_x, h * 0.70),
                (w * 0.25, h * 0.56),
                (w * 0.55, h * 0.68),
                (w * 0.85, h * 0.54),
                (w + pad_x, h * 0.66),
                (w + pad_x, h * 1.15),
            ],
            "#1F5B5E",
            "Midground Hills",
        )
        ground_st = ShapeStyle(fill_enabled=True, fill_color="#193C3B", stroke_enabled=False)
        ground_rect = make_rectangle_path(-pad_x, h * 0.76, w + pad_x * 2.0, h * 0.45, ground_st)
        ground_rect.name = "Ground Plane"

        fg_left = _poly(
            [(-pad_x, h * 1.15), (-pad_x, h * 0.48), (w * 0.08, h * 0.72), (w * 0.14, h * 1.15)],
            "#0D1F23",
            "Foreground Left",
        )
        fg_right = _poly(
            [(w + pad_x, h * 1.15), (w + pad_x, h * 0.44), (w * 0.90, h * 0.74), (w * 0.85, h * 1.15)],
            "#0D1F23",
            "Foreground Right",
        )

        specs = [
            ("BG 1: Sky / Horizon (Z -1200)", -1200.0, "#38BDF8", [sky_rect]),
            ("BG 2: Far Mountains (Z -720)", -720.0, "#6366F1", [far_mtn]),
            ("BG 3: Midground Hills (Z -320)", -320.0, "#10B981", [mid_hills]),
            ("Stage: Ground Plane (Z 0)", 0.0, "#F59E0B", [ground_rect]),
            ("FG: Foreground Framing (Z +160)", 160.0, "#EC4899", [fg_left, fg_right]),
        ]

        own_tx = self.begin_undo_transaction("Create 2.5D Parallax Background")
        created: list[VectorLayer] = []
        for idx, (lname, z_val, col, paths) in enumerate(specs):
            lyr = VectorLayer(name=lname, paths=paths, layer_color=col)
            lyr.tracks["z"].default_value = z_val
            # Insert background planes at bottom (index 0..3) and foreground at top
            if z_val <= 0.0:
                self.doc.layers.insert(idx, lyr)
            else:
                self.doc.layers.append(lyr)
            created.append(lyr)
        if created:
            self.select_layer(created[3].id)
        if own_tx:
            self.commit_undo_transaction()
        self.document_changed.emit()
        self.scene_dirty.emit()
        return created

    def add_blur_glass_layer(
        self,
        x: float = 440.0,
        y: float = 260.0,
        width: float = 400.0,
        height: float = 160.0,
        blur_radius: float = 18.0,
    ) -> VectorLayer:
        """Create a frosted Blur Glass / Censor Box VectorLayer on top of video layers."""
        from src.core.model.shapes import ShapeStyle, make_rectangle_path

        st = ShapeStyle(
            fill_enabled=False,
            stroke_enabled=True,
            stroke_color="#94A3B8",
            stroke_width=1.5,
        )
        vpath = make_rectangle_path(x, y, width, height, st)
        total = max(1, self.doc.total_frames)
        fps = max(1, self.doc.fps)
        cs = max(0, self.current_frame)
        ce = min(total - 1, cs + fps * 5)
        layer = VectorLayer(
            name="Blur Glass",
            paths=[vpath],
            backdrop_blur=float(blur_radius),
            clip_start_frame=cs,
            clip_end_frame=ce if ce > cs else 0,
        )
        self.doc.layers.append(layer)
        self.select_layer(layer.id)
        self.document_changed.emit()
        self.scene_dirty.emit()
        return layer

    def add_adjustment_layer(self, preset: str = "warm_cinema") -> FilterLayer:
        """Insert a non-destructive Photoshop-style Color / Filter Adjustment Layer."""
        presets: dict[str, tuple[str, dict[str, float | str]]] = {
            "warm_cinema": ("Adj: Warm Cinema", {"color_lut": "teal_orange", "color_contrast": 0.14, "color_temperature": 0.18, "color_vignette": 0.25}),
            "cool_moody": ("Adj: Cool Moody", {"color_lut": "bleach", "color_temperature": -0.22, "color_saturation": -0.15, "color_vignette": 0.30}),
            "bw_noir": ("Adj: B&W Noir", {"color_saturation": -1.0, "color_contrast": 0.35, "color_vignette": 0.38}),
            "high_contrast": ("Adj: Vivid Pop", {"color_contrast": 0.28, "color_saturation": 0.24, "color_clarity": 0.25, "color_brilliance": 0.16}),
            "soft_blur": ("Adj: Dream Glow", {"layer_blur": 4.5, "color_fade": 0.15, "face_brighten": 0.12}),
            "vignette": ("Adj: Focus Vignette", {"color_vignette": 0.55, "color_contrast": 0.10}),
        }
        title, props = presets.get(preset, presets["warm_cinema"])
        fl = FilterLayer(name=title)
        for k, v in props.items():
            if hasattr(fl, k):
                setattr(fl, k, v)
        self._insert_layer_at_active(fl)
        self.select_layer(fl.id)
        self.document_changed.emit()
        self.scene_dirty.emit()
        return fl

    def ensure_vector_layer(self) -> VectorLayer:
        layer = self.get_selected_layer()
        if isinstance(layer, VectorLayer):
            return layer
        if isinstance(layer, SwitchLayer):
            from src.core.interpolation.evaluator import evaluate_track
            has_kf_at_curr = any(k.frame == self.current_frame for k in layer.active_child_track.keyframes)
            if has_kf_at_curr or self.current_frame == 0:
                active_id = str(evaluate_track(layer.active_child_track, float(self.current_frame)))
                target = next((c for c in layer.children if c.id == active_id and isinstance(c, VectorLayer)), None)
                if target is not None:
                    return target
                if self.current_frame == 0:
                    first_vec = next((c for c in layer.children if isinstance(c, VectorLayer)), None)
                    if first_vec is not None:
                        return first_vec
            frame_v = VectorLayer(name=f"Frame {self.current_frame}")
            layer.children.append(frame_v)
            layer.active_child_track.set_keyframe(self.current_frame, frame_v.id, InterpolationType.STEP)
            self.document_changed.emit()
            return frame_v
        new_layer = VectorLayer(name="Vector Layer")
        self.doc.layers.append(new_layer)
        self.selected_layer_id = new_layer.id
        self.selected_layer_ids = [new_layer.id]
        self.document_changed.emit()
        self.selection_changed.emit()
        return new_layer

    def ensure_subtitle_layer(self) -> SubtitleLayer:
        """Return existing SubtitleLayer or create one positioned at the bottom of the stage."""
        for lyr in self.doc.layers:
            if isinstance(lyr, SubtitleLayer):
                return lyr
        w = round(self.doc.width * 0.84, 1)
        h = round(max(48.0, self.doc.height * 0.09), 1)
        sub_l = SubtitleLayer(name="Subtitles / CC", width=w, height=h)
        sub_l.tracks["x"].default_value = round((self.doc.width - w) * 0.5, 1)
        sub_l.tracks["y"].default_value = round(self.doc.height - h - 24.0, 1)
        self.doc.layers.append(sub_l)
        self.document_changed.emit()
        self.scene_dirty.emit()
        return sub_l

    def ensure_bone_layer(self) -> BoneLayer:
        """Return active/enclosing BoneLayer, or wrap the selected layer (and its companion mesh/owner) into a new BoneLayer."""
        sel = self.get_selected_layer()
        if isinstance(sel, BoneLayer):
            return sel
        enc = self._find_enclosing_bone_layer(self.selected_layer_id)
        if enc is not None:
            return enc
        bl = BoneLayer(name="Bone Layer")
        if sel is not None:
            # Resolve companion mesh + owner pair so wrapping never leaves one inside BoneLayer and one outside!
            owner_lyr: Layer = sel
            comp_mesh: VectorLayer | None = None
            if isinstance(sel, VectorLayer) and getattr(sel, "mesh_enabled", False):
                found_owner = self._find_puppet_mesh_owner(sel.id)
                if found_owner is not None:
                    owner_lyr = found_owner
                    comp_mesh = sel
            elif getattr(sel, "mesh_layer_id", None):
                cand_m = self.doc.find_layer(sel.mesh_layer_id)
                if isinstance(cand_m, VectorLayer) and getattr(cand_m, "mesh_enabled", False):
                    comp_mesh = cand_m

            def _pop_by_id(items: list[Layer], lid: str) -> None:
                for i, it in enumerate(items):
                    if it.id == lid:
                        items.pop(i)
                        return
                    ch = getattr(it, "children", None)
                    if ch:
                        _pop_by_id(ch, lid)

            if comp_mesh is not None:
                _pop_by_id(self.doc.layers, comp_mesh.id)

            def _swap(items: list[Layer]) -> bool:
                for idx, item in enumerate(items):
                    if item.id == owner_lyr.id:
                        items[idx] = bl
                        bl.children.append(owner_lyr)
                        if comp_mesh is not None:
                            bl.children.append(comp_mesh)
                        return True
                    if getattr(item, "children", None) and _swap(item.children):
                        return True
                return False

            if not _swap(self.doc.layers):
                self.doc.layers.append(bl)
        else:
            self.doc.layers.append(bl)
        self.selected_layer_id = bl.id
        self.selected_layer_ids = [bl.id]
        self.document_changed.emit()
        self.selection_changed.emit()
        return bl

    def create_character_rig_template(self, name: str = "Hero") -> BoneLayer:
        """Create a Moho-standard 1-Bone-Layer character rig hierarchy with Masked Head & ordered limb groups."""
        char_name = name.strip() or "Hero"
        arm_back = GroupLayer(name="Arm Back", children=[VectorLayer(name="Arm Back Vector")])
        legs = GroupLayer(name="Legs", children=[VectorLayer(name="Legs Vector")])
        body = GroupLayer(name="Body", children=[VectorLayer(name="Body Vector")])
        head_mask = VectorLayer(name="Head Base [Mask]", mask_mode="mask")
        face = VectorLayer(name="Face / Eyes / Mouth", mask_mode="none")
        head = GroupLayer(name="Head", mask_mode="hide_all", children=[head_mask, face])
        arm_front = GroupLayer(name="Arm Front", children=[VectorLayer(name="Arm Front Vector")])

        rig = BoneLayer(
            name=char_name,
            children=[arm_back, legs, body, head, arm_front],
        )
        self.doc.layers.append(rig)
        self.select_layer(rig.id)
        self.document_changed.emit()
        self.scene_dirty.emit()
        return rig

    def convert_group_to_bone(self, group_layer_id: str) -> BoneLayer | None:
        """Convert an existing GroupLayer in-place into a BoneLayer while preserving all children & properties."""
        def _replace(items: list[Layer]) -> BoneLayer | None:
            for i, item in enumerate(items):
                if item.id == group_layer_id and isinstance(item, GroupLayer):
                    bone_lyr = BoneLayer(
                        id=item.id,
                        name=item.name,
                        visible=item.visible,
                        locked=item.locked,
                        blend_mode=item.blend_mode,
                        label_color=item.label_color,
                        origin_x=item.origin_x,
                        origin_y=item.origin_y,
                        mask_mode=item.mask_mode,
                        tracks=dict(item.tracks),
                        children=list(item.children),
                    )
                    items[i] = bone_lyr
                    return bone_lyr
                if getattr(item, "children", None):
                    res = _replace(item.children)
                    if res is not None:
                        return res
            return None

        converted = _replace(self.doc.layers)
        if converted is not None:
            self.select_layer(converted.id)
            self.document_changed.emit()
            self.scene_dirty.emit()
        return converted

    def convert_group_to_switch(self, group_layer_id: str) -> SwitchLayer | None:
        """Convert an existing GroupLayer in-place into a SwitchLayer while preserving all children."""
        from src.core.model.keyframes import KeyframeTrack
        from src.core.model.layers import SwitchLayer

        def _replace(items: list[Layer]) -> SwitchLayer | None:
            for i, item in enumerate(items):
                if item.id == group_layer_id and isinstance(item, GroupLayer):
                    first_cid = item.children[0].id if item.children else ""
                    sw_lyr = SwitchLayer(
                        id=item.id,
                        name=item.name,
                        visible=item.visible,
                        locked=item.locked,
                        blend_mode=item.blend_mode,
                        label_color=item.label_color,
                        origin_x=item.origin_x,
                        origin_y=item.origin_y,
                        mask_mode=item.mask_mode,
                        bound_bone_id=item.bound_bone_id,
                        face_camera=item.face_camera,
                        tracks=dict(item.tracks),
                        children=list(item.children),
                        active_child_track=KeyframeTrack("active_child", first_cid),
                    )
                    items[i] = sw_lyr
                    return sw_lyr
                if getattr(item, "children", None):
                    res = _replace(item.children)
                    if res is not None:
                        return res
            return None

        own_tx = self.begin_undo_transaction("Convert Group to Switch Layer")
        converted = _replace(self.doc.layers)
        if own_tx:
            self.commit_undo_transaction()
        if converted is not None:
            self.select_layer(converted.id)
            self.document_changed.emit()
            self.scene_dirty.emit()
        return converted

    def convert_to_smart_object(self) -> Layer | None:
        """Create a linked Smart Object (ReferenceLayer) instance synced to the original source layer."""
        from src.core.model.layers import ReferenceLayer
        src = self.get_selected_layer()
        if src is None:
            return None
        root_id = src.source_layer_id if isinstance(src, ReferenceLayer) and src.source_layer_id else src.id
        root_lyr = self.doc.find_layer(root_id) or src
        self.begin_undo_transaction("Convert to Smart Object")
        ref = ReferenceLayer(name=f"📦 Smart: {root_lyr.name}", source_layer_id=root_lyr.id)
        self.doc.layers.append(ref)
        self.select_layer(ref.id)
        self.commit_undo_transaction()
        self.document_changed.emit()
        self.scene_dirty.emit()
        return ref

    def edit_smart_object_source(self, layer_id: str | None = None) -> Layer | None:
        """Jump to the master source layer of a Smart Object so all linked instances update together."""
        from src.core.model.layers import ReferenceLayer
        lyr = self.doc.find_layer(layer_id) if layer_id else self.get_selected_layer()
        if not isinstance(lyr, ReferenceLayer) or not lyr.source_layer_id:
            return None
        src = self.doc.find_layer(lyr.source_layer_id)
        if src is None:
            return None
        src.visible = True
        self.select_layer(src.id)
        self.document_changed.emit()
        self.scene_dirty.emit()
        return src

    def set_stage_size(self, width: int, height: int) -> None:
        self.doc.width = max(64, int(width))
        self.doc.height = max(64, int(height))
        self.document_changed.emit()
        self.scene_dirty.emit()

    def set_gpu_acceleration(self, enabled: bool) -> None:
        from PySide6.QtCore import QSettings
        self.gpu_acceleration = bool(enabled)
        QSettings("2DCartoonStudio", "App").setValue("gpu_acceleration", self.gpu_acceleration)
        self.scene_dirty.emit()

    def set_display_quality(self, mode: str) -> None:
        """Set stage preview quality: 'full', 'fast' (no blur/shadow/glow), or 'outline'."""
        if mode in ("full", "fast", "outline") and mode != self.display_quality:
            self.display_quality = mode
            self.scene_dirty.emit()

    def report_process(self, message: str, percent: int = 0, running: bool = True) -> None:
        """Emit live process log + progress to the bottom status bar."""
        self.process_status_changed.emit(str(message), max(0, min(100, int(percent))), bool(running))

    def request_stop_process(self) -> None:
        """Request cancellation of the active background/UI process."""
        self._process_cancelled = True
        self.cancel_process_requested.emit()
        self.process_status_changed.emit("Stopping process...", 0, False)

    def move_layer_into(self, layer_id: str, new_parent_id: str | None, at_bottom: bool = False) -> bool:
        """Move *layer_id* into *new_parent_id* (Bone/Group/Switch) or root (None)."""
        if layer_id == new_parent_id:
            return False
        target_parent = self.doc.find_layer(new_parent_id) if new_parent_id else None
        if new_parent_id is not None and not isinstance(target_parent, (BoneLayer, GroupLayer, SwitchLayer, ParticleLayer, AudioVisualizerLayer, WindLayer)):
            return False

        # Find and remove layer from its current list
        found_layer: Layer | None = None
        def _pop(layers: list[Layer]) -> bool:
            nonlocal found_layer
            for idx, lyr in enumerate(layers):
                if lyr.id == layer_id:
                    found_layer = layers.pop(idx)
                    return True
                if getattr(lyr, "children", None) and _pop(lyr.children):
                    return True
            return False

        # Prevent dropping a parent into its own descendant
        if target_parent is not None:
            def _has_desc(root: Layer, tid: str) -> bool:
                for c in getattr(root, "children", []):
                    if c.id == tid or _has_desc(c, tid):
                        return True
                return False
            src_layer = self.doc.find_layer(layer_id)
            if src_layer is not None and _has_desc(src_layer, target_parent.id):
                return False

        if not _pop(self.doc.layers) or found_layer is None:
            return False
        if target_parent is None:
            if at_bottom:
                self.doc.layers.insert(0, found_layer)
            else:
                self.doc.layers.append(found_layer)
        else:
            target_parent.children.append(found_layer)
        self.select_layer(found_layer.id)
        self.document_changed.emit()
        self.scene_dirty.emit()
        return True

    def record_layer_order_change(
        self,
        container: object,
        prev_order_ids: list[str],
        new_layers: list[Layer],
    ) -> None:
        """Keyframe animated layer order when reordering at frame > 0 (or if already keyframed)."""
        track = getattr(container, "layer_order_track", None)
        if track is None:
            return
        if self.current_frame > 0 or track.keyframes:
            if not track.keyframes and prev_order_ids:
                track.set_keyframe(0, ",".join(prev_order_ids), InterpolationType.STEP)
            if hasattr(container, "animated_layer_order"):
                setattr(container, "animated_layer_order", True)
            track.set_keyframe(self.current_frame, ",".join(c.id for c in new_layers), InterpolationType.STEP)

    def move_layer_relative(self, layer_id: str, target_layer_id: str | None, position: str = "into") -> bool:
        """Reorder or reparent *layer_id* relative to *target_layer_id* ('above', 'below', or 'into')."""
        if not layer_id or layer_id == target_layer_id:
            return False
        if position == "into" or target_layer_id is None:
            return self.move_layer_into(layer_id, target_layer_id)

        src_layer = self.doc.find_layer(layer_id)
        tgt_layer = self.doc.find_layer(target_layer_id)
        if src_layer is None or tgt_layer is None:
            return False

        # Prevent dropping a parent into its own descendant
        def _has_desc(root: Layer, tid: str) -> bool:
            for c in getattr(root, "children", []):
                if c.id == tid or _has_desc(c, tid):
                    return True
            return False
        if _has_desc(src_layer, target_layer_id):
            return False

        def _find_owner(layers: list[Layer], owner: object, lid: str) -> tuple[object, list[Layer], int] | None:
            for idx, lyr in enumerate(layers):
                if lyr.id == lid:
                    return (owner, layers, idx)
                ch = getattr(lyr, "children", None)
                if ch:
                    res = _find_owner(ch, lyr, lid)
                    if res is not None:
                        return res
            return None

        src_owner_info = _find_owner(self.doc.layers, self.doc, layer_id)
        tgt_owner_info = _find_owner(self.doc.layers, self.doc, target_layer_id)
        src_owner = src_owner_info[0] if src_owner_info else None
        prev_order_ids = [c.id for c in src_owner_info[1]] if src_owner_info else []

        own_tx = self.begin_undo_transaction("Reorder Layer")
        found_layer: Layer | None = None

        def _pop(layers: list[Layer]) -> bool:
            nonlocal found_layer
            for idx, lyr in enumerate(layers):
                if lyr.id == layer_id:
                    found_layer = layers.pop(idx)
                    return True
                if getattr(lyr, "children", None) and _pop(lyr.children):
                    return True
            return False

        if not _pop(self.doc.layers) or found_layer is None:
            if own_tx:
                self.commit_undo_transaction()
            return False

        def _find_parent_list(layers: list[Layer]) -> tuple[list[Layer], int] | None:
            for idx, lyr in enumerate(layers):
                if lyr.id == target_layer_id:
                    return (layers, idx)
                ch = getattr(lyr, "children", None)
                if ch:
                    res = _find_parent_list(ch)
                    if res is not None:
                        return res
            return None

        loc = _find_parent_list(self.doc.layers)
        if loc is None:
            self.doc.layers.append(found_layer)
        else:
            dest_list, tgt_idx = loc
            # LayerPanel displays reversed(layers): visually 'above' = higher index, 'below' = lower index
            ins_idx = tgt_idx + 1 if position == "above" else tgt_idx
            dest_list.insert(max(0, min(len(dest_list), ins_idx)), found_layer)
            if tgt_owner_info is not None and src_owner is tgt_owner_info[0]:
                self.record_layer_order_change(src_owner, prev_order_ids, dest_list)

        if own_tx:
            self.commit_undo_transaction()
        self.select_layer(found_layer.id)
        self.document_changed.emit()
        self.scene_dirty.emit()
        return True

    def delete_selected_object(self) -> bool:
        """Delete the currently selected bone, shape, or layer (snapshot-undoable)."""
        layer = self.get_selected_layer()
        if layer is None:
            return False

        if (
            isinstance(layer, BoneLayer)
            and self.selected_bone_id
            and self.active_tool in (ToolType.SELECT_BONE, ToolType.ADD_BONE, ToolType.POSE_BONE, ToolType.IK_POSE)
        ):
            for idx, b in enumerate(layer.bones):
                if b.id == self.selected_bone_id:
                    own_tx = self.begin_undo_transaction(f"Delete {b.name}")
                    layer.bones.pop(idx)
                    self.selected_bone_id = None
                    self.selected_bone_ids = []
                    if own_tx:
                        self.commit_undo_transaction()
                    self.document_changed.emit()
                    self.selection_changed.emit()
                    self.scene_dirty.emit()
                    return True

        if (
            isinstance(layer, VectorLayer)
            and self.selected_path_idx is not None
            and 0 <= self.selected_path_idx < len(layer.paths)
        ):
            own_tx = self.begin_undo_transaction("Delete Shape")
            layer.paths.pop(self.selected_path_idx)
            self.selected_path_idx = None
            self.selected_path_indices = []
            if own_tx:
                self.commit_undo_transaction()
            self.document_changed.emit()
            self.selection_changed.emit()
            self.scene_dirty.emit()
            return True

        def _find_in(items: list[Layer], target_id: str) -> tuple[list[Layer], int, Layer] | None:
            for idx, lyr in enumerate(items):
                if lyr.id == target_id:
                    return (items, idx, lyr)
                res = _find_in(lyr.children, target_id)
                if res is not None:
                    return res
            return None

        found = _find_in(self.doc.layers, layer.id)
        if found is not None:
            parent_list, idx, target_layer = found
            own_tx = self.begin_undo_transaction(f"Delete {target_layer.name}")
            parent_list.pop(idx)
            self.selected_layer_id = self.doc.layers[-1].id if self.doc.layers else None
            self.selected_layer_ids = [self.selected_layer_id] if self.selected_layer_id else []
            self.selected_bone_id = None
            self.selected_bone_ids = []
            self.selected_path_idx = None
            self.selected_path_indices = []
            if own_tx:
                self.commit_undo_transaction()
            self.document_changed.emit()
            self.selection_changed.emit()
            self.scene_dirty.emit()
            return True
        return False

    def duplicate_layer(self, layer_id: str | None = None, select_new: bool = True) -> Layer | None:
        """Duplicate the specified (or currently selected) layer right above the original."""
        import copy

        target_id = layer_id or self.selected_layer_id
        if not target_id:
            return None

        found = self._find_layer_parent_list(target_id)
        if not found:
            return None
        lst, idx = found
        own_tx = self.begin_undo_transaction(f"Duplicate Layer: {lst[idx].name}")
        dup = copy.deepcopy(lst[idx])
        self._reid_cloned_layer(dup)
        dup.name = f"{dup.name} Copy"
        lst.insert(idx + 1, dup)
        if select_new:
            self.selected_layer_ids = [dup.id]
            self.selected_layer_id = dup.id
        if own_tx:
            self.commit_undo_transaction()
        self.document_changed.emit()
        self.selection_changed.emit()
        self.scene_dirty.emit()
        return dup

    def _reid_cloned_layer(self, lyr: Layer) -> None:
        """Assign fresh unique IDs recursively to a cloned layer and its vector paths/tracks."""
        import uuid
        lyr.id = uuid.uuid4().hex[:8]
        if isinstance(lyr, VectorLayer):
            id_map: dict[str, str] = {}
            for vp in lyr.paths:
                old_id = vp.id
                vp.id = uuid.uuid4().hex[:8]
                id_map[old_id] = vp.id
            if lyr.point_tracks and id_map:
                new_pt_tracks = {}
                for k, tr in lyr.point_tracks.items():
                    prefix = k.split(":", 1)[0]
                    nk = f"{id_map[prefix]}:{k.split(':', 1)[1]}" if prefix in id_map and ":" in k else k
                    tr.property_name = nk
                    new_pt_tracks[nk] = tr
                lyr.point_tracks = new_pt_tracks
        for c in getattr(lyr, "children", []):
            self._reid_cloned_layer(c)

    def _find_layer_parent_list(self, target_id: str) -> tuple[list[Layer], int] | None:
        def _dfs(items: list[Layer]) -> tuple[list[Layer], int] | None:
            for idx, item in enumerate(items):
                if item.id == target_id:
                    return (items, idx)
                children = getattr(item, "children", None)
                if children:
                    res = _dfs(children)
                    if res is not None:
                        return res
            return None
        return _dfs(self.doc.layers)

    def group_selected_layers(self) -> GroupLayer | None:
        """Wrap the active selected layer(s) into a new GroupLayer (Ctrl+G)."""
        ids = list(self.selected_layer_ids or ([self.selected_layer_id] if self.selected_layer_id else []))
        if not ids:
            return None

        def _extract(items: list[Layer]) -> tuple[list[Layer], list[Layer] | None, int]:
            collected: list[Layer] = []
            host_list: list[Layer] | None = None
            first_idx = len(items)
            i = 0
            while i < len(items):
                if items[i].id in ids:
                    if host_list is None:
                        host_list = items
                        first_idx = i
                    collected.append(items.pop(i))
                    continue
                if getattr(items[i], "children", None):
                    sub, h, idx = _extract(items[i].children)
                    if sub:
                        collected.extend(sub)
                        if host_list is None and h is not None:
                            host_list, first_idx = h, idx
                i += 1
            return collected, host_list, first_idx

        self.begin_undo_transaction("Group Selected Layers")
        picked, host, insert_idx = _extract(self.doc.layers)
        if not picked:
            self.commit_undo_transaction()
            return None
        grp = GroupLayer(
            name=picked[0].name + " Group" if len(picked) == 1 else f"Group ({len(picked)})",
            origin_x=float(self.doc.width) * 0.5,
            origin_y=float(self.doc.height) * 0.5,
            children=picked,
        )
        target_list = host if host is not None else self.doc.layers
        target_list.insert(min(insert_idx, len(target_list)), grp)
        self.commit_undo_transaction()
        self.select_layer(grp.id)
        self.document_changed.emit()
        self.scene_dirty.emit()
        return grp

    def toggle_clip_children_on_selected(self) -> bool:
        """Toggle Frame Clip on a GroupLayer (or wrap layer + sibling into a clipped frame)."""
        lyr = self.get_selected_layer()
        if lyr is None:
            return False
        self.begin_undo_transaction("Toggle Clip Frame")
        if isinstance(lyr, (GroupLayer, BoneLayer)) or getattr(lyr, "children", None):
            lyr.clip_children = not bool(getattr(lyr, "clip_children", False))
            res = bool(lyr.clip_children)
        else:
            # Find parent or doc.layers containing lyr + layer below it
            parent = self.doc.layers
            for cand in self.doc.layers:
                if getattr(cand, "children", None) and lyr in cand.children:
                    parent = cand.children
                    break
            idx = parent.index(lyr) if lyr in parent else -1
            if idx >= 1:
                below = parent[idx - 1]
                parent.remove(lyr)
                parent.remove(below)
                grp = GroupLayer(
                    name=f"{below.name} (Clip)",
                    origin_x=float(self.doc.width) * 0.5,
                    origin_y=float(self.doc.height) * 0.5,
                    clip_children=True,
                    children=[below, lyr],
                )
                parent.insert(idx - 1, grp)
                self.select_layer(grp.id)
                res = True
            else:
                res = False
        self.commit_undo_transaction()
        self.document_changed.emit()
        self.scene_dirty.emit()
        return res

    def set_isolation_group(self, group_id: str | None) -> str | None:
        """Isolate a GroupLayer/BoneLayer on stage (AI Isolation Mode) or None to exit."""
        if group_id and self.doc.find_layer(group_id) is None:
            group_id = None
        self.isolated_group_id = group_id
        self.document_changed.emit()
        self.scene_dirty.emit()
        return self.isolated_group_id

    def toggle_layer_solo(self, layer_id: str | None = None) -> bool:
        """Toggle Solo (S) visibility focus on a layer or selected layer."""
        lyr = self.doc.find_layer(layer_id) if layer_id else self.get_selected_layer()
        if lyr is None:
            return False
        new_val = not bool(getattr(lyr, "solo", False))
        self.begin_undo_transaction(f"Solo: {lyr.name}")
        lyr.solo = new_val
        self.commit_undo_transaction()
        self.document_changed.emit()
        self.scene_dirty.emit()
        return new_val

    def trim_selected_layer_clip(self, edge: str) -> bool:
        """Set clip_start_frame ('in'), clip_end_frame ('out'), or reset ('reset') on selected layer(s)."""
        layers = self._selected_editable_layers()
        if not layers:
            return False
        cur_f = int(self.current_frame)
        own_tx = self._undo_tx is None
        if own_tx:
            self.begin_undo_transaction(f"Clip Trim {edge}")
        for lyr in layers:
            if edge == "in":
                lyr.clip_start_frame = max(0, cur_f)
                if lyr.clip_end_frame > 0 and lyr.clip_end_frame < lyr.clip_start_frame:
                    lyr.clip_end_frame = 0
            elif edge == "out":
                lyr.clip_end_frame = max(0, cur_f)
                if lyr.clip_start_frame > lyr.clip_end_frame and lyr.clip_end_frame > 0:
                    lyr.clip_start_frame = 0
            else:
                lyr.clip_start_frame = 0
                lyr.clip_end_frame = 0
        if own_tx:
            self.commit_undo_transaction()
        self.scene_dirty.emit()
        return True

    def convert_image_layer_to_vector(
        self,
        layer_id: str | None,
        svg_text: str,
        *,
        image_path_fallback: str = "",
        unpad_2048: bool = False,
        hide_source: bool = True,
        auto_bind: bool = True,
    ) -> VectorLayer | None:
        """Convert an `ImageLayer` (or disk image + SVG) into an aligned editable `VectorLayer`."""
        import copy
        import os
        from pathlib import Path
        from src.core.rigging.solver import auto_bind_vector_layer_to_bones
        from src.core.serialization.svg_importer import parse_svg_to_vector_paths

        src_layer = self.doc.find_layer(layer_id) if layer_id else None
        img_layer = src_layer if isinstance(src_layer, ImageLayer) else None

        orig_w, orig_h = 0, 0
        if img_layer is not None and img_layer.width > 0 and img_layer.height > 0:
            orig_w, orig_h = int(round(img_layer.width)), int(round(img_layer.height))
        elif image_path_fallback and os.path.isfile(image_path_fallback):
            try:
                from PIL import Image

                with Image.open(image_path_fallback) as im:
                    orig_w, orig_h = im.size
            except Exception:
                orig_w, orig_h = 0, 0

        if unpad_2048 and orig_w > 0 and orig_h > 0:
            paths, _ = parse_svg_to_vector_paths(svg_text, unpad_unlimited_svg_2048=(orig_w, orig_h))
        elif orig_w > 0 and orig_h > 0:
            paths, _ = parse_svg_to_vector_paths(svg_text, target_size=(float(orig_w), float(orig_h)))
        else:
            paths, _ = parse_svg_to_vector_paths(svg_text)

        if not paths:
            return None

        own_tx = self.begin_undo_transaction("Convert Image to Vector (Unlimited-SVG)")
        base_name = img_layer.name if img_layer is not None else (Path(image_path_fallback).stem or "Vectorized")
        vlayer = VectorLayer(name=f"{base_name} (Vector)", paths=paths)

        if img_layer is not None:
            vlayer.origin_x = float(getattr(img_layer, "origin_x", 0.0))
            vlayer.origin_y = float(getattr(img_layer, "origin_y", 0.0))
            vlayer.bound_bone_id = getattr(img_layer, "bound_bone_id", None)
            for k, tr in img_layer.tracks.items():
                if not k.startswith("puppet:"):
                    vlayer.tracks[k] = copy.deepcopy(tr)
            self._insert_sibling_above(img_layer.id, vlayer)
            if hide_source:
                img_layer.visible = False
            enclosing_bl = self._find_enclosing_bone_layer(vlayer.id)
            if auto_bind and enclosing_bl is not None and enclosing_bl.bones and not vlayer.bound_bone_id:
                auto_bind_vector_layer_to_bones(vlayer, enclosing_bl)
        else:
            if orig_w > 0 and orig_h > 0:
                sc = min(1.0, (self.doc.width * 0.75) / orig_w, (self.doc.height * 0.75) / orig_h)
                vlayer.tracks["scale_x"].default_value = sc
                vlayer.tracks["scale_y"].default_value = sc
                vlayer.tracks["x"].default_value = (self.doc.width - orig_w * sc) * 0.5
                vlayer.tracks["y"].default_value = (self.doc.height - orig_h * sc) * 0.5
            self.doc.layers.append(vlayer)

        self.select_layer(vlayer.id)
        if own_tx:
            self.commit_undo_transaction()
        self.document_changed.emit()
        self.scene_dirty.emit()
        return vlayer
