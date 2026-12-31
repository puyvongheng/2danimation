"""Architectural boundary, asset integrity, rigging preset, and motion path tests."""
from __future__ import annotations

import math
import pathlib
import re
from pathlib import Path

from PySide6.QtWidgets import QApplication

from src.core.interpolation.evaluator import evaluate_layer_transform
from src.core.model.document import Document
from src.core.model.layers import VectorLayer
from src.core.model.types import InterpolationType, ToolType
from src.core.presets.cambodian_farmer_rig import create_cambodian_farmer_rig
from src.core.presets.creature_rigs import (
    build_rig_bird,
    build_rig_cat,
    build_rig_dog,
    build_rig_dragon,
    build_rig_elephant,
    build_rig_fish,
    build_rig_rabbit,
    build_rig_robot,
)
from src.core.presets.quadruped_fox_rig import build_rig_red_fox
from src.core.serialization.project_io import load_project, save_project
from src.ui.modern_tool_icons import make_modern_tool_icon
from src.ui.tool_options.hints import TOOL_DISPLAY_NAMES


def test_core_has_zero_pyside6_imports() -> None:
    """Enforce AGENTS.md rule: src/core/ MUST remain pure Python + NumPy."""
    core_root = pathlib.Path(__file__).resolve().parents[1] / "src" / "core"
    offenders: list[str] = []
    for py_file in sorted(core_root.rglob("*.py")):
        text = py_file.read_text(encoding="utf-8", errors="ignore")
        for lineno, line in enumerate(text.splitlines(), 1):
            if re.match(r"^\s*(from|import)\s+PySide6\b", line):
                offenders.append(f"{py_file.name}:{lineno}: {line.strip()}")
    assert not offenders, f"Forbidden PySide6 imports in src/core/: {offenders}"


def test_every_tool_has_icon_and_display_name() -> None:
    app = QApplication.instance() or QApplication([])
    assert app is not None
    missing_names = [t.name for t in ToolType if t not in TOOL_DISPLAY_NAMES]
    assert not missing_names, f"Missing display names: {missing_names}"
    null_icons = [t.name for t in ToolType if make_modern_tool_icon(t).isNull()]
    assert not null_icons, f"Null modern icons: {null_icons}"


def test_rig_presets_hierarchy_and_roundtrip(tmp_path: Path) -> None:
    for factory in (
        create_cambodian_farmer_rig,
        build_rig_red_fox,
        build_rig_bird,
        build_rig_dog,
        build_rig_cat,
        build_rig_rabbit,
        build_rig_fish,
        build_rig_elephant,
        build_rig_robot,
        build_rig_dragon,
    ):
        rig = factory()
        assert len(rig.bones) >= 3, f"{factory.__name__} has too few bones"
        assert len(rig.children) >= 1, f"{factory.__name__} has no child art layers"
        bone_ids = {b.id for b in rig.bones}
        for b in rig.bones:
            if b.parent_id is not None:
                assert b.parent_id in bone_ids, f"Orphan bone {b.name} -> {b.parent_id}"

        doc = Document(name="PresetRoundtrip", width=1280, height=720, layers=[rig])
        out = tmp_path / f"{factory.__name__}.anim"
        save_project(doc, out)
        loaded = load_project(out)
        assert len(loaded.layers) == 1
        assert len(loaded.layers[0].bones) == len(rig.bones)


def test_motion_path_auto_orient_roundtrip(tmp_path: Path) -> None:
    lyr = VectorLayer(name="Rocket")
    lyr.orient_to_motion_path = True
    lyr.orient_angle_offset = 0.0
    lyr.tracks["x"].set_keyframe(0, 0.0, InterpolationType.LINEAR)
    lyr.tracks["x"].set_keyframe(10, 100.0, InterpolationType.LINEAR)
    lyr.tracks["y"].set_keyframe(0, 0.0, InterpolationType.LINEAR)
    lyr.tracks["y"].set_keyframe(10, 100.0, InterpolationType.LINEAR)

    tf = evaluate_layer_transform(lyr, 5.0)
    assert math.isclose(tf.x, 50.0, abs_tol=1e-4)
    assert math.isclose(tf.y, 50.0, abs_tol=1e-4)
    assert math.isclose(tf.rotation, 45.0, abs_tol=1.0), f"Expected ~45 deg tangent, got {tf.rotation}"

    # Verify offset works (e.g. nose drawn pointing UP -> +90° offset)
    lyr.orient_angle_offset = 90.0
    tf2 = evaluate_layer_transform(lyr, 5.0)
    assert math.isclose(tf2.rotation, 135.0, abs_tol=1.0)

    doc = Document(name="OrientCheck", layers=[lyr])
    out = tmp_path / "orient.anim"
    save_project(doc, out)
    loaded = load_project(out)
    l2 = loaded.layers[0]
    assert l2.orient_to_motion_path is True
    assert math.isclose(l2.orient_angle_offset, 90.0, abs_tol=1e-6)


def test_keyframe_timing_reverse_scale_pingpong() -> None:
    from src.core.interpolation.timing import (
        bake_layer_ping_pong,
        reverse_layer_keyframes,
        scale_layer_timing,
    )

    lyr = VectorLayer(name="Ball")
    tx = lyr.tracks["x"]
    tx.set_keyframe(0, 10.0, InterpolationType.LINEAR)
    tx.set_keyframe(10, 50.0, InterpolationType.LINEAR)
    tx.set_keyframe(30, 100.0, InterpolationType.LINEAR)

    # Reverse across [0, 30]: 0->30, 10->20, 30->0
    assert reverse_layer_keyframes(lyr) == 3
    assert [(kf.frame, kf.value) for kf in tx.keyframes] == [(0, 100.0), (20, 50.0), (30, 10.0)]

    # Scale 2.0x (slow down): 0->0, 20->40, 30->60
    assert scale_layer_timing(lyr, 2.0) == 3
    assert [kf.frame for kf in tx.keyframes] == [0, 40, 60]

    # Bake ping-pong around f_max=60: adds 40->80 (50.0), 0->120 (100.0)
    assert bake_layer_ping_pong(lyr) == 2
    assert [(kf.frame, kf.value) for kf in tx.keyframes] == [
        (0, 100.0), (40, 50.0), (60, 10.0), (80, 50.0), (120, 100.0),
    ]

    # Verify EASE_IN <-> EASE_OUT and BACK_IN <-> BACK_OUT swap cleanly on reverse
    lyr2 = VectorLayer(name="EaseBall")
    t2 = lyr2.tracks["y"]
    t2.set_keyframe(0, 0.0, InterpolationType.EASE_IN)
    t2.set_keyframe(20, 100.0, InterpolationType.BACK_OUT)
    reverse_layer_keyframes(lyr2)
    assert t2.keyframes[0].interpolation == InterpolationType.BACK_IN
    assert t2.keyframes[1].interpolation == InterpolationType.EASE_OUT


def test_no_missing_common_imports_in_src() -> None:
    """Catch latent NameErrors for common Qt / stdlib symbols anywhere in src/."""
    import ast

    suspect = {
        "Qt", "QSize", "QPoint", "QPointF", "QRect", "QRectF", "QColor", "QIcon",
        "QPixmap", "QPainter", "QPainterPath", "QPen", "QBrush", "QPolygonF",
        "QFont", "QMenu", "QAction", "QLabel", "QPushButton", "QToolButton",
        "QHBoxLayout", "QVBoxLayout", "QComboBox", "QCheckBox", "QWidget",
        "QDialog", "QTimer", "QSettings", "math", "json", "copy", "re", "uuid",
        "Path", "os", "sys", "shutil",
    }
    src_root = pathlib.Path(__file__).resolve().parents[1] / "src"
    missing: list[str] = []
    for py_file in sorted(src_root.rglob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8", errors="ignore"), filename=str(py_file))
        bound: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                for a in node.names:
                    bound.add(a.asname or a.name.split(".")[0])
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                bound.add(node.name)
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id in suspect and node.id not in bound:
                missing.append(f"{py_file.relative_to(src_root).as_posix()}:{node.lineno}: {node.id}")
    assert not missing, f"Missing common imports: {missing}"


def test_composition_guides_render_and_never_pollute_export() -> None:
    """Verify Safe Margins, Rule of Thirds, and Center Crosshair draw cleanly on viewport only."""
    from PySide6.QtGui import QImage, QPainter

    from src.engine.renderer import render_document_frame
    from src.state.studio_state import StudioState
    from src.ui.viewport.widget import ViewportWidget

    app = QApplication.instance() or QApplication([])
    assert app is not None

    state = StudioState()
    vp = ViewportWidget(state)
    vp.resize(640, 360)
    vp.fit_to_view()

    # Export / render_document_frame ignores viewport composition guide toggles completely
    def _export_img() -> QImage:
        img = QImage(320, 180, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        render_document_frame(p, state.doc, 0, show_bones=False)
        p.end()
        return img

    base_export = _export_img()
    vp._show_safe_margins = True
    vp._show_rule_of_thirds = True
    vp._show_center_crosshair = True
    after_export = _export_img()
    assert base_export == after_export

    # Viewport overlays render without error and change viewport pixels when enabled
    pm_off = QImage(640, 360, QImage.Format.Format_ARGB32_Premultiplied)
    pm_off.fill(0xFFFFFFFF)
    vp._show_safe_margins = False
    vp._show_rule_of_thirds = False
    vp._show_center_crosshair = False
    p1 = QPainter(pm_off)
    vp._apply_view_transform(p1)
    vp._guides_overlay.draw_composition_guides(p1)
    p1.end()

    pm_on = QImage(640, 360, QImage.Format.Format_ARGB32_Premultiplied)
    pm_on.fill(0xFFFFFFFF)
    vp._show_safe_margins = True
    vp._show_rule_of_thirds = True
    vp._show_center_crosshair = True
    p2 = QPainter(pm_on)
    vp._apply_view_transform(p2)
    vp._guides_overlay.draw_composition_guides(p2)
    p2.end()
    assert pm_off != pm_on
    vp.close()


def test_quantize_keyframes_and_health_audit(tmp_path: Path) -> None:
    from src.core.diagnostics import audit_document_health
    from src.core.interpolation.timing import quantize_layer_keyframes
    from src.core.model.bones import Bone
    from src.core.model.layers import BoneLayer, ImageLayer

    # Quantize to 2s with STEP interpolation
    vl = VectorLayer(name="Hero")
    tx = vl.tracks["x"]
    tx.set_keyframe(0, 0.0, InterpolationType.SMOOTH)
    tx.set_keyframe(3, 10.0, InterpolationType.SMOOTH)
    tx.set_keyframe(5, 20.0, InterpolationType.SMOOTH)
    assert quantize_layer_keyframes(vl, step=2, set_step_interpolation=True) == 3
    assert all(kf.frame % 2 == 0 for kf in tx.keyframes)
    assert all(kf.interpolation == InterpolationType.STEP for kf in tx.keyframes)

    # Health audit detects missing image, orphan bone, duplicate ID
    bad_img = ImageLayer(name="MissingTex", image_path=str(tmp_path / "does_not_exist.png"))
    rig = BoneLayer(name="BrokenRig")
    rig.bones.append(Bone(name="Arm", parent_id="nonexistent_parent_id"))
    dup_a = VectorLayer(id="dup1", name="DupA")
    dup_b = VectorLayer(id="dup1", name="DupB")
    doc = Document(name="AuditTest", layers=[bad_img, rig, dup_a, dup_b])

    rep = audit_document_health(doc)
    cats = {i.category for i in rep.issues}
    assert "MissingImage" in cats
    assert "OrphanBone" in cats
    assert "DuplicateID" in cats
    assert rep.error_count >= 3
    assert "err" in rep.summary_line()


def test_ui_keeps_sharp_rectangular_corners() -> None:
    """Enforce sharp 0px Studio UI geometry across src/ui/ (circular radios/handles/stop dot exempt)."""
    ui_root = pathlib.Path(__file__).resolve().parents[1] / "src" / "ui"
    pat = re.compile(r"border-radius:\s*([1-9]\d*)px")
    offenders: list[str] = []
    for py_file in sorted(ui_root.rglob("*.py")):
        lines = py_file.read_text(encoding="utf-8", errors="ignore").splitlines()
        for lineno, line in enumerate(lines, 1):
            if not pat.search(line):
                continue
            ctx = "\n".join(lines[max(0, lineno - 3):lineno]).lower()
            if "handle" in ctx or "indicator" in ctx:
                continue
            if py_file.name == "fill_builders.py" and "sw.setStyleSheet" in line:
                continue
            offenders.append(f"{py_file.relative_to(ui_root).as_posix()}:{lineno}: {line.strip()[:80]}")
    assert not offenders, f"Unexpected rounded borders in src/ui/: {offenders}"


def test_stagger_children_cascade_timing() -> None:
    from src.core.interpolation.timing import stagger_children_timing
    from src.core.model.layers import GroupLayer, ImageLayer

    c1, c2, c3 = VectorLayer(name="L1"), VectorLayer(name="L2"), VectorLayer(name="L3")
    for ch in (c1, c2, c3):
        ch.tracks["x"].set_keyframe(0, 0.0, InterpolationType.LINEAR)
        ch.tracks["x"].set_keyframe(10, 100.0, InterpolationType.LINEAR)
    grp = GroupLayer(name="Cascade", children=[c1, c2, c3])

    assert stagger_children_timing(grp, step_frames=3) == 4
    assert [kf.frame for kf in c1.tracks["x"].keyframes] == [0, 10]
    assert [kf.frame for kf in c2.tracks["x"].keyframes] == [3, 13]
    assert [kf.frame for kf in c3.tracks["x"].keyframes] == [6, 16]

    # Reverse cascade adds another +6 to c1, +3 to c2, +0 to c3 -> all aligned at 6, 16
    assert stagger_children_timing(grp, step_frames=3, reverse=True) == 4
    assert [kf.frame for kf in c1.tracks["x"].keyframes] == [6, 16]
    assert [kf.frame for kf in c2.tracks["x"].keyframes] == [6, 16]
    assert [kf.frame for kf in c3.tracks["x"].keyframes] == [6, 16]


def test_deform_xy_matches_deform_point() -> None:
    from src.core.math.vec2 import Vec2
    from src.core.model.bones import Bone
    from src.core.model.layers import BoneLayer
    from src.core.model.shapes import VectorPoint
    from src.core.rigging.solver import (
        deform_point_with_bones,
        deform_xy_with_bones,
        solve_bone_layer_poses,
    )

    b = Bone(name="Arm", position=Vec2(10.0, 20.0), angle=0.0, length=80.0)
    rig = BoneLayer(name="TestRig", bones=[b])
    rest = solve_bone_layer_poses(rig, 0.0, use_rest_pose=True)
    rig.bone_tracks[f"{b.id}:angle"] = rig.tracks["rotation"].__class__(property_name=f"{b.id}:angle", default_value=0.0)
    rig.bone_tracks[f"{b.id}:angle"].set_keyframe(10, 45.0, InterpolationType.LINEAR)
    curr = solve_bone_layer_poses(rig, 10.0, use_rest_pose=False)

    pt = VectorPoint(Vec2(90.0, 20.0), bone_weights={b.id: 1.0})
    vp = deform_point_with_bones(pt, rest, curr)
    sx, sy = deform_xy_with_bones(90.0, 20.0, pt.bone_weights, rest, curr)
    assert math.isclose(vp.x, sx, abs_tol=1e-9)
    assert math.isclose(vp.y, sy, abs_tol=1e-9)


def test_all_layer_settings_roundtrip(tmp_path: Path) -> None:
    """Prevent silent data loss on save/load for all Layer/ImageLayer/ParticleLayer flags."""
    from src.core.model.layers import ImageLayer, ParticleLayer

    vl = VectorLayer(name="AllFlags")
    checks = {
        "flip_h": True, "flip_v": True, "layer_color": "Red", "dont_render": True,
        "hide_in_editing": True, "ignored_by_layer_selector": True,
        "expand_mask_pixel": True, "noisy_fills": True, "noise_animated": True,
        "noise_extra_sketchy": True, "noise_offset": 9.5, "noise_scale": 64.0,
        "noise_interval": 3, "noise_line_count": 2, "comments": "hero note",
        "scale_compensation": False, "immune_to_camera": True, "immune_to_dof": True,
        "sort_layers_by_depth": True, "sort_by_true_distance": True,
        "pixelation": 8, "comp_noise": 5, "animated_effects": True,
        "show_paths": False, "show_fills": False, "show_strokes": False,
        "show_shape_effects": False, "show_brushes": False, "show_masking": False,
        "show_layer_effects": False, "show_labels": False, "show_images": False,
        "embedded_script": "pass", "use_hsv_modifier": True, "auto_shading_threshold": 4,
    }
    for k, v in checks.items():
        setattr(vl, k, v)
    il = ImageLayer(
        name="Clip",
        loop_movie=True,
        play_backwards=True,
        persist_first_frame=True,
        persist_last_frame=True,
        movie_fps=30,
    )
    pl = ParticleLayer(name="Rain", seed=999)
    doc = Document(name="AllFlagsRT", layers=[vl, il, pl])
    out = tmp_path / "all_flags.anim"
    save_project(doc, out)
    loaded = load_project(out)
    v2, i2, p2 = loaded.layers
    lost = [k for k, v in checks.items() if getattr(v2, k) != v]
    assert not lost, f"Lost Layer fields on round-trip: {lost}"
    for k in ("loop_movie", "play_backwards", "persist_first_frame", "persist_last_frame", "movie_fps"):
        assert getattr(i2, k) == getattr(il, k), f"Lost ImageLayer.{k}"
    assert p2.seed == 999


def test_audio_bone_style_full_roundtrip(tmp_path: Path) -> None:
    """Prevent silent data loss on save/load for AudioTrack, Bone constraints, and ShapeStyle effects."""
    from src.core.model.bones import Bone
    from src.core.model.document import AudioTrack
    from src.core.model.layers import BoneLayer
    from src.core.model.shapes import make_ellipse_path

    vp = make_ellipse_path(100, 100, 40, 40)
    style_checks = {
        "brush_align_to_curve": False, "brush_random_order": False, "brush_merge_alpha": True,
        "brush_tint_stroke": False, "brush_line_boil": True, "brush_jitter_angle": 15.0,
        "brush_spacing": 0.65, "brush_size_amp": 0.4, "brush_size_scale": 0.7,
        "brush_rand_interval": 3, "brush_angle_drift": 12.0, "texture_offset_x": 8.0,
        "texture_offset_y": -4.0, "fill_effect": "shaded", "fill_effect2": "spots",
        "stroke_effect": "crayon", "shaded_angle": 45.0, "shaded_offset": 22.0,
        "shaded_blur": 14.0, "crayon_density": 70, "crayon_line_width": 6.5,
        "splotchy_scale": 60.0, "spots_scale": 24.0,
    }
    for k, v in style_checks.items():
        setattr(vp.style, k, v)
    vl = VectorLayer(name="Styled", paths=[vp])

    b_checks = {
        "rest_length": 75.0, "pos_control_bone_id": "ctrl_p", "pos_control_scale_x": 0.5,
        "pos_control_scale_y": -0.5, "pos_control_delay": 2.0,
        "scale_control_bone_id": "ctrl_s", "scale_control_scale": 1.4, "scale_control_delay": 1.0,
    }
    b = Bone(name="Limb")
    for k, v in b_checks.items():
        setattr(b, k, v)
    bl = BoneLayer(
        name="Rig",
        bones=[b],
        binding_mode="region",
        allow_nested_control=False,
        action_clips=[{"name": "walk", "start": 0, "end": 24}],
    )
    aud = AudioTrack(id="aud_1", name="VO", file_path="vo.wav", character_id="hero_1")

    from src.core.model.layers import LightLayer, Mesh3DLayer
    ll = LightLayer(name="Sun", light_z=240.0, volumetric_rays=12)
    m3 = Mesh3DLayer(
        name="Box3D",
        material_preset="metal",
        roughness=0.18,
        metallic=0.92,
        light_azimuth=120.0,
        light_elevation=38.0,
        cast_shadow=True,
        map_art_path="tex.png",
    )

    doc = Document(name="FullRT", layers=[vl, bl, ll, m3], audio_tracks=[aud])
    out = tmp_path / "full_rt.anim"
    save_project(doc, out)
    loaded = load_project(out)

    st2 = loaded.layers[0].paths[0].style
    for k, v in style_checks.items():
        assert getattr(st2, k) == v, f"Lost ShapeStyle.{k}"
    bl2 = loaded.layers[1]
    assert bl2.binding_mode == "region"
    assert bl2.allow_nested_control is False
    assert bl2.action_clips == [{"name": "walk", "start": 0, "end": 24}]
    b2 = bl2.bones[0]
    for k, v in b_checks.items():
        assert getattr(b2, k) == v, f"Lost Bone.{k}"
    ll2 = loaded.layers[2]
    assert ll2.light_z == 240.0
    assert ll2.volumetric_rays == 12
    m32 = loaded.layers[3]
    assert m32.material_preset == "metal"
    assert math.isclose(m32.roughness, 0.18)
    assert math.isclose(m32.metallic, 0.92)
    assert math.isclose(m32.light_azimuth, 120.0)
    assert math.isclose(m32.light_elevation, 38.0)
    assert m32.cast_shadow is True
    assert m32.map_art_path == "tex.png"
    assert loaded.audio_tracks[0].character_id == "hero_1"


def test_keyframe_and_smart_action_roundtrip(tmp_path: Path) -> None:
    """Ensure Keyframe inspector properties and SmartBoneAction tracks survive save/load."""
    from src.core.model.bones import Bone, SmartBoneAction
    from src.core.model.keyframes import KeyframeTrack
    from src.core.model.layers import BoneLayer

    vl = VectorLayer(name="CycleBox")
    tx = vl.tracks["x"]
    tx.set_keyframe(12, 150.0, InterpolationType.CYCLE)
    kf = tx.keyframes[0]
    kf.cycle_mode = "relative"
    kf.cycle_target = 6
    kf.cycle_additive = True
    kf.hold_duration = 3
    kf.bounce_count = 7
    kf.bounce_scale = 0.75
    kf.stagger = True

    b = Bone(name="Dial")
    bt = KeyframeTrack(property_name=f"{b.id}:angle", default_value=0.0)
    bt.set_keyframe(10, 45.0, InterpolationType.LINEAR)
    pt = KeyframeTrack(property_name="p0:x", default_value=0.0)
    pt.set_keyframe(10, 18.0, InterpolationType.LINEAR)
    sa = SmartBoneAction(
        id="sa1",
        name="Turn",
        bone_id=b.id,
        action_bone_tracks={f"{b.id}:angle": bt},
        action_point_tracks={"lyr_1": {"p0:x": pt}},
        bone_angle_deltas={"b_other": 22.5},
    )
    bl = BoneLayer(name="Rig", bones=[b], smart_actions=[sa])
    doc = Document(name="KF_SA_RT", layers=[vl, bl])
    out = tmp_path / "kf_sa_rt.anim"
    save_project(doc, out)
    loaded = load_project(out)

    kf2 = loaded.layers[0].tracks["x"].keyframes[0]
    assert kf2.cycle_mode == "relative"
    assert kf2.cycle_target == 6
    assert kf2.cycle_additive is True
    assert kf2.hold_duration == 3
    assert kf2.bounce_count == 7
    assert math.isclose(kf2.bounce_scale, 0.75)
    assert kf2.stagger is True

    sa2 = loaded.layers[1].smart_actions[0]
    assert f"{b.id}:angle" in sa2.action_bone_tracks
    assert sa2.action_bone_tracks[f"{b.id}:angle"].keyframes[0].value == 45.0
    assert sa2.action_point_tracks["lyr_1"]["p0:x"].keyframes[0].value == 18.0
    assert sa2.bone_angle_deltas == {"b_other": 22.5}


def test_dont_render_and_hide_in_editing_modes() -> None:
    """Guide layers (dont_render) show on stage but never export; hide_in_editing does the inverse."""
    from PySide6.QtGui import QImage, QPainter

    from src.core.model.shapes import make_rectangle_path
    from src.engine.renderer import render_document_frame, render_to_qimage

    app = QApplication.instance() or QApplication([])
    assert app is not None

    guide = VectorLayer(name="SketchGuide", paths=[make_rectangle_path(60, 60, 80, 80)])
    guide.paths[0].style.fill_color = "#FF0000"
    guide.dont_render = True
    doc = Document(name="RenderFlags", width=200, height=200, background_color="#FFFFFF", layers=[guide])

    # Stage edit view draws dont_render layer
    edit_img = QImage(200, 200, QImage.Format.Format_RGBA8888)
    edit_img.fill(0xFFFFFFFF)
    p = QPainter(edit_img)
    render_document_frame(p, doc, 0, show_bones=False, is_export=False)
    p.end()
    assert edit_img.pixelColor(100, 100).red() == 255 and edit_img.pixelColor(100, 100).green() == 0

    # Export omits dont_render layer
    exp_img = render_to_qimage(doc, 0, show_bones=False, is_export=True)
    assert exp_img.pixelColor(100, 100).green() == 255

    # Inverse: hide_in_editing hides on stage, still renders on export
    guide.dont_render = False
    guide.hide_in_editing = True
    edit_img2 = QImage(200, 200, QImage.Format.Format_RGBA8888)
    edit_img2.fill(0xFFFFFFFF)
    p2 = QPainter(edit_img2)
    render_document_frame(p2, doc, 0, show_bones=False, is_export=False)
    p2.end()
    assert edit_img2.pixelColor(100, 100).green() == 255
    exp_img2 = render_to_qimage(doc, 0, show_bones=False, is_export=True)
    assert exp_img2.pixelColor(100, 100).red() == 255 and exp_img2.pixelColor(100, 100).green() == 0


def test_immune_to_camera_locks_layer_during_pan_zoom() -> None:
    """Layers with immune_to_camera=True stay screen-locked even when camera pans or zooms."""
    from src.core.model.shapes import make_rectangle_path
    from src.engine.renderer import render_to_qimage

    app = QApplication.instance() or QApplication([])
    assert app is not None

    hud = VectorLayer(name="HUDLogo", paths=[make_rectangle_path(0, 0, 40, 40)])
    hud.paths[0].style.fill_color = "#00FF00"
    hud.paths[0].style.stroke_enabled = False
    hud.immune_to_camera = True
    doc = Document(name="CamImmune", width=200, height=200, background_color="#FFFFFF", layers=[hud])
    doc.camera_tracks["x"].default_value = 90.0
    doc.camera_tracks["zoom"].default_value = 2.0

    img = render_to_qimage(doc, 0, show_bones=False, is_export=True)
    # Still at top-left (20, 20) despite camera pan x=90 & zoom=2.0
    assert img.pixelColor(20, 20).green() == 255 and img.pixelColor(20, 20).red() == 0

    # Turn immunity off -> moves away from (20, 20)
    hud.immune_to_camera = False
    img2 = render_to_qimage(doc, 0, show_bones=False, is_export=True)
    assert img2.pixelColor(20, 20).red() == 255


def test_beat_detect_24bit_wav(tmp_path: Path) -> None:
    import wave

    import numpy as np

    from src.core.audio.beat_detect import detect_beat_frames

    sr = 2400
    n_samples = sr * 2  # 2 seconds
    sig = np.zeros(n_samples, dtype=np.int32)
    for beat_sec in (0.5, 1.0, 1.5):
        s = int(beat_sec * sr)
        sig[s : s + 80] = 6000000
    raw24 = np.stack([sig & 0xFF, (sig >> 8) & 0xFF, (sig >> 16) & 0xFF], axis=1).astype(np.uint8).tobytes()
    wav_path = tmp_path / "beats24.wav"
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(3)
        wf.setframerate(sr)
        wf.writeframes(raw24)

    beats = detect_beat_frames(wav_path, fps=24, total_frames=48)
    assert len(beats) >= 2, f"Expected >=2 beats from 24-bit WAV, got {beats}"


def test_relink_missing_media(tmp_path: Path) -> None:
    from src.core.diagnostics import audit_document_health, relink_missing_media
    from src.core.model.document import AudioTrack
    from src.core.model.layers import ImageLayer

    sub = tmp_path / "assets" / "sub"
    sub.mkdir(parents=True)
    real_img = sub / "hero.png"
    real_img.write_bytes(b"PNG")
    real_aud = sub / "voice.wav"
    real_aud.write_bytes(b"RIFF")

    img = ImageLayer(name="Hero", image_path=str(tmp_path / "deleted_temp" / "HERO.png"))
    aud = AudioTrack(id="a1", name="VO", file_path=str(tmp_path / "old" / "voice.wav"))
    doc = Document(name="RelinkTest", layers=[img], audio_tracks=[aud])

    assert audit_document_health(doc).error_count == 2
    relinked = relink_missing_media(doc, tmp_path / "assets")
    assert len(relinked) == 2
    assert Path(img.image_path) == real_img
    assert Path(aud.file_path) == real_aud
    assert audit_document_health(doc).error_count == 0


def test_pose_library_and_expression_switch(tmp_path: Path) -> None:
    from src.core.rigging.expressions import EXPRESSION_LIBRARY, apply_expression_to_bone_layer, build_expression_switch
    from src.core.rigging.pose_library import (
        apply_pose_to_bone_layer,
        delete_pose_file,
        extract_pose_from_bone_layer,
        list_saved_poses,
        save_pose_file,
    )

    rig = build_rig_red_fox()
    head = next((b for b in rig.bones if "head" in b.name.lower()), rig.bones[0])
    sw = build_expression_switch(head.id)
    assert len(sw.children) == len(EXPRESSION_LIBRARY) == 12
    assert apply_expression_to_bone_layer(rig, "Happy", 12) is True

    # Pose extract -> save (Khmer name) -> list -> apply -> delete
    pose = extract_pose_from_bone_layer(rig, "លោតកណ្តាលអាកាស", frame=0)
    assert len(pose["bones"]) >= 5
    out_p = save_pose_file(pose, root=tmp_path)
    listed = list_saved_poses(root=tmp_path)
    assert len(listed) == 1 and listed[0][0] == "លោតកណ្តាលអាកាស"
    assert apply_pose_to_bone_layer(rig, listed[0][2], frame=24) >= 5
    delete_pose_file(out_p)
    assert list_saved_poses(root=tmp_path) == []


def test_pixelation_comp_noise_and_group_export_flag() -> None:
    """Verify Layer.pixelation, Layer.comp_noise, and GroupLayer hide_in_editing export behavior."""
    from src.core.model.layers import GroupLayer, ImageLayer
    from src.core.model.shapes import make_ellipse_path, make_rectangle_path
    from src.engine.rendering.layer_dispatch import _has_only_vector_descendants
    from src.engine.renderer import render_to_qimage

    app = QApplication.instance() or QApplication([])
    assert app is not None

    # 1. _has_only_vector_descendants respects is_export for hide_in_editing non-vector children
    hidden_img = ImageLayer(name="HiddenGuide", image_path="", hide_in_editing=True)
    vec_child = VectorLayer(name="V", paths=[make_rectangle_path(40, 40, 120, 120)])
    grp = GroupLayer(name="G", children=[vec_child, hidden_img])
    assert _has_only_vector_descendants(grp, is_export=False) is True
    assert _has_only_vector_descendants(grp, is_export=True) is False

    # 2. Pixelation & comp_noise visibly alter rendered output and stay deterministic
    disc = VectorLayer(name="Disc", paths=[make_ellipse_path(100, 100, 60, 60)])
    disc.paths[0].style.fill_color = "#2288EE"
    disc.paths[0].style.stroke_enabled = False
    doc = Document(name="FxComp", width=200, height=200, background_color="#FFFFFF", layers=[disc])
    clean_img = render_to_qimage(doc, 0, show_bones=False, is_export=True)

    disc.comp_noise = 60
    noise_a = render_to_qimage(doc, 0, show_bones=False, is_export=True)
    noise_b = render_to_qimage(doc, 0, show_bones=False, is_export=True)
    # Deterministic on same frame and genuinely altered inside shape
    assert noise_a.pixelColor(100, 100) == noise_b.pixelColor(100, 100)
    diffs = sum(
        1
        for x in range(80, 120, 4)
        for y in range(80, 120, 4)
        if noise_a.pixelColor(x, y) != clean_img.pixelColor(x, y)
    )
    assert diffs > 10

    disc.comp_noise = 0
    disc.pixelation = 20
    pix_img = render_to_qimage(doc, 0, show_bones=False, is_export=True)
    # Edge pixel differences indicate blocky pixelation replaced smooth ellipse curve
    edge_diffs = sum(
        1
        for x in range(40, 160, 2)
        for y in (48, 52, 148, 152)
        if pix_img.pixelColor(x, y) != clean_img.pixelColor(x, y)
    )
    assert edge_diffs > 0

    # 3. auto_shading_threshold turns blurred shading into crisp two-tone cel cutoff
    disc.pixelation = 0
    disc.shading_enabled = True
    disc.shading_offset = 18.0
    disc.shading_blur = 14.0
    disc.shading_color = "#000000"
    disc.auto_shading_threshold = 0
    smooth_sh = render_to_qimage(doc, 0, show_bones=False, is_export=True)
    disc.auto_shading_threshold = 90
    cel_sh = render_to_qimage(doc, 0, show_bones=False, is_export=True)
    # Binarized cel shading yields far fewer intermediate blue shades than smooth blur
    smooth_blues = len({smooth_sh.pixelColor(x, y).blue() for x in range(45, 155, 2) for y in range(45, 155, 2)})
    cel_blues = len({cel_sh.pixelColor(x, y).blue() for x in range(45, 155, 2) for y in range(45, 155, 2)})
    assert cel_blues < smooth_blues


def test_keyframe_stagger_modifier_evaluation() -> None:
    from src.core.interpolation.evaluator import evaluate_track
    from src.core.model.keyframes import Keyframe, KeyframeTrack
    from src.core.model.types import InterpolationType

    tr_lin = KeyframeTrack(
        "x",
        0.0,
        [
            Keyframe(frame=0, value=0.0, interpolation=InterpolationType.LINEAR, stagger=False),
            Keyframe(frame=24, value=100.0, interpolation=InterpolationType.LINEAR),
        ],
    )
    tr_stg = KeyframeTrack(
        "x",
        0.0,
        [
            Keyframe(frame=0, value=0.0, interpolation=InterpolationType.LINEAR, stagger=True),
            Keyframe(frame=24, value=100.0, interpolation=InterpolationType.LINEAR),
        ],
    )
    assert evaluate_track(tr_stg, 0.0) == 0.0
    assert evaluate_track(tr_stg, 24.0) == 100.0
    # Alternating stepped tremor differs from plain linear at mid-span frames
    assert evaluate_track(tr_stg, 6.0) != evaluate_track(tr_lin, 6.0)
    assert evaluate_track(tr_stg, 10.0) != evaluate_track(tr_lin, 10.0)
    assert (evaluate_track(tr_stg, 6.0) - evaluate_track(tr_lin, 6.0)) * (
        evaluate_track(tr_stg, 10.0) - evaluate_track(tr_lin, 10.0)
    ) < 0.0


def test_sort_layers_by_depth_and_vector_antialiasing() -> None:
    from src.core.model.layers import GroupLayer
    from src.core.model.shapes import make_ellipse_path, make_rectangle_path
    from src.engine.renderer import render_to_qimage

    app = QApplication.instance() or QApplication([])
    assert app is not None

    red = VectorLayer(name="Red", paths=[make_rectangle_path(40, 40, 80, 80)])
    red.paths[0].style.fill_color = "#FF0000"
    red.paths[0].style.stroke_enabled = False
    red.tracks["z"].default_value = 50.0  # closer -> drawn last (on top)

    blue = VectorLayer(name="Blue", paths=[make_rectangle_path(40, 40, 80, 80)])
    blue.paths[0].style.fill_color = "#0000FF"
    blue.paths[0].style.stroke_enabled = False
    blue.tracks["z"].default_value = -50.0  # farther -> drawn first (behind)

    # Order in tree puts blue AFTER red (would normally paint blue on top)
    grp = GroupLayer(name="DepthGrp", children=[red, blue], sort_layers_by_depth=True)
    doc = Document(name="ZSort", width=160, height=160, background_color="#FFFFFF", layers=[grp])
    img_sorted = render_to_qimage(doc, 0, show_bones=False, is_export=True)
    assert img_sorted.pixelColor(80, 80).red() == 255 and img_sorted.pixelColor(80, 80).blue() == 0

    grp.sort_layers_by_depth = False
    img_flat = render_to_qimage(doc, 0, show_bones=False, is_export=True)
    assert img_flat.pixelColor(80, 80).blue() == 255 and img_flat.pixelColor(80, 80).red() == 0

    # VectorLayer.antialiasing=False eliminates intermediate edge blends on an ellipse
    el = VectorLayer(name="SharpEl", paths=[make_ellipse_path(80, 80, 50, 50)], antialiasing=False)
    el.paths[0].style.fill_color = "#000000"
    el.paths[0].style.stroke_enabled = False
    doc2 = Document(name="NoAA", width=160, height=160, background_color="#FFFFFF", layers=[el])
    img_noaa = render_to_qimage(doc2, 0, show_bones=False, is_export=True)
    vals_noaa = {img_noaa.pixelColor(x, y).red() for x in range(28, 132) for y in range(28, 132)}
    assert vals_noaa <= {0, 255}


def test_selector_ignore_layer_fx_toggle_and_particle_start() -> None:
    from src.core.math.vec2 import Vec2
    from src.core.model.layers import ParticleLayer
    from src.core.model.shapes import make_rectangle_path
    from src.engine.renderer import render_to_qimage
    from src.state.studio_state import StudioState
    from src.ui.viewport.geometry import ViewportGeometry

    app = QApplication.instance() or QApplication([])
    assert app is not None

    # 1. show_layer_effects=False bypasses fill overlay & drop shadow cleanly
    sq = VectorLayer(name="Sq", paths=[make_rectangle_path(40, 40, 60, 60)])
    sq.paths[0].style.fill_color = "#FF0000"
    sq.paths[0].style.stroke_enabled = False
    sq.fill_overlay_enabled = True
    sq.fill_overlay_color = "#00FF00"
    sq.fill_overlay_opacity = 1.0
    doc = Document(name="FxToggle", width=160, height=160, background_color="#FFFFFF", layers=[sq])
    with_fx = render_to_qimage(doc, 0, show_bones=False, is_export=True)
    assert with_fx.pixelColor(70, 70).green() == 255
    sq.show_layer_effects = False
    no_fx = render_to_qimage(doc, 0, show_bones=False, is_export=True)
    assert no_fx.pixelColor(70, 70).red() == 255

    # 2. ignored_by_layer_selector makes a top layer click-through
    fg = VectorLayer(name="BGOverlay", paths=[make_rectangle_path(0, 0, 160, 160)])
    bg = VectorLayer(name="Char", paths=[make_rectangle_path(40, 40, 60, 60)])
    st = StudioState()
    st.doc = Document(name="PickTest", width=160, height=160, layers=[bg, fg])

    class _DummyVP:
        _state = st
        _view_zoom = 1.0
        _view_pan = Vec2(0.0, 0.0)

    geom = ViewportGeometry(_DummyVP())
    assert geom.pick_layer_at(Vec2(70.0, 70.0)) is fg
    fg.ignored_by_layer_selector = True
    assert geom.pick_layer_at(Vec2(70.0, 70.0)) is bg

    # 3. ParticleLayer on_at_start=False renders empty at frame 0
    pl = ParticleLayer(name="Rain", particle_preset="rain", particle_count=40, on_at_start=False)
    pdoc = Document(name="PStart", width=200, height=200, background_color="#FFFFFF", layers=[pl])
    img_f0 = render_to_qimage(pdoc, 0, show_bones=False, is_export=True)
    non_white = sum(1 for x in range(0, 200, 4) for y in range(0, 200, 4) if img_f0.pixelColor(x, y).rgb() != 0xFFFFFFFF)
    assert non_white == 0


def test_diagnostics_detect_and_repair_dangling_references() -> None:
    from src.core.diagnostics import audit_document_health, repair_dangling_references
    from src.core.model.bones import Bone
    from src.core.model.layers import BoneLayer

    b1 = Bone(id="b_ok", name="Root", parent_id="b_gone", target_bone_id="b_ik_gone", angle_control_bone_id="b_ctrl_gone")
    rig = BoneLayer(name="Rig", bones=[b1])
    lyr = VectorLayer(
        name="Prop",
        follow_path_layer_id="missing_path",
        curver_layer_id="missing_curver",
        mesh_layer_id="missing_mesh",
        bound_bone_id="missing_bone",
    )
    doc = Document(name="DangleTest", layers=[rig, lyr])
    rep = audit_document_health(doc)
    cats = {i.category for i in rep.issues}
    assert {"OrphanBone", "BrokenIKTarget", "BrokenBoneControl", "BrokenFollowPath", "BrokenCurverRef", "BrokenMeshRef", "BrokenBoneBinding"} <= cats

    fixed = repair_dangling_references(doc)
    assert len(fixed) == 7
    assert b1.parent_id is None and b1.target_bone_id is None and b1.angle_control_bone_id is None
    assert lyr.follow_path_layer_id is None and lyr.curver_layer_id is None and lyr.mesh_layer_id is None and lyr.bound_bone_id is None
    rep_after = audit_document_health(doc)
    assert rep_after.error_count == 0 and rep_after.warning_count == 0


def test_simplify_layer_keyframes() -> None:
    from src.core.interpolation.timing import simplify_layer_keyframes
    from src.core.model.keyframes import Keyframe
    from src.core.model.types import InterpolationType

    lyr = VectorLayer(name="Simplify")
    lyr.tracks["x"].keyframes = [
        Keyframe(0, 0.0, InterpolationType.LINEAR),
        Keyframe(10, 25.0, InterpolationType.LINEAR),   # exact collinear -> drop
        Keyframe(20, 50.0, InterpolationType.LINEAR),   # exact collinear -> drop
        Keyframe(30, 80.0, InterpolationType.LINEAR),   # bend -> keep!
        Keyframe(40, 100.0, InterpolationType.LINEAR),  # endpoint -> keep!
    ]
    lyr.tracks["y"].keyframes = [
        Keyframe(0, 10.0, InterpolationType.SMOOTH),
        Keyframe(10, 10.0, InterpolationType.SMOOTH),   # flat -> drop
        Keyframe(20, 10.0, InterpolationType.SMOOTH),   # endpoint -> keep!
    ]
    removed = simplify_layer_keyframes(lyr, tolerance=0.05)
    assert removed == 2
    assert [k.frame for k in lyr.tracks["x"].keyframes] == [0, 20, 30, 40]
    assert [k.frame for k in lyr.tracks["y"].keyframes] == [0, 20]


def test_reset_selected_layer_transform() -> None:
    from src.state.studio_state import StudioState

    app = QApplication.instance() or QApplication([])
    assert app is not None
    lyr = VectorLayer(name="Box")
    lyr.tracks["x"].default_value = 123.0
    lyr.tracks["scale_x"].default_value = 2.5
    lyr.tracks["rotation"].default_value = 45.0
    lyr.tracks["opacity"].default_value = 0.4
    st = StudioState()
    st.doc = Document(name="ResetTF", layers=[lyr])
    st.select_layer(lyr.id)

    st.current_frame = 0
    assert st.reset_selected_layer_transform() is True
    assert lyr.tracks["x"].default_value == 0.0
    assert lyr.tracks["scale_x"].default_value == 1.0
    assert lyr.tracks["rotation"].default_value == 0.0
    assert lyr.tracks["opacity"].default_value == 1.0

    # At non-zero frame, inserts neutral keyframes without wiping Frame 0 defaults
    lyr.tracks["x"].default_value = 80.0
    st.current_frame = 24
    assert st.reset_selected_layer_transform() is True
    assert lyr.tracks["x"].default_value == 80.0
    assert any(k.frame == 24 and k.value == 0.0 for k in lyr.tracks["x"].keyframes)


def test_insert_text_dialog_undo_redo() -> None:
    from src.state.studio_state import StudioState
    from src.ui.components.insert_text_dialog import InsertTextDialog

    app = QApplication.instance() or QApplication([])
    assert app is not None
    st = StudioState()
    st.doc = Document(name="TextUndo", layers=[])
    dlg = InsertTextDialog(st)
    dlg._text_edit.setPlainText("Hello!")
    dlg._on_accept()
    assert len(st.doc.layers) == 1
    assert st.undo_stack.canUndo()
    st.undo_stack.undo()
    assert len(st.doc.layers) == 0
    st.undo_stack.redo()
    assert len(st.doc.layers) == 1
    dlg.close()


def test_exporter_even_dims_and_svg_guide_skip(tmp_path: Path) -> None:
    from src.core.model.shapes import make_ellipse_path, make_rectangle_path
    from src.engine.exporter import _ensure_even_dimensions, export_single_svg, export_svg_sequence

    assert _ensure_even_dimensions(1081, 721, "mp4") == (1082, 722)
    assert _ensure_even_dimensions(1081, 721, "webm") == (1082, 722)
    assert _ensure_even_dimensions(1081, 721, "gif") == (1081, 721)

    art = VectorLayer(name="RealArt", paths=[make_ellipse_path(50, 50, 30, 30)])
    guide = VectorLayer(name="HiddenGuide", paths=[make_rectangle_path(0, 0, 80, 80)], dont_render=True)
    doc = Document(name="SvgExp", width=100, height=100, layers=[art, guide])
    one_p = export_single_svg(doc, tmp_path / "single.svg", frame=0.0)
    assert one_p.exists() and " C " in one_p.read_text(encoding="utf-8")
    assert export_svg_sequence(doc, tmp_path, 0, 0) == 1
    svg_txt = (tmp_path / "frame_0000.svg").read_text(encoding="utf-8")
    assert 'id="RealArt"' in svg_txt
    assert 'id="HiddenGuide"' not in svg_txt
    # Smooth ellipse exports true cubic Bezier commands instead of jagged L-polygon segments
    assert " C " in svg_txt


def test_camera_path_and_snap_to_grid() -> None:
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QImage, QPainter

    from src.core.math.vec2 import Vec2
    from src.core.model.keyframes import Keyframe, KeyframeTrack
    from src.engine.renderer import render_to_qimage
    from src.state.studio_state import StudioState
    from src.ui.viewport.widget import ViewportWidget

    app = QApplication.instance() or QApplication([])
    assert app is not None
    doc = Document(name="CamGrid", width=400, height=200, layers=[])
    doc.camera_tracks["x"] = KeyframeTrack(
        property_name="x",
        default_value=0.0,
        keyframes=[Keyframe(frame=0, value=-80.0), Keyframe(frame=20, value=80.0)],
    )
    doc.camera_tracks["y"] = KeyframeTrack(
        property_name="y",
        default_value=0.0,
        keyframes=[Keyframe(frame=0, value=0.0), Keyframe(frame=10, value=-40.0), Keyframe(frame=20, value=0.0)],
    )
    st = StudioState()
    st.doc = doc
    vp = ViewportWidget(st)
    vp.resize(640, 360)
    vp._view_zoom = 1.0
    vp._view_pan = QPointF(120.0, 80.0)

    # 1. Camera path draws onto viewport without polluting headless export
    vp._show_camera_path = True
    img_off = QImage(640, 360, QImage.Format.Format_ARGB32_Premultiplied)
    img_off.fill(Qt.GlobalColor.white)
    img_on = QImage(640, 360, QImage.Format.Format_ARGB32_Premultiplied)
    img_on.fill(Qt.GlobalColor.white)
    p = QPainter(img_on)
    vp._apply_view_transform(p)
    vp._guides_overlay.draw_camera_path(p)
    p.end()
    assert img_on != img_off
    exp = render_to_qimage(doc, 0.0, 200, 100)
    # Export background matches document bg (#F5F7FA) with no amber path pixels
    bg_px = exp.pixelColor(200, 100)
    assert (bg_px.red(), bg_px.green(), bg_px.blue()) == (245, 247, 250)

    # 2. Snap to Grid overlay + snapping math (stage point, rect move, draw endpoint)
    vp._snap_to_grid = True
    vp._grid_size = 20.0
    img_grid = QImage(640, 360, QImage.Format.Format_ARGB32_Premultiplied)
    img_grid.fill(Qt.GlobalColor.white)
    p2 = QPainter(img_grid)
    vp._apply_view_transform(p2)
    vp._guides_overlay.draw_snap_grid(p2)
    p2.end()
    assert img_grid != img_off

    snapped = vp._snap_engine.snap_stage_point_to_guides(Vec2(27.0, 53.0))
    assert snapped.x == 20.0 and snapped.y == 60.0
    bypassed = vp._snap_engine.snap_stage_point_to_guides(Vec2(27.0, 53.0), disabled=True)
    assert bypassed.x == 27.0 and bypassed.y == 53.0
    rx, ry = vp._snap_engine.snap_rect_move_to_guides(10.0, 10.0, QRectF(10.0, 10.0, 40.0, 40.0), 13.0, 27.0, [])
    assert rx == 20.0 and ry == 40.0
    _, ep = vp._snap_engine.snap_draw_shape_points(Vec2(0.0, 0.0), Vec2(71.0, 49.0), Qt.KeyboardModifier.NoModifier)
    assert ep.x == 80.0 and ep.y == 40.0
    vp.close()


def test_vector_display_flags_and_gap_filling() -> None:
    from PySide6.QtGui import QColor

    from src.core.model.layers import GroupLayer
    from src.core.model.shapes import ShapeStyle, make_rectangle_path
    from src.engine.renderer import render_to_qimage

    app = QApplication.instance() or QApplication([])
    assert app is not None

    # 1. show_shape_effects toggles gradient / fill effect rendering
    st_grad = ShapeStyle(
        fill_enabled=True,
        fill_color="#FF0000",
        gradient_enabled=True,
        gradient_color2="#0000FF",
        stroke_enabled=False,
    )
    vl = VectorLayer(name="Grad", paths=[make_rectangle_path(0, 0, 100, 100, style=st_grad)])
    doc = Document(name="Flags", width=100, height=100, layers=[vl])
    img_fx_on = render_to_qimage(doc, 0.0, 100, 100)
    vl.show_shape_effects = False
    img_fx_off = render_to_qimage(doc, 0.0, 100, 100)
    # With shape FX on, right edge shifts toward blue gradient stop; with FX off it stays solid red
    assert img_fx_on.pixelColor(90, 50).blue() > 120
    assert img_fx_off.pixelColor(90, 50).red() > 240 and img_fx_off.pixelColor(90, 50).blue() < 20

    # 2. show_brushes toggles textured brush stroke vs plain solid stroke
    st_br = ShapeStyle(fill_enabled=False, stroke_enabled=True, stroke_color="#000000", stroke_width=8.0, brush_preset="chalk")
    vl_br = VectorLayer(name="Brush", paths=[make_rectangle_path(10, 10, 80, 80, style=st_br)])
    doc_br = Document(name="BrFlags", width=100, height=100, layers=[vl_br])
    img_br_on = render_to_qimage(doc_br, 0.0, 100, 100)
    vl_br.show_brushes = False
    img_br_off = render_to_qimage(doc_br, 0.0, 100, 100)
    assert img_br_on != img_br_off

    # 3. gap_filling expands closed fill edges by 1.5px underneath seam
    vl_gap = VectorLayer(
        name="Gap",
        paths=[make_rectangle_path(20, 20, 40, 40, style=ShapeStyle(fill_enabled=True, fill_color="#00AA00", stroke_enabled=False))],
        gap_filling=False,
    )
    doc_gap = Document(name="GapDoc", width=100, height=100, layers=[vl_gap])
    img_gap_off = render_to_qimage(doc_gap, 0.0, 100, 100)
    vl_gap.gap_filling = True
    img_gap_on = render_to_qimage(doc_gap, 0.0, 100, 100)
    assert img_gap_on != img_gap_off

    # 4. show_masking=False bypasses hide_all masking so child renders visibly outside mask
    mask_l = VectorLayer(
        name="MaskShape",
        mask_mode="mask_invisible",
        paths=[make_rectangle_path(0, 0, 20, 20, style=ShapeStyle(fill_enabled=True, fill_color="#000000", stroke_enabled=False))],
    )
    child = VectorLayer(
        name="MaskedArt",
        paths=[make_rectangle_path(10, 10, 80, 80, style=ShapeStyle(fill_enabled=True, fill_color="#E11D48", stroke_enabled=False))],
    )
    grp = GroupLayer(name="MaskGrp", mask_mode="hide_all", children=[mask_l, child], show_masking=True)
    doc_m = Document(name="MaskDoc", width=100, height=100, layers=[grp])
    img_m_on = render_to_qimage(doc_m, 0.0, 100, 100)
    grp.show_masking = False
    img_m_off = render_to_qimage(doc_m, 0.0, 100, 100)
    assert img_m_on.pixelColor(50, 50) != QColor("#E11D48")
    assert img_m_off.pixelColor(50, 50).red() > 210 and img_m_off.pixelColor(50, 50).green() < 50


def test_all_ui_icon_names_exist() -> None:
    root = Path(__file__).resolve().parent.parent
    mi = set(re.findall(r'name == "([^"]+)"', (root / "src/ui/modern_icons.py").read_text(encoding="utf-8")))
    ic_txt = (root / "src/ui/icons.py").read_text(encoding="utf-8")
    m = re.search(r"def make_action_icon\(.*?(?=\ndef |\Z)", ic_txt, re.S)
    act_defs = set(re.findall(r'["\']([a-z0-9_]+)["\']', m.group(0) if m else ""))
    missing_studio: list[tuple[str, str]] = []
    missing_action: list[tuple[str, str]] = []
    for p in sorted((root / "src/ui").rglob("*.py")):
        t = p.read_text(encoding="utf-8")
        for mm in re.finditer(r'make_studio_icon\(\s*"([a-z0-9_]+)"', t):
            if mm.group(1) not in mi:
                missing_studio.append((p.name, mm.group(1)))
        for mm in re.finditer(r'make_action_icon\(\s*["\']([a-z0-9_]+)["\']', t):
            if mm.group(1) not in act_defs:
                missing_action.append((p.name, mm.group(1)))
    cp = (root / "src/ui/dialogs/command_palette.py").read_text(encoding="utf-8")
    for u in re.findall(r'_add\((?:[^\n]*?)"([a-z0-9_]+)",\s*(?:lambda|_)', cp):
        if u not in mi:
            missing_studio.append(("command_palette.py", u))
    assert missing_studio == [], f"Missing modern_icons entries: {missing_studio}"
    assert missing_action == [], f"Missing make_action_icon entries: {missing_action}"


def test_no_duplicate_main_window_shortcuts() -> None:
    root = Path(__file__).resolve().parent.parent
    mw_txt = (root / "src/ui/main_window.py").read_text(encoding="utf-8")
    all_keys: dict[str, list[str]] = {}
    for m in re.finditer(r'_add_action\([^,]+,\s*"([^"]+)",[^,]+,\s*"([^"]+)"\)', mw_txt):
        all_keys.setdefault(m.group(2).lower(), []).append(m.group(1))
    for m in re.finditer(r'QShortcut\(\s*QKeySequence\("([^"]+)"\)', mw_txt):
        all_keys.setdefault(m.group(1).lower(), []).append(f"QShortcut:{m.group(1)}")
    dups = {k: v for k, v in all_keys.items() if len(v) > 1}
    assert dups == {}, f"Duplicate MainWindow shortcuts: {dups}"


def test_scale_compensation_and_shading_contraction() -> None:
    from src.core.model.shapes import ShapeStyle, make_rectangle_path
    from src.engine.renderer import render_to_qimage

    app = QApplication.instance() or QApplication([])
    assert app is not None

    # 1. scale_compensation=False keeps stroke thickness visually constant when layer scales 2x
    st_s = ShapeStyle(fill_enabled=False, stroke_enabled=True, stroke_color="#000000", stroke_width=8.0)
    vl = VectorLayer(name="SC", paths=[make_rectangle_path(-30, -30, 60, 60, style=st_s)], scale_compensation=True)
    vl.tracks["x"].default_value = 80.0
    vl.tracks["y"].default_value = 80.0
    vl.tracks["scale_x"].default_value = 2.0
    vl.tracks["scale_y"].default_value = 2.0
    doc = Document(name="ScaleComp", width=160, height=160, layers=[vl])
    img_comp_on = render_to_qimage(doc, 0.0, 160, 160)
    vl.scale_compensation = False
    img_comp_off = render_to_qimage(doc, 0.0, 160, 160)

    def _dark_px(img) -> int:
        return sum(1 for y in range(160) for x in range(160) if img.pixelColor(x, y).red() < 60)

    # With scale_compensation=True, 2x scale doubles stroke width (~2x dark pixels vs False)
    assert _dark_px(img_comp_on) > _dark_px(img_comp_off) * 1.4

    # 2. shading_contraction shrinks (positive) and expands (negative) inner shading band
    st_sh = ShapeStyle(fill_enabled=True, fill_color="#38BDF8", stroke_enabled=False)
    vs = VectorLayer(
        name="Shade",
        paths=[make_rectangle_path(20, 20, 120, 120, style=st_sh)],
        shading_enabled=True,
        shading_offset=18.0,
        shading_blur=0.0,
        shading_color="#000000",
        shading_direction=315.0,
        shading_contraction=0.0,
    )
    doc_sh = Document(name="ShadeDoc", width=160, height=160, layers=[vs])
    img_c0 = render_to_qimage(doc_sh, 0.0, 160, 160)
    vs.shading_contraction = 8.0
    img_c_pos = render_to_qimage(doc_sh, 0.0, 160, 160)
    vs.shading_contraction = -10.0
    img_c_neg = render_to_qimage(doc_sh, 0.0, 160, 160)
    def _shaded_px(img) -> int:
        # #38BDF8 has blue=248; black shading lowers blue significantly
        return sum(1 for y in range(160) for x in range(160) if img.pixelColor(x, y).blue() < 180)

    assert _shaded_px(img_c_pos) < _shaded_px(img_c0) < _shaded_px(img_c_neg)


def test_on_canvas_layer_labels_never_export() -> None:
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QImage, QPainter

    from src.core.model.shapes import ShapeStyle, make_rectangle_path
    from src.engine.renderer import render_to_qimage
    from src.state.studio_state import StudioState
    from src.ui.viewport.widget import ViewportWidget

    app = QApplication.instance() or QApplication([])
    assert app is not None
    vl = VectorLayer(
        name="HeroBox",
        label_color="#F59E0B",
        paths=[make_rectangle_path(80, 60, 120, 80, style=ShapeStyle(fill_enabled=True, fill_color="#38BDF8"))],
    )
    st = StudioState()
    st.doc = Document(name="LblDoc", width=320, height=200, layers=[vl])
    st.select_layer(vl.id)
    assert st.show_labels is False
    vp = ViewportWidget(st)
    vp.resize(480, 300)
    vp._view_zoom = 1.0
    vp._view_pan = QPointF(80.0, 50.0)

    blank = QImage(480, 300, QImage.Format.Format_ARGB32_Premultiplied)
    blank.fill(Qt.GlobalColor.white)
    drawn = QImage(480, 300, QImage.Format.Format_ARGB32_Premultiplied)
    drawn.fill(Qt.GlobalColor.white)
    p = QPainter(drawn)
    vp._apply_view_transform(p)
    vp._guides_overlay.draw_layer_labels(p)
    p.end()
    assert drawn != blank
    exp = render_to_qimage(st.doc, 0.0, 320, 200)
    # Region just above rect (80, 46) stays pure document background (#F5F7FA), no label pill exported
    px = exp.pixelColor(100, 46)
    assert (px.red(), px.green(), px.blue()) == (245, 247, 250)
    vp.close()


def test_toon_effect_cache_reuse_and_invalidation() -> None:
    from PySide6.QtGui import QColor, QImage

    from src.core.model.layers import ImageLayer
    from src.engine.rendering import media_cache

    app = QApplication.instance() or QApplication([])
    assert app is not None
    media_cache.clear_media_caches()

    src = QImage(64, 64, QImage.Format.Format_RGBA8888)
    src.fill(QColor(80, 140, 220, 255))
    lyr = ImageLayer(name="ToonImg", image_path="mem://toon.png", toon_effect=True, toon_quantization=4, toon_gray_level=120)
    r1 = media_cache._apply_toon_effect(src, lyr)
    r2 = media_cache._apply_toon_effect(src, lyr)
    assert r1.cacheKey() == r2.cacheKey()
    lyr.toon_quantization = 8
    r3 = media_cache._apply_toon_effect(src, lyr)
    assert r3.cacheKey() != r1.cacheKey()
    media_cache.clear_media_caches()
    assert len(media_cache._IMAGE_MASK_CACHE) == 0


def test_print_dialog_hd_export_skips_guide_layers() -> None:
    from src.core.model.shapes import ShapeStyle, make_rectangle_path
    from src.ui.dialogs.print_dialog import PrintPreviewDialog

    app = QApplication.instance() or QApplication([])
    assert app is not None
    guide = VectorLayer(
        name="NoPrintGuide",
        dont_render=True,
        paths=[make_rectangle_path(0, 0, 100, 100, style=ShapeStyle(fill_enabled=True, fill_color="#FF00FF", stroke_enabled=False))],
    )
    doc = Document(name="PrintDoc", width=100, height=100, background_color="#FFFFFF", layers=[guide])
    dlg = PrintPreviewDialog(doc, frame=0, show_subtitles=False)
    hd_img = dlg._render_frame_image(scale=2.0)
    assert hd_img.width() == 200 and hd_img.height() == 200
    px = hd_img.pixelColor(100, 100)
    assert (px.red(), px.green(), px.blue()) == (255, 255, 255)
    dlg.close()


def test_physics_group_and_turnaround_word_boundaries() -> None:
    from src.core.math.vec2 import Vec2
    from src.core.model.bones import Bone
    from src.core.model.layers import BoneLayer, GroupLayer
    from src.core.rigging.physics import simulate_physics_group
    from src.core.rigging.turnaround import apply_turnaround_view

    # 1. Dynamic body falls under gravity and collides with floor without tunneling
    ball = VectorLayer(name="Ball", physics_mode="dynamic", physics_bounce=0.6)
    ball.tracks["y"].default_value = 100.0
    grp = GroupLayer(name="Phys", physics_enabled=True, physics_gravity=2.0, children=[ball])
    offs = simulate_physics_group(grp, frame=30.0, floor_y=400.0)
    assert ball.id in offs
    assert offs[ball.id].dy > 0.0
    assert 100.0 + offs[ball.id].dy <= 400.0 - 32.0 + 1e-4

    # 2. Turnaround switches hide "Head" / "Left Ear" but never unrelated substrings like "Heart" or "Spear"
    rig = BoneLayer(name="Hero", bones=[Bone(id="b_h", name="Head", position=Vec2(0, 0), angle=-90, length=50)])
    old_head = VectorLayer(name="Head Base", bound_bone_id="b_h")
    heart = VectorLayer(name="Heart Emblem")
    spear = VectorLayer(name="Spear Prop")
    rig.children = [old_head, heart, spear]
    assert apply_turnaround_view(rig, "Side_90", frame=12) is True
    assert old_head.visible is False
    assert heart.visible is True
    assert spear.visible is True


def test_pose_library_preserves_flip_and_scale(tmp_path: Path) -> None:
    from src.core.math.vec2 import Vec2
    from src.core.model.bones import Bone
    from src.core.model.layers import BoneLayer
    from src.core.rigging.pose_library import (
        apply_pose_to_bone_layer,
        delete_pose_file,
        extract_pose_from_bone_layer,
        list_saved_poses,
        save_pose_file,
    )

    rig = BoneLayer(name="Fox", bones=[Bone(id="b1", name="Spine_1", position=Vec2(0, 0), angle=0.0, length=40.0)])
    rig.tracks["scale_x"].default_value = -0.5  # Flipped left & half-size
    rig.tracks["scale_y"].default_value = 0.5
    pose = extract_pose_from_bone_layer(rig, "TestPose", frame=0)
    pose["bones"]["Spine_1"]["angle_delta"] = 18.0
    pose["scale_x_mul"] = 1.08
    pose["scale_y_mul"] = 0.90

    saved_p = save_pose_file(pose, root=tmp_path)
    listed = list_saved_poses(root=tmp_path)
    assert len(listed) == 1 and listed[0][0] == "TestPose"

    apply_pose_to_bone_layer(rig, listed[0][2], frame=10)
    assert math.isclose(rig.tracks["scale_x"].keyframes[0].value, -0.54, rel_tol=1e-4)
    assert math.isclose(rig.tracks["scale_y"].keyframes[0].value, 0.45, rel_tol=1e-4)
    # Re-applying at frame 10 does not compound scale
    apply_pose_to_bone_layer(rig, listed[0][2], frame=10)
    assert math.isclose(rig.tracks["scale_x"].keyframes[0].value, -0.54, rel_tol=1e-4)
    delete_pose_file(saved_p)
    assert list_saved_poses(root=tmp_path) == []


def test_home_dashboard_theme_switch_no_overlap() -> None:
    from src.ui.home_dashboard import HomeDashboardWidget
    from src.ui.theme import apply_theme, get_saved_theme

    app = QApplication.instance() or QApplication([])
    assert app is not None
    orig = get_saved_theme()
    from src.state.studio_state import StudioState
    st = StudioState()
    hd = HomeDashboardWidget(st)
    hd.resize(1280, 720)
    hd.show()
    for mode in ("dark", "light", "dark"):
        apply_theme(app, mode, persist=False)
        app.processEvents()
        for c in hd._project_cards:
            if c._cover_lbl is not None:
                assert c._title_lbl.y() >= c._cover_lbl.y() + c._cover_lbl.height() - 2
    if orig != "dark":
        apply_theme(app, orig, persist=False)
    hd.close()
    hd.deleteLater()
    app.processEvents()


def test_exporter_audio_track_filter_pan_and_mute_skip(tmp_path: Path) -> None:
    from src.core.model.types import AudioTrack
    from src.engine.exporter import _append_audio_track_filter

    wav = tmp_path / "voice.wav"
    wav.write_bytes(b"RIFF")
    doc = Document(name="AudExp", fps=24, voice_volume=0.5)
    cmd = ["ffmpeg", "-i", "-"]
    filters: list[str] = []
    labels: list[str] = []

    t_pan = AudioTrack(id="a1", name="V", file_path=str(wav), start_frame=24, volume=0.8, pan=0.5, category="voice")
    assert _append_audio_track_filter(cmd, filters, labels, t_pan, doc, start_frame=0, doc_fps=24.0) is True
    assert "adelay=1000|1000" in filters[0]
    assert "volume=0.400" in filters[0]
    assert "pan=stereo|c0=0.500*c0|c1=1.000*c1" in filters[0]

    # Zero-volume tracks are skipped instead of adding redundant FFmpeg inputs
    t_zero = AudioTrack(id="a2", name="Mute", file_path=str(wav), start_frame=0, volume=0.0, category="voice")
    assert _append_audio_track_filter(cmd, filters, labels, t_zero, doc, start_frame=0, doc_fps=24.0) is False
    assert len(labels) == 1


def test_engine_audio_decodes_24bit_wav(tmp_path: Path) -> None:
    import wave

    from src.engine.audio import _decode_audio_mono, extract_wav_peaks

    sr = 2400
    n_samples = 2400  # 1 second
    pcm = bytearray()
    for i in range(n_samples):
        val = int(math.sin(2.0 * math.pi * 220.0 * i / sr) * 0.8 * 8388607)
        pcm.extend(val.to_bytes(3, "little", signed=True))
    wav_p = tmp_path / "tone24.wav"
    with wave.open(str(wav_p), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(3)
        wf.setframerate(sr)
        wf.writeframes(bytes(pcm))

    peaks = extract_wav_peaks(wav_p, fps=24)
    assert len(peaks) >= 24 and max(peaks) > 0.5
    mono, out_sr = _decode_audio_mono(wav_p)
    assert out_sr == sr and len(mono) == n_samples and float(max(abs(mono))) > 0.7


def test_image_cutout_contiguous_and_global() -> None:
    import numpy as np

    from src.engine.image_cutout import compute_cutout_rgba

    # White background around a red ring enclosing an interior white island
    arr = np.full((64, 64, 4), 255, dtype=np.uint8)
    arr[12:52, 12:52] = (220, 40, 40, 255)
    arr[24:40, 24:40] = (255, 255, 255, 255)

    contig = compute_cutout_rgba(arr, tolerance=0.15, feather_px=0.0, contiguous=True, target_color=(255, 255, 255))
    assert contig[0, 0, 3] == 0        # outer border removed
    assert contig[18, 18, 3] == 255    # red ring preserved
    assert contig[32, 32, 3] == 255    # inner white island preserved in contiguous mode

    glob = compute_cutout_rgba(arr, tolerance=0.15, feather_px=0.0, contiguous=False, target_color=(255, 255, 255))
    assert glob[0, 0, 3] == 0
    assert glob[32, 32, 3] == 0        # inner white island also removed in global mode
    assert glob[18, 18, 3] == 255


def test_psd_importer_preserves_blend_mode(tmp_path: Path) -> None:
    import struct

    from src.engine.psd_importer import parse_psd_to_group

    # Minimal 2x2 8-bit RGB PSD with 1 Multiply layer named "Shade"
    w, h = 2, 2
    ch_payload = struct.pack(">H", 0) + bytes([200, 200, 200, 200])  # uncompressed
    ch_info = b"".join(struct.pack(">hI", cid, len(ch_payload)) for cid in (0, 1, 2))
    raw_name = b"Shade"
    name_pad = (4 - ((len(raw_name) + 1) % 4)) % 4
    pascal_name = struct.pack("B", len(raw_name)) + raw_name + (b"\x00" * name_pad)
    extra = struct.pack(">II", 0, 0) + pascal_name
    rec = (
        struct.pack(">iiiiH", 0, 0, h, w, 3)
        + ch_info
        + b"8BIM" + b"mul "
        + struct.pack("BBBB", 128, 0, 0, 0)
        + struct.pack(">I", len(extra)) + extra
    )
    layer_info = struct.pack(">h", 1) + rec + (ch_payload * 3)
    if len(layer_info) % 2 == 1:
        layer_info += b"\x00"
    lm = struct.pack(">I", len(layer_info)) + layer_info
    header = struct.pack(">4sH6sHIIHH", b"8BPS", 1, b"\x00" * 6, 3, h, w, 8, 3)
    psd_bytes = header + struct.pack(">II", 0, 0) + struct.pack(">I", len(lm)) + lm + b"\x00\x00"
    psd_p = tmp_path / "shade.psd"
    psd_p.write_bytes(psd_bytes)

    grp = parse_psd_to_group(psd_p, out_cache_dir=tmp_path / "cache")
    assert len(grp.children) == 1
    assert grp.children[0].name == "Shade"
    assert grp.children[0].blend_mode == "multiply"
    assert math.isclose(grp.children[0].tracks["opacity"].default_value, 128 / 255.0, rel_tol=1e-3)


def test_svg_hsl_stop_opacity_and_particle_guide_skip() -> None:
    from src.core.model.layers import ParticleLayer
    from src.core.model.shapes import make_rectangle_path
    from src.core.serialization.svg_importer import _parse_css_color, parse_svg_to_vector_paths
    from src.engine.rendering.particles import _gather_surface_segments

    hx, al = _parse_css_color("hsla(0, 100%, 50%, 0.5)")
    assert hx == "#FF0000" and math.isclose(al, 0.5, rel_tol=1e-3)

    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">
      <defs><linearGradient id="g1">
        <stop offset="0%" stop-color="#FF0000" stop-opacity="1"/>
        <stop offset="100%" stop-color="#0000FF" stop-opacity="0"/>
      </linearGradient></defs>
      <rect x="0" y="0" width="100" height="100" fill="url(#g1)"/>
    </svg>"""
    paths, _sz = parse_svg_to_vector_paths(svg)
    assert len(paths) == 1
    assert paths[0].style.gradient_enabled is True
    assert paths[0].style.gradient_stops[0][1] == "#FF0000"
    assert paths[0].style.gradient_stops[1][1] == "#000000FF"

    # Particles ignore dont_render=True guide surfaces (only ground floor segment remains)
    guide = VectorLayer(name="GuideShelf", dont_render=True, paths=[make_rectangle_path(0, 50, 200, 10)])
    pl = ParticleLayer(name="Rain")
    doc = Document(name="PartDoc", width=200, height=200, layers=[guide, pl])
    segs = _gather_surface_segments(doc, pl, frame=0.0)
    assert len(segs) == 1  # floor only


def test_blend_modes_lighting_and_audio_visualizer_symmetry() -> None:
    from PySide6.QtGui import QColor, QImage, QPainter
    from src.core.model.layers import AudioVisualizerLayer, LightLayer
    from src.engine.rendering.audio_visualizer import render_audio_visualizer_layer
    from src.engine.rendering.context import _BLEND_MODES
    from src.engine.rendering.lighting import clear_light_layer_cache, render_light_layer

    # 1. Darken / Lighten blend modes exist (matching GeneralTab dropdown)
    assert "darken" in _BLEND_MODES and "lighten" in _BLEND_MODES

    # 2. LightLayer preserves caller's composition mode (does not reset to SourceOver for glow_img)
    clear_light_layer_cache()
    doc = Document(name="LightBlend", width=160, height=120, layers=[])
    ll = LightLayer(
        name="ScreenLight",
        light_x=80.0, light_y=60.0, radius=70.0,
        ambient_darkness=0.0, intensity=1.0,
        light_color="#4080FF", edge_blur=0.0, flicker=0.0,
    )
    img = QImage(160, 120, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(QColor(180, 100, 40, 255))
    p = QPainter(img)
    p.setCompositionMode(_BLEND_MODES["screen"])
    render_light_layer(p, ll, frame=0.0, doc=doc)
    assert p.compositionMode() == _BLEND_MODES["screen"]
    p.end()
    # Screen blending brightens background monotonically in red channel too (never darkens)
    px = img.pixelColor(80, 60)
    assert px.red() >= 180 and px.blue() > 40

    # Invalid hex color strings do not crash or paint pure black
    ll_bad = LightLayer(
        name="BadHex", light_x=80.0, light_y=60.0, radius=60.0,
        ambient_color="not-a-color", light_color="also-bad",
        ambient_darkness=0.0, intensity=1.0, edge_blur=0.0, flicker=0.0,
    )
    img2 = QImage(160, 120, QImage.Format.Format_ARGB32_Premultiplied)
    img2.fill(QColor(0, 0, 0, 255))
    p2 = QPainter(img2)
    render_light_layer(p2, ll_bad, frame=0.0, doc=doc)
    p2.end()
    # Fallback glow color (#FFB74D) lights the center pixel instead of black
    assert img2.pixelColor(80, 60).red() > 40

    # 3. Odd bar_count (>=8 clamp) mirror symmetry is truly symmetric left-to-right
    #    and bars gradient spans [y_base - bh, y_base] centered at stage cy (not clamped at y=0)
    av = AudioVisualizerLayer(
        name="OddVis",
        vis_style="bars",
        bar_count=9,
        bar_width=10.0,
        bar_height=80.0,
        sensitivity=1.0,
        smoothing=0.0,
        mirror_symmetry=True,
        glow_enabled=False,
        gradient_enabled=True,
        color="#FF0000",   # center stop (mid height)
        color2="#0000FF",  # outer stops (top and bottom)
        spectrum_frames=[[1.0, 0.2, 0.2, 0.2, 0.8, 0.05, 0.05, 0.05, 0.05]],
    )
    doc_av = Document(name="AVDoc", width=200, height=200, layers=[av])
    img3 = QImage(200, 200, QImage.Format.Format_ARGB32_Premultiplied)
    img3.fill(QColor(0, 0, 0, 255))
    p3 = QPainter(img3)
    render_audio_visualizer_layer(p3, av, frame=0.0, doc=doc_av)
    p3.end()
    # total_w=162, step_x=20.25 => x=[19, 39.25, 59.5, 79.75, 100, 120.25, 140.5, 160.75, 181]
    # y_base=140; center bar (val=0.8) reaches y=76; outer bars (val=1.0) reach y=60; inner bars (val=0.2) reach y=124.
    top_center = img3.pixelColor(100, 140 - 60)
    mid_center = img3.pixelColor(100, 140 - 40)
    assert mid_center.red() > mid_center.blue(), f"Expected red near bar midpoint, got {mid_center.name()}"
    assert top_center.blue() > 0 or top_center.red() > 0
    left_high = img3.pixelColor(19, 140 - 70)
    right_high = img3.pixelColor(181, 140 - 70)
    assert left_high.red() + left_high.blue() > 0
    assert right_high.red() + right_high.blue() > 0
    assert img3.pixelColor(80, 140 - 60).rgb() == QColor(0, 0, 0).rgb()
    assert img3.pixelColor(120, 140 - 60).rgb() == QColor(0, 0, 0).rgb()


def test_nested_bone_control_and_image_fx_cache_invalidation(tmp_path) -> None:
    from PySide6.QtGui import QColor, QImage
    from src.core.model.layers import Bone, BoneLayer, GroupLayer, ImageLayer
    from src.core.model.shapes import Vec2
    from src.engine.renderer import render_to_qimage

    # 1. BoneLayer.allow_nested_control=False blocks parent bones from controlling
    #    a nested GroupLayer's descendant bound to that bone; True propagates normally.
    from src.core.model.keyframes import Keyframe, KeyframeTrack
    from src.core.model.shapes import make_rectangle_path
    bone = Bone(id="b1", name="Root", position=Vec2(100, 100), length=60.0, angle=0.0)
    ang_trk = KeyframeTrack(property_name="b1:angle", default_value=0.0)
    ang_trk.keyframes.append(Keyframe(frame=0, value=0.0))
    ang_trk.keyframes.append(Keyframe(frame=10, value=90.0))
    rect = make_rectangle_path(120, 85, 40, 30)
    rect.style.fill_color = "#FF0000"
    rect.style.fill_enabled = True
    rect.style.stroke_enabled = False
    inner_vec = VectorLayer(name="NestedChild", bound_bone_id="b1", paths=[rect])
    nested_grp = GroupLayer(name="InnerFolder", children=[inner_vec])
    rig = BoneLayer(name="Rig", bones=[bone], bone_tracks={"b1:angle": ang_trk}, children=[nested_grp], allow_nested_control=True)
    doc = Document(name="NestedBone", width=240, height=240, layers=[rig], background_color="#000000")

    img_allow = render_to_qimage(doc, frame=10, show_bones=False)
    rig.allow_nested_control = False
    img_block = render_to_qimage(doc, frame=10, show_bones=False)
    # With allow_nested_control=True, bone rotated 90° moves red box away from rest (140, 100)
    assert img_allow.pixelColor(140, 100).red() < 50
    # With allow_nested_control=False, red box stays right at its rest position (140, 100)
    assert img_block.pixelColor(140, 100).red() > 200

    # 2. ImageLayer FX cache key invalidates when toon_effect toggles with layer_blur/shadow active
    img_path = tmp_path / "toon_grad.png"
    src = QImage(64, 64, QImage.Format.Format_ARGB32)
    for x in range(64):
        c = QColor(40 + x * 3, 120, 200 - x * 2, 255)
        for y in range(64):
            src.setPixelColor(x, y, c)
    assert src.save(str(img_path))

    im_lyr = ImageLayer(
        name="ToonImg",
        image_path=str(img_path),
        width=64.0,
        height=64.0,
        layer_blur=1.0,
        toon_effect=False,
    )
    doc_img = Document(name="ToonFX", width=100, height=100, layers=[im_lyr], background_color="#000000")
    out_plain = render_to_qimage(doc_img, frame=0, show_bones=False)
    im_lyr.toon_effect = True
    out_toon = render_to_qimage(doc_img, frame=0, show_bones=False)
    diffs = sum(
        1
        for x in range(8, 56, 4)
        for y in range(8, 56, 4)
        if out_plain.pixelColor(x, y).rgb() != out_toon.pixelColor(x, y).rgb()
    )
    assert diffs > 0, "Expected ImageLayer FX cache to invalidate when toon_effect toggled"


def test_motion_path_preserves_easing_and_playback_configure_clamps() -> None:
    from src.core.interpolation.evaluator import evaluate_layer_transform
    from src.core.model.keyframes import Keyframe
    from src.core.model.types import InterpolationType
    from src.engine.playback import PlaybackController

    # 1. Curved motion path honors STEP / EASE_IN easing instead of degrading to LINEAR
    vl = VectorLayer(name="EasedPath")
    vl.tracks["x"].keyframes = [
        Keyframe(frame=0, value=0.0, interpolation=InterpolationType.STEP),
        Keyframe(frame=10, value=100.0),
    ]
    vl.tracks["y"].keyframes = [
        Keyframe(frame=0, value=0.0, interpolation=InterpolationType.STEP),
        Keyframe(frame=10, value=0.0),
    ]
    vl.motion_handles[0] = (30.0, -40.0, -30.0, -40.0)
    tf_mid = evaluate_layer_transform(vl, frame=5.0)
    assert math.isclose(tf_mid.x, 0.0, abs_tol=1e-4)
    assert math.isclose(tf_mid.y, 0.0, abs_tol=1e-4)

    vl.tracks["x"].keyframes[0].interpolation = InterpolationType.EASE_IN
    tf_eased = evaluate_layer_transform(vl, frame=5.0)
    assert tf_eased.x < 30.0  # cubic ease-in at 0.5 => t=0.125 (far behind linear midpoint 50)

    # 2. PlaybackController.configure() clamps current_frame when switching to a shorter timeline
    pb = PlaybackController(fps=24, total_frames=120)
    seen: list[int] = []
    pb.frame_changed.connect(seen.append)
    pb.set_frame(80)
    pb.configure(fps=24, total_frames=24)
    assert pb.current_frame == 23
    assert seen[-1] == 23


def test_ik_target_propagates_to_grandchildren_and_preserves_flip() -> None:
    from src.core.model.bones import Bone
    from src.core.model.layers import BoneLayer
    from src.core.model.shapes import Vec2
    from src.core.rigging.solver import solve_bone_layer_poses

    thigh = Bone(id="thigh", name="Thigh", position=Vec2(0, 0), length=50.0, angle=90.0, flip_h=True)
    shin = Bone(id="shin", name="Shin", parent_id="thigh", length=50.0, angle=0.0, target_bone_id="tgt")
    foot = Bone(id="foot", name="Foot", parent_id="shin", length=20.0, angle=-90.0)
    toe = Bone(id="toe", name="Toe", parent_id="foot", length=12.0, angle=0.0)
    tgt = Bone(id="tgt", name="Target", position=Vec2(60, 60), length=10.0, angle=0.0, is_pin=True)
    rig = BoneLayer(name="IKDesc", bones=[thigh, shin, foot, toe, tgt])

    poses = solve_bone_layer_poses(rig, frame=0.0)
    assert poses["thigh"].flip_h is True
    assert poses["shin"].flip_h is True
    assert poses["foot"].flip_h is True
    assert poses["toe"].flip_h is True
    # Foot sits right on shin tip, and grandchild Toe sits right on Foot tip (never detached!)
    assert poses["foot"].origin.distance_to(poses["shin"].tip) < 1e-3
    assert poses["toe"].origin.distance_to(poses["foot"].tip) < 1e-3


def test_saved_action_nested_switch_and_absolute_cycle(tmp_path) -> None:
    from src.core.model.bones import Bone
    from src.core.model.keyframes import KeyframeTrack
    from src.core.model.layers import BoneLayer, GroupLayer, SwitchLayer
    from src.core.model.types import InterpolationType
    from src.core.rigging.actions import (
        extract_action_from_bone_layer,
        insert_saved_action_to_bone_layer,
        save_action_file,
    )

    m_closed = VectorLayer(id="mc", name="Closed")
    m_open = VectorLayer(id="mo", name="Open")
    mouth = SwitchLayer(name="Mouth", children=[m_closed, m_open])
    mouth.active_child_track.set_keyframe(10, "mc", InterpolationType.STEP)
    mouth.active_child_track.set_keyframe(14, "mo", InterpolationType.STEP)
    head_grp = GroupLayer(name="HeadGroup", children=[mouth])
    b = Bone(id="b1", name="Head", angle=0.0)
    ang_tr = KeyframeTrack("b1:angle", 0.0)
    ang_tr.set_keyframe(10, 0.0, InterpolationType.SMOOTH)
    k_cyc = ang_tr.set_keyframe(20, 30.0, InterpolationType.CYCLE)
    k_cyc.cycle_mode = "absolute"
    k_cyc.cycle_target = 10
    rig = BoneLayer(name="SrcRig", bones=[b], bone_tracks={"b1:angle": ang_tr}, children=[head_grp])
    rig.tracks["scale_y"].set_keyframe(10, 1.0, InterpolationType.SMOOTH)
    rig.tracks["scale_y"].set_keyframe(20, 1.2, InterpolationType.SMOOTH)

    act = extract_action_from_bone_layer(rig, "TalkNod.", start_frame=10, end_frame=20)
    assert "Mouth" in act["switches"]
    assert "scale_y" in act["layer_tracks"]
    assert act["bones"]["Head"]["angle"][1][3]["cycle_target"] == 0  # relative to start_frame=10

    saved = save_action_file(act, root=tmp_path)
    assert saved.name == "TalkNod.action.json"

    dm_closed = VectorLayer(id="dmc", name="Closed")
    dm_open = VectorLayer(id="dmo", name="Open")
    dmouth = SwitchLayer(name="Mouth", children=[dm_closed, dm_open])
    dhead = GroupLayer(name="HeadGroup", children=[dmouth])
    db = Bone(id="db1", name="Head", angle=0.0)
    drig = BoneLayer(name="DstRig", bones=[db], children=[dhead])

    count, missing = insert_saved_action_to_bone_layer(drig, act, start_frame=50)
    assert count > 0 and not missing
    k_ins = next(k for k in drig.bone_tracks["db1:angle"].keyframes if k.frame == 60)
    assert k_ins.interpolation == InterpolationType.CYCLE
    assert k_ins.cycle_mode == "absolute" and k_ins.cycle_target == 50
    assert any(k.frame == 54 and k.value == "dmo" for k in dmouth.active_child_track.keyframes)
    assert any(k.frame == 60 and math.isclose(k.value, 1.2) for k in drig.tracks["scale_y"].keyframes)


def test_keyframe_graph_undo_theme_and_custom_curve() -> None:
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication
    from src.core.model.types import InterpolationType
    from src.state.studio_state import StudioState
    from src.ui.components.dope_sheet import KeyframeGraphWidget
    from src.ui.theme import apply_theme

    app = QApplication.instance() or QApplication([])
    st = StudioState()
    vl = VectorLayer(name="AnimBox")
    kf0 = vl.tracks["x"].set_keyframe(0, 0.0, InterpolationType.LINEAR)
    kf0.custom_curve = [(0.0, 0.0), (0.3, 0.85), (1.0, 1.0)]
    vl.tracks["x"].set_keyframe(20, 100.0, InterpolationType.LINEAR)
    st.doc.layers.append(vl)
    st.select_layer(vl.id)
    st.set_frame(0)

    gw = KeyframeGraphWidget(st)
    gw.resize(620, 150)

    # Custom curve preview matches evaluate_custom_curve
    assert math.isclose(gw._eval_curve(0.3, InterpolationType.LINEAR, (0.0, 0.0, 1.0, 1.0), kf0), 0.85, abs_tol=1e-3)

    # Dark & Light render cleanly without error and differ in background pixel
    apply_theme(app, "dark", persist=False)
    pm_dark = gw.grab().toImage()
    apply_theme(app, "light", persist=False)
    pm_light = gw.grab().toImage()
    assert pm_dark.pixelColor(4, 4).lightness() < 80
    assert pm_light.pixelColor(4, 4).lightness() > 220

    # Clicking preset pill pushes an undoable transaction and clears custom_curve
    r_ease_in = gw._preset_rects[1][0]
    ev = QMouseEvent(
        QMouseEvent.Type.MouseButtonPress,
        QPointF(r_ease_in.center()),
        QPointF(gw.mapToGlobal(r_ease_in.center().toPoint())),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    gw.mousePressEvent(ev)
    assert kf0.interpolation == InterpolationType.EASE_IN
    assert not kf0.custom_curve
    assert st.undo_stack.canUndo()
    st.undo_stack.undo()
    gw.deleteLater()


def test_last_three_custom_paint_widgets_support_light_mode() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.model.layers import BoneLayer
    from src.ui.components.python_code_editor import _IdeCodeEditor
    from src.ui.dialogs.character_editor_dialog import _CharacterPreviewWidget
    from src.ui.dialogs.video_360_tracker_dialog import _Preview360Canvas
    from src.ui.theme import apply_theme

    app = QApplication.instance() or QApplication([])
    ed = _IdeCodeEditor()
    ed.setPlainText("def hi():\n    return 1\n")
    ed.resize(320, 120)
    ch = _CharacterPreviewWidget(BoneLayer(name="Rig"))
    ch.resize(240, 200)
    v360 = _Preview360Canvas(lambda _u, _v: None)
    v360.resize(320, 180)

    for mode, want_light in (("dark", False), ("light", True)):
        apply_theme(app, mode, persist=False)
        ed.apply_theme_styles()
        for w in (ed, ch, v360):
            img = w.grab().toImage()
            luma = img.pixelColor(6, 6).lightness()
            assert (luma > 180) is want_light, f"{type(w).__name__} mode={mode} luma={luma}"
    for w in (ed, ch, v360):
        w.deleteLater()


def test_dof_uses_layer_z_and_slice_honors_render_targets() -> None:
    from src.core.model.shapes import make_rectangle_path
    from src.engine.renderer import render_to_qimage

    def _box(name: str, x: float, color: str, z: float) -> VectorLayer:
        p = make_rectangle_path(x, 20, 60, 60)
        p.style.fill_color = color
        p.style.fill_enabled = True
        p.style.stroke_enabled = False
        lyr = VectorLayer(name=name, paths=[p])
        lyr.tracks["z"].default_value = z
        return lyr

    near = _box("Near", 20, "#FF0000", 0.0)
    far = _box("Far", 120, "#0000FF", -600.0)
    doc = Document(
        name="DOFSlice",
        width=220,
        height=120,
        layers=[near, far],
        background_color="#000000",
        dof_enabled=True,
        dof_focus_z=0.0,
        dof_range=50.0,
    )
    img = render_to_qimage(doc, frame=0, show_bones=False)
    # Near layer (z=0 == dof_focus_z) stays crisp full red; Far layer (z=-600) is DOF-attenuated!
    assert img.pixelColor(50, 50).red() > 240
    assert img.pixelColor(150, 50).blue() < 180

    # layer_slice=("only", near.id) excludes Far even when z!=0 triggers depth-sorting branch
    from PySide6.QtGui import QColor, QImage, QPainter
    from src.engine.renderer import render_document_frame

    img_only = QImage(220, 120, QImage.Format.Format_RGBA8888)
    img_only.fill(QColor("#000000"))
    p_only = QPainter(img_only)
    render_document_frame(p_only, doc, frame=0, show_bones=False, onion_skin=False, layer_slice=("only", near.id), is_export=True)
    p_only.end()
    assert img_only.pixelColor(50, 50).red() > 200
    assert img_only.pixelColor(150, 50).blue() < 20


def test_vector_cache_trim_start_frame_and_shape_fx_toggle() -> None:
    from src.core.model.shapes import make_rectangle_path
    from src.engine.renderer import render_to_qimage
    from src.engine.rendering.vector_layer import invalidate_vector_layer_cache

    # 1. Dense VectorLayer (>=40 paths) invalidates cache for shape start_frame visibility
    invalidate_vector_layer_cache()
    paths = []
    for i in range(42):
        r = make_rectangle_path(10, 10, 40, 40)
        r.style.fill_color = "#00FF00" if i == 41 else "#101010"
        r.style.fill_enabled = True
        r.style.stroke_enabled = False
        if i == 41:
            r.start_frame = 5
        paths.append(r)
    vl = VectorLayer(name="DenseStart", paths=paths)
    doc = Document(name="DenseDoc", width=100, height=100, layers=[vl], background_color="#000000")
    img_f0 = render_to_qimage(doc, frame=0, show_bones=False)
    img_f6 = render_to_qimage(doc, frame=6, show_bones=False)
    assert img_f0.pixelColor(30, 30).green() < 40
    assert img_f6.pixelColor(30, 30).green() > 200

    # 2. show_shape_effects=False suppresses shape shadow & glow
    sh = make_rectangle_path(25, 25, 30, 30)
    sh.style.fill_color = "#FFFFFF"
    sh.style.fill_enabled = True
    sh.style.stroke_enabled = False
    sh.style.shadow_enabled = True
    sh.style.shadow_color = "#FF0000"
    sh.style.shadow_offset_x = 18.0
    sh.style.shadow_offset_y = 0.0
    sh_lyr = VectorLayer(name="ShadowVec", paths=[sh], show_shape_effects=True)
    doc_sh = Document(name="ShFX", width=100, height=100, layers=[sh_lyr], background_color="#000000")
    with_fx = render_to_qimage(doc_sh, frame=0, show_bones=False)
    sh_lyr.show_shape_effects = False
    no_fx = render_to_qimage(doc_sh, frame=0, show_bones=False)
    assert with_fx.pixelColor(68, 40).red() > 20
    assert no_fx.pixelColor(68, 40).red() == 0


def test_svg_export_pivot_argb_and_switch_active_child(tmp_path) -> None:
    from src.core.model.layers import SwitchLayer
    from src.core.model.shapes import make_rectangle_path
    from src.core.model.types import InterpolationType
    from src.engine.exporter import export_single_svg

    p_a = make_rectangle_path(10, 10, 40, 40)
    p_a.style.fill_color = "#80FF0000"  # Qt #AARRGGBB
    p_a.style.fill_enabled = True
    p_a.style.stroke_enabled = False
    va = VectorLayer(id="va", name="StateA", origin_x=30.0, origin_y=30.0, paths=[p_a])
    va.tracks["rotation"].default_value = 45.0

    p_b = make_rectangle_path(20, 20, 30, 30)
    p_b.style.fill_color = "#0000FF"
    p_b.style.fill_enabled = True
    vb = VectorLayer(id="vb", name="StateB", paths=[p_b])

    sw = SwitchLayer(name="FaceSwitch", children=[va, vb])
    sw.active_child_track.set_keyframe(0, "va", InterpolationType.STEP)
    sw.active_child_track.set_keyframe(5, "vb", InterpolationType.STEP)

    trimmed = VectorLayer(name="Trimmed", paths=[make_rectangle_path(0, 0, 10, 10)], clip_start_frame=10)
    doc = Document(name="SvgExp", width=100, height=100, layers=[sw, trimmed])

    out_p = tmp_path / "f0.svg"
    export_single_svg(doc, out_p, frame=0.0)
    svg = out_p.read_text(encoding="utf-8")
    assert 'id="StateA"' in svg and 'id="StateB"' not in svg
    assert 'id="Trimmed"' not in svg
    assert 'fill="#FF0000" fill-opacity="0.502"' in svg
    assert "translate(30.00,30.00) rotate(45.00)" in svg
    assert "translate(-30.00,-30.00)" in svg

    out_p5 = tmp_path / "f5.svg"
    export_single_svg(doc, out_p5, frame=5.0)
    svg5 = out_p5.read_text(encoding="utf-8")
    assert 'id="StateB"' in svg5 and 'id="StateA"' not in svg5


def test_save_project_is_atomic_and_svg_splits_argb(tmp_path, monkeypatch) -> None:
    import pytest
    import src.core.serialization.project_io as pio
    from src.core.model.shapes import make_rectangle_path

    p = make_rectangle_path(0, 0, 20, 20)
    p.style.fill_color = "#80112233"
    p.style.fill_enabled = True
    vl = VectorLayer(name="SafeVec", paths=[p])
    svg = pio.vector_layer_to_svg(vl, 100, 100)
    assert 'fill="#112233" fill-opacity="0.502"' in svg

    doc_good = Document(name="OriginalGood", width=200, height=100, layers=[vl])
    anim_path = tmp_path / "proj.anim"
    pio.save_project(doc_good, anim_path)
    orig_bytes = anim_path.read_bytes()

    # Simulate mid-save crash; original .anim must remain byte-for-byte intact with no stray .tmp files
    def _boom(*_args, **_kwargs):
        raise RuntimeError("simulated disk error")

    monkeypatch.setattr(pio, "_write_layer_to_zip", _boom)
    doc_bad = Document(name="ShouldNotOverwrite", width=200, height=100, layers=[vl])
    with pytest.raises(RuntimeError, match="simulated disk error"):
        pio.save_project(doc_bad, anim_path)
    assert anim_path.read_bytes() == orig_bytes
    assert list(tmp_path.glob("*.tmp")) == []
    assert pio.load_project(anim_path).name == "OriginalGood"


def test_media_cache_reloads_modified_image_and_remap_border(tmp_path) -> None:
    import os
    from PySide6.QtGui import QColor, QImage
    from src.core.model.layers import ImageLayer
    from src.engine.rendering.media_cache import _apply_media_fx, _get_cached_image, clear_media_caches

    clear_media_caches()
    p = tmp_path / "live.png"
    img_r = QImage(16, 16, QImage.Format.Format_ARGB32)
    img_r.fill(QColor(255, 0, 0, 255))
    assert img_r.save(str(p))

    first = _get_cached_image(str(p))
    assert first is not None and first.pixelColor(4, 4).red() > 200

    # Overwrite with green image and bump mtime_ns so cache reloads live
    img_g = QImage(16, 16, QImage.Format.Format_ARGB32)
    img_g.fill(QColor(0, 255, 0, 255))
    assert img_g.save(str(p))
    st = p.stat()
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))

    reloaded = _get_cached_image(str(p))
    assert reloaded is not None and reloaded.pixelColor(4, 4).green() > 200 and reloaded.pixelColor(4, 4).red() < 20

    # Displacement remap leaves clean transparent borders (no uninitialized BORDER_TRANSPARENT garbage)
    lyr = ImageLayer(name="DispImg", image_path=str(p))
    lyr.displacement_strength = 0.8
    out_fx = _apply_media_fx(reloaded, lyr, frame=0.0)
    assert out_fx.width() == 16 and out_fx.height() == 16
    border_alphas = [out_fx.pixelColor(x, 0).alpha() for x in range(16)] + [out_fx.pixelColor(0, y).alpha() for y in range(16)]
    assert any(a == 0 for a in border_alphas), f"Expected transparent displaced border pixels, got {border_alphas}"


def test_snapping_honors_ruler_guides_and_single_shape_resize() -> None:
    from PySide6.QtCore import QRectF, Qt
    from src.core.math.vec2 import Vec2
    from src.core.model.shapes import make_rectangle_path
    from src.state.studio_state import StudioState
    from src.ui.viewport.widget import ViewportWidget

    st = StudioState()
    vl = VectorLayer(name="OnlyShape", paths=[make_rectangle_path(100, 100, 100, 80)])
    hidden_guide = VectorLayer(name="HiddenGuide", paths=[make_rectangle_path(198, 100, 40, 40)], dont_render=True)
    st.doc.layers = [vl, hidden_guide]
    st.select_layer(vl.id)

    vp = ViewportWidget(st)
    vp._view_zoom = 1.0
    vp._show_guides = True
    vp._guides_v = [250.0]
    vp._guides_h = [220.0]

    # Hidden dont_render layer excluded from sibling snap rects
    assert vp._snap_engine.collect_sibling_layer_rects({vl.id}) == []

    # Draw endpoint snaps to ruler guide at x=250, y=220
    _p0, p1 = vp._snap_engine.snap_draw_shape_points(
        Vec2(100, 100), Vec2(246, 223), Qt.KeyboardModifier.NoModifier, update_guides=True
    )
    assert math.isclose(p1.x, 250.0) and math.isclose(p1.y, 220.0)

    # Single-shape resize (refs empty) still snaps to ruler guide x=250
    sx, _sy = vp._snap_engine.snap_resize_scales(
        QRectF(100, 100, 100, 80), 100.0, 100.0, 1.46, 1.0, True, False, "R"
    )
    assert math.isclose(100.0 + 100.0 * sx, 250.0, abs_tol=1e-4)
    vp.deleteLater()


def test_curver_180_normal_and_singular_homography() -> None:
    from src.core.math.vec2 import Vec2
    from src.core.rigging.curver import CurverSample, _interp_sample
    from src.core.rigging.mesh import compute_quad_homography

    # Opposing normals across a hairpin 180-deg curve keep unit length (never collapse to (0,0))
    s0 = CurverSample(pos=Vec2(0, 0), normal=Vec2(0, 1), arc_len=0.0, s_norm=0.0, width=1.0, param_u=0.0)
    s1 = CurverSample(pos=Vec2(10, 0), normal=Vec2(0, -1), arc_len=10.0, s_norm=1.0, width=1.0, param_u=1.0)
    mid = _interp_sample([s0, s1], 0.5, by_param=True)
    assert math.isclose(mid.normal.length(), 1.0, abs_tol=1e-4)

    # Collinear degenerate quad returns None instead of throwing vertices to +/-infinity
    src = [Vec2(0, 0), Vec2(10, 0), Vec2(20, 0), Vec2(30, 0)]
    dst = [Vec2(0, 0), Vec2(5, 5), Vec2(10, 10), Vec2(15, 15)]
    assert compute_quad_homography(src, dst) is None


def test_variable_brush_stroke_honors_overrides_and_rgba_cache(monkeypatch) -> None:
    import types
    import numpy as np
    from PySide6.QtGui import QColor, QImage, QPainter
    from src.core.math.vec2 import Vec2
    from src.core.model.shapes import VectorPath, VectorPoint
    from src.core.model.types import ShapeStyle
    from src.engine.rendering import vector_brushes as vb
    import src.core.brushes.abr_loader as abr_loader

    # 1. RGBA stamp shares a single cache slot regardless of tint RGB
    vb.clear_abr_cache()
    fake_tip = types.SimpleNamespace(rgba=np.full((8, 8, 4), 200, dtype=np.uint8), alpha=None)
    monkeypatch.setattr(abr_loader, "get_abr_tip", lambda _pid: fake_tip)
    im1 = vb._get_abr_tinted_qimage("rgba_demo", 255, 0, 0)
    im2 = vb._get_abr_tinted_qimage("rgba_demo", 0, 255, 0)
    assert im1 is im2 and len(vb._ABR_QIMAGE_CACHE) == 1
    vb.clear_abr_cache()

    # 2. Variable brush stroke honors animated stroke_color_override & stroke_width_override
    vp = VectorPath(
        points=[VectorPoint(Vec2(10, 40), width=1.0), VectorPoint(Vec2(90, 40), width=1.0)],
        closed=False,
        style=ShapeStyle(fill_enabled=False, stroke_enabled=True, stroke_color="#0000FF", stroke_width=2.0),
    )
    img = QImage(100, 80, QImage.Format.Format_RGBA8888)
    img.fill(QColor("#000000"))
    p = QPainter(img)
    vb._draw_variable_brush_stroke(
        p, vp, None, None, None, 0.0,
        stroke_color_override="#FF0000",
        stroke_width_override=14.0,
    )
    p.end()
    # Center stroke pixel is red (override), and extends 5px above center (width 14 >> raw width 2)
    assert img.pixelColor(50, 40).red() > 200 and img.pixelColor(50, 40).blue() < 20
    assert img.pixelColor(50, 35).red() > 150


def test_expression_nested_lookup_and_text_color_fallback() -> None:
    from PySide6.QtCore import QRectF
    from src.core.model.bones import Bone
    from src.core.model.layers import BoneLayer, GroupLayer, TextLayer
    from src.core.rigging.expressions import apply_expression_to_bone_layer, build_expression_switch
    from src.engine.rendering.text_renderer import _make_text_brush_pen

    # 1. Nested Expression Switch inside HeadGroup is reused (no duplicate created at root)
    sw = build_expression_switch("b_head")
    grp = GroupLayer(name="HeadGroup", children=[sw])
    rig = BoneLayer(name="Char", bones=[Bone(id="b_head", name="Head")], children=[grp])
    assert apply_expression_to_bone_layer(rig, "Happy", frame=12) is True
    assert len(rig.children) == 1
    assert any(k.frame == 12 for k in sw.active_child_track.keyframes)

    # 2. "Arrowhead" bone does not falsely trigger head bone creation
    rig_prop = BoneLayer(name="PropRig", bones=[Bone(id="b_arr", name="Arrowhead")], children=[])
    assert apply_expression_to_bone_layer(rig_prop, "Happy", frame=4) is False

    # 3. Invalid text_color falls back cleanly to valid white (never black invalid QColor)
    tl = TextLayer(name="BadColorTxt", text="Hi", text_color="not-hex", gradient_enabled=False)
    pen = _make_text_brush_pen(tl, "not-hex", QRectF(0, 0, 80, 30))
    assert pen.color().isValid() and pen.color().red() == 255 and pen.color().blue() == 255


def test_outer_glow_miss_matches_cache_hit() -> None:
    from src.core.model.shapes import make_rectangle_path
    from src.engine.renderer import render_to_qimage
    from src.engine.rendering.layer_fx import invalidate_layer_fx_cache

    invalidate_layer_fx_cache()
    p = make_rectangle_path(40, 40, 40, 40)
    p.style.fill_color = "#FFFFFF"
    p.style.fill_enabled = True
    p.style.stroke_enabled = False
    vl = VectorLayer(
        name="GlowBox",
        paths=[p],
        outer_glow_enabled=True,
        outer_glow_radius=16.0,
        outer_glow_intensity=0.8,
        outer_glow_color="#38BDF8",
    )
    doc = Document(name="GlowParity", width=120, height=120, layers=[vl], background_color="#000000")
    img_miss = render_to_qimage(doc, frame=0, show_bones=False)
    img_hit = render_to_qimage(doc, frame=0, show_bones=False)
    # Cache-miss and cache-hit renders must match byte-for-byte (no glow opacity flicker)
    for x in (30, 36, 40, 60, 84, 90):
        c1 = img_miss.pixelColor(x, 60)
        c2 = img_hit.pixelColor(x, 60)
        assert (c1.red(), c1.green(), c1.blue(), c1.alpha()) == (c2.red(), c2.green(), c2.blue(), c2.alpha())


def test_pose_card_root_dy_is_idempotent_and_turnaround_head_match() -> None:
    from src.core.model.bones import Bone
    from src.core.model.layers import BoneLayer
    from src.core.rigging.pose_library import apply_pose_to_bone_layer
    from src.core.rigging.turnaround import apply_turnaround_view

    rig = BoneLayer(name="Fox", bones=[Bone(id="h", name="Head")])
    rig.tracks["y"].default_value = 300.0
    pose = {"name": "Leap", "root_dy": -78.0, "bones": {"Head": {"angle_delta": 10.0}}}
    apply_pose_to_bone_layer(rig, pose, frame=12)
    apply_pose_to_bone_layer(rig, pose, frame=12)
    # Re-applying the same pose at frame 12 must NOT compound -78 - 78 = -156
    y_kf = next(k.value for k in rig.tracks["y"].keyframes if k.frame == 12)
    assert math.isclose(y_kf, 222.0, abs_tol=1e-4)

    # "Spearhead" bone must not falsely trigger turnaround creation
    prop_rig = BoneLayer(name="Spear", bones=[Bone(id="s", name="Spearhead")])
    assert apply_turnaround_view(prop_rig, "Side_90", frame=0) is False


def test_rig_tools_scale_argb_and_nested_tint() -> None:
    from src.core.model.layers import GroupLayer
    from src.core.model.shapes import make_rectangle_path
    from src.core.rigging.rig_tools import _tint_layer_colors, scale_hex_color

    # Qt #AARRGGBB keeps alpha prefix intact while scaling RGB
    assert scale_hex_color("#80FF6432", 0.5) == "#80803219"
    assert scale_hex_color("#FF6432", 0.5) == "#803219"

    # Recursive tint darkens nested VectorLayer inside GroupLayer AND gradient_stops
    p = make_rectangle_path(0, 0, 20, 20)
    p.style.fill_color = "#FFFFFF"
    p.style.fill_enabled = True
    p.style.gradient_enabled = True
    p.style.gradient_stops = [(0.0, "#80FFFFFF"), (1.0, "#C0646464")]
    inner = VectorLayer(name="SubLimb", paths=[p])
    grp = GroupLayer(name="ArmGroup", children=[inner])
    _tint_layer_colors(grp, 0.5)
    assert p.style.fill_color == "#808080"
    assert p.style.gradient_stops[0][1] == "#80808080"
    assert p.style.gradient_stops[1][1] == "#C0323232"


def test_obj_uv_companion_texture_and_gltf_root_dedup(tmp_path) -> None:
    import base64
    import json
    import struct
    from PIL import Image
    from src.core.rigging.obj_loader import load_glb_to_mesh3d_layer, load_obj_to_mesh3d_layer

    # 1. OBJ with vt UVs picks up companion albedo PNG (instead of flat #90CAF9) and ignores bad vertex index
    tex_p = tmp_path / "model_albedo.png"
    Image.new("RGB", (8, 8), (220, 40, 40)).save(tex_p)
    obj_p = tmp_path / "quad.obj"
    obj_p.write_text(
        "v 0 0 0\nv 1 0 0\nv 0 1 0\n"
        "vt 0.2 0.2\nvt 0.8 0.2\nvt 0.2 0.8\n"
        "f 1/1 2/2 3/3\n"
        "f 1 2 999\n",
        encoding="utf-8",
    )
    lyr = load_obj_to_mesh3d_layer(obj_p)
    assert len(lyr.faces) == 1
    assert lyr.face_colors and lyr.face_colors[0].lower() == "#dc2828"

    # 2. glTF without "scenes" visits only root nodes (child mesh is NOT duplicated) + supports TRIANGLE_FAN
    verts = struct.pack("<12f", 0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0)
    b64 = base64.b64encode(verts).decode("ascii")
    gltf = {
        "asset": {"version": "2.0"},
        "buffers": [{"uri": f"data:application/octet-stream;base64,{b64}", "byteLength": len(verts)}],
        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(verts)}],
        "accessors": [{"bufferView": 0, "componentType": 5126, "count": 4, "type": "VEC3"}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "mode": 6}]}],  # TRIANGLE_FAN -> 2 tris
        "nodes": [{"children": [1]}, {"mesh": 0}],
    }
    gltf_p = tmp_path / "hier.gltf"
    gltf_p.write_text(json.dumps(gltf), encoding="utf-8")
    g_lyr = load_glb_to_mesh3d_layer(gltf_p)
    assert len(g_lyr.faces) == 2  # NOT 4!


def test_diagnostics_video_matte_patch_and_duplicate_bone_id(tmp_path) -> None:
    from src.core.diagnostics import audit_document_health, relink_missing_media, repair_dangling_references
    from src.core.model.bones import Bone
    from src.core.model.layers import BoneLayer, PatchLayer, VideoLayer

    vid_real = tmp_path / "media" / "clip.mp4"
    vid_real.parent.mkdir(parents=True)
    vid_real.write_bytes(b"mp4")

    vl = VectorLayer(name="Matted", matte_layer_id="gone_matte")
    pl = PatchLayer(name="JointPatch", target_layer_id="gone_limb")
    vid = VideoLayer(name="Clip", video_path=str(tmp_path / "old" / "clip.mp4"))
    rig = BoneLayer(
        name="DupRig",
        bones=[Bone(id="dup", name="A"), Bone(id="dup", name="B")],
        camera_turn_bone_id="gone_turn",
    )
    doc = Document(name="DiagFull", layers=[vl, pl, vid, rig])

    rep = audit_document_health(doc)
    cats = {i.category for i in rep.issues}
    assert {"MissingVideo", "DuplicateBoneID", "BrokenCameraTurnBone", "BrokenMatteRef", "BrokenPatchTarget"} <= cats

    repaired = repair_dangling_references(doc)
    assert len(repaired) == 3
    assert vl.matte_layer_id is None and pl.target_layer_id is None and rig.camera_turn_bone_id is None

    relinked = relink_missing_media(doc, tmp_path / "media")
    assert len(relinked) == 1 and vid.video_path == str(vid_real)


def test_template_assign_fresh_ids_remaps_all_rig_and_switch_refs(tmp_path) -> None:
    from src.core.model.bones import Bone, SmartBoneAction
    from src.core.model.layers import BoneLayer, SwitchLayer
    from src.core.model.shapes import make_rectangle_path
    from src.core.model.types import InterpolationType
    from src.core.serialization.template_library import load_layer_template, save_layer_template

    b1 = Bone(id="old_b1", name="Dial", angle=0.0)
    b2 = Bone(id="old_b2", name="Arm", parent_id="old_b1", angle_control_bone_id="old_b1")
    v_a = VectorLayer(id="old_va", name="A", bound_bone_id="old_b2", paths=[make_rectangle_path(0, 0, 10, 10)])
    v_a.paths[0].points[0].bone_weights = {"old_b2": 1.0}
    v_b = VectorLayer(id="old_vb", name="B", matte_layer_id="old_va")
    sw = SwitchLayer(id="old_sw", name="Hand", children=[v_a, v_b])
    sw.active_child_track.default_value = "old_va"
    sw.active_child_track.set_keyframe(5, "old_vb", InterpolationType.STEP)
    sa = SmartBoneAction(
        bone_id="old_b1",
        name="Turn",
        target_type="switch",
        target_id="old_sw",
        switch_ids=["old_va", "old_vb"],
        bone_angle_deltas={"old_b2": 45.0},
        layer_prop_deltas={"old_va": {"x": 12.0}},
    )
    rig = BoneLayer(name="TplRig", bones=[b1, b2], camera_turn_bone_id="old_b1", smart_actions=[sa], children=[sw])

    tpath = save_layer_template(rig, "RigTest.", root=tmp_path)
    assert tpath.name == "RigTest.template.json"
    loaded = load_layer_template(tpath)
    assert isinstance(loaded, BoneLayer)
    nb1, nb2 = loaded.bones[0], loaded.bones[1]
    nsw = loaded.children[0]
    nva, nvb = nsw.children[0], nsw.children[1]
    assert nb1.id != "old_b1" and nb2.angle_control_bone_id == nb1.id
    assert loaded.camera_turn_bone_id == nb1.id
    assert nvb.matte_layer_id == nva.id
    assert nva.bound_bone_id == nb2.id
    assert nb2.id in nva.paths[0].points[0].bone_weights
    assert nsw.active_child_track.default_value == nva.id
    assert nsw.active_child_track.keyframes[0].value == nvb.id
    nsa = loaded.smart_actions[0]
    assert nsa.bone_id == nb1.id and nsa.target_id == nsw.id
    assert nsa.switch_ids == [nva.id, nvb.id]
    assert nb2.id in nsa.bone_angle_deltas and nva.id in nsa.layer_prop_deltas


def test_moho_import_dynamics_opacity_and_nested_independent_angle() -> None:
    import math
    from src.core.serialization.moho_io import _apply_layer_transform, _convert_bone_layer

    raw_rig = {
        "name": "MohoRig",
        "skeleton": {
            "bones": [
                {"name": "Root", "parent": -1, "anim_angle": {"val": [-math.pi / 6]}, "length": 0.2},
                {"name": "Mid", "parent": 0, "anim_angle": {"val": [-math.pi / 6]}, "fixed_angle": True, "length": 0.2,
                 "pos_dynamics": True, "angle_dynamics": False, "pos_control_scale": {"x": 0.5, "y": -0.25}},
                {"name": "Tip", "parent": 1, "anim_angle": {"val": [0.0]}, "fixed_angle": True, "length": 0.2},
            ]
        },
        "layers": [],
    }
    bl = _convert_bone_layer(raw_rig, scale=300.0, zf=None, extract_dir=None)
    mid_b, tip_b = bl.bones[1], bl.bones[2]
    assert mid_b.dynamics_enabled is True
    assert mid_b.dyn_pos_enabled is True and mid_b.dyn_angle_enabled is False
    assert math.isclose(mid_b.pos_control_scale_x, 0.5) and math.isclose(mid_b.pos_control_scale_y, -0.25)
    # Root=30°, Mid rel=30° -> world 60°, Tip rel=0° -> world 60° (not 90° from mutated cache!)
    assert math.isclose(mid_b.angle, 60.0, abs_tol=1e-3)
    assert math.isclose(tip_b.angle, 60.0, abs_tol=1e-3)

    vl = VectorLayer(name="AlphaLayer")
    _apply_layer_transform(vl, {"transforms": {"alpha": {"val": [0.4]}}}, scale=1.0)
    assert math.isclose(vl.tracks["opacity"].default_value, 0.4, abs_tol=1e-4)


def test_svg_gradient_href_inheritance_and_hsl_one_percent() -> None:
    from src.core.serialization.svg_importer import _parse_css_color, parse_svg_to_vector_paths

    # hsl(0, 1%, 50%) is nearly neutral gray (#817E7E), NOT pure red (#FF0000)!
    hx_gray, a_gray = _parse_css_color("hsl(0, 1%, 50%)")
    assert hx_gray == "#817E7E" and math.isclose(a_gray, 1.0)
    # Space-separated CSS Color 4 rgb syntax with alpha percent
    hx_rgb, a_rgb = _parse_css_color("rgb(100% 0% 0% / 50%)")
    assert hx_rgb == "#FF0000" and math.isclose(a_rgb, 0.5, abs_tol=1e-3)

    # Inherited xlink:href / href gradient stops (Figma / Illustrator style)
    svg = """<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 100 100">
      <defs>
        <linearGradient id="base">
          <stop offset="0%" stop-color="#112233"/>
          <stop offset="100%" stop-color="#445566"/>
        </linearGradient>
        <radialGradient id="derived" xlink:href="#base"/>
      </defs>
      <rect x="0" y="0" width="80" height="80" fill="url(#derived)"/>
    </svg>"""
    paths, _sz = parse_svg_to_vector_paths(svg)
    assert len(paths) == 1
    assert paths[0].style.gradient_enabled is True
    assert paths[0].style.gradient_type == "radial"
    assert paths[0].style.gradient_stops == [(0.0, "#112233"), (1.0, "#445566")]


def test_audio_shared_pcm_decoder_and_partial_bytes() -> None:
    import struct
    from src.core.audio.beat_detect import pcm_bytes_to_float32
    from src.engine.audio import _pcm_bytes_to_float32

    assert _pcm_bytes_to_float32 is pcm_bytes_to_float32
    # Partial trailing byte in 16-bit and 32-bit PCM never crashes
    s16 = struct.pack("<hh", 16384, -16384) + b"\x7f"
    arr16 = pcm_bytes_to_float32(s16, 2)
    assert len(arr16) == 2 and math.isclose(float(arr16[0]), 0.5, abs_tol=1e-3)
    assert len(pcm_bytes_to_float32(b"\x01\x02\x03", 4)) == 0


def test_video_editor_ripple_and_tts_merge_stereo_24bit(tmp_path) -> None:
    import wave
    from src.engine.tts import merge_dialogue_wavs
    from src.engine.video_editor import ripple_delete_timeline_range

    subs = [(0, 10, "A"), (12, 20, "B"), (15, 35, "C"), (40, 50, "D")]
    new_subs, _ = ripple_delete_timeline_range(subs, [], del_start=10, del_end=25)
    # "B" fully inside [10,25] dropped; "C" starting inside [10,25) clamps start to 10; "D" shifts left by 15
    assert new_subs == [(0, 10, "A"), (10, 20, "C"), (25, 35, "D")]

    # Merge stereo 24-bit WAV into mono 16-bit WAV cleanly without crashing
    w_in = tmp_path / "stereo24.wav"
    val = 4194304  # ~0.5 full scale in 24-bit signed PCM
    frame_b = val.to_bytes(3, "little", signed=True) * 2  # stereo L+R
    with wave.open(str(w_in), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(3)
        wf.setframerate(24000)
        wf.writeframes(frame_b * 100)
    w_out = merge_dialogue_wavs([(w_in, 0.0)], tmp_path / "merged.wav", sample_rate=24000)
    with wave.open(str(w_out), "rb") as wf:
        assert wf.getnchannels() == 1 and wf.getsampwidth() == 2 and wf.getnframes() == 100


def test_undo_commands_keep_selection_lists_synced() -> None:
    from src.core.model.bones import Bone
    from src.core.model.layers import BoneLayer
    from src.state.studio_state import StudioState
    from src.state.studio_state.commands import _AddBoneCommand, _DeleteBoneCommand, _DeleteLayerCommand

    st = StudioState()
    rig = BoneLayer(name="UndoRig")
    st.doc.layers.append(rig)
    st.select_layer(rig.id)
    sel_pings: list[int] = []
    st.selection_changed.connect(lambda: sel_pings.append(1))

    b = Bone(id="ub1", name="NewBone")
    st.undo_stack.push(_AddBoneCommand(rig, b, st))
    assert st.selected_bone_id == "ub1" and st.selected_bone_ids == ["ub1"]
    pings_before = len(sel_pings)
    st.undo_stack.undo()
    assert st.selected_bone_id is None and st.selected_bone_ids == []
    assert len(sel_pings) > pings_before

    st.undo_stack.redo()
    st.undo_stack.push(_DeleteBoneCommand(rig, 0, b, st))
    assert st.selected_bone_id is None and st.selected_bone_ids == []
    st.undo_stack.undo()
    assert st.selected_bone_id == "ub1" and st.selected_bone_ids == ["ub1"]

    idx = st.doc.layers.index(rig)
    st.undo_stack.push(_DeleteLayerCommand(st.doc.layers, idx, rig, st))
    st.undo_stack.undo()
    assert st.selected_layer_id == rig.id and st.selected_layer_ids == [rig.id]


def test_translator_and_unlimited_svg_edge_cases(tmp_path) -> None:
    import io
    import json
    from unittest.mock import patch
    from PIL import Image
    from src.engine.translator import translate_text
    from src.engine.unlimited_svg import extract_svg_block, prepare_unlimited_svg_image

    # Case-insensitive & strict extraction
    assert extract_svg_block("noise only") == ""
    assert extract_svg_block("<svg viewBox='0 0 10 10'><rect/>") == ""
    assert extract_svg_block("```xml\n<SVG width='4'><path/></SVG >\n```") == "<SVG width='4'><path/></SVG >"
    assert extract_svg_block("<svgg></svgg>") == ""

    # prepare_unlimited_svg_image closes file handle so file can be deleted immediately on Windows
    p = tmp_path / "temp_rgba.png"
    Image.new("RGBA", (32, 24), (10, 20, 30, 128)).save(p)
    padded, orig_wh = prepare_unlimited_svg_image(p, canvas_size=64)
    assert padded.size == (64, 64) and orig_wh == (32, 24)
    p.unlink()

    # MyMemory rate-limit warning & non-200 status must fall back to original text;
    # Google clients5 empty nested list must not crash.
    class _FakeResp(io.BytesIO):
        def __enter__(self):
            return self
        def __exit__(self, *args):
            self.close()

    def _mock_urlopen_warn(req, timeout=7):
        url = req.full_url
        if "clients5.google.com" in url:
            return _FakeResp(json.dumps([[]]).encode("utf-8"))
        if "translate.googleapis.com" in url:
            return _FakeResp(json.dumps([[None]]).encode("utf-8"))
        return _FakeResp(json.dumps({
            "responseStatus": 429,
            "responseData": {"translatedText": "MYMEMORY WARNING: YOU USED ALL AVAILABLE FREE TRANSLATIONS"},
        }).encode("utf-8"))

    with patch("urllib.request.urlopen", side_effect=_mock_urlopen_warn):
        assert translate_text("Hello fox", "en", "km") == "Hello fox"

    def _mock_urlopen_ok(req, timeout=7):
        url = req.full_url
        if "mymemory" in url:
            return _FakeResp(json.dumps({
                "responseStatus": 200,
                "responseData": {"translatedText": "សួស្តីកញ្ជ្រោង"},
            }).encode("utf-8"))
        raise OSError("offline")

    with patch("urllib.request.urlopen", side_effect=_mock_urlopen_ok):
        assert translate_text("Hello fox", "en", "km") == "សួស្តីកញ្ជ្រោង"


def test_delete_and_vector_mesh_ops_sync_selection_and_undo() -> None:
    from src.core.math.vec2 import Vec2
    from src.core.model.bones import Bone
    from src.core.model.layers import BoneLayer, VectorLayer
    from src.core.model.shapes import make_rectangle_path
    from src.core.model.types import ToolType
    from src.state.studio_state import StudioState

    st = StudioState()
    rig = BoneLayer(name="SelRig")
    rig.bones.append(Bone(id="b_del", name="DelBone", position=Vec2(0, 0), angle=0.0, length=50.0))
    st.doc.layers.append(rig)
    st.select_layer(rig.id)
    st.set_tool(ToolType.SELECT_BONE)
    st.selected_bone_id = "b_del"
    st.selected_bone_ids = ["b_del"]
    assert st.delete_selected_object() is True
    assert st.selected_bone_id is None and st.selected_bone_ids == []

    vec = VectorLayer(name="ShapeLayer")
    vec_id = vec.id
    p = make_rectangle_path(10, 10, 80, 60)
    vec.paths.append(p)
    st.doc.layers.append(vec)
    st.select_layer(vec_id)
    st.selected_path_idx = 0
    st.selected_path_indices = [0]
    assert st.toggle_selected_path_closed(False) is True
    assert st.doc.find_layer(vec_id).paths[0].closed is False
    st.undo_stack.undo()
    vec = st.doc.find_layer(vec_id)
    assert vec.paths[0].closed is True

    assert st.copy_selected_style() is True
    vec.paths[0].style.fill_color = "#123456"
    assert st.paste_style_to_selected() is True
    st.undo_stack.undo()
    vec = st.doc.find_layer(vec_id)
    assert vec.paths[0].style.fill_color == "#123456"

    sel_pings: list[int] = []
    st.selection_changed.connect(lambda: sel_pings.append(1))
    mesh = st.create_warp_mesh_layer()
    assert mesh is not None
    mesh_id = mesh.id
    assert st.selected_layer_id == mesh_id and st.selected_layer_ids == [mesh_id]
    assert len(sel_pings) >= 1
    st.undo_stack.undo()
    assert st.doc.find_layer(mesh_id) is None

    st.select_layer(vec_id)
    st.selected_path_idx = 0
    st.selected_path_indices = [0]
    assert st.delete_selected_object() is True
    assert st.selected_path_idx is None and st.selected_path_indices == []
    assert len(st.doc.find_layer(vec_id).paths) == 0 and st.doc.find_layer(vec_id) is not None

    st.selected_path_idx = 0
    st.selected_path_indices = [0]
    assert st.delete_selected_object() is True
    assert st.selected_path_idx is None and st.selected_path_indices == []
    assert st.doc.find_layer(vec_id) is None


def test_psd_invalid_no_stray_cache_and_cutout_smooth_feather(tmp_path) -> None:
    import numpy as np
    import pytest
    from src.engine.image_cutout import compute_cutout_rgba
    from src.engine.psd_importer import parse_psd_to_group

    bad_psd = tmp_path / "corrupt.psd"
    bad_psd.write_bytes(b"NOT_A_PSD")
    cache_dir = tmp_path / "should_not_exist"
    with pytest.raises(ValueError):
        parse_psd_to_group(bad_psd, out_cache_dir=cache_dir)
    assert not cache_dir.exists()

    # White background with red square centered; feathered border on removed side should not drop to hard 0 instantly
    arr = np.full((120, 120, 4), 255, dtype=np.uint8)
    arr[40:80, 40:80] = [220, 30, 30, 255]
    cut = compute_cutout_rgba(arr, tolerance=0.18, feather_px=2.0, click_uv=None, contiguous=True)
    # Center stays solid, far corner becomes transparent, edge ring transitions smoothly (0 < alpha < 255)
    assert cut[60, 60, 3] == 255
    assert cut[2, 2, 3] == 0
    assert 0 < int(cut[39, 60, 3]) < 255  # 1px outside red square (was 0 before fix!)
    # Smooth >960px scaling path does not crash
    big = np.full((1000, 1000, 4), 255, dtype=np.uint8)
    big[350:650, 350:650] = [30, 120, 220, 255]
    cut_big = compute_cutout_rgba(big, tolerance=0.18, feather_px=2.0)
    assert cut_big[500, 500, 3] == 255 and cut_big[5, 5, 3] == 0


def test_viewport_tools_reset_drag_state_and_undo() -> None:
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication
    from src.core.math.vec2 import Vec2
    from src.core.model.layers import VectorLayer
    from src.core.model.shapes import make_rectangle_path
    from src.core.model.types import ToolType
    from src.state.studio_state import StudioState
    from src.ui.viewport.tools.fill.fill_tools import FillShapeTool
    from src.ui.viewport.tools.fill.stroke_style_tools import StrokeStyleTool
    from src.ui.viewport.tools.workspace.workspace_tool import WorkspaceTool
    from src.ui.viewport.widget import ViewportWidget

    QApplication.instance() or QApplication([])
    st = StudioState()
    vp = ViewportWidget(st)
    vp.resize(640, 360)

    def _ev(pt: QPointF, et=QEvent.Type.MouseButtonPress) -> QMouseEvent:
        return QMouseEvent(
            et, pt, pt, pt, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
        )

    # WorkspaceTool resets stale _prev_zoom_pos & _prev_rot_screen on press and does not block release commit
    ws = WorkspaceTool(vp)
    vp._prev_zoom_pos = QPointF(999.0, 999.0)
    vp._prev_rot_screen = QPointF(888.0, 888.0)
    ws.on_press(_ev(QPointF(120.0, 80.0)), Vec2(120.0, 80.0), ToolType.ZOOM_WORKSPACE)
    assert vp._prev_zoom_pos == QPointF(120.0, 80.0)
    assert ws.on_release(_ev(QPointF(120.0, 80.0), QEvent.Type.MouseButtonRelease), Vec2(120.0, 80.0), ToolType.ZOOM_WORKSPACE) is False
    ws.on_press(_ev(QPointF(150.0, 90.0)), Vec2(150.0, 90.0), ToolType.ROTATE_WORKSPACE)
    assert vp._prev_rot_screen == QPointF(150.0, 90.0)
    assert ws.on_release(_ev(QPointF(150.0, 90.0), QEvent.Type.MouseButtonRelease), Vec2(150.0, 90.0), ToolType.ROTATE_WORKSPACE) is False

    # StrokeStyleTool COLOR_POINTS is undoable and bumps _scene_rev
    vec = VectorLayer(name="ToolVec")
    vec_id = vec.id
    rect = make_rectangle_path(50, 50, 120, 90)
    vec.paths.append(rect)
    st.doc.layers.append(vec)
    st.select_layer(vec_id)
    st.active_fill_color = "#FF0055"
    rev0 = vp._scene_rev
    ss = StrokeStyleTool(vp)
    ss.on_press(_ev(QPointF(50.0, 50.0)), Vec2(50.0, 50.0), ToolType.COLOR_POINTS)
    assert st.doc.find_layer(vec_id).paths[0].points[0].point_color == "#FF0055"
    assert vp._scene_rev > rev0
    st.undo_stack.undo()
    vec = st.doc.find_layer(vec_id)
    assert vec.paths[0].points[0].point_color is None

    # FillShapeTool DELETE_SHAPE clears selected_path_indices and is undoable
    st.selected_path_idx = 0
    st.selected_path_indices = [0]
    fs = FillShapeTool(vp)
    vp._pick_deepest_vector_at = lambda _pt, **_kw: (vec, 0)
    fs.on_press(_ev(QPointF(80.0, 80.0)), Vec2(80.0, 80.0), ToolType.DELETE_SHAPE)
    assert len(st.doc.find_layer(vec_id).paths) == 0 and st.selected_path_idx is None and st.selected_path_indices == []
    st.undo_stack.undo()
    assert len(st.doc.find_layer(vec_id).paths) == 1

    # Scene3DTool SCENE3D_ORBIT release returns False so ViewportWidget commits/clears _undo_tx
    from src.ui.viewport.tools.scene3d.scene3d_gizmo_tool import Scene3DTool
    s3 = Scene3DTool(vp)
    assert s3.on_release(_ev(QPointF(100.0, 100.0), QEvent.Type.MouseButtonRelease), Vec2(100.0, 100.0), ToolType.SCENE3D_ORBIT) is False


def test_motion_timing_shift_and_pen_prepend_track_remap() -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from src.core.math.vec2 import Vec2
    from src.core.model.keyframes import KeyframeTrack
    from src.core.model.layers import VectorLayer
    from src.core.model.shapes import VectorPath, VectorPoint
    from src.core.model.types import InterpolationType
    from src.state.studio_state import StudioState
    from src.ui.viewport.widget import ViewportWidget

    QApplication.instance() or QApplication([])
    st = StudioState()
    vp = ViewportWidget(st)

    # 1. Pen prepend at index 0 shifts point_tracks keys cleanly (+1)
    vec = VectorLayer(name="PenVec")
    p = VectorPath(name="Open", points=[VectorPoint(Vec2(100, 100)), VectorPoint(Vec2(180, 100))], closed=False)
    vec.paths.append(p)
    tr_x = KeyframeTrack(f"{p.id}:0:x", 100.0)
    tr_x.set_keyframe(10, 120.0, InterpolationType.SMOOTH)
    vec.point_tracks[f"{p.id}:0:x"] = tr_x
    st.doc.layers.append(vec)
    st.select_layer(vec.id)
    vp._pen_active_path = (0, 0)
    vp._hit_test_vector_point = lambda _pt: None
    vp._find_nearest_segment_with_t = lambda _lyr, _pt, **_kw: None
    vp._handle_pen_mouse_press(Vec2(40, 100), Qt.KeyboardModifier.NoModifier)
    assert f"{p.id}:1:x" in vec.point_tracks and f"{p.id}:0:x" not in vec.point_tracks

    # 2. MotionPath add/delete frames shifts motion_timing alongside motion_handles and supports Undo
    vec.tracks["x"].set_keyframe(0, 0.0, InterpolationType.LINEAR)
    vec.tracks["x"].set_keyframe(10, 100.0, InterpolationType.LINEAR)
    vec.tracks["x"].set_keyframe(20, 200.0, InterpolationType.LINEAR)
    vec.motion_handles[10] = (10.0, 0.0, -10.0, 0.0)
    vec.motion_timing[10] = 1.8
    vp._selected_motion_x_frames = {("layer", 5)}
    assert vp.add_motion_frames(count=3) is True
    assert 13 in vec.motion_handles and 13 in vec.motion_timing and 10 not in vec.motion_timing
    vp._selected_motion_x_frames = {("layer", 5)}
    assert vp.delete_selected_motion_frames() is True
    assert 12 in vec.motion_handles and 12 in vec.motion_timing
    vp._selected_motion_x_frames.clear()
    vp._selected_motion_keyframe = 12
    assert vp.delete_selected_motion_frames() is True
    assert 12 not in vec.motion_timing
    st.undo_stack.undo()
    vec_restored = st.doc.find_layer(vec.id)
    assert 12 in vec_restored.motion_timing


def test_all_tool_types_have_display_name_and_usage_hint() -> None:
    from src.core.model.types import ToolType
    from src.ui.tool_options.hints import TOOL_DISPLAY_NAMES, TOOL_USAGE_HINTS

    assert [t.name for t in ToolType if t not in TOOL_DISPLAY_NAMES] == []
    assert [t.name for t in ToolType if t not in TOOL_USAGE_HINTS] == []


def test_gradient_panel_undo_conical_and_pathfinder_theme() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.model.layers import VectorLayer
    from src.core.model.shapes import make_rectangle_path
    from src.state.studio_state import StudioState
    from src.ui.panels.style.gradient_panel import GradientPanel
    from src.ui.panels.style.pathfinder_panel import PathfinderPanel
    from src.ui.theme import apply_theme

    app = QApplication.instance() or QApplication([])
    st = StudioState()
    vec = VectorLayer(name="GradVec")
    vec.paths.append(make_rectangle_path(10, 10, 100, 80))
    st.doc.layers.append(vec)
    st.select_layer(vec.id)
    st.selected_path_idx = 0

    gp = GradientPanel(st)
    gp._add_stop()
    assert len(st.doc.find_layer(vec.id).paths[0].style.gradient_stops) == 3
    st.undo_stack.undo()
    assert len(st.doc.find_layer(vec.id).paths[0].style.gradient_stops) in (0, 2)

    gp._type_cb.setCurrentIndex(gp._type_cb.findData("conical"))
    assert "qconicalgradient" in gp._preview.styleSheet()
    first_widget_before = gp._stops_lay.itemAt(0).widget()
    gp._on_angle_changed(45.0)
    assert gp._stops_lay.itemAt(0).widget() is first_widget_before

    pf = PathfinderPanel(st)
    apply_theme(app, "light", persist=False)
    pf.apply_theme_styles()
    apply_theme(app, "dark", persist=False)
    pf.apply_theme_styles()
    gp.close()
    pf.close()


def test_console_repair_refs_is_undoable() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.model.layers import VectorLayer
    from src.state.studio_state import StudioState
    from src.ui.panels.console.console_panel import ConsolePanel

    QApplication.instance() or QApplication([])
    st = StudioState()
    vec = VectorLayer(name="DanglingVec")
    vec.follow_path_layer_id = "deleted_path_id"
    st.doc.layers.append(vec)

    cp = ConsolePanel()
    cp.attach_state(st)
    assert cp.run_repair_refs() >= 1
    assert st.doc.find_layer(vec.id).follow_path_layer_id is None
    st.undo_stack.undo()
    assert st.doc.find_layer(vec.id).follow_path_layer_id == "deleted_path_id"
    cp.close()
    cp.deleteLater()


def test_srt_panel_timestamp_rounding_and_delete_cue_shifts_metadata() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.model.layers import GroupLayer, SwitchLayer
    from src.core.model.types import AudioTrack
    from src.state.studio_state import StudioState
    from src.ui.panels.audio.srt_panel import SRTPanel, _find_mouth_switch, _format_srt_time

    QApplication.instance() or QApplication([])
    # 47.991 / 24 = 1.999625s -> must carry over to 00:00:02,000 instead of 00:00:01,1000
    assert _format_srt_time(47.991, 24) == "00:00:02,000"  # type: ignore[arg-type]
    assert _format_srt_time(0, 24) == "00:00:00,000"

    sw_kh = SwitchLayer(name="មាត់")
    grp = GroupLayer(name="Char", children=[sw_kh])
    assert _find_mouth_switch(grp) is sw_kh

    st = StudioState()
    s0 = SwitchLayer(name="Sw0")
    s1 = SwitchLayer(name="Sw1")
    s2 = SwitchLayer(name="Sw2")
    st.doc.layers.extend([s0, s1, s2])
    st.doc.subtitles = [(0, 24, "One"), (24, 48, "Two"), (48, 72, "Three")]
    st.doc.subtitle_speakers = {0: "", 1: "", 2: ""}
    st.doc.subtitle_voices = {0: "v0", 1: "v1", 2: "v2"}
    st.doc.subtitle_switches = {0: s0.id, 1: s1.id, 2: s2.id}
    st.doc.audio_tracks = [
        AudioTrack(id="srt_0", name="One", file_path="a.wav", start_frame=0),
        AudioTrack(id="srt_1", name="Two", file_path="b.wav", start_frame=24),
        AudioTrack(id="srt_2", name="Three", file_path="c.wav", start_frame=48),
        AudioTrack(id="bgm", name="Music", file_path="m.wav", start_frame=0),
    ]
    panel = SRTPanel(st)
    panel._cue_status = {0: "✅ 1s", 1: "✅ 2s", 2: "⏳ Pending"}
    panel.table.selectRow(0)
    panel._delete_cue()
    assert [t[2] for t in st.doc.subtitles] == ["Two", "Three"]
    assert st.doc.subtitle_switches == {0: s1.id, 1: s2.id}
    assert panel._cue_status == {0: "✅ 2s", 1: "⏳ Pending"}
    assert [t.id for t in st.doc.audio_tracks] == ["srt_0", "srt_1", "bgm"]
    assert st.doc.audio_tracks[0].name == "Two"
    panel.close()
    panel.deleteLater()


def test_quadruped_card_nested_bone_lookup_and_physics_undo() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.math.vec2 import Vec2
    from src.core.model.bones import Bone
    from src.core.model.layers import BoneLayer, GroupLayer, VectorLayer
    from src.state.studio_state import StudioState
    from src.ui.panels.rigging.quadruped_tools_card import QuadrupedToolsCard
    from src.ui.viewport.widget import ViewportWidget

    QApplication.instance() or QApplication([])
    st = StudioState()
    nested_v = VectorLayer(name="DeepLimb")
    grp = GroupLayer(name="Limbs", children=[nested_v])
    rig = BoneLayer(name="QuadRig", children=[grp])
    rig.bones.append(Bone(id="tail1", name="Tail_1", position=Vec2(0, 0), angle=0.0, length=40.0))
    st.doc.layers.append(rig)
    st.select_layer(nested_v.id)
    st.selected_bone_id = "tail1"

    vp = ViewportWidget(st)
    card = QuadrupedToolsCard(st, vp)
    assert card._active_bone_layer() is rig
    assert rig.bones[0].dynamics_enabled is False
    card._on_physics_preset("fluffy_tail")
    assert st.doc.find_layer(rig.id).bones[0].dynamics_enabled is True
    st.undo_stack.undo()
    assert st.doc.find_layer(rig.id).bones[0].dynamics_enabled is False
    card.close()
    card.deleteLater()
    vp.close()
    vp.deleteLater()


def test_tts_dialog_appends_track_at_playhead_without_wiping_bgm(tmp_path) -> None:
    from unittest.mock import patch
    from PySide6.QtWidgets import QApplication
    from src.core.model.types import AudioTrack
    from src.state.studio_state import StudioState
    from src.ui.dialogs.tts_dialog import TTSDialog

    QApplication.instance() or QApplication([])
    st = StudioState()
    st.doc.audio_tracks = [AudioTrack(id="bgm_1", name="BGM", file_path="bgm.wav", start_frame=0)]
    st.set_frame(30)
    dlg = TTSDialog(st)
    dlg._text_edit.setText("Hello")
    with (
        patch("src.ui.dialogs.tts_dialog.synthesize_tts_to_wav", return_value=tmp_path / "x.wav"),
        patch("src.ui.dialogs.tts_dialog.extract_wav_peaks", return_value=[0.5] * 20),
        patch("PySide6.QtWidgets.QMessageBox.information"),
    ):
        dlg._on_generate()
    assert [t.id for t in st.doc.audio_tracks][0] == "bgm_1"
    assert len(st.doc.audio_tracks) == 2
    assert st.doc.audio_tracks[1].start_frame == 30
    dlg.close()
    dlg.deleteLater()


def test_run_studio_script_undo_and_error_cleanup() -> None:
    import pytest
    from src.state.studio_state import StudioState
    from src.ui.dialogs.script_editor_dialog import run_studio_script

    st = StudioState()
    n0 = len(st.doc.layers)
    out = run_studio_script("lyr = state.add_layer('vector')\nlyr.name = 'ScriptAdded'\nprint('ok')", st)
    assert out == "ok"
    assert len(st.doc.layers) == n0 + 1
    st.undo_stack.undo()
    assert len(st.doc.layers) == n0

    with pytest.raises(RuntimeError):
        run_studio_script("raise RuntimeError('boom')", st)
    assert st._undo_tx is None


def test_light_and_audio_vis_color_contrast_and_preset_undo() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.model.layers import AudioVisualizerLayer, LightLayer
    from src.state.studio_state import StudioState
    from src.ui.dialogs.audio_visualizer_dialog import AudioVisualizerDialog
    from src.ui.dialogs.light_dialog import LightDialog

    QApplication.instance() or QApplication([])
    st = StudioState()
    light = LightLayer(name="KeyLight", light_color="#0F172A")
    st.doc.layers.append(light)
    st.select_layer(light.id)
    ld = LightDialog(st)
    assert "color: #FFFFFF" in ld._col_btn.styleSheet()
    ld._apply_preset("campfire", "#FF8A3D", "#080D24", 0.82, 260.0, 360.0, 0.0, 1.0, 0.72, 0.25)
    assert st.doc.find_layer(light.id).light_style == "campfire"
    st.undo_stack.undo()
    assert st.doc.find_layer(light.id).light_style != "campfire"
    ld.close()
    ld.deleteLater()

    av = AudioVisualizerLayer(name="Spec", color="#0F172A", color2="#FDE047")
    st.doc.layers.append(av)
    ad = AudioVisualizerDialog(st, av)
    assert "color:#FFFFFF" in ad._c1_btn.styleSheet()
    assert "color:#111827" in ad._c2_btn.styleSheet()
    ad.close()
    ad.deleteLater()


def test_color_fx_reset_clears_keyframes_and_undo_with_contrast() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.model.layers import FilterLayer
    from src.core.model.keyframes import KeyframeTrack
    from src.state.studio_state import StudioState
    from src.ui.dialogs.color_fx_dialog import ColorFxDialog

    QApplication.instance() or QApplication([])
    st = StudioState()
    flt = FilterLayer(name="Grade")
    tr = KeyframeTrack("color_exposure", 0.0)
    tr.set_keyframe(12, 0.75)
    flt.tracks["color_exposure"] = tr
    flt.chroma_key_color = "#FFFF00"
    st.doc.layers.append(flt)
    st.select_layer(flt.id)
    st.set_frame(12)

    dlg = ColorFxDialog(st)
    assert "color: #111827" in dlg._ck_col_btn.styleSheet()
    dlg._reset_all()
    flt_after = st.doc.find_layer(flt.id)
    assert "color_exposure" not in flt_after.tracks
    assert dlg._active_sld.value() == 0
    st.undo_stack.undo()
    assert "color_exposure" in st.doc.find_layer(flt.id).tracks
    dlg.close()
    dlg.deleteLater()


def test_switch_selection_nested_mouth_lookup_and_undo() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.model.layers import BoneLayer, GroupLayer, SwitchLayer, VectorLayer
    from src.state.studio_state import StudioState
    from src.ui.dialogs.switch_selection_dialog import SwitchSelectionDialog

    QApplication.instance() or QApplication([])
    st = StudioState()
    c0, c1 = VectorLayer(name="Closed"), VectorLayer(name="Open")
    mouth = SwitchLayer(name="មាត់", children=[c0, c1])
    head = GroupLayer(name="Head", children=[mouth])
    rig = BoneLayer(name="Hero", children=[head])
    st.doc.layers = [rig]
    st.select_layer(rig.id)
    st.set_frame(5)

    dlg = SwitchSelectionDialog(st)
    assert dlg._current_switch() is mouth
    dlg._on_scrubber_changed(1)
    assert len(st.doc.find_layer(mouth.id).active_child_track.keyframes) == 1
    st.undo_stack.undo()
    assert len(st.doc.find_layer(mouth.id).active_child_track.keyframes) == 0
    dlg.close()
    dlg.deleteLater()


def test_layer_settings_cancel_leaves_no_phantom_opacity_keyframe() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.model.layers import VectorLayer
    from src.state.studio_state import StudioState
    from src.ui.dialogs.layer_settings.dialog import LayerSettingsDialog

    QApplication.instance() or QApplication([])
    st = StudioState()
    vec = VectorLayer(name="CancelVec")
    st.doc.layers = [vec]
    st.select_layer(vec.id)
    st.set_frame(12)
    assert len(vec.tracks["opacity"].keyframes) == 0

    dlg = LayerSettingsDialog(st, vec)
    dlg._opacity_spin.setValue(45)
    dlg.reject()
    assert len(vec.tracks["opacity"].keyframes) == 0
    assert abs(vec.tracks["opacity"].default_value - 1.0) < 1e-6
    dlg.deleteLater()


def test_layer_settings_header_opacity_and_blend_not_clobbered_by_general_tab() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.model.layers import VectorLayer
    from src.state.studio_state import StudioState
    from src.ui.dialogs.layer_settings.dialog import LayerSettingsDialog

    QApplication.instance() or QApplication([])
    st = StudioState()
    vec = VectorLayer(name="HdrVec")
    st.doc.layers = [vec]
    st.select_layer(vec.id)

    dlg = LayerSettingsDialog(st, vec)
    dlg._tabs.setCurrentWidget(dlg._general_tab)
    dlg._opacity_spin.setValue(150)
    dlg._blend_cb.setCurrentText("Multiply")
    dlg._commit_and_accept()
    assert abs(vec.tracks["opacity"].default_value - 1.5) < 1e-6
    assert vec.blend_mode == "multiply"
    dlg.deleteLater()


def test_quick_settings_batch_apply_is_undoable() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.model.layers import VectorLayer
    from src.state.studio_state import StudioState
    from src.ui.dialogs.layer_settings.quick_settings import QuickSettingsDialog

    QApplication.instance() or QApplication([])
    st = StudioState()
    v1, v2 = VectorLayer(name="A"), VectorLayer(name="B")
    st.doc.layers = [v1, v2]
    st.selected_layer_id = v1.id
    st.selected_layer_ids = [v1.id, v2.id]
    dlg = QuickSettingsDialog(st, v1)
    dlg.dont_render_chk.setChecked(True)
    dlg.dont_render_chk.blockSignals(True)
    dlg._apply_and_close()
    assert st.doc.find_layer(v1.id).dont_render is True and st.doc.find_layer(v2.id).dont_render is True
    st.undo_stack.undo()
    assert st.doc.find_layer(v2.id).dont_render is False
    dlg.deleteLater()


def test_layer_settings_swatch_preserves_alpha() -> None:
    from PySide6.QtWidgets import QApplication, QWidget
    from src.ui.dialogs.layer_settings.widgets import get_swatch_hex, make_swatch_button

    QApplication.instance() or QApplication([])
    host = QWidget()
    btn = make_swatch_button("#80FF0000", host, lambda: None)
    assert get_swatch_hex(btn).lower() == "#80ff0000"
    assert "rgba(255, 0, 0," in btn.styleSheet()
    btn.set_swatch_color("#38BDF8")
    assert get_swatch_hex(btn).lower() == "#38bdf8"
    host.deleteLater()


def test_export_dialog_disconnects_cancel_signal() -> None:
    from PySide6.QtWidgets import QApplication, QWidget
    from src.state.studio_state import StudioState
    from src.ui.dialogs.export_dialog import ExportDialog

    QApplication.instance() or QApplication([])
    st = StudioState()
    parent = QWidget()
    parent.state = st  # type: ignore[attr-defined]
    dlg = ExportDialog(st.doc, parent=parent)
    called = []
    dlg._cancel_bound_slot = lambda: called.append(1)
    st.cancel_process_requested.connect(dlg._cancel_bound_slot)
    st.cancel_process_requested.emit()
    assert called == [1]
    dlg._disconnect_cancel_signal()
    st.cancel_process_requested.emit()
    assert called == [1]
    dlg.close()
    dlg.deleteLater()
    parent.deleteLater()


def test_color_fx_specs_have_no_duplicate_attrs() -> None:
    from src.ui.dialogs.color_fx_dialog import COLOR_ADJUST_SPECS

    attrs = [a for a, _lbl, _ik, _lo, _hi in COLOR_ADJUST_SPECS]
    assert len(attrs) == len(set(attrs))


def test_blend_morphs_applies_smart_action_deltas_with_undo() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.math.vec2 import Vec2
    from src.core.model.bones import Bone, SmartBoneAction
    from src.core.model.layers import BoneLayer, VectorLayer
    from src.core.model.shapes import VectorPath, VectorPoint
    from src.state.studio_state import StudioState
    from src.ui.dialogs.blend_morphs_dialog import BlendMorphsDialog

    QApplication.instance() or QApplication([])
    st = StudioState()
    vp = VectorPath(name="P", points=[VectorPoint(Vec2(10.0, 20.0))])
    vl = VectorLayer(name="Art", paths=[vp])
    b0 = Bone(name="Dial", angle=0.0)
    b1 = Bone(name="Spine", angle=15.0)
    sa = SmartBoneAction(
        name="Lean",
        bone_id=b0.id,
        bone_angle_deltas={b1.id: 40.0},
        point_deltas={vl.id: {f"{vp.id}:0": [8.0, -6.0]}},
    )
    bl = BoneLayer(name="Rig", bones=[b0, b1], smart_actions=[sa], children=[vl])
    st.doc.layers = [bl]
    st.select_layer(bl.id)
    st.set_frame(10)

    dlg = BlendMorphsDialog(st)
    assert len(dlg._morph_rows) == 1
    assert dlg.apply_morph_weights({sa.id: 0.5}, absolute=True) is True
    bl_after = st.doc.find_layer(bl.id)
    assert abs(bl_after.bone_tracks[f"{b1.id}:angle"].keyframes[-1].value - 35.0) < 1e-6
    vl_after = st.doc.find_layer(vl.id)
    assert abs(vl_after.point_tracks[f"{vp.id}:0:x"].keyframes[-1].value - 14.0) < 1e-6
    assert abs(vl_after.point_tracks[f"{vp.id}:0:y"].keyframes[-1].value - 17.0) < 1e-6
    st.undo_stack.undo()
    assert f"{b1.id}:angle" not in st.doc.find_layer(bl.id).bone_tracks
    assert f"{vp.id}:0:x" not in st.doc.find_layer(vl.id).point_tracks
    dlg.close()
    dlg.deleteLater()


def test_layer_panel_empty_context_menu_and_undo_ops(monkeypatch) -> None:
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QApplication, QMenu
    from src.core.model.layers import VectorLayer
    from src.state.studio_state import StudioState
    import src.ui.panels.layers.layer_panel as lp_mod
    from src.ui.panels.layers.layer_panel import LayerPanel

    class _NoExecMenu(QMenu):
        def exec(self, *_a, **_kw):
            return None

    QApplication.instance() or QApplication([])
    st = StudioState()
    v1 = VectorLayer(name="One")
    v2 = VectorLayer(name="Two")
    st.doc.layers = [v1, v2]
    st.selected_layer_id = None
    st.selected_layer_ids = []
    panel = LayerPanel(st)

    # Empty-selection context menu must not crash with UnboundLocalError on make_studio_icon
    monkeypatch.setattr(lp_mod, "QMenu", _NoExecMenu)
    panel._open_context_menu(QPoint(5, 5))

    # Blend mode + Wrap in Group + Move must be undoable
    st.select_layer(v1.id)
    panel._set_layer_blend_mode(v1, "multiply")
    assert st.doc.find_layer(v1.id).blend_mode == "multiply"
    st.undo_stack.undo()
    assert st.doc.find_layer(v1.id).blend_mode == "normal"

    panel._wrap_in_group()
    assert st.doc.layers[0].layer_type.value == "group"
    st.undo_stack.undo()
    assert st.doc.layers[0].id == v1.id
    panel.deleteLater()


def test_properties_panel_no_phantom_stroke_keyframe_and_nested_follow_path() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.math.vec2 import Vec2
    from src.core.model.layers import GroupLayer, VectorLayer
    from src.core.model.shapes import VectorPath, VectorPoint
    from src.state.studio_state import StudioState
    from src.ui.panels.properties.properties_panel import PropertiesPanel

    QApplication.instance() or QApplication([])
    st = StudioState()
    vp = VectorPath(name="Curve", points=[VectorPoint(Vec2(0.0, 0.0)), VectorPoint(Vec2(50.0, 0.0))])
    nested_path = VectorLayer(name="NestedPath", paths=[vp])
    grp = GroupLayer(name="Folder", children=[nested_path])
    mover = VectorLayer(name="Mover", paths=[VectorPath(name="Box", points=[VectorPoint(Vec2(1.0, 1.0))])])
    st.doc.layers = [grp, mover]
    st.select_layer(mover.id)

    pp = PropertiesPanel(st)
    combo_ids = [pp._follow_path_combo.itemData(i) for i in range(pp._follow_path_combo.count())]
    assert nested_path.id in combo_ids

    # Toggling Fill must NOT create a phantom stroke_width keyframe
    pp._fill_chk.setChecked(not pp._fill_chk.isChecked())
    assert f"{mover.paths[0].id}:stroke_width" not in mover.point_tracks
    assert "border: 3px solid" in pp._stroke_col_btn.styleSheet()
    pp.deleteLater()


def test_video_timeline_split_preserves_category_and_subtitle_metadata() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.model.types import AudioTrack
    from src.engine.video_editor import kept_subtitle_indices, ripple_delete_timeline_range
    from src.state.studio_state import StudioState
    from src.ui.panels.timeline.video_timeline_panel import VideoTimelinePanel

    QApplication.instance() or QApplication([])
    st = StudioState()
    st.doc.audio_tracks = [
        AudioTrack(id="bg1", name="BGM", file_path="", start_frame=0, category="bg", waveform_peaks=[0.5] * 40)
    ]
    st.doc.subtitles = [(0, 20, "First"), (25, 45, "Second")]
    st.doc.subtitle_speakers = {0: "c0", 1: "c1"}
    st.doc.subtitle_switches = {0: "sw0", 1: "sw1"}
    st.doc.subtitle_voices = {0: "v0", 1: "v1"}
    panel = VideoTimelinePanel(st)

    # Audio split preserves category="bg"
    st.set_frame(15)
    panel.canvas._selected_clip = ("audio", 0)
    assert panel.split_selected_at_playhead() is True
    assert st.doc.audio_tracks[1].category == "bg"

    # CC split copies & shifts speakers/switches/voices
    st.set_frame(10)
    panel.canvas._selected_clip = ("cc", 0)
    assert panel.split_selected_at_playhead() is True
    assert st.doc.subtitle_speakers == {0: "c0", 1: "c0", 2: "c1"}
    assert st.doc.subtitle_voices == {0: "v0", 1: "v0", 2: "v1"}

    # CC delete shifts speakers/switches/voices back
    panel.canvas._selected_clip = ("cc", 0)
    panel.canvas._selected_clips = {("cc", 0)}
    assert panel.delete_selected_clip() is True
    assert st.doc.subtitle_speakers == {0: "c0", 1: "c1"}

    # Ripple delete kept indices match
    kept = kept_subtitle_indices(st.doc.subtitles, 5, 22)
    ns, _na = ripple_delete_timeline_range(st.doc.subtitles, st.doc.audio_tracks, 5, 22)
    assert len(kept) == len(ns)
    panel.deleteLater()


def test_style_panel_reset_and_rename_are_complete_and_undoable() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.math.vec2 import Vec2
    from src.core.model.layers import VectorLayer
    from src.core.model.shapes import VectorPath, VectorPoint
    from src.core.model.types import ShapeStyle
    from src.state.studio_state import StudioState
    from src.ui.panels.style.style_panel import MohoStylePanel

    QApplication.instance() or QApplication([])
    st = StudioState()
    vp = VectorPath(
        name="OldName",
        points=[VectorPoint(Vec2(0.0, 0.0)), VectorPoint(Vec2(20.0, 0.0))],
        style=ShapeStyle(
            fill_effect="gradient",
            fill_effect2="shadow",
            stroke_effect="soft_edge",
            stroke_dashed=True,
            extra_strokes=[{"color": "#FFFFFF", "width": 8.0, "enabled": True}],
        ),
    )
    vec = VectorLayer(name="Art", paths=[vp])
    st.doc.layers = [vec]
    st.select_layer(vec.id)
    st.selected_path_idx = 0

    sp = MohoStylePanel(st)
    sp._name_edit.setText("NewShape")
    sp._on_name_edited()
    assert st.doc.find_layer(vec.id).paths[0].name == "NewShape"
    st.undo_stack.undo()
    assert st.doc.find_layer(vec.id).paths[0].name == "OldName"

    sp._on_reset()
    rs = st.doc.find_layer(vec.id).paths[0].style
    assert rs.fill_effect == "plain" and rs.fill_effect2 == "plain"
    assert rs.stroke_effect == "plain" and rs.stroke_dashed is False and rs.extra_strokes == []
    st.undo_stack.undo()
    assert st.doc.find_layer(vec.id).paths[0].style.fill_effect == "gradient"
    sp.deleteLater()


def test_actions_panel_delete_active_smart_action_and_undo() -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from src.core.model.bones import Bone, SmartBoneAction
    from src.core.model.layers import BoneLayer
    from src.state.studio_state import StudioState
    from src.ui.panels.rigging.actions_panel import ActionsPanel

    QApplication.instance() or QApplication([])
    st = StudioState()
    b0 = Bone(name="Dial", angle=0.0)
    sa = SmartBoneAction(name="Turn", bone_id=b0.id)
    bl = BoneLayer(name="Hero", bones=[b0], smart_actions=[sa])
    st.doc.layers = [bl]
    st.select_layer(bl.id)
    st.select_bone(b0.id)
    st.enter_smart_bone_action(sa.name)
    assert st.editing_smart_action_id == sa.id

    ap = ActionsPanel(st)
    # Locate the Smart Bone item in _moho_actions_list
    for i in range(ap._moho_actions_list.count()):
        it = ap._moho_actions_list.item(i)
        if it.data(Qt.ItemDataRole.UserRole) == ("Smart Bones", sa.id):
            ap._moho_actions_list.setCurrentItem(it)
            break
    ap._delete_moho_action()
    assert st.editing_smart_action_id is None
    assert len(st.doc.find_layer(bl.id).smart_actions) == 0
    st.undo_stack.undo()
    assert len(st.doc.find_layer(bl.id).smart_actions) == 1
    ap.deleteLater()


def test_bone_bind_panel_unbind_multi_and_library_undo() -> None:
    from PySide6.QtWidgets import QApplication, QWidget
    from src.core.model.bones import Bone
    from src.core.model.layers import BoneLayer, VectorLayer
    from src.state.studio_state import StudioState
    from src.ui.panels.assets.library_panel import LibraryPanel
    from src.ui.panels.rigging.bone_bind_panel import BoneBindPanel

    QApplication.instance() or QApplication([])
    st = StudioState()
    b0 = Bone(name="Arm", angle=0.0)
    v1 = VectorLayer(name="L1", bound_bone_id=b0.id)
    v2 = VectorLayer(name="L2", bound_bone_id=b0.id)
    bl = BoneLayer(name="Rig", bones=[b0], children=[v1, v2])
    st.doc.layers = [bl]
    st.selected_layer_id = v1.id
    st.selected_layer_ids = [v1.id, v2.id]
    vp = QWidget()
    vp._selected_vector_points = set()  # type: ignore[attr-defined]
    bb = BoneBindPanel(st, vp)  # type: ignore[arg-type]
    bb._on_unbind_selected_target()
    assert st.doc.find_layer(v1.id).bound_bone_id is None
    assert st.doc.find_layer(v2.id).bound_bone_id is None
    st.undo_stack.undo()
    assert st.doc.find_layer(v1.id).bound_bone_id == b0.id
    assert st.doc.find_layer(v2.id).bound_bone_id == b0.id
    bb.deleteLater()
    vp.deleteLater()

    lp = LibraryPanel(st)
    def _count_all(items) -> int:
        return sum(1 + _count_all(getattr(c, "children", [])) for c in items)
    if lp._list.count() > 0:
        before_n = _count_all(st.doc.layers)
        lp._list.setCurrentRow(0)
        lp._add_selected()
        assert _count_all(st.doc.layers) == before_n + 1
        assert st.selected_layer_ids == [st.selected_layer_id]
        st.undo_stack.undo()
        assert _count_all(st.doc.layers) == before_n
    lp.deleteLater()


def test_select_points_snapshot_with_animated_stroke_width_track() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.model.keyframes import KeyframeTrack
    from src.core.model.layers import VectorLayer
    from src.core.model.shapes import make_rectangle_path
    from src.state.studio_state import StudioState
    from src.ui.viewport import ViewportWidget

    QApplication.instance() or QApplication([])
    st = StudioState()
    rp = make_rectangle_path(100.0, 100.0, 80.0, 60.0)
    vl = VectorLayer(name="AnimStroke", paths=[rp])
    tr = KeyframeTrack(f"{rp.id}:stroke_width", 2.0)
    tr.set_keyframe(0, 2.0)
    tr.set_keyframe(10, 6.0)
    vl.point_tracks[tr.property_name] = tr
    st.doc.layers = [vl]
    st.select_layer(vl.id)
    st.set_frame(5)

    vp = ViewportWidget(st)
    vp._selected_vector_points = {(0, i) for i in range(len(rp.points))}
    bounds = vp._snapshot_point_box(vl)
    assert bounds is not None
    assert abs(vp._pt_box_stroke_widths[0] - 4.0) < 0.25
    vp.deleteLater()


def test_bone_rig_tool_nested_lookup_and_reparent_lasso() -> None:
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication
    from src.core.math.vec2 import Vec2
    from src.core.model.bones import Bone, SmartBoneAction
    from src.core.model.layers import BoneLayer, GroupLayer, VectorLayer
    from src.core.model.types import ToolType
    from src.state.studio_state import StudioState
    from src.ui.viewport import ViewportWidget
    from src.ui.viewport.tools.rigging.bone_rig_tool import BoneRiggingTool

    QApplication.instance() or QApplication([])
    st = StudioState()
    b0 = Bone(name="Root", angle=0.0, length=60.0, rest_length=None)
    b1 = Bone(name="Child", parent_id=b0.id, angle=0.0, length=50.0, rest_length=None)
    sa = SmartBoneAction(name="Dial", bone_id=b0.id)
    vl = VectorLayer(name="NestedArt")
    grp = GroupLayer(name="Folder", children=[vl])
    bl = BoneLayer(name="Rig", bones=[b0, b1], smart_actions=[sa], children=[grp])
    st.doc.layers = [bl]
    st.select_layer(vl.id)
    st.select_bone(b0.id)

    vp = ViewportWidget(st)
    assert vp._find_active_bone_layer() is bl

    tool = BoneRiggingTool(vp)
    vp._marquee_selecting_bones = True
    vp._active_lasso_drag = True
    vp._lasso_points = [Vec2(0.0, 0.0), Vec2(40.0, 0.0)]
    ev = QMouseEvent(
        QEvent.Type.MouseMove,
        QPointF(40.0, 40.0),
        QPointF(40.0, 40.0),
        QPointF(40.0, 40.0),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.ControlModifier,
    )
    assert tool.on_move(ev, Vec2(40.0, 40.0), Vec2(0.0, 40.0), ToolType.REPARENT_BONE) is True

    st.set_frame(5)
    st.sketch_scale_bones = True
    vp._brush_points = [Vec2(0.0, 0.0), Vec2(50.0, 20.0), Vec2(100.0, 10.0)]
    tool._finish_sketch_bones()
    assert f"{b0.id}:angle" in bl.bone_tracks
    assert f"{b0.id}:length" in bl.bone_tracks
    vp.deleteLater()


def test_focus_camera_on_non_vector_layer_does_not_crash_and_is_undoable() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.model.layers import ImageLayer, VectorLayer
    from src.state.studio_state import StudioState
    from src.ui.viewport import ViewportWidget

    QApplication.instance() or QApplication([])
    st = StudioState()
    img = ImageLayer(name="Pic", origin_x=10.0, origin_y=20.0)
    img.tracks["x"].default_value = 320.0
    img.tracks["y"].default_value = 240.0
    empty_vec = VectorLayer(name="Empty", origin_x=5.0, origin_y=5.0)
    st.doc.layers = [img, empty_vec]
    st.select_layer(img.id)

    vp = ViewportWidget(st)
    orig_cam_x = float(st.doc.camera_tracks["x"].default_value)
    orig_cam_y = float(st.doc.camera_tracks["y"].default_value)
    assert vp.focus_camera_on_layer(img, auto_zoom=True) is True
    assert abs(float(st.doc.camera_tracks["x"].default_value) - orig_cam_x) > 1.0
    assert abs(float(st.doc.camera_tracks["y"].default_value) - orig_cam_y) > 1.0
    st.undo_stack.undo()
    assert abs(float(st.doc.camera_tracks["x"].default_value) - orig_cam_x) < 1e-6
    assert abs(float(st.doc.camera_tracks["y"].default_value) - orig_cam_y) < 1e-6
    assert vp.focus_camera_on_layer(empty_vec, auto_zoom=False) is True
    vp.deleteLater()


def test_layer_follow_path_frame0_anchor_and_3d_gizmo_live_hud() -> None:
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication
    from src.core.math.vec2 import Vec2
    from src.core.model.layers import VectorLayer
    from src.core.model.shapes import VectorPath, VectorPoint
    from src.core.model.types import ToolType
    from src.state.studio_state import StudioState
    from src.ui.viewport import ViewportWidget
    from src.ui.viewport.tools.layer.layer_transform_tool import LayerTransformTool

    QApplication.instance() or QApplication([])
    st = StudioState()
    path_lyr = VectorLayer(
        name="Track",
        paths=[VectorPath(name="P", points=[VectorPoint(Vec2(100.0, 200.0)), VectorPoint(Vec2(300.0, 200.0))], closed=False)],
    )
    follower = VectorLayer(name="Rocket")
    st.doc.layers = [path_lyr, follower]
    st.select_layer(follower.id)
    st.set_frame(12)

    vp = ViewportWidget(st)
    tool = LayerTransformTool(vp)
    ev = QMouseEvent(
        QEvent.Type.MouseButtonPress,
        QPointF(200.0, 200.0),
        QPointF(200.0, 200.0),
        QPointF(200.0, 200.0),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    assert tool.on_press(ev, Vec2(200.0, 200.0), ToolType.FOLLOW_PATH) is True
    frames = [kf.frame for kf in follower.tracks["path_progress"].keyframes]
    assert 0 in frames and 12 in frames

    live_events = []
    st.live_transform_changed.connect(lambda: live_events.append(1))
    vp._drag_start_stage = Vec2(0.0, 0.0)
    vp._gizmo_3d_drag = {"layer_id": follower.id, "axis": "z", "dir2d": (1.0, 0.0), "start_val": 0.0, "scale": 1.0}
    vp._update_3d_axis_drag(Vec2(50.0, 0.0))
    assert "3D Z:" in vp._hud_text
    assert live_events == [1]
    vp.deleteLater()


def test_flip_ik_bend_direction_with_keyframes_no_name_error() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.interpolation.evaluator import evaluate_track
    from src.core.math.vec2 import Vec2
    from src.core.model.bones import Bone
    from src.core.model.keyframes import KeyframeTrack
    from src.core.model.layers import BoneLayer
    from src.core.model.types import InterpolationType
    from src.state.studio_state import StudioState

    QApplication.instance() or QApplication([])
    st = StudioState()
    b1 = Bone(name="Thigh", position=Vec2(0.0, 0.0), length=50.0, angle=0.0)
    b2 = Bone(name="Shin", parent_id=b1.id, length=50.0, angle=25.0, ik_bend_dir=1)
    bl = BoneLayer(name="Rig", bones=[b1, b2])
    t_bd = KeyframeTrack(f"{b2.id}:ik_bend_dir", 1.0)
    t_bd.set_keyframe(0, 1.0, InterpolationType.STEP)
    bl.bone_tracks[f"{b2.id}:ik_bend_dir"] = t_bd
    t_a = KeyframeTrack(f"{b2.id}:angle", 25.0)
    t_a.set_keyframe(0, 25.0, InterpolationType.SMOOTH)
    bl.bone_tracks[f"{b2.id}:angle"] = t_a
    st.doc.layers = [bl]
    st.select_layer(bl.id)
    st.selected_bone_id = b2.id
    st.set_frame(5)

    assert st.flip_selected_bone_ik_bend() is True
    assert evaluate_track(bl.bone_tracks[f"{b2.id}:ik_bend_dir"], 5.0) == -1.0
    assert abs(float(evaluate_track(bl.bone_tracks[f"{b2.id}:angle"], 5.0)) - (-25.0)) < 1e-6

    st.undo_stack.undo()
    bl_after = st.doc.layers[0]
    assert evaluate_track(bl_after.bone_tracks[f"{b2.id}:ik_bend_dir"], 5.0) == 1.0
    assert abs(float(evaluate_track(bl_after.bone_tracks[f"{b2.id}:angle"], 5.0)) - 25.0) < 1e-6


def test_stage_container_char_view_and_bg_undo() -> None:
    from PySide6.QtWidgets import QApplication, QComboBox
    from src.core.model.bones import Bone
    from src.core.model.layers import BoneLayer, VectorLayer
    from src.state.studio_state import StudioState
    from src.ui.stage_container import StageContainerWidget

    QApplication.instance() or QApplication([])
    st = StudioState()
    bl = BoneLayer(name="Hero", bones=[Bone(name="Head", length=30.0)])
    child_v = VectorLayer(name="Torso")
    bl.children = [child_v]
    st.doc.layers = [bl]
    st.select_layer(child_v.id)
    orig_bg = st.doc.background_color

    sc = StageContainerWidget(st)
    sc.char_view_combo = QComboBox(sc)
    sc.char_view_combo.addItem("Side", "Side_90")
    sc._on_char_view_selected(0)
    assert any("Head View" in c.name for c in st.doc.layers[0].children)
    st.undo_stack.undo()
    assert not any("Head View" in c.name for c in st.doc.layers[0].children)

    sc._on_toggle_transparent_bg(True)
    assert st.doc.background_color == "transparent"
    st.undo_stack.undo()
    assert st.doc.background_color == orig_bg
    st.undo_stack.redo()
    assert st.doc.background_color == "transparent"

    sc.cam_view_combo = QComboBox(sc)
    sc.cam_view_combo.addItem("Angle", (25.0, -15.0))
    st.set_frame(0)
    cnt_before = st.undo_stack.count()
    sc._on_cam_preset_selected(0)
    assert st.undo_stack.count() == cnt_before + 1
    assert float(st.doc.camera_tracks["yaw_y"].default_value) == 25.0
    assert float(st.doc.camera_tracks["pitch_x"].default_value) == -15.0
    st.undo_stack.undo()
    assert float(st.doc.camera_tracks["yaw_y"].default_value) == 0.0
    assert float(st.doc.camera_tracks["pitch_x"].default_value) == 0.0
    sc.deleteLater()


def test_perspective_shadow_params_persist_and_render(tmp_path) -> None:
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QApplication
    from src.core.math.vec2 import Vec2
    from src.core.model.shapes import VectorPath, VectorPoint
    from src.core.model.layers import VectorLayer
    from src.core.serialization.project_io import load_project, save_project
    from src.engine.renderer import render_document_frame
    from src.state.studio_state import StudioState
    from src.ui.dialogs.layer_settings.dialog import LayerSettingsDialog

    QApplication.instance() or QApplication([])
    st = StudioState()
    vec = VectorLayer(
        name="Card",
        paths=[
            VectorPath(
                name="Box",
                points=[
                    VectorPoint(Vec2(100.0, 100.0)),
                    VectorPoint(Vec2(220.0, 100.0)),
                    VectorPoint(Vec2(220.0, 200.0)),
                    VectorPoint(Vec2(100.0, 200.0)),
                ],
                closed=True,
            )
        ],
    )
    st.doc.layers = [vec]
    st.select_layer(vec.id)

    dlg = LayerSettingsDialog(st, vec)
    dlg._shadows_tab.persp_sh_on.setChecked(True)
    dlg._shadows_tab.s3d_blur.setValue(20.0)
    dlg._shadows_tab.s3d_scale.setValue(1.8)
    dlg._shadows_tab.s3d_shear.setValue(0.4)
    dlg._apply(live=False)
    dlg.deleteLater()

    assert vec.perspective_shadow is True
    assert abs(vec.perspective_shadow_blur - 20.0) < 1e-6
    assert abs(vec.perspective_shadow_scale - 1.8) < 1e-6
    assert abs(vec.perspective_shadow_shear - 0.4) < 1e-6

    proj_file = tmp_path / "persp_shadow.anim"
    save_project(st.doc, proj_file)
    loaded = load_project(proj_file)
    loaded_vec = loaded.layers[0]
    assert loaded_vec.perspective_shadow is True
    assert abs(loaded_vec.perspective_shadow_blur - 20.0) < 1e-6
    assert abs(loaded_vec.perspective_shadow_scale - 1.8) < 1e-6
    assert abs(loaded_vec.perspective_shadow_shear - 0.4) < 1e-6

    img = QImage(320, 180, QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(img)
    render_document_frame(p, loaded, 0.0)
    p.end()


def test_fill_builders_gradient_and_line_width_undo() -> None:
    from PySide6.QtWidgets import QApplication, QComboBox, QPushButton
    from src.core.math.vec2 import Vec2
    from src.core.model.layers import VectorLayer
    from src.core.model.shapes import VectorPath, VectorPoint
    from src.core.model.types import ToolType
    from src.state.studio_state import StudioState
    from src.ui.tool_options_bar import ToolOptionsBar
    from src.ui.viewport import ViewportWidget

    QApplication.instance() or QApplication([])
    st = StudioState()
    vp = ViewportWidget(st)
    vec = VectorLayer(
        name="Shape",
        paths=[
            VectorPath(
                name="P",
                points=[VectorPoint(Vec2(10.0, 10.0)), VectorPoint(Vec2(110.0, 10.0))],
                closed=False,
            )
        ],
    )
    vec.paths[0].style.gradient_enabled = True
    vec.paths[0].style.gradient_type = "linear"
    vec.paths[0].style.gradient_stops = [(0.0, "#FF0000"), (1.0, "#0000FF")]
    st.doc.layers = [vec]
    st.select_layer(vec.id)
    st.selected_path_idx = 0

    bar = ToolOptionsBar(st, vp)
    st.set_tool(ToolType.GRADIENT)
    bar.rebuild()
    gtype_cb = next(cb for cb in bar.findChildren(QComboBox) if cb.findData("radial") >= 0)
    gtype_cb.setCurrentIndex(gtype_cb.findData("radial"))
    assert st.doc.layers[0].paths[0].style.gradient_type == "radial"
    st.undo_stack.undo()
    assert st.doc.layers[0].paths[0].style.gradient_type == "linear"

    bar.rebuild()
    rev_btn = next(b for b in bar.findChildren(QPushButton) if "Reverse" in b.text())
    rev_btn.click()
    assert st.doc.layers[0].paths[0].style.gradient_stops[0][1].upper() == "#0000FF"
    st.undo_stack.undo()
    assert st.doc.layers[0].paths[0].style.gradient_stops[0][1].upper() == "#FF0000"

    st.set_tool(ToolType.LINE_WIDTH)
    bar.rebuild()
    bar._line_width_spin.setValue(250.0)
    assert abs(st.doc.layers[0].paths[0].points[0].width - 2.5) < 1e-6
    st.undo_stack.undo()
    assert abs(st.doc.layers[0].paths[0].points[0].width - 1.0) < 1e-6

    bar.deleteLater()
    vp.deleteLater()



def test_draw_flip_points_and_scene3d_toolbar_undo() -> None:
    from PySide6.QtWidgets import QApplication, QPushButton
    from src.core.math.vec2 import Vec2
    from src.core.model.layers import VectorLayer
    from src.core.model.shapes import VectorPath, VectorPoint
    from src.core.model.types import ToolType
    from src.state.studio_state import StudioState
    from src.ui.tool_options_bar import ToolOptionsBar
    from src.ui.viewport import ViewportWidget

    QApplication.instance() or QApplication([])
    st = StudioState()
    vp = ViewportWidget(st)
    vec = VectorLayer(
        name="Tri",
        paths=[
            VectorPath(
                name="P",
                points=[
                    VectorPoint(Vec2(10.0, 20.0)),
                    VectorPoint(Vec2(50.0, 20.0)),
                    VectorPoint(Vec2(100.0, 80.0)),
                ],
                closed=True,
            )
        ],
    )
    st.doc.layers = [vec]
    st.select_layer(vec.id)
    bar = ToolOptionsBar(st, vp)
    st.set_tool(ToolType.TRANSFORM_POINTS)
    vp._selected_vector_points = {(0, 0), (0, 1), (0, 2)}
    bar._flip_selection_or_layer(True)
    # cx = 55 -> x=10 becomes 100
    assert abs(st.doc.layers[0].paths[0].points[0].pos.x - 100.0) < 1e-6
    st.undo_stack.undo()
    assert abs(st.doc.layers[0].paths[0].points[0].pos.x - 10.0) < 1e-6

    st.set_tool(ToolType.SCENE3D_SELECT)
    bar.rebuild()
    yz_btn = next(b for b in bar.findChildren(QPushButton) if b.text() == "YZ (Z)")
    yz_btn.click()
    assert abs(float(st.doc.layers[0].tracks["rotate_y"].default_value) - 90.0) < 1e-6
    st.undo_stack.undo()
    assert abs(float(st.doc.layers[0].tracks["rotate_y"].default_value) - 0.0) < 1e-6

    bar.deleteLater()
    vp.deleteLater()



def test_tool_options_bar_delete_does_not_crash_queued_height_sync() -> None:
    from PySide6.QtWidgets import QApplication
    from src.state.studio_state import StudioState
    from src.ui.tool_options_bar import ToolOptionsBar
    from src.ui.viewport import ViewportWidget

    app = QApplication.instance() or QApplication([])
    st = StudioState()
    vp = ViewportWidget(st)
    bar = ToolOptionsBar(st, vp)
    bar.rebuild()
    bar.deleteLater()
    for _ in range(4):
        app.processEvents()
    vp.deleteLater()


def test_layer_camera_builders_follow_path_crop_and_mask_undo() -> None:
    from PySide6.QtWidgets import QApplication, QCheckBox, QDoubleSpinBox, QPushButton
    from src.core.model.layers import ImageLayer, VectorLayer
    from src.core.model.types import ToolType
    from src.state.studio_state import StudioState
    from src.ui.tool_options_bar import ToolOptionsBar
    from src.ui.viewport import ViewportWidget

    QApplication.instance() or QApplication([])
    st = StudioState()
    vp = ViewportWidget(st)
    img = ImageLayer(name="BG", crop_rect=(0.1, 0.1, 0.9, 0.9))
    img.mask_strokes = [{"x": 10.0, "y": 10.0, "r": 20.0, "mode": "erase"}]
    follower = VectorLayer(name="Ball", follow_path_layer_id="path_1")
    st.doc.layers = [img, follower]

    bar = ToolOptionsBar(st, vp)
    # Follow Path: Position % at frame 10 (Frame-0 anchor + undo), Rotate toggle, Clear
    st.select_layer(follower.id)
    st.set_frame(10)
    st.set_tool(ToolType.FOLLOW_PATH)
    bar.rebuild()
    pct_sp = next(sp for sp in bar.findChildren(QDoubleSpinBox) if sp.suffix() == "%")
    pct_sp.setValue(45.0)
    tr = st.doc.layers[1].tracks["path_progress"]
    frames = [kf.frame for kf in tr.keyframes]
    assert 0 in frames and 10 in frames
    st.undo_stack.undo()
    assert st.doc.layers[1].tracks["path_progress"].keyframes == []

    bar.rebuild()
    rot_chk = next(c for c in bar.findChildren(QCheckBox) if "Rotate" in c.text())
    rot_chk.setChecked(False)
    assert st.doc.layers[1].follow_path_rotate is False
    st.undo_stack.undo()
    assert st.doc.layers[1].follow_path_rotate is True

    bar.rebuild()
    clr_btn = next(b for b in bar.findChildren(QPushButton) if b.text() == "Clear")
    clr_btn.click()
    assert st.doc.layers[1].follow_path_layer_id is None
    st.undo_stack.undo()
    assert st.doc.layers[1].follow_path_layer_id == "path_1"

    # Crop Image: Reset Crop undo
    st.select_layer(img.id)
    st.set_tool(ToolType.CROP_IMAGE)
    bar.rebuild()
    rst_btn = next(b for b in bar.findChildren(QPushButton) if b.text() == "Reset Crop")
    rst_btn.click()
    assert st.doc.layers[0].crop_rect is None
    st.undo_stack.undo()
    assert st.doc.layers[0].crop_rect == (0.1, 0.1, 0.9, 0.9)

    # Image Mask: Clear Mask undo
    st.set_tool(ToolType.IMAGE_MASK)
    bar.rebuild()
    clr_mask_btn = next(b for b in bar.findChildren(QPushButton) if b.text() == "Clear Mask")
    clr_mask_btn.click()
    assert st.doc.layers[0].mask_strokes == []
    st.undo_stack.undo()
    assert len(st.doc.layers[0].mask_strokes) == 1

    bar.deleteLater()
    vp.deleteLater()



def test_rig_builders_force_and_wind_field_undo_with_enclosing_bone() -> None:
    from PySide6.QtWidgets import QApplication, QComboBox, QPushButton
    from src.core.model.layers import BoneLayer, VectorLayer, WindLayer
    from src.core.model.types import ToolType
    from src.state.studio_state import StudioState
    from src.ui.tool_options_bar import ToolOptionsBar
    from src.ui.viewport import ViewportWidget

    QApplication.instance() or QApplication([])
    st = StudioState()
    vp = ViewportWidget(st)
    bl = BoneLayer(name="HeroRig")
    child_v = VectorLayer(name="Hair")
    bl.children = [child_v]
    bl.force_enabled = False
    wind = WindLayer(name="Breeze")
    st.doc.layers = [bl, wind]
    st.select_layer(child_v.id)

    bar = ToolOptionsBar(st, vp)
    st.set_tool(ToolType.FORCE)
    bar.rebuild()
    on_btn = next(b for b in bar.findChildren(QPushButton) if b.text().startswith("Force:"))
    on_btn.setChecked(True)
    assert st.doc.layers[0].force_enabled is True
    st.undo_stack.undo()
    assert st.doc.layers[0].force_enabled is False

    # Turn on + set wind_strength then reset in 1 undo step
    st.doc.layers[0].force_enabled = True
    st.doc.layers[0].tracks["wind_strength"].default_value = 35.0
    bar.rebuild()
    off_btn = next(b for b in bar.findChildren(QPushButton) if b.text() == "Off (0)")
    off_btn.click()
    assert st.doc.layers[0].force_enabled is False
    assert float(st.doc.layers[0].tracks["wind_strength"].default_value) == 0.0
    st.undo_stack.undo()
    assert st.doc.layers[0].force_enabled is True
    assert float(st.doc.layers[0].tracks["wind_strength"].default_value) == 35.0

    # Wind Field pattern undo
    st.select_layer(wind.id)
    st.set_tool(ToolType.WIND_FIELD)
    bar.rebuild()
    pat_cb = next(cb for cb in bar.findChildren(QComboBox) if cb.findData("circular") >= 0)
    pat_cb.setCurrentIndex(pat_cb.findData("circular"))
    assert st.doc.layers[1].wind_pattern == "circular"
    st.undo_stack.undo()
    assert st.doc.layers[1].wind_pattern == "flow"

    bar.deleteLater()
    vp.deleteLater()



def test_viewport_and_layer_panel_teardown_timers_safe() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.model.layers import VectorLayer
    from src.state.studio_state import StudioState
    from src.ui.panels.layers.layer_panel import LayerPanel
    from src.ui.viewport import ViewportWidget

    app = QApplication.instance() or QApplication([])
    st = StudioState()
    v1 = VectorLayer(name="L1")
    v2 = VectorLayer(name="L2")
    st.doc.layers = [v1, v2]
    st.select_layer(v2.id)

    vp = ViewportWidget(st)
    lp = LayerPanel(st)
    lp.refresh()
    vp._schedule_settled_refit()
    lp._sync_selection()
    vp.deleteLater()
    lp.deleteLater()
    for _ in range(4):
        app.processEvents()


def test_toolbar_origin_shear_rotate_xy_and_statusbar_theme_parity() -> None:
    from PySide6.QtWidgets import QApplication, QDoubleSpinBox, QPushButton
    from src.core.model.keyframes import KeyframeTrack
    from src.core.model.layers import VectorLayer
    from src.core.model.types import ToolType
    from src.state.studio_state import StudioState
    from src.ui.main_window import MainWindow
    from src.ui.theme import apply_theme
    from src.ui.tool_options_bar import ToolOptionsBar
    from src.ui.viewport import ViewportWidget

    app = QApplication.instance() or QApplication([])
    st = StudioState()
    vec = VectorLayer(name="Box")
    vec.tracks["shear_x"] = KeyframeTrack("shear_x", 0.5)
    vec.tracks["shear_y"] = KeyframeTrack("shear_y", -0.3)
    vec.tracks["rotate_x"].default_value = 20.0
    vec.tracks["rotate_y"].default_value = 35.0
    st.doc.layers = [vec]
    st.select_layer(vec.id)

    vp = ViewportWidget(st)
    bar = ToolOptionsBar(st, vp)

    st.set_tool(ToolType.SET_ORIGIN)
    bar.rebuild()
    spins = bar.findChildren(QDoubleSpinBox)
    spins[0].setValue(42.0)
    assert abs(st.doc.layers[0].origin_x - 42.0) < 1e-6
    st.undo_stack.undo()
    assert abs(st.doc.layers[0].origin_x - 0.0) < 1e-6
    st.doc.layers[0].origin_x = 12.0
    st.doc.layers[0].origin_y = 24.0
    bar.rebuild()
    rst_orig = next(b for b in bar.findChildren(QPushButton) if b.text() == "Reset")
    rst_orig.click()
    assert abs(st.doc.layers[0].origin_x) < 1e-6 and abs(st.doc.layers[0].origin_y) < 1e-6
    st.undo_stack.undo()
    assert abs(st.doc.layers[0].origin_x - 12.0) < 1e-6 and abs(st.doc.layers[0].origin_y - 24.0) < 1e-6

    st.set_tool(ToolType.SHEAR_LAYER)
    bar.rebuild()
    rst_sh = next(b for b in bar.findChildren(QPushButton) if b.text() == "Reset")
    rst_sh.click()
    assert abs(float(st.doc.layers[0].tracks["shear_x"].default_value)) < 1e-6
    assert abs(float(st.doc.layers[0].tracks["shear_y"].default_value)) < 1e-6
    st.undo_stack.undo()
    assert abs(float(st.doc.layers[0].tracks["shear_x"].default_value) - 0.5) < 1e-6
    assert abs(float(st.doc.layers[0].tracks["shear_y"].default_value) + 0.3) < 1e-6

    st.set_tool(ToolType.ROTATE_LAYER_XY)
    bar.rebuild()
    rst_rxy = next(b for b in bar.findChildren(QPushButton) if b.text() == "Reset")
    rst_rxy.click()
    assert abs(float(st.doc.layers[0].tracks["rotate_x"].default_value)) < 1e-6
    assert abs(float(st.doc.layers[0].tracks["rotate_y"].default_value)) < 1e-6
    st.undo_stack.undo()
    assert abs(float(st.doc.layers[0].tracks["rotate_x"].default_value) - 20.0) < 1e-6
    assert abs(float(st.doc.layers[0].tracks["rotate_y"].default_value) - 35.0) < 1e-6

    bar.deleteLater()
    vp.deleteLater()


    mw = MainWindow()
    try:
        apply_theme(app, "light", persist=False)
        mw.apply_theme_styles()
        assert "#475569" in mw._proc_log_lbl.styleSheet()
        assert "#475569" in mw._ver_lbl.styleSheet()
        apply_theme(app, "dark", persist=False)
        mw.apply_theme_styles()
        assert "#94A3B8" in mw._proc_log_lbl.styleSheet()
        assert "#64748B" in mw._ver_lbl.styleSheet()
    finally:
        apply_theme(app, "dark", persist=False)
        mw.close()
        mw.deleteLater()


def test_layer_panel_compact_count_badge_and_stage_container_null_combo_guards() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.model.layers import VectorLayer
    from src.state.studio_state import StudioState
    from src.ui.panels.layers.layer_panel import LayerPanel
    from src.ui.stage_container import StageContainerWidget

    QApplication.instance() or QApplication([])
    st = StudioState()
    st.doc.layers = [VectorLayer(name="A"), VectorLayer(name="B"), VectorLayer(name="C")]
    lp = LayerPanel(st)
    lp.refresh()
    assert lp._layer_count_lbl.text() == "3"
    assert lp._layer_count_lbl.toolTip() == "3 layers"

    sc = StageContainerWidget(st)
    sc._on_cam_preset_selected(0)
    sc._on_char_view_selected(0)

    lp.deleteLater()
    sc.deleteLater()


def test_main_window_release_layer_and_import_image_undo(tmp_path, monkeypatch) -> None:
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication
    from src.core.model.layers import ImageLayer, VectorLayer
    import src.ui.main_window as mw_mod
    from src.ui.main_window import MainWindow

    QApplication.instance() or QApplication([])
    mw = MainWindow()
    try:
        v = VectorLayer(name="BoundVec", bound_bone_id="b1")
        mw.state.doc.layers.append(v)
        mw.state.select_layer(v.id)
        mw._release_selected_layer()
        assert mw.state.doc.find_layer(v.id).bound_bone_id is None
        mw.state.undo_stack.undo()
        assert mw.state.doc.find_layer(v.id).bound_bone_id == "b1"

        png_path = tmp_path / "dot.png"
        img = QImage(4, 4, QImage.Format.Format_ARGB32)
        img.fill(0xFFFF0000)
        assert img.save(str(png_path))
        before_cnt = len(mw.state.doc.layers)
        monkeypatch.setattr(mw_mod.QFileDialog, "getOpenFileName", lambda *_a, **_kw: (str(png_path), ""))
        mw._import_image()
        assert len(mw.state.doc.layers) == before_cnt + 1
        assert isinstance(mw.state.get_selected_layer(), ImageLayer)
        mw.state.undo_stack.undo()
        assert len(mw.state.doc.layers) == before_cnt
    finally:
        mw.close()
        mw.deleteLater()


def test_precomputed_layer_bone_xform_matches_reference() -> None:
    from src.core.math.vec2 import Vec2
    from src.core.model.bones import Bone
    from src.core.model.layers import VectorLayer
    from src.core.model.types import InterpolationType
    from src.core.rigging.solver import (
        BoneWorldPose,
        deform_layer_local_point_with_bones,
        deform_layer_local_xy_with_bones,
        precompute_layer_bone_xform,
    )

    b1 = Bone(name="Upper", position=Vec2(10.0, 20.0), length=60.0, angle=15.0)
    b2 = Bone(name="Lower", parent_id=b1.id, length=50.0, angle=-20.0)
    rest_poses = {
        b1.id: BoneWorldPose(b1, Vec2(10.0, 20.0), Vec2(68.0, 35.0), 15.0, stretch=1.0, squash_y=1.0),
        b2.id: BoneWorldPose(b2, Vec2(68.0, 35.0), Vec2(117.0, 30.0), -5.0, stretch=1.0, squash_y=1.0),
    }
    curr_poses = {
        b1.id: BoneWorldPose(b1, Vec2(25.0, 5.0), Vec2(80.0, 55.0), 42.0, stretch=1.15, squash_y=0.9),
        b2.id: BoneWorldPose(b2, Vec2(80.0, 55.0), Vec2(100.0, 105.0), 70.0, stretch=0.88, squash_y=1.12),
    }
    weights = {b1.id: 0.65, b2.id: 0.35}

    lyr = VectorLayer(name="Arm", origin_x=15.0, origin_y=-25.0)
    lyr.tracks["x"].default_value = 30.0
    lyr.tracks["y"].default_value = -12.0
    lyr.tracks["rotation"].default_value = 10.0
    lyr.tracks["scale_x"].default_value = 1.2
    lyr.tracks["scale_y"].default_value = 0.85
    lyr.tracks["x"].set_keyframe(0, 30.0, InterpolationType.LINEAR)
    lyr.tracks["y"].set_keyframe(0, -12.0, InterpolationType.LINEAR)
    lyr.tracks["x"].set_keyframe(12, 85.0, InterpolationType.LINEAR)
    lyr.tracks["y"].set_keyframe(12, 44.0, InterpolationType.LINEAR)
    lyr.tracks["rotation"].set_keyframe(12, 37.5, InterpolationType.LINEAR)
    lyr.tracks["scale_x"].set_keyframe(12, 1.4, InterpolationType.LINEAR)
    lyr.tracks["scale_y"].set_keyframe(12, 0.75, InterpolationType.LINEAR)

    xf = precompute_layer_bone_xform(lyr, 12.0)
    for px, py in [(0.0, 0.0), (15.0, -25.0), (72.3, 41.8), (-19.4, 88.1), (135.0, -40.0)]:
        ref = deform_layer_local_point_with_bones(Vec2(px, py), weights, lyr, 12.0, rest_poses, curr_poses)
        fx, fy = deform_layer_local_xy_with_bones(px, py, weights, rest_poses, curr_poses, xf)
        assert abs(fx - ref.x) < 1e-9
        assert abs(fy - ref.y) < 1e-9

    ident_lyr = VectorLayer(name="Ident")
    ident_xf = precompute_layer_bone_xform(ident_lyr, 0.0)
    assert ident_xf == (None, None)
    ref_i = deform_layer_local_point_with_bones(Vec2(33.0, 44.0), weights, ident_lyr, 0.0, rest_poses, curr_poses)
    fx_i, fy_i = deform_layer_local_xy_with_bones(33.0, 44.0, weights, rest_poses, curr_poses, ident_xf)
    assert abs(fx_i - ref_i.x) < 1e-9
    assert abs(fy_i - ref_i.y) < 1e-9


def test_character_editor_and_vector_3d_dialogs_undo() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.model.bones import Bone
    from src.core.model.layers import BoneLayer, Mesh3DLayer, VectorLayer
    from src.state.studio_state import StudioState
    from src.ui.dialogs.character_editor_dialog import CharacterEditorDialog
    from src.ui.dialogs.vector_3d_dialog import Vector3DMaterialsDialog

    QApplication.instance() or QApplication([])
    st = StudioState()
    b0 = Bone(name="Root", length=50.0)
    part = VectorLayer(name="Torso")
    bl = BoneLayer(name="Hero", bones=[b0], children=[part])
    st.doc.layers = [bl]
    st.select_layer(bl.id)

    dlg = CharacterEditorDialog(bl, st)
    dlg._on_bind_changed(part, b0.id)
    assert st.doc.layers[0].children[0].bound_bone_id == b0.id
    st.undo_stack.undo()
    assert st.doc.layers[0].children[0].bound_bone_id is None
    dlg.deleteLater()

    dlg2 = CharacterEditorDialog(st.doc.layers[0], st)
    dlg2._add_bone()
    assert len(st.doc.layers[0].bones) == 2
    st.undo_stack.undo()
    assert len(st.doc.layers[0].bones) == 1
    dlg2.deleteLater()

    mesh = Mesh3DLayer(name="Cube", roughness=0.35)
    st.doc.layers.append(mesh)
    st.select_layer(mesh.id)
    v3d = Vector3DMaterialsDialog(st)
    v3d.sp_roughness.setValue(0.85)
    assert abs(st.doc.layers[-1].roughness - 0.85) < 1e-6
    st.undo_stack.undo()
    assert abs(st.doc.layers[-1].roughness - 0.35) < 1e-6
    v3d.deleteLater()


def test_audio_visualizer_dialog_undo() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.model.bones import Bone
    from src.core.model.layers import AudioVisualizerLayer, BoneLayer
    from src.state.studio_state import StudioState
    from src.ui.dialogs.audio_visualizer_dialog import AudioVisualizerDialog

    QApplication.instance() or QApplication([])
    st = StudioState()
    vis = AudioVisualizerLayer(name="Bars", bar_count=64)
    bl = BoneLayer(name="Dancer", bones=[Bone(name="Hip", length=40.0)])
    st.doc.layers = [vis, bl]
    st.select_layer(vis.id)

    dlg = AudioVisualizerDialog(st, vis)
    dlg._set_attr("bar_count", 48)
    assert st.doc.layers[0].bar_count == 48
    st.undo_stack.undo()
    assert st.doc.layers[0].bar_count == 64
    dlg.deleteLater()

    dlg2 = AudioVisualizerDialog(st, st.doc.layers[0])
    if dlg2._bone_cb.count() > 0:
        dlg2._add_bone_binding()
        assert len(st.doc.layers[0].bone_bindings) == 1
        st.undo_stack.undo()
        assert len(st.doc.layers[0].bone_bindings) == 0
    dlg2.deleteLater()


def test_srt_panel_subtitle_undo_redo() -> None:
    from PySide6.QtWidgets import QApplication
    from src.state.studio_state import StudioState
    from src.ui.panels.audio.srt_panel import SRTPanel

    QApplication.instance() or QApplication([])
    st = StudioState()
    panel = SRTPanel(st)

    panel._add_cue()
    assert len(st.doc.subtitles) == 1
    st.undo_stack.undo()
    assert len(st.doc.subtitles) == 0
    st.undo_stack.redo()
    assert len(st.doc.subtitles) == 1

    orig_sf = st.doc.subtitles[0][0]
    panel._set_cue_frame(0, True, 12)
    assert st.doc.subtitles[0][0] == 12
    st.undo_stack.undo()
    assert st.doc.subtitles[0][0] == orig_sf

    prev_spk = st.doc.subtitle_speakers.get(0)
    panel._set_cue_speaker(0, "char_1")
    assert st.doc.subtitle_speakers[0] == "char_1"
    st.undo_stack.undo()
    assert st.doc.subtitle_speakers.get(0) == prev_spk

    panel.table.setCurrentCell(0, 0)
    panel._delete_cue()
    assert len(st.doc.subtitles) == 0
    st.undo_stack.undo()
    assert len(st.doc.subtitles) == 1
    panel.deleteLater()


def test_rest_pose_cache_invalidates_on_bone_edit_and_overlays_sharp() -> None:
    import pathlib
    from src.core.math.vec2 import Vec2
    from src.core.model.bones import Bone
    from src.core.model.layers import BoneLayer
    from src.core.rigging.solver import solve_bone_layer_poses

    b0 = Bone(name="Root", position=Vec2(10.0, 20.0), length=60.0, angle=0.0)
    b1 = Bone(name="Child", parent_id=b0.id, length=40.0, angle=30.0)
    bl = BoneLayer(name="Rig", bones=[b0, b1])

    p1 = solve_bone_layer_poses(bl, 0.0, use_rest_pose=True)
    p2 = solve_bone_layer_poses(bl, 15.0, use_rest_pose=True)
    assert abs(p1[b1.id].tip.x - p2[b1.id].tip.x) < 1e-9
    assert abs(p1[b1.id].tip.y - p2[b1.id].tip.y) < 1e-9

    bl.bones[0].angle = 45.0
    p3 = solve_bone_layer_poses(bl, 0.0, use_rest_pose=True)
    assert abs(p3[b0.id].world_angle - 45.0) < 1e-9

    for name in ("gizmo_3d_overlay.py", "vector_overlay.py"):
        txt = pathlib.Path(f"src/ui/viewport/overlays/{name}").read_text(encoding="utf-8")
        assert "drawRoundedRect" not in txt


def test_audio_tracks_snapshot_undo_redo() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.model.types import AudioTrack
    from src.state.studio_state import StudioState

    QApplication.instance() or QApplication([])
    st = StudioState()
    before = st.snapshot_audio_tracks()
    st.doc.audio_tracks.append(AudioTrack(id="a1", name="Clip1", file_path="clip1.wav"))
    assert st.push_audio_tracks_undo(before, "Add Clip") is True
    assert len(st.doc.audio_tracks) == 1
    st.undo_stack.undo()
    assert len(st.doc.audio_tracks) == 0
    st.undo_stack.redo()
    assert len(st.doc.audio_tracks) == 1


def test_all_core_dataclass_constructor_calls_valid() -> None:
    import ast
    import dataclasses
    import importlib
    import inspect
    import pathlib

    dc_specs = {}
    for p in sorted(pathlib.Path("src/core/model").glob("*.py")):
        if p.name == "__init__.py":
            continue
        mod = importlib.import_module(f"src.core.model.{p.stem}")
        for name, obj in inspect.getmembers(mod, inspect.isclass):
            if dataclasses.is_dataclass(obj) and obj.__module__ == mod.__name__:
                fields = dataclasses.fields(obj)
                all_kw = {f.name for f in fields if f.init}
                req = [
                    f.name
                    for f in fields
                    if f.init and f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING
                ]
                dc_specs[name] = (req, all_kw)

    issues = []
    for p in sorted(pathlib.Path("src").rglob("*.py")):
        tree = ast.parse(p.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in dc_specs:
                cls_name = node.func.id
                req, all_kw = dc_specs[cls_name]
                if any(isinstance(a, ast.Starred) for a in node.args) or any(k.arg is None for k in node.keywords):
                    continue
                kw_names = {k.arg for k in node.keywords if k.arg is not None}
                bad_kw = kw_names - all_kw
                if bad_kw:
                    issues.append((str(p), node.lineno, cls_name, f"UNKNOWN_KW={sorted(bad_kw)}"))
                n_pos = len(node.args)
                missing_req = [r for i, r in enumerate(req) if i >= n_pos and r not in kw_names]
                if missing_req:
                    issues.append((str(p), node.lineno, cls_name, f"MISSING_REQ={missing_req}"))
    assert issues == []


def test_video_timeline_split_and_delete_cc_audio_actually_undo() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.model.types import AudioTrack
    from src.state.studio_state import StudioState
    from src.ui.panels.timeline.video_timeline_panel import VideoTimelinePanel

    QApplication.instance() or QApplication([])
    st = StudioState()
    st.doc.subtitles = [(0, 40, "Hello")]
    st.doc.subtitle_speakers = {0: "c1"}
    st.doc.audio_tracks = [AudioTrack(id="a1", name="Voice", file_path="v.wav", start_frame=0, waveform_peaks=[0.5] * 40)]

    panel = VideoTimelinePanel(st)
    panel.canvas._selected_clip = ("cc", 0)
    panel.canvas._selected_clips = {("cc", 0)}
    st.set_frame(20)
    assert panel.split_selected_at_playhead() is True
    assert len(st.doc.subtitles) == 2
    st.undo_stack.undo()
    assert len(st.doc.subtitles) == 1
    assert st.doc.subtitles[0] == (0, 40, "Hello")

    panel.canvas._selected_clip = ("audio", 0)
    panel.canvas._selected_clips = {("audio", 0)}
    st.set_frame(20)
    assert panel.split_selected_at_playhead() is True
    assert len(st.doc.audio_tracks) == 2
    st.undo_stack.undo()
    assert len(st.doc.audio_tracks) == 1
    assert len(st.doc.audio_tracks[0].waveform_peaks) == 40

    panel.canvas._selected_clip = ("cc", 0)
    panel.canvas._selected_clips = {("cc", 0)}
    assert panel.delete_selected_clip() is True
    assert len(st.doc.subtitles) == 0
    st.undo_stack.undo()
    assert len(st.doc.subtitles) == 1
    panel.deleteLater()


def test_video_timeline_ripple_cut_and_drag_cc_audio_undo(monkeypatch) -> None:
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication, QInputDialog
    from src.core.model.types import AudioTrack
    from src.state.studio_state import StudioState
    from src.ui.panels.timeline.video_timeline_panel import VideoTimelinePanel

    QApplication.instance() or QApplication([])
    st = StudioState()
    st.doc.subtitles = [(0, 20, "A"), (30, 50, "B")]
    st.doc.audio_tracks = [AudioTrack(id="a1", name="V", file_path="v.wav", start_frame=30, waveform_peaks=[0.4] * 20)]
    panel = VideoTimelinePanel(st)

    answers = iter([(10, True), (25, True)])
    monkeypatch.setattr(QInputDialog, "getInt", lambda *_a, **_kw: next(answers))
    panel._ripple_cut_dialog()
    assert st.doc.subtitles != [(0, 20, "A"), (30, 50, "B")]
    assert st.doc.audio_tracks[0].start_frame != 30
    st.undo_stack.undo()
    assert st.doc.subtitles == [(0, 20, "A"), (30, 50, "B")]
    assert st.doc.audio_tracks[0].start_frame == 30

    panel.canvas._drag_clip = ("cc", 0, 0, "body")
    panel.canvas._drag_sub_before = st.snapshot_subtitles()
    panel.canvas._drag_aud_before = st.snapshot_audio_tracks()
    st.begin_undo_transaction("Move Subtitle Clip")
    st.doc.subtitles[0] = (5, 25, "A")
    ev = QMouseEvent(
        QEvent.Type.MouseButtonRelease,
        QPointF(10.0, 10.0),
        QPointF(10.0, 10.0),
        QPointF(10.0, 10.0),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )
    panel.canvas.mouseReleaseEvent(ev)
    assert st.doc.subtitles[0] == (5, 25, "A")
    st.undo_stack.undo()
    assert st.doc.subtitles[0] == (0, 20, "A")
    panel.deleteLater()


def test_apply_color_theme_background_undoable() -> None:
    from PySide6.QtWidgets import QApplication
    from src.core.presets.design_library import COLOR_THEMES
    from src.state.studio_state import StudioState

    QApplication.instance() or QApplication([])
    st = StudioState()
    orig_bg = st.doc.background_color
    tid = next(k for k, v in COLOR_THEMES.items() if v["bg"] != orig_bg)
    pal = st.apply_color_theme(tid)
    assert pal is not None
    assert st.doc.background_color == pal["bg"]
    st.undo_stack.undo()
    assert st.doc.background_color == orig_bg


def test_bone_constraints_icons_undo_and_release_workflow() -> None:
    import pathlib
    from PySide6.QtWidgets import QApplication, QPushButton
    from src.core.model.bones import Bone
    from src.core.model.layers import BoneLayer
    from src.state.studio_state import StudioState
    from src.ui.dialogs.bone_constraints_dialog import BoneConstraintsDialog

    gi = pathlib.Path(".gitignore").read_text(encoding="utf-8")
    for token in ("projects/", "*.zip", "*.exe", "dist/", "build/"):
        assert token in gi

    wf_path = pathlib.Path(".github/workflows/release.yml")
    assert wf_path.exists()
    wf = wf_path.read_text(encoding="utf-8")
    for token in ("tags:", "'v*'", "2DAnimationStudio.spec", "softprops/action-gh-release@v2", "SHA256SUMS.txt"):
        assert token in wf

    QApplication.instance() or QApplication([])
    st = StudioState()
    b0 = Bone(name="Arm_R", length=50.0, dynamics_enabled=False)
    bl = BoneLayer(name="Hero", bones=[b0])
    st.doc.layers = [bl]
    st.select_layer(bl.id)

    dlg = BoneConstraintsDialog(st, bl, b0)
    btns = {b.text(): b for b in dlg.findChildren(QPushButton)}
    for label in ("Tail", "Ear", "Hair", "Cape", "Off", "Close"):
        assert label in btns
        assert not btns[label].icon().isNull()

    dlg._toggle_dynamics(True)
    assert st.doc.layers[0].bones[0].dynamics_enabled is True
    st.undo_stack.undo()
    assert st.doc.layers[0].bones[0].dynamics_enabled is False
    dlg.deleteLater()


def test_playback_speed_stop_and_dialog_icons_batch1() -> None:
    from PySide6.QtWidgets import QApplication, QPushButton
    from src.core.model.bones import Bone
    from src.core.model.layers import BoneLayer
    from src.engine.playback import PlaybackController
    from src.state.studio_state import StudioState
    from src.ui.dialogs.character_editor_dialog import CharacterEditorDialog
    from src.ui.dialogs.character_wizard_dialog import CharacterWizardDialog
    from src.ui.dialogs.color_fx_dialog import ColorFxDialog
    from src.ui.stage_container import StageContainerWidget

    QApplication.instance() or QApplication([])
    pb = PlaybackController(fps=24, total_frames=100)
    pb.set_speed(2.0)
    assert pb.speed == 2.0
    pb.set_speed(0.01)
    assert pb.speed == 0.1
    pb.set_speed(10.0)
    assert pb.speed == 4.0
    pb.set_frame(30)
    pb.play()
    pb.stop()
    assert not pb.is_playing and pb.current_frame == 0

    st = StudioState()
    sc = StageContainerWidget(st)
    sc.attach_playback(pb)
    idx_15 = sc._speed_combo.findData(1.5)
    assert idx_15 >= 0
    sc._speed_combo.setCurrentIndex(idx_15)
    assert abs(pb.speed - 1.5) < 1e-6
    pb.set_frame(20)
    sc._stop_btn.click()
    assert pb.current_frame == 0
    sc.deleteLater()

    b0 = Bone(name="Root", length=50.0)
    bl = BoneLayer(name="Hero", bones=[b0])
    st.doc.layers = [bl]
    st.select_layer(bl.id)

    cfx = ColorFxDialog(st)
    cfx_btns = {b.text(): b for b in cfx.findChildren(QPushButton)}
    for lbl in ("Load .cube...", "Green", "Blue", "+ New Filter Layer", "Reset All", "Close"):
        assert lbl in cfx_btns and not cfx_btns[lbl].icon().isNull()
    cfx.deleteLater()

    ced = CharacterEditorDialog(bl, st)
    ced_btns = {b.text(): b for b in ced.findChildren(QPushButton)}
    for lbl in ("+ Add Bone", "- Delete Bone", "Auto-Bind All Vector Parts to Bones", "Save Character (.anim)...", "Apply & Close"):
        assert lbl in ced_btns and not ced_btns[lbl].icon().isNull()
    ced.deleteLater()

    cwd = CharacterWizardDialog(st)
    cwd_btns = {b.text(): b for b in cwd.findChildren(QPushButton)}
    for lbl in ("OK", "Cancel", "Randomize"):
        assert lbl in cwd_btns and not cwd_btns[lbl].icon().isNull()
    cwd.deleteLater()


def test_motion_path_anchor_matches_pivot_and_bone_box_center() -> None:
    import math
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QImage, QPainter, QTransform
    from PySide6.QtWidgets import QApplication
    from src.core.interpolation.evaluator import evaluate_layer_transform
    from src.core.model.types import InterpolationType
    from src.state.studio_state import StudioState
    from src.ui.viewport import ViewportWidget

    QApplication.instance() or QApplication([])
    st = StudioState()
    vp = ViewportWidget(st)
    hero = next(l for l in st.doc.layers if l.layer_type.value == "bone")
    st.select_layer(hero.id)

    # 1. Default Hero Rig (origin=(0,0)): motion path anchor must match real TransformBox center
    ob = vp._compute_layer_oriented_box(hero, 0.0)
    assert ob is not None
    box_center = ob[0].center()
    mp_pt = vp._motion_overlay._motion_anchor_stage_pt(hero, 0.0)
    assert math.hypot(mp_pt.x() - box_center.x(), mp_pt.y() - box_center.y()) < 1.0

    # 2. Custom pivot (origin_x/y != 0) + rotation: anchor must match blue pivot square exactly
    hero.origin_x = 12.0
    hero.origin_y = -65.0
    hero.tracks["rotation"].default_value = 22.0
    ltf = evaluate_layer_transform(hero, 0.0)
    pqtf = vp._get_parent_world_qtransform(hero, 0.0)
    piv_w = pqtf.map(QPointF(ltf.x + hero.origin_x, ltf.y + hero.origin_y))
    mp_piv = vp._motion_overlay._motion_anchor_stage_pt(hero, 0.0)
    assert math.hypot(mp_piv.x() - piv_w.x(), mp_piv.y() - piv_w.y()) < 0.5

    # 3. Camera pan + zoom: draw_motion_path hit-test key pts must match camera-transformed anchor
    hero.tracks["x"].set_keyframe(0, 640.0, InterpolationType.LINEAR)
    hero.tracks["x"].set_keyframe(24, 900.0, InterpolationType.LINEAR)
    st.doc.camera_tracks["x"].default_value = 80.0
    st.doc.camera_tracks["y"].default_value = -40.0
    st.doc.camera_tracks["zoom"].default_value = 1.4
    img = QImage(320, 180, QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(img)
    vp._motion_overlay.draw_motion_path(p)
    p.end()

    cx_doc, cy_doc = st.doc.width / 2.0, st.doc.height / 2.0
    cam_qtf = QTransform()
    cam_qtf.translate(cx_doc, cy_doc)
    cam_qtf.scale(1.4, 1.4)
    cam_qtf.translate(-cx_doc - 80.0, -cy_doc + 40.0)
    expected_f0 = cam_qtf.map(mp_piv)
    f0_hit = next(pt for kind, f, pt in vp._motion_key_pts if kind == "layer" and f == 0)
    assert math.hypot(f0_hit.x() - expected_f0.x(), f0_hit.y() - expected_f0.y()) < 0.5
    vp.deleteLater()


def test_auto_orient_does_not_distort_motion_path_and_custom_head_preset() -> None:
    import math
    from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QDoubleSpinBox
    from src.core.model.types import InterpolationType, ToolType
    from src.state.studio_state import StudioState
    from src.ui.tool_options_bar import ToolOptionsBar
    from src.ui.viewport import ViewportWidget

    QApplication.instance() or QApplication([])
    st = StudioState()
    hero = next(l for l in st.doc.layers if l.layer_type.value == "bone")
    hero.origin_x = 0.0
    hero.origin_y = 0.0
    hero.tracks["x"].set_keyframe(0, 640.0, InterpolationType.SMOOTH)
    hero.tracks["y"].set_keyframe(0, 420.0, InterpolationType.SMOOTH)
    hero.tracks["x"].set_keyframe(66, 1040.0, InterpolationType.SMOOTH)
    hero.tracks["y"].set_keyframe(66, 420.0, InterpolationType.SMOOTH)
    hero.motion_handles = {0: (140.0, -240.0, -140.0, -240.0)}
    st.select_layer(hero.id)

    vp = ViewportWidget(st)
    mo = vp._motion_overlay
    base_lc = vp._layer_local_center_offset(hero, 0.0)
    frames = (0.0, 16.0, 33.0, 50.0, 66.0)
    pts_off = [mo._motion_anchor_stage_pt(hero, f, base_local_c=base_lc) for f in frames]

    hero.orient_to_motion_path = True
    hero.orient_angle_offset = 0.0
    pts_on_0 = [mo._motion_anchor_stage_pt(hero, f, base_local_c=base_lc) for f in frames]

    hero.orient_angle_offset = -102.0
    pts_on_102 = [mo._motion_anchor_stage_pt(hero, f, base_local_c=base_lc) for f in frames]

    for a, b, c in zip(pts_off, pts_on_0, pts_on_102):
        assert math.hypot(a.x() - b.x(), a.y() - b.y()) < 1e-6
        assert math.hypot(a.x() - c.x(), a.y() - c.y()) < 1e-6

    # Toolbar Head combo shows "Custom" for -102°, and Auto-Orient toggle is undoable + centers pivot
    hero.orient_to_motion_path = False
    st.set_tool(ToolType.MOTION_ADD_POINT)
    bar = ToolOptionsBar(st, vp)
    bar.rebuild()
    dir_cb = next(cb for cb in bar.findChildren(QComboBox) if cb.findText("Custom") >= 0)
    assert dir_cb.currentText() == "Custom"

    orient_chk = next(c for c in bar.findChildren(QCheckBox) if "Auto-Orient" in c.text())
    orient_chk.setChecked(True)
    assert hero.orient_to_motion_path is True
    assert math.hypot(hero.origin_x - base_lc.x(), hero.origin_y - base_lc.y()) < 1e-3

    # Changing spinbox to 90° syncs Head combo to ↑ Up (+90°)
    off_sp = next(sp for sp in bar.findChildren(QDoubleSpinBox) if sp.suffix() == "°")
    off_sp.setValue(90.0)
    assert "Up" in dir_cb.currentText()

    bar.deleteLater()
    vp.deleteLater()



def test_auto_orient_head_offset_is_keyframeable(tmp_path) -> None:
    import math
    from PySide6.QtWidgets import QApplication, QComboBox, QDoubleSpinBox
    from src.core.interpolation.evaluator import evaluate_layer_transform, evaluate_track
    from src.core.model.types import InterpolationType, ToolType
    from src.core.serialization.project_io import load_project, save_project
    from src.state.studio_state import StudioState
    from src.ui.tool_options_bar import ToolOptionsBar
    from src.ui.viewport import ViewportWidget

    QApplication.instance() or QApplication([])
    st = StudioState()
    hero = next(l for l in st.doc.layers if l.layer_type.value == "bone")
    hero.tracks["x"].set_keyframe(0, 500.0, InterpolationType.SMOOTH)
    hero.tracks["y"].set_keyframe(0, 400.0, InterpolationType.SMOOTH)
    hero.tracks["x"].set_keyframe(56, 900.0, InterpolationType.SMOOTH)
    hero.tracks["y"].set_keyframe(56, 400.0, InterpolationType.SMOOTH)
    hero.motion_handles = {0: (120.0, -220.0, -120.0, -220.0)}
    hero.orient_to_motion_path = True
    hero.orient_angle_offset = 0.0
    st.select_layer(hero.id)
    st.set_frame(0)
    st.set_tool(ToolType.MOTION_PATH)

    vp = ViewportWidget(st)
    bar = ToolOptionsBar(st, vp)
    bar.rebuild()

    def _find_controls():
        off_sp = next(sp for sp in bar.findChildren(QDoubleSpinBox) if sp.suffix() == "°")
        dir_cb = next(cb for cb in bar.findChildren(QComboBox) if cb.findText("Custom") >= 0)
        return off_sp, dir_cb

    off_sp, dir_cb = _find_controls()
    off_sp.setValue(36.0)
    assert math.isclose(hero.orient_angle_offset, 36.0, abs_tol=1e-4)
    assert dir_cb.currentText() == "Custom"

    tf0_before = evaluate_layer_transform(hero, 0.0)
    tf13_before = evaluate_layer_transform(hero, 13.0)

    # Rotate Head offset at F13 to 84° -> must NOT overwrite F0 (36°)
    st.set_frame(13)
    off_sp, dir_cb = _find_controls()
    off_sp.setValue(84.0)

    tr_off = hero.tracks["orient_angle_offset"]
    assert math.isclose(evaluate_track(tr_off, 0.0), 36.0, abs_tol=1e-4)
    assert math.isclose(evaluate_track(tr_off, 13.0), 84.0, abs_tol=1e-4)
    assert 36.0 < evaluate_track(tr_off, 6.0) < 84.0

    # Evaluated layer rotation at F0 must stay identical to before F13 edit,
    # while F13 shifts by +48° (84 - 36).
    tf0_after = evaluate_layer_transform(hero, 0.0)
    tf13_after = evaluate_layer_transform(hero, 13.0)
    assert math.isclose(tf0_after.rotation, tf0_before.rotation, abs_tol=1e-4)
    assert math.isclose(tf13_after.rotation - tf13_before.rotation, 48.0, abs_tol=1e-4)

    # Returning to F0 updates spinbox back to 36°, and scrubbing to F13 -> F20 -> F13 syncs live
    st.set_frame(0)
    off_sp, _ = _find_controls()
    assert math.isclose(off_sp.value(), 36.0, abs_tol=0.05)

    st.set_frame(13)
    off_sp, _ = _find_controls()
    assert math.isclose(off_sp.value(), 84.0, abs_tol=0.05)

    st.set_frame(6)
    off_sp, _ = _find_controls()
    assert 36.0 < off_sp.value() < 84.0

    # Save / reload round-trips orient_angle_offset keyframes
    proj_file = tmp_path / "orient_kf_test.anim"
    save_project(st.doc, proj_file)
    loaded = load_project(proj_file)
    l_hero = next(l for l in loaded.layers if l.id == hero.id)
    l_tr = l_hero.tracks["orient_angle_offset"]
    assert math.isclose(evaluate_track(l_tr, 0.0), 36.0, abs_tol=1e-4)
    assert math.isclose(evaluate_track(l_tr, 13.0), 84.0, abs_tol=1e-4)

    # Undo rolls back the F13 edit cleanly
    st.set_frame(13)
    assert st.undo_stack.canUndo()
    st.undo_stack.undo()
    hero_after_undo = next(l for l in st.doc.layers if l.id == hero.id)
    tr_u = hero_after_undo.tracks.get("orient_angle_offset")
    u_val_13 = evaluate_track(tr_u, 13.0) if (tr_u is not None and tr_u.keyframes) else hero_after_undo.orient_angle_offset
    assert math.isclose(u_val_13, 36.0, abs_tol=1e-4)

    bar.deleteLater()
    vp.deleteLater()

def test_artistic_fx_styles_noise_roundtrip_and_dialog(tmp_path) -> None:
    import numpy as np
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtWidgets import QApplication
    from src.core.serialization.project_io import load_project, save_project
    from src.engine.rendering.artistic_fx import ART_STYLE_CATALOG, apply_art_style_qimage, apply_comp_noise_qimage
    from src.engine.rendering.layer_fx import has_layer_style_fx
    from src.state.studio_state import StudioState
    from src.ui.dialogs.layer_settings.dialog import LayerSettingsDialog
    from src.ui.theme import apply_theme

    app = QApplication.instance() or QApplication([])
    apply_theme(app, "dark", persist=False)

    # 1. Build a crisp colored circle with transparent margin to test every style
    src = QImage(96, 96, QImage.Format.Format_ARGB32_Premultiplied)
    src.fill(Qt.GlobalColor.transparent)
    p = QPainter(src)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(QColor("#1E293B"))
    p.setBrush(QColor("#FDBA74"))
    p.drawEllipse(16, 16, 64, 64)
    p.setBrush(QColor("#38BDF8"))
    p.drawEllipse(34, 42, 28, 24)
    p.end()

    def _to_arr(im: QImage) -> np.ndarray:
        pre = im.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        st_b = pre.bytesPerLine() // 4
        return np.frombuffer(pre.constBits(), dtype=np.uint8, count=pre.height() * st_b * 4).reshape((pre.height(), st_b, 4))[:, :pre.width(), :].copy()

    orig_arr = _to_arr(src)
    orig_alpha = orig_arr[:, :, 3]

    # Every non-none style must alter opaque pixels; all except pixelate preserve exact alpha silhouette
    for sid, _en, _km, def_s, def_sc in ART_STYLE_CATALOG:
        out = apply_art_style_qimage(src, sid, strength=def_s, scale=def_sc, seed=42)
        assert not out.isNull()
        assert out.size() == src.size()
        out_arr = _to_arr(out)
        if sid == "pixelate":
            assert int((out_arr[:, :, 3] > 0).sum()) > 100
        else:
            assert np.array_equal(out_arr[:, :, 3], orig_alpha), f"Alpha changed for style={sid}"
        if sid != "none":
            diff = np.abs(out_arr[:, :, :3].astype(np.int16) - orig_arr[:, :, :3].astype(np.int16))
            assert float(diff[orig_alpha > 0].mean()) > 0.5, f"Style {sid} produced no visible change"

    # Both mono & color noise preserve alpha and differ across seeds
    n_mono_a = _to_arr(apply_comp_noise_qimage(src, 28, seed=1, color_noise=False))
    n_mono_b = _to_arr(apply_comp_noise_qimage(src, 28, seed=2, color_noise=False))
    n_col = _to_arr(apply_comp_noise_qimage(src, 28, seed=1, color_noise=True))
    assert np.array_equal(n_mono_a[:, :, 3], orig_alpha)
    assert np.array_equal(n_col[:, :, 3], orig_alpha)
    assert not np.array_equal(n_mono_a, n_mono_b)
    assert not np.array_equal(n_mono_a, n_col)

    # 2. LayerSettingsDialog preset keeps existing outline/shadow (stackable!) and commits
    st = StudioState()
    hero = next(l for l in st.doc.layers if l.layer_type.value == "bone")
    hero.outline_enabled = True
    dlg = LayerSettingsDialog(st, hero, initial_tab="effects")
    dlg._apply_preset("art_rough_paper")
    assert dlg._effects_tab.out_on.isChecked() is True
    assert dlg._effects_tab.art_style_cb.currentData() == "rough_paper"
    assert dlg._effects_tab.noise_sp.value() >= 10
    dlg._effects_tab.noise_col_chk.setChecked(True)
    dlg._effects_tab.art_anim_chk.setChecked(True)
    dlg._effects_tab.art_int_sp.setValue(3)
    dlg._commit_and_accept()

    assert has_layer_style_fx(hero) is True
    assert hero.art_style == "rough_paper"
    assert hero.art_noise_color is True
    assert hero.art_style_animate is True
    assert hero.art_style_interval == 3
    assert hero.comp_noise >= 10

    # 3. .anim save/load roundtrip preserves all artistic FX fields
    proj_file = tmp_path / "art_fx_test.anim"
    save_project(st.doc, proj_file)
    loaded = load_project(proj_file)
    l_hero = next(l for l in loaded.layers if l.id == hero.id)
    assert l_hero.art_style == "rough_paper"
    assert l_hero.art_noise_color is True
    assert l_hero.art_style_animate is True
    assert l_hero.art_style_interval == 3
    assert l_hero.comp_noise >= 10
    dlg.deleteLater()


def test_loop1_icons_and_swatches_palette_path_fix() -> None:
    from PySide6.QtWidgets import QApplication, QPushButton
    from src.state.studio_state import StudioState
    from src.ui.dialogs.script_editor_dialog import ScriptEditorDialog
    from src.ui.dialogs.switch_selection_dialog import SwitchSelectionDialog
    from src.ui.dialogs.video_360_tracker_dialog import Video360TrackerDialog
    from src.ui.panels.assets.design_presets_panel import DesignPresetsPanel
    from src.ui.panels.style.gradient_panel import GradientPanel
    from src.ui.panels.style.swatches_panel import SwatchesPanel, _PALETTE_CACHE

    QApplication.instance() or QApplication([])
    st = StudioState()

    sw = SwatchesPanel(st)
    # Must discover the real Moho swatch PNGs under assets/Resources/Support/**/Swatches
    assert sw._palette_cb.count() >= 10, f"Expected real swatch PNG palettes, got {sw._palette_cb.count()}"
    sw._palette_cb.setCurrentIndex(1)
    p1 = str(sw._palette_cb.currentData() or "")
    assert p1 in _PALETTE_CACHE and len(_PALETTE_CACHE[p1]) >= 1
    st.active_fill_color = "#12AB34"
    sw._pin_active_color()
    assert sw._recent[0] == "#12AB34"

    widgets = [
        sw,
        GradientPanel(st),
        DesignPresetsPanel(st),
        ScriptEditorDialog(st),
        SwitchSelectionDialog(st),
        Video360TrackerDialog(st),
    ]
    for w in widgets:
        icon_btns = [b for b in w.findChildren(QPushButton) if not b.icon().isNull()]
        assert len(icon_btns) >= 2, f"{type(w).__name__} missing studio icons"
        w.close()
        w.deleteLater()


def test_loop2_asset_paths_icons_and_command_palette_art_styles() -> None:
    from pathlib import Path
    from PySide6.QtWidgets import QApplication, QPushButton
    from src.state.studio_state import StudioState
    from src.ui.dialogs.blend_morphs_dialog import BlendMorphsDialog
    from src.ui.dialogs.command_palette import build_studio_commands
    from src.ui.dialogs.shortcut_editor_dialog import ShortcutEditorDialog
    from src.ui.dialogs.tts_dialog import TTSDialog
    from src.ui.panels.assets.library_panel import LibraryPanel
    from src.ui.panels.style.style_panel import MohoStylePanel

    QApplication.instance() or QApplication([])
    st = StudioState()

    # Fixed parents[4] asset paths: MohoStylePanel swatches + LibraryPanel Moho library + Khmer_Moho_Modular_HD
    sp = MohoStylePanel(st)
    assert sp._swatch_cb.count() >= 10, f"StylePanel swatches missing: {sp._swatch_cb.count()}"
    lp = LibraryPanel(st)
    assert lp._cat_combo.findData("moho_res_lib") >= 0, "LibraryPanel missing Moho Resources Library"
    assert (Path("src/ui/panels/assets/library_panel.py").resolve().parents[4] / "assets" / "characters" / "Khmer_Moho_Modular_HD").is_dir()

    # Command palette exposes all 13 Artistic Surface Styles + Clear and applies with undo
    class _FakeMain:
        state = st
    cmds = build_studio_commands(_FakeMain())
    fx_cmds = [c for c in cmds if c.category == "FX Style"]
    assert len(fx_cmds) == 14
    hero = next(l for l in st.doc.layers if l.layer_type.value == "bone")
    st.select_layer(hero.id)
    paper_cmd = next(c for c in fx_cmds if "Rough Paper" in c.label)
    paper_cmd.callback()
    assert hero.art_style == "rough_paper"
    assert hero.comp_noise >= 10
    assert st.undo_stack.canUndo()
    st.undo_stack.undo()
    hero_after_undo = next(l for l in st.doc.layers if l.id == hero.id)
    assert hero_after_undo.art_style == "none"

    # Remaining dialogs all have studio icons
    class _DummyWin(sp.__class__):
        pass
    for dlg in (BlendMorphsDialog(st), TTSDialog(st), ShortcutEditorDialog(sp)):
        icon_btns = [b for b in dlg.findChildren(QPushButton) if not b.icon().isNull()]
        assert len(icon_btns) >= 2, f"{type(dlg).__name__} missing studio icons"
        dlg.close()
        dlg.deleteLater()

    sp.deleteLater()
    lp.deleteLater()


def test_loop3_quick_settings_art_style_and_tabs_icons() -> None:
    from PySide6.QtWidgets import QApplication, QPushButton
    from src.core.model.layers import ImageLayer, ParticleLayer
    from src.state.studio_state import StudioState
    from src.ui.dialogs.layer_settings.image_tab import ImageTab
    from src.ui.dialogs.layer_settings.particles_tab import ParticlesTab
    from src.ui.dialogs.layer_settings.quick_settings import QuickSettingsDialog

    QApplication.instance() or QApplication([])
    st = StudioState()
    hero = next(l for l in st.doc.layers if l.layer_type.value == "bone")

    qs = QuickSettingsDialog(st, hero)
    assert qs.art_style_cb.count() == 14
    idx_w = qs.art_style_cb.findData("watercolor")
    qs.art_style_cb.setCurrentIndex(idx_w)
    assert hero.art_style == "watercolor"
    assert not qs.apply_btn.icon().isNull()

    img_tab = ImageTab(st, ImageLayer(name="img"))
    assert len([b for b in img_tab.findChildren(QPushButton) if not b.icon().isNull()]) >= 2
    pt_tab = ParticlesTab(ParticleLayer(name="pt"))
    assert not pt_tab.pt_margin_trim_btn.icon().isNull()

    for w in (qs, img_tab, pt_tab):
        w.close()
        w.deleteLater()


def test_video_text_styles_18_and_pop_motions_12_and_vector_art_fx(tmp_path) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QApplication
    from src.core.model.layers import TextLayer
    from src.core.presets.cinematic_trees_vector import build_all_vector_tree_entries
    from src.core.presets.text_styles import (
        TEXT_POP_MOTIONS,
        VIDEO_TEXT_STYLES,
        apply_text_style_preset,
    )
    from src.core.serialization.project_io import load_project, save_project
    from src.engine.rendering.artistic_fx_vector import VECTOR_NATIVE_ART_STYLES, draw_vector_art_style_overlay
    from src.engine.rendering.text_renderer import render_text_layer
    from src.state.studio_state import StudioState
    from src.ui.dialogs.text_styles_dialog import TextStylesDialog

    QApplication.instance() or QApplication([])
    assert len(VIDEO_TEXT_STYLES) == 18
    assert len(TEXT_POP_MOTIONS) == 12
    assert len(VECTOR_NATIVE_ART_STYLES) == 12

    img = QImage(360, 140, QImage.Format.Format_ARGB32_Premultiplied)
    for sid, _en, _km, _badge, _props in VIDEO_TEXT_STYLES:
        tl = TextLayer(name=sid, text="POP IN TITLE!", font_family="Segoe UI", font_size=28.0, align="center")
        assert apply_text_style_preset(tl, sid) is True
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.translate(180, 35)
        render_text_layer(p, tl, 24.0)
        p.end()
        assert not img.isNull()

    for mid, _en, _km, _badge in TEXT_POP_MOTIONS:
        tl = TextLayer(name=mid, text="POP IN TITLE!", font_family="Segoe UI", font_size=28.0, align="center", motion_mode=mid)
        apply_text_style_preset(tl, "extruded_3d")
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.translate(180, 35)
        render_text_layer(p, tl, 6.0)
        p.end()

    # Round-trip new TextLayer style fields through .anim save/load
    st = StudioState()
    styled = TextLayer(name="Hero Title", text="POP IN TITLE!", align="center")
    apply_text_style_preset(styled, "comic_pop")
    styled.motion_mode = "elastic_stretch"
    st.doc.layers.append(styled)
    proj = tmp_path / "text_styles_test.anim"
    save_project(st.doc, proj)
    loaded = load_project(proj)
    lt = next(l for l in loaded.layers if l.id == styled.id)
    assert isinstance(lt, TextLayer)
    assert lt.text_style_preset == "comic_pop"
    assert lt.box_style == "comic"
    assert lt.motion_mode == "elastic_stretch"

    # Dialog builds cleanly as ONE unified 4-tab studio panel (18 styles + 16 in + 8 out + 8 loop)
    dlg = TextStylesDialog(st, styled)
    assert len(dlg._style_cards) == 18
    assert len(dlg._motion_cards) == 16
    assert len(dlg._motion100_cards) == 100
    assert len(dlg._layer_cards) == 16
    dlg._set_cat_100("camera")
    assert sum(1 for c in dlg._motion100_cards.values() if not c.isHidden()) == 10
    dlg._set_cat_100("all")
    dlg._search_100.setText("Elastic")
    assert sum(1 for c in dlg._motion100_cards.values() if not c.isHidden()) >= 1
    dlg._select_style("neon_glow")
    assert styled.text_style_preset == "neon_glow"
    assert styled.text_glow_radius > 10.0
    dlg._select_motion("flip_3d_x")
    assert styled.motion_mode == "flip_3d_x"
    dlg.close()
    dlg.deleteLater()

    # ALL 100 Studio Motion Presets execute cleanly without error!
    from src.core.presets.motion_catalog_100 import MOTION_PRESETS_100
    from src.ui.components.motion_applier_100 import apply_motion_preset_100
    assert len(MOTION_PRESETS_100) == 100
    assert [p.number for p in MOTION_PRESETS_100] == list(range(1, 101))
    from src.core.model.layers import GroupLayer as _GL, VectorLayer as _VL
    from src.core.model.shapes import make_rectangle_path as _mrp
    test_grp = _GL(name="All100 Test Group")
    test_grp.children.append(_VL(name="Box", paths=[_mrp(300, 200, 120, 120)]))
    st.doc.layers.append(test_grp)
    for mp in MOTION_PRESETS_100:
        st.select_layer(test_grp.id)
        st.set_frame(4)
        ok, msg = apply_motion_preset_100(st, mp.id, 0.6)
        assert ok is True, f"Preset #{mp.number} {mp.id} failed: {msg}"

    # Elastic Stretch ("កៅស៊ូយឺត") & Loop Jelly work on ANY GroupLayer / BoneLayer character rig!
    from src.core.model.layers import GroupLayer, VectorLayer
    from src.core.model.shapes import make_rectangle_path
    from src.ui.components.layer_motion_dialog import apply_layer_motion_preset
    grp = GroupLayer(name="My Character Group")
    vl = VectorLayer(name="Body", paths=[make_rectangle_path(400, 200, 120, 220)])
    grp.children.append(vl)
    st.doc.layers.append(grp)
    st.select_layer(grp.id)
    st.set_frame(10)
    assert apply_layer_motion_preset(st, "elastic_stretch", 0.8) is True
    assert abs(grp.origin_x - 460.0) < 2.0 and abs(grp.origin_y - 310.0) < 2.0
    assert len(grp.tracks["scale_x"].keyframes) >= 5
    assert len(grp.tracks["scale_y"].keyframes) >= 5
    # Verify squash-and-stretch actually produces different scale_x / scale_y values
    sxs = [kf.value for kf in grp.tracks["scale_x"].keyframes]
    assert max(sxs) > 1.2 and min(sxs) < 0.8
    assert apply_layer_motion_preset(st, "loop_jelly", 0.8) is True
    assert any(kf.interpolation.value == "cycle" for kf in grp.tracks["scale_x"].keyframes)

    # Pure-vector artistic FX handles all 12 vector-native styles directly
    from PySide6.QtGui import QPainterPath
    clip = QPainterPath()
    clip.addEllipse(20, 20, 120, 100)
    for vs in VECTOR_NATIVE_ART_STYLES:
        p = QPainter(img)
        assert draw_vector_art_style_overlay(p, clip, vs, strength=0.75, scale=1.0, seed=7) is True
        p.end()

    # Regression: TextLayer with Style FX (drop_shadow / glow / art_style) MUST render via
    # render_document_frame without AttributeError: 'TextLayer' object has no attribute 'color'
    from src.engine.renderer import render_document_frame
    from src.ui.toolbar import ToolbarPanel
    styled.drop_shadow = True
    styled.art_style = "canvas"
    out_doc = QImage(320, 180, QImage.Format.Format_ARGB32_Premultiplied)
    out_doc.fill(Qt.GlobalColor.transparent)
    pd = QPainter(out_doc)
    render_document_frame(pd, st.doc, 8.0, show_bones=False)
    pd.end()

    tb = ToolbarPanel(st)
    sec_titles = [lbl.text() for lbl, _ws in tb._sections]
    assert any("Text" in t for t in sec_titles), f"Expected Text & Motion section, got {sec_titles}"
    action_keys = [k for _b, k in tb._action_buttons]
    assert "text_styles_18" in action_keys
    assert "text_motions_12" in action_keys
    assert "object_motion_presets" in action_keys
    tb.deleteLater()


def test_actions_animation_preview_studio_and_library_live_assets() -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from src.core.presets.asset_motion_specs import classify_asset_motion
    from src.core.presets.demo_actions import (
        DEMO_ACTION_SPECS,
        EASING_MODES,
        evaluate_demo_pose,
    )
    from src.state.studio_state import StudioState
    from src.ui.panels.assets.asset_preview_modal import AssetPreviewModal
    from src.ui.panels.assets.library_panel import LibraryPanel
    from src.ui.panels.rigging.actions_panel import ActionsPanel
    from src.ui.theme import apply_theme

    app = QApplication.instance() or QApplication([])
    apply_theme(app, "dark", persist=False)

    # 1) Pure-core demo pose evaluator handles all 12 actions across frames & easings
    assert len(DEMO_ACTION_SPECS) == 12
    for spec in DEMO_ACTION_SPECS:
        for easing in EASING_MODES:
            for fr in (0, 15, 30, 45, 60):
                pose = evaluate_demo_pose(spec.id, fr, easing=easing, stiffness=0.85, weight=0.6)
                assert pose.action_id == spec.id
                assert len(pose.head) == 2 and len(pose.hip) == 2

    # 2) Actions & Animation Preview UI interaction
    st = StudioState()
    ap = ActionsPanel(st)
    assert "Demo Anim" in ap._moho_cat_btns
    ap._set_moho_cat_tab("Demo Anim")
    assert ap._moho_actions_list.count() >= 13  # Mainline + 12 demo actions

    # Click "Run" row and verify title, state, and scrubber reset/play
    run_item = None
    for i in range(ap._moho_actions_list.count()):
        it = ap._moho_actions_list.item(i)
        if it.data(Qt.ItemDataRole.UserRole) == ("Demo Anim", "run"):
            run_item = it
            break
    assert run_item is not None
    ap._on_moho_action_clicked(run_item)
    snap = ap._preview_pane.get_state_snapshot()
    assert snap["action_id"] == "run"
    assert "Run" in snap["title"]
    assert snap["playing"] is True
    assert snap["frame"] == 0

    # Toggles & parameters dynamically update preview
    ap._preview_pane._bones_btn.setChecked(False)
    ap._preview_pane._onion_btn.setChecked(True)
    ap._preview_pane._grid_btn.setChecked(False)
    ap._preview_pane._settings_btn.setChecked(False)
    ap._preview_pane._params_panel._speed_slider.setValue(25)  # 2.5x
    ap._preview_pane._params_panel._easing_combo.setCurrentText("Bounce")
    ap._preview_pane.set_frame(30)
    snap2 = ap._preview_pane.get_state_snapshot()
    assert snap2["show_bones"] is False
    assert snap2["onion_skin"] is True
    assert snap2["show_grid"] is False
    assert snap2["params_visible"] is False
    assert abs(snap2["speed"] - 2.5) < 1e-6
    assert snap2["frame"] == 30
    ap._preview_pane.pause_playback()
    ap.deleteLater()

    # 3) Library — Live Animated Assets UI & Inspector Modal
    lp = LibraryPanel(st)
    assert set(lp._tab_btns.keys()) == {"all_assets", "trees", "3d_scenes", "animated"}
    assert [lp._speed_combo.itemText(i) for i in range(lp._speed_combo.count())] == ["0.5x", "1x", "2x"]
    assert lp._play_all_btn.text() == "Pause All"
    lp._play_all_btn.setChecked(False)
    lp._toggle_play_all()
    assert lp._play_all_btn.text() == "Play All"

    lp._speed_combo.setCurrentText("2x")
    assert abs(lp._global_speed - 2.0) < 1e-6

    lp._set_category_tab("trees")
    assert len(lp._cards) >= 10
    assert all(c.spec is not None and c.spec.category == "trees" for c in lp._cards)

    lp._set_category_tab("3d_scenes")
    assert len(lp._cards) >= 5
    assert all(c.spec is not None and c.spec.category == "3d_scenes" for c in lp._cards)

    lp._set_category_tab("animated")
    assert len(lp._cards) >= 15
    assert all(c.spec is not None for c in lp._cards)

    lp._compact_btn.setChecked(True)
    lp._tags_btn.setChecked(True)
    lp._on_card_clicked(lp._cards[0].key)
    assert "Selected: 1" in lp._selected_lbl.text()

    # Verify search filters Khmer / English / tags cleanly
    lp._set_category_tab("all_assets")
    lp._search_edit.setText("banyan")
    assert any("banyan" in c.key for c in lp._cards)

    # Motion Inspector Modal: backgrounds, fine speed slider (0.2x - 3.0x), Copy CSS Keyframes
    banyan_spec = classify_asset_motion("cine_tree_banyan", "Ancient Banyan")
    assert banyan_spec is not None and banyan_spec.badge == "LIVE"
    dlg = AssetPreviewModal("cine_tree_banyan", "Ancient Banyan", banyan_spec)
    assert dlg._speed_slider.minimum() == 2 and dlg._speed_slider.maximum() == 30
    dlg._speed_slider.setValue(22)
    assert dlg._speed_lbl.text() == "2.2x"
    for mode in ("Dark", "3D Grid", "Sky Day", "Sunset", "Night"):
        dlg._set_background(mode)
        assert dlg._bg_btns[mode].isChecked()
    dlg._copy_css()
    assert "@keyframes rootSway" in QApplication.clipboard().text()
    dlg.reject()
    dlg.deleteLater()
    lp.deleteLater()

