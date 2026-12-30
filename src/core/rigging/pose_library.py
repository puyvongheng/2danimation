"""Reusable Pose Library for BoneLayer characters (pure Python, zero PySide6 imports).

Saves/loads named Pose Cards (Coil, Extend, Leap Apex, Land, or custom user poses) keyed
by bone **name** so poses transfer cleanly across quadruped and character rigs.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from src.core.interpolation.evaluator import evaluate_track
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import BoneLayer
from src.core.model.types import InterpolationType
from src.core.serialization.project_io import get_library_root


def get_poses_root(root: Path | None = None) -> Path:
    base = root if root is not None else (get_library_root() / "poses")
    base.mkdir(parents=True, exist_ok=True)
    return base


def _safe_slug(name: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_\-\u1780-\u17FF]+", "_", (name or "Pose").strip()).strip("_")
    return clean or "Pose"


def extract_pose_from_bone_layer(
    bone_layer: BoneLayer,
    name: str,
    frame: int = 0,
    *,
    bone_ids: list[str] | set[str] | None = None,
) -> dict[str, Any]:
    """Capture bone local angles/positions relative to rest pose, keyed by bone name."""
    f = float(frame)
    filter_ids = set(bone_ids) if bone_ids else None
    bones_data: dict[str, dict[str, float]] = {}

    for b in bone_layer.bones:
        if filter_ids is not None and b.id not in filter_ids:
            continue
        if b.name.startswith("Smart_") or b.name.startswith("Target_"):
            continue
        ang_tr = bone_layer.bone_tracks.get(f"{b.id}:angle")
        cur_ang = float(evaluate_track(ang_tr, f)) if ang_tr else float(b.angle)
        bones_data[b.name] = {
            "angle_delta": round(cur_ang - float(b.angle), 2),
        }

    return {
        "name": name.strip() or "Pose",
        "bones": bones_data,
        "root_dy": 0.0,
        "scale_x_mul": 1.0,
        "scale_y_mul": 1.0,
    }


def apply_pose_to_bone_layer(
    bone_layer: BoneLayer,
    pose_data: dict[str, Any],
    frame: int,
    *,
    include_root_dy: bool = True,
    base_y: float | None = None,
    base_scale_x: float | None = None,
    base_scale_y: float | None = None,
) -> int:
    """Apply a Pose Card onto `bone_layer` at `frame` by matching bone names."""
    f = max(0, int(frame))
    bones_map = pose_data.get("bones", {}) or {}
    name_to_bone = {b.name.lower(): b for b in bone_layer.bones}
    count = 0

    for bname, vals in bones_map.items():
        bone = name_to_bone.get(bname.lower())
        if bone is None:
            continue
        if "angle_delta" in vals:
            target_ang = float(bone.angle) + float(vals["angle_delta"])
        elif "angle" in vals:
            target_ang = float(vals["angle"])
        else:
            continue
        key = f"{bone.id}:angle"
        if key not in bone_layer.bone_tracks:
            bone_layer.bone_tracks[key] = KeyframeTrack(key, bone.angle)
        bone_layer.bone_tracks[key].set_keyframe(f, target_ang, InterpolationType.SMOOTH)
        count += 1

    if include_root_dy and abs(float(pose_data.get("root_dy", 0.0))) > 0.01:
        y0 = float(bone_layer.tracks["y"].default_value) if base_y is None else float(base_y)
        bone_layer.tracks["y"].set_keyframe(f, y0 + float(pose_data["root_dy"]), InterpolationType.SMOOTH)
        count += 1

    sx_mul = float(pose_data.get("scale_x_mul", 1.0))
    sy_mul = float(pose_data.get("scale_y_mul", 1.0))
    if abs(sx_mul - 1.0) > 1e-3:
        sx0 = float(bone_layer.tracks["scale_x"].default_value) if base_scale_x is None else float(base_scale_x)
        if abs(sx0) < 1e-4:
            sx0 = 1.0
        bone_layer.tracks["scale_x"].set_keyframe(f, sx0 * sx_mul, InterpolationType.SMOOTH)
        count += 1
    if abs(sy_mul - 1.0) > 1e-3:
        sy0 = float(bone_layer.tracks["scale_y"].default_value) if base_scale_y is None else float(base_scale_y)
        if abs(sy0) < 1e-4:
            sy0 = 1.0
        bone_layer.tracks["scale_y"].set_keyframe(f, sy0 * sy_mul, InterpolationType.SMOOTH)
        count += 1

    return count


def save_pose_file(pose_data: dict[str, Any], root: Path | None = None) -> Path:
    base = get_poses_root(root)
    slug = _safe_slug(pose_data.get("name", "Pose"))
    out = base / f"{slug}.json"
    out.write_text(json.dumps(pose_data, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def list_saved_poses(root: Path | None = None) -> list[tuple[str, Path, dict[str, Any]]]:
    base = get_poses_root(root)
    items: list[tuple[str, Path, dict[str, Any]]] = []
    for p in sorted(base.glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "bones" in data:
                items.append((str(data.get("name", p.stem)), p, data))
        except Exception:
            continue
    return items


def delete_pose_file(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
        path.with_suffix(".png").unlink(missing_ok=True)
    except OSError:
        pass


_DEFAULT_QUADRUPED_POSES: list[dict[str, Any]] = [
    {
        "name": "Quad_Coil",
        "label": "Coil (ក្រញង់ជុំ)",
        "root_dy": 14.0,
        "scale_x_mul": 0.96,
        "scale_y_mul": 1.04,
        "bones": {
            "Pelvis": {"angle_delta": 10.0},
            "Spine_1": {"angle_delta": -20.0},
            "Spine_2": {"angle_delta": 22.0},
            "Neck": {"angle_delta": 16.0},
            "Head": {"angle_delta": -14.0},
            "Tail_1": {"angle_delta": -18.0},
            "Tail_2": {"angle_delta": -14.0},
            "Tail_3": {"angle_delta": -10.0},
            "Thigh_F_Near": {"angle_delta": 38.0},
            "Shin_F_Near": {"angle_delta": -52.0},
            "Paw_F_Near": {"angle_delta": 18.0},
            "Thigh_F_Far": {"angle_delta": 30.0},
            "Shin_F_Far": {"angle_delta": -46.0},
            "Paw_F_Far": {"angle_delta": 14.0},
            "Thigh_B_Near": {"angle_delta": -42.0},
            "Shin_B_Near": {"angle_delta": 56.0},
            "Paw_B_Near": {"angle_delta": -20.0},
            "Thigh_B_Far": {"angle_delta": -36.0},
            "Shin_B_Far": {"angle_delta": 50.0},
            "Paw_B_Far": {"angle_delta": -16.0},
        },
    },
    {
        "name": "Quad_Extend",
        "label": "Extend (លាតខ្លួន)",
        "root_dy": -6.0,
        "scale_x_mul": 1.06,
        "scale_y_mul": 0.95,
        "bones": {
            "Pelvis": {"angle_delta": -8.0},
            "Spine_1": {"angle_delta": 14.0},
            "Spine_2": {"angle_delta": -14.0},
            "Neck": {"angle_delta": -16.0},
            "Head": {"angle_delta": 12.0},
            "Tail_1": {"angle_delta": 22.0},
            "Tail_2": {"angle_delta": 14.0},
            "Tail_3": {"angle_delta": 8.0},
            "Thigh_F_Near": {"angle_delta": -48.0},
            "Shin_F_Near": {"angle_delta": 16.0},
            "Paw_F_Near": {"angle_delta": 18.0},
            "Thigh_F_Far": {"angle_delta": -36.0},
            "Shin_F_Far": {"angle_delta": 22.0},
            "Paw_F_Far": {"angle_delta": 14.0},
            "Thigh_B_Near": {"angle_delta": 48.0},
            "Shin_B_Near": {"angle_delta": -16.0},
            "Paw_B_Near": {"angle_delta": -24.0},
            "Thigh_B_Far": {"angle_delta": 38.0},
            "Shin_B_Far": {"angle_delta": -10.0},
            "Paw_B_Far": {"angle_delta": -18.0},
        },
    },
    {
        "name": "Quad_Leap_Apex",
        "label": "Leap Apex (លោតខ្ពស់)",
        "root_dy": -78.0,
        "scale_x_mul": 1.05,
        "scale_y_mul": 0.96,
        "bones": {
            "Pelvis": {"angle_delta": -12.0},
            "Spine_1": {"angle_delta": 12.0},
            "Spine_2": {"angle_delta": -16.0},
            "Neck": {"angle_delta": -20.0},
            "Head": {"angle_delta": 14.0},
            "Ear_Near": {"angle_delta": -16.0},
            "Ear_Far": {"angle_delta": -12.0},
            "Tail_1": {"angle_delta": 26.0},
            "Tail_2": {"angle_delta": 18.0},
            "Tail_3": {"angle_delta": 12.0},
            "Thigh_F_Near": {"angle_delta": -62.0},
            "Shin_F_Near": {"angle_delta": 18.0},
            "Paw_F_Near": {"angle_delta": 28.0},
            "Thigh_F_Far": {"angle_delta": -52.0},
            "Shin_F_Far": {"angle_delta": 24.0},
            "Paw_F_Far": {"angle_delta": 22.0},
            "Thigh_B_Near": {"angle_delta": 56.0},
            "Shin_B_Near": {"angle_delta": -20.0},
            "Paw_B_Near": {"angle_delta": -32.0},
            "Thigh_B_Far": {"angle_delta": 46.0},
            "Shin_B_Far": {"angle_delta": -16.0},
            "Paw_B_Far": {"angle_delta": -26.0},
        },
    },
    {
        "name": "Quad_Land",
        "label": "Land (ចុះដី Squash)",
        "root_dy": 18.0,
        "scale_x_mul": 1.08,
        "scale_y_mul": 0.90,
        "bones": {
            "Pelvis": {"angle_delta": 14.0},
            "Spine_1": {"angle_delta": -16.0},
            "Spine_2": {"angle_delta": 18.0},
            "Neck": {"angle_delta": 22.0},
            "Head": {"angle_delta": -12.0},
            "Ear_Near": {"angle_delta": 18.0},
            "Ear_Far": {"angle_delta": 14.0},
            "Tail_1": {"angle_delta": 20.0},
            "Tail_2": {"angle_delta": 18.0},
            "Tail_3": {"angle_delta": 12.0},
            "Thigh_F_Near": {"angle_delta": -28.0},
            "Shin_F_Near": {"angle_delta": 48.0},
            "Paw_F_Near": {"angle_delta": -20.0},
            "Thigh_F_Far": {"angle_delta": -22.0},
            "Shin_F_Far": {"angle_delta": 42.0},
            "Paw_F_Far": {"angle_delta": -16.0},
            "Thigh_B_Near": {"angle_delta": 18.0},
            "Shin_B_Near": {"angle_delta": -36.0},
            "Paw_B_Near": {"angle_delta": 18.0},
            "Thigh_B_Far": {"angle_delta": 14.0},
            "Shin_B_Far": {"angle_delta": -30.0},
            "Paw_B_Far": {"angle_delta": 14.0},
        },
    },
]


def ensure_default_quadruped_poses(root: Path | None = None) -> None:
    """Seed 4 built-in quadruped Pose Cards (`Coil`, `Extend`, `Leap Apex`, `Land`) if missing."""
    base = get_poses_root(root)
    for pose in _DEFAULT_QUADRUPED_POSES:
        slug = _safe_slug(pose["name"])
        p = base / f"{slug}.json"
        if not p.exists():
            p.write_text(json.dumps(pose, ensure_ascii=False, indent=2), encoding="utf-8")
