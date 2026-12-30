"""Tests for Unlimited-SVG / VTracer Image-to-Vector, SVG Importer, Zero-Jump Bind Mesh Points, and 60 FPS Geometry Cache."""

from __future__ import annotations

import time
from pathlib import Path

from PIL import Image, ImageDraw
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication

from src.core.math.vec2 import Vec2
from src.core.model.bones import Bone
from src.core.model.document import Document, create_demo_rig_document
from src.core.model.layers import BoneLayer, ImageLayer, VectorLayer
from src.core.model.types import InterpolationType, ToolType
from src.core.rigging.mesh import eval_mesh_quad_points
from src.core.rigging.solver import solve_bone_layer_poses
from src.core.serialization.svg_importer import parse_svg_to_vector_paths
from src.engine.unlimited_svg import prepare_unlimited_svg_image, vectorize_with_vtracer
from src.state.studio_state import StudioState
from src.ui.dialogs.unlimited_svg_dialog import UnlimitedSvgDialog
from src.ui.viewport.widget import ViewportWidget


def _ensure_qapp():
    return QApplication.instance() or QApplication([])


def test_svg_importer_curves_transforms_and_unlimited_svg_unpad() -> None:
    # 800x400 image padded into 2048x2048 -> scale = 2.56, new_h = 1024, pad_y = 512
    svg = """
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2048 2048">
      <defs>
        <linearGradient id="g1">
          <stop offset="0%" stop-color="#FF5500"/>
          <stop offset="100%" stop-color="#FFCC00"/>
        </linearGradient>
      </defs>
      <rect x="0" y="0" width="2048" height="2048" fill="#7f7f7f"/>
      <g transform="translate(0, 512) scale(2.56)">
        <path id="curve_shape" d="M 100 50 C 150 20, 250 20, 300 50 Q 320 100, 300 150 Z M 160 75 L 240 75 L 240 125 L 160 125 Z" fill="url(#g1)" stroke="#112233" stroke-width="2"/>
        <circle cx="400" cy="200" r="50" fill="coral"/>
      </g>
    </svg>
    """
    paths, (w, h) = parse_svg_to_vector_paths(svg, unpad_unlimited_svg_2048=(800, 400))
    assert (w, h) == (800.0, 400.0)
    # Gray 2048x2048 padding backdrop should be stripped automatically
    assert len(paths) == 2
    compound = paths[0]
    assert compound.closed is True
    assert len(compound.subpaths) == 2
    assert compound.style.gradient_enabled is True
    assert compound.points[0].handle_out is not None
    assert abs(compound.points[0].pos.x - 100.0) < 0.2
    assert abs(compound.points[0].pos.y - 50.0) < 0.2

    circ = paths[1]
    assert len(circ.points) == 4
    assert circ.style.fill_color == "#FF7F50"

    # Truncated streaming SVG from LLM should still parse cleanly
    truncated = '<svg viewBox="0 0 2048 2048"><g><rect x="10" y="20" width="100" height="80" fill="#22AA88"/><path d="M 0 0 L 50'
    t_paths, _ = parse_svg_to_vector_paths(truncated)
    assert len(t_paths) == 1
    assert t_paths[0].style.fill_color == "#22AA88"


def test_unlimited_svg_image_to_vector_layer_and_dialog(tmp_path: Path) -> None:
    _ensure_qapp()
    img_file = tmp_path / "hero_sprite.png"
    im = Image.new("RGBA", (240, 180), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    draw.ellipse((30, 20, 210, 160), fill=(240, 90, 70, 255))
    draw.rectangle((80, 65, 160, 125), fill=(40, 170, 245, 255))
    im.save(img_file)

    padded, orig_wh = prepare_unlimited_svg_image(img_file)
    assert padded.size == (2048, 2048)
    assert orig_wh == (240, 180)

    svg_str, unpad = vectorize_with_vtracer(img_file, preset="character")
    assert unpad is False
    assert "<svg" in svg_str and "<path" in svg_str

    doc = Document(width=1280, height=720)
    rig = BoneLayer(name="Rig")
    rig.tracks["x"].default_value = 500.0
    rig.tracks["y"].default_value = 300.0
    rig.bones.append(Bone(id="b1", name="Main", position=Vec2(0.0, 0.0), angle=0.0, length=120.0))

    img_lyr = ImageLayer(name="HeroImg", image_path=str(img_file), width=240, height=180)
    img_lyr.tracks["x"].default_value = -120.0
    img_lyr.tracks["y"].default_value = -90.0
    img_lyr.tracks["scale_x"].default_value = 0.75
    img_lyr.tracks["scale_y"].default_value = 0.75
    rig.children.append(img_lyr)
    doc.layers.append(rig)

    state = StudioState()
    state.set_document(doc)
    state.select_layer(img_lyr.id)

    vlayer = state.convert_image_layer_to_vector(
        img_lyr.id,
        svg_str,
        image_path_fallback=str(img_file),
        unpad_2048=False,
        hide_source=True,
        auto_bind=True,
    )
    assert isinstance(vlayer, VectorLayer)
    assert len(vlayer.paths) >= 1
    assert img_lyr.visible is False
    assert rig.children.index(vlayer) == rig.children.index(img_lyr) + 1
    assert abs(vlayer.tracks["x"].default_value - (-120.0)) < 1e-5
    assert abs(vlayer.tracks["scale_x"].default_value - 0.75) < 1e-5
    assert any(pt.bone_weights for vp in vlayer.paths for pt in vp.points)

    dlg = UnlimitedSvgDialog(state, image_layer=img_lyr)
    assert dlg._source_layer is img_lyr
    dlg.close()


def test_bind_mesh_points_zero_position_jump_and_frame_gt0_bind_tool(tmp_path: Path) -> None:
    _ensure_qapp()
    img_file = tmp_path / "code_gen.png"
    im = Image.new("RGBA", (600, 600), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle((60, 40, 540, 560), radius=40, fill=(80, 200, 140, 255))
    im.save(img_file)

    doc = create_demo_rig_document()  # Hero Rig has x=640, y=420 and animated head_track at frame 0!
    rig = next(l for l in doc.layers if isinstance(l, BoneLayer))

    # Place ImageLayer at root (outside BoneLayer!) with custom position & 0.5x scale
    img_lyr = ImageLayer(name="Code_Generated_Image", image_path=str(img_file), width=600, height=600)
    img_lyr.tracks["x"].default_value = 490.0
    img_lyr.tracks["y"].default_value = 210.0
    img_lyr.tracks["scale_x"].default_value = 0.5
    img_lyr.tracks["scale_y"].default_value = 0.5
    doc.layers.append(img_lyr)

    state = StudioState()
    state.set_document(doc)
    state.select_layer(img_lyr.id)
    # Simulate stale path selection from another VectorLayer
    state.selected_path_idx = 4

    qtf_before = state._compute_layer_world_qtransform(img_lyr.id, 0.0)
    tl_before = qtf_before.map(QPointF(0.0, 0.0))
    br_before = qtf_before.map(QPointF(600.0, 600.0))

    mesh_lyr = state.convert_puppet_mesh_to_bone_mesh(img_lyr.id, auto_bind=True)
    assert isinstance(mesh_lyr, VectorLayer)
    assert state.selected_path_idx is None
    assert state.active_tool == ToolType.BIND_POINTS
    assert state._find_enclosing_bone_layer(img_lyr.id) is rig
    assert state._find_enclosing_bone_layer(mesh_lyr.id) is rig

    # Verify 0.0px world jump on BOTH ImageLayer and companion Puppet Mesh layer!
    qtf_img_after = state._compute_layer_world_qtransform(img_lyr.id, 0.0)
    qtf_mesh_after = state._compute_layer_world_qtransform(mesh_lyr.id, 0.0)
    for qtf_after in (qtf_img_after, qtf_mesh_after):
        tl_after = qtf_after.map(QPointF(0.0, 0.0))
        br_after = qtf_after.map(QPointF(600.0, 600.0))
        assert abs(tl_after.x() - tl_before.x()) < 1e-3
        assert abs(tl_after.y() - tl_before.y()) < 1e-3
        assert abs(br_after.x() - br_before.x()) < 1e-3
        assert abs(br_after.y() - br_before.y()) < 1e-3

    # Verify BIND_POINTS works on frame > 0 without getting redirected to POSE_BONE
    state.set_frame(18)
    state.set_tool(ToolType.BIND_POINTS)
    assert state.active_tool == ToolType.BIND_POINTS

    # Verify scaled mesh deformation matches bone world space cleanly at frame 18
    rest_p = solve_bone_layer_poses(rig, 0.0, use_rest_pose=True)
    curr_p = solve_bone_layer_poses(rig, 18.0, use_rest_pose=False)
    r_pts, c_pts = eval_mesh_quad_points(mesh_lyr, 18.0, rest_p, curr_p)
    assert len(r_pts) == len(c_pts) > 10
    assert any(r.distance_to(c) > 0.5 for r, c in zip(r_pts, c_pts))


def test_viewport_geometry_pose_cache_fast_60fps(tmp_path: Path) -> None:
    _ensure_qapp()
    img_file = tmp_path / "fast_mesh.png"
    im = Image.new("RGBA", (512, 512), (255, 140, 60, 255))
    im.save(img_file)

    doc = create_demo_rig_document()
    img_lyr = ImageLayer(name="FastImg", image_path=str(img_file), width=512, height=512)
    doc.layers.append(img_lyr)

    state = StudioState()
    state.set_document(doc)
    vp = ViewportWidget(state)
    vp.resize(960, 540)

    mesh_lyr = state.convert_puppet_mesh_to_bone_mesh(img_lyr.id, auto_bind=True)
    assert mesh_lyr is not None
    state.set_frame(18)

    vpath = mesh_lyr.paths[0]
    vp._paint_pass_id = 42
    vp._in_paint_pass = True
    try:
        t0 = time.perf_counter()
        pts = [vp._vector_point_local_pos(mesh_lyr, vpath, i, 18.0) for i in range(len(vpath.points))]
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
    finally:
        vp._in_paint_pass = False

    assert len(pts) == len(vpath.points)
    # Rest + current poses solved once each (2 entries), not 2 * N_points!
    assert len(vp._geom._pose_cache) == 2
    assert elapsed_ms < 50.0


def test_image_and_mesh_never_separate_on_bind_points(tmp_path: Path) -> None:
    import numpy as np
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage, QPainter
    from src.core.model.layers import GroupLayer
    from src.core.rigging.mesh import create_grid_mesh_for_layer
    from src.engine.renderer import render_document_frame

    _ensure_qapp()
    img_file = tmp_path / "red_block.png"
    Image.new("RGBA", (400, 400), (255, 0, 0, 255)).save(img_file)

    def _red_bbox(doc: Document, frame: float) -> tuple[int, int, int, int]:
        qim = QImage(1280, 720, QImage.Format.Format_ARGB32)
        qim.fill(Qt.GlobalColor.transparent)
        p = QPainter(qim)
        render_document_frame(p, doc, float(frame), show_bones=False, draw_stage_bg=False)
        p.end()
        arr = np.frombuffer(qim.bits(), dtype=np.uint8).reshape((720, 1280, 4))
        ys, xs = np.where((arr[:, :, 2] > 200) & (arr[:, :, 1] < 50) & (arr[:, :, 3] > 200))
        assert len(xs) > 0
        return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())

    def _mesh_bbox(vp: ViewportWidget, mesh: VectorLayer, frame: float) -> tuple[int, int, int, int]:
        qtf = vp._get_layer_world_qtransform(mesh, float(frame))
        vpath = mesh.paths[0]
        pts = [qtf.map(vp._vector_point_local_pos(mesh, vpath, i, float(frame))) for i in range(len(vpath.points))]
        xs = [p.x() for p in pts]
        ys = [p.y() for p in pts]
        return round(min(xs)), round(min(ys)), round(max(xs)), round(max(ys))

    # 1. Moving/scaling Image after Puppet Warp + rigid bind -> subset Bind Points at frame 18
    doc = create_demo_rig_document()
    doc.layers = [l for l in doc.layers if isinstance(l, BoneLayer)]
    rig = doc.layers[0]
    rig.children.clear()

    img = ImageLayer(name="Char", image_path=str(img_file), width=400, height=400)
    doc.layers.append(img)
    state = StudioState()
    state.set_document(doc)
    vp = ViewportWidget(state)

    state.select_layer(img.id)
    mesh = state.ensure_puppet_companion_mesh_layer(img.id)
    assert mesh is not None

    # Move & scale Image AFTER companion mesh was already created
    state.set_layer_property_keyframe(img, "x", 580.0)
    state.set_layer_property_keyframe(img, "y", 280.0)
    state.set_layer_property_keyframe(img, "scale_x", 0.4)
    state.set_layer_property_keyframe(img, "scale_y", 0.4)
    for a, b in zip(_red_bbox(doc, 0), _mesh_bbox(vp, mesh, 0)):
        assert abs(a - b) <= 6

    # Rigid-bind Image to animated b_arm_r, then at frame 18 bind a subset of points
    state.bind_layer_to_specific_bone(img.id, rig.id, "b_arm_r")
    state.set_frame(18)
    for a, b in zip(_red_bbox(doc, 18), _mesh_bbox(vp, mesh, 18)):
        assert abs(a - b) <= 6

    state.bind_point_subset_to_bone(mesh.id, {(0, 0), (0, 1)}, rig.id, "b_arm_r")
    for a, b in zip(_red_bbox(doc, 18), _mesh_bbox(vp, mesh, 18)):
        assert abs(a - b) <= 6

    # 2. Nested Mesh Group inside BoneLayer at frame 18
    doc2 = create_demo_rig_document()
    doc2.layers = [l for l in doc2.layers if isinstance(l, BoneLayer)]
    rig2 = doc2.layers[0]
    rig2.children.clear()
    img2 = ImageLayer(name="Char2", image_path=str(img_file), width=400, height=400)
    mesh2 = create_grid_mesh_for_layer(img2, 4, 4)
    img2.mesh_layer_id = mesh2.id
    grp2 = GroupLayer(name="Mesh Group", children=[img2, mesh2])
    grp2.tracks["x"].default_value = -200.0
    grp2.tracks["y"].default_value = -100.0
    grp2.tracks["scale_x"].default_value = 0.5
    grp2.tracks["scale_y"].default_value = 0.5
    rig2.children.append(grp2)
    state2 = StudioState()
    state2.set_document(doc2)
    vp2 = ViewportWidget(state2)
    state2.select_layer(mesh2.id)
    state2.set_tool(ToolType.BIND_POINTS)
    state2.select_bone("b_arm_r")
    vp2.select_all_points()
    vp2._bind_selected_points_action()
    for a, b in zip(_red_bbox(doc2, 18), _mesh_bbox(vp2, mesh2, 18)):
        assert abs(a - b) <= 6

