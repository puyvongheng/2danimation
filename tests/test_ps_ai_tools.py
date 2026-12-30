from __future__ import annotations

import os

import numpy as np
from PySide6.QtWidgets import QApplication

from src.core.model.layers import FilterLayer, GroupLayer, TextLayer
from src.core.model.shapes import ShapeStyle, make_ellipse_path, make_polygon_path, make_rectangle_path
from src.core.model.types import ToolType
from src.engine.image_cutout import compute_cutout_rgba
from src.ui.components.shape_builder import shape_builder_merge, shape_builder_subtract
from src.ui.main_window import MainWindow


def _ensure_qapp() -> QApplication:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    return QApplication.instance() or QApplication([])


def test_ps_ai_tools_and_ergonomics() -> None:
    _ensure_qapp()
    win = MainWindow()
    st = win.state

    # AI Bridge should no longer be attached
    assert not hasattr(win, "ai_bridge")

    # Shape Builder combine & subtract + Polygon
    vl = st.add_layer("vector")
    poly = make_polygon_path(200, 200, 45, 45, sides=6)
    assert len(poly.points) == 6
    vl.paths = [
        make_rectangle_path(100, 100, 90, 90, ShapeStyle(fill_color="#38BDF8")),
        make_ellipse_path(180, 145, 50, 50, ShapeStyle(fill_color="#22C55E")),
    ]
    assert shape_builder_merge(st, vl, [0, 1]) is True
    assert len(vl.paths) == 1
    vl.paths.append(make_rectangle_path(120, 120, 30, 30, ShapeStyle(fill_color="#FFFFFF")))
    assert shape_builder_subtract(st, vl, 1) is True

    # Group, Isolation Mode, Solo, Adjustment Layer
    grp = st.group_selected_layers()
    assert isinstance(grp, GroupLayer)
    st.set_isolation_group(grp.id)
    win.viewport._sync_overlay_widgets()
    assert not win.viewport._isolation_banner.isHidden()
    st.set_isolation_group(None)

    adj = st.add_adjustment_layer("warm_cinema")
    assert isinstance(adj, FilterLayer)
    st.toggle_layer_solo(vl.id)
    assert bool(vl.solo) is True

    # Auto Remove Background + Magic Wand cutout
    arr = np.full((48, 48, 4), 255, dtype=np.uint8)
    arr[14:34, 14:34, :3] = [20, 90, 220]
    cut = compute_cutout_rgba(arr, tolerance=0.15, feather_px=1.0)
    assert cut[0, 0, 3] == 0 and cut[24, 24, 3] == 255

    # Text On Path + Tool switching
    txt = TextLayer(name="PathTxt", text="Khmer Curve", text_path_layer_id=vl.id, letter_spacing=1.5)
    assert txt.text_path_layer_id == vl.id
    st.set_tool(ToolType.SHAPE_BUILDER)
    st.set_tool(ToolType.MAGIC_WAND)
    win.close()
    win.deleteLater()
    QApplication.processEvents()


def test_smart_bone_controls_all_layer_types_and_light(tmp_path) -> None:
    _ensure_qapp()
    from src.core.model.bones import Bone
    from src.core.model.keyframes import KeyframeTrack
    from src.core.model.layers import (
        BoneLayer,
        LightLayer,
        ParticleLayer,
        SwitchLayer,
        VectorLayer,
    )
    from src.core.math.vec2 import Vec2
    from src.core.model.types import InterpolationType
    from src.core.rigging.solver import evaluate_smart_bone_overrides
    from src.core.serialization.project_io import load_project, save_project
    from src.engine.renderer import render_to_qimage
    from src.ui.dialogs.light_dialog import LightDialog

    win = MainWindow()
    st = win.state

    rig = BoneLayer(name="Bone Rig")
    bone = Bone(name="Bone 1", position=Vec2(200.0, 200.0), length=120.0, angle=0.0)
    rig.bones.append(bone)

    bg = VectorLayer(name="BG")
    bg.paths = [make_rectangle_path(0, 0, 640, 360, ShapeStyle(fill_color="#94A3B8"))]

    light = LightLayer(
        name="Spotlight",
        light_x=320.0,
        light_y=200.0,
        radius=160.0,
        intensity=0.8,
        ambient_darkness=0.85,
        bound_bone_id=bone.id,
    )
    part = ParticleLayer(name="Sparks", velocity=100.0, particle_size=6.0)
    flt = FilterLayer(name="Grade", color_exposure=0.0)
    txt = TextLayer(name="Title", text="LED", font_size=36.0, letter_spacing=0.0)
    vec = VectorLayer(name="ArmVec")
    vec.paths = [make_rectangle_path(180, 180, 80, 40, ShapeStyle(fill_color="#38BDF8"))]

    sw_a = VectorLayer(name="Off")
    sw_b = VectorLayer(name="On")
    sw = SwitchLayer(name="LEDState", children=[sw_a, sw_b])
    sw.active_child_track.set_keyframe(0, sw_a.id, InterpolationType.STEP)

    rig.children.extend([bg, vec, part, flt, txt, sw, light])
    st.doc.width, st.doc.height = 640, 360
    st.doc.layers = [rig]
    st.select_layer(rig.id)
    st.select_bone(bone.id)

    # Viewport & LightDialog should find nested LightLayer inside BoneLayer
    assert win.viewport._find_any_light_layer() is light
    dlg = LightDialog(st)
    assert dlg._target_layer() is light
    dlg.close()

    # Enter isolated Smart Bone Action for "Bone 1"
    sa = st.enter_smart_bone_action("led", create_new=True)
    assert sa is not None
    st.set_frame(12)
    st.set_bone_angle(rig, bone.id, 90.0, emit_dirty=False)

    # Edit multiple child layer types inside the action
    light.intensity = 1.8
    light.radius = 280.0
    light.ambient_darkness = 0.25
    light.light_x = 460.0
    part.velocity = 260.0
    part.particle_size = 14.0
    flt.color_exposure = 0.65
    txt.font_size = 54.0
    txt.letter_spacing = 6.0
    vec.tracks.setdefault("x", KeyframeTrack("x", 0.0)).set_keyframe(12, 75.0, InterpolationType.LINEAR)
    vec.tracks.setdefault("stroke_exposure", KeyframeTrack("stroke_exposure", 1.0)).set_keyframe(12, 0.4, InterpolationType.LINEAR)
    sw.active_child_track.set_keyframe(12, sw_b.id, InterpolationType.STEP)

    st.exit_smart_bone_action()

    # Mainline must cleanly revert to rest values
    assert abs(light.intensity - 0.8) < 1e-6
    assert abs(light.light_x - 320.0) < 1e-6
    assert abs(txt.letter_spacing - 0.0) < 1e-6
    assert abs(part.velocity - 100.0) < 1e-6
    assert abs(flt.color_exposure - 0.0) < 1e-6

    # SmartBoneAction must hold deltas for every modified child layer
    assert light.id in sa.layer_prop_deltas
    assert abs(sa.layer_prop_deltas[light.id]["intensity"] - 1.0) < 1e-4
    assert abs(sa.layer_prop_deltas[light.id]["light_x"] - 140.0) < 1e-4
    assert abs(sa.layer_prop_deltas[part.id]["velocity"] - 160.0) < 1e-4
    assert abs(sa.layer_prop_deltas[flt.id]["color_exposure"] - 0.65) < 1e-4
    assert abs(sa.layer_prop_deltas[txt.id]["letter_spacing"] - 6.0) < 1e-4
    assert abs(sa.layer_prop_deltas[vec.id]["x"] - 75.0) < 1e-4
    assert sa.switch_deltas.get(sw.id) == sw_b.id

    # Evaluating overrides when bone rotates on Mainline drives all child layers + switches
    st.set_frame(0)
    st.set_bone_angle(rig, bone.id, 0.0, emit_dirty=False)
    st.set_frame(10)
    st.set_bone_angle(rig, bone.id, 90.0, emit_dirty=False)
    sw_ov, lyr_ov, _ = evaluate_smart_bone_overrides(rig, 10)
    assert sw_ov.get(sw.id) == sw_b.id
    assert abs(lyr_ov[light.id]["intensity"] - 1.0) < 1e-4
    assert abs(lyr_ov[light.id]["ambient_darkness"] - (-0.6)) < 1e-4
    assert abs(lyr_ov[part.id]["particle_size"] - 8.0) < 1e-4
    assert abs(lyr_ov[flt.id]["color_exposure"] - 0.65) < 1e-4
    assert abs(lyr_ov[txt.id]["font_size"] - 18.0) < 1e-4
    assert abs(lyr_ov[vec.id]["stroke_exposure"] - (-0.6)) < 1e-4

    # Rendered frames at frame 0 (rest) vs frame 10 (bone rotated + light action active) must differ visibly
    img0 = render_to_qimage(st.doc, 0, show_bones=False)
    img10 = render_to_qimage(st.doc, 10, show_bones=False)
    assert img0.width() == 640 and img10.width() == 640
    assert img0 != img10

    # Serialization roundtrip preserves universal SmartBoneAction overrides
    out_file = tmp_path / "smart_all_layers.anim"
    save_project(st.doc, out_file)
    reloaded = load_project(out_file)
    reloaded_rig = reloaded.layers[0]
    assert isinstance(reloaded_rig, BoneLayer)
    rs = reloaded_rig.smart_actions[0]
    assert abs(rs.layer_prop_deltas[light.id]["intensity"] - 1.0) < 1e-4
    assert rs.switch_deltas.get(sw.id) == sw_b.id
    win.close()
    win.deleteLater()
    QApplication.processEvents()


def test_dynamic_joint_attach_grab_and_release(tmp_path) -> None:
    """Verify animated bone-to-bone and prop-to-bone attach/detach (0px pop on grab & release)."""
    _ensure_qapp()
    from PySide6.QtCore import QPointF
    from src.core.math.vec2 import Vec2
    from src.core.model.bones import Bone
    from src.core.model.layers import BoneLayer, VectorLayer
    from src.core.rigging.solver import (
        get_bone_parent_at_frame,
        get_layer_bound_bone_at_frame,
        solve_bone_layer_poses,
    )
    from src.core.serialization.project_io import load_project, save_project

    win = MainWindow()
    st = win.state

    rig = BoneLayer(name="CharRig")
    hand = Bone(name="Hand", position=Vec2(200.0, 200.0), length=80.0, angle=0.0)
    knife_bone = Bone(name="KnifeBone", position=Vec2(360.0, 200.0), length=60.0, angle=0.0)
    rig.bones.extend([hand, knife_bone])

    # Standalone prop layer outside BoneLayer + standalone VectorLayer attached to hand at frame 10
    knife_prop = VectorLayer(name="KnifeProp")
    knife_prop.paths = [make_rectangle_path(350, 190, 60, 20, ShapeStyle(fill_color="#E2E8F0"))]

    st.doc.layers = [rig, knife_prop]

    # Walk Hand toward Knife between frame 0 and 10
    st.set_frame(10)
    st.set_bone_angle(rig, hand.id, 25.0, emit_dirty=False)

    # Record exact world pos before grabbing at frame 10
    pose_before_10 = solve_bone_layer_poses(rig, 10.0)[knife_bone.id]
    prop_world_before_10 = st._compute_layer_world_qtransform(knife_prop.id, 10.0).map(QPointF(380.0, 200.0))

    # 1) Grab / Attach BOTH KnifeBone -> Hand AND KnifeProp -> Hand at frame 10
    assert st.reparent_bone(rig, knife_bone.id, hand.id) is True
    assert st.bind_layer_to_specific_bone(knife_prop.id, rig.id, hand.id) is True

    # Zero-pop check right at grab frame 10 AND frame 5 before grab
    pose_after_10 = solve_bone_layer_poses(rig, 10.0)[knife_bone.id]
    assert pose_before_10.origin.distance_to(pose_after_10.origin) < 0.1
    assert abs(pose_before_10.world_angle - pose_after_10.world_angle) < 0.1
    prop_world_after_10 = st._compute_layer_world_qtransform(knife_prop.id, 10.0).map(QPointF(380.0, 200.0))
    assert abs(prop_world_after_10.x() - prop_world_before_10.x()) < 0.2
    assert abs(prop_world_after_10.y() - prop_world_before_10.y()) < 0.2
    assert get_bone_parent_at_frame(rig, knife_bone.id, 5.0) is None
    assert get_bone_parent_at_frame(rig, knife_bone.id, 10.0) == hand.id
    assert get_layer_bound_bone_at_frame(knife_prop, 5.0) is None
    assert get_layer_bound_bone_at_frame(knife_prop, 10.0) == hand.id

    # 2) Rotate Hand to -35 deg at frame 20 -> KnifeBone & KnifeProp MUST follow Hand!
    st.set_frame(20)
    st.set_bone_angle(rig, hand.id, -35.0, emit_dirty=False)
    pose_20 = solve_bone_layer_poses(rig, 20.0)[knife_bone.id]
    assert pose_20.origin.distance_to(pose_after_10.origin) > 10.0
    prop_world_20 = st._compute_layer_world_qtransform(knife_prop.id, 20.0).map(QPointF(380.0, 200.0))
    assert (prop_world_20 - prop_world_after_10).manhattanLength() > 10.0

    # 3) Release / Detach at frame 25 -> 0px jump, and rotating Hand away at frame 30 leaves Knife in place!
    st.set_frame(25)
    pose_before_25 = solve_bone_layer_poses(rig, 25.0)[knife_bone.id]
    prop_world_before_25 = st._compute_layer_world_qtransform(knife_prop.id, 25.0).map(QPointF(380.0, 200.0))
    assert st.reparent_bone(rig, knife_bone.id, None) is True
    assert st.bind_layer_to_specific_bone(knife_prop.id, None, None) is True

    pose_after_25 = solve_bone_layer_poses(rig, 25.0)[knife_bone.id]
    assert pose_before_25.origin.distance_to(pose_after_25.origin) < 0.1
    prop_world_after_25 = st._compute_layer_world_qtransform(knife_prop.id, 25.0).map(QPointF(380.0, 200.0))
    assert abs(prop_world_after_25.x() - prop_world_before_25.x()) < 0.2

    st.set_frame(30)
    st.set_bone_angle(rig, hand.id, 45.0, emit_dirty=False)
    pose_30 = solve_bone_layer_poses(rig, 30.0)[knife_bone.id]
    assert pose_30.origin.distance_to(pose_after_25.origin) < 0.1
    prop_world_30 = st._compute_layer_world_qtransform(knife_prop.id, 30.0).map(QPointF(380.0, 200.0))
    assert abs(prop_world_30.x() - prop_world_after_25.x()) < 0.2
    assert abs(prop_world_30.y() - prop_world_after_25.y()) < 0.2

    # Save / Load roundtrip preserves dynamic attach/release timeline
    f_out = tmp_path / "dynamic_grab.anim"
    save_project(st.doc, f_out)
    reloaded = load_project(f_out)
    r_rig, r_prop = reloaded.layers[0], reloaded.layers[1]
    assert get_bone_parent_at_frame(r_rig, knife_bone.id, 15.0) == hand.id
    assert get_bone_parent_at_frame(r_rig, knife_bone.id, 28.0) is None
    assert get_layer_bound_bone_at_frame(r_prop, 15.0) == hand.id
    assert get_layer_bound_bone_at_frame(r_prop, 28.0) is None
    win.close()
    win.deleteLater()
    QApplication.processEvents()


def test_options_bar_tool_name_and_bone_ctrl_lasso() -> None:
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QLabel

    from src.core.math.vec2 import Vec2
    from src.core.model.bones import Bone
    from src.core.model.document import Document
    from src.core.model.layers import BoneLayer

    _ensure_qapp()
    win = MainWindow()
    st = win.state
    vp = win.viewport

    b1 = Bone(id="b1", name="Spine", position=Vec2(200.0, 200.0), angle=0.0, length=80.0)
    b2 = Bone(id="b2", name="Neck", position=Vec2(80.0, 0.0), angle=0.0, length=60.0, parent_id="b1")
    rig = BoneLayer(name="Rig", bones=[b1, b2])
    st.set_document(Document(width=640, height=480, layers=[rig]))
    st.select_layer(rig.id)
    vp.resize(640, 480)

    # 1) Active tool name label appears in ToolOptionsBar for every tool (including Select Bone & Puppet Warp)
    for t_type, expected_txt in (
        (ToolType.SELECT_BONE, "Select Bone"),
        (ToolType.POSE_BONE, "Transform Bone"),
        (ToolType.PUPPET_WARP, "Puppet Warp"),
        (ToolType.SELECT, "Select Points"),
    ):
        st.set_tool(t_type)
        name_lbl = win.stage_container.tool_options_bar.findChild(QLabel, "ActiveToolNameLabel")
        assert name_lbl is not None and name_lbl.text() == expected_txt

    # 2) Select Bone + Ctrl+Drag draws a freehand Lasso around both bones and selects them
    st.set_tool(ToolType.SELECT_BONE)
    st.select_bone(None)
    st.bone_lasso_mode = False

    def _to_screen(sx: float, sy: float) -> QPointF:
        return vp._view_pan + QPointF(sx * vp._view_zoom, sy * vp._view_zoom)

    loop_stage = [(120.0, 120.0), (370.0, 120.0), (370.0, 240.0), (120.0, 240.0)]
    p0 = _to_screen(*loop_stage[0])
    # Ctrl+Drag directly on top of bone b1 (200, 200) must still start freehand Lasso (not single-pick)
    p_on_b1 = _to_screen(220.0, 200.0)
    vp.mousePressEvent(QMouseEvent(
        QMouseEvent.Type.MouseButtonPress, p_on_b1, p_on_b1,
        Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ControlModifier,
    ))
    assert vp._marquee_selecting_bones is True
    assert vp._active_lasso_drag is True
    for pt in [(120.0, 160.0), (370.0, 160.0), (370.0, 240.0), (120.0, 240.0)]:
        ps = _to_screen(*pt)
        vp.mouseMoveEvent(QMouseEvent(
            QMouseEvent.Type.MouseMove, ps, ps,
            Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ControlModifier,
        ))
    assert len(vp._lasso_points) >= 3
    p_end = _to_screen(120.0, 240.0)
    vp.mouseReleaseEvent(QMouseEvent(
        QMouseEvent.Type.MouseButtonRelease, p_end, p_end,
        Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.ControlModifier,
    ))
    assert set(st.selected_bone_ids) == {"b1", "b2"}

    # 3) Select Bone + Lasso mode checkbox toggled ON works cleanly without Ctrl
    st.select_bone(None)
    st.bone_lasso_mode = True
    vp.mousePressEvent(QMouseEvent(
        QMouseEvent.Type.MouseButtonPress, p0, p0,
        Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
    ))
    for pt in loop_stage[1:]:
        ps = _to_screen(*pt)
        vp.mouseMoveEvent(QMouseEvent(
            QMouseEvent.Type.MouseMove, ps, ps,
            Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
        ))
    assert vp._active_lasso_drag is True
    vp.mouseReleaseEvent(QMouseEvent(
        QMouseEvent.Type.MouseButtonRelease, p_end, p_end,
        Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
    ))
    assert set(st.selected_bone_ids) == {"b1", "b2"}
    win.close()
    win.deleteLater()
    QApplication.processEvents()
