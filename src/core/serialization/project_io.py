from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from src.core.math.vec2 import Vec2
from src.core.model.bones import Bone, SmartBoneAction
from src.core.model.document import Document
from src.core.model.keyframes import Keyframe, KeyframeTrack
from src.core.model.layers import (
    AudioVisualizerLayer,
    BoneLayer,
    FilterLayer,
    GroupLayer,
    ImageLayer,
    Layer,
    LightLayer,
    Mesh3DLayer,
    ParticleLayer,
    PatchLayer,
    PuppetMesh,
    PuppetPin,
    ReferenceLayer,
    SubtitleLayer,
    SwitchLayer,
    TextLayer,
    VectorLayer,
    VideoLayer,
    WindLayer,
)
from src.core.model.shapes import VectorPath, VectorPoint
from src.core.model.types import AudioTrack, InterpolationType, LayerType, ShapeStyle


_EXTRA_KF_FIELDS: tuple[tuple[str, type, Any], ...] = (
    ("cycle_mode", str, "absolute"),
    ("cycle_target", int, 0),
    ("cycle_additive", bool, False),
    ("hold_duration", int, 0),
    ("bounce_count", int, 4),
    ("bounce_scale", float, 0.5),
    ("stagger", bool, False),
)


def _track_to_dict(track: KeyframeTrack) -> dict[str, Any]:
    return {
        "property_name": track.property_name,
        "default_value": track.default_value,
        "loop_mode": track.loop_mode,
        "interval": track.interval,
        "keyframes": [
            {
                "frame": kf.frame,
                "value": kf.value,
                "interpolation": kf.interpolation.value,
                "bezier_handles": list(kf.bezier_handles),
                **(
                    {"custom_curve": [[float(x), float(y)] for x, y in kf.custom_curve]}
                    if getattr(kf, "custom_curve", None)
                    else {}
                ),
                **{
                    _fn: _caster(getattr(kf, _fn, _default))
                    for _fn, _caster, _default in _EXTRA_KF_FIELDS
                    if _caster(getattr(kf, _fn, _default)) != _default
                },
            }
            for kf in track.keyframes
        ],
    }


def _track_from_dict(data: dict[str, Any]) -> KeyframeTrack:
    track = KeyframeTrack(
        property_name=data["property_name"],
        default_value=data["default_value"],
        loop_mode=data.get("loop_mode", "none"),
        interval=int(data.get("interval", 1)),
    )
    for kd in data.get("keyframes", []):
        track.keyframes.append(
            Keyframe(
                frame=int(kd["frame"]),
                value=kd["value"],
                interpolation=InterpolationType(kd.get("interpolation", "smooth")),
                bezier_handles=tuple(kd.get("bezier_handles", [0.42, 0.0, 0.58, 1.0])),
                custom_curve=[
                    (float(p[0]), float(p[1]))
                    for p in kd.get("custom_curve", [])
                    if isinstance(p, (list, tuple)) and len(p) == 2
                ],
                **{
                    _fn: _caster(kd[_fn])
                    for _fn, _caster, _default in _EXTRA_KF_FIELDS
                    if _fn in kd and kd[_fn] is not None
                },
            )
        )
    return track


def _point_to_dict(pt: VectorPoint) -> dict[str, Any]:
    d: dict[str, Any] = {
        "pos": [pt.pos.x, pt.pos.y],
        "handle_in": [pt.handle_in.x, pt.handle_in.y] if pt.handle_in else None,
        "handle_out": [pt.handle_out.x, pt.handle_out.y] if pt.handle_out else None,
        "bone_weights": pt.bone_weights,
    }
    if abs(pt.width - 1.0) > 1e-4:
        d["width"] = pt.width
    if abs(pt.opacity - 1.0) > 1e-4:
        d["opacity"] = pt.opacity
    if abs(pt.color_drift) > 1e-4:
        d["color_drift"] = pt.color_drift
    if pt.point_color:
        d["point_color"] = pt.point_color
    return d


def _point_from_dict(data: dict[str, Any]) -> VectorPoint:
    return VectorPoint(
        pos=Vec2(*data["pos"]),
        handle_in=Vec2(*data["handle_in"]) if data.get("handle_in") else None,
        handle_out=Vec2(*data["handle_out"]) if data.get("handle_out") else None,
        bone_weights=dict(data.get("bone_weights", {})),
        width=float(data.get("width", 1.0)),
        opacity=float(data.get("opacity", 1.0)),
        color_drift=float(data.get("color_drift", 0.0)),
        point_color=data.get("point_color"),
    )


_EXTRA_LAYER_FIELDS: tuple[tuple[str, type, Any], ...] = (
    ("expand_mask_pixel", bool, False),
    ("noisy_fills", bool, False),
    ("noise_animated", bool, False),
    ("noise_extra_sketchy", bool, False),
    ("noise_offset", float, 6.0),
    ("noise_scale", float, 48.0),
    ("noise_interval", int, 1),
    ("noise_line_count", int, 1),
    ("layer_color", str, "Plain"),
    ("hide_in_editing", bool, False),
    ("dont_render", bool, False),
    ("ignored_by_layer_selector", bool, False),
    ("animated_effects", bool, False),
    ("auto_shading_threshold", int, 0),
    ("comp_noise", int, 0),
    ("pixelation", int, 0),
    ("art_style", str, "none"),
    ("art_style_strength", float, 0.72),
    ("art_style_scale", float, 1.0),
    ("art_style_animate", bool, False),
    ("art_style_interval", int, 2),
    ("art_noise_color", bool, False),
    ("flip_h", bool, False),
    ("flip_v", bool, False),
    ("scale_compensation", bool, True),
    ("use_hsv_modifier", bool, False),
    ("immune_to_camera", bool, False),
    ("immune_to_dof", bool, False),
    ("embedded_script", str, ""),
    ("comments", str, ""),
    ("show_paths", bool, True),
    ("show_fills", bool, True),
    ("show_strokes", bool, True),
    ("show_shape_effects", bool, True),
    ("show_brushes", bool, True),
    ("show_masking", bool, True),
    ("show_layer_effects", bool, True),
    ("show_labels", bool, True),
    ("show_images", bool, True),
    ("sort_layers_by_depth", bool, False),
    ("sort_by_true_distance", bool, False),
)

_EXTRA_IMAGE_FIELDS: tuple[tuple[str, type, Any], ...] = (
    ("loop_movie", bool, False),
    ("play_backwards", bool, False),
    ("persist_first_frame", bool, False),
    ("persist_last_frame", bool, False),
    ("movie_fps", int, 0),
)

_EXTRA_BONE_FIELDS: tuple[tuple[str, type, Any], ...] = (
    ("rest_length", float, None),
    ("pos_control_bone_id", str, None),
    ("pos_control_scale_x", float, 1.0),
    ("pos_control_scale_y", float, 1.0),
    ("pos_control_delay", float, 0.0),
    ("scale_control_bone_id", str, None),
    ("scale_control_scale", float, 1.0),
    ("scale_control_delay", float, 0.0),
)

_EXTRA_STYLE_FIELDS: tuple[tuple[str, type, Any], ...] = (
    ("brush_align_to_curve", bool, True),
    ("brush_random_order", bool, True),
    ("brush_merge_alpha", bool, False),
    ("brush_tint_stroke", bool, True),
    ("brush_line_boil", bool, False),
    ("brush_jitter_angle", float, 0.0),
    ("brush_spacing", float, 0.3),
    ("brush_size_amp", float, 0.0),
    ("brush_size_scale", float, 0.3),
    ("brush_rand_interval", int, 1),
    ("brush_angle_drift", float, 0.0),
    ("texture_offset_x", float, 0.0),
    ("texture_offset_y", float, 0.0),
    ("fill_effect", str, "plain"),
    ("fill_effect2", str, "plain"),
    ("stroke_effect", str, "plain"),
    ("shaded_angle", float, 135.0),
    ("shaded_offset", float, 16.0),
    ("shaded_blur", float, 10.0),
    ("crayon_density", int, 90),
    ("crayon_line_width", float, 4.0),
    ("splotchy_scale", float, 48.0),
    ("spots_scale", float, 36.0),
)


def _layer_to_dict(layer: Layer) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": layer.id,
        "name": layer.name,
        "layer_type": layer.layer_type.value,
        "visible": layer.visible,
        "locked": layer.locked,
        "clip_start_frame": getattr(layer, "clip_start_frame", 0),
        "clip_end_frame": getattr(layer, "clip_end_frame", 0),
        "chroma_key_enabled": bool(getattr(layer, "chroma_key_enabled", False)),
        "chroma_key_color": str(getattr(layer, "chroma_key_color", "#00B140")),
        "chroma_key_tolerance": float(getattr(layer, "chroma_key_tolerance", 0.28)),
        "chroma_key_softness": float(getattr(layer, "chroma_key_softness", 0.12)),
        "face_smooth": float(getattr(layer, "face_smooth", 0.0)),
        "face_brighten": float(getattr(layer, "face_brighten", 0.0)),
        "color_lut": str(getattr(layer, "color_lut", "none")),
        "color_exposure": float(getattr(layer, "color_exposure", 0.0)),
        "color_contrast": float(getattr(layer, "color_contrast", 0.0)),
        "color_saturation": float(getattr(layer, "color_saturation", 0.0)),
        "color_temperature": float(getattr(layer, "color_temperature", 0.0)),
        "color_highlights": float(getattr(layer, "color_highlights", 0.0)),
        "color_shadows": float(getattr(layer, "color_shadows", 0.0)),
        "color_brilliance": float(getattr(layer, "color_brilliance", 0.0)),
        "color_sharpen": float(getattr(layer, "color_sharpen", 0.0)),
        "color_clarity": float(getattr(layer, "color_clarity", 0.0)),
        "color_whites": float(getattr(layer, "color_whites", 0.0)),
        "color_blacks": float(getattr(layer, "color_blacks", 0.0)),
        "color_hue": float(getattr(layer, "color_hue", 0.0)),
        "color_fade": float(getattr(layer, "color_fade", 0.0)),
        "color_vignette": float(getattr(layer, "color_vignette", 0.0)),
        "color_grain": float(getattr(layer, "color_grain", 0.0)),
        "displacement_strength": float(getattr(layer, "displacement_strength", 0.0)),
        "repeat_mode": str(getattr(layer, "repeat_mode", "none")),
        "repeat_count": int(getattr(layer, "repeat_count", 8)),
        "repeat_radius": float(getattr(layer, "repeat_radius", 0.0)),
        "repeat_cols": int(getattr(layer, "repeat_cols", 3)),
        "repeat_rows": int(getattr(layer, "repeat_rows", 3)),
        "repeat_spacing_x": float(getattr(layer, "repeat_spacing_x", 160.0)),
        "repeat_spacing_y": float(getattr(layer, "repeat_spacing_y", 160.0)),
        "repeat_mirror_axis": str(getattr(layer, "repeat_mirror_axis", "x")),
        "label_color": layer.label_color,
        "solo": bool(getattr(layer, "solo", False)),
        "tags": list(getattr(layer, "tags", [])),
        "origin_x": layer.origin_x,
        "origin_y": layer.origin_y,
        "bound_bone_id": layer.bound_bone_id,
        "mask_mode": layer.mask_mode,
        "curver_layer_id": layer.curver_layer_id,
        "mesh_layer_id": layer.mesh_layer_id,
        "physics_mode": layer.physics_mode,
        "physics_bounce": layer.physics_bounce,
        "auto_scale_z": layer.auto_scale_z,
        "extrude_3d_depth": float(getattr(layer, "extrude_3d_depth", 0.0)),
        "face_camera": bool(getattr(layer, "face_camera", False)),
        "face_camera_mode": str(getattr(layer, "face_camera_mode", "y_axis" if getattr(layer, "face_camera", False) else "none")),
        "blend_mode": layer.blend_mode,
        "layer_blur": layer.layer_blur,
        "drop_shadow": layer.drop_shadow,
        "shadow_offset": float(getattr(layer, "shadow_offset", 14.0)),
        "shadow_blur": float(getattr(layer, "shadow_blur", 12.0)),
        "shadow_color": str(getattr(layer, "shadow_color", "#000000")),
        "shadow_direction": float(getattr(layer, "shadow_direction", -45.0)),
        "shadow_opacity": float(getattr(layer, "shadow_opacity", 0.45)),
        "perspective_shadow": layer.perspective_shadow,
        "perspective_shadow_blur": float(getattr(layer, "perspective_shadow_blur", 8.9)),
        "perspective_shadow_scale": float(getattr(layer, "perspective_shadow_scale", 1.0)),
        "perspective_shadow_shear": float(getattr(layer, "perspective_shadow_shear", 0.0)),
        "contact_shadow_enabled": bool(getattr(layer, "contact_shadow_enabled", False)),
        "contact_shadow_blur": float(getattr(layer, "contact_shadow_blur", 0.0)),
        "contact_shadow_opacity": float(getattr(layer, "contact_shadow_opacity", 0.38)),
        "contact_shadow_scale_x": float(getattr(layer, "contact_shadow_scale_x", 1.0)),
        "contact_shadow_scale_y": float(getattr(layer, "contact_shadow_scale_y", 0.25)),
        "contact_shadow_offset_x": float(getattr(layer, "contact_shadow_offset_x", 0.0)),
        "contact_shadow_offset_y": float(getattr(layer, "contact_shadow_offset_y", 6.0)),
        "contact_shadow_color": str(getattr(layer, "contact_shadow_color", "#000000")),
        "shading_enabled": layer.shading_enabled,
        "shading_offset": float(getattr(layer, "shading_offset", 18.0)),
        "shading_blur": float(getattr(layer, "shading_blur", 10.0)),
        "shading_color": str(getattr(layer, "shading_color", "#000000")),
        "shading_direction": float(getattr(layer, "shading_direction", 315.0)),
        "shading_inverted": bool(getattr(layer, "shading_inverted", False)),
        "shading_contraction": float(getattr(layer, "shading_contraction", 0.0)),
        "outline_enabled": bool(getattr(layer, "outline_enabled", False)),
        "outline_width": float(getattr(layer, "outline_width", 5.0)),
        "outline_color": str(getattr(layer, "outline_color", "#FFFFFF")),
        "outline_opacity": float(getattr(layer, "outline_opacity", 1.0)),
        "fill_overlay_enabled": bool(getattr(layer, "fill_overlay_enabled", False)),
        "fill_overlay_color": str(getattr(layer, "fill_overlay_color", "#38BDF8")),
        "fill_overlay_opacity": float(getattr(layer, "fill_overlay_opacity", 0.70)),
        "fill_overlay_mode": str(getattr(layer, "fill_overlay_mode", "normal")),
        "gradient_overlay_enabled": bool(getattr(layer, "gradient_overlay_enabled", False)),
        "gradient_overlay_start": str(getattr(layer, "gradient_overlay_start", "#38BDF8")),
        "gradient_overlay_end": str(getattr(layer, "gradient_overlay_end", "#8B5CF6")),
        "gradient_overlay_angle": float(getattr(layer, "gradient_overlay_angle", 90.0)),
        "gradient_overlay_opacity": float(getattr(layer, "gradient_overlay_opacity", 0.65)),
        "outer_glow_enabled": bool(getattr(layer, "outer_glow_enabled", False)),
        "outer_glow_color": str(getattr(layer, "outer_glow_color", "#38BDF8")),
        "outer_glow_radius": float(getattr(layer, "outer_glow_radius", 18.0)),
        "outer_glow_intensity": float(getattr(layer, "outer_glow_intensity", 0.85)),
        "rim_light_enabled": bool(getattr(layer, "rim_light_enabled", False)),
        "rim_light_color": str(getattr(layer, "rim_light_color", "#FFF3B0")),
        "rim_light_angle": float(getattr(layer, "rim_light_angle", 135.0)),
        "rim_light_width": float(getattr(layer, "rim_light_width", 10.0)),
        "rim_light_blur": float(getattr(layer, "rim_light_blur", 8.0)),
        "rim_light_intensity": float(getattr(layer, "rim_light_intensity", 0.85)),
        "inner_glow_enabled": bool(getattr(layer, "inner_glow_enabled", False)),
        "inner_glow_color": str(getattr(layer, "inner_glow_color", "#FFFFFF")),
        "inner_glow_radius": float(getattr(layer, "inner_glow_radius", 12.0)),
        "inner_glow_intensity": float(getattr(layer, "inner_glow_intensity", 0.65)),
        "motion_blur": layer.motion_blur,
        "wavy_noise": layer.wavy_noise,
        "follow_path_layer_id": layer.follow_path_layer_id,
        "follow_path_rotate": layer.follow_path_rotate,
        "clip_children": bool(getattr(layer, "clip_children", False)),
        "matte_layer_id": getattr(layer, "matte_layer_id", None),
        "matte_mode": str(getattr(layer, "matte_mode", "none")),
        "mask_strokes": [
            [
                float(s[0]),
                float(s[1]),
                float(s[2]),
                bool(s[3]),
                float(s[4]) if len(s) > 4 else 0.0,
                float(s[5]) if len(s) > 5 else 1.0,
            ]
            for s in (getattr(layer, "mask_strokes", None) or [])
            if isinstance(s, (list, tuple)) and len(s) >= 4
        ],
        "animated_layer_order": layer.animated_layer_order,
        "layer_order_track": _track_to_dict(layer.layer_order_track),
        "tracks": {k: _track_to_dict(v) for k, v in layer.tracks.items()},
        "motion_handles": {str(k): list(v) for k, v in layer.motion_handles.items()},
        "motion_timing": {str(k): float(v) for k, v in getattr(layer, "motion_timing", {}).items()},
        "orient_to_motion_path": bool(getattr(layer, "orient_to_motion_path", False)),
        "orient_angle_offset": float(getattr(layer, "orient_angle_offset", 0.0)),
        "children": [_layer_to_dict(c) for c in layer.children],
    }
    for _fn, _caster, _default in _EXTRA_LAYER_FIELDS:
        _val = _caster(getattr(layer, _fn, _default))
        if _val != _default:
            base[_fn] = _val
    if getattr(layer, "puppet_mesh", None) is not None:
        pm = layer.puppet_mesh
        base["puppet_mesh"] = {
            "enabled": bool(pm.enabled),
            "mode": str(pm.mode),
            "density": str(pm.density),
            "expansion": float(pm.expansion),
            "show_mesh": bool(pm.show_mesh),
            "rest_points": [[float(x), float(y)] for x, y in pm.rest_points],
            "triangles": [[int(a), int(b), int(c)] for a, b, c in pm.triangles],
            "pins": [
                {
                    "id": str(pin.id),
                    "rest_x": float(pin.rest_x),
                    "rest_y": float(pin.rest_y),
                    "x": float(pin.x),
                    "y": float(pin.y),
                    "rotation": float(pin.rotation),
                    "depth": float(pin.depth),
                    "bound_bone_id": pin.bound_bone_id,
                }
                for pin in pm.pins
            ],
        }
    if isinstance(layer, VectorLayer):
        base["backdrop_blur"] = float(getattr(layer, "backdrop_blur", 0.0))
        base["paths"] = [
            {
                "id": p.id,
                "name": p.name,
                "closed": p.closed,
                "liquid_op": p.liquid_op,
                "hidden_edges": list(getattr(p, "hidden_edges", [])),
                "triangles": [list(t) for t in getattr(p, "triangles", [])],
                "rest_points": [[rp.x, rp.y] for rp in getattr(p, "rest_points", [])],
                "start_frame": getattr(p, "start_frame", 0),
                "style": {
                    "fill_color": p.style.fill_color,
                    "fill_enabled": p.style.fill_enabled,
                    "stroke_color": p.style.stroke_color,
                    "stroke_width": p.style.stroke_width,
                    "stroke_enabled": p.style.stroke_enabled,
                    "stroke_cap": getattr(p.style, "stroke_cap", "round"),
                    "stroke_join": getattr(p.style, "stroke_join", "round"),
                    "stroke_dashed": getattr(p.style, "stroke_dashed", False),
                    "extra_strokes": [dict(es) for es in getattr(p.style, "extra_strokes", [])],
                    "opacity": p.style.opacity,
                    "glow_enabled": p.style.glow_enabled,
                    "glow_color": p.style.glow_color,
                    "glow_width": p.style.glow_width,
                    "glow_blur": float(getattr(p.style, "glow_blur", 16.0)),
                    "glow_intensity": float(getattr(p.style, "glow_intensity", 1.0)),
                    "glow_spread": float(getattr(p.style, "glow_spread", 0.0)),
                    "halo_only": getattr(p.style, "halo_only", False),
                    "shadow_enabled": p.style.shadow_enabled,
                    "shadow_color": p.style.shadow_color,
                    "shadow_offset_x": p.style.shadow_offset_x,
                    "shadow_offset_y": p.style.shadow_offset_y,
                    "drift_color": p.style.drift_color,
                    "brush_preset": p.style.brush_preset,
                    "fill_brush_preset": getattr(p.style, "fill_brush_preset", "none"),
                    "gradient_enabled": p.style.gradient_enabled,
                    "gradient_color2": p.style.gradient_color2,
                    "gradient_angle": p.style.gradient_angle,
                    "gradient_type": getattr(p.style, "gradient_type", "linear"),
                    "gradient_stops": [[float(pos), str(col)] for pos, col in getattr(p.style, "gradient_stops", [])],
                    "gradient_p1": list(p.style.gradient_p1) if getattr(p.style, "gradient_p1", None) is not None else None,
                    "gradient_p2": list(p.style.gradient_p2) if getattr(p.style, "gradient_p2", None) is not None else None,
                    "soft_edge": p.style.soft_edge,
                    "texture_path": p.style.texture_path,
                    "texture_repeat": p.style.texture_repeat,
                    "texture_scale": p.style.texture_scale,
                    "texture_rotation": p.style.texture_rotation,
                    **{
                        _fn: _caster(getattr(p.style, _fn, _default))
                        for _fn, _caster, _default in _EXTRA_STYLE_FIELDS
                        if _caster(getattr(p.style, _fn, _default)) != _default
                    },
                },
                "points": [_point_to_dict(pt) for pt in p.points],
            }
            for p in layer.paths
        ]
        base["point_tracks"] = {k: _track_to_dict(v) for k, v in layer.point_tracks.items()}
        if layer.liquid_shapes_enabled:
            base["liquid_shapes_enabled"] = True
        if layer.curver_enabled:
            base["curver_enabled"] = True
            base["compressible_curver"] = layer.compressible_curver
            base["curver_width"] = layer.curver_width
        if layer.mesh_enabled:
            base["mesh_enabled"] = True
        if layer.animated_shape_order:
            base["animated_shape_order"] = True
        if layer.gap_filling:
            base["gap_filling"] = True
        if not layer.antialiasing:
            base["antialiasing"] = False
        if layer.frame_dependent_warping:
            base["frame_dependent_warping"] = True
        if layer.vector_3d_mode != "none":
            base["vector_3d_mode"] = layer.vector_3d_mode
            base["vector_3d_depth"] = layer.vector_3d_depth
    elif isinstance(layer, ImageLayer):
        base["image_path"] = layer.image_path
        base["width"] = layer.width
        base["height"] = layer.height
        if layer.crop_rect is not None:
            base["crop_rect"] = list(layer.crop_rect)
        if not layer.warp_using_bones:
            base["warp_using_bones"] = False
        if layer.nearest_neighbor:
            base["nearest_neighbor"] = True
        if layer.higher_quality_rendering:
            base["higher_quality_rendering"] = True
        if layer.unwrapped:
            base["unwrapped"] = True
        if layer.premultiplied_alpha:
            base["premultiplied_alpha"] = True
        if layer.toon_effect:
            base["toon_effect"] = True
        for _fn, _caster, _default in _EXTRA_IMAGE_FIELDS:
            _val = _caster(getattr(layer, _fn, _default))
            if _val != _default:
                base[_fn] = _val
            base["toon_edge_level"] = layer.toon_edge_level
            base["toon_gray_level"] = layer.toon_gray_level
            base["toon_black_level"] = layer.toon_black_level
            base["toon_saturation"] = layer.toon_saturation
            base["toon_lightness"] = layer.toon_lightness
            base["toon_quantization"] = layer.toon_quantization
    elif isinstance(layer, BoneLayer):
        base["bones"] = [
            {
                "id": b.id,
                "name": b.name,
                "parent_id": b.parent_id,
                "position": [b.position.x, b.position.y],
                "angle": b.angle,
                "length": b.length,
                "strength": b.strength,
                "min_angle": b.min_angle,
                "max_angle": b.max_angle,
                "color": b.color,
                "dynamics_enabled": b.dynamics_enabled,
                "dyn_angle_enabled": b.dyn_angle_enabled,
                "dyn_pos_enabled": b.dyn_pos_enabled,
                "dyn_scale_enabled": b.dyn_scale_enabled,
                "torque_force": b.torque_force,
                "spring_force": b.spring_force,
                "damping_force": b.damping_force,
                "weight": b.weight,
                "pos_torque_force": b.pos_torque_force,
                "pos_spring_force": b.pos_spring_force,
                "pos_damping_force": b.pos_damping_force,
                "pos_weight": b.pos_weight,
                "scale_torque_force": b.scale_torque_force,
                "scale_spring_force": b.scale_spring_force,
                "scale_damping_force": b.scale_damping_force,
                "scale_weight": b.scale_weight,
                "gravity": b.gravity,
                "wind_strength": b.wind_strength,
                "wind_direction": b.wind_direction,
                "angle_control_bone_id": b.angle_control_bone_id,
                "angle_control_scale": b.angle_control_scale,
                "angle_control_delay": b.angle_control_delay,
                **{
                    _fn: _caster(getattr(b, _fn))
                    for _fn, _caster, _default in _EXTRA_BONE_FIELDS
                    if getattr(b, _fn, _default) != _default and getattr(b, _fn, _default) is not None
                },
                "offset_x": b.offset_x,
                "offset_y": b.offset_y,
                "squash_stretch": b.squash_stretch,
                "ignored_by_ik": getattr(b, "ignored_by_ik", False),
                "arc_ik": getattr(b, "arc_ik", False),
                "max_ik_stretch": getattr(b, "max_ik_stretch", 1.0),
                "ik_bend_dir": int(getattr(b, "ik_bend_dir", 0)),
                "shy": b.shy,
                "is_pin": b.is_pin,
                "independent_angle": b.independent_angle,
                "target_bone_id": b.target_bone_id,
                "vitruvian_group": b.vitruvian_group,
            }
            for b in layer.bones
        ]
        base["bone_tracks"] = {k: _track_to_dict(v) for k, v in layer.bone_tracks.items()}
        if getattr(layer, "force_enabled", False):
            base["force_enabled"] = True
        if getattr(layer, "binding_mode", "flexible") != "flexible":
            base["binding_mode"] = str(layer.binding_mode)
        if not getattr(layer, "allow_nested_control", True):
            base["allow_nested_control"] = False
        if getattr(layer, "action_clips", None):
            base["action_clips"] = list(layer.action_clips)
        if layer.camera_turn_bone_id:
            base["camera_turn_bone_id"] = layer.camera_turn_bone_id
            base["camera_turn_sensitivity"] = float(layer.camera_turn_sensitivity)
        if layer.smart_actions:
            base["smart_actions"] = [
                {
                    "id": sa.id,
                    "name": sa.name,
                    "bone_id": sa.bone_id,
                    "min_angle": sa.min_angle,
                    "max_angle": sa.max_angle,
                    "target_type": sa.target_type,
                    "target_id": sa.target_id,
                    "prop_name": sa.prop_name,
                    "val_min": sa.val_min,
                    "val_max": sa.val_max,
                    "switch_ids": list(sa.switch_ids),
                    "point_deltas": {lid: {k: list(v) for k, v in pm.items()} for lid, pm in sa.point_deltas.items()},
                    "layer_prop_deltas": {
                        lid: {str(k): float(v) for k, v in pmap.items()}
                        for lid, pmap in getattr(sa, "layer_prop_deltas", {}).items()
                    },
                    "switch_deltas": dict(getattr(sa, "switch_deltas", {})),
                    "action_layer_tracks": {
                        lid: {k: _track_to_dict(t) for k, t in tm.items()}
                        for lid, tm in getattr(sa, "action_layer_tracks", {}).items()
                    },
                    "action_switch_tracks": {
                        sid: _track_to_dict(t)
                        for sid, t in getattr(sa, "action_switch_tracks", {}).items()
                    },
                    "action_bone_tracks": {
                        k: _track_to_dict(t)
                        for k, t in getattr(sa, "action_bone_tracks", {}).items()
                    },
                    "action_point_tracks": {
                        lid: {k: _track_to_dict(t) for k, t in tm.items()}
                        for lid, tm in getattr(sa, "action_point_tracks", {}).items()
                    },
                    "bone_angle_deltas": {
                        str(k): float(v)
                        for k, v in getattr(sa, "bone_angle_deltas", {}).items()
                    },
                }
                for sa in layer.smart_actions
            ]
    elif isinstance(layer, SwitchLayer):
        base["active_child_track"] = _track_to_dict(layer.active_child_track)
        if layer.angle_switch_enabled:
            base["angle_switch_enabled"] = True
        if not layer.angle_switch_mirror:
            base["angle_switch_mirror"] = False
    elif isinstance(layer, GroupLayer):
        if layer.physics_enabled:
            base["physics_enabled"] = True
            base["physics_gravity"] = layer.physics_gravity
    elif isinstance(layer, Mesh3DLayer):
        base.update({
            "obj_path": layer.obj_path,
            "vertices": [list(v) for v in layer.vertices],
            "faces": [list(f) for f in layer.faces],
            "face_color": layer.face_color,
            "face_colors": list(getattr(layer, "face_colors", [])),
            "material_preset": str(getattr(layer, "material_preset", "plastic")),
            "roughness": float(getattr(layer, "roughness", 0.35)),
            "metallic": float(getattr(layer, "metallic", 0.0)),
            "light_azimuth": float(getattr(layer, "light_azimuth", 35.0)),
            "light_elevation": float(getattr(layer, "light_elevation", 55.0)),
            "cast_shadow": bool(getattr(layer, "cast_shadow", False)),
            "map_art_path": str(getattr(layer, "map_art_path", "")),
        })
    elif isinstance(layer, ReferenceLayer):
        base["source_layer_id"] = layer.source_layer_id
    elif isinstance(layer, LightLayer):
        base.update({
            "light_style": layer.light_style,
            "light_x": layer.light_x,
            "light_y": layer.light_y,
            "light_z": float(getattr(layer, "light_z", 120.0)),
            "volumetric_rays": int(getattr(layer, "volumetric_rays", 7)),
            "light_color": layer.light_color,
            "ambient_color": layer.ambient_color,
            "ambient_darkness": layer.ambient_darkness,
            "radius": layer.radius,
            "softness": layer.softness,
            "intensity": layer.intensity,
            "cone_angle": layer.cone_angle,
            "direction_deg": layer.direction_deg,
            "flicker": layer.flicker,
            "edge_blur": layer.edge_blur,
        })
    elif isinstance(layer, WindLayer):
        base.update({
            "wind_angle": layer.wind_angle,
            "wind_strength": layer.wind_strength,
            "wind_radius": layer.wind_radius,
            "global_wind": layer.global_wind,
            "turbulence": layer.turbulence,
            "frequency": layer.frequency,
            "stream_count": int(getattr(layer, "stream_count", 8)),
            "wind_random": float(getattr(layer, "wind_random", 0.0)),
            "wind_curve": float(getattr(layer, "wind_curve", 35.0)),
            "wind_pattern": str(getattr(layer, "wind_pattern", "flow") or "flow"),
            "show_wind_fx": layer.show_wind_fx,
            "wind_color": layer.wind_color,
        })
    elif isinstance(layer, PatchLayer):
        base["target_layer_id"] = layer.target_layer_id
        base["patch_radius"] = layer.patch_radius
    elif isinstance(layer, TextLayer):
        base.update({
            "text": layer.text,
            "font_family": layer.font_family,
            "font_size": layer.font_size,
            "align": layer.align,
            "bold": layer.bold,
            "italic": layer.italic,
            "text_color": layer.text_color,
            "outline_color": layer.outline_color,
            "outline_width": layer.outline_width,
            "line_spacing": float(getattr(layer, "line_spacing", 1.2)),
            "letter_spacing": float(getattr(layer, "letter_spacing", 0.0)),
            "gradient_enabled": bool(getattr(layer, "gradient_enabled", False)),
            "gradient_color_end": str(getattr(layer, "gradient_color_end", "#38BDF8")),
            "gradient_angle": float(getattr(layer, "gradient_angle", 0.0)),
            "motion_mode": layer.motion_mode,
            "typing_start_frame": layer.typing_start_frame,
            "end_frame": layer.end_frame,
            "typing_speed": layer.typing_speed,
            "show_cursor": layer.show_cursor,
            "anchor_mode": str(getattr(layer, "anchor_mode", "top")),
            "max_width": float(getattr(layer, "max_width", 0.0)),
            "box_enabled": bool(getattr(layer, "box_enabled", False)),
            "box_color": str(getattr(layer, "box_color", "#0F172A")),
            "box_alpha": int(getattr(layer, "box_alpha", 215)),
            "box_radius": float(getattr(layer, "box_radius", 12.0)),
            "box_padding": float(getattr(layer, "box_padding", 14.0)),
            "box_border_color": str(getattr(layer, "box_border_color", "#38BDF8")),
            "box_border_width": float(getattr(layer, "box_border_width", 1.8)),
            "box_style": str(getattr(layer, "box_style", "solid")),
            "text_style_preset": str(getattr(layer, "text_style_preset", "none")),
            "text_extrude_color": str(getattr(layer, "text_extrude_color", "")),
            "text_glow_color": str(getattr(layer, "text_glow_color", "")),
            "text_glow_radius": float(getattr(layer, "text_glow_radius", 0.0)),
            "text_rgb_split": float(getattr(layer, "text_rgb_split", 0.0)),
            "text_hollow": bool(getattr(layer, "text_hollow", False)),
            "text_path_layer_id": getattr(layer, "text_path_layer_id", None),
            "path_offset": float(getattr(layer, "path_offset", 0.0)),
        })
    elif isinstance(layer, ParticleLayer):
        base.update({
            "particle_preset": layer.particle_preset,
            "seed": int(getattr(layer, "seed", 0)),
            "particle_count": layer.particle_count,
            "lifetime": layer.lifetime,
            "velocity": layer.velocity,
            "spread": layer.spread,
            "direction": layer.direction,
            "gravity": layer.gravity,
            "particle_size": layer.particle_size,
            "color_start": layer.color_start,
            "color_end": layer.color_end,
            "emitter_width": layer.emitter_width,
            "emitter_height": layer.emitter_height,
            "emitter_depth": getattr(layer, "emitter_depth", 0.25),
            "particles_on": layer.particles_on,
            "velocity_spread": layer.velocity_spread,
            "damping": layer.damping,
            "accel_angle": layer.accel_angle,
            "orient_particles": layer.orient_particles,
            "evenly_spaced": layer.evenly_spaced,
            "on_at_start": layer.on_at_start,
            "full_speed_start": layer.full_speed_start,
            "static_mode": layer.static_mode,
            "tile_mode": layer.tile_mode,
            "tile_margin": layer.tile_margin,
            "depth_sort": getattr(layer, "depth_sort", True),
            "z_spread": float(getattr(layer, "z_spread", 0.0)),
            "randomize_phase": bool(getattr(layer, "randomize_phase", False)),
        })
    elif isinstance(layer, SubtitleLayer):
        base.update({
            "width": float(layer.width),
            "height": float(layer.height),
            "font_family": str(layer.font_family),
            "font_size": float(layer.font_size),
            "text_color": str(layer.text_color),
            "bg_color": str(layer.bg_color),
            "bg_alpha": int(layer.bg_alpha),
        })
    elif isinstance(layer, AudioVisualizerLayer):
        base.update({
            "audio_path": str(layer.audio_path),
            "vis_style": str(layer.vis_style),
            "bar_count": int(layer.bar_count),
            "radius": float(layer.radius),
            "bar_width": float(layer.bar_width),
            "bar_height": float(layer.bar_height),
            "sensitivity": float(layer.sensitivity),
            "smoothing": float(layer.smoothing),
            "color": str(layer.color),
            "color2": str(layer.color2),
            "gradient_enabled": bool(layer.gradient_enabled),
            "glow_enabled": bool(layer.glow_enabled),
            "mirror_symmetry": bool(layer.mirror_symmetry),
            "rotation_speed": float(layer.rotation_speed),
            "start_frame": int(layer.start_frame),
            "audio_track_id": str(layer.audio_track_id),
            "show_time_on_canvas": bool(layer.show_time_on_canvas),
            "bone_bindings": [dict(b) for b in layer.bone_bindings],
            "spectrum_frames": [[round(float(x), 4) for x in row] for row in layer.spectrum_frames],
        })
    elif isinstance(layer, VideoLayer):
        base.update({
            "video_path": str(layer.video_path),
            "width": float(layer.width),
            "height": float(layer.height),
            "start_frame": int(layer.start_frame),
            "source_start_frame": int(getattr(layer, "source_start_frame", 0)),
            "fps": float(layer.fps),
            "duration_frames": int(layer.duration_frames),
            "loop": bool(layer.loop),
        })
    return base


def _layer_from_dict(data: dict[str, Any]) -> Layer:
    ltype = LayerType(data["layer_type"])
    pm_raw = data.get("puppet_mesh")
    puppet_mesh_obj: PuppetMesh | None = None
    if isinstance(pm_raw, dict):
        puppet_mesh_obj = PuppetMesh(
            enabled=bool(pm_raw.get("enabled", True)),
            mode=str(pm_raw.get("mode", "normal")),
            density=str(pm_raw.get("density", "normal")),
            expansion=float(pm_raw.get("expansion", 4.0)),
            show_mesh=bool(pm_raw.get("show_mesh", True)),
            rest_points=[
                (float(pt[0]), float(pt[1]))
                for pt in (pm_raw.get("rest_points") or [])
                if isinstance(pt, (list, tuple)) and len(pt) >= 2
            ],
            triangles=[
                (int(t[0]), int(t[1]), int(t[2]))
                for t in (pm_raw.get("triangles") or [])
                if isinstance(t, (list, tuple)) and len(t) == 3
            ],
            pins=[
                PuppetPin(
                    id=str(pn.get("id", "")),
                    rest_x=float(pn.get("rest_x", 0.0)),
                    rest_y=float(pn.get("rest_y", 0.0)),
                    x=float(pn.get("x", 0.0)),
                    y=float(pn.get("y", 0.0)),
                    rotation=float(pn.get("rotation", 0.0)),
                    depth=float(pn.get("depth", 0.0)),
                    bound_bone_id=pn.get("bound_bone_id"),
                )
                for pn in (pm_raw.get("pins") or [])
                if isinstance(pn, dict)
            ],
        )

    common = {
        "id": data["id"],
        "name": data["name"],
        "visible": data.get("visible", True),
        "locked": data.get("locked", False),
        "solo": bool(data.get("solo", False)),
        "clip_start_frame": int(data.get("clip_start_frame", 0)),
        "clip_end_frame": int(data.get("clip_end_frame", 0)),
        "chroma_key_enabled": bool(data.get("chroma_key_enabled", False)),
        "chroma_key_color": str(data.get("chroma_key_color", "#00B140")),
        "chroma_key_tolerance": float(data.get("chroma_key_tolerance", 0.28)),
        "chroma_key_softness": float(data.get("chroma_key_softness", 0.12)),
        "face_smooth": float(data.get("face_smooth", 0.0)),
        "face_brighten": float(data.get("face_brighten", 0.0)),
        "color_lut": str(data.get("color_lut", "none")),
        "color_exposure": float(data.get("color_exposure", 0.0)),
        "color_contrast": float(data.get("color_contrast", 0.0)),
        "color_saturation": float(data.get("color_saturation", 0.0)),
        "color_temperature": float(data.get("color_temperature", 0.0)),
        "color_highlights": float(data.get("color_highlights", 0.0)),
        "color_shadows": float(data.get("color_shadows", 0.0)),
        "color_brilliance": float(data.get("color_brilliance", 0.0)),
        "color_sharpen": float(data.get("color_sharpen", 0.0)),
        "color_clarity": float(data.get("color_clarity", 0.0)),
        "color_whites": float(data.get("color_whites", 0.0)),
        "color_blacks": float(data.get("color_blacks", 0.0)),
        "color_hue": float(data.get("color_hue", 0.0)),
        "color_fade": float(data.get("color_fade", 0.0)),
        "color_vignette": float(data.get("color_vignette", 0.0)),
        "color_grain": float(data.get("color_grain", 0.0)),
        "displacement_strength": float(data.get("displacement_strength", 0.0)),
        "repeat_mode": str(data.get("repeat_mode", "none")),
        "repeat_count": int(data.get("repeat_count", 8)),
        "repeat_radius": float(data.get("repeat_radius", 0.0)),
        "repeat_cols": int(data.get("repeat_cols", 3)),
        "repeat_rows": int(data.get("repeat_rows", 3)),
        "repeat_spacing_x": float(data.get("repeat_spacing_x", 160.0)),
        "repeat_spacing_y": float(data.get("repeat_spacing_y", 160.0)),
        "repeat_mirror_axis": str(data.get("repeat_mirror_axis", "x")),
        "label_color": str(data.get("label_color", "")),
        "tags": [str(t) for t in data.get("tags", [])],
        "origin_x": float(data.get("origin_x", 0.0)),
        "origin_y": float(data.get("origin_y", 0.0)),
        "bound_bone_id": data.get("bound_bone_id"),
        "mask_mode": str(data.get("mask_mode", "none")),
        "curver_layer_id": data.get("curver_layer_id"),
        "mesh_layer_id": data.get("mesh_layer_id"),
        "physics_mode": str(data.get("physics_mode", "none")),
        "physics_bounce": float(data.get("physics_bounce", 0.65)),
        "auto_scale_z": bool(data.get("auto_scale_z", False)),
        "extrude_3d_depth": float(data.get("extrude_3d_depth", 0.0)),
        "face_camera": bool(data.get("face_camera", False)),
        "face_camera_mode": str(data.get("face_camera_mode", "y_axis" if data.get("face_camera", False) else "none")),
        "blend_mode": str(data.get("blend_mode", "normal")),
        "layer_blur": float(data.get("layer_blur", 0.0)),
        "drop_shadow": bool(data.get("drop_shadow", False)),
        "shadow_offset": float(data.get("shadow_offset", 14.0)),
        "shadow_blur": float(data.get("shadow_blur", 12.0)),
        "shadow_color": str(data.get("shadow_color", "#000000")),
        "shadow_direction": float(data.get("shadow_direction", -45.0)),
        "shadow_opacity": float(data.get("shadow_opacity", 0.45)),
        "perspective_shadow": bool(data.get("perspective_shadow", False)),
        "perspective_shadow_blur": float(data.get("perspective_shadow_blur", 8.9)),
        "perspective_shadow_scale": float(data.get("perspective_shadow_scale", 1.0)),
        "perspective_shadow_shear": float(data.get("perspective_shadow_shear", 0.0)),
        "contact_shadow_enabled": bool(data.get("contact_shadow_enabled", False)),
        "contact_shadow_blur": float(data.get("contact_shadow_blur", 0.0)),
        "contact_shadow_opacity": float(data.get("contact_shadow_opacity", 0.38)),
        "contact_shadow_scale_x": float(data.get("contact_shadow_scale_x", 1.0)),
        "contact_shadow_scale_y": float(data.get("contact_shadow_scale_y", 0.25)),
        "contact_shadow_offset_x": float(data.get("contact_shadow_offset_x", 0.0)),
        "contact_shadow_offset_y": float(data.get("contact_shadow_offset_y", 6.0)),
        "contact_shadow_color": str(data.get("contact_shadow_color", "#000000")),
        "shading_enabled": bool(data.get("shading_enabled", False)),
        "shading_offset": float(data.get("shading_offset", 18.0)),
        "shading_blur": float(data.get("shading_blur", 10.0)),
        "shading_color": str(data.get("shading_color", "#000000")),
        "shading_direction": float(data.get("shading_direction", 315.0)),
        "shading_inverted": bool(data.get("shading_inverted", False)),
        "shading_contraction": float(data.get("shading_contraction", 0.0)),
        "outline_enabled": bool(data.get("outline_enabled", False)),
        "outline_width": float(data.get("outline_width", 5.0)),
        "outline_color": str(data.get("outline_color", "#FFFFFF")),
        "outline_opacity": float(data.get("outline_opacity", 1.0)),
        "fill_overlay_enabled": bool(data.get("fill_overlay_enabled", False)),
        "fill_overlay_color": str(data.get("fill_overlay_color", "#38BDF8")),
        "fill_overlay_opacity": float(data.get("fill_overlay_opacity", 0.70)),
        "fill_overlay_mode": str(data.get("fill_overlay_mode", "normal")),
        "gradient_overlay_enabled": bool(data.get("gradient_overlay_enabled", False)),
        "gradient_overlay_start": str(data.get("gradient_overlay_start", "#38BDF8")),
        "gradient_overlay_end": str(data.get("gradient_overlay_end", "#8B5CF6")),
        "gradient_overlay_angle": float(data.get("gradient_overlay_angle", 90.0)),
        "gradient_overlay_opacity": float(data.get("gradient_overlay_opacity", 0.65)),
        "outer_glow_enabled": bool(data.get("outer_glow_enabled", False)),
        "outer_glow_color": str(data.get("outer_glow_color", "#38BDF8")),
        "outer_glow_radius": float(data.get("outer_glow_radius", 18.0)),
        "outer_glow_intensity": float(data.get("outer_glow_intensity", 0.85)),
        "rim_light_enabled": bool(data.get("rim_light_enabled", False)),
        "rim_light_color": str(data.get("rim_light_color", "#FFF3B0")),
        "rim_light_angle": float(data.get("rim_light_angle", 135.0)),
        "rim_light_width": float(data.get("rim_light_width", 10.0)),
        "rim_light_blur": float(data.get("rim_light_blur", 8.0)),
        "rim_light_intensity": float(data.get("rim_light_intensity", 0.85)),
        "inner_glow_enabled": bool(data.get("inner_glow_enabled", False)),
        "inner_glow_color": str(data.get("inner_glow_color", "#FFFFFF")),
        "inner_glow_radius": float(data.get("inner_glow_radius", 12.0)),
        "inner_glow_intensity": float(data.get("inner_glow_intensity", 0.65)),
        "motion_blur": bool(data.get("motion_blur", False)),
        "wavy_noise": bool(data.get("wavy_noise", False)),
        "follow_path_layer_id": data.get("follow_path_layer_id"),
        "follow_path_rotate": bool(data.get("follow_path_rotate", True)),
        "clip_children": bool(data.get("clip_children", False)),
        "matte_layer_id": data.get("matte_layer_id"),
        "matte_mode": str(data.get("matte_mode", "none")),
        "mask_strokes": [
            (
                float(s[0]),
                float(s[1]),
                float(s[2]),
                bool(s[3]),
                float(s[4]) if len(s) > 4 else 0.0,
                float(s[5]) if len(s) > 5 else 1.0,
            )
            for s in (data.get("mask_strokes") or [])
            if isinstance(s, (list, tuple)) and len(s) >= 4
        ],
        "animated_layer_order": bool(data.get("animated_layer_order", False)),
        "layer_order_track": (
            _track_from_dict(data["layer_order_track"])
            if "layer_order_track" in data
            else KeyframeTrack("layer_order", "")
        ),
        "tracks": {k: _track_from_dict(v) for k, v in data.get("tracks", {}).items()},
        "motion_handles": {
            int(k): (float(v[0]), float(v[1]), float(v[2]), float(v[3]))
            for k, v in data.get("motion_handles", {}).items()
            if isinstance(v, (list, tuple)) and len(v) == 4
        },
        "motion_timing": {
            int(k): float(v)
            for k, v in data.get("motion_timing", {}).items()
        },
        "orient_to_motion_path": bool(data.get("orient_to_motion_path", False)),
        "orient_angle_offset": float(data.get("orient_angle_offset", 0.0)),
        "puppet_mesh": puppet_mesh_obj,
        "children": [_layer_from_dict(c) for c in data.get("children", [])],
    }
    for _fn, _caster, _default in _EXTRA_LAYER_FIELDS:
        if _fn in data:
            common[_fn] = _caster(data[_fn])

    if ltype == LayerType.VECTOR:
        paths = []
        for pd in data.get("paths", []):
            sd = pd.get("style", {})
            style = ShapeStyle(
                fill_color=sd.get("fill_color", "#4FC3F7"),
                fill_enabled=sd.get("fill_enabled", True),
                stroke_color=sd.get("stroke_color", "#1A1A2E"),
                stroke_width=float(sd.get("stroke_width", 3.0)),
                stroke_enabled=sd.get("stroke_enabled", True),
                stroke_cap=str(sd.get("stroke_cap", "round")),
                stroke_join=str(sd.get("stroke_join", "round")),
                stroke_dashed=bool(sd.get("stroke_dashed", False)),
                extra_strokes=[dict(es) for es in sd.get("extra_strokes", []) if isinstance(es, dict)],
                opacity=float(sd.get("opacity", 1.0)),
                glow_enabled=bool(sd.get("glow_enabled", False)),
                glow_color=sd.get("glow_color", "#83D9FF"),
                glow_width=float(sd.get("glow_width", 10.0)),
                glow_blur=float(sd.get("glow_blur", 16.0)),
                glow_intensity=float(sd.get("glow_intensity", 1.0)),
                glow_spread=float(sd.get("glow_spread", 0.0)),
                halo_only=bool(sd.get("halo_only", False)),
                shadow_enabled=bool(sd.get("shadow_enabled", False)),
                shadow_color=sd.get("shadow_color", "#000000"),
                shadow_offset_x=float(sd.get("shadow_offset_x", 6.0)),
                shadow_offset_y=float(sd.get("shadow_offset_y", 6.0)),
                drift_color=str(sd.get("drift_color", "#FF7043")),
                brush_preset=str(sd.get("brush_preset", "ink")),
                fill_brush_preset=str(sd.get("fill_brush_preset", "none")),
                gradient_enabled=bool(sd.get("gradient_enabled", False)),
                gradient_color2=str(sd.get("gradient_color2", "#1E88E5")),
                gradient_angle=float(sd.get("gradient_angle", 90.0)),
                gradient_type=str(sd.get("gradient_type", "linear")),
                gradient_stops=[
                    (float(item[0]), str(item[1]))
                    for item in sd.get("gradient_stops", [])
                    if isinstance(item, (list, tuple)) and len(item) >= 2
                ],
                gradient_p1=(
                    (float(sd["gradient_p1"][0]), float(sd["gradient_p1"][1]))
                    if isinstance(sd.get("gradient_p1"), (list, tuple)) and len(sd["gradient_p1"]) >= 2
                    else None
                ),
                gradient_p2=(
                    (float(sd["gradient_p2"][0]), float(sd["gradient_p2"][1]))
                    if isinstance(sd.get("gradient_p2"), (list, tuple)) and len(sd["gradient_p2"]) >= 2
                    else None
                ),
                soft_edge=float(sd.get("soft_edge", 0.0)),
                texture_path=str(sd.get("texture_path", "")),
                texture_repeat=str(sd.get("texture_repeat", "tile")),
                texture_scale=float(sd.get("texture_scale", 1.0)),
                texture_rotation=float(sd.get("texture_rotation", 0.0)),
                **{
                    _fn: _caster(sd[_fn])
                    for _fn, _caster, _default in _EXTRA_STYLE_FIELDS
                    if _fn in sd and sd[_fn] is not None
                },
            )
            paths.append(
                VectorPath(
                    id=pd["id"],
                    name=pd.get("name", "Shape"),
                    closed=pd.get("closed", True),
                    liquid_op=str(pd.get("liquid_op", "combine")),
                    hidden_edges=[int(x) for x in pd.get("hidden_edges", [])],
                    triangles=[tuple(int(x) for x in t) for t in pd.get("triangles", []) if len(t) == 3],
                    rest_points=[Vec2(float(rp[0]), float(rp[1])) for rp in pd.get("rest_points", []) if len(rp) >= 2],
                    start_frame=int(pd.get("start_frame", 0)),
                    style=style,
                    points=[_point_from_dict(pt) for pt in pd.get("points", [])],
                )
            )
        return VectorLayer(
            **common,
            paths=paths,
            point_tracks={k: _track_from_dict(v) for k, v in data.get("point_tracks", {}).items()},
            liquid_shapes_enabled=bool(data.get("liquid_shapes_enabled", False)),
            curver_enabled=bool(data.get("curver_enabled", False)),
            compressible_curver=bool(data.get("compressible_curver", True)),
            curver_width=float(data.get("curver_width", 140.0)),
            mesh_enabled=bool(data.get("mesh_enabled", False)),
            animated_shape_order=bool(data.get("animated_shape_order", False)),
            gap_filling=bool(data.get("gap_filling", False)),
            antialiasing=bool(data.get("antialiasing", True)),
            frame_dependent_warping=bool(data.get("frame_dependent_warping", False)),
            vector_3d_mode=str(data.get("vector_3d_mode", "none")),
            vector_3d_depth=float(data.get("vector_3d_depth", 28.0)),
            backdrop_blur=float(data.get("backdrop_blur", 0.0)),
        )
    if ltype == LayerType.IMAGE:
        cr = data.get("crop_rect")
        crop_rect = (float(cr[0]), float(cr[1]), float(cr[2]), float(cr[3])) if isinstance(cr, (list, tuple)) and len(cr) == 4 else None
        return ImageLayer(
            **common,
            image_path=data.get("image_path", ""),
            width=float(data.get("width", 0.0)),
            height=float(data.get("height", 0.0)),
            crop_rect=crop_rect,
            warp_using_bones=bool(data.get("warp_using_bones", True)),
            nearest_neighbor=bool(data.get("nearest_neighbor", False)),
            higher_quality_rendering=bool(data.get("higher_quality_rendering", False)),
            unwrapped=bool(data.get("unwrapped", False)),
            premultiplied_alpha=bool(data.get("premultiplied_alpha", False)),
            toon_effect=bool(data.get("toon_effect", False)),
            toon_edge_level=int(data.get("toon_edge_level", 216)),
            toon_gray_level=int(data.get("toon_gray_level", 96)),
            toon_black_level=int(data.get("toon_black_level", 32)),
            toon_saturation=int(data.get("toon_saturation", 60)),
            **{
                _fn: _caster(data.get(_fn, _default))
                for _fn, _caster, _default in _EXTRA_IMAGE_FIELDS
            },
            toon_lightness=int(data.get("toon_lightness", 0)),
            toon_quantization=int(data.get("toon_quantization", 6)),
        )
    if ltype == LayerType.BONE:
        bones = [
            Bone(
                id=bd["id"],
                name=bd["name"],
                parent_id=bd.get("parent_id"),
                position=Vec2(*bd.get("position", [0.0, 0.0])),
                angle=float(bd.get("angle", 0.0)),
                length=float(bd.get("length", 80.0)),
                strength=float(bd.get("strength", -1.0)),
                min_angle=bd.get("min_angle"),
                max_angle=bd.get("max_angle"),
                color=bd.get("color", "#FFB74D"),
                dynamics_enabled=bool(bd.get("dynamics_enabled", False)),
                dyn_angle_enabled=bool(bd.get("dyn_angle_enabled", True)),
                dyn_pos_enabled=bool(bd.get("dyn_pos_enabled", False)),
                dyn_scale_enabled=bool(bd.get("dyn_scale_enabled", False)),
                torque_force=float(bd.get("torque_force", 2.0)),
                spring_force=float(bd.get("spring_force", 2.0)),
                damping_force=float(bd.get("damping_force", 1.0)),
                weight=float(bd.get("weight", 1.0)),
                pos_torque_force=float(bd.get("pos_torque_force", 2.0)),
                pos_spring_force=float(bd.get("pos_spring_force", 2.0)),
                pos_damping_force=float(bd.get("pos_damping_force", 1.0)),
                pos_weight=float(bd.get("pos_weight", 1.0)),
                scale_torque_force=float(bd.get("scale_torque_force", 2.0)),
                scale_spring_force=float(bd.get("scale_spring_force", 2.0)),
                scale_damping_force=float(bd.get("scale_damping_force", 1.0)),
                scale_weight=float(bd.get("scale_weight", 1.0)),
                gravity=float(bd.get("gravity", 1.0)),
                wind_strength=float(bd.get("wind_strength", 0.0)),
                wind_direction=float(bd.get("wind_direction", 0.0)),
                angle_control_bone_id=bd.get("angle_control_bone_id"),
                angle_control_scale=float(bd.get("angle_control_scale", 1.0)),
                angle_control_delay=float(bd.get("angle_control_delay", 0.0)),
                **{
                    _fn: _caster(bd[_fn])
                    for _fn, _caster, _default in _EXTRA_BONE_FIELDS
                    if _fn in bd and bd[_fn] is not None
                },
                offset_x=float(bd.get("offset_x", 0.0)),
                offset_y=float(bd.get("offset_y", 0.0)),
                squash_stretch=bool(bd.get("squash_stretch", False)),
                ignored_by_ik=bool(bd.get("ignored_by_ik", False)),
                arc_ik=bool(bd.get("arc_ik", False)),
                max_ik_stretch=float(bd.get("max_ik_stretch", 1.0)),
                ik_bend_dir=int(bd.get("ik_bend_dir", 0)),
                shy=bool(bd.get("shy", False)),
                is_pin=bool(bd.get("is_pin", False)),
                independent_angle=bool(bd.get("independent_angle", False)),
                target_bone_id=bd.get("target_bone_id"),
                vitruvian_group=str(bd.get("vitruvian_group", "")),
            )
            for bd in data.get("bones", [])
        ]
        return BoneLayer(
            **common,
            bones=bones,
            bone_tracks={k: _track_from_dict(v) for k, v in data.get("bone_tracks", {}).items()},
            smart_actions=[
                SmartBoneAction(
                    id=sad.get("id", ""),
                    name=sad.get("name", "Smart Action"),
                    bone_id=sad.get("bone_id", ""),
                    min_angle=float(sad.get("min_angle", -90.0)),
                    max_angle=float(sad.get("max_angle", 90.0)),
                    target_type=sad.get("target_type", "switch"),
                    target_id=sad.get("target_id", ""),
                    prop_name=sad.get("prop_name", ""),
                    val_min=float(sad.get("val_min", 0.0)),
                    val_max=float(sad.get("val_max", 0.0)),
                    switch_ids=list(sad.get("switch_ids", [])),
                    point_deltas={
                        lid: {k: [float(v[0]), float(v[1])] for k, v in pm.items()}
                        for lid, pm in sad.get("point_deltas", {}).items()
                    },
                    layer_prop_deltas={
                        lid: {str(k): float(v) for k, v in pmap.items()}
                        for lid, pmap in sad.get("layer_prop_deltas", {}).items()
                    },
                    switch_deltas=dict(sad.get("switch_deltas", {})),
                    action_layer_tracks={
                        lid: {k: _track_from_dict(tv) for k, tv in tm.items()}
                        for lid, tm in sad.get("action_layer_tracks", {}).items()
                    },
                    action_switch_tracks={
                        sid: _track_from_dict(tv)
                        for sid, tv in sad.get("action_switch_tracks", {}).items()
                    },
                    action_bone_tracks={
                        k: _track_from_dict(tv)
                        for k, tv in sad.get("action_bone_tracks", {}).items()
                    },
                    action_point_tracks={
                        lid: {k: _track_from_dict(tv) for k, tv in tm.items()}
                        for lid, tm in sad.get("action_point_tracks", {}).items()
                    },
                    bone_angle_deltas={
                        str(k): float(v)
                        for k, v in sad.get("bone_angle_deltas", {}).items()
                    },
                )
                for sad in data.get("smart_actions", [])
            ],
            camera_turn_bone_id=data.get("camera_turn_bone_id"),
            camera_turn_sensitivity=float(data.get("camera_turn_sensitivity", 1.0)),
            force_enabled=bool(data.get("force_enabled", False)),
            binding_mode=str(data.get("binding_mode", "flexible")),
            allow_nested_control=bool(data.get("allow_nested_control", True)),
            action_clips=list(data.get("action_clips", [])),
        )
    if ltype == LayerType.SWITCH:
        act = data.get("active_child_track")
        return SwitchLayer(
            **common,
            active_child_track=_track_from_dict(act) if act else KeyframeTrack("active_child", ""),
            angle_switch_enabled=bool(data.get("angle_switch_enabled", False)),
            angle_switch_mirror=bool(data.get("angle_switch_mirror", True)),
        )
    if ltype == LayerType.MESH3D:
        return Mesh3DLayer(
            **common,
            obj_path=str(data.get("obj_path", "")),
            vertices=[(float(v[0]), float(v[1]), float(v[2])) for v in data.get("vertices", [])],
            faces=[[int(i) for i in f] for f in data.get("faces", [])],
            face_color=str(data.get("face_color", "#90CAF9")),
            face_colors=[str(c) for c in data.get("face_colors", [])],
            material_preset=str(data.get("material_preset", "plastic")),
            roughness=float(data.get("roughness", 0.35)),
            metallic=float(data.get("metallic", 0.0)),
            light_azimuth=float(data.get("light_azimuth", 35.0)),
            light_elevation=float(data.get("light_elevation", 55.0)),
            cast_shadow=bool(data.get("cast_shadow", False)),
            map_art_path=str(data.get("map_art_path", "")),
        )
    if ltype == LayerType.REFERENCE:
        return ReferenceLayer(
            **common,
            source_layer_id=data.get("source_layer_id"),
        )
    if ltype == LayerType.PATCH:
        return PatchLayer(
            **common,
            target_layer_id=data.get("target_layer_id"),
            patch_radius=float(data.get("patch_radius", 24.0)),
        )
    if ltype == LayerType.FILTER:
        return FilterLayer(**common)
    if ltype == LayerType.LIGHT:
        return LightLayer(
            **common,
            light_style=str(data.get("light_style", "spotlight")),
            light_x=float(data.get("light_x", 480.0)),
            light_y=float(data.get("light_y", 360.0)),
            light_z=float(data.get("light_z", 120.0)),
            volumetric_rays=int(data.get("volumetric_rays", 7)),
            light_color=str(data.get("light_color", "#FFB74D")),
            ambient_color=str(data.get("ambient_color", "#0A102A")),
            ambient_darkness=float(data.get("ambient_darkness", 0.78)),
            radius=float(data.get("radius", 280.0)),
            softness=float(data.get("softness", 0.65)),
            intensity=float(data.get("intensity", 0.85)),
            cone_angle=float(data.get("cone_angle", 120.0)),
            direction_deg=float(data.get("direction_deg", 0.0)),
            flicker=float(data.get("flicker", 0.15)),
            edge_blur=float(data.get("edge_blur", 18.0)),
        )
    if ltype == LayerType.WIND:
        return WindLayer(
            **common,
            wind_angle=float(data.get("wind_angle", 0.0)),
            wind_strength=float(data.get("wind_strength", 65.0)),
            wind_radius=float(data.get("wind_radius", 280.0)),
            global_wind=bool(data.get("global_wind", False)),
            turbulence=float(data.get("turbulence", 35.0)),
            frequency=float(data.get("frequency", 18.0)),
            stream_count=int(data.get("stream_count", 8)),
            wind_random=float(data.get("wind_random", 0.0)),
            wind_curve=float(data.get("wind_curve", 35.0)),
            wind_pattern=str(data.get("wind_pattern", "flow") or "flow"),
            show_wind_fx=bool(data.get("show_wind_fx", True)),
            wind_color=str(data.get("wind_color", "#7DD3FC")),
        )
    if ltype == LayerType.TEXT:
        txt_common = dict(common)
        txt_common["outline_color"] = str(data.get("outline_color", "#1A1A2E"))
        txt_common["outline_width"] = float(data.get("outline_width", 4.0))
        return TextLayer(
            **txt_common,
            text=str(data.get("text", "សួស្តី!")),
            font_family=str(data.get("font_family", "Khmer OS")),
            font_size=float(data.get("font_size", 46.0)),
            align=str(data.get("align", "left")),
            bold=bool(data.get("bold", True)),
            italic=bool(data.get("italic", False)),
            text_color=str(data.get("text_color", "#FFFFFF")),
            line_spacing=float(data.get("line_spacing", 1.2)),
            letter_spacing=float(data.get("letter_spacing", 0.0)),
            gradient_enabled=bool(data.get("gradient_enabled", False)),
            gradient_color_end=str(data.get("gradient_color_end", "#38BDF8")),
            gradient_angle=float(data.get("gradient_angle", 0.0)),
            motion_mode=str(data.get("motion_mode", "typing")),
            typing_start_frame=int(data.get("typing_start_frame", 0)),
            end_frame=int(data.get("end_frame", -1)),
            typing_speed=float(data.get("typing_speed", 0.5)),
            show_cursor=bool(data.get("show_cursor", True)),
            anchor_mode=str(data.get("anchor_mode", "top")),
            max_width=float(data.get("max_width", 0.0)),
            box_enabled=bool(data.get("box_enabled", False)),
            box_color=str(data.get("box_color", "#0F172A")),
            box_alpha=int(data.get("box_alpha", 215)),
            box_radius=float(data.get("box_radius", 12.0)),
            box_padding=float(data.get("box_padding", 14.0)),
            box_border_color=str(data.get("box_border_color", "#38BDF8")),
            box_border_width=float(data.get("box_border_width", 1.8)),
            box_style=str(data.get("box_style", "solid")),
            text_style_preset=str(data.get("text_style_preset", "none")),
            text_extrude_color=str(data.get("text_extrude_color", "")),
            text_glow_color=str(data.get("text_glow_color", "")),
            text_glow_radius=float(data.get("text_glow_radius", 0.0)),
            text_rgb_split=float(data.get("text_rgb_split", 0.0)),
            text_hollow=bool(data.get("text_hollow", False)),
            text_path_layer_id=data.get("text_path_layer_id"),
            path_offset=float(data.get("path_offset", 0.0)),
        )
    if ltype == LayerType.PARTICLE:
        return ParticleLayer(
            **common,
            particle_preset=str(data.get("particle_preset", "rain")),
            seed=int(data.get("seed", 0)),
            particle_count=int(data.get("particle_count", 60)),
            lifetime=float(data.get("lifetime", 48.0)),
            velocity=float(data.get("velocity", 12.0)),
            spread=float(data.get("spread", 35.0)),
            direction=float(data.get("direction", 90.0)),
            gravity=float(data.get("gravity", 0.25)),
            particle_size=float(data.get("particle_size", 6.0)),
            color_start=str(data.get("color_start", "#81D4FA")),
            color_end=str(data.get("color_end", "#E1F5FE")),
            emitter_width=float(data.get("emitter_width", 1280.0)),
            emitter_height=float(data.get("emitter_height", 0.0)),
            emitter_depth=float(data.get("emitter_depth", 0.25)),
            particles_on=bool(data.get("particles_on", True)),
            velocity_spread=float(data.get("velocity_spread", 0.25)),
            damping=float(data.get("damping", 0.0)),
            accel_angle=float(data.get("accel_angle", 90.0)),
            orient_particles=bool(data.get("orient_particles", False)),
            evenly_spaced=bool(data.get("evenly_spaced", False)),
            on_at_start=bool(data.get("on_at_start", True)),
            full_speed_start=bool(data.get("full_speed_start", True)),
            static_mode=bool(data.get("static_mode", False)),
            tile_mode=bool(data.get("tile_mode", False)),
            tile_margin=float(data.get("tile_margin", 0.0)),
            depth_sort=bool(data.get("depth_sort", True)),
            z_spread=float(data.get("z_spread", 0.0)),
            randomize_phase=bool(data.get("randomize_phase", False)),
        )
    if ltype == LayerType.SUBTITLE:
        return SubtitleLayer(
            **common,
            width=float(data.get("width", 960.0)),
            height=float(data.get("height", 72.0)),
            font_family=str(data.get("font_family", "Khmer OS Battambang")),
            font_size=float(data.get("font_size", 24.0)),
            text_color=str(data.get("text_color", "#FFFFFF")),
            bg_color=str(data.get("bg_color", "#111111")),
            bg_alpha=int(data.get("bg_alpha", 195)),
        )
    if ltype == LayerType.AUDIO_VISUALIZER:
        return AudioVisualizerLayer(
            **common,
            audio_path=str(data.get("audio_path", "")),
            vis_style=str(data.get("vis_style", "circle")),
            bar_count=int(data.get("bar_count", 64)),
            radius=float(data.get("radius", 130.0)),
            bar_width=float(data.get("bar_width", 6.0)),
            bar_height=float(data.get("bar_height", 110.0)),
            sensitivity=float(data.get("sensitivity", 1.4)),
            smoothing=float(data.get("smoothing", 0.45)),
            color=str(data.get("color", "#FFFFFF")),
            color2=str(data.get("color2", "#38BDF8")),
            gradient_enabled=bool(data.get("gradient_enabled", True)),
            glow_enabled=bool(data.get("glow_enabled", True)),
            mirror_symmetry=bool(data.get("mirror_symmetry", True)),
            rotation_speed=float(data.get("rotation_speed", 0.0)),
            start_frame=int(data.get("start_frame", 0)),
            audio_track_id=str(data.get("audio_track_id", "")),
            show_time_on_canvas=bool(data.get("show_time_on_canvas", False)),
            bone_bindings=list(data.get("bone_bindings", [])),
            spectrum_frames=[[float(x) for x in row] for row in data.get("spectrum_frames", [])],
        )
    if ltype == LayerType.VIDEO:
        return VideoLayer(
            **common,
            video_path=str(data.get("video_path", "")),
            width=float(data.get("width", 1280.0)),
            height=float(data.get("height", 720.0)),
            start_frame=int(data.get("start_frame", 0)),
            source_start_frame=int(data.get("source_start_frame", 0)),
            fps=float(data.get("fps", 24.0)),
            duration_frames=int(data.get("duration_frames", 0)),
            loop=bool(data.get("loop", False)),
        )
    return GroupLayer(
        **common,
        physics_enabled=bool(data.get("physics_enabled", False)),
        physics_gravity=float(data.get("physics_gravity", 0.65)),
    )


def get_projects_root() -> Path:
    """Return the workspace 'projects' root folder, creating it if needed."""
    root = Path(__file__).resolve().parent.parent.parent.parent / "projects"
    root.mkdir(parents=True, exist_ok=True)
    return root


def sanitize_project_folder_name(title: str) -> str:
    """Sanitize a project title into a safe folder/file name."""
    cleaned = re.sub(r'[<>:"/\\|?*]+', "_", (title or "").strip()).strip(". ")
    return cleaned or "Untitled_Project"


def get_project_folder(title: str, root: Path | None = None) -> Path:
    """Return projects/<project_title>/ folder path."""
    base = root if root is not None else get_projects_root()
    return base / sanitize_project_folder_name(title)


def get_default_project_file(title: str, root: Path | None = None) -> Path:
    """Return projects/<project_title>/<project_title>.anim path."""
    safe = sanitize_project_folder_name(title)
    return get_project_folder(safe, root) / f"{safe}.anim"


def list_project_folders(root: Path | None = None) -> list[Path]:
    """List all project folders inside the projects/ directory."""
    base = root if root is not None else get_projects_root()
    if not base.exists():
        return []
    return sorted((p for p in base.iterdir() if p.is_dir()), key=lambda p: p.name.lower())


PROJECT_ASSET_SUBDIRS: tuple[str, ...] = ("voice", "mp3", "video", "images")


def ensure_project_workspace(
    title: str,
    root: Path | None = None,
    folder: Path | None = None,
) -> Path:
    """Ensure projects/<title>/ and its voice/, mp3/, video/, images/ subfolders exist."""
    proj_dir = folder if folder is not None else get_project_folder(title, root)
    proj_dir.mkdir(parents=True, exist_ok=True)
    for sub in PROJECT_ASSET_SUBDIRS:
        (proj_dir / sub).mkdir(parents=True, exist_ok=True)
    return proj_dir


def get_project_asset_dir(
    title: str,
    kind: str = "voice",
    root: Path | None = None,
    folder: Path | None = None,
) -> Path:
    """Return projects/<title>/<kind>/ (voice, mp3, video, images), creating folders if needed."""
    proj_dir = ensure_project_workspace(title, root=root, folder=folder)
    k = (kind or "voice").strip().lower()
    mapping = {
        "voice": "voice",
        "voices": "voice",
        "tts": "voice",
        "mp3": "mp3",
        "audio": "mp3",
        "bgm": "mp3",
        "music": "mp3",
        "sfx": "mp3",
        "video": "video",
        "videos": "video",
        "export": "video",
        "exports": "video",
        "render": "video",
        "images": "images",
        "image": "images",
        "img": "images",
        "textures": "images",
    }
    sub = mapping.get(k, "images")
    out = proj_dir / sub
    out.mkdir(parents=True, exist_ok=True)
    return out


def save_project_to_title_folder(doc: Document, root: Path | None = None) -> Path:
    """Save a Document into projects/<project_title>/<project_title>.anim with asset folders."""
    ensure_project_workspace(doc.name, root=root)
    target = get_default_project_file(doc.name, root)
    save_project(doc, target)
    return target


def get_library_root() -> Path:
    """Return workspace 'library' root folder, creating it if needed."""
    lib_root = Path(__file__).resolve().parent.parent.parent.parent / "library"
    lib_root.mkdir(parents=True, exist_ok=True)
    return lib_root


def list_library_folders(root: Path | None = None) -> list[Path]:
    """Return all folders and subfolders inside library/ sorted by relative path."""
    base = root if root is not None else get_library_root()
    if not base.exists():
        return []
    folders = [p for p in base.rglob("*") if p.is_dir()]
    return sorted(folders, key=lambda p: p.relative_to(base).as_posix().lower())


def list_all_library_anim_files(root: Path | None = None) -> list[Path]:
    """Return all .anim files anywhere inside library/."""
    base = root if root is not None else get_library_root()
    if not base.exists():
        return []
    return sorted(base.rglob("*.anim"), key=lambda p: p.relative_to(base).as_posix().lower())


def get_library_category_dir(category: str = "characters") -> Path:
    """Return workspace 'library/<category>' folder, creating it if needed."""
    safe_cat = sanitize_project_folder_name(category).lower()
    if safe_cat not in ("characters", "scenery", "props"):
        safe_cat = "characters"
    lib_dir = Path(__file__).resolve().parent.parent.parent.parent / "library" / safe_cat
    lib_dir.mkdir(parents=True, exist_ok=True)
    return lib_dir


def get_character_library_dir() -> Path:
    """Return the workspace 'library/characters' folder, creating it if needed."""
    return get_library_category_dir("characters")


def save_asset_to_library(
    layer: Layer,
    category: str = "characters",
    width: int = 1280,
    height: int = 720,
    fps: int = 24,
    lib_dir: Path | None = None,
) -> Path:
    """Save any character, scenery, or prop Layer as a reusable .anim file in library/<category>/."""
    import copy

    base = lib_dir if lib_dir is not None else get_library_category_dir(category)
    base.mkdir(parents=True, exist_ok=True)
    safe = sanitize_project_folder_name(layer.name)
    target = base / f"{safe}.anim"
    cdoc = Document(name=layer.name, width=width, height=height, fps=fps)
    cdoc.layers.append(copy.deepcopy(layer))
    save_project(cdoc, target)
    return target


def save_character_to_library(
    layer: Layer,
    width: int = 1280,
    height: int = 720,
    fps: int = 24,
    lib_dir: Path | None = None,
) -> Path:
    """Save a character/rig Layer as a reusable .anim file in library/characters/."""
    return save_asset_to_library(layer, category="characters", width=width, height=height, fps=fps, lib_dir=lib_dir)


def list_library_assets(category: str = "characters", lib_dir: Path | None = None) -> list[Path]:
    """Return all saved .anim files inside library/<category>/."""
    base = lib_dir if lib_dir is not None else get_library_category_dir(category)
    if not base.exists():
        return []
    files = list(base.glob("*.anim")) + list(base.glob("*/*.anim"))
    return sorted(files, key=lambda p: p.stem.lower())


def list_library_characters(lib_dir: Path | None = None) -> list[Path]:
    """Return all saved character .anim files inside library/characters/."""
    return list_library_assets("characters", lib_dir=lib_dir)


def vector_layer_to_svg(layer: VectorLayer, width: int = 1280, height: int = 720) -> str:
    """Serialize a *VectorLayer* into a standalone W3C SVG document string."""
    import xml.sax.saxutils as saxutils

    def _path_d(vp: VectorPath) -> str:
        pts = vp.points
        if not pts:
            return ""
        parts = [f"M {pts[0].pos.x:.3f} {pts[0].pos.y:.3f}"]
        cnt = len(pts)
        lim = cnt if vp.closed else cnt - 1
        for i in range(lim):
            j = (i + 1) % cnt
            p0, p1 = pts[i], pts[j]
            if p0.handle_out is not None or p1.handle_in is not None:
                c1 = p0.handle_out if p0.handle_out is not None else p0.pos
                c2 = p1.handle_in if p1.handle_in is not None else p1.pos
                parts.append(
                    f"C {c1.x:.3f} {c1.y:.3f}, {c2.x:.3f} {c2.y:.3f}, {p1.pos.x:.3f} {p1.pos.y:.3f}"
                )
            else:
                parts.append(f"L {p1.pos.x:.3f} {p1.pos.y:.3f}")
        if vp.closed:
            parts.append("Z")
        return " ".join(parts)

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{int(width)}" height="{int(height)}" viewBox="0 0 {int(width)} {int(height)}">',
        f'  <g id="{saxutils.escape(str(layer.id))}" data-name="{saxutils.escape(str(layer.name))}">',
    ]
    def _svg_paint(attr_name: str, raw_col: str, enabled: bool) -> str:
        if not enabled:
            return f'{attr_name}="none"'
        s = str(raw_col or "").strip()
        if s.startswith("#") and len(s) == 9:
            try:
                a = int(s[1:3], 16) / 255.0
                return f'{attr_name}="{saxutils.escape("#" + s[3:9])}" {attr_name}-opacity="{a:.3f}"'
            except ValueError:
                pass
        return f'{attr_name}="{saxutils.escape(s)}"'

    for vp in layer.paths:
        d_str = _path_d(vp)
        if not d_str:
            continue
        st = vp.style
        fill_attr = _svg_paint("fill", st.fill_color, bool(st.fill_enabled))
        stroke_attr = _svg_paint("stroke", st.stroke_color, bool(st.stroke_enabled))
        sw = f"{float(st.stroke_width):.2f}" if st.stroke_enabled else "0"
        op = f"{float(st.opacity):.3f}"
        lines.append(
            f'    <path id="{saxutils.escape(str(vp.id))}" d="{d_str}" {fill_attr} '
            f'{stroke_attr} stroke-width="{sw}" opacity="{op}"/>'
        )
    lines.append("  </g>")
    lines.append("</svg>")
    return "\n".join(lines)


def _write_layer_to_zip(
    layer: Layer,
    doc_w: int,
    doc_h: int,
    zf,
    seen_ids: set[str],
) -> dict:
    """Write *layer* as `layers/<id>.json` (and `layers/<id>.svg` for VectorLayers) inside *zf*."""
    d = _layer_to_dict(layer)
    children_objs = getattr(layer, "children", None) or []
    if children_objs and isinstance(d.get("children"), list):
        d["children"] = [
            _write_layer_to_zip(ch, doc_w, doc_h, zf, seen_ids)
            for ch in children_objs
        ]
    lid = str(layer.id)
    if lid in seen_ids:
        lid = f"{lid}_{len(seen_ids)}"
    seen_ids.add(lid)
    json_ref = f"layers/{lid}.json"
    zf.writestr(json_ref, json.dumps(d, separators=(",", ":")).encode("utf-8"))
    if isinstance(layer, VectorLayer):
        svg_ref = f"layers/{lid}.svg"
        zf.writestr(svg_ref, vector_layer_to_svg(layer, doc_w, doc_h).encode("utf-8"))
    return {"$ref": json_ref, "id": layer.id, "name": layer.name, "type": type(layer).__name__}


def _resolve_layer_refs(layer_dicts: list[dict], zf) -> list[dict]:
    """Recursively resolve `{"$ref": "layers/<id>.json"}` stubs from *zf*."""
    resolved: list[dict] = []
    for ld in layer_dicts:
        if isinstance(ld, dict) and "$ref" in ld:
            raw = json.loads(zf.read(ld["$ref"]).decode("utf-8"))
        else:
            raw = ld
        if isinstance(raw, dict) and isinstance(raw.get("children"), list):
            raw["children"] = _resolve_layer_refs(raw["children"], zf)
        resolved.append(raw)
    return resolved


def save_project(doc: Document, path: str | Path, preview_bytes: bytes | None = None) -> None:
    """Atomically serialize a Document to a compressed .anim ZIP (project.json + 1 SVG/JSON per layer + preview.jpg)."""
    import os
    import tempfile
    import zipfile

    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    if preview_bytes is None:
        sib_cover = out.parent / "cover.png"
        if sib_cover.is_file():
            preview_bytes = sib_cover.read_bytes()

    fd, tmp_name = tempfile.mkstemp(dir=str(out.parent), prefix=f".{out.stem}_", suffix=".tmp")
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        seen_ids: set[str] = set()
        with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            layer_refs = [
                _write_layer_to_zip(layer, int(doc.width), int(doc.height), zf, seen_ids)
                for layer in doc.layers
            ]
            payload = {
                "version": "2.0",
                "id": doc.id,
                "name": doc.name,
                "width": doc.width,
                "height": doc.height,
                "fps": doc.fps,
                "total_frames": doc.total_frames,
                "background_color": doc.background_color,
                "camera_tracks": {k: _track_to_dict(v) for k, v in doc.camera_tracks.items()},
                "lighting_tracks": {k: _track_to_dict(v) for k, v in doc.lighting_tracks.items()},
                "layer_order_track": _track_to_dict(doc.layer_order_track),
                "markers": {str(k): v for k, v in doc.markers.items()},
                "subtitles": [[int(s[0]), int(s[1]), str(s[2])] for s in getattr(doc, "subtitles", [])],
                "subtitle_speakers": {str(k): str(v) for k, v in getattr(doc, "subtitle_speakers", {}).items()},
                "subtitle_switches": {str(k): str(v) for k, v in getattr(doc, "subtitle_switches", {}).items()},
                "subtitle_voices": {str(k): str(v) for k, v in getattr(doc, "subtitle_voices", {}).items()},
                "beat_frames": [int(f) for f in getattr(doc, "beat_frames", [])],
                "dof_enabled": doc.dof_enabled,
                "dof_focus_z": doc.dof_focus_z,
                "dof_range": doc.dof_range,
                "video_volume": doc.video_volume,
                "voice_volume": doc.voice_volume,
                "bg_volume": doc.bg_volume,
                "sfx_volume": doc.sfx_volume,
                "audio_tracks": [
                    {
                        "id": a.id,
                        "name": a.name,
                        "file_path": a.file_path,
                        "start_frame": a.start_frame,
                        "volume": a.volume,
                        "pan": a.pan,
                        "waveform_peaks": a.waveform_peaks,
                        "category": getattr(a, "category", "voice"),
                        "character_id": str(getattr(a, "character_id", "")),
                    }
                    for a in doc.audio_tracks
                ],
                "layers": layer_refs,
            }
            zf.writestr("project.json", json.dumps(payload, separators=(",", ":")).encode("utf-8"))
            if preview_bytes is not None:
                zf.writestr("preview.jpg", preview_bytes)
        os.replace(tmp_path, out)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def load_project(path: str | Path) -> Document:
    """Load a Document from a .anim file (ZIP package with per-layer SVG/JSON or legacy plain JSON)."""
    import zipfile
    p = Path(path)
    if zipfile.is_zipfile(p):
        with zipfile.ZipFile(p, "r") as zf:
            pname = "project.json" if "project.json" in zf.namelist() else next(n for n in zf.namelist() if n.endswith(".json"))
            data = json.loads(zf.read(pname).decode("utf-8"))
            if isinstance(data.get("layers"), list):
                data["layers"] = _resolve_layer_refs(data["layers"], zf)
    else:
        data = json.loads(p.read_text(encoding="utf-8"))
    doc = Document(
        id=data["id"],
        name=data.get("name", "Untitled"),
        width=int(data.get("width", 1280)),
        height=int(data.get("height", 720)),
        fps=int(data.get("fps", 24)),
        total_frames=int(data.get("total_frames", 120)),
        background_color=data.get("background_color", "#F5F7FA"),
        layers=[_layer_from_dict(ld) for ld in data.get("layers", [])],
        camera_tracks={k: _track_from_dict(v) for k, v in data.get("camera_tracks", {}).items()},
        layer_order_track=(
            _track_from_dict(data["layer_order_track"])
            if "layer_order_track" in data
            else KeyframeTrack("layer_order", "")
        ),
        markers={int(k): str(v) for k, v in data.get("markers", {}).items()},
        subtitles=[(int(s[0]), int(s[1]), str(s[2])) for s in data.get("subtitles", []) if isinstance(s, (list, tuple)) and len(s) >= 3],
        subtitle_speakers={int(k): str(v) for k, v in data.get("subtitle_speakers", {}).items()},
        subtitle_switches={int(k): str(v) for k, v in data.get("subtitle_switches", {}).items()},
        subtitle_voices={int(k): str(v) for k, v in data.get("subtitle_voices", {}).items()},
        beat_frames=[int(f) for f in data.get("beat_frames", [])],
        dof_enabled=bool(data.get("dof_enabled", False)),
        dof_focus_z=float(data.get("dof_focus_z", 0.0)),
        dof_range=float(data.get("dof_range", 250.0)),
        lighting_tracks=(
            {k: _track_from_dict(v) for k, v in data["lighting_tracks"].items()}
            if "lighting_tracks" in data
            else Document().lighting_tracks
        ),
        audio_tracks=[
            AudioTrack(
                id=ad["id"],
                name=ad["name"],
                file_path=ad["file_path"],
                start_frame=int(ad.get("start_frame", 0)),
                volume=float(ad.get("volume", 1.0)),
                pan=float(ad.get("pan", 0.0)),
                waveform_peaks=list(ad.get("waveform_peaks", [])),
                category=str(ad.get("category", "voice")),
                character_id=str(ad.get("character_id", "")),
            )
            for ad in data.get("audio_tracks", [])
        ],
        video_volume=float(data.get("video_volume", 1.0)),
        voice_volume=float(data.get("voice_volume", 1.0)),
        bg_volume=float(data.get("bg_volume", 1.0)),
        sfx_volume=float(data.get("sfx_volume", 1.0)),
    )
    return doc


def import_svg_paths(svg_path: str | Path) -> list[VectorPath]:
    """Parse W3C SVG `<path>`, `<rect>`, `<circle>`, `<ellipse>`, `<polygon>`, `<line>`, and `<g>` transforms into VectorPaths."""
    from src.core.serialization.svg_importer import parse_svg_file_to_vector_paths

    return parse_svg_file_to_vector_paths(svg_path)


def load_srt_subtitles(srt_path: str | Path, fps: int = 24) -> list[tuple[int, int, str]]:
    """Parse an .srt subtitle file into (start_frame, end_frame, text) tuples."""
    time_re = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)")
    content = Path(srt_path).read_text(encoding="utf-8-sig", errors="replace")
    subs: list[tuple[int, int, str]] = []
    for block in re.split(r"\r?\n\r?\n", content.strip()):
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if len(lines) < 2:
            continue
        m = None
        text_start = 0
        for idx, ln in enumerate(lines):
            m = time_re.search(ln)
            if m:
                text_start = idx + 1
                break
        if m and text_start < len(lines):
            h1, m1, s1, ms1, h2, m2, s2, ms2 = (int(x) for x in m.groups())
            t1 = h1 * 3600 + m1 * 60 + s1 + ms1 / 1000.0
            t2 = h2 * 3600 + m2 * 60 + s2 + ms2 / 1000.0
            subs.append((int(t1 * fps), int(t2 * fps), " ".join(lines[text_start:])))
    return subs


def import_eps_paths(eps_path: str | Path) -> list[VectorPath]:
    """Parse Adobe Illustrator / PostScript .eps vector paths into editable VectorPaths."""
    import struct

    raw = Path(eps_path).read_bytes()
    if len(raw) >= 12 and raw[:4] == b"\xc5\xd0\xd3\xc6":
        _, ps_off, ps_len = struct.unpack("<III", raw[:12])
        ps = raw[ps_off : ps_off + ps_len]
    else:
        ps = raw

    start = ps.find(b"%%EndPageSetup")
    if start == -1:
        start = 0
    end = ps.find(b"%AI9_PrivateDataBegin")
    body = (ps[start:end] if end != -1 else ps[start:]).decode("latin1", errors="replace")

    paths: list[VectorPath] = []
    subpaths: list[list[VectorPoint]] = []
    cur: list[VectorPoint] = []
    color = "#4FC3F7"

    for line in body.splitlines():
        toks = line.strip().split()
        if not toks:
            continue
        op = toks[-1]
        if op == "clp":
            subpaths, cur = [], []
        elif op == "mo" and len(toks) == 3:
            if cur:
                subpaths.append(cur)
            cur = [VectorPoint(Vec2(float(toks[0]), float(toks[1])))]
        elif op == "li" and len(toks) == 3:
            cur.append(VectorPoint(Vec2(float(toks[0]), float(toks[1]))))
        elif op == "cv" and len(toks) == 7 and cur:
            cur[-1].handle_out = Vec2(float(toks[0]), float(toks[1]))
            cur.append(
                VectorPoint(
                    Vec2(float(toks[4]), float(toks[5])),
                    handle_in=Vec2(float(toks[2]), float(toks[3])),
                )
            )
        elif op == "cp":
            if cur:
                subpaths.append(cur)
                cur = []
        elif op == "cmyk" and len(toks) == 5:
            c, m, y, k = (float(x) for x in toks[:4])
            r = int(round(255 * (1.0 - c) * (1.0 - k)))
            g = int(round(255 * (1.0 - m) * (1.0 - k)))
            b = int(round(255 * (1.0 - y) * (1.0 - k)))
            color = f"#{r:02X}{g:02X}{b:02X}"
        elif op in ("f", "F", "B", "b"):
            if cur:
                subpaths.append(cur)
                cur = []
            for sp in subpaths:
                if len(sp) >= 2:
                    paths.append(
                        VectorPath(
                            name=f"EPS_{len(paths) + 1}",
                            points=sp,
                            closed=True,
                            style=ShapeStyle(fill_color=color, fill_enabled=True, stroke_enabled=False),
                        )
                    )
            subpaths = []
    return paths


def _rgb_tuple_to_hex(rgb: tuple | list | None, fallback: str = "#4FC3F7") -> str:
    if not rgb or len(rgb) < 3:
        return fallback
    r = max(0, min(255, int(round(float(rgb[0]) * 255))))
    g = max(0, min(255, int(round(float(rgb[1]) * 255))))
    b = max(0, min(255, int(round(float(rgb[2]) * 255))))
    return f"#{r:02X}{g:02X}{b:02X}"


def _flatten_group_paths(layer: Layer) -> list[VectorPath]:
    """Collect all VectorPaths from a Layer tree in bottom-to-top draw order."""
    if isinstance(layer, VectorLayer):
        return list(layer.paths)
    if isinstance(layer, GroupLayer):
        out: list[VectorPath] = []
        for ch in layer.children:
            out.extend(_flatten_group_paths(ch))
        return out
    return []


def import_ai_as_group(ai_path: str | Path) -> GroupLayer:
    """Parse an Adobe Illustrator (.ai) file into a GroupLayer folder of organized VectorLayers."""
    import fitz

    p = Path(ai_path)
    raw_head = p.read_bytes()[:1024]
    if b"%PDF" not in raw_head:
        eps_paths = import_eps_paths(p)
        children: list[Layer] = [
            VectorLayer(name=f"Shape {i + 1}", paths=[vp]) for i, vp in enumerate(eps_paths)
        ]
        return GroupLayer(name=p.stem, children=children)

    doc = fitz.open(str(p))
    try:
        if len(doc) == 0:
            return GroupLayer(name=p.stem)
        svg_text = doc[0].get_svg_image(text_as_path=True)
    finally:
        doc.close()

    root = ET.fromstring(svg_text)
    ink_ns = "{http://www.inkscape.org/namespaces/inkscape}"
    shape_idx = 0
    token_re = re.compile(r"[MLHVCZmlhvcz]|[-+]?(?:\d*\.\d+|\d+)(?:[eE][-+]?\d+)?")

    def _mul_mat(m1: tuple[float, float, float, float, float, float], m2: tuple[float, float, float, float, float, float]):
        a1, b1, c1, d1, e1, f1 = m1
        a2, b2, c2, d2, e2, f2 = m2
        return (
            a1 * a2 + c1 * b2,
            b1 * a2 + d1 * b2,
            a1 * c2 + c1 * d2,
            b1 * c2 + d1 * d2,
            a1 * e2 + c1 * f2 + e1,
            b1 * e2 + d1 * f2 + f1,
        )

    def _parse_transform(tf_str: str) -> tuple[float, float, float, float, float, float]:
        mat = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
        for fn, args in re.findall(r"(matrix|translate|scale)\s*\(([^)]*)\)", tf_str or ""):
            nums = [float(x) for x in re.findall(r"[-+]?(?:\d*\.\d+|\d+)(?:[eE][-+]?\d+)?", args)]
            if fn == "matrix" and len(nums) == 6:
                mat = _mul_mat(mat, (nums[0], nums[1], nums[2], nums[3], nums[4], nums[5]))
            elif fn == "translate" and len(nums) >= 1:
                tx = nums[0]
                ty = nums[1] if len(nums) > 1 else 0.0
                mat = _mul_mat(mat, (1.0, 0.0, 0.0, 1.0, tx, ty))
            elif fn == "scale" and len(nums) >= 1:
                sx = nums[0]
                sy = nums[1] if len(nums) > 1 else sx
                mat = _mul_mat(mat, (sx, 0.0, 0.0, sy, 0.0, 0.0))
        return mat

    def _apply_mat(mat: tuple[float, float, float, float, float, float], x: float, y: float) -> Vec2:
        a, b, c, d, e, f = mat
        return Vec2(a * x + c * y + e, b * x + d * y + f)

    def _parse_d_subpaths(d_str: str, mat: tuple[float, float, float, float, float, float]) -> tuple[list[list[VectorPoint]], bool]:
        tokens = token_re.findall(d_str or "")
        subpaths: list[list[VectorPoint]] = []
        cur_pts: list[VectorPoint] = []
        cx = cy = 0.0
        sx = sy = 0.0
        any_closed = False
        cmd = ""
        i = 0

        def _flush() -> None:
            nonlocal cur_pts
            if len(cur_pts) >= 2:
                if len(cur_pts) >= 3 and cur_pts[0].pos.distance_to(cur_pts[-1].pos) <= 0.5:
                    if cur_pts[-1].handle_in is not None and cur_pts[0].handle_in is None:
                        cur_pts[0].handle_in = cur_pts[-1].handle_in
                    cur_pts.pop()
                subpaths.append(cur_pts)
            cur_pts = []

        while i < len(tokens):
            tk = tokens[i]
            if tk.isalpha():
                cmd = tk
                i += 1
                if cmd in ("Z", "z"):
                    any_closed = True
                    cx, cy = sx, sy
                    _flush()
                continue
            if cmd in ("M", "m"):
                x, y = float(tokens[i]), float(tokens[i + 1])
                i += 2
                if cmd == "m":
                    x, y = cx + x, cy + y
                _flush()
                cx, cy = x, y
                sx, sy = x, y
                cur_pts.append(VectorPoint(pos=_apply_mat(mat, x, y)))
                cmd = "L" if cmd == "M" else "l"
            elif cmd in ("L", "l"):
                x, y = float(tokens[i]), float(tokens[i + 1])
                i += 2
                if cmd == "l":
                    x, y = cx + x, cy + y
                cx, cy = x, y
                cur_pts.append(VectorPoint(pos=_apply_mat(mat, x, y)))
            elif cmd in ("H", "h"):
                x = float(tokens[i])
                i += 1
                if cmd == "h":
                    x = cx + x
                cx = x
                cur_pts.append(VectorPoint(pos=_apply_mat(mat, cx, cy)))
            elif cmd in ("V", "v"):
                y = float(tokens[i])
                i += 1
                if cmd == "v":
                    y = cy + y
                cy = y
                cur_pts.append(VectorPoint(pos=_apply_mat(mat, cx, cy)))
            elif cmd in ("C", "c"):
                x1, y1, x2, y2, x, y = (float(tokens[i + k]) for k in range(6))
                i += 6
                if cmd == "c":
                    x1, y1 = cx + x1, cy + y1
                    x2, y2 = cx + x2, cy + y2
                    x, y = cx + x, cy + y
                if cur_pts:
                    cur_pts[-1].handle_out = _apply_mat(mat, x1, y1)
                cur_pts.append(
                    VectorPoint(
                        pos=_apply_mat(mat, x, y),
                        handle_in=_apply_mat(mat, x2, y2),
                    )
                )
                cx, cy = x, y
            else:
                i += 1
        _flush()
        return subpaths, any_closed

    def _walk_layers(
        elem: ET.Element,
        mat: tuple[float, float, float, float, float, float],
        op_acc: float,
    ) -> list[Layer]:
        nonlocal shape_idx
        tag = elem.tag.split("}")[-1]
        if tag in ("defs", "clipPath", "mask", "pattern"):
            return []
        cur_mat = _mul_mat(mat, _parse_transform(elem.attrib.get("transform", "")))
        cur_op = op_acc * float(elem.attrib.get("opacity", "1.0"))
        if tag == "path":
            fill = elem.attrib.get("fill", "none")
            stroke = elem.attrib.get("stroke", "none")
            if fill != "none" or stroke != "none":
                f_op = float(elem.attrib.get("fill-opacity", "1.0"))
                s_op = float(elem.attrib.get("stroke-opacity", "1.0"))
                eff_op = max(0.0, min(1.0, cur_op * (f_op if fill != "none" else s_op)))
                sw = float(elem.attrib.get("stroke-width", "1.5"))
                style = ShapeStyle(
                    fill_color=fill if fill != "none" else "#000000",
                    fill_enabled=fill != "none",
                    stroke_color=stroke if stroke != "none" else "#1A1A2E",
                    stroke_enabled=stroke != "none",
                    stroke_width=max(0.4, sw),
                    opacity=eff_op,
                )
                subpaths, is_closed = _parse_d_subpaths(elem.attrib.get("d", ""), cur_mat)
                if subpaths:
                    shape_idx += 1
                    vp = VectorPath(
                        name=f"{p.stem}_{shape_idx}",
                        points=subpaths[0],
                        closed=is_closed or style.fill_enabled,
                        style=style,
                        subpaths=subpaths if len(subpaths) > 1 else [],
                    )
                    return [VectorLayer(name=f"Shape {shape_idx}", paths=[vp])]
            return []

        collected: list[Layer] = []
        for ch in elem:
            collected.extend(_walk_layers(ch, cur_mat, cur_op))

        label = elem.attrib.get(ink_ns + "label") or (elem.attrib.get("id") if tag == "g" else None)
        if label and collected:
            if len(collected) == 1 and isinstance(collected[0], VectorLayer):
                collected[0].name = label
                return collected
            return [GroupLayer(name=label, children=collected)]
        return collected

    top_children = _walk_layers(root, (1.0, 0.0, 0.0, 1.0, 0.0, 0.0), 1.0)
    return GroupLayer(name=p.stem, children=top_children)


def import_ai_paths(ai_path: str | Path) -> list[VectorPath]:
    """Parse Adobe Illustrator (.ai) files into editable VectorPaths (via PyMuPDF SVG or legacy EPS)."""
    return _flatten_group_paths(import_ai_as_group(ai_path))


def ai_has_complex_compounds(ai_path: str | Path) -> bool:
    """Return True if a PDF-compatible .ai file has complex multi-subpath compound holes or heavy artwork."""
    p = Path(ai_path)
    if b"%PDF" not in p.read_bytes()[:1024]:
        return False
    import fitz
    doc = fitz.open(str(p))
    try:
        if len(doc) == 0:
            return False
        ds = doc[0].get_drawings()
        if len(ds) > 40:
            return True
        for d in ds:
            sub = 1
            prev = None
            for it in d.get("items", []):
                if it[0] in ("l", "c"):
                    p1, pe = it[1], it[-1]
                    if prev is not None and abs(p1.x - prev.x) + abs(p1.y - prev.y) > 1.0:
                        sub += 1
                        if sub > 3:
                            return True
                    prev = pe
        return False
    finally:
        doc.close()


def render_ai_to_png(ai_path: str | Path, scale: float = 3.0) -> tuple[Path, float, float]:
    """Render a PDF-compatible .ai artboard to a crisp high-res PNG and return (png_path, width, height)."""
    import fitz
    p = Path(ai_path)
    out_dir = get_projects_root() / "_imported_ai"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_png = out_dir / f"{p.stem}.png"
    doc = fitz.open(str(p))
    try:
        page = doc[0]
        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=True)
        pix.save(str(out_png))
        return out_png, float(page.rect.width), float(page.rect.height)
    finally:
        doc.close()
