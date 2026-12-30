"""Pure Python rigging automation helpers (zero PySide6 imports — complies with AGENTS.md).

Provides 1-click tools for:
- Auto-Mirror Bone + Art subtree (L <-> R / _Near <-> _Far) with auto-darken & rename
- 1-Click Bone Dynamics Physics Presets (Fluffy Tail, Soft Ear, Hair, Cape, Off)
- Auto Seamless Joint / Patch Layer creation to hide outline creases when limbs bend
- Foot-Plant / No-Slide Lock across frame ranges (compensates body root motion)
- 1-Click Smart Bone Spine Dial (centered Coil / Extend pair driving spine + tail + neck/head)
"""
from __future__ import annotations

import copy
import math
import uuid
from collections import deque
from typing import Any

from src.core.interpolation.evaluator import evaluate_layer_transform, evaluate_track
from src.core.math.vec2 import Vec2
from src.core.model.bones import Bone, SmartBoneAction
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import BoneLayer, ImageLayer, Layer, VectorLayer
from src.core.model.shapes import make_ellipse_path
from src.core.model.types import InterpolationType, ShapeStyle


# ---------------------------------------------------------------------------
# Color helpers (pure Python)
# ---------------------------------------------------------------------------
def scale_hex_color(hex_color: str, factor: float) -> str:
    """Multiply RGB channels of a `#RRGGBB`, `#AARRGGBB`, or `#RGB` hex color by `factor` (clamped 0..255)."""
    s = (hex_color or "").strip()
    if not s.startswith("#"):
        return hex_color
    h = s[1:]
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    if len(h) not in (6, 8):
        return hex_color
    try:
        if len(h) == 8:
            # Qt #AARRGGBB: preserve alpha prefix and scale RGB channels only
            alpha_prefix = h[0:2].upper()
            r = max(0, min(255, int(round(int(h[2:4], 16) * factor))))
            g = max(0, min(255, int(round(int(h[4:6], 16) * factor))))
            b = max(0, min(255, int(round(int(h[6:8], 16) * factor))))
            return f"#{alpha_prefix}{r:02X}{g:02X}{b:02X}"
        r = max(0, min(255, int(round(int(h[0:2], 16) * factor))))
        g = max(0, min(255, int(round(int(h[2:4], 16) * factor))))
        b = max(0, min(255, int(round(int(h[4:6], 16) * factor))))
    except ValueError:
        return hex_color
    return f"#{r:02X}{g:02X}{b:02X}"


def _swap_side_name(name: str) -> tuple[str, bool]:
    """Swap side suffix/token (`_Near` <-> `_Far`, `_R` <-> `_L`, `Right` <-> `Left`).

    Returns `(new_name, went_to_far)` so callers know whether to darken colors.
    """
    pairs = [
        ("_Near", "_Far", True),
        ("_Far", "_Near", False),
        ("_near", "_far", True),
        ("_far", "_near", False),
        ("Right", "Left", True),
        ("Left", "Right", False),
        ("_R_", "_L_", True),
        ("_L_", "_R_", False),
        ("_R", "_L", True),
        ("_L", "_R", False),
        ("_r_", "_l_", True),
        ("_l_", "_r_", False),
        ("_r", "_l", True),
        ("_l", "_r", False),
        ("Front", "Back", True),
        ("Back", "Front", False),
    ]
    for src, dst, to_far in pairs:
        if src in name:
            # Avoid partial word match for short suffixes like _R / _L
            if src in ("_R", "_L", "_r", "_l") and not name.endswith(src):
                continue
            return name.replace(src, dst, 1), to_far
    return f"{name}_Far", True


def _tint_layer_colors(layer: Layer, factor: float) -> None:
    if isinstance(layer, VectorLayer):
        for vp in layer.paths:
            st = vp.style
            if st.fill_enabled and st.fill_color:
                st.fill_color = scale_hex_color(st.fill_color, factor)
            if st.gradient_enabled and st.gradient_color2:
                st.gradient_color2 = scale_hex_color(st.gradient_color2, factor)
            if st.gradient_enabled and getattr(st, "gradient_stops", None):
                st.gradient_stops = [
                    (pos, scale_hex_color(col, factor)) for pos, col in st.gradient_stops
                ]
            if st.stroke_enabled and st.stroke_color:
                st.stroke_color = scale_hex_color(st.stroke_color, max(0.55, factor * 0.96))
    for ch in (getattr(layer, "children", None) or ()):
        _tint_layer_colors(ch, factor)


def _iter_children_flat(layers: list[Layer]) -> list[tuple[list[Layer], int, Layer]]:
    out: list[tuple[list[Layer], int, Layer]] = []
    for idx, lyr in enumerate(layers):
        out.append((layers, idx, lyr))
    return out


# ---------------------------------------------------------------------------
# Feature 3: Auto-Mirror Bone + Art Subtree (L <-> R / _Near <-> _Far)
# ---------------------------------------------------------------------------
def mirror_bone_and_art(
    bone_layer: BoneLayer,
    bone_id: str,
    *,
    darken_factor: float = 0.78,
    place_behind: bool = True,
    offset_x: float = -10.0,
    offset_y: float = -5.0,
) -> tuple[list[Bone], list[Layer]]:
    """Clone `bone_id` + descendant bones and bound art layers to the opposite side.

    Auto-renames (`_Near`/`_R` <-> `_Far`/`_L`), auto-darkens fills when creating a Far limb,
    rebinds cloned vector/image layers & point weights, clones attached IK targets, and inserts
    Far art layers behind the source layer in `bone_layer.children`.
    """
    root_bone = bone_layer.get_bone(bone_id)
    if root_bone is None:
        return [], []

    # 1. BFS collect subtree bones
    subtree: list[Bone] = []
    subtree_ids: set[str] = set()
    q: deque[Bone] = deque([root_bone])
    while q:
        cur = q.popleft()
        if cur.id in subtree_ids:
            continue
        subtree.append(cur)
        subtree_ids.add(cur.id)
        for cand in bone_layer.bones:
            if cand.parent_id == cur.id and cand.id not in subtree_ids:
                q.append(cand)

    # Include unparented IK target bones referenced by subtree bones
    extra_targets: list[Bone] = []
    for b in subtree:
        if b.target_bone_id and b.target_bone_id not in subtree_ids:
            tb = bone_layer.get_bone(b.target_bone_id)
            if tb is not None:
                extra_targets.append(tb)
                subtree_ids.add(tb.id)
    all_src_bones = subtree + extra_targets

    # 2. Clone bones and remap IDs
    id_map: dict[str, str] = {}
    cloned_bones: list[Bone] = []
    _, root_to_far = _swap_side_name(root_bone.name)
    color_factor = float(darken_factor) if root_to_far else min(1.22, 1.0 / max(0.5, float(darken_factor)))

    for idx, src in enumerate(all_src_bones):
        new_id = uuid.uuid4().hex[:8]
        id_map[src.id] = new_id
        nb = copy.deepcopy(src)
        nb.id = new_id
        nb.name, _ = _swap_side_name(src.name)
        nb.color = scale_hex_color(src.color, color_factor)
        if src.parent_id in id_map:
            nb.parent_id = id_map[src.parent_id]
        if idx == 0 or src in extra_targets:
            # Slight offset separates far limb visually in 2D side-view rigs
            nb.position = Vec2(src.position.x + float(offset_x), src.position.y + float(offset_y))
        cloned_bones.append(nb)

    # Second pass: remap target_bone_id & control bones inside cloned subtree
    for nb in cloned_bones:
        if nb.target_bone_id in id_map:
            nb.target_bone_id = id_map[nb.target_bone_id]
        if nb.angle_control_bone_id in id_map:
            nb.angle_control_bone_id = id_map[nb.angle_control_bone_id]
        if nb.pos_control_bone_id in id_map:
            nb.pos_control_bone_id = id_map[nb.pos_control_bone_id]
        if nb.scale_control_bone_id in id_map:
            nb.scale_control_bone_id = id_map[nb.scale_control_bone_id]

    bone_layer.bones.extend(cloned_bones)

    # 3. Clone all child layers bound to any bone in the subtree (whole-layer or point weights)
    cloned_layers: list[Layer] = []
    src_children = list(bone_layer.children)
    insert_before_idx: int | None = None
    for i, ch in enumerate(src_children):
        if isinstance(ch, BoneLayer):
            continue
        matched_whole = ch.bound_bone_id in id_map
        matched_pts = False
        if isinstance(ch, VectorLayer) and not matched_whole:
            for vp in ch.paths:
                if any(any(bid in id_map for bid in pt.bone_weights) for pt in vp.points):
                    matched_pts = True
                    break
        if not (matched_whole or matched_pts):
            continue

        if insert_before_idx is None:
            insert_before_idx = i
        nl = copy.deepcopy(ch)
        nl.id = uuid.uuid4().hex[:8]
        nl.name, _ = _swap_side_name(ch.name)
        if matched_whole and ch.bound_bone_id:
            nl.bound_bone_id = id_map[ch.bound_bone_id]
        if isinstance(nl, VectorLayer):
            for vp in nl.paths:
                vp.id = uuid.uuid4().hex[:8]
                for pt in vp.points:
                    if pt.bone_weights:
                        pt.bone_weights = {
                            id_map.get(k, k): v for k, v in pt.bone_weights.items()
                        }
        if isinstance(nl, (VectorLayer, ImageLayer)):
            _tint_layer_colors(nl, color_factor)
            if isinstance(nl, ImageLayer):
                nl.opacity = max(0.35, min(1.0, nl.opacity))
        cloned_layers.append(nl)

    # Insert behind the source limb art (when creating Far side) or in front (when creating Near)
    if cloned_layers:
        if place_behind and root_to_far and insert_before_idx is not None:
            # Place behind the torso/source layer so Far leg naturally sits behind the body!
            target_idx = 0
            for idx_c, ch in enumerate(bone_layer.children):
                low = ch.name.lower()
                if any(k in low for k in ("far", "back", "_l", "leg_bl", "leg_br")):
                    target_idx = idx_c + 1
            for offset_i, nl in enumerate(cloned_layers):
                bone_layer.children.insert(min(target_idx + offset_i, insert_before_idx + offset_i), nl)
        else:
            bone_layer.children.extend(cloned_layers)

    return cloned_bones, cloned_layers


# ---------------------------------------------------------------------------
# Feature 4: 1-Click Bone Physics Presets (Fluffy Tail, Soft Ear, Hair, Cape)
# ---------------------------------------------------------------------------
PHYSICS_PRESETS: dict[str, dict[str, Any]] = {
    "fluffy_tail": {
        "label": "Fluffy Tail",
        "torque_force": 2.8,
        "spring_force": 1.6,
        "damping_force": 0.85,
        "weight": 0.90,
        "gravity": 0.35,
        "wind_strength": 2.2,
        "wind_direction": 180.0,
    },
    "soft_ear": {
        "label": "Soft Ear",
        "torque_force": 3.2,
        "spring_force": 3.8,
        "damping_force": 1.25,
        "weight": 0.60,
        "gravity": 0.45,
        "wind_strength": 1.4,
        "wind_direction": 180.0,
    },
    "hair": {
        "label": "Hair",
        "torque_force": 2.4,
        "spring_force": 2.2,
        "damping_force": 1.00,
        "weight": 0.75,
        "gravity": 0.90,
        "wind_strength": 2.0,
        "wind_direction": 180.0,
    },
    "cape": {
        "label": "Cape",
        "torque_force": 1.8,
        "spring_force": 1.0,
        "damping_force": 0.65,
        "weight": 1.10,
        "gravity": 1.25,
        "wind_strength": 3.6,
        "wind_direction": 180.0,
    },
    "off": {
        "label": "Off",
        "enabled": False,
    },
}


def apply_physics_preset(
    bone_layer: BoneLayer,
    bone_ids: list[str],
    preset_id: str,
    *,
    include_children: bool = True,
) -> int:
    """Apply a calibrated bone-dynamics physics preset to `bone_ids` (and optionally descendants)."""
    preset = PHYSICS_PRESETS.get(preset_id)
    if preset is None:
        return 0

    targets: list[Bone] = []
    seen: set[str] = set()
    q: deque[str] = deque(bone_ids)
    while q:
        bid = q.popleft()
        if bid in seen:
            continue
        b = bone_layer.get_bone(bid)
        if b is None:
            continue
        seen.add(bid)
        targets.append(b)
        if include_children:
            for ch in bone_layer.bones:
                if ch.parent_id == bid and ch.id not in seen:
                    q.append(ch.id)

    for b in targets:
        if preset.get("enabled") is False:
            b.dynamics_enabled = False
            b.wind_strength = 0.0
            continue
        b.dynamics_enabled = True
        b.dyn_angle_enabled = True
        b.torque_force = float(preset["torque_force"])
        b.spring_force = float(preset["spring_force"])
        b.damping_force = float(preset["damping_force"])
        b.weight = float(preset["weight"])
        b.gravity = float(preset["gravity"])
        b.wind_strength = float(preset["wind_strength"])
        b.wind_direction = float(preset["wind_direction"])
    return len(targets)


# ---------------------------------------------------------------------------
# Feature 5: Auto Seamless Joint / Patch Layer (1-Click)
# ---------------------------------------------------------------------------
def _sample_limb_fill_color(bone_layer: BoneLayer, bone_id: str) -> str:
    for ch in bone_layer.children:
        if isinstance(ch, VectorLayer) and ch.bound_bone_id == bone_id:
            for vp in ch.paths:
                if vp.style.fill_enabled and vp.style.fill_color:
                    return vp.style.fill_color
    return "#E26122"


def create_seamless_joint_patch(
    bone_layer: BoneLayer,
    bone_id: str,
    *,
    radius_scale: float = 1.0,
) -> VectorLayer | None:
    """Create a stroke-free color-matched Patch VectorLayer hiding the seam crease at `bone_id`'s joint."""
    bone = bone_layer.get_bone(bone_id)
    if bone is None:
        return None
    patch_name = f"Patch_{bone.name}"
    existing = next((c for c in bone_layer.children if c.name == patch_name), None)
    if isinstance(existing, VectorLayer):
        return existing

    # Sample fill from child bone's art first, then parent bone's art
    fill = _sample_limb_fill_color(bone_layer, bone.id)
    if fill == "#E26122" and bone.parent_id:
        fill = _sample_limb_fill_color(bone_layer, bone.parent_id)

    rad = max(8.0, min(26.0, bone.length * 0.28 * float(radius_scale)))
    # Bound directly to `bone` -> local (0, 0) sits exactly on the joint pivot!
    patch_path = make_ellipse_path(
        0.0,
        0.0,
        rad,
        rad * 0.92,
        ShapeStyle(fill_color=fill, fill_enabled=True, stroke_enabled=False),
        f"SeamPatch_{bone.name}",
    )
    patch = VectorLayer(name=patch_name, bound_bone_id=bone.id, paths=[patch_path])

    # Place right after the child bone's main art layer so it blends over the black outline seam
    insert_idx = len(bone_layer.children)
    for i, ch in enumerate(bone_layer.children):
        if ch.bound_bone_id == bone.id:
            insert_idx = i + 1
    bone_layer.children.insert(insert_idx, patch)
    return patch


def auto_patch_all_joints(bone_layer: BoneLayer) -> int:
    """Create seamless patch layers on all jointed limbs (thigh/shin/paw/shoulder/tail segments)."""
    keys = ("thigh", "shin", "knee", "elbow", "forearm", "tail_2", "tail_3", "neck", "shoulder")
    added = 0
    for b in bone_layer.bones:
        if b.parent_id is None or b.is_pin:
            continue
        low = b.name.lower()
        if any(k in low for k in keys):
            name_check = f"Patch_{b.name}"
            if not any(c.name == name_check for c in bone_layer.children):
                if create_seamless_joint_patch(bone_layer, b.id) is not None:
                    added += 1
    return added


# ---------------------------------------------------------------------------
# Feature 6: Foot-Plant / No-Slide Lock across [start_frame, end_frame]
# ---------------------------------------------------------------------------
def _world_to_bone_layer_local(bone_layer: BoneLayer, world_pt: Vec2, frame: float) -> Vec2:
    tf = evaluate_layer_transform(bone_layer, frame)
    dx = world_pt.x - tf.x
    dy = world_pt.y - tf.y
    rad = math.radians(-tf.rotation)
    ca, sa = math.cos(rad), math.sin(rad)
    rx = dx * ca - dy * sa
    ry = dx * sa + dy * ca
    sx = tf.scale_x if abs(tf.scale_x) > 1e-4 else 1.0
    sy = tf.scale_y if abs(tf.scale_y) > 1e-4 else 1.0
    return Vec2(rx / sx + bone_layer.origin_x, ry / sy + bone_layer.origin_y)


def _bone_layer_local_to_world(bone_layer: BoneLayer, local_pt: Vec2, frame: float) -> Vec2:
    tf = evaluate_layer_transform(bone_layer, frame)
    lx = (local_pt.x - bone_layer.origin_x) * tf.scale_x
    ly = (local_pt.y - bone_layer.origin_y) * tf.scale_y
    rad = math.radians(tf.rotation)
    ca, sa = math.cos(rad), math.sin(rad)
    return Vec2(tf.x + lx * ca - ly * sa, tf.y + lx * sa + ly * ca)


def lock_foot_plant(
    bone_layer: BoneLayer,
    bone_id: str,
    start_frame: int,
    end_frame: int,
    *,
    anchor_world: Vec2 | None = None,
) -> int:
    """Pin a foot/shin/paw bone's IK target so its contact point stays locked in world X/Y.

    Eliminates ground sliding even when the BoneLayer translates forward along `x`.
    """
    from src.core.rigging.solver import solve_bone_layer_poses

    s_f = max(0, int(start_frame))
    e_f = max(s_f, int(end_frame))
    bone = bone_layer.get_bone(bone_id)
    if bone is None:
        return 0

    # If user selected a Paw bone whose parent Shin has the IK target, lock the Shin's target
    target_driver = bone
    if not bone.target_bone_id and bone.parent_id:
        parent = bone_layer.get_bone(bone.parent_id)
        if parent is not None and parent.target_bone_id:
            target_driver = parent

    poses_start = solve_bone_layer_poses(bone_layer, float(s_f), use_rest_pose=False)
    if target_driver.id not in poses_start:
        return 0

    tip_local = poses_start[target_driver.id].tip
    tgt_bone: Bone | None = None
    if target_driver.target_bone_id:
        tgt_bone = bone_layer.get_bone(target_driver.target_bone_id)

    # Auto-create an unparented Target bone if none exists yet
    if tgt_bone is None:
        tgt_bone = Bone(
            name=f"Target_{target_driver.name}",
            parent_id=None,
            position=Vec2(tip_local.x, tip_local.y),
            angle=0.0,
            length=22.0,
            strength=0.0,
            color="#22D3EE",
        )
        bone_layer.bones.append(tgt_bone)
        target_driver.target_bone_id = tgt_bone.id
        if target_driver.id != bone.id:
            bone.independent_angle = True

    world_anchor = anchor_world if anchor_world is not None else _bone_layer_local_to_world(bone_layer, tip_local, float(s_f))
    kx = f"{tgt_bone.id}:x"
    ky = f"{tgt_bone.id}:y"
    if kx not in bone_layer.bone_tracks:
        bone_layer.bone_tracks[kx] = KeyframeTrack(kx, tgt_bone.position.x)
    if ky not in bone_layer.bone_tracks:
        bone_layer.bone_tracks[ky] = KeyframeTrack(ky, tgt_bone.position.y)

    added = 0
    for fr in range(s_f, e_f + 1):
        loc = _world_to_bone_layer_local(bone_layer, world_anchor, float(fr))
        bone_layer.bone_tracks[kx].set_keyframe(fr, loc.x, InterpolationType.LINEAR)
        bone_layer.bone_tracks[ky].set_keyframe(fr, loc.y, InterpolationType.LINEAR)
        added += 2
    return added


# ---------------------------------------------------------------------------
# Feature 8: Smart Bone Spine Dial (centered Coil / Extend pair)
# ---------------------------------------------------------------------------
def _find_bone(bone_layer: BoneLayer, *keywords: str) -> Bone | None:
    for b in bone_layer.bones:
        low = b.name.lower()
        if all(k.lower() in low for k in keywords):
            return b
    return None


def create_smart_spine_dial(
    bone_layer: BoneLayer,
    *,
    dial_name: str = "Smart_Spine_Arch",
) -> tuple[Bone, list[SmartBoneAction]] | None:
    """Create a centered Smart Bone Dial driving spine arch/extend + tail + neck/head together.

    Uses a 0° rest-safe pair (`Coil`: 0 -> -90°, `Extend`: 0 -> +90°) so rest frame stays exact!
    """
    spine_1 = _find_bone(bone_layer, "spine_1") or _find_bone(bone_layer, "spine")
    spine_2 = _find_bone(bone_layer, "spine_2")
    tail_1 = _find_bone(bone_layer, "tail_1") or _find_bone(bone_layer, "tail")
    tail_2 = _find_bone(bone_layer, "tail_2")
    tail_3 = _find_bone(bone_layer, "tail_3")
    neck = _find_bone(bone_layer, "neck")
    head = _find_bone(bone_layer, "head")

    if spine_1 is None and tail_1 is None and head is None:
        return None

    existing_dial = next((b for b in bone_layer.bones if b.name == dial_name), None)
    if existing_dial is not None:
        dial = existing_dial
        # Remove previous spine arch actions for idempotent rebuild
        bone_layer.smart_actions = [sa for sa in bone_layer.smart_actions if sa.bone_id != dial.id]
    else:
        dial = Bone(
            name=dial_name,
            parent_id=None,
            position=Vec2(6.0, -96.0),
            angle=0.0,
            length=38.0,
            strength=0.0,
            min_angle=-90.0,
            max_angle=90.0,
            color="#22D3EE",
            show_label=False,
        )
        bone_layer.bones.append(dial)

    # Note: Tail points LEFT (-X), so +deg lifts tail UP & -deg tucks tail DOWN!
    # At angle < 0 (Coil / Arch Up): spine bows upward, tail curls low, head dips
    coil_deltas: dict[str, float] = {}
    # At angle > 0 (Extend / Leap Stretch): spine flattens/lengthens, tail streams UP/back, head lifts
    extend_deltas: dict[str, float] = {}

    if spine_1 is not None:
        coil_deltas[spine_1.id] = -20.0
        extend_deltas[spine_1.id] = 14.0
    if spine_2 is not None:
        coil_deltas[spine_2.id] = 24.0
        extend_deltas[spine_2.id] = -16.0
    if tail_1 is not None:
        coil_deltas[tail_1.id] = -26.0
        extend_deltas[tail_1.id] = 24.0
    if tail_2 is not None:
        coil_deltas[tail_2.id] = -18.0
        extend_deltas[tail_2.id] = 12.0
    if tail_3 is not None:
        coil_deltas[tail_3.id] = -12.0
        extend_deltas[tail_3.id] = 8.0
    if neck is not None:
        coil_deltas[neck.id] = 20.0
        extend_deltas[neck.id] = -16.0
    if head is not None:
        coil_deltas[head.id] = -14.0
        extend_deltas[head.id] = 12.0

    sa_coil = SmartBoneAction(
        name="Spine Coil (កោងខ្នង)",
        bone_id=dial.id,
        min_angle=0.0,
        max_angle=-90.0,
        target_type="bone_angle",
        bone_angle_deltas=coil_deltas,
    )
    sa_ext = SmartBoneAction(
        name="Spine Extend (លាតខ្នង)",
        bone_id=dial.id,
        min_angle=0.0,
        max_angle=90.0,
        target_type="bone_angle",
        bone_angle_deltas=extend_deltas,
    )
    bone_layer.smart_actions.extend([sa_coil, sa_ext])
    return dial, [sa_coil, sa_ext]


# ---------------------------------------------------------------------------
# Feature 9: 1-Click Seamless Flexi-Skin (Convert Rigid Parts -> Smooth Skinned Mesh!)
# ---------------------------------------------------------------------------
def _dist_point_to_segment(pt: Vec2, a: Vec2, b: Vec2) -> float:
    dx, dy = b.x - a.x, b.y - a.y
    len_sq = dx * dx + dy * dy
    if len_sq < 1e-6:
        return math.hypot(pt.x - a.x, pt.y - a.y)
    t = max(0.0, min(1.0, ((pt.x - a.x) * dx + (pt.y - a.y) * dy) / len_sq))
    px, py = a.x + dx * t, a.y + dy * t
    return math.hypot(pt.x - px, pt.y - py)


def assign_smooth_chain_weights(
    paths: list,
    bone_layer: BoneLayer,
    bone_ids: list[str] | None = None,
    *,
    falloff_power: float = 2.6,
    max_influences: int = 3,
    soft_radius: float = 18.0,
) -> int:
    """Assign smooth multi-bone Linear Blend Skinning weights (in BoneLayer rest space).

    Uses inverse-distance falloff across the nearest `max_influences` bones so joints
    bend seamlessly like continuous flesh/fur instead of rigid overlapping ovals!
    """
    from src.core.rigging.solver import solve_bone_layer_poses

    rest = solve_bone_layer_poses(bone_layer, 0.0, use_rest_pose=True)
    if bone_ids:
        cand_ids = [bid for bid in bone_ids if bid in rest and not rest[bid].bone.is_pin and rest[bid].bone.strength > 0.0]
    else:
        cand_ids = [
            b.id
            for b in bone_layer.bones
            if b.id in rest and not b.is_pin and not b.name.startswith(("Smart_", "Target_")) and b.strength > 0.0
        ]
    if not cand_ids:
        return 0

    def _weights_for(pos: Vec2) -> dict[str, float]:
        dists: list[tuple[float, str]] = []
        for bid in cand_ids:
            po = rest[bid]
            d = _dist_point_to_segment(pos, po.origin, po.tip)
            dists.append((d, bid))
        dists.sort(key=lambda item: item[0])
        top = dists[: max(1, max_influences)]
        raw: list[tuple[str, float]] = []
        sr = max(4.0, float(soft_radius))
        for d, bid in top:
            # Smooth Cauchy-like falloff: stays 1.0 near bone core, blends gently across joints
            w = 1.0 / ((1.0 + (d / sr) ** falloff_power))
            raw.append((bid, w))
        total = sum(w for _, w in raw)
        if total < 1e-6:
            return {top[0][1]: 1.0}
        return {bid: round(w / total, 4) for bid, w in raw if (w / total) >= 0.02}

    updated = 0
    for vp in paths:
        for pt in vp.points:
            pt.bone_weights = _weights_for(pt.pos)
            updated += 1
    return updated


def weld_bone_chain_to_flexi_skin(
    bone_layer: BoneLayer,
    bone_ids: list[str],
    *,
    use_liquid_blend: bool = True,
    layer_name: str | None = None,
) -> VectorLayer | None:
    """Merge rigid `VectorLayer` parts bound to `bone_ids` into ONE seamless Flexi-Skinned mesh.

    Eliminates sausage-ring seams on arms, legs, tails, and torsos in 1 click!
    """
    from src.core.rigging.solver import solve_bone_layer_poses

    id_set = set(bone_ids)
    # Include descendants if only 1 root bone was selected
    if len(id_set) == 1:
        q = deque(id_set)
        while q:
            pid = q.popleft()
            for b in bone_layer.bones:
                if b.parent_id == pid and b.id not in id_set and not b.name.startswith(("Target_", "Smart_")):
                    id_set.add(b.id)
                    q.append(b.id)

    matched_layers = [
        ch
        for ch in bone_layer.children
        if isinstance(ch, VectorLayer) and ch.bound_bone_id in id_set and not ch.name.startswith("Patch_")
    ]
    if not matched_layers:
        return None

    rest = solve_bone_layer_poses(bone_layer, 0.0, use_rest_pose=True)
    merged_paths = []
    insert_idx = min(bone_layer.children.index(ch) for ch in matched_layers)

    def _to_bone_space(v: Vec2, bid: str | None) -> Vec2:
        if bid and bid in rest:
            po = rest[bid]
            return po.origin + v.rotated_deg(po.world_angle)
        return v

    first_style = None
    for ch in matched_layers:
        for vp in ch.paths:
            nvp = copy.deepcopy(vp)
            nvp.id = uuid.uuid4().hex[:8]
            for pt in nvp.points:
                pt.pos = _to_bone_space(pt.pos, ch.bound_bone_id)
                if pt.handle_in is not None:
                    pt.handle_in = _to_bone_space(pt.handle_in, ch.bound_bone_id)
                if pt.handle_out is not None:
                    pt.handle_out = _to_bone_space(pt.handle_out, ch.bound_bone_id)
            if first_style is None:
                first_style = nvp.style
            else:
                nvp.liquid_op = "blend" if use_liquid_blend else "union"
            merged_paths.append(nvp)

    assign_smooth_chain_weights(merged_paths, bone_layer, list(id_set))

    # Remove old rigid parts & seam patches belonging to this chain
    old_ids = {ch.id for ch in matched_layers}
    patch_names = {f"Patch_{bone_layer.get_bone(bid).name}" for bid in id_set if bone_layer.get_bone(bid)}
    bone_layer.children = [
        ch for ch in bone_layer.children if ch.id not in old_ids and ch.name not in patch_names
    ]

    lead_bone = bone_layer.get_bone(bone_ids[0])
    skin = VectorLayer(
        name=layer_name or f"Skin_{lead_bone.name if lead_bone else 'Chain'}",
        bound_bone_id=None,
        liquid_shapes_enabled=bool(use_liquid_blend),
        paths=merged_paths,
    )
    bone_layer.children.insert(min(insert_idx, len(bone_layer.children)), skin)
    return skin

