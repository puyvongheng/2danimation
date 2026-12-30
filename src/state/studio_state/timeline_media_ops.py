"""Motion path, clipboard copy/paste, keyframe tracks, media import & audio."""
from __future__ import annotations

import copy

from src.core.interpolation.evaluator import evaluate_layer_transform
from src.core.interpolation.evaluator import smooth_layer_motion_path
from src.core.math.vec2 import Vec2
from src.core.model.bones import Bone
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import BoneLayer
from src.core.model.layers import GroupLayer
from src.core.model.layers import ImageLayer
from src.core.model.layers import Layer
from src.core.model.layers import SwitchLayer
from src.core.model.layers import VectorLayer
from src.core.model.layers import VideoLayer
from src.core.model.types import InterpolationType


class TimelineMediaOpsMixin:
    """Motion path, clipboard copy/paste, keyframe tracks, media import & audio."""

    def smooth_motion_path(self) -> bool:
        layer = self.get_selected_layer()
        if layer is None:
            return False
        if smooth_layer_motion_path(layer):
            self.scene_dirty.emit()
            return True
        return False

    def reverse_selected_layer_keyframes(self, include_children: bool = True) -> int:
        """Reverse keyframe order of selected layer (and child layers) in time."""
        from src.core.interpolation.timing import reverse_layer_keyframes
        layer = self.get_selected_layer()
        if layer is None:
            return 0
        own_tx = self.begin_undo_transaction("Reverse Keyframes")
        cnt = reverse_layer_keyframes(layer, include_children=include_children)
        if own_tx:
            self.commit_undo_transaction()
        if cnt > 0:
            self.scene_dirty.emit()
        return cnt

    def scale_selected_layer_timing(self, factor: float, include_children: bool = True) -> int:
        """Scale keyframe timing speed of selected layer (0.5=2x faster, 2.0=2x slower)."""
        from src.core.interpolation.timing import scale_layer_timing
        layer = self.get_selected_layer()
        if layer is None:
            return 0
        own_tx = self.begin_undo_transaction(f"Retime Layer ({factor}x)")
        cnt = scale_layer_timing(layer, factor, include_children=include_children)
        if own_tx:
            self.commit_undo_transaction()
        if cnt > 0:
            self.scene_dirty.emit()
        return cnt

    def ping_pong_selected_layer_keyframes(self, include_children: bool = True) -> int:
        """Append a mirrored return pass to make selected layer's keyframes loop seamlessly."""
        from src.core.interpolation.timing import bake_layer_ping_pong
        layer = self.get_selected_layer()
        if layer is None:
            return 0
        own_tx = self.begin_undo_transaction("Bake Ping-Pong Loop")
        cnt = bake_layer_ping_pong(layer, include_children=include_children)
        if own_tx:
            self.commit_undo_transaction()
        if cnt > 0:
            self.scene_dirty.emit()
        return cnt

    def quantize_selected_layer_keyframes(
        self,
        step: int = 2,
        *,
        set_step_interpolation: bool = False,
        include_children: bool = True,
    ) -> int:
        """Snap selected layer's keyframes onto multiples of *step* frames (e.g. 2s/3s)."""
        from src.core.interpolation.timing import quantize_layer_keyframes
        layer = self.get_selected_layer()
        if layer is None:
            return 0
        own_tx = self.begin_undo_transaction(f"Snap Keyframes to {step}s")
        cnt = quantize_layer_keyframes(
            layer,
            step=step,
            set_step_interpolation=set_step_interpolation,
            include_children=include_children,
        )
        if own_tx:
            self.commit_undo_transaction()
        if cnt > 0:
            self.scene_dirty.emit()
        return cnt

    def stagger_selected_group_children(self, step_frames: int = 2, *, reverse: bool = False) -> int:
        """Cascade child layer animations inside the selected Group/Bone layer."""
        from src.core.interpolation.timing import stagger_children_timing
        layer = self.get_selected_layer()
        if layer is None or not getattr(layer, "children", None):
            return 0
        own_tx = self.begin_undo_transaction(f"Stagger Children (+{step_frames}f)")
        cnt = stagger_children_timing(layer, step_frames=step_frames, reverse=reverse)
        if own_tx:
            self.commit_undo_transaction()
        if cnt > 0:
            self.scene_dirty.emit()
        return cnt

    def simplify_selected_layer_keyframes(self, tolerance: float = 0.05, include_children: bool = True) -> int:
        """Remove redundant flat/collinear middle keyframes on the selected layer."""
        from src.core.interpolation.timing import simplify_layer_keyframes
        layer = self.get_selected_layer()
        if layer is None:
            return 0
        own_tx = self.begin_undo_transaction("Simplify Redundant Keyframes")
        cnt = simplify_layer_keyframes(layer, tolerance=tolerance, include_children=include_children)
        if own_tx:
            self.commit_undo_transaction()
        if cnt > 0:
            self.scene_dirty.emit()
        return cnt

    def copy_selected_bones(self) -> int:
        """Copy selected bone(s) including strength, limits, and dynamics."""
        import copy
        layer = self.get_selected_layer()
        if not isinstance(layer, BoneLayer):
            return 0
        bids = list(self.selected_bone_ids) or ([self.selected_bone_id] if self.selected_bone_id else [])
        self._copied_bones = [copy.deepcopy(b) for b in layer.bones if b.id in bids]
        return len(self._copied_bones)

    def paste_bones(self) -> int:
        """Paste copied bone(s) into the active BoneLayer, remapping internal parent links."""
        import copy
        import uuid
        if not self._copied_bones:
            return 0
        layer = self.get_selected_layer()
        if not isinstance(layer, BoneLayer):
            layer = next((l for l in self.doc.layers if isinstance(l, BoneLayer)), None)
        if layer is None:
            return 0
        id_map: dict[str, str] = {}
        clones: list[Bone] = []
        for src in self._copied_bones:
            nb = copy.deepcopy(src)
            nb.id = uuid.uuid4().hex[:8]
            nb.name = f"{src.name}_copy"
            id_map[src.id] = nb.id
            clones.append(nb)
        for nb in clones:
            if nb.parent_id in id_map:
                nb.parent_id = id_map[nb.parent_id]
            elif nb.parent_id is None:
                nb.position = nb.position + Vec2(24.0, 0.0)
            layer.bones.append(nb)
        if clones:
            self.select_bone(clones[-1].id)
        self.document_changed.emit()
        return len(clones)

    @staticmethod
    def _system_clipboard_sig() -> tuple | None:
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance()
        if app is None:
            return None
        cb = app.clipboard()
        if cb is None:
            return None
        mime = cb.mimeData()
        if mime is None:
            return None
        has_img = bool(mime.hasImage())
        urls = tuple(u.toString() for u in mime.urls()[:4]) if mime.hasUrls() else ()
        txt = mime.text()[:200] if mime.hasText() else ""
        if not has_img and not urls and not txt.strip():
            return None
        return (has_img, urls, txt)

    def _paste_from_system_clipboard(self) -> int:
        """Paste an image, image/SVG file URL, SVG markup, or plain text from the OS clipboard."""
        from pathlib import Path
        import tempfile
        import uuid
        from PySide6.QtGui import QImage
        from PySide6.QtWidgets import QApplication

        app = QApplication.instance()
        if app is None:
            return 0
        cb = app.clipboard()
        if cb is None:
            return 0
        mime = cb.mimeData()
        if mime is None:
            return 0

        if mime.hasImage():
            qimg = cb.image()
            if qimg.isNull():
                raw_img = mime.imageData()
                if isinstance(raw_img, QImage):
                    qimg = raw_img
            if not qimg.isNull():
                if self.current_file_path is not None:
                    out_dir = self.get_project_asset_dir("images")
                else:
                    out_dir = Path(tempfile.gettempdir()) / "agy_pasted_images"
                out_dir.mkdir(parents=True, exist_ok=True)
                fname = f"pasted_{uuid.uuid4().hex[:8]}.png"
                out_path = out_dir / fname
                if qimg.save(str(out_path), "PNG"):
                    n_img = sum(1 for l in self.doc.layers if isinstance(l, ImageLayer)) + 1
                    own_tx = self.begin_undo_transaction("Paste Image")
                    layer = ImageLayer(
                        name=f"Pasted Image {n_img}",
                        image_path=str(out_path),
                        width=float(qimg.width()),
                        height=float(qimg.height()),
                    )
                    self._insert_layer_at_active(layer, allow_into_container=False)
                    self.select_layer(layer.id)
                    if own_tx:
                        self.commit_undo_transaction()
                    self.document_changed.emit()
                    self.selection_changed.emit()
                    self.scene_dirty.emit()
                    return 1

        if mime.hasUrls():
            count = 0
            for url in mime.urls():
                if not url.isLocalFile():
                    continue
                lf = url.toLocalFile()
                ext = Path(lf).suffix.lower()
                if ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".svg", ".eps", ".ai"):
                    res = self.import_media(lf)
                    if not res.startswith(("File not found", "Invalid", "No vector")):
                        count += 1
            if count > 0:
                return count

        if mime.hasText():
            txt = mime.text().strip()
            if txt:
                if "<svg" in txt.lower() and "</svg>" in txt.lower():
                    from src.core.serialization.svg_importer import parse_svg_to_vector_paths
                    try:
                        paths = parse_svg_to_vector_paths(txt)
                    except Exception:
                        paths = []
                    if paths:
                        own_tx = self.begin_undo_transaction("Paste SVG")
                        vl = VectorLayer(name="Pasted SVG", paths=paths)
                        self._insert_layer_at_active(vl, allow_into_container=False)
                        self.select_layer(vl.id)
                        if own_tx:
                            self.commit_undo_transaction()
                        self.document_changed.emit()
                        self.selection_changed.emit()
                        self.scene_dirty.emit()
                        return 1
                own_tx = self.begin_undo_transaction("Paste Text")
                self.insert_text_or_speech_bubble(txt, speech_bubble=False)
                if own_tx:
                    self.commit_undo_transaction()
                return 1
        return 0

    def copy_selected(self) -> int:
        """Copy selected layers (multi-layer), bones, or selected/all vector shapes."""
        import copy

        self._copied_layers = []
        sel_ids = list(dict.fromkeys(i for i in (self.selected_layer_ids or []) if i))
        if len(sel_ids) >= 2:
            sel_layers = [lyr for lid in sel_ids if (lyr := self.doc.find_layer(lid)) is not None]
            if len(sel_layers) >= 2:
                self._copied_layers = [copy.deepcopy(lyr) for lyr in sel_layers]
                self._copied_shapes = []
                self._internal_clip_sys_sig = self._system_clipboard_sig()
                return len(self._copied_layers)

        layer = self.get_selected_layer()
        if isinstance(layer, BoneLayer):
            cnt = self.copy_selected_bones()
            if cnt:
                self._internal_clip_sys_sig = self._system_clipboard_sig()
            return cnt
        if isinstance(layer, VectorLayer) and layer.paths:
            valid_indices = list(
                dict.fromkeys(i for i in (self.selected_path_indices or []) if 0 <= i < len(layer.paths))
            )
            if valid_indices:
                self._copied_shapes = [copy.deepcopy(layer.paths[i]) for i in valid_indices]
            elif self.selected_path_idx is not None and 0 <= self.selected_path_idx < len(layer.paths):
                self._copied_shapes = [copy.deepcopy(layer.paths[self.selected_path_idx])]
            else:
                self._copied_shapes = [copy.deepcopy(p) for p in layer.paths]
            self._copied_shapes_source_layer_id = layer.id
            self._internal_clip_sys_sig = self._system_clipboard_sig()
            return len(self._copied_shapes)
        return 0

    def paste_selected(self) -> int:
        """Paste copied layers, bones, vector shapes, or OS clipboard image/text."""
        import copy
        import uuid

        cur_sig = self._system_clipboard_sig()
        has_internal = bool(self._copied_layers or self._copied_bones or self._copied_shapes)
        if cur_sig is not None and (not has_internal or cur_sig != getattr(self, "_internal_clip_sys_sig", None)):
            pasted_sys = self._paste_from_system_clipboard()
            if pasted_sys > 0:
                return pasted_sys

        if self._copied_layers:
            own_tx = self.begin_undo_transaction("Paste Layer(s)")
            anchor_id = self.selected_layer_id
            found = self._find_layer_parent_list(anchor_id) if anchor_id else None
            target_list, insert_idx = (found[0], found[1] + 1) if found is not None else (self.doc.layers, len(self.doc.layers))
            new_ids: list[str] = []
            for src in self._copied_layers:
                dup = copy.deepcopy(src)
                self._reid_cloned_layer(dup)
                dup.name = f"{dup.name} Copy"
                for axis in ("x", "y"):
                    if axis in dup.tracks:
                        tr = dup.tracks[axis]
                        tr.default_value = float(tr.default_value) + 16.0
                        for kf in tr.keyframes:
                            kf.value = float(kf.value) + 16.0
                    else:
                        dup.tracks[axis] = KeyframeTrack(axis, 16.0)
                target_list.insert(insert_idx, dup)
                insert_idx += 1
                new_ids.append(dup.id)
            if new_ids:
                self.selected_layer_ids = new_ids
                self.selected_layer_id = new_ids[-1]
            if own_tx:
                self.commit_undo_transaction()
            self.document_changed.emit()
            self.selection_changed.emit()
            self.scene_dirty.emit()
            return len(new_ids)

        layer = self.get_selected_layer()
        if isinstance(layer, BoneLayer) and self._copied_bones:
            return self.paste_bones()
        if isinstance(layer, VectorLayer) and self._copied_shapes:
            same_layer = layer.id == self._copied_shapes_source_layer_id
            own_tx = self.begin_undo_transaction("Paste Shape(s)")
            pasted_indices: list[int] = []
            for src in self._copied_shapes:
                np = copy.deepcopy(src)
                np.id = uuid.uuid4().hex[:8]
                np.name = f"{src.name}_copy"
                if same_layer:
                    for pt in np.points:
                        pt.pos = pt.pos + Vec2(16.0, 16.0)
                        if pt.handle_in is not None:
                            pt.handle_in = pt.handle_in + Vec2(16.0, 16.0)
                        if pt.handle_out is not None:
                            pt.handle_out = pt.handle_out + Vec2(16.0, 16.0)
                layer.paths.append(np)
                pasted_indices.append(len(layer.paths) - 1)
            if pasted_indices:
                self.selected_path_indices = pasted_indices
                self.selected_path_idx = pasted_indices[-1]
                self._just_pasted_paths = (layer.id, list(pasted_indices))
            if own_tx:
                self.commit_undo_transaction()
            self.document_changed.emit()
            self.selection_changed.emit()
            self.scene_dirty.emit()
            return len(self._copied_shapes)
        if self._copied_bones:
            return self.paste_bones()
        return 0

    def copy_keyframes_at_frame(
        self,
        frame: int | None = None,
        track_names: list[str] | None = None,
    ) -> int:
        """Copy all keyframes at *frame* from the selected layer's tracks.

        Parameters
        ----------
        frame:
            Source frame to copy from.  Defaults to ``current_frame``.
        track_names:
            Explicit list of track names to copy.  Defaults to all tracks that
            have a keyframe at *frame*.

        Returns the number of track-entries copied (0 = nothing selected).
        """
        import copy as _copy

        layer = self.get_selected_layer()
        if layer is None:
            return 0
        src_frame = frame if frame is not None else self.current_frame
        self._copied_kf_anchor = src_frame
        self._copied_keyframes = {}
        for tname, track in layer.tracks.items():
            if track_names is not None and tname not in track_names:
                continue
            matching = [kf for kf in track.keyframes if kf.frame == src_frame]
            if matching:
                self._copied_keyframes[tname] = [
                    (kf.frame - src_frame, _copy.deepcopy(kf)) for kf in matching
                ]
        return len(self._copied_keyframes)

    def copy_keyframes_range(self, start_frame: int, end_frame: int) -> int:
        """Copy all layer and bone keyframes in [start_frame, end_frame]."""
        import copy as _copy

        layer = self.get_selected_layer()
        if layer is None:
            return 0
        lo, hi = min(start_frame, end_frame), max(start_frame, end_frame)
        self._copied_kf_anchor = lo
        self._copied_keyframes = {}
        all_tracks = dict(layer.tracks)
        if isinstance(layer, BoneLayer):
            all_tracks.update({f"__bone__:{k}": v for k, v in layer.bone_tracks.items()})
        for tname, track in all_tracks.items():
            matching = [kf for kf in track.keyframes if lo <= kf.frame <= hi]
            if matching:
                self._copied_keyframes[tname] = [
                    (kf.frame - lo, _copy.deepcopy(kf)) for kf in matching
                ]
        return len(self._copied_keyframes)

    def paste_keyframes(
        self,
        dest_frame: int | None = None,
        target_layer: "Layer | None" = None,
    ) -> int:
        """Paste previously copied keyframes to *dest_frame* on *target_layer*.

        Parameters
        ----------
        dest_frame:
            Frame to paste to (anchor point).  Defaults to ``current_frame``.
        target_layer:
            Layer to receive the keyframes.  Defaults to the currently
            selected layer.

        Returns the number of keyframes written.
        """
        import copy as _copy

        if not self._copied_keyframes:
            return 0
        dest_f = dest_frame if dest_frame is not None else self.current_frame
        layer = target_layer if target_layer is not None else self.get_selected_layer()
        if layer is None:
            return 0
        written = 0
        own_tx = self.begin_undo_transaction("Paste Keyframes")
        for tname, entries in self._copied_keyframes.items():
            if tname.startswith("__bone__:") and isinstance(layer, BoneLayer):
                bk = tname[len("__bone__:"):]
                track = layer.bone_tracks.get(bk)
                if track is None:
                    continue
            elif tname in layer.tracks:
                track = layer.tracks[tname]
            else:
                continue
            for offset, src_kf in entries:
                target_f = dest_f + offset
                new_kf = _copy.deepcopy(src_kf)
                new_kf.frame = target_f
                track.keyframes = [k for k in track.keyframes if k.frame != target_f]
                track.keyframes.append(new_kf)
                track.keyframes.sort(key=lambda k: k.frame)
                written += 1
        if own_tx:
            self.commit_undo_transaction()
        self.scene_dirty.emit()
        return written

    def delete_keyframes_at_frame(self, frame: int | None = None) -> int:
        """Delete all keyframes at *frame* from the selected layer.

        Returns the number of keyframes removed.
        """
        layer = self.get_selected_layer()
        if layer is None:
            return 0
        f = frame if frame is not None else self.current_frame
        removed = 0
        tracks = list(layer.tracks.values())
        if isinstance(layer, VectorLayer):
            tracks.extend(layer.point_tracks.values())
        if isinstance(layer, BoneLayer):
            tracks.extend(layer.bone_tracks.values())
        if isinstance(layer, SwitchLayer):
            tracks.append(layer.active_child_track)
        for track in tracks:
            before = len(track.keyframes)
            track.keyframes = [k for k in track.keyframes if k.frame != f]
            removed += before - len(track.keyframes)
        if removed:
            self.scene_dirty.emit()
        return removed

    def clear_animation_from_layer(self, layer: "Layer | None" = None) -> int:
        """Remove all keyframes from the target (or selected) layer while keeping frame-0 defaults."""
        lyr = layer if layer is not None else self.get_selected_layer()
        if lyr is None:
            return 0
        removed = 0
        for track in lyr.tracks.values():
            removed += len(track.keyframes)
            track.keyframes.clear()
        if isinstance(lyr, BoneLayer):
            for val in lyr.bone_tracks.values():
                if isinstance(val, dict):
                    for track in val.values():
                        removed += len(track.keyframes)
                        track.keyframes.clear()
                elif hasattr(val, "keyframes"):
                    removed += len(val.keyframes)
                    val.keyframes.clear()
        if removed:
            self.scene_dirty.emit()
        return removed

    def clear_animation_from_document(self) -> int:
        """Remove all keyframes from every layer and camera track in the document."""
        removed = 0
        def _walk(layers: list[Layer]) -> None:
            nonlocal removed
            for lyr in layers:
                removed += self.clear_animation_from_layer(lyr)
                if getattr(lyr, "children", None):
                    _walk(lyr.children)
        _walk(self.doc.layers)
        for track in self.doc.camera_tracks.values():
            removed += len(track.keyframes)
            track.keyframes.clear()
        if removed:
            self.scene_dirty.emit()
        return removed

    def keyframe_current_layer(self) -> None:
        layer = self.get_selected_layer()
        if layer is None:
            return
        from src.core.interpolation.evaluator import evaluate_layer_transform, smooth_layer_motion_path

        tf = evaluate_layer_transform(layer, self.current_frame)
        for prop, val in [("x", tf.x), ("y", tf.y), ("rotation", tf.rotation), ("scale_x", tf.scale_x), ("scale_y", tf.scale_y), ("opacity", tf.opacity)]:
            layer.tracks[prop].set_keyframe(self.current_frame, val, InterpolationType.SMOOTH)
        if isinstance(layer, BoneLayer) and self.selected_bone_id:
            bone = layer.get_bone(self.selected_bone_id)
            if bone is not None:
                key = f"{bone.id}:angle"
                if key not in layer.bone_tracks:
                    layer.bone_tracks[key] = KeyframeTrack(key, bone.angle)
                from src.core.interpolation.evaluator import evaluate_track
                ang = float(evaluate_track(layer.bone_tracks[key], self.current_frame))
                layer.bone_tracks[key].set_keyframe(self.current_frame, ang, InterpolationType.SMOOTH)
        self.scene_dirty.emit()

    def delete_keyframes_at_current_frame(self) -> None:
        self.delete_keyframes_at_frame(self.current_frame)

    @staticmethod
    def _remap_imported_layer_ids(layers: list[Layer]) -> None:
        """Assign fresh unique IDs to all imported layers and update all internal layer-ID references."""
        import uuid
        id_map: dict[str, str] = {}

        def _assign(items: list[Layer]) -> None:
            for lyr in items:
                old_id = lyr.id
                new_id = uuid.uuid4().hex[:8]
                id_map[old_id] = new_id
                lyr.id = new_id
                if getattr(lyr, "children", None):
                    _assign(lyr.children)

        def _remap_id(val: str | None) -> str | None:
            if val is None:
                return None
            return id_map.get(val, val)

        def _remap_switch_track(trk) -> None:
            if trk is None:
                return
            if isinstance(getattr(trk, "default_value", None), str):
                trk.default_value = id_map.get(trk.default_value, trk.default_value)
            for kf in getattr(trk, "keyframes", []):
                if isinstance(kf.value, str):
                    kf.value = id_map.get(kf.value, kf.value)

        def _remap_order_track(trk) -> None:
            if trk is None:
                return
            if isinstance(getattr(trk, "default_value", None), str) and trk.default_value:
                trk.default_value = ",".join(id_map.get(s, s) for s in trk.default_value.split(","))
            for kf in getattr(trk, "keyframes", []):
                if isinstance(kf.value, str) and kf.value:
                    kf.value = ",".join(id_map.get(s, s) for s in kf.value.split(","))

        def _fix_refs(items: list[Layer]) -> None:
            for lyr in items:
                for attr in (
                    "matte_layer_id",
                    "curver_layer_id",
                    "mesh_layer_id",
                    "source_layer_id",
                    "target_layer_id",
                    "text_path_layer_id",
                ):
                    if hasattr(lyr, attr):
                        setattr(lyr, attr, _remap_id(getattr(lyr, attr)))
                if isinstance(lyr, SwitchLayer):
                    _remap_switch_track(getattr(lyr, "active_child_track", None))
                _remap_order_track(getattr(lyr, "layer_order_track", None))
                if isinstance(lyr, BoneLayer):
                    for sa in getattr(lyr, "smart_actions", []):
                        if sa.target_id:
                            sa.target_id = id_map.get(sa.target_id, sa.target_id)
                        if sa.switch_ids:
                            sa.switch_ids = [id_map.get(s, s) for s in sa.switch_ids]
                        if sa.point_deltas:
                            sa.point_deltas = {id_map.get(k, k): v for k, v in sa.point_deltas.items()}
                        if sa.action_point_tracks:
                            sa.action_point_tracks = {id_map.get(k, k): v for k, v in sa.action_point_tracks.items()}
                        if sa.layer_prop_deltas:
                            sa.layer_prop_deltas = {id_map.get(k, k): v for k, v in sa.layer_prop_deltas.items()}
                        if sa.switch_deltas:
                            sa.switch_deltas = {
                                id_map.get(k, k): id_map.get(v, v)
                                for k, v in sa.switch_deltas.items()
                            }
                        if sa.action_layer_tracks:
                            sa.action_layer_tracks = {id_map.get(k, k): v for k, v in sa.action_layer_tracks.items()}
                        if sa.action_switch_tracks:
                            new_ast = {}
                            for k, trk in sa.action_switch_tracks.items():
                                _remap_switch_track(trk)
                                new_ast[id_map.get(k, k)] = trk
                            sa.action_switch_tracks = new_ast
                if getattr(lyr, "children", None):
                    _fix_refs(lyr.children)

        _assign(layers)
        _fix_refs(layers)

    def import_media_file(self, file_path: str, start_frame: int | None = None) -> str:
        """Universal importer for PNG/JPG, SVG/EPS, WAV/MP3/OGG, MP4/MOV, SRT, and .animproj."""
        import shutil
        import subprocess
        import tempfile
        from pathlib import Path
        from PySide6.QtGui import QImage

        p = Path(file_path)
        if not p.is_file():
            return f"File not found: {p.name}"
        ext = p.suffix.lower()
        sf = self.current_frame if start_frame is None else max(0, start_frame)

        # 1. Images -> copy into project images/ folder when possible
        if ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
            img = QImage(str(p))
            if img.isNull():
                return f"Invalid image: {p.name}"
            img_dest = (
                self._copy_asset_into_project_dir(p, self.get_project_asset_dir("images"))
                if self.current_file_path is not None
                else p
            )
            layer = ImageLayer(name=p.stem, image_path=str(img_dest), width=float(img.width()), height=float(img.height()))
            self._insert_layer_at_active(layer, allow_into_container=False)
            self.select_layer(layer.id)
            self.document_changed.emit()
            self.scene_dirty.emit()
            return f"Imported Image: {p.name}"

        # 2. Vector (SVG / EPS / Adobe Illustrator .ai)
        if ext in (".svg", ".eps", ".ai"):
            from src.core.serialization.project_io import import_ai_as_group, import_eps_paths, import_svg_paths
            if ext == ".ai":
                grp = import_ai_as_group(p)
                if not grp.children:
                    return f"No vector paths found in: {p.name}"
                self._insert_layer_at_active(grp, allow_into_container=False)
                self.select_layer(grp.id)
                self.document_changed.emit()
                self.scene_dirty.emit()
                return f"Imported AI Folder ({len(grp.children)} layers): {p.name}"
            elif ext == ".eps":
                paths = import_eps_paths(p)
            else:
                paths = import_svg_paths(p)
            vl = VectorLayer(name=p.stem, paths=paths)
            self._insert_layer_at_active(vl, allow_into_container=False)
            self.select_layer(vl.id)
            self.document_changed.emit()
            self.scene_dirty.emit()
            return f"Imported Vector ({len(paths)} paths): {p.name}"

        # 2b. Moho Pro (.moho / .mohoproj)
        if ext in (".moho", ".mohoproj"):
            from src.core.serialization.moho_io import load_moho_project
            moho_doc = load_moho_project(p)
            if not moho_doc.layers:
                return f"No layers found in {p.name}"
            folder = GroupLayer(name=p.stem, children=list(moho_doc.layers))
            self.doc.layers.append(folder)
            self.select_layer(folder.id)
            self.document_changed.emit()
            self.scene_dirty.emit()
            return f"Imported Moho Rig ({len(moho_doc.layers)} layers in '{folder.name}'): {p.name}"

        # 3. Audio (WAV / MP3 / OGG / M4A / AAC / FLAC) -> keep inside project mp3/ folder
        if ext in (".wav", ".mp3", ".ogg", ".m4a", ".aac", ".flac"):
            from src.core.model.types import AudioTrack
            from src.engine.audio import extract_wav_peaks
            mp3_dir = self.get_project_asset_dir("mp3")
            stored_src = self._copy_asset_into_project_dir(p, mp3_dir) if self.current_file_path is not None else p
            wav_path = str(stored_src)
            peaks: list[float] = []
            if ext == ".wav":
                peaks = extract_wav_peaks(wav_path, self.doc.fps)
            else:
                ffmpeg = shutil.which("ffmpeg")
                if ffmpeg:
                    out_wav = mp3_dir / f"{stored_src.stem}.wav"
                    res = subprocess.run(
                        [ffmpeg, "-y", "-i", str(stored_src), "-ac", "1", "-ar", "24000", str(out_wav)],
                        capture_output=True,
                    )
                    if res.returncode == 0 and out_wav.exists():
                        wav_path = str(out_wav)
                        peaks = extract_wav_peaks(wav_path, self.doc.fps)
            tr = AudioTrack(
                id=f"aud_{p.stem[:8]}",
                name=p.name,
                file_path=wav_path,
                start_frame=sf,
                waveform_peaks=peaks,
            )
            self.doc.audio_tracks.append(tr)
            self.document_changed.emit()
            self.scene_dirty.emit()
            return f"Imported Audio: {p.name} @ frame {sf}"

        # 4. Animated GIF -> SwitchLayer
        if ext == ".gif":
            out_dir = Path(tempfile.mkdtemp(prefix="anim_gif_"))
            frames: list[Path] = []
            max_frames = 600
            try:
                from PIL import Image, ImageSequence
                with Image.open(str(p)) as gif_im:
                    for idx, frame_im in enumerate(ImageSequence.Iterator(gif_im)):
                        if idx >= max_frames:
                            break
                        fp = out_dir / f"f_{idx:04d}.png"
                        frame_im.convert("RGBA").save(str(fp), "PNG")
                        frames.append(fp)
            except Exception:
                from PySide6.QtGui import QImageReader
                reader = QImageReader(str(p))
                if reader.canRead():
                    cnt = reader.imageCount()
                    limit = max_frames if cnt <= 0 else min(max_frames, cnt)
                    for idx in range(limit):
                        im = reader.read()
                        if im.isNull():
                            break
                        fp = out_dir / f"f_{idx:04d}.png"
                        im.save(str(fp), "PNG")
                        frames.append(fp)
            if not frames:
                return f"Failed to decode GIF: {p.name}"
            sw = SwitchLayer(name=f"GIF: {p.stem}")
            for idx, fp in enumerate(frames):
                im = QImage(str(fp))
                child = ImageLayer(
                    name=f"F{idx:03d}",
                    image_path=str(fp),
                    width=float(im.width()),
                    height=float(im.height()),
                )
                sw.children.append(child)
                sw.active_child_track.set_keyframe(sf + idx, child.id, InterpolationType.STEP)
            if sw.children:
                sw.active_child_track.default_value = sw.children[0].id
                if sf + len(frames) > self.doc.total_frames:
                    self.doc.total_frames = sf + len(frames)
            self._insert_layer_at_active(sw, allow_into_container=False)
            self.select_layer(sw.id)
            self.document_changed.emit()
            self.scene_dirty.emit()
            return f"Imported GIF ({len(frames)} frames): {p.name}"

        # 4b. Video (MP4 / MOV / AVI / MKV / WEBM / M4V) -> Non-destructive streaming VideoLayer (instant even for 5h+ movies)
        if ext in (".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v", ".flv", ".wmv"):
            vw, vh, v_fps, v_frames = 1280.0, 720.0, float(self.doc.fps), 0
            try:
                import cv2
                cap = cv2.VideoCapture(str(p))
                if cap.isOpened():
                    vw = float(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 1280.0)
                    vh = float(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 720.0)
                    v_fps = float(cap.get(cv2.CAP_PROP_FPS) or self.doc.fps or 24.0)
                    v_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
                    cap.release()
            except Exception:
                pass
            if v_frames <= 0:
                return f"Failed to open video: {p.name}"
            vid_path = p
            try:
                if self.current_file_path is not None and p.stat().st_size <= 500 * 1024 * 1024:
                    vid_path = self._copy_asset_into_project_dir(p, self.get_project_asset_dir("video"))
            except Exception:
                vid_path = p
            # Scale proportionally to fit stage
            scale_fit = min(self.doc.width / max(1.0, vw), self.doc.height / max(1.0, vh))
            disp_w = round(vw * scale_fit, 1)
            disp_h = round(vh * scale_fit, 1)
            doc_frames = max(1, int(round(v_frames * (float(self.doc.fps) / max(1.0, v_fps)))))
            vlayer = VideoLayer(
                name=p.stem,
                video_path=str(vid_path),
                width=disp_w,
                height=disp_h,
                start_frame=sf,
                clip_start_frame=sf,
                clip_end_frame=sf + max(4, doc_frames - 1),
                source_start_frame=0,
                fps=v_fps,
                duration_frames=v_frames,
            )
            vlayer.tracks["x"].default_value = max(0.0, (self.doc.width - disp_w) * 0.5)
            vlayer.tracks["y"].default_value = max(0.0, (self.doc.height - disp_h) * 0.5)
            target_total = min(1_000_000, sf + doc_frames)
            if target_total > self.doc.total_frames:
                self.doc.total_frames = target_total
            self._insert_layer_at_active(vlayer, allow_into_container=False)
            self.select_layer(vlayer.id)
            self.document_changed.emit()
            self.scene_dirty.emit()
            return f"Imported Video ({v_frames} frames @ {v_fps:.1f}fps): {p.name}"

        # 5. Subtitles (.srt)
        if ext == ".srt":
            from src.engine.audio import load_srt_subtitles
            self.doc.subtitles = load_srt_subtitles(str(p), self.doc.fps)
            self.show_subtitles = True
            self.scene_dirty.emit()
            return f"Imported Subtitles: {p.name}"

        # 6. Project / Character (.anim / .animproj) -> Import layers/rig into current project (keep tab name & existing layers)
        if ext in (".anim", ".animproj"):
            from src.core.serialization.project_io import load_project
            imp_doc = load_project(p)
            if not imp_doc.layers:
                return f"No layers found in {p.name}"
            imp_layers = list(imp_doc.layers)
            self._remap_imported_layer_ids(imp_layers)
            self.begin_undo_transaction(f"Import {p.stem}")
            if len(imp_layers) == 1:
                root_lyr = imp_layers[0]
            else:
                root_lyr = GroupLayer(name=p.stem, children=imp_layers)
            self._insert_layer_at_active(
                root_lyr,
                allow_into_container=False,
            )
            self.select_layer(root_lyr.id)
            self.commit_undo_transaction()
            self.document_changed.emit()
            self.scene_dirty.emit()
            return f"Imported '{root_lyr.name}' from {p.name}"

        # 7. 3D Object (.obj / .glb / .gltf)
        if ext in (".obj", ".glb", ".gltf"):
            from src.core.rigging.obj_loader import load_mesh3d_file
            mesh_layer = load_mesh3d_file(str(p))
            self.doc.layers.append(mesh_layer)
            self.select_layer(mesh_layer.id)
            self.document_changed.emit()
            self.scene_dirty.emit()
            return f"Imported 3D Object: {p.name}"

        return f"Unsupported file type: {p.name}"

    def detect_audio_beats(self) -> list[int]:
        """Analyze the primary BGM/audio track and populate doc.beat_frames."""
        from src.core.audio.beat_detect import detect_beat_frames
        if not self.doc.audio_tracks:
            self.doc.beat_frames = []
            self.scene_dirty.emit()
            return []
        # Prefer bg_music track if present, else first audio track
        tr = next(
            (a for a in self.doc.audio_tracks if str(getattr(a, "category", "")).lower() in ("bg", "bg_music")),
            self.doc.audio_tracks[0],
        )
        beats = detect_beat_frames(
            getattr(tr, "file_path", None),
            fps=self.doc.fps,
            total_frames=self.doc.total_frames,
            start_frame=int(getattr(tr, "start_frame", 0)),
            waveform_peaks=getattr(tr, "waveform_peaks", None),
        )
        self.doc.beat_frames = beats
        self.scene_dirty.emit()
        return beats

    def remove_image_background(
        self,
        tolerance: float | None = None,
        feather: float | None = None,
        click_uv: tuple[float, float] | None = None,
        contiguous: bool | None = None,
        target_color: tuple[int, int, int] | None = None,
    ) -> bool:
        """Run one-click Auto Remove BG, Magic Wand cutout, or Color BG removal on selected ImageLayer (undoable)."""
        lyr = self.get_selected_layer()
        if not isinstance(lyr, ImageLayer) or not lyr.image_path:
            return False
        from pathlib import Path
        from src.core.serialization.project_io import get_project_asset_dir
        from src.engine.image_cutout import create_cutout_image_file

        tol = float(tolerance if tolerance is not None else getattr(self, "wand_tolerance", 0.18))
        feath = float(feather if feather is not None else getattr(self, "wand_feather", 1.5))
        contig = bool(contiguous if contiguous is not None else getattr(self, "wand_contiguous", False))
        dest_dir = self.get_project_asset_dir("images")
        try:
            out_p = create_cutout_image_file(
                lyr.image_path,
                dest_dir=dest_dir,
                tolerance=tol,
                feather_px=feath,
                click_uv=click_uv,
                contiguous=contig,
                target_color=target_color,
            )
        except Exception:
            return False

        self.begin_undo_transaction("Remove BG Color" if target_color is not None else ("Magic Wand Cutout" if click_uv is not None else "Auto Remove Background"))
        lyr.image_path = str(out_p)
        self.commit_undo_transaction()
        self.document_changed.emit()
        self.scene_dirty.emit()
        return True

    def split_image_layer_connected_components(
        self,
        layer_id: str | None = None,
        alpha_threshold: int = 10,
        min_area: int = 32,
    ) -> list[ImageLayer]:
        """Slice an ImageLayer into separate transparent PNG ImageLayers via Connected Components."""
        from pathlib import Path
        from src.core.brushes.image_segmentation import slice_connected_components
        from src.core.interpolation.evaluator import evaluate_layer_transform
        from src.core.model.layers import GroupLayer

        lyr = self.doc.find_layer(layer_id) if layer_id else self.get_selected_layer()
        if not isinstance(lyr, ImageLayer) or not lyr.image_path:
            return []
        src_path = Path(lyr.image_path)
        if not src_path.exists():
            return []

        parts = slice_connected_components(src_path, alpha_threshold=alpha_threshold, min_area=min_area)
        if not parts:
            return []

        dest_dir = self.get_project_asset_dir("images")
        dest_dir.mkdir(parents=True, exist_ok=True)
        ltf = evaluate_layer_transform(lyr, float(self.current_frame))
        sx = float(ltf.scale_x) if abs(ltf.scale_x) > 1e-4 else 1.0
        sy = float(ltf.scale_y) if abs(ltf.scale_y) > 1e-4 else 1.0
        stem = src_path.stem

        created: list[ImageLayer] = []
        grp = GroupLayer(name=f"✂ {lyr.name} (Parts)")
        for comp in parts:
            out_file = dest_dir / f"{stem}_part_{comp.index:02d}.png"
            out_file.write_bytes(comp.png_bytes)
            part_lyr = ImageLayer(
                name=f"{lyr.name} #{comp.index:02d}",
                image_path=str(out_file),
                width=float(comp.width),
                height=float(comp.height),
            )
            part_lyr.tracks["x"].default_value = float(ltf.x) + comp.x * sx
            part_lyr.tracks["y"].default_value = float(ltf.y) + comp.y * sy
            part_lyr.tracks["z"].default_value = float(ltf.z)
            part_lyr.tracks["scale_x"].default_value = sx
            part_lyr.tracks["scale_y"].default_value = sy
            part_lyr.tracks["rotation"].default_value = float(ltf.rotation)
            grp.children.append(part_lyr)
            created.append(part_lyr)

        own_tx = self.begin_undo_transaction("Split Image Connected Components")
        lyr.visible = False
        self.doc.layers.append(grp)
        self.select_layer(grp.id)
        if own_tx:
            self.commit_undo_transaction()
        self.document_changed.emit()
        self.selection_changed.emit()
        self.scene_dirty.emit()
        return created
