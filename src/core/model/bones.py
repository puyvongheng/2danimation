from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from src.core.math.vec2 import Vec2


def default_bone_strength(length: float, is_pin: bool = False) -> float:
    """Return a clean Moho-style default influence strength fitted to the bone's length."""
    if is_pin or float(length) <= 1e-3:
        return 36.0
    return round(max(24.0, min(140.0, float(length) * 0.75)), 1)


@dataclass
class Bone:
    """A 2D skeletal bone in local space relative to its parent bone (or BoneLayer)."""

    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    name: str = "Bone"
    parent_id: str | None = None
    # Local position relative to parent's tip (or BoneLayer origin if root)
    position: Vec2 = field(default_factory=Vec2)
    angle: float = 0.0  # Local rest angle in degrees
    length: float = 80.0
    rest_length: float | None = None
    strength: float = -1.0  # Influence radius for flexi-binding (<0 auto-fits bone length)
    min_angle: float | None = None
    max_angle: float | None = None
    color: str = "#F472B6"
    shy: bool = False  # Hide bone temporarily without deleting it
    locked: bool = False  # Lock bone from accidental edits
    show_label: bool = False  # Display bone name label on stage
    is_pin: bool = False  # Moho Pin Bone (zero-length crosshair + influence radius)
    independent_angle: bool = False  # Keeps world angle independent of parent rotation
    target_bone_id: str | None = None  # IK Target Bone (locks foot/hand to target)
    vitruvian_group: str = ""  # Optional Vitruvian Switch Bone group name
    # Moho 14 Bone Dynamics (Rotation, Scale & Translation follow-through)
    dynamics_enabled: bool = False
    dyn_angle_enabled: bool = True
    dyn_pos_enabled: bool = False
    dyn_scale_enabled: bool = False
    torque_force: float = 2.0
    spring_force: float = 2.0
    damping_force: float = 1.0
    weight: float = 1.0
    pos_torque_force: float = 2.0
    pos_spring_force: float = 2.0
    pos_damping_force: float = 1.0
    pos_weight: float = 1.0
    scale_torque_force: float = 2.0
    scale_spring_force: float = 2.0
    scale_damping_force: float = 1.0
    scale_weight: float = 1.0
    gravity: float = 1.0
    wind_strength: float = 0.0
    wind_direction: float = 0.0  # degrees (0=right, 180=left)
    # Moho 14 Delayed Constraints (Control Bone + frame delay)
    angle_control_bone_id: str | None = None
    angle_control_scale: float = 1.0
    angle_control_delay: float = 0.0  # >0 = follow after, <0 = move ahead
    pos_control_bone_id: str | None = None
    pos_control_scale_x: float = 1.0
    pos_control_scale_y: float = 1.0
    pos_control_delay: float = 0.0
    scale_control_bone_id: str | None = None
    scale_control_scale: float = 1.0
    scale_control_delay: float = 0.0
    offset_x: float = 0.0
    offset_y: float = 0.0
    squash_stretch: bool = False
    ignored_by_ik: bool = False
    arc_ik: bool = False
    max_ik_stretch: float = 1.0
    ik_bend_dir: int = 0  # 0=auto, 1=bend CW/right, -1=bend CCW/left
    flip_h: bool = False
    flip_v: bool = False

    def __post_init__(self) -> None:
        if self.rest_length is None:
            self.rest_length = self.length
        if self.strength < 0.0:
            self.strength = default_bone_strength(self.length, self.is_pin)


@dataclass
class SmartBoneAction:
    """Links a Smart Bone's rotation angle to Switch poses, Layer props, or other Bones."""

    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    name: str = "Smart Action"
    bone_id: str = ""
    min_angle: float = -90.0
    max_angle: float = 90.0
    target_type: str = "switch"  # "switch", "layer_prop", "bone_angle"
    target_id: str = ""
    prop_name: str = ""
    val_min: float = 0.0
    val_max: float = 0.0
    switch_ids: list[str] = field(default_factory=list)
    # {vector_layer_id: {"path_id:pt_idx": [dx, dy]}} for Moho Smart Bone point morphing
    point_deltas: dict[str, dict[str, list[float]]] = field(default_factory=dict)
    # Isolated keyframes for this Smart Bone Action (never leaked to Mainline)
    action_bone_tracks: dict = field(default_factory=dict)
    action_point_tracks: dict = field(default_factory=dict)
    # {other_bone_id: delta_angle_deg} driven by this Smart Bone's rotation
    bone_angle_deltas: dict[str, float] = field(default_factory=dict)
    # Universal layer property/track deltas: {layer_id: {prop_or_track_name: delta}}
    layer_prop_deltas: dict[str, dict[str, float]] = field(default_factory=dict)
    # SwitchLayer overrides driven when bone reaches action target: {switch_layer_id: child_id}
    switch_deltas: dict[str, str] = field(default_factory=dict)
    # Isolated keyframes for any child layer tracks / switches edited inside Action
    action_layer_tracks: dict[str, dict] = field(default_factory=dict)
    action_switch_tracks: dict[str, dict] = field(default_factory=dict)
