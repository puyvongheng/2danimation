"""QUndoCommand classes and Smart-Bone tracked property list for StudioState."""
from __future__ import annotations

import copy
from typing import TYPE_CHECKING

from PySide6.QtGui import QUndoCommand

if TYPE_CHECKING:
    from src.core.model.bones import Bone
    from src.core.model.layers import BoneLayer, Layer, VectorLayer
    from src.core.model.shapes import VectorPath
    from src.state.studio_state.state import StudioState

_SMART_TRACKED_PROPS: tuple[str, ...] = (
    "x", "y", "z", "rotation", "rotate_x", "rotate_y", "scale_x", "scale_y", "opacity",
    "ambient_darkness", "intensity", "radius", "cone_angle", "direction_deg",
    "light_x", "light_y", "softness", "edge_blur", "flicker",
    "layer_blur", "outer_glow_radius", "outer_glow_intensity", "shadow_opacity",
    "stroke_exposure", "stroke_start", "stroke_offset", "extrude_3d_depth",
    "font_size", "letter_spacing", "line_spacing",
    "velocity", "spread", "direction", "gravity", "particle_size",
    "sensitivity", "bar_height",
    "color_exposure", "color_contrast", "color_saturation", "color_temperature", "color_vignette",
)


class _AddShapeCommand(QUndoCommand):
    def __init__(self, layer: VectorLayer, path: VectorPath, state: StudioState) -> None:
        super().__init__(f"Add {path.name}")
        self._layer = layer
        self._path = path
        self._state = state

    def redo(self) -> None:
        self._layer.paths.append(self._path)
        if self._state.selected_layer_id == self._layer.id:
            new_idx = len(self._layer.paths) - 1
            self._state.selected_path_idx = new_idx
            self._state.selected_path_indices = [new_idx]
        self._state.selection_changed.emit()
        self._state.scene_dirty.emit()

    def undo(self) -> None:
        if self._path in self._layer.paths:
            self._layer.paths.remove(self._path)
        if self._state.selected_layer_id == self._layer.id:
            n = len(self._layer.paths)
            if self._state.selected_path_idx is not None and self._state.selected_path_idx >= n:
                self._state.selected_path_idx = (n - 1) if n > 0 else None
            self._state.selected_path_indices = [i for i in self._state.selected_path_indices if 0 <= i < n]
        self._state.selection_changed.emit()
        self._state.scene_dirty.emit()


class _AddBoneCommand(QUndoCommand):
    def __init__(self, layer: BoneLayer, bone: Bone, state: StudioState) -> None:
        super().__init__(f"Add {bone.name}")
        self._layer = layer
        self._bone = bone
        self._state = state

    def redo(self) -> None:
        self._layer.bones.append(self._bone)
        self._state.selected_bone_id = self._bone.id
        self._state.selected_bone_ids = [self._bone.id]
        self._state.selection_changed.emit()
        self._state.scene_dirty.emit()

    def undo(self) -> None:
        if self._bone in self._layer.bones:
            self._layer.bones.remove(self._bone)
        if self._state.selected_bone_id == self._bone.id:
            self._state.selected_bone_id = None
        if self._bone.id in self._state.selected_bone_ids:
            self._state.selected_bone_ids = [bid for bid in self._state.selected_bone_ids if bid != self._bone.id]
        self._state.selection_changed.emit()
        self._state.scene_dirty.emit()


class _DeleteBoneCommand(QUndoCommand):
    def __init__(self, layer: BoneLayer, index: int, bone: Bone, state: StudioState) -> None:
        super().__init__(f"Delete {bone.name}")
        self._layer = layer
        self._index = index
        self._bone = bone
        self._state = state

    def redo(self) -> None:
        if self._bone in self._layer.bones:
            self._layer.bones.remove(self._bone)
        self._state.selected_bone_id = None
        self._state.selected_bone_ids = []
        self._state.selection_changed.emit()
        self._state.scene_dirty.emit()

    def undo(self) -> None:
        if self._bone not in self._layer.bones:
            idx = min(self._index, len(self._layer.bones))
            self._layer.bones.insert(idx, self._bone)
        self._state.selected_layer_id = self._layer.id
        self._state.selected_bone_id = self._bone.id
        self._state.selected_bone_ids = [self._bone.id]
        self._state.selection_changed.emit()
        self._state.scene_dirty.emit()


class _DeleteLayerCommand(QUndoCommand):
    def __init__(self, parent_list: list[Layer], index: int, layer: Layer, state: StudioState) -> None:
        super().__init__(f"Delete {layer.name}")
        self._parent_list = parent_list
        self._index = index
        self._layer = layer
        self._state = state

    def redo(self) -> None:
        if self._layer in self._parent_list:
            self._parent_list.remove(self._layer)
        self._state.selected_layer_id = (
            self._state.doc.layers[-1].id if self._state.doc.layers else None
        )
        self._state.selected_layer_ids = (
            [self._state.selected_layer_id] if self._state.selected_layer_id else []
        )
        self._state.selected_bone_id = None
        self._state.selected_bone_ids = []
        self._state.selected_path_idx = None
        self._state.selected_path_indices = []
        self._state.document_changed.emit()
        self._state.selection_changed.emit()
        self._state.scene_dirty.emit()

    def undo(self) -> None:
        if self._layer not in self._parent_list:
            idx = min(self._index, len(self._parent_list))
            self._parent_list.insert(idx, self._layer)
        self._state.selected_layer_id = self._layer.id
        self._state.selected_layer_ids = [self._layer.id]
        self._state.document_changed.emit()
        self._state.selection_changed.emit()
        self._state.scene_dirty.emit()


class _DocSnapshotCommand(QUndoCommand):
    """Universal Undo/Redo command storing before/after document layers & camera tracks."""

    def __init__(self, state: StudioState, label: str, before: tuple, after: tuple) -> None:
        super().__init__(label)
        self._state = state
        self._before = before
        self._after = after
        self._skip_first_redo = True

    def _apply(self, snap: tuple) -> None:
        layers_snap, cam_snap = snap
        self._state.doc.layers = copy.deepcopy(layers_snap)
        self._state.doc.camera_tracks = copy.deepcopy(cam_snap)
        self._state.document_changed.emit()
        self._state.selection_changed.emit()
        self._state.scene_dirty.emit()

    def redo(self) -> None:
        if self._skip_first_redo:
            self._skip_first_redo = False
            return
        self._apply(self._after)

    def undo(self) -> None:
        self._apply(self._before)


class _BgColorCommand(QUndoCommand):
    """Lightweight Undo/Redo command for document stage background color."""

    def __init__(self, state: StudioState, label: str, before: str, after: str) -> None:
        super().__init__(label)
        self._state = state
        self._before = before
        self._after = after
        self._skip_first_redo = True

    def _apply(self, color: str) -> None:
        self._state.doc.background_color = color
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()

    def redo(self) -> None:
        if self._skip_first_redo:
            self._skip_first_redo = False
            return
        self._apply(self._after)

    def undo(self) -> None:
        self._apply(self._before)


class _SubtitlesSnapshotCommand(QUndoCommand):
    """Lightweight Undo/Redo command for document subtitles and cue metadata."""

    def __init__(self, state: StudioState, label: str, before: tuple, after: tuple) -> None:
        super().__init__(label)
        self._state = state
        self._before = before
        self._after = after
        self._skip_first_redo = True

    def _apply(self, snap: tuple) -> None:
        subs, spk, sw, voices = snap
        self._state.doc.subtitles = list(subs)
        self._state.doc.subtitle_speakers = dict(spk)
        self._state.doc.subtitle_switches = dict(sw)
        self._state.doc.subtitle_voices = dict(voices)
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()

    def redo(self) -> None:
        if self._skip_first_redo:
            self._skip_first_redo = False
            return
        self._apply(self._after)

    def undo(self) -> None:
        self._apply(self._before)


class _AudioTracksSnapshotCommand(QUndoCommand):
    """Lightweight Undo/Redo command for document audio tracks."""

    def __init__(self, state: StudioState, label: str, before: list, after: list) -> None:
        super().__init__(label)
        self._state = state
        self._before = before
        self._after = after
        self._skip_first_redo = True

    def _apply(self, tracks: list) -> None:
        self._state.doc.audio_tracks = copy.deepcopy(tracks)
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()

    def redo(self) -> None:
        if self._skip_first_redo:
            self._skip_first_redo = False
            return
        self._apply(self._after)

    def undo(self) -> None:
        self._apply(self._before)
