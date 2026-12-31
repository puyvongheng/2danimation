"""Timeline dope-sheet and Bezier keyframe graph editor components.

Extracted from timeline_panel.py to keep panels small and modular:
  - TimelineRow
  - DopeSheetWidget
  - KeyframeGraphWidget
"""
from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtCore import QEvent, QPointF, QRectF, QTimer, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QCursor, QMouseEvent, QPainter, QPainterPath, QPen, QPolygonF, QWheelEvent
from PySide6.QtWidgets import QMenu, QToolTip, QWidget

from src.core.interpolation.evaluator import apply_easing, apply_stagger_modifier, evaluate_custom_curve
from src.core.model.layers import BoneLayer, Layer, ParticleLayer, SwitchLayer, VectorLayer
from src.core.model.types import InterpolationType
from src.engine.playback import PlaybackController
from src.state.studio_state import StudioState


_TRANSFORM_CHANNELS: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    ("tf_translate", "Layer Translation", "#60A5FA", ("x", "y", "z")),
    ("tf_rotate", "Layer Z Rotation", "#F59E0B", ("rotation", "rotate_x", "rotate_y")),
    ("tf_scale", "Layer Scale", "#34D399", ("scale_x", "scale_y")),
    ("tf_shear", "Layer Shear", "#A78BFA", ("shear_x", "shear_y")),
    ("tf_opacity", "Layer Opacity", "#94A3B8", ("opacity",)),
    ("tf_path", "Follow Path", "#38BDF8", ("path_progress",)),
)

_CAMERA_CHANNELS: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    ("cam_track", "Camera Track", "#60A5FA", ("x", "y")),
    ("cam_zoom", "Camera Zoom", "#34D399", ("zoom",)),
    ("cam_roll", "Camera Roll", "#F59E0B", ("rotation",)),
    ("cam_pantilt", "Camera Pan/Tilt", "#C084FC", ("pitch_x", "yaw_y")),
    ("cam_noise", "Camera Noise", "#F87171", ("noise_amp",)),
)


@dataclass
class TimelineRow:
    label: str
    frames: set[int]
    color: str = "#FFD54F"
    is_audio: bool = False
    bone_id: str | None = None
    layer: Layer | None = None
    modes: dict[int, InterpolationType] = field(default_factory=dict)
    row_kind: str = "other"  # "transform", "points", "style", "bone", "switch", "camera", "audio"


_STYLE_TRACK_SUFFIXES = (
    ":fill_color",
    ":stroke_color",
    ":stroke_width",
    ":gradient_color2",
    ":gradient_angle",
    ":soft_edge",
    ":shadow_color",
    ":glow_color",
    ":fill_enabled",
    ":stroke_enabled",
    ":shadow_enabled",
    ":glow_enabled",
    ":gradient_enabled",
    ":texture_path",
    ":hide_edge",
)


def _is_style_track_key(k: str) -> bool:
    return k.endswith(_STYLE_TRACK_SUFFIXES)


_FILTER_TRACK_KEYS: tuple[str, ...] = (
    "chroma_key_enabled",
    "chroma_key_color",
    "chroma_key_tolerance",
    "chroma_key_softness",
    "face_smooth",
    "face_brighten",
    "displacement_strength",
    "color_lut",
    "color_exposure",
    "color_contrast",
    "color_saturation",
    "color_temperature",
    "color_highlights",
    "color_shadows",
)

_FX_TRACK_KEYS: frozenset[str] = frozenset({
    "visible", "layer_blur", "blend_mode", "flip_h", "flip_v",
    "auto_shading_threshold", "comp_noise", "pixelation",
    "art_style", "art_style_strength", "art_style_scale", "art_style_animate", "art_style_interval", "art_noise_color",
    "drop_shadow", "shadow_offset", "shadow_blur", "shadow_color", "shadow_direction", "shadow_opacity",
    "shading_enabled", "shading_offset", "shading_blur", "shading_color", "shading_direction", "shading_contraction",
    "outline_enabled", "outline_width", "outline_color", "outline_opacity",
    "fill_overlay_enabled", "fill_overlay_color", "fill_overlay_opacity", "fill_overlay_mode",
    "gradient_overlay_enabled", "gradient_overlay_start", "gradient_overlay_end", "gradient_overlay_angle", "gradient_overlay_opacity",
    "outer_glow_enabled", "outer_glow_color", "outer_glow_radius", "outer_glow_intensity",
    "rim_light_enabled", "rim_light_color", "rim_light_angle", "rim_light_width", "rim_light_blur", "rim_light_intensity",
    "inner_glow_enabled", "inner_glow_color", "inner_glow_radius", "inner_glow_intensity",
    "toon_effect", "toon_edge_level", "toon_gray_level", "toon_black_level", "toon_saturation", "toon_lightness", "toon_quantization",
})

_FX_LABELS: dict[str, str] = {
    "visible": "Visible",
    "layer_blur": "Layer Blur",
    "blend_mode": "Blend Mode",
    "flip_h": "Flip H",
    "flip_v": "Flip V",
    "drop_shadow": "Drop Shadow",
    "shadow_offset": "Shadow Offset",
    "shadow_blur": "Shadow Blur",
    "shadow_color": "Shadow Color",
    "shadow_direction": "Shadow Angle",
    "shadow_opacity": "Shadow Opacity",
    "shading_enabled": "Shading On",
    "shading_offset": "Shading Offset",
    "shading_blur": "Shading Blur",
    "shading_color": "Shading Color",
    "shading_direction": "Shading Angle",
    "outline_enabled": "Border On",
    "outline_width": "Border Width",
    "outline_color": "Border Color",
    "outline_opacity": "Border Opacity",
    "fill_overlay_enabled": "Fill Overlay",
    "fill_overlay_color": "Fill Color",
    "fill_overlay_opacity": "Fill Opacity",
    "fill_overlay_mode": "Fill Mode",
    "gradient_overlay_enabled": "Gradient On",
    "gradient_overlay_start": "Grad Start",
    "gradient_overlay_end": "Grad End",
    "gradient_overlay_angle": "Grad Angle",
    "gradient_overlay_opacity": "Grad Opacity",
    "outer_glow_enabled": "Outer Glow",
    "outer_glow_color": "Glow Color",
    "outer_glow_radius": "Glow Radius",
    "outer_glow_intensity": "Glow Intensity",
    "rim_light_enabled": "Rim Light",
    "rim_light_color": "Rim Color",
    "rim_light_angle": "Rim Angle",
    "rim_light_width": "Rim Width",
    "rim_light_blur": "Rim Softness",
    "rim_light_intensity": "Rim Intensity",
    "inner_glow_enabled": "Inner Glow",
    "inner_glow_color": "Inner Color",
    "inner_glow_radius": "Inner Radius",
    "inner_glow_intensity": "Inner Intensity",
    "auto_shading_threshold": "Shade Threshold",
    "comp_noise": "Film Noise",
    "pixelation": "Pixelation",
    "art_style": "Art Style",
    "art_style_strength": "Style Strength",
    "art_style_scale": "Style Scale",
    "art_style_animate": "Style Boil",
    "art_style_interval": "Boil Hold",
    "art_noise_color": "Color Noise",
}


class DopeSheetWidget(QWidget):
    """Interactive frame ruler and multi-channel keyframe dope sheet."""

    kfSelectionChanged = Signal()

    LABEL_W = 184
    RULER_H = 26
    ROW_H = 25
    FRAME_W = 12

    def __init__(self, state: StudioState, playback: PlaybackController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self.setAcceptDrops(True)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._playback = playback
        self._scrubbing = False
        self._bones_expanded = True
        self._fx_expanded_layers: set[str] = set()
        self._active_row_uid: str | None = None
        self._sequencer_mode = False
        self._consolidated = False
        self._drag_kf_info: tuple[TimelineRow, int] | None = None
        self._drag_cycle_target: tuple[TimelineRow, int] | None = None
        self._drag_audio_clip: tuple[int, int, int] | None = None
        self._drag_action_clip: dict | None = None
        self._drag_srt_clip: tuple[int, int, int, int, str] | None = None
        self._cycle_target_handles: list[tuple[TimelineRow, int, float, float]] = []
        self._selected_kfs: set[tuple[str, int]] = set()
        self._kf_labels: dict[tuple[str, int], str] = {}
        self._drag_rows_cache: list[TimelineRow] | None = None
        self._drag_moved_dirty: bool = False
        self._marquee_base_kfs: set[tuple[str, int]] = set()
        self._selected_cell: tuple[int, int] | None = None
        self._marquee_start: QPointF | None = None
        self._marquee_curr: QPointF | None = None
        self._frame_w = 12.0
        self._ruler_time_mode: str = "both"  # "both", "time", "frames"
        self.setMinimumHeight(130)

        self._recompute_timer = QTimer(self)
        self._recompute_timer.setSingleShot(True)
        self._recompute_timer.setInterval(45)
        self._recompute_timer.timeout.connect(self._recompute_size)
        self._state.scene_dirty.connect(self._schedule_recompute_size)
        self._state.selection_changed.connect(self._recompute_size)
        self._state.document_changed.connect(self._recompute_size)
        self._state.frame_changed.connect(lambda _f: self.update())
        self._recompute_size()

    def _schedule_recompute_size(self) -> None:
        if getattr(self._state, "is_interacting", False):
            return
        self._recompute_timer.start()
        self.update()

    def _collect_rows(self) -> list[TimelineRow]:
        rows: list[TimelineRow] = []
        smart_id = getattr(self._state, "editing_smart_action_id", None)
        smart_lid = getattr(self._state, "_smart_edit_layer_id", None)
        if smart_id and smart_lid:
            blayer = self._state.doc.find_layer(smart_lid)
            if isinstance(blayer, BoneLayer):
                sa = next((s for s in blayer.smart_actions if s.id == smart_id), None)
                if sa is not None:
                    sa_frames: set[int] = set()
                    for suffix in ("angle", "x", "y", "length"):
                        tr = blayer.bone_tracks.get(f"{sa.bone_id}:{suffix}")
                        if tr:
                            sa_frames.update(tr.keyframe_frames())
                    rows.append(TimelineRow(f"Action: {sa.name}", sa_frames, "#38BDF8", layer=blayer, bone_id=sa.bone_id, row_kind="bone"))
                    sel_bone = blayer.get_bone(self._state.selected_bone_id) if self._state.selected_bone_id else None
                    if sel_bone is not None:
                        sa_b_tr = blayer.bone_tracks.get(f"{sel_bone.id}:angle")
                        sa_b_f = set(sa_b_tr.keyframe_frames()) if sa_b_tr else set()
                        sa_b_m = {kf.frame: kf.interpolation for kf in sa_b_tr.keyframes} if sa_b_tr else {}
                        rows.append(TimelineRow(f"{sel_bone.name} Angle", sa_b_f, "#EF4444", layer=blayer, bone_id=sel_bone.id, modes=sa_b_m, row_kind="sel_bone_angle"))
                        sp_f: set[int] = set()
                        sp_m: dict[int, InterpolationType] = {}
                        for suf in ("x", "y"):
                            tr_p = blayer.bone_tracks.get(f"{sel_bone.id}:{suf}")
                            if tr_p:
                                sp_f.update(tr_p.keyframe_frames())
                                for kf in tr_p.keyframes:
                                    sp_m[kf.frame] = kf.interpolation
                        if sp_f:
                            rows.append(TimelineRow(f"{sel_bone.name} Pos", sp_f, "#EF4444", layer=blayer, bone_id=sel_bone.id, modes=sp_m, row_kind="sel_bone_pos"))
                    sel_lyr = self._state.get_selected_layer()
                    def _walk_vec_children(items: list[Layer]) -> None:
                        for ch in items:
                            if isinstance(ch, VectorLayer) and (
                                ch is sel_lyr or ch.point_tracks or ch.id in sa.point_deltas
                            ):
                                pt_frames: set[int] = set()
                                for tr in ch.point_tracks.values():
                                    pt_frames.update(tr.keyframe_frames())
                                rows.append(TimelineRow(f"Points ({ch.name})", pt_frames, "#FF7043", layer=ch, row_kind="points"))
                            if getattr(ch, "children", None):
                                _walk_vec_children(ch.children)
                    _walk_vec_children(blayer.children)
                    return rows

        layer = self._state.get_selected_layer()

        def _append_layer_fx_rows(fx_lyr: Layer, fx_f: set[int], fx_m: dict[int, InterpolationType]) -> None:
            if not fx_f:
                return
            rows.append(TimelineRow(f"Layer FX ({fx_lyr.name})", fx_f, "#FBBF24", layer=fx_lyr, modes=fx_m, row_kind="layer_fx"))
            if fx_lyr.id in self._fx_expanded_layers:
                for fk, ftr in fx_lyr.tracks.items():
                    if fk in _FX_TRACK_KEYS and ftr.keyframes:
                        sub_f = {kf.frame for kf in ftr.keyframes}
                        sub_m = {kf.frame: kf.interpolation for kf in ftr.keyframes}
                        sub_lbl = _FX_LABELS.get(fk, fk.replace("_", " ").title())
                        rows.append(TimelineRow(f"  {sub_lbl}", sub_f, "#FDE68A", layer=fx_lyr, modes=sub_m, row_kind=f"fx_prop:{fk}"))

        def _collect_layer_rows(lyr: Layer) -> None:
            tf_frames: set[int] = set()
            tf_modes: dict[int, InterpolationType] = {}
            flt_frames: set[int] = set()
            flt_modes: dict[int, InterpolationType] = {}
            fx_frames: set[int] = set()
            fx_modes: dict[int, InterpolationType] = {}
            for k, tr in lyr.tracks.items():
                if k in _FILTER_TRACK_KEYS:
                    for kf in tr.keyframes:
                        flt_frames.add(kf.frame)
                        flt_modes[kf.frame] = kf.interpolation
                elif k in _FX_TRACK_KEYS:
                    for kf in tr.keyframes:
                        fx_frames.add(kf.frame)
                        fx_modes[kf.frame] = kf.interpolation
                else:
                    for kf in tr.keyframes:
                        tf_frames.add(kf.frame)
                        if tf_modes.get(kf.frame) != InterpolationType.CYCLE or kf.interpolation == InterpolationType.CYCLE:
                            tf_modes[kf.frame] = kf.interpolation
            rows.append(TimelineRow(f"Transform ({lyr.name})", tf_frames, "#FFD54F", modes=tf_modes, row_kind="transform"))
            _append_layer_fx_rows(lyr, fx_frames, fx_modes)
            if flt_frames:
                rows.append(TimelineRow(f"Color / Filter ({lyr.name})", flt_frames, "#F472B6", layer=lyr, modes=flt_modes, row_kind="filter"))
            if self._bones_expanded:
                for ch_kind, ch_label, ch_col, ch_keys in _TRANSFORM_CHANNELS:
                    ch_frames: set[int] = set()
                    ch_modes: dict[int, InterpolationType] = {}
                    for k in ch_keys:
                        tr = lyr.tracks.get(k)
                        if tr:
                            for kf in tr.keyframes:
                                ch_frames.add(kf.frame)
                                if ch_modes.get(kf.frame) != InterpolationType.CYCLE or kf.interpolation == InterpolationType.CYCLE:
                                    ch_modes[kf.frame] = kf.interpolation
                    if ch_frames:
                        rows.append(TimelineRow(f"  {ch_label}", ch_frames, ch_col, modes=ch_modes, row_kind=ch_kind))

            if isinstance(lyr, VectorLayer) and lyr.point_tracks:
                pt_frames: set[int] = set()
                pt_modes: dict[int, InterpolationType] = {}
                st_frames: set[int] = set()
                st_modes: dict[int, InterpolationType] = {}
                for tk, tr in lyr.point_tracks.items():
                    if _is_style_track_key(tk):
                        for kf in tr.keyframes:
                            st_frames.add(kf.frame)
                            st_modes[kf.frame] = kf.interpolation
                    else:
                        for kf in tr.keyframes:
                            pt_frames.add(kf.frame)
                            pt_modes[kf.frame] = kf.interpolation
                if pt_frames:
                    rows.append(TimelineRow(f"Points ({lyr.name})", pt_frames, "#FF7043", layer=lyr, modes=pt_modes, row_kind="points"))
                if st_frames:
                    rows.append(TimelineRow(f"Style ({lyr.name})", st_frames, "#EC4899", layer=lyr, modes=st_modes, row_kind="style"))

            if isinstance(lyr, BoneLayer) and self._bones_expanded:
                def _bone_chan(bones_list: list, suffixes: tuple[str, ...]) -> tuple[set[int], dict[int, InterpolationType]]:
                    fs: set[int] = set()
                    ms: dict[int, InterpolationType] = {}
                    for bn in bones_list:
                        for suf in suffixes:
                            tr = lyr.bone_tracks.get(f"{bn.id}:{suf}")
                            if tr:
                                for kf in tr.keyframes:
                                    fs.add(kf.frame)
                                    ms[kf.frame] = kf.interpolation
                    return fs, ms

                ang_f, ang_m = _bone_chan(lyr.bones, ("angle",))
                pos_f, pos_m = _bone_chan(lyr.bones, ("x", "y"))
                scl_f, scl_m = _bone_chan(lyr.bones, ("length",))
                if ang_f or pos_f or lyr.bones:
                    rows.append(TimelineRow("Bone Angle", ang_f, "#CBD5E1", layer=lyr, modes=ang_m, row_kind="bone_angle"))
                    rows.append(TimelineRow("Bone Position", pos_f, "#CBD5E1", layer=lyr, modes=pos_m, row_kind="bone_pos"))
                if scl_f:
                    rows.append(TimelineRow("Bone Scale", scl_f, "#CBD5E1", layer=lyr, modes=scl_m, row_kind="bone_scale"))

                sel_bone = lyr.get_bone(self._state.selected_bone_id) if self._state.selected_bone_id else None
                if sel_bone is not None:
                    sa_f, sa_m = _bone_chan([sel_bone], ("angle",))
                    sp_f, sp_m = _bone_chan([sel_bone], ("x", "y"))
                    ss_f, ss_m = _bone_chan([sel_bone], ("length",))
                    rows.append(TimelineRow(f"{sel_bone.name} Angle", sa_f, "#EF4444", layer=lyr, bone_id=sel_bone.id, modes=sa_m, row_kind="sel_bone_angle"))
                    rows.append(TimelineRow(f"{sel_bone.name} Pos", sp_f, "#EF4444", layer=lyr, bone_id=sel_bone.id, modes=sp_m, row_kind="sel_bone_pos"))
                    if ss_f:
                        rows.append(TimelineRow(f"{sel_bone.name} Scale", ss_f, "#EF4444", layer=lyr, bone_id=sel_bone.id, modes=ss_m, row_kind="sel_bone_scale"))

            if isinstance(lyr, SwitchLayer):
                rows.append(
                    TimelineRow(
                        f"Switch: {lyr.name}",
                        set(lyr.active_child_track.keyframe_frames()),
                        "#4FC3F7",
                        row_kind="switch",
                    )
                )
            if isinstance(lyr, ParticleLayer):
                p_frames = {0}
                for tr in lyr.tracks.values():
                    p_frames.update(tr.keyframe_frames())
                rows.append(TimelineRow(f"Particle: {lyr.particle_preset.title()}", p_frames, "#38BDF8", row_kind="particle"))
            lo_trk = getattr(lyr, "layer_order_track", None)
            if lo_trk is not None and lo_trk.keyframes:
                lo_modes = {kf.frame: kf.interpolation for kf in lo_trk.keyframes}
                rows.append(TimelineRow(f"Layer Order ({lyr.name})", set(lo_trk.keyframe_frames()), "#38BDF8", layer=lyr, modes=lo_modes, row_kind="layer_order"))

        if layer is not None:
            _collect_layer_rows(layer)
        else:
            for lyr in self._state.doc.layers:
                if isinstance(lyr, BoneLayer):
                    _collect_layer_rows(lyr)
                    break

        if bool(getattr(self._state, "editing_action_name", None)):
            return rows

        doc_lo = getattr(self._state.doc, "layer_order_track", None)
        if doc_lo is not None and doc_lo.keyframes:
            doc_lo_modes = {kf.frame: kf.interpolation for kf in doc_lo.keyframes}
            rows.append(TimelineRow("Layer Order", set(doc_lo.keyframe_frames()), "#38BDF8", modes=doc_lo_modes, row_kind="layer_order"))

        cam_frames: set[int] = set()
        cam_modes: dict[int, InterpolationType] = {}
        for tr in self._state.doc.camera_tracks.values():
            for kf in tr.keyframes:
                cam_frames.add(kf.frame)
                cam_modes[kf.frame] = kf.interpolation
        rows.append(TimelineRow("Camera", cam_frames, "#BA68C8", modes=cam_modes, row_kind="camera"))
        if self._bones_expanded:
            for ch_kind, ch_label, ch_col, ch_keys in _CAMERA_CHANNELS:
                ch_frames: set[int] = set()
                ch_modes: dict[int, InterpolationType] = {}
                for k in ch_keys:
                    tr = self._state.doc.camera_tracks.get(k)
                    if tr:
                        for kf in tr.keyframes:
                            ch_frames.add(kf.frame)
                            ch_modes[kf.frame] = kf.interpolation
                if ch_frames:
                    rows.append(TimelineRow(f"  {ch_label}", ch_frames, ch_col, modes=ch_modes, row_kind=ch_kind))

        return rows

    def _eff_frame_w(self) -> float:
        total = max(1, self._state.doc.total_frames)
        max_fw = max(0.05, (64000.0 - self.LABEL_W - 24.0) / total)
        return min(self._frame_w, max_fw)

    def _recompute_size(self) -> None:
        rows = self._collect_rows()
        total = max(1, self._state.doc.total_frames)
        fw = self._eff_frame_w()
        w = min(65000, int(self.LABEL_W + total * fw + 24))
        h = max(110, self.RULER_H + len(rows) * self.ROW_H + 8)
        if self.minimumWidth() != w or self.minimumHeight() != h:
            self.setMinimumSize(w, h)
        self.update()

    def zoom_by(self, factor: float) -> None:
        self._frame_w = max(2.0, min(36.0, self._frame_w * factor))
        self._recompute_size()

    def fit_all_frames(self, available_width: int) -> None:
        total = max(1, self._state.doc.total_frames)
        usable = max(120.0, float(available_width - self.LABEL_W - 30))
        self._frame_w = max(2.0, min(36.0, usable / total))
        self._recompute_size()

    def wheelEvent(self, event: QWheelEvent) -> None:
        pos = event.position()
        mods = event.modifiers()
        # Ctrl+Wheel or wheel on the frame ruler zooms horizontally;
        # wheel over the channel list or scrollable rows scrolls vertically via QScrollArea.
        if (mods & Qt.KeyboardModifier.ControlModifier) or pos.y() < self.RULER_H:
            factor = 1.18 if event.angleDelta().y() > 0 else 0.85
            self.zoom_by(factor)
            event.accept()
            return
        parent_vp = self.parentWidget()
        has_v_overflow = parent_vp is not None and self.height() > parent_vp.height() + 2
        if pos.x() < self.LABEL_W or has_v_overflow:
            event.ignore()
            return
        factor = 1.18 if event.angleDelta().y() > 0 else 0.85
        self.zoom_by(factor)
        event.accept()

    def _x_to_frame(self, x: float) -> int:
        fw = max(0.01, self._eff_frame_w())
        f = int((x - self.LABEL_W) // fw)
        return max(0, min(self._state.doc.total_frames - 1, f))

    def _frame_to_x(self, frame: int) -> float:
        fw = self._eff_frame_w()
        return self.LABEL_W + frame * fw + fw * 0.5

    @staticmethod
    def _row_uid(row: TimelineRow) -> str:
        return f"{row.row_kind}:{row.bone_id or row.label}"

    def _row_tracks(self, row: TimelineRow) -> list:
        layer = self._state.get_selected_layer()
        if layer is None:
            layer = next((l for l in self._state.doc.layers if isinstance(l, BoneLayer)), None)
        t_lyr = row.layer if row.layer is not None else layer
        if row.row_kind == "transform" and t_lyr is not None:
            return [tr for k, tr in t_lyr.tracks.items() if k not in _FILTER_TRACK_KEYS and k not in _FX_TRACK_KEYS]
        if row.row_kind == "layer_fx" and t_lyr is not None:
            return [tr for k, tr in t_lyr.tracks.items() if k in _FX_TRACK_KEYS]
        if row.row_kind.startswith("fx_prop:") and t_lyr is not None:
            fk = row.row_kind.split(":", 1)[1]
            return [t_lyr.tracks[fk]] if fk in t_lyr.tracks else []
        if row.row_kind == "filter" and t_lyr is not None:
            return [tr for k, tr in t_lyr.tracks.items() if k in _FILTER_TRACK_KEYS]
        if t_lyr is not None:
            for ch_kind, _ch_label, _ch_col, ch_keys in _TRANSFORM_CHANNELS:
                if row.row_kind == ch_kind:
                    return [t_lyr.tracks[k] for k in ch_keys if k in t_lyr.tracks]
        v_lyr = row.layer if isinstance(row.layer, VectorLayer) else (layer if isinstance(layer, VectorLayer) else None)
        if row.row_kind == "points" and isinstance(v_lyr, VectorLayer):
            return [tr for tk, tr in v_lyr.point_tracks.items() if not _is_style_track_key(tk)]
        if row.row_kind == "style" and isinstance(v_lyr, VectorLayer):
            return [tr for tk, tr in v_lyr.point_tracks.items() if _is_style_track_key(tk)]
        if row.row_kind in ("bone", "bone_angle", "bone_pos", "bone_scale", "sel_bone_angle", "sel_bone_pos", "sel_bone_scale"):
            bl = row.layer if isinstance(row.layer, BoneLayer) else (layer if isinstance(layer, BoneLayer) else None)
            if bl is None:
                bl = next((l for l in self._state.doc.layers if isinstance(l, BoneLayer)), None)
            if isinstance(bl, BoneLayer):
                if row.row_kind == "bone" and row.bone_id:
                    return [tr for k, tr in bl.bone_tracks.items() if k.startswith(f"{row.bone_id}:")]
                if row.row_kind == "bone_angle":
                    return [tr for k, tr in bl.bone_tracks.items() if k.endswith(":angle")]
                if row.row_kind == "bone_pos":
                    return [tr for k, tr in bl.bone_tracks.items() if k.endswith((":x", ":y", ":pos_x", ":pos_y"))]
                if row.row_kind == "bone_scale":
                    return [tr for k, tr in bl.bone_tracks.items() if k.endswith((":length", ":scale"))]
                if row.row_kind == "sel_bone_angle" and row.bone_id:
                    return [tr for k, tr in bl.bone_tracks.items() if k == f"{row.bone_id}:angle"]
                if row.row_kind == "sel_bone_pos" and row.bone_id:
                    return [tr for k, tr in bl.bone_tracks.items() if k in (f"{row.bone_id}:x", f"{row.bone_id}:y", f"{row.bone_id}:pos_x", f"{row.bone_id}:pos_y")]
                if row.row_kind == "sel_bone_scale" and row.bone_id:
                    return [tr for k, tr in bl.bone_tracks.items() if k in (f"{row.bone_id}:length", f"{row.bone_id}:scale")]
        if row.row_kind == "switch" and isinstance(layer, SwitchLayer):
            return [layer.active_child_track]
        if row.row_kind == "layer_order":
            if row.layer is not None and getattr(row.layer, "layer_order_track", None) is not None:
                return [row.layer.layer_order_track]
            doc_lo = getattr(self._state.doc, "layer_order_track", None)
            return [doc_lo] if doc_lo is not None else []
        if row.row_kind == "camera":
            return list(self._state.doc.camera_tracks.values())
        for ch_kind, _ch_label, _ch_col, ch_keys in _CAMERA_CHANNELS:
            if row.row_kind == ch_kind:
                return [self._state.doc.camera_tracks[k] for k in ch_keys if k in self._state.doc.camera_tracks]
        return []

    def _clear_row_keyframes(self, row: TimelineRow) -> None:
        tracks = self._row_tracks(row)
        changed = False
        for tr in tracks:
            if tr.keyframes:
                tr.keyframes.clear()
                changed = True
        if changed:
            self._state.scene_dirty.emit()

    def _move_row_keyframe(self, row: TimelineRow, old_f: int, new_f: int) -> bool:
        if old_f == new_f:
            return False
        changed = False
        for tr in self._row_tracks(row):
            for kf in tr.keyframes:
                if kf.frame == old_f:
                    kf.frame = new_f
                    changed = True
            if changed:
                tr.keyframes.sort(key=lambda k: k.frame)
        return changed

    def _hit_test_action_clip(self, x: float, y: float) -> tuple[BoneLayer, dict, str] | None:
        if getattr(self._state, "editing_action_name", None) or getattr(self._state, "editing_smart_action_id", None):
            return None
        if x < self.LABEL_W or y < self.RULER_H:
            return None
        rows = self._collect_rows()
        row_idx = int((y - self.RULER_H) // self.ROW_H)
        if not (0 <= row_idx < len(rows)):
            return None
        row = rows[row_idx]
        if row.row_kind not in ("bone_angle", "bone_pos", "sel_bone_angle", "sel_bone_pos"):
            return None
        bl = row.layer
        clips = getattr(bl, "action_clips", None) if isinstance(bl, BoneLayer) else None
        if not clips:
            return None
        for clip in reversed(clips):
            x0 = self._frame_to_x(int(clip.get("start", 0))) - 4.0
            x1 = self._frame_to_x(int(clip.get("end", 1))) + 4.0
            if x0 <= x <= x1:
                mode = "resize_end" if abs(x - x1) <= 9.0 else "move"
                return (bl, clip, mode)
        return None

    def _break_action_clip_ref(self, bl: BoneLayer, clip: dict) -> None:
        clips = getattr(bl, "action_clips", None)
        if clips and clip in clips:
            clips.remove(clip)
            if getattr(self, "_selected_action_clip", None) == (bl, clip):
                self._selected_action_clip = None
            self._state.document_changed.emit()
            self._state.scene_dirty.emit()
            self.update()

    def _delete_action_clip_ref(self, bl: BoneLayer, clip: dict) -> None:
        s_f, e_f = int(clip.get("start", 0)), int(clip.get("end", 0))
        for tr in bl.bone_tracks.values():
            tr.keyframes = [kf for kf in tr.keyframes if not (s_f <= kf.frame <= e_f)]
        for tr in bl.tracks.values():
            tr.keyframes = [kf for kf in tr.keyframes if not (s_f <= kf.frame <= e_f)]
        self._break_action_clip_ref(bl, clip)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            x, y = event.position().x(), event.position().y()
            rows = self._collect_rows()
            if y >= self.RULER_H:
                row_idx = int((y - self.RULER_H) // self.ROW_H)
                if 0 <= row_idx < len(rows):
                    row = rows[row_idx]
                    self._active_row_uid = self._row_uid(row)
                    prev_kind = getattr(self._state, "active_timeline_row_kind", "transform")
                    self._state.active_timeline_row_kind = row.row_kind
                    if row.bone_id:
                        self._state.select_bone(row.bone_id)
                    elif prev_kind != row.row_kind:
                        self._state.selection_changed.emit()
                    if x < self.LABEL_W:
                        if row.row_kind == "transform" and (self.LABEL_W - 42) <= x <= (self.LABEL_W - 22):
                            self._bones_expanded = not self._bones_expanded
                            self._recompute_size()
                            return
                        if row.row_kind == "layer_fx" and row.layer is not None and (self.LABEL_W - 42) <= x <= (self.LABEL_W - 22):
                            if row.layer.id in self._fx_expanded_layers:
                                self._fx_expanded_layers.discard(row.layer.id)
                            else:
                                self._fx_expanded_layers.add(row.layer.id)
                            self._recompute_size()
                            return
                        if not row.is_audio and (self.LABEL_W - 22) <= x <= self.LABEL_W:
                            self._clear_row_keyframes(row)
                            return
                    else:
                        if row.row_kind == "srt":
                            f = self._x_to_frame(x)
                            for c_idx, (sf, ef, _txt) in enumerate(self._state.doc.subtitles):
                                if sf <= f <= ef or abs(x - self._frame_to_x(ef)) <= 6.0:
                                    mode = "resize_end" if abs(x - self._frame_to_x(ef)) <= 6.0 else "move"
                                    self._drag_srt_clip = (c_idx, sf, ef, f, mode)
                                    self._drag_moved_dirty = False
                                    self.setCursor(Qt.CursorShape.SizeHorCursor if mode == "resize_end" else Qt.CursorShape.ClosedHandCursor)
                                    self.update()
                                    return
                        if row.is_audio and row.row_kind.startswith("audio:"):
                            ti = int(row.row_kind.split(":", 1)[1])
                            if 0 <= ti < len(self._state.doc.audio_tracks):
                                track = self._state.doc.audio_tracks[ti]
                                f = self._x_to_frame(x)
                                self._drag_audio_clip = (ti, max(0, track.start_frame), f)
                                self._drag_moved_dirty = False
                                self.update()
                                return
                        hit_clip = self._hit_test_action_clip(x, y)
                        if hit_clip is not None:
                            bl, clip, mode = hit_clip
                            self._selected_action_clip = (bl, clip)
                            self.setFocus()
                            s_f = int(clip.get("start", 0))
                            e_f = int(clip.get("end", s_f + 1))
                            snap: list[tuple] = []
                            for tr in (*bl.bone_tracks.values(), *bl.tracks.values()):
                                inside = [(kf.frame, kf) for kf in tr.keyframes if s_f <= kf.frame <= e_f]
                                outside = [kf for kf in tr.keyframes if not (s_f <= kf.frame <= e_f)]
                                if inside:
                                    snap.append((tr, inside, outside))
                            self._drag_action_clip = {
                                "layer": bl,
                                "clip": clip,
                                "mode": mode,
                                "orig_start": s_f,
                                "orig_end": e_f,
                                "click_f": self._x_to_frame(x),
                                "snap": snap,
                            }
                            self._drag_moved_dirty = False
                            self.setCursor(Qt.CursorShape.SizeHorCursor if mode == "resize_end" else Qt.CursorShape.ClosedHandCursor)
                            self.update()
                            return
                        for c_lyr, c_edge, hx, hy, hh in getattr(self, "_clip_trim_handles", []):
                            if abs(x - hx) <= 7.0 and hy <= y <= hy + hh:
                                self._drag_clip_trim = (c_lyr, c_edge)
                                self._drag_moved_dirty = False
                                self.setCursor(Qt.CursorShape.SizeHorCursor)
                                self.update()
                                return
                        for c_row, c_kf_f, hx, hy in self._cycle_target_handles:
                            if self._row_uid(c_row) == self._row_uid(row) and abs(x - hx) <= 7.5 and abs(y - hy) <= 6.0:
                                self._drag_cycle_target = (row, c_kf_f)
                                self._drag_moved_dirty = False
                                self.update()
                                return
                        for kf_f in row.frames:
                            kx = self._frame_to_x(kf_f)
                            if abs(x - kx) <= 6.5:
                                key = (self._row_uid(row), kf_f)
                                if event.modifiers() & (Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.ControlModifier):
                                    if key in self._selected_kfs:
                                        self._selected_kfs.remove(key)
                                    else:
                                        self._selected_kfs.add(key)
                                elif key not in self._selected_kfs:
                                    self._selected_kfs = {key}
                                self._selected_cell = (row_idx, kf_f)
                                self._drag_kf_info = (row, kf_f)
                                self._drag_rows_cache = rows
                                self._drag_moved_dirty = False
                                self.setCursor(Qt.CursorShape.ClosedHandCursor)
                                self._playback.set_frame(kf_f)
                                self._state.set_frame(kf_f)
                                self.kfSelectionChanged.emit()
                                self.update()
                                return
                        f = self._x_to_frame(x)
                        if self._selected_kfs and not (event.modifiers() & (Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.ControlModifier)):
                            uid = self._row_uid(row)
                            row_sel_fs = [sf for r_uid, sf in self._selected_kfs if r_uid == uid]
                            if len(row_sel_fs) >= 2 and min(row_sel_fs) <= f <= max(row_sel_fs):
                                self._selected_cell = (row_idx, f)
                                self._drag_kf_info = (row, f)
                                self._drag_rows_cache = rows
                                self._drag_moved_dirty = False
                                self.setCursor(Qt.CursorShape.ClosedHandCursor)
                                self.update()
                                return
                        self._selected_cell = (row_idx, f)
                        self._playback.set_frame(f)
                        self._state.set_frame(f)
                        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                            self._marquee_base_kfs = set(self._selected_kfs)
                        else:
                            self._marquee_base_kfs.clear()
                            self._selected_kfs.clear()
                            self.kfSelectionChanged.emit()
                        self._drag_rows_cache = rows
                        self._marquee_start = event.position()
                        self._marquee_curr = event.position()
                        self.update()
                        return
            if x >= self.LABEL_W:
                self._scrubbing = True
                f = self._x_to_frame(x)
                self._playback.set_frame(f)
                self._state.set_frame(f)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_action_clip is not None:
            dc = self._drag_action_clip
            clip = dc["clip"]
            orig_s, orig_e = dc["orig_start"], dc["orig_end"]
            cur_f = self._x_to_frame(event.position().x())
            df = cur_f - dc["click_f"]
            if dc["mode"] == "move":
                new_s = max(0, orig_s + df)
                new_e = new_s + (orig_e - orig_s)
                shift = new_s - orig_s
                clip["start"] = new_s
                clip["end"] = new_e
                for tr, inside, outside in dc["snap"]:
                    moved_kfs = []
                    for orig_f, kf in inside:
                        kf.frame = orig_f + shift
                        moved_kfs.append(kf)
                    tr.keyframes = sorted(outside + moved_kfs, key=lambda k: k.frame)
            else:
                # Check if this Action Clip is a Cycle-based loop (Walk / Run / Idle):
                # Stretching the right edge loops MORE steps at the same natural speed instead of slow-motion stretching!
                cyc_frames = [
                    orig_f
                    for _tr, inside, _out in dc["snap"]
                    for orig_f, kf in inside
                    if kf.interpolation == InterpolationType.CYCLE
                ]
                if cyc_frames:
                    from src.core.interpolation.evaluator import evaluate_track
                    from src.core.model.keyframes import Keyframe, KeyframeTrack

                    cyc_end = max(cyc_frames)
                    new_e = max(cyc_end + 1, orig_e + df)
                    clip["end"] = new_e
                    for tr, inside, outside in dc["snap"]:
                        cycle_kfs = [kf for orig_f, kf in inside if orig_f <= cyc_end]
                        stop_kfs = [kf for orig_f, kf in inside if orig_f > cyc_end]
                        for orig_f, kf in inside:
                            if orig_f <= cyc_end:
                                kf.frame = orig_f
                        has_additive = any(
                            kf.interpolation == InterpolationType.CYCLE and getattr(kf, "cycle_additive", False)
                            for kf in cycle_kfs
                        )
                        if stop_kfs:
                            stop_kf = stop_kfs[-1]
                            stop_kf.frame = new_e
                            if has_additive:
                                tmp_tr = KeyframeTrack(tr.property_name, tr.default_value, sorted(cycle_kfs, key=lambda k: k.frame))
                                stop_kf.value = float(evaluate_track(tmp_tr, float(new_e)))
                            kept = cycle_kfs + [stop_kf]
                        else:
                            tmp_tr = KeyframeTrack(tr.property_name, tr.default_value, sorted(cycle_kfs, key=lambda k: k.frame))
                            val_end = evaluate_track(tmp_tr, float(new_e))
                            stop_kf = Keyframe(frame=new_e, value=val_end, interpolation=InterpolationType.SMOOTH)
                            kept = cycle_kfs + [stop_kf]
                        by_frame: dict[int, object] = {kf.frame: kf for kf in outside}
                        for kf in kept:
                            by_frame[kf.frame] = kf
                        tr.keyframes = sorted(by_frame.values(), key=lambda k: k.frame)
                else:
                    new_e = max(orig_s + 2, orig_e + df)
                    clip["end"] = new_e
                    span_old = max(1, orig_e - orig_s)
                    span_new = max(1, new_e - orig_s)
                    for tr, inside, outside in dc["snap"]:
                        by_frame = {kf.frame: kf for kf in outside}
                        for orig_f, kf in inside:
                            kf.frame = orig_s + round((orig_f - orig_s) * span_new / span_old)
                            by_frame[kf.frame] = kf
                        tr.keyframes = sorted(by_frame.values(), key=lambda k: k.frame)
            self._drag_moved_dirty = True
            self.update()
            return
        if self._drag_srt_clip is not None:
            c_idx, orig_sf, orig_ef, click_f, mode = self._drag_srt_clip
            if 0 <= c_idx < len(self._state.doc.subtitles):
                _sf, _ef, txt = self._state.doc.subtitles[c_idx]
                df = self._x_to_frame(event.position().x()) - click_f
                if mode == "resize_end":
                    new_sf = orig_sf
                    new_ef = max(orig_sf + 1, orig_ef + df)
                else:
                    new_sf = max(0, orig_sf + df)
                    new_ef = new_sf + max(1, orig_ef - orig_sf)
                if (new_sf, new_ef) != (_sf, _ef):
                    self._state.doc.subtitles[c_idx] = (new_sf, new_ef, txt)
                    if mode == "move":
                        aid = f"srt_{c_idx}"
                        for tr_a in self._state.doc.audio_tracks:
                            if tr_a.id == aid:
                                tr_a.start_frame = new_sf
                    self._drag_moved_dirty = True
                    self.update()
            return
        if self._drag_audio_clip is not None:
            ti, orig_sf, click_f = self._drag_audio_clip
            if 0 <= ti < len(self._state.doc.audio_tracks):
                cur_f = self._x_to_frame(event.position().x())
                new_sf = max(0, orig_sf + (cur_f - click_f))
                tr = self._state.doc.audio_tracks[ti]
                if tr.start_frame != new_sf:
                    tr.start_frame = new_sf
                    if tr.id.startswith("srt_") and tr.id[4:].isdigit():
                        c_idx = int(tr.id[4:])
                        if 0 <= c_idx < len(self._state.doc.subtitles):
                            csf, cef, ctxt = self._state.doc.subtitles[c_idx]
                            dur = max(1, cef - csf)
                            self._state.doc.subtitles[c_idx] = (new_sf, new_sf + dur, ctxt)
                    self._drag_moved_dirty = True
                    self.update()
            return
        if getattr(self, "_drag_clip_trim", None) is not None:
            c_lyr, c_edge = self._drag_clip_trim
            new_f = max(0, min(self._state.doc.total_frames - 1, self._x_to_frame(event.position().x())))
            if c_edge == "in":
                c_out = int(getattr(c_lyr, "clip_end_frame", 0) or 0)
                if c_out > 0:
                    new_f = min(new_f, max(0, c_out - 1))
                if c_lyr.clip_start_frame != new_f:
                    c_lyr.clip_start_frame = new_f
                    self._drag_moved_dirty = True
                    self.update()
            else:
                c_in = int(getattr(c_lyr, "clip_start_frame", 0) or 0)
                new_f = max(c_in + 1, new_f)
                if c_lyr.clip_end_frame != new_f:
                    c_lyr.clip_end_frame = new_f
                    self._drag_moved_dirty = True
                    self.update()
            return
        if self._drag_cycle_target is not None:
            row, c_kf_f = self._drag_cycle_target
            new_tf = max(0, min(c_kf_f - 1, self._x_to_frame(event.position().x())))
            changed = False
            for tr in self._row_tracks(row):
                for kf in tr.keyframes:
                    if kf.frame == c_kf_f and kf.interpolation == InterpolationType.CYCLE:
                        if getattr(kf, "cycle_mode", "absolute") == "absolute":
                            if kf.cycle_target != new_tf:
                                kf.cycle_target = new_tf
                                changed = True
                        else:
                            new_rel = max(1, c_kf_f - new_tf)
                            if kf.cycle_target != new_rel:
                                kf.cycle_target = new_rel
                                changed = True
            if changed:
                self._drag_moved_dirty = True
                self.update()
            return
        if self._drag_kf_info is not None:
            row, old_f = self._drag_kf_info
            new_f = self._x_to_frame(event.position().x())
            delta = new_f - old_f
            if delta == 0:
                return
            row_uid = self._row_uid(row)
            row_sel_fs = [sf for r_uid, sf in self._selected_kfs if r_uid == row_uid]
            in_sel_span = bool(row_sel_fs and min(row_sel_fs) <= old_f <= max(row_sel_fs))
            items = list(self._selected_kfs) if in_sel_span else [(row_uid, old_f)]
            min_f = min(f for _, f in items)
            if min_f + delta < 0:
                delta = -min_f
            if delta == 0:
                return
            rows_src = self._drag_rows_cache if self._drag_rows_cache is not None else self._collect_rows()
            row_map = {self._row_uid(r): r for r in rows_src}
            ordered = sorted(items, key=lambda x: x[1], reverse=(delta > 0))
            moved: set[tuple[str, int]] = set()
            any_moved = False
            for rk, kf_f in ordered:
                target_row = row_map.get(rk)
                if target_row is not None and self._move_row_keyframe(target_row, kf_f, kf_f + delta):
                    moved.add((rk, kf_f + delta))
                    any_moved = True
                else:
                    moved.add((rk, kf_f))
            if any_moved:
                if in_sel_span:
                    self._selected_kfs = moved
                else:
                    self._selected_kfs = {(row_uid, old_f + delta)}
                self._drag_kf_info = (row, old_f + delta)
                self._drag_moved_dirty = True
                self._playback.set_frame(old_f + delta)
                self.update()
            return
        if self._marquee_start is not None:
            self._marquee_curr = event.position()
            r = QRectF(self._marquee_start, self._marquee_curr).normalized()
            rows = self._drag_rows_cache if self._drag_rows_cache is not None else self._collect_rows()
            sel = set(self._marquee_base_kfs)
            for r_idx, row in enumerate(rows):
                y_top = self.RULER_H + r_idx * self.ROW_H
                y_bot = y_top + self.ROW_H
                if y_top <= r.bottom() and y_bot >= r.top():
                    row_uid = self._row_uid(row)
                    hit_dot = False
                    for kf_f in row.frames:
                        kx = self._frame_to_x(kf_f)
                        if r.left() <= kx <= r.right():
                            sel.add((row_uid, kf_f))
                            hit_dot = True
                    if not hit_dot and r.width() >= 4.0 and len(row.frames) >= 2:
                        s_frames = sorted(row.frames)
                        for idx_f in range(len(s_frames) - 1):
                            sf_a, sf_b = s_frames[idx_f], s_frames[idx_f + 1]
                            x0_a, x1_b = self._frame_to_x(sf_a), self._frame_to_x(sf_b)
                            if x0_a <= r.right() and x1_b >= r.left():
                                sel.add((row_uid, sf_a))
                                sel.add((row_uid, sf_b))
            if sel != self._selected_kfs:
                self._selected_kfs = sel
                self.kfSelectionChanged.emit()
            self.update()
            return
        if self._scrubbing:
            f = self._x_to_frame(event.position().x())
            self._playback.set_frame(f)
            self._state.set_frame(f)
            return
        if event.buttons() == Qt.MouseButton.NoButton:
            px, py = event.position().x(), event.position().y()
            hit_clip = self._hit_test_action_clip(px, py)
            if hit_clip is not None:
                self.setCursor(Qt.CursorShape.SizeHorCursor if hit_clip[2] == "resize_end" else Qt.CursorShape.OpenHandCursor)
                _bl, clip, _mode = hit_clip
                cname = clip.get("name", "Action")
                sf, ef = int(clip.get("start", 0)), int(clip.get("end", 0))
                QToolTip.showText(
                    event.globalPosition().toPoint(),
                    f"Action Clip '{cname}' (Frames {sf} → {ef}) | Click + Del or Right-click: Delete",
                    self,
                )
                return
            self.unsetCursor()
            if px >= self.LABEL_W:
                f = self._x_to_frame(px)
                if py < self.RULER_H:
                    QToolTip.showText(
                        event.globalPosition().toPoint(),
                        f"Timeline Ruler — Frame {f} | Click/Drag to scrub",
                        self,
                    )
                    return
                rows = self._collect_rows()
                r_idx = int((py - self.RULER_H) // self.ROW_H)
                if 0 <= r_idx < len(rows):
                    row = rows[r_idx]
                    for kf_f in row.frames:
                        if abs(px - self._frame_to_x(kf_f)) <= 6.5:
                            self.setCursor(Qt.CursorShape.OpenHandCursor)
                            mode = row.modes.get(kf_f, InterpolationType.SMOOTH)
                            m_name = mode.value.replace("_", " ").title() if hasattr(mode, "value") else str(mode)
                            QToolTip.showText(
                                event.globalPosition().toPoint(),
                                f"{row.label} — Keyframe @ Frame {kf_f} ({m_name}) | Double-click: Inspect | Drag: Move",
                                self,
                            )
                            return
                    uid = self._row_uid(row)
                    row_sel_fs = [sf for r_uid, sf in self._selected_kfs if r_uid == uid]
                    if len(row_sel_fs) >= 2 and min(row_sel_fs) <= f <= max(row_sel_fs):
                        self.setCursor(Qt.CursorShape.OpenHandCursor)
                    s_frames = sorted(row.frames)
                    for i in range(len(s_frames) - 1):
                        if s_frames[i] < f < s_frames[i + 1]:
                            mode = row.modes.get(s_frames[i], InterpolationType.SMOOTH)
                            m_lbl = mode.value.replace("_", " ").title() if hasattr(mode, "value") else str(mode)
                            QToolTip.showText(
                                event.globalPosition().toPoint(),
                                f"{row.label} — Tween Span (Frames {s_frames[i]} → {s_frames[i + 1]}, {m_lbl}) | Right-click: Motion Graph • Double-click: + Key",
                                self,
                            )
                            return
                    QToolTip.showText(
                        event.globalPosition().toPoint(),
                        f"{row.label} — Frame {f} | Double-click or '+ Key' to add keyframe",
                        self,
                    )
                    return
            QToolTip.hideText()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            if self._marquee_start is not None and (event.position() - self._marquee_start).manhattanLength() < 4.0:
                f = self._x_to_frame(event.position().x())
                self._playback.set_frame(f)
                self._state.set_frame(f)
                rows_clk = self._drag_rows_cache if self._drag_rows_cache is not None else self._collect_rows()
                r_idx_clk = int((event.position().y() - self.RULER_H) // self.ROW_H)
                if 0 <= r_idx_clk < len(rows_clk) and event.position().x() >= self.LABEL_W:
                    c_row = rows_clk[r_idx_clk]
                    c_uid = self._row_uid(c_row)
                    self._active_row_uid = c_uid
                    s_fs = sorted(c_row.frames)
                    for fa, fb in zip(s_fs, s_fs[1:]):
                        if fa <= f <= fb:
                            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                                self._selected_kfs.add((c_uid, fa))
                                self._selected_kfs.add((c_uid, fb))
                            else:
                                self._selected_kfs = {(c_uid, fa), (c_uid, fb)}
                            self.kfSelectionChanged.emit()
                            break
            if self._drag_moved_dirty and (self._drag_kf_info is not None or self._drag_cycle_target is not None or getattr(self, "_drag_clip_trim", None) is not None or self._drag_audio_clip is not None or self._drag_action_clip is not None or self._drag_srt_clip is not None):
                if self._drag_kf_info is not None:
                    self._state.set_frame(self._drag_kf_info[1])
                self._state.scene_dirty.emit()
                self._state.document_changed.emit()
            self._scrubbing = False
            self._drag_kf_info = None
            self._drag_cycle_target = None
            self._drag_clip_trim = None
            self._drag_audio_clip = None
            self._drag_action_clip = None
            self._drag_srt_clip = None
            self.unsetCursor()
            self.unsetCursor()
            self._drag_rows_cache = None
            self._drag_moved_dirty = False
            self._marquee_base_kfs.clear()
            self._marquee_start = None
            self._marquee_curr = None
            self.update()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            x, y = event.position().x(), event.position().y()
            if x >= self.LABEL_W and y >= self.RULER_H:
                rows = self._collect_rows()
                row_idx = int((y - self.RULER_H) // self.ROW_H)
                if 0 <= row_idx < len(rows):
                    row = rows[row_idx]
                    for kf_f in row.frames:
                        if abs(x - self._frame_to_x(kf_f)) <= 6.5:
                            self._playback.set_frame(kf_f)
                            self._state.set_frame(kf_f)
                            self._open_keyframe_inspector(row, kf_f)
                            return
                    f = self._x_to_frame(x)
                    self._selected_cell = (row_idx, f)
                    self._playback.set_frame(f)
                    self._state.set_frame(f)
                    if not row.is_audio:
                        from src.core.interpolation.evaluator import evaluate_track
                        tracks = self._row_tracks(row)
                        for tr in tracks:
                            val = evaluate_track(tr, float(f))
                            tr.set_keyframe(f, val, InterpolationType.SMOOTH)
                        if tracks:
                            self._state.scene_dirty.emit()
                    self.update()

    def event(self, ev) -> bool:
        if ev.type() == QEvent.Type.ShortcutOverride:
            if (ev.modifiers() & Qt.KeyboardModifier.ControlModifier) and ev.key() in (Qt.Key.Key_C, Qt.Key.Key_V):
                ev.accept()
                return True
            if ev.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
                ev.accept()
                return True
        return super().event(ev)

    def keyPressEvent(self, event) -> None:
        mods = event.modifiers()
        if (mods & Qt.KeyboardModifier.ControlModifier) and event.key() == Qt.Key.Key_C:
            self.copy_selected_keyframes()
            event.accept()
            return
        if (mods & Qt.KeyboardModifier.ControlModifier) and event.key() == Qt.Key.Key_V:
            self.paste_keyframes_at_playhead()
            event.accept()
            return
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            sel_clip = getattr(self, "_selected_action_clip", None)
            if sel_clip is not None:
                c_bl, c_clip = sel_clip
                if c_clip in (getattr(c_bl, "action_clips", None) or []):
                    self._delete_action_clip_ref(c_bl, c_clip)
                    event.accept()
                    return
                self._selected_action_clip = None
            self.delete_selected_keyframes()
            event.accept()
            return
        super().keyPressEvent(event)

    def copy_selected_keyframes(self) -> int:
        import copy as _copy
        if self._selected_kfs:
            rows = {self._row_uid(r): r for r in self._collect_rows()}
            anchor = min(f for _, f in self._selected_kfs)
            copied_entries: list[tuple[object, int, object]] = []
            copied_dict: dict[str, list[tuple[int, object]]] = {}
            seen: set[tuple[int, int]] = set()
            for r_uid, kf_f in sorted(self._selected_kfs):
                row = rows.get(r_uid)
                if row is None:
                    continue
                for tr in self._row_tracks(row):
                    for kf in tr.keyframes:
                        if kf.frame == kf_f and (id(tr), kf_f) not in seen:
                            seen.add((id(tr), kf_f))
                            dc = _copy.deepcopy(kf)
                            copied_entries.append((tr, kf_f - anchor, dc))
                            copied_dict.setdefault(tr.property_name, []).append((kf_f - anchor, _copy.deepcopy(kf)))
            if copied_entries:
                self._copied_row_entries = copied_entries
                self._state._copied_kf_anchor = anchor
                self._state._copied_keyframes = copied_dict
                return len(copied_entries)
        self._copied_row_entries = []
        return self._state.copy_keyframes_at_frame(self._state.current_frame)

    def paste_keyframes_at_playhead(self) -> int:
        import copy as _copy
        entries = getattr(self, "_copied_row_entries", None)
        if entries:
            dest_f = int(self._state.current_frame)
            n = 0
            self._state.begin_undo_transaction("Paste Keyframes")
            for tr, offset, src_kf in entries:
                tf = dest_f + int(offset)
                new_kf = _copy.deepcopy(src_kf)
                new_kf.frame = tf
                tr.keyframes = [k for k in tr.keyframes if k.frame != tf]
                tr.keyframes.append(new_kf)
                tr.keyframes.sort(key=lambda k: k.frame)
                n += 1
            self._state.commit_undo_transaction()
            if n:
                self._state.scene_dirty.emit()
            self.update()
            return n
        cnt = self._state.paste_keyframes(self._state.current_frame)
        self.update()
        return cnt

    def delete_selected_keyframes(self) -> int:
        if not self._selected_kfs:
            return self._state.delete_keyframes_at_frame(self._state.current_frame)
        rows = {self._row_uid(r): r for r in self._collect_rows()}
        self._state.begin_undo_transaction("Delete Keyframes")
        total_del = 0
        for r_kind, kf_f in list(self._selected_kfs):
            row = rows.get(r_kind)
            if row is not None:
                for tr in self._row_tracks(row):
                    before = len(tr.keyframes)
                    tr.keyframes = [k for k in tr.keyframes if k.frame != kf_f]
                    total_del += before - len(tr.keyframes)
            else:
                total_del += self._state.delete_keyframes_at_frame(kf_f)
        self._state.commit_undo_transaction()
        self._selected_kfs.clear()
        if total_del:
            self._state.scene_dirty.emit()
        self.update()
        return total_del

    def contextMenuEvent(self, event) -> None:
        from PySide6.QtGui import QAction
        rows = self._collect_rows()
        clicked_row: TimelineRow | None = None
        pos = event.pos()
        y = float(pos.y())
        if y >= self.RULER_H:
            r_idx = int((y - self.RULER_H) // self.ROW_H)
            if 0 <= r_idx < len(rows):
                clicked_row = rows[r_idx]
        if pos.x() >= self.LABEL_W:
            f = self._x_to_frame(float(pos.x()))
            if clicked_row is not None and clicked_row.frames:
                nearest = min(clicked_row.frames, key=lambda kf: abs(kf - f))
                if abs(nearest - f) <= 1:
                    f = nearest
            self._playback.set_frame(f)
            self._state.set_frame(f)

        menu = QMenu(self)
        hit_clip = self._hit_test_action_clip(float(pos.x()), float(pos.y()))
        if hit_clip is not None:
            c_bl, c_clip, _mode = hit_clip
            cname = c_clip.get("name", "Action")
            menu.addAction(f"Break Reference '{cname}' (Convert to Keyframes)", lambda: self._break_action_clip_ref(c_bl, c_clip))
            menu.addAction(f"Delete Action Reference '{cname}'", lambda: self._delete_action_clip_ref(c_bl, c_clip))
            menu.addSeparator()
        parent_panel = self.parentWidget()
        while parent_panel is not None and not hasattr(parent_panel, "apply_easing_mode"):
            parent_panel = parent_panel.parentWidget()
        cur_f = self._state.current_frame

        if clicked_row is not None and clicked_row.frames and parent_panel is not None and hasattr(parent_panel, "_open_motion_graphs"):
            s_frames = sorted(clicked_row.frames)
            for i in range(len(s_frames) - 1):
                if s_frames[i] < cur_f < s_frames[i + 1]:
                    sf_i, ef_i = s_frames[i], s_frames[i + 1]
                    menu.addAction(f"📈 Edit Motion Graph (Frame {sf_i} → {ef_i})...", parent_panel._open_motion_graphs)
                    menu.addSeparator()
                    break

        from src.ui.dialogs.layer_settings.widgets import make_layer_fx_icon
        from src.ui.icons import make_action_icon
        menu.addAction(make_layer_fx_icon("tab_fx", 16), "Add Keyframe", lambda: self._add_kf_at_frame(clicked_row, cur_f))
        menu.addSeparator()
        menu.addAction(make_action_icon("del"), "Cut", lambda: self._cut_kf_action(clicked_row, cur_f))
        menu.addAction(make_action_icon("dup"), "Copy", lambda: self._copy_kf_action(clicked_row, cur_f))
        act_paste = menu.addAction(make_action_icon("dup"), "Paste", lambda: self._paste_kf_action(clicked_row, cur_f))
        act_paste.setEnabled(bool(self._state._copied_keyframes))
        menu.addSeparator()

        active_mode = clicked_row.modes.get(cur_f) if clicked_row is not None else None
        interp_items = [
            ("Smooth", InterpolationType.SMOOTH),
            ("Linear", InterpolationType.LINEAR),
            ("Ease In/Out", InterpolationType.EASE_IN_OUT),
            ("Ease In", InterpolationType.EASE_IN),
            ("Ease Out", InterpolationType.EASE_OUT),
            ("Bezier", InterpolationType.BEZIER),
            ("Step", InterpolationType.STEP),
        ]
        from src.ui.components.keyframe_dialog import INTERPOLATION_TOOLTIPS
        menu.setToolTipsVisible(True)
        for label, mode in interp_items:
            act = QAction(label, menu, checkable=True)
            act.setChecked(active_mode == mode)
            if mode in INTERPOLATION_TOOLTIPS:
                act.setToolTip(INTERPOLATION_TOOLTIPS[mode])
            act.triggered.connect(lambda _c=False, m=mode: self._apply_row_or_panel_easing(clicked_row, cur_f, m, parent_panel))
            menu.addAction(act)

        from src.ui.modern_icons import make_studio_icon
        menu.addAction(make_layer_fx_icon("tab_general", 16), "Keyframe Settings... (Cycle / Bounce / Hold)", lambda: self._open_keyframe_inspector(clicked_row, cur_f))
        act_noisy = menu.addAction(make_studio_icon("activity", size=14), "Noisy...", lambda: self._apply_noisy_to_row(clicked_row, cur_f))
        act_noisy.setToolTip(INTERPOLATION_TOOLTIPS[InterpolationType.NOISY])
        act_cyc = menu.addAction(make_studio_icon("loop", size=14), "Cycle...", lambda: self._open_keyframe_inspector(clicked_row, cur_f, InterpolationType.CYCLE))
        act_cyc.setToolTip(INTERPOLATION_TOOLTIPS[InterpolationType.CYCLE])
        act_bnc = menu.addAction(make_studio_icon("arrow_up", size=14), "Bounce...", lambda: self._open_keyframe_inspector(clicked_row, cur_f, InterpolationType.BOUNCE))
        act_bnc.setToolTip(INTERPOLATION_TOOLTIPS[InterpolationType.BOUNCE])
        act_el = menu.addAction(make_studio_icon("graphs", size=14), "Elastic...", lambda: self._open_keyframe_inspector(clicked_row, cur_f, InterpolationType.ELASTIC))
        act_el.setToolTip(INTERPOLATION_TOOLTIPS[InterpolationType.ELASTIC])
        menu.addSeparator()

        menu.addAction(make_action_icon("up"), "Stagger", self._stagger_selected_kfs)
        menu.addAction(make_layer_fx_icon("tab_motion", 16), "Hold...", lambda: self._apply_hold_frames(clicked_row, cur_f))

        cur_interval = 1
        if clicked_row is not None:
            trks = self._row_tracks(clicked_row)
            if trks:
                cur_interval = max(1, int(getattr(trks[0], "interval", 1)))
        interval_menu = menu.addMenu("Interval")
        for iv in (1, 2, 3, 4, 5, 6):
            act_iv = QAction(str(iv), interval_menu, checkable=True)
            act_iv.setChecked(cur_interval == iv)
            act_iv.triggered.connect(lambda _c=False, v=iv: self._set_row_interval(clicked_row, v))
            interval_menu.addAction(act_iv)
        interval_menu.addAction("Custom...", lambda: self._prompt_custom_interval(clicked_row, cur_interval))

        label_menu = menu.addMenu("Label")
        for lname, lhex in [
            ("None", ""),
            ("Red", "#EF4444"),
            ("Orange", "#F97316"),
            ("Yellow", "#EAB308"),
            ("Green", "#22C55E"),
            ("Blue", "#3B82F6"),
            ("Purple", "#A855F7"),
        ]:
            label_menu.addAction(lname, lambda _c=False, c=lhex: self._set_kf_label(clicked_row, cur_f, c))

        menu.addSeparator()
        menu.addAction("Select Keys To Right", lambda: self._select_keys_to_right(clicked_row, cur_f))
        menu.exec(event.globalPos())

    def _add_kf_at_frame(self, row: TimelineRow | None, frame: int) -> None:
        from src.core.interpolation.evaluator import evaluate_track
        from src.core.model.keyframes import KeyframeTrack
        tracks = self._row_tracks(row) if row is not None else []
        if not tracks:
            layer = self._state.get_selected_layer()
            if layer is not None:
                if row is not None and row.row_kind == "bone" and isinstance(layer, BoneLayer) and row.bone_id:
                    bone = layer.get_bone(row.bone_id)
                    if bone is not None:
                        key = f"{row.bone_id}:angle"
                        layer.bone_tracks[key] = KeyframeTrack(key, bone.angle)
                        tracks = [layer.bone_tracks[key]]
                elif row is None or row.row_kind == "transform":
                    if "x" not in layer.tracks:
                        layer.tracks["x"] = KeyframeTrack("x", 0.0)
                    tracks = list(layer.tracks.values())
        changed = False
        for tr in tracks:
            val = evaluate_track(tr, float(frame))
            tr.set_keyframe(frame, val, InterpolationType.SMOOTH)
            changed = True
        if changed:
            self._state.scene_dirty.emit()
            self.update()

    def _cut_kf_action(self, row: TimelineRow | None, frame: int) -> None:
        self._copy_kf_action(row, frame)
        self._delete_kf_action(row, frame)

    def _collect_target_kfs_for_action(self, row: TimelineRow | None, frame: int) -> tuple[list, list[tuple[TimelineRow, int]]]:
        """Collect target keyframes across all selected rows/frames if multi-selected, else *row* at *frame*."""
        kfs: list = []
        pairs: list[tuple[TimelineRow, int]] = []
        seen_kf: set[int] = set()
        if self._selected_kfs:
            rows_by_uid = {self._row_uid(r): r for r in self._collect_rows()}
            for r_uid, kf_f in sorted(self._selected_kfs):
                r_obj = rows_by_uid.get(r_uid)
                if r_obj is None:
                    continue
                pairs.append((r_obj, kf_f))
                for tr in self._row_tracks(r_obj):
                    for kf in tr.keyframes:
                        if kf.frame == kf_f and id(kf) not in seen_kf:
                            seen_kf.add(id(kf))
                            kfs.append(kf)
        if not kfs and row is not None:
            pairs = [(row, frame)]
            for tr in self._row_tracks(row):
                for kf in tr.keyframes:
                    if kf.frame == frame and id(kf) not in seen_kf:
                        seen_kf.add(id(kf))
                        kfs.append(kf)
        return kfs, pairs

    def _open_keyframe_inspector(
        self,
        row: TimelineRow | None,
        frame: int,
        preset_mode: InterpolationType | None = None,
    ) -> None:
        if row is None and not self._selected_kfs:
            return
        from src.ui.components.keyframe_dialog import KeyframeInspectorDialog
        kfs, pairs = self._collect_target_kfs_for_action(row, frame)
        if not kfs:
            return
        if preset_mode is not None:
            for kf in kfs:
                kf.interpolation = preset_mode
            self._state.scene_dirty.emit()
            self.update()
        cur_lbl_col = self._kf_labels.get((self._row_uid(row), frame), "") if row is not None else ""
        def _on_lbl(c_hex: str) -> None:
            for r_obj, kf_f in pairs:
                self._set_kf_label(r_obj, kf_f, c_hex)
        dlg = KeyframeInspectorDialog(
            frame,
            kfs,
            on_changed=lambda: (self._state.scene_dirty.emit(), self.update()),
            parent=self,
            current_label_color=cur_lbl_col,
            on_label_changed=_on_lbl,
        )
        dlg.exec()

    def _apply_row_or_panel_easing(self, row: TimelineRow | None, frame: int, mode: InterpolationType, parent_panel) -> None:
        kfs, _pairs = self._collect_target_kfs_for_action(row, frame)
        if kfs:
            for kf in kfs:
                kf.interpolation = mode
            self._state.scene_dirty.emit()
            self.update()
            return
        if parent_panel is not None:
            parent_panel.apply_easing_mode(mode)

    def _apply_noisy_to_row(self, row: TimelineRow | None, frame: int) -> None:
        import random
        from PySide6.QtWidgets import QInputDialog
        amp, ok = QInputDialog.getDouble(self, "Noisy Keyframe", "Noise amplitude:", 2.0, 0.1, 100.0, 1)
        if not ok:
            return
        kfs, pairs = self._collect_target_kfs_for_action(row, frame)
        changed = False
        if self._selected_kfs and len(pairs) > 1:
            for kf in kfs:
                if isinstance(kf.value, (int, float)):
                    kf.value = float(kf.value) + random.uniform(-amp, amp)
                    changed = True
        else:
            tracks = self._row_tracks(row) if row is not None else []
            for tr in tracks:
                for kf in tr.keyframes:
                    if kf.frame >= frame and isinstance(kf.value, (int, float)):
                        kf.value = float(kf.value) + random.uniform(-amp, amp)
                        changed = True
        if changed:
            self._state.scene_dirty.emit()
            self.update()

    def _configure_cycle_mode(self, row: TimelineRow | None) -> None:
        from PySide6.QtWidgets import QInputDialog
        modes = ["none", "cycle", "pingpong", "additive"]
        choice, ok = QInputDialog.getItem(self, "Cycle", "Loop mode:", modes, 1, False)
        if not ok:
            return
        tracks = self._row_tracks(row) if row is not None else []
        for tr in tracks:
            tr.loop_mode = choice
        self._state.scene_dirty.emit()
        self.update()

    def _stagger_selected_kfs(self) -> None:
        if not self._selected_kfs:
            return
        row_map = {self._row_uid(r): r for r in self._collect_rows()}
        by_row: dict[str, list[int]] = {}
        for uid, kf_f in self._selected_kfs:
            by_row.setdefault(uid, []).append(kf_f)
        new_sel: set[tuple[str, int]] = set()
        changed = False
        for idx, (uid, frames) in enumerate(by_row.items()):
            r = row_map.get(uid)
            if r is None:
                continue
            shift = idx * 2
            for f in sorted(frames, reverse=True):
                if shift and self._move_row_keyframe(r, f, f + shift):
                    changed = True
                new_sel.add((uid, f + shift))
        self._selected_kfs = new_sel
        if changed:
            self._state.scene_dirty.emit()
            self.update()

    def _apply_hold_frames(self, row: TimelineRow | None, frame: int) -> None:
        from PySide6.QtWidgets import QInputDialog
        hold_len, ok = QInputDialog.getInt(self, "Hold Keyframe", "Hold duration (frames):", 6, 1, 240, 1)
        if not ok or row is None:
            return
        changed = False
        for tr in self._row_tracks(row):
            src = next((k for k in tr.keyframes if k.frame == frame), None)
            if src is not None:
                src.interpolation = InterpolationType.STEP
                tr.set_keyframe(frame + hold_len, src.value, InterpolationType.SMOOTH)
                changed = True
        if changed:
            self._state.scene_dirty.emit()
            self.update()

    def _set_row_interval(self, row: TimelineRow | None, interval: int) -> None:
        tracks = self._row_tracks(row) if row is not None else []
        if not tracks:
            layer = self._state.get_selected_layer()
            if layer is not None:
                tracks = list(layer.tracks.values())
        for tr in tracks:
            tr.interval = max(1, int(interval))
        self._state.scene_dirty.emit()
        self.update()

    def _prompt_custom_interval(self, row: TimelineRow | None, current: int) -> None:
        from PySide6.QtWidgets import QInputDialog
        val, ok = QInputDialog.getInt(self, "Keyframe Interval", "Interval (frames):", current, 1, 24, 1)
        if ok:
            self._set_row_interval(row, val)

    def _set_kf_label(self, row: TimelineRow | None, frame: int, color_hex: str) -> None:
        targets = list(self._selected_kfs) if self._selected_kfs else ([(self._row_uid(row), frame)] if row is not None else [])
        for key in targets:
            if color_hex:
                self._kf_labels[key] = color_hex
            else:
                self._kf_labels.pop(key, None)
        self.update()

    def _select_keys_to_right(self, row: TimelineRow | None, frame: int) -> None:
        fresh = self._collect_rows()
        if row is not None:
            target_uid = self._row_uid(row)
            rows = [r for r in fresh if self._row_uid(r) == target_uid]
        else:
            rows = fresh
        for r in rows:
            uid = self._row_uid(r)
            for kf_f in r.frames:
                if kf_f >= frame:
                    self._selected_kfs.add((uid, kf_f))
        self.kfSelectionChanged.emit()
        self.update()

    def _copy_kf_action(self, row: TimelineRow | None = None, frame: int | None = None) -> int:
        import copy as _copy
        src_f = frame if frame is not None else self._state.current_frame
        if row is not None:
            tracks = self._row_tracks(row)
            copied: dict[str, list[tuple[int, object]]] = {}
            for tr in tracks:
                matches = [kf for kf in tr.keyframes if kf.frame == src_f]
                if matches:
                    copied[tr.property_name] = [(0, _copy.deepcopy(kf)) for kf in matches]
            self._state._copied_kf_anchor = src_f
            self._state._copied_keyframes = copied
            n = len(copied)
        else:
            n = self._state.copy_keyframes_at_frame(src_f)
        msg = f"Copied {n} track(s) at frame {src_f}" if n else "No keyframes at this frame"
        QToolTip.showText(QCursor.pos(), msg, self, self.rect(), 1800)
        return n

    def _copy_row_range_action(self, row: TimelineRow) -> int:
        import copy as _copy
        tracks = self._row_tracks(row)
        if not row.frames:
            return 0
        anchor = min(row.frames)
        copied: dict[str, list[tuple[int, object]]] = {}
        for tr in tracks:
            if tr.keyframes:
                copied[tr.property_name] = [(kf.frame - anchor, _copy.deepcopy(kf)) for kf in tr.keyframes]
        self._state._copied_kf_anchor = anchor
        self._state._copied_keyframes = copied
        QToolTip.showText(QCursor.pos(), f"Copied range ({min(row.frames)}-{max(row.frames)}) across {len(copied)} track(s)", self, self.rect(), 1800)
        return len(copied)

    def _paste_kf_action(self, row: TimelineRow | None = None, frame: int | None = None) -> int:
        import copy as _copy
        dest_f = frame if frame is not None else self._state.current_frame
        if row is not None and self._state._copied_keyframes:
            tmap = {tr.property_name: tr for tr in self._row_tracks(row)}
            n = 0
            for tname, entries in self._state._copied_keyframes.items():
                tr = tmap.get(tname)
                if tr is None:
                    continue
                for offset, src_kf in entries:
                    tf = dest_f + offset
                    new_kf = _copy.deepcopy(src_kf)
                    new_kf.frame = tf
                    tr.keyframes = [k for k in tr.keyframes if k.frame != tf]
                    tr.keyframes.append(new_kf)
                    tr.keyframes.sort(key=lambda k: k.frame)
                    n += 1
            if n:
                self._state.scene_dirty.emit()
        else:
            n = self._state.paste_keyframes(dest_f)
        self.update()
        msg = f"Pasted {n} keyframe(s) to frame {dest_f}" if n else "Nothing to paste (copy first)"
        QToolTip.showText(QCursor.pos(), msg, self, self.rect(), 1800)
        return n

    def _delete_kf_action(self, row: TimelineRow | None = None, frame: int | None = None) -> int:
        f = frame if frame is not None else self._state.current_frame
        if row is not None:
            n = 0
            for tr in self._row_tracks(row):
                before = len(tr.keyframes)
                tr.keyframes = [k for k in tr.keyframes if k.frame != f]
                n += before - len(tr.keyframes)
            if n:
                self._state.scene_dirty.emit()
        else:
            n = self._state.delete_keyframes_at_frame(f)
        self.update()
        msg = f"Deleted {n} keyframe(s)" if n else "No keyframes at this frame"
        QToolTip.showText(QCursor.pos(), msg, self, self.rect(), 1800)
        return n

    def _draw_bg_audio_waveform_overlay(
        self,
        painter: QPainter,
        w: int,
        h: int,
        f_lo: int,
        f_hi: int,
        total: int,
        light: bool,
    ) -> None:
        """Draw Moho Pro style translucent audio waveform across the Dope Sheet background."""
        sources: list[tuple[int, list[float]]] = []
        for tr in getattr(self._state.doc, "audio_tracks", []):
            peaks = getattr(tr, "waveform_peaks", None) or []
            if peaks:
                sources.append((max(0, int(getattr(tr, "start_frame", 0))), peaks))
        if not sources:
            cache = getattr(self, "_bg_audio_peaks_cache", None)
            if cache is None:
                cache = {}
                self._bg_audio_peaks_cache = cache
            def _walk_audio(items) -> None:
                for lyr in items:
                    ap = str(getattr(lyr, "audio_path", "") or "")
                    if ap and getattr(lyr, "visible", True):
                        if ap not in cache:
                            try:
                                from src.engine.audio import extract_wav_peaks
                                cache[ap] = extract_wav_peaks(ap, fps=max(1, self._state.doc.fps))
                            except Exception:
                                cache[ap] = []
                        if cache[ap]:
                            sources.append((max(0, int(getattr(lyr, "start_frame", 0))), cache[ap]))
                    if getattr(lyr, "children", None):
                        _walk_audio(lyr.children)
            _walk_audio(self._state.doc.layers)
        if not sources:
            return
        body_h = max(24.0, float(h - self.RULER_H))
        cy = self.RULER_H + body_h * 0.5
        max_amp_h = body_h * 0.42
        bar_w = max(2.0, self._frame_w * 0.82)
        bar_col = QColor(100, 116, 139, 38) if light else QColor(200, 206, 214, 42)
        line_col = QColor(100, 116, 139, 45) if light else QColor(200, 206, 214, 34)
        painter.save()
        painter.setClipRect(self.LABEL_W, self.RULER_H, max(1, w - self.LABEL_W), max(1, h - self.RULER_H))
        painter.setPen(QPen(line_col, 1.0))
        painter.drawLine(self.LABEL_W, int(cy), w, int(cy))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(bar_col))
        for sf, peaks in sources:
            off_lo = max(0, f_lo - sf)
            off_hi = min(len(peaks), f_hi - sf, total - sf)
            for f_off in range(off_lo, off_hi):
                amp = float(peaks[f_off])
                if amp <= 0.005:
                    continue
                ax = self._frame_to_x(sf + f_off)
                bh = max(2.0, amp * max_amp_h)
                painter.drawRect(QRectF(ax - bar_w * 0.5, cy - bh, bar_w, bh * 2.0))
        painter.restore()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        try:
            self._paint_event_impl(_event, painter)
        finally:
            if painter.isActive():
                painter.end()

    def _paint_event_impl(self, _event, painter: QPainter) -> None:
        self._cycle_target_handles.clear()
        self._clip_trim_handles = []
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        total = max(1, self._state.doc.total_frames)
        rows = self._collect_rows()

        from src.ui.theme import is_light_mode
        light = is_light_mode()
        is_smart = bool(getattr(self._state, "editing_smart_action_id", None)) or bool(getattr(self._state, "editing_action_name", None))
        bg_main = "#E0F2FE" if (is_smart and light) else ("#112536" if is_smart else ("#F3F4F6" if light else "#14171D"))
        bg_lbl = "#BAE6FD" if (is_smart and light) else ("#163147" if is_smart else ("#E5E7EB" if light else "#191D26"))
        bg_ruler = "#7DD3FC" if (is_smart and light) else ("#1A3E57" if is_smart else ("#CBD5E1" if light else "#1C2029"))
        painter.fillRect(0, 0, w, h, QColor(bg_main))
        painter.fillRect(0, 0, self.LABEL_W, h, QColor(bg_lbl))
        painter.fillRect(self.LABEL_W, 0, w - self.LABEL_W, self.RULER_H, QColor(bg_ruler))
        # Subtle hairline dividers separating label column & ruler
        sep_col = "#CBD5E1" if light else "#282E3A"
        painter.setPen(QPen(QColor(sep_col), 1.0))
        painter.drawLine(self.LABEL_W, 0, self.LABEL_W, h)
        painter.drawLine(0, self.RULER_H, w, self.RULER_H)
        if is_smart:
            act_lbl = getattr(self._state, "editing_action_name", None) or "Smart Bone Action"
            painter.save()
            painter.setPen(QColor("#7DD3FC" if not light else "#0369A1"))
            af = painter.font()
            af.setBold(True)
            af.setPointSize(8)
            painter.setFont(af)
            painter.drawText(6, 0, self.LABEL_W - 10, self.RULER_H, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, f"Action: {act_lbl}")
            painter.restore()
        else:
            fps_now = max(1, int(getattr(self._state.doc, "fps", 24) or 24))
            cur_f = int(self._state.current_frame)
            cur_sec = cur_f / float(fps_now)
            if cur_sec >= 60.0:
                cm = int(cur_sec // 60)
                cs = cur_sec - cm * 60.0
                cur_t_str = f"{cm}m{cs:04.1f}s"
            else:
                cur_t_str = f"{cur_sec:.1f}s"
            painter.save()
            painter.setPen(QColor("#5EEAD4" if not light else "#0F766E"))
            tf_font = painter.font()
            tf_font.setBold(True)
            tf_font.setPointSize(8)
            painter.setFont(tf_font)
            painter.drawText(
                6, 0, self.LABEL_W - 10, self.RULER_H,
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                f"⏱ {cur_t_str}  (F{cur_f})",
            )
            painter.restore()
        # Sleek green start-frame play range edge marker at frame 1
        sx0 = self.LABEL_W + self._frame_w
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor("#10B981")))
        painter.drawRect(QRectF(sx0 - 1.0, 2.0, 3.0, self.RULER_H - 4.0))

        fps = max(1, int(getattr(self._state.doc, "fps", 24) or 24))
        fw = self._eff_frame_w()
        unit_mode = getattr(self, "_ruler_time_mode", "both")
        if unit_mode == "time":
            # Choose clean second / half-second / minute-friendly frame steps
            if fw >= 22:
                label_step = max(1, fps // 4)
            elif fw >= 6:
                label_step = max(1, fps // 2)
            elif fw >= 2.2:
                label_step = fps
            elif fw >= 0.8:
                label_step = fps * 2
            elif fw >= 0.35:
                label_step = fps * 5
            else:
                label_step = fps * 10
        else:
            label_step = 1 if fw >= 22 else (6 if fw >= 8 else (12 if fw >= 4 else (24 if fw >= 1.5 else max(24, int(round(60.0 / max(0.05, fw)))))))

        def _fmt_time(f_idx: int) -> str:
            sec = f_idx / float(fps)
            if sec >= 60.0:
                mins = int(sec // 60)
                rem = sec - mins * 60.0
                if abs(rem - round(rem)) < 0.01:
                    r_int = int(round(rem))
                    return f"{mins}m" if r_int == 0 else f"{mins}m{r_int:02d}s"
                return f"{mins}m{rem:04.1f}s"
            if abs(sec - round(sec)) < 0.01:
                return f"{int(round(sec))}s"
            if abs(sec * 2.0 - round(sec * 2.0)) < 0.02:
                return f"{sec:.1f}s"
            return f"{sec:.2f}s"

        cur_f_badge = int(self._state.current_frame)
        cur_badge_txt = f"{cur_f_badge}"
        px_badge = self._frame_to_x(cur_f_badge)
        badge_w = max(24.0, len(cur_badge_txt) * 7.5 + 10.0)
        badge_left = max(self.LABEL_W + 1.0, px_badge - badge_w * 0.5)
        badge_right = badge_left + badge_w

        ev_r = _event.rect()
        f_lo = max(0, int((ev_r.left() - self.LABEL_W) // max(0.01, fw)) - 1)
        f_hi = min(total, int((ev_r.right() - self.LABEL_W) // max(0.01, fw)) + 2)
        for f in range(f_lo, f_hi):
            x_edge = self.LABEL_W + f * fw
            x = self._frame_to_x(f)
            is_major = (f % label_step == 0)
            is_whole_sec = (f % fps == 0)
            if fw >= 5 or is_major:
                grid_col = ("#CBD5E1" if is_major else "#E2E8F0") if light else ("#262D3B" if is_major else "#1B202A")
                tick_col = ("#334155" if is_major else "#94A3B8") if light else ("#64748B" if is_major else "#333B4B")
                painter.setPen(QPen(QColor(grid_col), 1.0))
                painter.drawLine(int(x_edge), self.RULER_H, int(x_edge), h)

                painter.setPen(QPen(QColor(tick_col), 1.0))
                tick_top = self.RULER_H - (9 if is_major else 4)
                painter.drawLine(int(x_edge), tick_top, int(x_edge), self.RULER_H)
            if is_major:
                if unit_mode == "time":
                    lbl_txt = _fmt_time(f)
                    lbl_w = max(44.0, fw * min(label_step, 6))
                elif unit_mode == "both" and is_whole_sec and f > 0:
                    lbl_txt = f"{f} ({_fmt_time(f)})"
                    lbl_w = max(62.0, fw * min(label_step, 6))
                else:
                    lbl_txt = str(f)
                    lbl_w = fw if label_step == 1 else max(28.0, fw * min(label_step, 4))
                lbl_rect = QRectF(x - lbl_w * 0.5, 1.0, lbl_w, self.RULER_H - 6.0)
                if lbl_rect.right() >= badge_left - 2.0 and lbl_rect.left() <= badge_right + 2.0:
                    continue
                if unit_mode == "both" and is_whole_sec and f > 0:
                    painter.setPen(QColor("#5EEAD4" if not light else "#0F766E"))
                else:
                    painter.setPen(QColor("#334155" if light else "#94A3B8"))
                painter.drawText(lbl_rect, Qt.AlignmentFlag.AlignCenter, lbl_txt)

        beat_frames = getattr(self._state.doc, "beat_frames", None) or []
        if beat_frames:
            painter.save()
            for bf in beat_frames:
                bx = self._frame_to_x(bf)
                if bx < self.LABEL_W or bx > w:
                    continue
                painter.setPen(QPen(QColor(250, 204, 21, 36), 1.0))
                painter.drawLine(int(bx), self.RULER_H, int(bx), h)
                painter.setPen(QPen(QColor("#F59E0B"), 1.0))
                painter.setBrush(QBrush(QColor("#FACC15")))
                painter.drawPolygon(QPolygonF([
                    QPointF(bx, self.RULER_H - 9.0),
                    QPointF(bx + 3.5, self.RULER_H - 5.5),
                    QPointF(bx, self.RULER_H - 2.0),
                    QPointF(bx - 3.5, self.RULER_H - 5.5),
                ]))
            painter.restore()

        for mf, mlabel in self._state.doc.markers.items():
            mx = self._frame_to_x(mf)
            painter.setPen(QPen(QColor("#00E676"), 1.5))
            painter.drawLine(int(mx), 0, int(mx), h)
            painter.setBrush(QBrush(QColor("#00E676")))
            painter.drawPolygon(QPolygonF([QPointF(mx, 2), QPointF(mx + 8, 6), QPointF(mx, 11)]))
            painter.setPen(QPen(QColor("#B9F6CA"), 1.0))
            painter.drawText(int(mx) + 10, 12, mlabel)

        for idx, row in enumerate(rows):
            y_top = self.RULER_H + idx * self.ROW_H
            is_sel_row = (
                self._row_uid(row) == getattr(self, "_active_row_uid", None)
                or (row.bone_id is not None and row.bone_id == self._state.selected_bone_id)
            )
            if light:
                bg = QColor("#DBEAFE" if is_sel_row else ("#FFFFFF" if idx % 2 == 0 else "#F8FAFC"))
            else:
                bg = QColor("#1E2E4A" if is_sel_row else ("#161A22" if idx % 2 == 0 else "#14171D"))
            painter.fillRect(self.LABEL_W, y_top, w - self.LABEL_W, self.ROW_H, bg)

        self._draw_bg_audio_waveform_overlay(painter, w, h, f_lo, f_hi, total, light)

        for idx, row in enumerate(rows):
            y_top = self.RULER_H + idx * self.ROW_H
            y_mid = y_top + self.ROW_H * 0.5
            is_sel_row = (
                self._row_uid(row) == getattr(self, "_active_row_uid", None)
                or (row.bone_id is not None and row.bone_id == self._state.selected_bone_id)
            )
            if light:
                div_col = "#E2E8F0"
                txt_col = "#1E293B"
            else:
                div_col = "#222733"
                txt_col = "#E2E8F0"
            if self._sequencer_mode and row.layer is not None:
                bar_x = self.LABEL_W + max(0, getattr(row.layer, "start_frame", 0)) * self._frame_w
                bar_w = max(24.0, (total - max(0, getattr(row.layer, "start_frame", 0))) * self._frame_w)
                painter.fillRect(QRectF(bar_x, y_top + 2, bar_w, self.ROW_H - 4), QColor("#2563EB" if not is_sel_row else "#3B82F6"))
                painter.setPen(QColor("#F8FAFC"))
                painter.drawText(QRectF(bar_x + 6, y_top + 2, bar_w - 8, self.ROW_H - 4), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, row.label.strip())
            if is_sel_row:
                painter.fillRect(0, y_top, self.LABEL_W, self.ROW_H, QColor("#BFDBFE" if light else "#1E2E4A"))
                painter.fillRect(0, y_top, 3, self.ROW_H, QColor("#2563EB" if light else "#3B82F6"))

            painter.setPen(QPen(QColor(div_col), 1.0))
            painter.drawLine(0, y_top + self.ROW_H, w, y_top + self.ROW_H)

            self._draw_row_icon(painter, row.row_kind, 5.0, y_mid, is_sel_row, row.is_audio)
            has_exp_btn = row.row_kind == "transform" or (row.row_kind == "layer_fx" and row.layer is not None)
            has_clr_btn = (not row.is_audio) and bool(row.frames)
            right_pad = 44.0 if has_exp_btn else (26.0 if has_clr_btn else 8.0)
            lbl_rect = QRectF(24.0, y_top, max(12.0, self.LABEL_W - 24.0 - right_pad), self.ROW_H)
            elided_lbl = painter.fontMetrics().elidedText(row.label, Qt.TextElideMode.ElideRight, int(lbl_rect.width()))
            painter.save()
            painter.setClipRect(lbl_rect)
            painter.setPen(QPen(QColor(txt_col), 1.0))
            painter.drawText(lbl_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, elided_lbl)
            painter.restore()
            if row.row_kind == "transform" or (row.row_kind == "layer_fx" and row.layer is not None):
                is_row_exp = self._bones_expanded if row.row_kind == "transform" else (row.layer.id in self._fx_expanded_layers)
                painter.setPen(QPen(QColor("#9DA5B4"), 1.2))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                cx_exp, cy_exp = self.LABEL_W - 32.0, y_mid
                painter.drawEllipse(QPointF(cx_exp, cy_exp), 6.0, 6.0)
                if is_row_exp:
                    painter.drawLine(QPointF(cx_exp - 2.5, cy_exp - 1), QPointF(cx_exp, cy_exp + 2))
                    painter.drawLine(QPointF(cx_exp, cy_exp + 2), QPointF(cx_exp + 2.5, cy_exp - 1))
                else:
                    painter.drawLine(QPointF(cx_exp - 1, cy_exp - 2.5), QPointF(cx_exp + 2, cy_exp))
                    painter.drawLine(QPointF(cx_exp + 2, cy_exp), QPointF(cx_exp - 1, cy_exp + 2.5))
            if not row.is_audio and row.frames:
                cx_clr, cy_clr = self.LABEL_W - 14.0, y_mid
                painter.setPen(QPen(QColor("#9DA5B4"), 1.1))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(QPointF(cx_clr, cy_clr), 6.0, 6.0)
                painter.drawLine(QPointF(cx_clr - 2.4, cy_clr - 2.4), QPointF(cx_clr + 2.4, cy_clr + 2.4))
                painter.drawLine(QPointF(cx_clr - 2.4, cy_clr + 2.4), QPointF(cx_clr + 2.4, cy_clr - 2.4))

            if not is_smart and row.row_kind in ("bone_angle", "bone_pos", "sel_bone_angle", "sel_bone_pos") and row.layer is not None:
                for clip in getattr(row.layer, "action_clips", []):
                    sf = int(clip.get("start", 0))
                    ef = int(clip.get("end", sf + 24))
                    title = str(clip.get("name", "Action"))
                    if ef < 0 or sf >= total:
                        continue
                    x0 = self._frame_to_x(max(0, sf))
                    x1 = self._frame_to_x(min(total - 1, max(sf + 1, ef)))
                    clip_rect = QRectF(x0, y_top + 2.0, max(14.0, x1 - x0), self.ROW_H - 4.0)
                    is_clip_sel = getattr(self, "_selected_action_clip", None) == (row.layer, clip)
                    painter.save()
                    painter.setBrush(QBrush(QColor(56, 189, 248, 65) if is_clip_sel else QColor(45, 212, 191, 36)))
                    painter.setPen(QPen(QColor("#38BDF8") if is_clip_sel else QColor("#2DD4BF"), 1.8 if is_clip_sel else 1.0))
                    painter.drawRect(clip_rect)
                    # Start arrow (red/cyan) + End triangle
                    painter.setBrush(QBrush(QColor("#EF4444")))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.drawPolygon(QPolygonF([QPointF(x0 + 1, y_mid - 3), QPointF(x0 + 6, y_mid), QPointF(x0 + 1, y_mid + 3)]))
                    painter.setBrush(QBrush(QColor("#2DD4BF")))
                    painter.drawPolygon(QPolygonF([QPointF(x1 - 6, y_mid - 3), QPointF(x1 - 1, y_mid), QPointF(x1 - 6, y_mid + 3)]))
                    painter.setClipRect(clip_rect.adjusted(8, 0, -8, 0))
                    f_it = painter.font()
                    f_it.setItalic(True)
                    painter.setFont(f_it)
                    painter.setPen(QColor("#5EEAD4"))
                    painter.drawText(clip_rect.adjusted(9, 0, -8, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, title)
                    painter.restore()

            if row.row_kind == "srt":
                doc = self._state.doc
                if doc.subtitles:
                    id_to_name: dict[str, str] = {}
                    def _map_names(items) -> None:
                        for it in items:
                            id_to_name[it.id] = it.name
                            if getattr(it, "children", None):
                                _map_names(it.children)
                    _map_names(doc.layers)
                else:
                    id_to_name = {}
                for c_idx, (sf, ef, txt) in enumerate(doc.subtitles):
                    if ef < 0 or sf >= total:
                        continue
                    x0 = self._frame_to_x(max(0, sf))
                    x1 = self._frame_to_x(min(total - 1, max(sf + 1, ef)))
                    if x1 < self.LABEL_W or x0 > w:
                        continue
                    clip_rect = QRectF(x0, y_top + 2.0, max(8.0, x1 - x0), self.ROW_H - 4.0)
                    painter.setBrush(QBrush(QColor(56, 189, 248, 70)))
                    painter.setPen(QPen(QColor("#38BDF8"), 1.2))
                    painter.drawRoundedRect(clip_rect, 3.0, 3.0)
                    spk_id = doc.subtitle_speakers.get(c_idx, "")
                    spk_name = id_to_name.get(spk_id) if spk_id else None
                    label = f"[{spk_name}] {txt}" if spk_name else txt
                    painter.save()
                    painter.setClipRect(clip_rect.adjusted(3, 0, -3, 0))
                    painter.setPen(QColor("#E6EDF3"))
                    painter.drawText(clip_rect.adjusted(4, 0, -4, 0), Qt.AlignmentFlag.AlignVCenter, label)
                    painter.restore()
                continue

            if row.is_audio and row.row_kind.startswith("audio:"):
                ti = int(row.row_kind.split(":", 1)[1])
                if 0 <= ti < len(self._state.doc.audio_tracks):
                    track = self._state.doc.audio_tracks[ti]
                    peaks = track.waveform_peaks
                    sf = max(0, track.start_frame)
                    ef = sf + max(1, len(peaks))
                    x0 = self._frame_to_x(sf)
                    x1 = self._frame_to_x(min(total - 1, ef))
                    clip_rect = QRectF(x0, y_top + 2.0, max(8.0, x1 - x0), self.ROW_H - 4.0)
                    painter.setBrush(QBrush(QColor(76, 175, 80, 50)))
                    painter.setPen(QPen(QColor("#4CAF50"), 1.1))
                    painter.drawRoundedRect(clip_rect, 3.0, 3.0)
                    painter.setPen(QPen(QColor("#66BB6A"), 1.5))
                    off_lo = max(0, f_lo - sf)
                    off_hi = min(len(peaks), f_hi - sf, total - sf)
                    for f_off in range(off_lo, off_hi):
                        f_idx = sf + f_off
                        ax = self._frame_to_x(f_idx)
                        bar = peaks[f_off] * (self.ROW_H * 0.40)
                        painter.drawLine(int(ax), int(y_mid - bar), int(ax), int(y_mid + bar))
                    dur_sec = len(peaks) / max(1.0, float(self._state.doc.fps))
                    painter.setPen(QColor("#A5D6A7"))
                    painter.drawText(clip_rect.adjusted(4, 0, -4, 0), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop, f"{dur_sec:.1f}s")
                continue

            row_tracks = self._row_tracks(row)
            kf_lookup: dict[int, object] = {}
            for tr in row_tracks:
                for kf in tr.keyframes:
                    prev = kf_lookup.get(kf.frame)
                    if prev is None or getattr(kf, "interpolation", None) == InterpolationType.CYCLE:
                        kf_lookup[kf.frame] = kf

            vis_frames = sorted(f for f in row.frames if 0 <= f < total)
            if len(vis_frames) >= 2:
                cur_f_now = int(self._state.current_frame)
                for f0, f1 in zip(vis_frames, vis_frames[1:]):
                    sx0 = self._frame_to_x(f0)
                    sx1 = self._frame_to_x(f1)
                    if sx1 < ev_r.left() or sx0 > ev_r.right():
                        continue
                    span_rect = QRectF(sx0, y_top + 2.5, max(4.0, sx1 - sx0), self.ROW_H - 5.0)
                    row_uid_now = self._row_uid(row)
                    is_sel_span = (row_uid_now, f0) in self._selected_kfs and (row_uid_now, f1) in self._selected_kfs
                    is_active_span = (f0 <= cur_f_now <= f1)
                    if is_sel_span:
                        fill_c = QColor("#38BDF8")
                        fill_c.setAlpha(72)
                        border_c = QColor("#38BDF8")
                        pen_w = 2.0
                    else:
                        fill_c = QColor(row.color)
                        fill_c.setAlpha(46 if is_active_span else 26)
                        border_c = QColor(row.color)
                        border_c.setAlpha(210 if is_active_span else 155)
                        pen_w = 1.35 if is_active_span else 1.1
                    painter.setBrush(QBrush(fill_c))
                    painter.setPen(QPen(border_c, pen_w))
                    painter.drawRoundedRect(span_rect, 2.5, 2.5)
                    if span_rect.width() >= 10.0 and row.row_kind != "layer_order":
                        kf0 = kf_lookup.get(f0)
                        mode = row.modes.get(
                            f0,
                            getattr(kf0, "interpolation", InterpolationType.SMOOTH) if kf0 is not None else InterpolationType.SMOOTH,
                        )
                        if mode != InterpolationType.CYCLE:
                            pad_x = min(4.5, span_rect.width() * 0.14)
                            pad_y = 2.5
                            gx0 = span_rect.left() + pad_x
                            gx1 = span_rect.right() - pad_x
                            gy_top = span_rect.top() + pad_y
                            gy_bot = span_rect.bottom() - pad_y
                            gw = max(2.0, gx1 - gx0)
                            gh = max(2.0, gy_bot - gy_top)
                            painter.save()
                            painter.setClipRect(span_rect.adjusted(1.0, 1.0, -1.0, -1.0))
                            if gw >= 24.0:
                                ref_col = QColor(71, 85, 105, 42) if light else QColor(226, 232, 240, 34)
                                painter.setPen(QPen(ref_col, 0.9))
                                mid_gy = (gy_top + gy_bot) * 0.5
                                painter.drawLine(QPointF(gx0, mid_gy), QPointF(gx1, mid_gy))
                            curve_path = QPainterPath()
                            area_path = QPainterPath()
                            if mode == InterpolationType.STEP:
                                curve_path.moveTo(gx0, gy_bot)
                                curve_path.lineTo(gx1, gy_bot)
                                curve_path.lineTo(gx1, gy_top)
                                area_path.moveTo(gx0, gy_bot)
                                area_path.lineTo(gx1, gy_bot)
                                area_path.lineTo(gx1, gy_top)
                                area_path.lineTo(gx1, gy_bot)
                                area_path.closeSubpath()
                            else:
                                custom_pts = getattr(kf0, "custom_curve", None) if kf0 is not None else None
                                handles = getattr(kf0, "bezier_handles", (0.42, 0.0, 0.58, 1.0)) if kf0 is not None else (0.42, 0.0, 0.58, 1.0)
                                b_cnt = int(getattr(kf0, "bounce_count", 4)) if kf0 is not None else 4
                                b_scl = float(getattr(kf0, "bounce_scale", 0.50)) if kf0 is not None else 0.50
                                b_rev = bool(getattr(kf0, "backwards", False)) if kf0 is not None else False
                                b_stag = bool(getattr(kf0, "stagger", False)) if kf0 is not None else False
                                steps_n = max(10, min(40, int(gw / 3.0)))
                                area_path.moveTo(gx0, gy_bot)
                                for s_i in range(steps_n + 1):
                                    t = s_i / float(steps_n)
                                    val = (
                                        evaluate_custom_curve(custom_pts, t)
                                        if (custom_pts and len(custom_pts) >= 2)
                                        else apply_easing(t, mode, handles, bounce_count=b_cnt, bounce_scale=b_scl, backwards=b_rev)
                                    )
                                    if b_stag and mode != InterpolationType.STAGGER:
                                        val = apply_stagger_modifier(t, float(val))
                                    v_vis = max(0.0, min(1.0, (max(-0.22, min(1.22, float(val))) + 0.15) / 1.30))
                                    px_c = gx0 + t * gw
                                    py_c = gy_bot - v_vis * gh
                                    if s_i == 0:
                                        curve_path.moveTo(px_c, py_c)
                                    else:
                                        curve_path.lineTo(px_c, py_c)
                                    area_path.lineTo(px_c, py_c)
                                area_path.lineTo(gx1, gy_bot)
                                area_path.closeSubpath()
                            area_col = QColor("#5EEAD4" if is_active_span else row.color)
                            area_col.setAlpha(42 if is_active_span else 32)
                            painter.setPen(Qt.PenStyle.NoPen)
                            painter.setBrush(QBrush(area_col))
                            painter.drawPath(area_path)
                            line_col = QColor("#5EEAD4" if is_active_span else row.color)
                            if not is_active_span:
                                line_col = line_col.lighter(118)
                            painter.setBrush(Qt.BrushStyle.NoBrush)
                            painter.setPen(QPen(line_col, 1.45, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                            painter.drawPath(curve_path)
                            painter.restore()

            # Draw CapCut/AE-style Clip In/Out active range bar on Transform row
            if row.row_kind == "transform":
                sel_l = self._state.get_selected_layer()
                if sel_l is not None:
                    c_in = int(getattr(sel_l, "clip_start_frame", 0) or 0)
                    c_out = int(getattr(sel_l, "clip_end_frame", 0) or 0)
                    if c_in > 0 or c_out > 0:
                        ef_bar = c_out if c_out > 0 else (total - 1)
                        if ef_bar >= c_in:
                            bx0 = self._frame_to_x(c_in)
                            bx1 = self._frame_to_x(min(total - 1, ef_bar))
                            painter.save()
                            painter.setBrush(QColor(20, 184, 166, 48))
                            painter.setPen(QPen(QColor("#14B8A6"), 1.6))
                            painter.drawRoundedRect(QRectF(bx0, y_top + 2.0, max(4.0, bx1 - bx0), self.ROW_H - 4.0), 3.0, 3.0)
                            # Draggable In / Out trim handles on left & right edges
                            painter.setBrush(QColor("#5EEAD4"))
                            painter.setPen(QPen(QColor("#0F172A"), 1.0))
                            painter.drawRoundedRect(QRectF(bx0 - 2.5, y_top + 3.0, 5.0, self.ROW_H - 6.0), 2.0, 2.0)
                            painter.drawRoundedRect(QRectF(bx1 - 2.5, y_top + 3.0, 5.0, self.ROW_H - 6.0), 2.0, 2.0)
                            self._clip_trim_handles.append((sel_l, "in", bx0, y_top, self.ROW_H))
                            self._clip_trim_handles.append((sel_l, "out", bx1, y_top, self.ROW_H))
                            painter.restore()

            if row.row_kind == "layer_order" and row_tracks:
                lo_kfs = sorted(row_tracks[0].keyframes, key=lambda k: k.frame)
                sel_lid = self._state.selected_layer_id
                for kf_prev, kf_next in zip(lo_kfs, lo_kfs[1:]):
                    if kf_next.frame < 0 or kf_prev.frame >= total:
                        continue
                    old_ids = [s for s in str(kf_prev.value or "").split(",") if s]
                    new_ids = [s for s in str(kf_next.value or "").split(",") if s]
                    dir_sign = 0
                    if sel_lid and sel_lid in old_ids and sel_lid in new_ids:
                        oi, ni = old_ids.index(sel_lid), new_ids.index(sel_lid)
                        if ni != oi:
                            dir_sign = 1 if ni > oi else -1
                    if dir_sign == 0:
                        for cid in new_ids:
                            if cid in old_ids:
                                oi, ni = old_ids.index(cid), new_ids.index(cid)
                                if ni != oi:
                                    dir_sign = 1 if ni > oi else -1
                                    break
                    if dir_sign != 0:
                        px0 = self._frame_to_x(max(0, kf_prev.frame))
                        px1 = self._frame_to_x(min(total - 1, kf_next.frame))
                        if px1 - px0 >= 16.0:
                            mx = (px0 + px1) * 0.5
                            arr_col = QColor("#22C55E") if dir_sign > 0 else QColor("#F59E0B")
                            painter.save()
                            painter.setPen(QPen(arr_col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                            if dir_sign > 0:
                                # Up arrow ↑ (moved up / in front)
                                painter.drawLine(QPointF(mx, y_mid + 4.5), QPointF(mx, y_mid - 4.5))
                                painter.drawLine(QPointF(mx - 3.2, y_mid - 1.2), QPointF(mx, y_mid - 4.5))
                                painter.drawLine(QPointF(mx + 3.2, y_mid - 1.2), QPointF(mx, y_mid - 4.5))
                            else:
                                # Down arrow ↓ (moved down / behind)
                                painter.drawLine(QPointF(mx, y_mid - 4.5), QPointF(mx, y_mid + 4.5))
                                painter.drawLine(QPointF(mx - 3.2, y_mid + 1.2), QPointF(mx, y_mid + 4.5))
                                painter.drawLine(QPointF(mx + 3.2, y_mid + 1.2), QPointF(mx, y_mid + 4.5))
                            painter.restore()

            for kf_frame in row.frames:
                if kf_frame < 0 or kf_frame >= total:
                    continue
                kx = self._frame_to_x(kf_frame)
                r = 5.0
                kf_obj = kf_lookup.get(kf_frame)
                mode = row.modes.get(kf_frame, InterpolationType.LINEAR)

                # Draw Moho Hold Duration bar extending right from keyframe
                hold_d = int(getattr(kf_obj, "hold_duration", 0)) if kf_obj is not None else 0
                if hold_d > 0:
                    hx1 = self._frame_to_x(min(total - 1, kf_frame + hold_d))
                    if hx1 > kx + 2.0:
                        painter.setBrush(QBrush(QColor(120, 128, 142, 130)))
                        painter.setPen(QPen(QColor("#EF4444"), 1.2))
                        painter.drawRect(QRectF(kx, y_mid - 3.5, hx1 - kx, 7.0))

                # Draw Moho Pro Cycle teal-cyan loop-back bracket & downward arrow
                if mode == InterpolationType.CYCLE and kf_obj is not None:
                    raw_t = kf_obj.cycle_target if kf_obj.cycle_mode == "absolute" else (kf_frame - kf_obj.cycle_target)
                    target_f = max(0, min(kf_frame - 1, int(raw_t)))
                    tx = self._frame_to_x(target_f)
                    if kx > tx + 4.0:
                        painter.save()
                        painter.setPen(QPen(QColor("#5EEAD4"), 1.7))
                        ly = y_top + 4.5
                        painter.drawLine(QPointF(kx, y_mid), QPointF(kx, ly))
                        painter.drawLine(QPointF(kx, ly), QPointF(tx, ly))
                        painter.drawLine(QPointF(tx, ly), QPointF(tx, y_mid - 2.0))
                        # Draggable downward arrowhead at Cycle target frame
                        painter.setBrush(QBrush(QColor("#5EEAD4")))
                        painter.drawPolygon(QPolygonF([
                            QPointF(tx - 4.0, y_mid - 6.2),
                            QPointF(tx + 4.0, y_mid - 6.2),
                            QPointF(tx, y_mid - 0.8),
                        ]))
                        self._cycle_target_handles.append((row, kf_frame, tx, y_mid - 3.5))
                        painter.restore()

                is_curr = kf_frame == self._state.current_frame
                is_sel_kf = (self._row_uid(row), kf_frame) in self._selected_kfs
                if is_sel_kf:
                    painter.setPen(QPen(QColor("#38BDF8"), 2.0))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    sr_h = r + 3.2
                    painter.drawPolygon(QPolygonF([
                        QPointF(kx, y_mid - sr_h),
                        QPointF(kx + sr_h, y_mid),
                        QPointF(kx, y_mid + sr_h),
                        QPointF(kx - sr_h, y_mid),
                    ]))
                lbl_col = self._kf_labels.get((self._row_uid(row), kf_frame))
                painter.setBrush(QColor("#38BDF8" if is_sel_kf else (lbl_col or ("#FFFFFF" if is_curr else row.color))))
                painter.setPen(QPen(QColor("#F43F5E" if is_curr else "#0F172A"), 1.35))
                if mode == InterpolationType.CYCLE:
                    # Moho Pro style red-outlined left-pointing arrow ←
                    painter.save()
                    painter.setBrush(QColor(lbl_col or "#E2E8F0"))
                    painter.setPen(QPen(QColor("#EF4444"), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                    ar = r + 1.2
                    left_arrow = QPolygonF([
                        QPointF(kx - ar, y_mid),
                        QPointF(kx + 0.5, y_mid - ar * 0.85),
                        QPointF(kx + 0.5, y_mid - ar * 0.35),
                        QPointF(kx + ar * 0.9, y_mid - ar * 0.35),
                        QPointF(kx + ar * 0.9, y_mid + ar * 0.35),
                        QPointF(kx + 0.5, y_mid + ar * 0.35),
                        QPointF(kx + 0.5, y_mid + ar * 0.85),
                    ])
                    painter.drawPolygon(left_arrow)
                    painter.restore()
                elif mode == InterpolationType.SMOOTH:
                    painter.drawEllipse(QPointF(kx, y_mid), r, r)
                elif mode == InterpolationType.BEZIER:
                    hourglass = QPolygonF([
                        QPointF(kx - r, y_mid - r),
                        QPointF(kx + r, y_mid - r),
                        QPointF(kx + r * 0.35, y_mid),
                        QPointF(kx + r, y_mid + r),
                        QPointF(kx - r, y_mid + r),
                        QPointF(kx - r * 0.35, y_mid),
                    ])
                    painter.drawPolygon(hourglass)
                elif mode == InterpolationType.STEP:
                    painter.drawRect(QRectF(kx - r * 0.85, y_mid - r * 0.85, r * 1.7, r * 1.7))
                else:
                    diamond = QPolygonF([
                        QPointF(kx, y_mid - r),
                        QPointF(kx + r, y_mid),
                        QPointF(kx, y_mid + r),
                        QPointF(kx - r, y_mid),
                    ])
                    painter.drawPolygon(diamond)

        if self._marquee_start is not None and self._marquee_curr is not None:
            mrect = QRectF(self._marquee_start, self._marquee_curr).normalized()
            painter.setBrush(QBrush(QColor(59, 130, 246, 55)))
            painter.setPen(QPen(QColor("#3B82F6"), 1.3, Qt.PenStyle.DashLine))
            painter.drawRect(mrect)

        # Modern After Effects / Rive style coral playhead needle + crisp frame pill badge
        px = px_badge
        painter.setPen(QPen(QColor(15, 23, 42, 145), 3.4))
        painter.drawLine(QPointF(px, self.RULER_H), QPointF(px, h))
        painter.setPen(QPen(QColor("#F43F5E"), 1.6))
        painter.drawLine(QPointF(px, self.RULER_H), QPointF(px, h))
        head_rect = QRectF(badge_left, 2.0, badge_w, self.RULER_H - 9.0)
        painter.setPen(QPen(QColor("#FB7185"), 1.0))
        painter.setBrush(QBrush(QColor("#F43F5E")))
        painter.drawRect(head_rect)
        painter.drawPolygon(QPolygonF([
            QPointF(px - 4.5, head_rect.bottom()),
            QPointF(px + 4.5, head_rect.bottom()),
            QPointF(px, self.RULER_H + 1.0),
        ]))
        pf = painter.font()
        pf.setBold(True)
        pf.setPixelSize(10)
        painter.setFont(pf)
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(head_rect, Qt.AlignmentFlag.AlignCenter, cur_badge_txt)

    @staticmethod
    def _draw_row_icon(painter: QPainter, row_kind: str, x: float, y_mid: float, selected: bool, is_audio: bool) -> None:
        painter.save()
        if row_kind in ("bone", "bone_angle", "bone_pos", "bone_scale", "sel_bone_angle", "sel_bone_pos", "sel_bone_scale"):
            is_red = row_kind.startswith("sel_bone") or (row_kind == "bone" and selected)
            outline = QColor("#EF4444") if is_red else QColor("#CBD5E1")
            painter.setPen(QPen(outline, 1.2))
            painter.setBrush(Qt.BrushStyle.NoBrush if row_kind != "bone" else QBrush(QColor("#FEF3C7")))
            y_b = y_mid - 2.0 if row_kind != "bone" else y_mid
            painter.drawEllipse(QRectF(x + 1.0, y_b - 3.5, 3.5, 3.5))
            painter.drawEllipse(QRectF(x + 1.0, y_b, 3.5, 3.5))
            painter.drawEllipse(QRectF(x + 9.5, y_b - 3.5, 3.5, 3.5))
            painter.drawEllipse(QRectF(x + 9.5, y_b, 3.5, 3.5))
            painter.drawRect(QRectF(x + 2.8, y_b - 1.8, 8.4, 3.6))
            if row_kind.endswith("angle"):
                painter.drawArc(QRectF(x + 4.0, y_mid + 1.5, 6.0, 5.0), 30 * 16, 260 * 16)
            elif row_kind.endswith("pos"):
                painter.drawLine(QPointF(x + 2.0, y_mid + 4.5), QPointF(x + 12.0, y_mid + 4.5))
                painter.drawLine(QPointF(x + 3.5, y_mid + 3.0), QPointF(x + 2.0, y_mid + 4.5))
                painter.drawLine(QPointF(x + 10.5, y_mid + 3.0), QPointF(x + 12.0, y_mid + 4.5))
        elif row_kind == "camera":
            painter.setPen(QPen(QColor("#C084FC"), 1.2))
            painter.setBrush(QBrush(QColor(192, 132, 252, 60)))
            painter.drawRoundedRect(QRectF(x + 1.0, y_mid - 4.0, 8.5, 8.0), 1.5, 1.5)
            painter.drawPolygon(QPolygonF([
                QPointF(x + 9.5, y_mid - 1.5),
                QPointF(x + 13.5, y_mid - 4.0),
                QPointF(x + 13.5, y_mid + 4.0),
                QPointF(x + 9.5, y_mid + 1.5),
            ]))
        elif row_kind == "transform":
            painter.setPen(QPen(QColor("#94A3B8"), 1.1))
            painter.setBrush(QBrush(QColor("#FEF3C7")))
            painter.drawRect(QRectF(x + 2.0, y_mid - 5.5, 10.0, 11.0))
            painter.setPen(QPen(QColor("#1E293B"), 1.2))
            painter.drawLine(QPointF(x + 7.0, y_mid - 3.5), QPointF(x + 7.0, y_mid + 3.5))
            painter.drawLine(QPointF(x + 3.5, y_mid), QPointF(x + 10.5, y_mid))
        elif row_kind == "points":
            painter.setPen(QPen(QColor("#FF7043"), 1.3))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawArc(QRectF(x + 1.0, y_mid - 4.0, 11.0, 8.0), 0, 180 * 16)
            painter.setBrush(QBrush(QColor("#FF7043")))
            painter.drawRect(QRectF(x + 5.5, y_mid - 5.5, 3.0, 3.0))
        elif row_kind == "switch":
            painter.setPen(QPen(QColor("#4FC3F7"), 1.2))
            painter.setBrush(QBrush(QColor(79, 195, 247, 50)))
            painter.drawRect(QRectF(x + 1.5, y_mid - 4.5, 7.0, 6.0))
            painter.drawRect(QRectF(x + 5.0, y_mid - 1.5, 7.0, 6.0))
        elif row_kind == "layer_order":
            # Up/Down arrows icon (↑↓) for Animated Layer Order
            painter.setPen(QPen(QColor("#38BDF8"), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            # Up arrow (left)
            painter.drawLine(QPointF(x + 4.5, y_mid + 4.5), QPointF(x + 4.5, y_mid - 4.5))
            painter.drawLine(QPointF(x + 2.0, y_mid - 2.0), QPointF(x + 4.5, y_mid - 4.5))
            painter.drawLine(QPointF(x + 7.0, y_mid - 2.0), QPointF(x + 4.5, y_mid - 4.5))
            # Down arrow (right)
            painter.drawLine(QPointF(x + 10.5, y_mid - 4.5), QPointF(x + 10.5, y_mid + 4.5))
            painter.drawLine(QPointF(x + 8.0, y_mid + 2.0), QPointF(x + 10.5, y_mid + 4.5))
            painter.drawLine(QPointF(x + 13.0, y_mid + 2.0), QPointF(x + 10.5, y_mid + 4.5))
        elif row_kind == "layer_fx":
            painter.setPen(QPen(QColor("#FBBF24"), 1.3))
            painter.setBrush(QBrush(QColor(251, 191, 36, 95)))
            cx_f, cy_f = x + 7.5, y_mid
            painter.drawPolygon(QPolygonF([
                QPointF(cx_f, cy_f - 5.5),
                QPointF(cx_f + 1.8, cy_f - 1.8),
                QPointF(cx_f + 5.5, cy_f),
                QPointF(cx_f + 1.8, cy_f + 1.8),
                QPointF(cx_f, cy_f + 5.5),
                QPointF(cx_f - 1.8, cy_f + 1.8),
                QPointF(cx_f - 5.5, cy_f),
                QPointF(cx_f - 1.8, cy_f - 1.8),
            ]))
        elif row_kind.startswith("fx_prop:"):
            painter.setPen(QPen(QColor("#FDE68A"), 1.1))
            painter.setBrush(QBrush(QColor(253, 230, 138, 120)))
            painter.drawEllipse(QPointF(x + 9.0, y_mid), 2.8, 2.8)
        elif row_kind == "filter":
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(239, 68, 68, 210))
            painter.drawEllipse(QPointF(x + 6.5, y_mid - 2.5), 3.2, 3.2)
            painter.setBrush(QColor(34, 197, 94, 210))
            painter.drawEllipse(QPointF(x + 4.0, y_mid + 2.5), 3.2, 3.2)
            painter.setBrush(QColor(56, 189, 248, 210))
            painter.drawEllipse(QPointF(x + 9.0, y_mid + 2.5), 3.2, 3.2)
        elif row_kind == "srt":
            painter.setPen(QPen(QColor("#38BDF8"), 1.2))
            painter.setBrush(QBrush(QColor(56, 189, 248, 50)))
            painter.drawRoundedRect(QRectF(x + 1.0, y_mid - 4.5, 12.0, 9.0), 1.5, 1.5)
            painter.drawLine(QPointF(x + 3.5, y_mid - 1.0), QPointF(x + 10.5, y_mid - 1.0))
            painter.drawLine(QPointF(x + 3.5, y_mid + 2.0), QPointF(x + 8.5, y_mid + 2.0))
        elif is_audio:
            painter.setPen(QPen(QColor("#4CAF50"), 1.2))
            painter.setBrush(QBrush(QColor("#4CAF50")))
            painter.drawPolygon(QPolygonF([
                QPointF(x + 1.5, y_mid - 2.0),
                QPointF(x + 4.5, y_mid - 2.0),
                QPointF(x + 8.0, y_mid - 5.0),
                QPointF(x + 8.0, y_mid + 5.0),
                QPointF(x + 4.5, y_mid + 2.0),
                QPointF(x + 1.5, y_mid + 2.0),
            ]))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawArc(QRectF(x + 8.0, y_mid - 3.5, 4.5, 7.0), -60 * 16, 120 * 16)
        painter.restore()


class KeyframeGraphWidget(QWidget):
    """CapCut-style Interactive Bezier Easing & Speed Graph Editor for keyframes."""

    _CAPCUT_PRESETS: list[tuple[str, InterpolationType, tuple[float, float, float, float]]] = [
        ("Linear", InterpolationType.LINEAR, (0.0, 0.0, 1.0, 1.0)),
        ("Ease In", InterpolationType.EASE_IN, (0.42, 0.0, 1.0, 1.0)),
        ("Ease Out", InterpolationType.EASE_OUT, (0.0, 0.0, 0.58, 1.0)),
        ("Ease In-Out", InterpolationType.EASE_IN_OUT, (0.42, 0.0, 0.58, 1.0)),
        ("Fast Mid", InterpolationType.BEZIER, (0.85, 0.0, 0.15, 1.0)),
        ("Overshoot", InterpolationType.BEZIER, (0.34, 1.25, 0.64, 1.0)),
    ]

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self.setAcceptDrops(True)
        self._drag_handle: int | None = None  # 1 or 2
        self._preset_rects: list[tuple[QRectF, InterpolationType, tuple[float, float, float, float]]] = []
        self.setMinimumHeight(136)
        self.setMaximumHeight(165)
        self._state.scene_dirty.connect(lambda: self.update() if not getattr(self._state, "is_interacting", False) else None)
        self._state.selection_changed.connect(self.update)
        self._state.frame_changed.connect(lambda _f: self.update())

    def _active_tracks_and_label(self) -> tuple[list, str]:
        row_kind = getattr(self._state, "active_timeline_row_kind", "transform")
        if row_kind == "camera" or row_kind.startswith("cam_"):
            for ch_kind, ch_label, _ch_col, ch_keys in _CAMERA_CHANNELS:
                if row_kind == ch_kind:
                    c_tr = [self._state.doc.camera_tracks[k] for k in ch_keys if k in self._state.doc.camera_tracks and self._state.doc.camera_tracks[k].keyframes]
                    if c_tr:
                        return c_tr, ch_label
            cam_tracks = [t for t in self._state.doc.camera_tracks.values() if t.keyframes]
            if cam_tracks:
                return cam_tracks, "Camera"
        layer = self._state.get_selected_layer()
        if layer is not None:
            if isinstance(layer, BoneLayer) and self._state.selected_bone_id:
                bid = self._state.selected_bone_id
                b_tracks = [layer.bone_tracks.get(f"{bid}:{s}") for s in ("angle", "x", "y", "length")]
                b_tracks = [t for t in b_tracks if t is not None and t.keyframes]
                if b_tracks:
                    bone = layer.get_bone(bid)
                    return b_tracks, f"Bone: {bone.name if bone else bid}"
            l_tracks = [t for t in layer.tracks.values() if t.keyframes]
            if l_tracks:
                return l_tracks, layer.name
        cam_tracks = [t for t in self._state.doc.camera_tracks.values() if t.keyframes]
        if cam_tracks:
            return cam_tracks, "Camera"
        return [], (layer.name if layer is not None else "No Keyframes")

    def _active_segment_info(self) -> tuple[str, int | None, int | None, list]:
        tracks, label = self._active_tracks_and_label()
        if not tracks:
            return label, None, None, []
        frames = sorted({kf.frame for tr in tracks for kf in tr.keyframes})
        if not frames:
            return label, None, None, []
        cur_f = self._state.current_frame
        f_a = frames[0]
        f_b = frames[1] if len(frames) > 1 else None
        for idx in range(len(frames) - 1):
            if frames[idx] <= cur_f <= frames[idx + 1]:
                f_a, f_b = frames[idx], frames[idx + 1]
                break
        else:
            if cur_f >= frames[-1] and len(frames) >= 2:
                f_a, f_b = frames[-2], frames[-1]
        kfs = [kf for tr in tracks for kf in tr.keyframes if kf.frame == f_a]
        return label, f_a, f_b, kfs

    def _active_keyframes(self) -> list:
        return self._active_segment_info()[3]

    def _current_mode_and_handles(self) -> tuple[InterpolationType, tuple[float, float, float, float]]:
        kfs = self._active_keyframes()
        if not kfs:
            return InterpolationType.BEZIER, (0.42, 0.0, 0.58, 1.0)
        k = kfs[0]
        if k.interpolation == InterpolationType.LINEAR:
            return k.interpolation, (0.0, 0.0, 1.0, 1.0)
        if k.interpolation == InterpolationType.EASE_IN:
            return k.interpolation, (0.42, 0.0, 1.0, 1.0)
        if k.interpolation == InterpolationType.EASE_OUT:
            return k.interpolation, (0.0, 0.0, 0.58, 1.0)
        if k.interpolation == InterpolationType.EASE_IN_OUT:
            return k.interpolation, (0.42, 0.0, 0.58, 1.0)
        return k.interpolation, k.bezier_handles

    def _graph_rect(self) -> QRectF:
        return QRectF(28.0, 34.0, max(80.0, self.width() - 56.0), max(56.0, self.height() - 54.0))

    def _to_px(self, tx: float, ty: float, rect: QRectF) -> QPointF:
        return QPointF(rect.left() + tx * rect.width(), rect.bottom() - ty * rect.height())

    def _from_px(self, pt: QPointF, rect: QRectF) -> tuple[float, float]:
        tx = max(0.0, min(1.0, (pt.x() - rect.left()) / max(1.0, rect.width())))
        ty = max(-0.30, min(1.35, (rect.bottom() - pt.y()) / max(1.0, rect.height())))
        return tx, ty

    def _eval_curve(
        self,
        t: float,
        mode: InterpolationType,
        handles: tuple[float, float, float, float],
        k0=None,
    ) -> float:
        if k0 is not None and getattr(k0, "custom_curve", None) and len(k0.custom_curve) >= 2:
            val = evaluate_custom_curve(k0.custom_curve, t)
        elif k0 is not None:
            val = apply_easing(
                t,
                mode,
                handles,
                bounce_count=getattr(k0, "bounce_count", 4),
                bounce_scale=getattr(k0, "bounce_scale", 0.50),
                backwards=bool(getattr(k0, "backwards", False)),
            )
        else:
            val = apply_easing(t, mode, handles)
        if k0 is not None and getattr(k0, "stagger", False) and mode != InterpolationType.STAGGER:
            val = apply_stagger_modifier(t, val)
        return val

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        pos = event.position()
        for r_pill, mode, handles in self._preset_rects:
            if r_pill.contains(pos):
                kfs = self._active_keyframes()
                if kfs:
                    self._state.begin_undo_transaction("Apply Curve Preset")
                    for kf in kfs:
                        kf.interpolation = mode
                        kf.bezier_handles = handles
                        if getattr(kf, "custom_curve", None):
                            kf.custom_curve = []
                    self._state.commit_undo_transaction()
                    self._state.scene_dirty.emit()
                self.update()
                return
        rect = self._graph_rect()
        _mode, (x1, y1, x2, y2) = self._current_mode_and_handles()
        p1 = self._to_px(x1, y1, rect)
        p2 = self._to_px(x2, y2, rect)
        if (pos - p1).manhattanLength() <= 16.0:
            self._drag_handle = 1
        elif (pos - p2).manhattanLength() <= 16.0:
            self._drag_handle = 2
        if self._drag_handle is not None and self._active_keyframes():
            self._state.begin_undo_transaction("Edit Easing Curve")
            self._drag_undo_open = True

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_handle is None:
            return
        rect = self._graph_rect()
        tx, ty = self._from_px(event.position(), rect)
        kfs = self._active_keyframes()
        if not kfs:
            return
        _, (x1, y1, x2, y2) = self._current_mode_and_handles()
        if self._drag_handle == 1:
            new_h = (tx, ty, x2, y2)
        else:
            new_h = (x1, y1, tx, ty)
        for kf in kfs:
            kf.interpolation = InterpolationType.BEZIER
            kf.bezier_handles = new_h
            if getattr(kf, "custom_curve", None):
                kf.custom_curve = []
        self._state.scene_dirty.emit()
        self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_handle = None
            if getattr(self, "_drag_undo_open", False):
                self._drag_undo_open = False
                self._state.commit_undo_transaction()

    def paintEvent(self, _event) -> None:
        from src.ui.theme import is_light_mode

        light = is_light_mode()
        bg_col = QColor("#F8FAFC") if light else QColor("#12161F")
        panel_bg = QColor("#FFFFFF") if light else QColor("#161B26")
        grid_col = QColor("#E2E8F0") if light else QColor("#232A38")
        pill_bg = QColor("#F1F5F9") if light else QColor("#1B212D")
        pill_border = QColor("#CBD5E1") if light else QColor("#2D3545")
        pill_fg = QColor("#334155") if light else QColor("#94A3B8")
        pill_act_fg = QColor("#0F172A") if light else QColor("#E2E8F0")
        accent = QColor("#0284C7") if light else QColor("#00E5FF")
        accent_bg = QColor(2, 132, 199, 34) if light else QColor(0, 229, 255, 42)
        area_col = QColor(2, 132, 199, 22) if light else QColor(0, 229, 255, 24)
        speed_col = QColor(217, 119, 6, 175) if light else QColor(255, 183, 77, 160)
        handle_line = QColor("#0369A1") if light else QColor("#38BDF8")
        handle_border = QColor("#0F172A") if light else QColor("#0284C7")
        lbl_col = QColor("#334155") if light else QColor("#CBD5E1")
        cam_lbl_col = QColor("#7E22CE") if light else QColor("#C084FC")
        axis_col = QColor("#64748B")

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.fillRect(self.rect(), bg_col)

        label, f_a, f_b, kfs = self._active_segment_info()
        k0 = kfs[0] if kfs else None
        mode, (x1, y1, x2, y2) = self._current_mode_and_handles()

        # Top CapCut-style sharp 0px preset bar + active track badge
        self._preset_rects = []
        px = 28.0
        for pname, pmode, phandles in self._CAPCUT_PRESETS:
            w_pill = max(52.0, float(p.fontMetrics().horizontalAdvance(pname)) + 20.0)
            r_pill = QRectF(px, 6.0, w_pill, 20.0)
            has_custom = bool(k0 is not None and getattr(k0, "custom_curve", None))
            is_act = bool(kfs) and (not has_custom) and mode == pmode and (
                pmode != InterpolationType.BEZIER or all(abs(a - b) < 0.03 for a, b in zip((x1, y1, x2, y2), phandles))
            )
            p.setPen(QPen(accent if is_act else pill_border, 1.0))
            p.setBrush(QBrush(accent_bg if is_act else pill_bg))
            p.drawRect(r_pill)
            p.setPen(QPen(pill_act_fg if is_act else pill_fg, 1.0))
            p.drawText(r_pill, Qt.AlignmentFlag.AlignCenter, pname)
            self._preset_rects.append((r_pill, pmode, phandles))
            px += w_pill + 6.0

        seg_txt = f"{label}: F{f_a} -> F{f_b}" if (f_a is not None and f_b is not None) else (
            f"{label}: F{f_a}" if f_a is not None else f"{label}: No Keyframes"
        )
        p.setPen(QPen(cam_lbl_col if label == "Camera" else lbl_col, 1.0))
        p.drawText(QRectF(px + 6.0, 6.0, max(80.0, self.width() - px - 18.0), 20.0),
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, seg_txt)

        rect = self._graph_rect()
        p.setPen(QPen(grid_col, 1.0))
        p.setBrush(QBrush(panel_bg))
        p.drawRect(rect)
        for frac in (0.25, 0.5, 0.75):
            gx = rect.left() + rect.width() * frac
            gy = rect.top() + rect.height() * frac
            p.drawLine(QPointF(gx, rect.top()), QPointF(gx, rect.bottom()))
            p.drawLine(QPointF(rect.left(), gy), QPointF(rect.right(), gy))

        p0 = self._to_px(0.0, 0.0, rect)
        p3 = self._to_px(1.0, 1.0, rect)

        path = QPainterPath()
        path.moveTo(p0)
        area_path = QPainterPath()
        area_path.moveTo(p0)
        vel_path = QPainterPath()
        steps = 32
        prev_v = 0.0
        for i in range(1, steps + 1):
            t = i / steps
            val = self._eval_curve(t, mode, (x1, y1, x2, y2), k0)
            pt = self._to_px(t, val, rect)
            path.lineTo(pt)
            area_path.lineTo(pt)
            speed = max(0.0, min(1.0, abs(val - prev_v) * steps * 0.45))
            v_pt = self._to_px(t, speed, rect)
            if i == 1:
                vel_path.moveTo(self._to_px(0.0, speed, rect))
            vel_path.lineTo(v_pt)
            prev_v = val
        area_path.lineTo(self._to_px(1.0, 0.0, rect))
        area_path.closeSubpath()

        # Subtle area fill under curve + speed curve
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(area_col))
        p.drawPath(area_path)

        p.setPen(QPen(speed_col, 1.4, Qt.PenStyle.DashLine))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(vel_path)

        p.setPen(QPen(accent, 2.4))
        p.drawPath(path)

        # Live red playhead position between F_a and F_b
        if f_a is not None and f_b is not None and f_b > f_a:
            cur_t = max(0.0, min(1.0, (self._state.current_frame - f_a) / float(f_b - f_a)))
            cur_val = self._eval_curve(cur_t, mode, (x1, y1, x2, y2), k0)
            px_cur = rect.left() + cur_t * rect.width()
            p.setPen(QPen(QColor("#EF4444"), 1.4))
            p.drawLine(QPointF(px_cur, rect.top()), QPointF(px_cur, rect.bottom()))
            p.setBrush(QBrush(QColor("#EF4444")))
            p.drawEllipse(self._to_px(cur_t, cur_val, rect), 4.0, 4.0)

        # Keyframe diamonds at start/end + frame labels
        p.setPen(QPen(accent, 1.6))
        p.setBrush(QBrush(bg_col))
        for ap in (p0, p3):
            p.drawPolygon(QPolygonF([
                QPointF(ap.x(), ap.y() - 5.0),
                QPointF(ap.x() + 5.0, ap.y()),
                QPointF(ap.x(), ap.y() + 5.0),
                QPointF(ap.x() - 5.0, ap.y()),
            ]))

        # Sharp square Bezier control handles
        h1 = self._to_px(x1, y1, rect)
        h2 = self._to_px(x2, y2, rect)
        p.setPen(QPen(handle_line, 1.4))
        p.drawLine(p0, h1)
        p.drawLine(p3, h2)
        p.setPen(QPen(handle_border, 1.2))
        p.setBrush(QBrush(QColor("#FFFFFF")))
        p.drawRect(QRectF(h1.x() - 4.0, h1.y() - 4.0, 8.0, 8.0))
        p.drawRect(QRectF(h2.x() - 4.0, h2.y() - 4.0, 8.0, 8.0))

        # Bottom frame axis labels
        p.setPen(QPen(axis_col, 1.0))
        if f_a is not None:
            p.drawText(QPointF(rect.left(), rect.bottom() + 14.0), f"F{f_a}")
        if f_b is not None:
            p.drawText(QPointF(rect.right() - 28.0, rect.bottom() + 14.0), f"F{f_b}")
        p.end()
