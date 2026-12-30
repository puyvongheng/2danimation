from __future__ import annotations

from pathlib import Path

from PIL import Image
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication, QDoubleSpinBox

from src.core.math.vec2 import Vec2
from src.core.model.document import Document
from src.core.model.layers import ImageLayer, PuppetPin, VectorLayer
from src.core.model.shapes import make_rectangle_path
from src.core.model.types import ShapeStyle, ToolType
from src.core.rigging.puppet_warp import (
    build_puppet_mesh_for_layer,
    deform_point_by_puppet_mesh,
    unwarp_point_to_puppet_rest,
)
from src.core.serialization.project_io import load_project, save_project
from src.engine.renderer import render_to_qimage
from src.state.studio_state import StudioState
from src.ui.tool_options import ToolOptionsBar
from src.ui.viewport import ViewportWidget


def test_puppet_mesh_build_and_straighten_back(tmp_path: Path) -> None:
    # Create a transparent PNG silhouette shaped like a hunched character (upper torso leans right)
    img_path = tmp_path / "hunched_char.png"
    im = Image.new("RGBA", (200, 300), (0, 0, 0, 0))
    px = im.load()
    assert px is not None
    # Draw lower vertical torso (x=65..115, y=170..280) and forward-leaning upper back/head (x shifted right by dy)
    for y in range(40, 280):
        bend_x = max(0.0, (170 - y) * 0.45)
        cx = int(round(90 + bend_x))
        hw = 28 if y > 90 else 22
        for x in range(max(0, cx - hw), min(200, cx + hw)):
            px[x, y] = (200, 60, 60, 255)
    im.save(img_path)

    layer = ImageLayer(name="Person", image_path=str(img_path), width=200.0, height=300.0)
    pm_fewer = build_puppet_mesh_for_layer(layer, density="fewer", expansion=4.0)
    pm_more = build_puppet_mesh_for_layer(layer, density="more", expansion=4.0)
    assert len(pm_fewer.triangles) >= 12
    assert len(pm_more.triangles) > len(pm_fewer.triangles)

    # Pin hip, mid-back, and straighten the head pin straight up over x=90
    pm_fewer.pins = [
        PuppetPin(id="hip", rest_x=90.0, rest_y=260.0, x=90.0, y=260.0),
        PuppetPin(id="mid", rest_x=90.0, rest_y=170.0, x=90.0, y=170.0),
        PuppetPin(id="head", rest_x=140.0, rest_y=60.0, x=90.0, y=60.0),
    ]
    layer.puppet_mesh = pm_fewer

    hip_def = deform_point_by_puppet_mesh(layer, Vec2(90.0, 260.0), 0.0)
    mid_def = deform_point_by_puppet_mesh(layer, Vec2(90.0, 170.0), 0.0)
    head_def = deform_point_by_puppet_mesh(layer, Vec2(140.0, 60.0), 0.0)
    assert abs(hip_def.x - 90.0) < 0.1 and abs(hip_def.y - 260.0) < 0.1
    assert abs(mid_def.x - 90.0) < 0.1 and abs(mid_def.y - 170.0) < 0.1
    assert abs(head_def.x - 90.0) < 0.1 and abs(head_def.y - 60.0) < 0.1

    # Intermediate neck point originally leaned right (~117, 110) must straighten leftward toward x=90
    neck_def = deform_point_by_puppet_mesh(layer, Vec2(117.0, 110.0), 0.0)
    assert neck_def.x < 105.0

    # Roundtrip project serialization preserves puppet_mesh and pins
    doc = Document(width=400, height=400, layers=[layer])
    proj_path = tmp_path / "puppet_test.moho2d"
    save_project(doc, proj_path)
    doc2 = load_project(proj_path)
    layer2 = doc2.find_layer(layer.id)
    assert isinstance(layer2, ImageLayer)
    assert layer2.puppet_mesh is not None
    assert len(layer2.puppet_mesh.pins) == 3
    assert layer2.puppet_mesh.pins[2].id == "head"
    assert abs(layer2.puppet_mesh.pins[2].x - 90.0) < 1e-6


def test_puppet_warp_vector_render_and_viewport_pins(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    assert app is not None

    img_path = tmp_path / "opaque_photo.png"
    Image.new("RGB", (160, 200), (180, 120, 90)).save(img_path)

    img_lyr = ImageLayer(name="Photo", image_path=str(img_path), width=160.0, height=200.0)
    vec_lyr = VectorLayer(
        name="VecSpine",
        paths=[make_rectangle_path(40, 40, 80, 160, ShapeStyle(fill_color="#38BDF8", fill_enabled=True))],
    )
    doc = Document(width=400, height=400, layers=[vec_lyr, img_lyr])
    state = StudioState()
    state.set_document(doc)
    state.select_layer(img_lyr.id)

    vp = ViewportWidget(state)
    vp.resize(500, 500)
    options_bar = ToolOptionsBar(state, vp)
    state.set_tool(ToolType.PUPPET_WARP)
    assert options_bar is not None

    # Clicking canvas drops a pin on ImageLayer mesh
    target_lyr = vp._get_puppet_target_layer(ensure_mesh=True)
    assert target_lyr is img_lyr
    assert img_lyr.puppet_mesh is not None and len(img_lyr.puppet_mesh.triangles) >= 8

    # Drop two pins via mouse press + drag second pin via mouse move + release
    p1_screen = vp._view_pan + QPointF(80.0 * vp._view_zoom, 160.0 * vp._view_zoom)
    ev_p1 = QMouseEvent(
        QMouseEvent.Type.MouseButtonPress, p1_screen, p1_screen,
        Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
    )
    vp.mousePressEvent(ev_p1)
    ev_r1 = QMouseEvent(
        QMouseEvent.Type.MouseButtonRelease, p1_screen, p1_screen,
        Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
    )
    vp.mouseReleaseEvent(ev_r1)
    assert len(img_lyr.puppet_mesh.pins) == 1

    # Switch to Frame 10, place second pin and drag it to animate!
    state.set_frame(10)
    p2_screen = vp._view_pan + QPointF(80.0 * vp._view_zoom, 40.0 * vp._view_zoom)
    p2_drag = vp._view_pan + QPointF(120.0 * vp._view_zoom, 40.0 * vp._view_zoom)
    vp.mousePressEvent(QMouseEvent(
        QMouseEvent.Type.MouseButtonPress, p2_screen, p2_screen,
        Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
    ))
    vp.mouseMoveEvent(QMouseEvent(
        QMouseEvent.Type.MouseMove, p2_drag, p2_drag,
        Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
    ))
    vp.mouseReleaseEvent(QMouseEvent(
        QMouseEvent.Type.MouseButtonRelease, p2_drag, p2_drag,
        Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
    ))
    assert len(img_lyr.puppet_mesh.pins) == 2

    # Unwarping a point on the warped mesh at frame 10 maps back cleanly near rest y=40
    rx, ry = unwarp_point_to_puppet_rest(img_lyr, Vec2(120.0, 40.0), 10.0)
    assert 60.0 <= rx <= 100.0 and 20.0 <= ry <= 60.0

    # Render warped ImageLayer & VectorLayer at frame 10 offscreen without error
    vec_lyr.puppet_mesh = build_puppet_mesh_for_layer(vec_lyr, density="fewer")
    vec_lyr.puppet_mesh.pins = [
        PuppetPin(id="v0", rest_x=80.0, rest_y=180.0, x=80.0, y=180.0),
        PuppetPin(id="v1", rest_x=80.0, rest_y=60.0, x=115.0, y=60.0),
    ]
    out_img = render_to_qimage(doc, 10.0, show_bones=False)
    assert not out_img.isNull() and out_img.width() == 400 and out_img.height() == 400

    # ToolOptionsBar rebuilds cleanly with active pin controls (Expand, Pin Rot, Depth)
    options_bar.rebuild()
    assert len(options_bar.findChildren(QDoubleSpinBox)) >= 3

    # Rebuild density & delete active pin work cleanly
    assert vp.rebuild_puppet_mesh(density="normal")
    assert vp.delete_selected_puppet_pin()
    assert len(img_lyr.puppet_mesh.pins) == 1
    assert vp.reset_puppet_pins(clear_pins=True)
    assert len(img_lyr.puppet_mesh.pins) == 0


def test_puppet_warp_with_bones_and_trimesh_conversion(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    assert app is not None

    from src.core.model.bones import Bone
    from src.core.model.layers import BoneLayer
    from src.core.rigging.puppet_warp import solve_puppet_mesh_vertices
    from src.core.rigging.solver import solve_bone_layer_poses

    img_path = tmp_path / "rigged_char.png"
    Image.new("RGBA", (160, 240), (70, 140, 220, 255)).save(img_path)

    spine = Bone(id="spine", name="Spine", position=Vec2(80.0, 220.0), angle=-90.0, length=100.0)
    head = Bone(id="head", name="Head", position=Vec2(100.0, 0.0), angle=0.0, length=80.0, parent_id="spine")
    img_lyr = ImageLayer(name="CharImg", image_path=str(img_path), width=160.0, height=240.0)
    img_lyr.puppet_mesh = build_puppet_mesh_for_layer(img_lyr, density="fewer", expansion=2.0)
    img_lyr.puppet_mesh.pins = [
        PuppetPin(id="p_hip", rest_x=80.0, rest_y=210.0, x=80.0, y=210.0),
        PuppetPin(id="p_head", rest_x=80.0, rest_y=50.0, x=80.0, y=50.0),
    ]
    rig = BoneLayer(name="CharRig", bones=[spine, head], children=[img_lyr])
    doc = Document(width=400, height=400, layers=[rig])
    state = StudioState()
    state.set_document(doc)
    state.select_layer(rig.id)

    vp = ViewportWidget(state)
    options_bar = ToolOptionsBar(state, vp)
    state.set_tool(ToolType.PUPPET_WARP)
    # Selecting BoneLayer automatically resolves drawable child AND auto-creates companion Puppet Mesh layer above it!
    assert vp._get_puppet_target_layer(ensure_mesh=False) is img_lyr
    assert options_bar is not None
    companion_id = img_lyr.mesh_layer_id
    assert companion_id is not None
    companion_idx = next((i for i, ch in enumerate(rig.children) if ch.id == companion_id), -1)
    img_idx = rig.children.index(img_lyr)
    assert companion_idx == img_idx + 1
    companion = rig.children[companion_idx]
    assert isinstance(companion, VectorLayer) and companion.mesh_enabled is True
    assert any(pt.bone_weights for pt in companion.paths[0].points)

    # Selecting the companion Puppet Mesh layer while still in PUPPET_WARP also resolves img_lyr cleanly
    state.select_layer(companion.id)
    assert vp._get_puppet_target_layer(ensure_mesh=False) is img_lyr
    state.select_layer(img_lyr.id)

    # Rebuilding Puppet Mesh density syncs the companion mesh layer automatically
    assert vp.rebuild_puppet_mesh(density="normal")
    assert len(companion.paths[0].triangles or []) == len(img_lyr.puppet_mesh.triangles)

    # 1) Auto-bind PuppetPins to closest bones + animate Head bone on Frame 10
    assert state.auto_bind_puppet_pins_to_bones(img_lyr.id) == 2
    assert img_lyr.puppet_mesh.pins[0].bound_bone_id == "spine"
    assert img_lyr.puppet_mesh.pins[1].bound_bone_id == "head"

    state.set_frame(10)
    state.set_bone_angle(rig, "head", 45.0)
    rest_p = solve_bone_layer_poses(rig, 10.0, use_rest_pose=True)
    curr_p = solve_bone_layer_poses(rig, 10.0, use_rest_pose=False)
    rest_v, def_v, _tris, _d = solve_puppet_mesh_vertices(img_lyr, 10.0, rest_poses=rest_p, curr_poses=curr_p)
    top_idx = min(range(len(rest_v)), key=lambda i: rest_v[i].y)
    assert rest_v[top_idx].distance_to(def_v[top_idx]) > 8.0

    # Roundtrip preserves bound_bone_id and companion mesh_layer_id
    p_file = tmp_path / "bone_puppet.moho2d"
    save_project(doc, p_file)
    reloaded = load_project(p_file)
    r_img = reloaded.find_layer(img_lyr.id)
    assert isinstance(r_img, ImageLayer) and r_img.puppet_mesh is not None
    assert r_img.puppet_mesh.pins[1].bound_bone_id == "head"
    assert r_img.mesh_layer_id == companion.id

    rendered_bone_puppet = render_to_qimage(doc, 10.0, show_bones=True)
    assert not rendered_bone_puppet.isNull()

    # 2) Switching to Bind Points [I] keeps Puppet Pins enabled & selectable/bindable on companion mesh!
    state.set_frame(0)
    img_lyr.puppet_mesh.pins[1].bound_bone_id = None
    mesh_layer = state.convert_puppet_mesh_to_bone_mesh(img_lyr.id, auto_bind=True)
    assert mesh_layer is companion
    assert isinstance(mesh_layer, VectorLayer)
    assert mesh_layer.mesh_enabled is True
    assert len(mesh_layer.paths[0].triangles or []) == len(img_lyr.puppet_mesh.triangles)
    assert any(pt.bone_weights for pt in mesh_layer.paths[0].points)
    assert img_lyr.mesh_layer_id == mesh_layer.id
    assert img_lyr.puppet_mesh.enabled is True
    assert state.active_tool == ToolType.BIND_POINTS

    # Clicking p_head pin at (80, 50) in Bind Points selects it and binds it to selected bone "head"
    state.select_bone("head")
    vp.resize(400, 400)
    pin_scr = vp._view_pan + QPointF(80.0 * vp._view_zoom, 50.0 * vp._view_zoom)
    vp.mousePressEvent(QMouseEvent(
        QMouseEvent.Type.MouseButtonPress, pin_scr, pin_scr,
        Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
    ))
    assert "p_head" in getattr(vp, "_selected_bind_pin_ids", set())
    assert vp._bind_selected_points_action() is True
    assert img_lyr.puppet_mesh.pins[1].bound_bone_id == "head"

    rendered_trimesh = render_to_qimage(doc, 10.0, show_bones=True)
    assert not rendered_trimesh.isNull()

    # 3) New unsaved tabs & asset imports on unsaved projects MUST NOT create folders in workspace projects/
    from src.core.serialization.project_io import get_project_folder
    from src.ui.stage_container import StageContainerWidget

    sc = StageContainerWidget(state)
    unsaved_title = "Unsaved_Scratch_Check_No_Disk_Folder"
    proj_dir = get_project_folder(unsaved_title)
    assert not proj_dir.exists()
    sc.open_new_blank_tab(unsaved_title)
    assert state.current_file_path is None
    state.import_media_file(str(img_path))
    assert not proj_dir.exists()
    sc.close()
