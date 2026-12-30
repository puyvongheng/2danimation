from __future__ import annotations

from pathlib import Path

from src.core.interpolation.evaluator import evaluate_track
from src.core.math.ik import solve_fabrik
from src.core.math.vec2 import Vec2
from src.core.model.bones import Bone
from src.core.model.document import create_demo_rig_document
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import BoneLayer
from src.core.model.shapes import VectorPoint
from src.core.model.types import InterpolationType
from src.core.rigging.solver import (
    auto_bind_vector_layer_to_bones,
    deform_point_with_bones,
    solve_bone_layer_poses,
    solve_ik_for_bone_chain,
)
from src.core.serialization.project_io import load_project, save_project


def test_vec2_operations() -> None:
    a = Vec2(3.0, 4.0)
    assert abs(a.length() - 5.0) < 1e-6
    rot = Vec2(10.0, 0.0).rotated_deg(90.0)
    assert abs(rot.x) < 1e-6 and abs(rot.y - 10.0) < 1e-6


def test_fabrik_ik_reaches_target() -> None:
    joints = [Vec2(0, 0), Vec2(100, 0), Vec2(200, 0)]
    lengths = [100.0, 100.0]
    target = Vec2(120.0, 80.0)
    solved = solve_fabrik(joints, lengths, target)
    assert solved[0].distance_to(Vec2(0, 0)) < 1e-5
    assert solved[-1].distance_to(target) < 1.0
    assert abs(solved[0].distance_to(solved[1]) - 100.0) < 1e-3
    assert abs(solved[1].distance_to(solved[2]) - 100.0) < 1e-3


def test_keyframe_interpolation_modes() -> None:
    tr_lin = KeyframeTrack("x", 0.0)
    tr_lin.set_keyframe(0, 0.0, InterpolationType.LINEAR)
    tr_lin.set_keyframe(10, 100.0, InterpolationType.LINEAR)
    assert abs(evaluate_track(tr_lin, 5) - 50.0) < 1e-6

    tr_step = KeyframeTrack("x", 0.0)
    tr_step.set_keyframe(0, 10.0, InterpolationType.STEP)
    tr_step.set_keyframe(10, 90.0, InterpolationType.STEP)
    assert evaluate_track(tr_step, 9) == 10.0
    assert evaluate_track(tr_step, 10) == 90.0


def test_bone_fk_and_point_skinning() -> None:
    rig = BoneLayer(name="Rig")
    b1 = Bone(id="b1", name="Root", position=Vec2(0, 0), angle=0.0, length=100.0)
    rig.bones = [b1]
    tr = KeyframeTrack("b1:angle", 0.0)
    tr.set_keyframe(0, 0.0)
    tr.set_keyframe(10, 90.0, InterpolationType.LINEAR)
    rig.bone_tracks["b1:angle"] = tr

    rest = solve_bone_layer_poses(rig, 0, use_rest_pose=True)
    posed = solve_bone_layer_poses(rig, 10, use_rest_pose=False)
    assert abs(posed["b1"].tip.x) < 1e-4
    assert abs(posed["b1"].tip.y - 100.0) < 1e-4

    pt = VectorPoint(pos=Vec2(50.0, 0.0), bone_weights={"b1": 1.0})
    deformed = deform_point_with_bones(pt, rest, posed)
    assert abs(deformed.x) < 1e-4
    assert abs(deformed.y - 50.0) < 1e-4


def test_ik_chain_and_auto_bind() -> None:
    from src.core.model.layers import VectorLayer
    from src.core.model.shapes import make_rectangle_path

    rig = BoneLayer(name="ArmRig")
    b1 = Bone(id="b1", name="Upper", position=Vec2(0, 0), angle=0.0, length=80.0, strength=100.0)
    b2 = Bone(id="b2", name="Lower", parent_id="b1", position=Vec2(0, 0), angle=0.0, length=80.0, strength=100.0)
    rig.bones = [b1, b2]

    new_angles = solve_ik_for_bone_chain(rig, "b2", Vec2(80.0, 80.0), frame=0.0)
    assert "b1" in new_angles and "b2" in new_angles

    vlayer = VectorLayer(name="Sleeve")
    vlayer.paths.append(make_rectangle_path(0, -10, 140, 20))
    count = auto_bind_vector_layer_to_bones(vlayer, rig)
    assert count == 4
    assert all(pt.bone_weights for pt in vlayer.paths[0].points)


def test_apply_reusable_actions() -> None:
    from src.core.presets.khm_ghost_project import build_char_01_ajruk
    from src.core.rigging.actions import ACTION_LIBRARY, apply_action_to_bone_layer

    rig = build_char_01_ajruk()
    for action_id, _label in ACTION_LIBRARY:
        kf_count = apply_action_to_bone_layer(rig, action_id, start_frame=0)
        assert kf_count > 0


def test_project_save_and_load_roundtrip(tmp_path: Path) -> None:
    doc = create_demo_rig_document()
    out_file = tmp_path / "demo.anim"
    save_project(doc, out_file)
    loaded = load_project(out_file)
    assert loaded.name == doc.name
    assert loaded.width == doc.width
    assert loaded.fps == doc.fps
    assert len(loaded.layers) == len(doc.layers)


def test_bone_force_default_off_no_curling(tmp_path: Path) -> None:
    from src.core.model.document import Document

    rig = BoneLayer(name="Bone Rig")
    assert rig.force_enabled is False
    b1 = Bone(id="b1", name="B1", position=Vec2(0, 0), angle=0.0, length=80.0, dynamics_enabled=True)
    b2 = Bone(id="b2", name="B2", parent_id="b1", position=Vec2(0, 0), angle=0.0, length=80.0, dynamics_enabled=True)
    rig.bones = [b1, b2]

    # With Force default OFF, stationary dynamic bones must not curl at frame > 0
    poses_off = solve_bone_layer_poses(rig, 15.0, use_rest_pose=False)
    assert abs(poses_off["b1"].world_angle) < 1e-4
    assert abs(poses_off["b2"].world_angle) < 1e-4

    # Turning Force ON with Gravity Strength > 0 applies downward pull
    rig.force_enabled = True
    rig.tracks["gravity_strength"].default_value = 100.0
    poses_on = solve_bone_layer_poses(rig, 15.0, use_rest_pose=False)
    assert abs(poses_on["b1"].world_angle) > 1.0

    doc = Document(name="ForceTest", layers=[rig])
    out = tmp_path / "force.anim"
    save_project(doc, out)
    loaded = load_project(out)
    loaded_rig = loaded.layers[0]
    assert isinstance(loaded_rig, BoneLayer)
    assert loaded_rig.force_enabled is True


def test_wind_layer_folder_scoping_and_new_fields(tmp_path: Path) -> None:
    from src.core.model.document import Document
    from src.core.model.layers import WindLayer
    from src.core.rigging.solver import collect_wind_layers_for_target

    rig_inside = BoneLayer(
        name="InsideRig",
        bones=[Bone(id="bi", name="B_In", position=Vec2(100, 100), angle=-90.0, length=80.0, dynamics_enabled=True)],
    )
    rig_outside = BoneLayer(
        name="OutsideRig",
        bones=[Bone(id="bo", name="B_Out", position=Vec2(100, 100), angle=-90.0, length=80.0, dynamics_enabled=True)],
    )
    wind = WindLayer(
        name="Wind Folder",
        wind_angle=0.0,
        wind_strength=90.0,
        wind_radius=400.0,
        global_wind=False,
        stream_count=14,
        wind_random=45.0,
        wind_curve=70.0,
        children=[rig_inside],
    )
    wind.tracks["x"].default_value = 100.0
    wind.tracks["y"].default_value = 100.0

    doc = Document(name="WindFolderTest", layers=[wind, rig_outside])

    w_in = collect_wind_layers_for_target(doc.layers, rig_inside.id)
    w_out = collect_wind_layers_for_target(doc.layers, rig_outside.id)
    assert [w.id for w in w_in] == [wind.id]
    assert w_out == []

    poses_in = solve_bone_layer_poses(rig_inside, 12.0, use_rest_pose=False, wind_layers=w_in or None)
    poses_out = solve_bone_layer_poses(rig_outside, 12.0, use_rest_pose=False, wind_layers=w_out or None)
    assert abs(poses_in["bi"].world_angle - (-90.0)) > 1.0
    assert abs(poses_out["bo"].world_angle - (-90.0)) < 1e-4

    # Global wind applies to both inside and outside
    wind.global_wind = True
    assert [w.id for w in collect_wind_layers_for_target(doc.layers, rig_outside.id)] == [wind.id]

    out = tmp_path / "wind_folder.anim"
    save_project(doc, out)
    loaded = load_project(out)
    loaded_w = loaded.layers[0]
    assert isinstance(loaded_w, WindLayer)
    assert loaded_w.stream_count == 14
    assert loaded_w.wind_random == 45.0
    assert loaded_w.wind_curve == 70.0
    assert loaded_w.wind_pattern == "flow"
    assert len(loaded_w.children) == 1

    # Verify all 5 wind flow patterns produce valid forces and serialize
    from src.core.rigging.solver import compute_wind_layers_force_at
    for pat in ("flow", "arrows", "circular", "up_down", "wave_curve"):
        loaded_w.wind_pattern = pat
        f_vec = compute_wind_layers_force_at([loaded_w], Vec2(160.0, 140.0), frame=6.0, seed=1)
        assert f_vec.length() > 0.0
