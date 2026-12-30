from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import QMimeData, QPoint, QSize, Qt
from PySide6.QtGui import QColor, QDrag, QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.core.math.vec2 import Vec2
from src.core.presets.cambodian_farmer_rig import create_cambodian_farmer_rig
from src.core.presets.quadruped_fox_rig import build_rig_red_fox
from src.core.presets.creature_rigs import (
    build_rig_bird,
    build_rig_boy,
    build_rig_cat,
    build_rig_dog,
    build_rig_dragon,
    build_rig_elephant,
    build_rig_fish,
    build_rig_girl,
    build_rig_rabbit,
    build_rig_robot,
)
from src.core.presets.scenery_and_vehicles import (
    build_nat_fog,
    build_nat_lake,
    build_nat_mountains,
    build_nat_palm_hd,
    build_nat_rice_field,
    build_nat_road,
    build_veh_bicycle,
    build_veh_boat,
    build_veh_bus,
    build_veh_car_sedan,
    build_veh_motorbike,
    build_veh_pickup,
    build_veh_tuktuk,
)
from src.core.presets.khmer_modular_rig import create_khmer_modular_rig
from src.core.presets.pramik_rig import DEFAULT_PRAMIK_DIR, create_pramik_rig
from src.core.presets.template_rig import create_standard_template_rig
from src.core.presets.khm_ghost_project import (
    build_background,
    build_char_01_ajruk,
    build_char_02_athat,
    build_char_03_ghost,
)
from src.core.model.layers import BoneLayer, Layer, Mesh3DLayer, VectorLayer
from src.core.model.shapes import VectorPath, VectorPoint, make_ellipse_path, make_rectangle_path
from src.core.model.types import InterpolationType, ShapeStyle
from src.core.rigging.scene3d import create_primitive_mesh3d_data
from src.core.serialization.project_io import (
    get_library_root,
    list_all_library_anim_files,
    list_library_folders,
    load_project,
    save_asset_to_library,
)
from src.engine.renderer import _render_layer
from src.state.studio_state import StudioState


def _make_fx_liquid_fire() -> VectorLayer:
    from src.core.model.keyframes import KeyframeTrack
    lyr = VectorLayer(name="🔥 Liquid Fire (Moho 14)", liquid_shapes_enabled=True)
    lyr.tracks["x"].default_value = 640.0
    lyr.tracks["y"].default_value = 420.0
    base = make_ellipse_path(0, 0, 42, 55, ShapeStyle(
        fill_color="#FFEB3B", gradient_enabled=True, gradient_color2="#E53935", gradient_angle=-90.0,
        stroke_enabled=False, glow_enabled=True, glow_color="#FF9800", glow_width=24.0,
    ), "FlameCore")
    drop1 = make_ellipse_path(-18, -58, 16, 22, ShapeStyle(fill_color="#FF9800"), "FlameDrop1")
    drop1.liquid_op = "blend"
    drop2 = make_ellipse_path(20, -68, 14, 18, ShapeStyle(fill_color="#FF9800"), "FlameDrop2")
    drop2.liquid_op = "blend"
    cut = make_ellipse_path(18, -10, 14, 24, ShapeStyle(fill_color="#000000"), "FlameCut")
    cut.liquid_op = "subtract"
    lyr.paths.extend([base, drop1, drop2, cut])
    for idx in range(len(drop1.points)):
        tr = KeyframeTrack(f"{drop1.id}:{idx}:y", drop1.points[idx].pos.y)
        tr.set_keyframe(0, drop1.points[idx].pos.y, InterpolationType.SMOOTH)
        tr.set_keyframe(18, drop1.points[idx].pos.y - 32.0, InterpolationType.SMOOTH)
        tr.loop_mode = "pingpong"
        lyr.point_tracks[tr.property_name] = tr
    return lyr


def _make_fx_liquid_water() -> VectorLayer:
    from src.core.model.keyframes import KeyframeTrack
    lyr = VectorLayer(name="💧 Liquid Water (Moho 14)", liquid_shapes_enabled=True)
    lyr.tracks["x"].default_value = 640.0
    lyr.tracks["y"].default_value = 440.0
    pool = make_ellipse_path(0, 12, 75, 22, ShapeStyle(
        fill_color="#4FC3F7", gradient_enabled=True, gradient_color2="#0277BD", gradient_angle=90.0,
        stroke_color="#01579B", stroke_width=2.5,
    ), "WaterPool")
    drop = make_ellipse_path(0, -45, 16, 20, ShapeStyle(fill_color="#4FC3F7"), "WaterDrop")
    drop.liquid_op = "blend"
    lyr.paths.extend([pool, drop])
    for idx in range(len(drop.points)):
        tr = KeyframeTrack(f"{drop.id}:{idx}:y", drop.points[idx].pos.y)
        tr.set_keyframe(0, drop.points[idx].pos.y, InterpolationType.SMOOTH)
        tr.set_keyframe(20, drop.points[idx].pos.y + 42.0, InterpolationType.SMOOTH)
        tr.loop_mode = "pingpong"
        lyr.point_tracks[tr.property_name] = tr
    return lyr


def _make_fx_curver_tentacle() -> Layer:
    from src.core.model.keyframes import KeyframeTrack
    from src.core.model.layers import GroupLayer
    curver = VectorLayer(
        name="Curver (Tentacle)",
        curver_enabled=True,
        compressible_curver=True,
        paths=[
            VectorPath(
                name="CurverSpline",
                closed=False,
                style=ShapeStyle(fill_enabled=False, stroke_color="#E040FB", stroke_width=3.0),
                points=[
                    VectorPoint(Vec2(0, 0)),
                    VectorPoint(Vec2(80, 0)),
                    VectorPoint(Vec2(160, 0), width=0.85),
                    VectorPoint(Vec2(240, 0), width=0.5),
                ],
            )
        ],
    )
    for idx, amp in [(1, -24.0), (2, 28.0), (3, -36.0)]:
        tr = KeyframeTrack(f"{curver.paths[0].id}:{idx}:y", 0.0)
        tr.set_keyframe(0, amp, InterpolationType.SMOOTH)
        tr.set_keyframe(24, -amp, InterpolationType.SMOOTH)
        tr.loop_mode = "pingpong"
        curver.point_tracks[tr.property_name] = tr

    body = VectorLayer(
        name="Tentacle Body",
        curver_layer_id=curver.id,
        paths=[
            make_rectangle_path(0, -18, 240, 36, ShapeStyle(
                fill_color="#AB47BC", gradient_enabled=True, gradient_color2="#4A148C",
                stroke_color="#311B92", stroke_width=2.5,
            ), "Tentacle"),
        ],
    )
    grp = GroupLayer(name="🐍 Curver Tentacle (Moho 14)", children=[body, curver])
    grp.tracks["x"].default_value = 520.0
    grp.tracks["y"].default_value = 380.0
    return grp


def _make_fx_rain() -> Layer:
    from src.core.model.layers import ParticleLayer
    return ParticleLayer(name="🌧️ Rain Particles", particle_preset="rain", particle_count=85, velocity=18.0, particle_size=6.0)


def _make_fx_smoke() -> Layer:
    from src.core.model.layers import ParticleLayer
    p = ParticleLayer(name="💨 Smoke Particles", particle_preset="smoke", particle_count=40, direction=-90.0, gravity=-0.12, velocity=4.0, particle_size=14.0, color_start="#CFD8DC", color_end="#ECEFF1", emitter_width=80.0)
    p.tracks["x"].default_value = 640.0
    p.tracks["y"].default_value = 460.0
    return p


def _make_fx_birds() -> Layer:
    from src.core.model.layers import ParticleLayer
    p = ParticleLayer(name="🐦 Bird Flock", particle_preset="birds", particle_count=18, direction=-10.0, gravity=0.0, velocity=6.5, particle_size=10.0, color_start="#263238", color_end="#455A64", emitter_width=240.0)
    p.tracks["x"].default_value = 120.0
    p.tracks["y"].default_value = 160.0
    return p


def _make_prop_chicken() -> VectorLayer:
    lyr = VectorLayer(name="មាន់អាំង (Roast Chicken)")
    lyr.tracks["x"].default_value = 640.0
    lyr.tracks["y"].default_value = 420.0
    lyr.paths.extend([
        make_ellipse_path(0, 0, 48, 28, ShapeStyle(fill_color="#D84315", stroke_color="#4E342E")),
        make_ellipse_path(-38, -14, 16, 8, ShapeStyle(fill_color="#FFF8E1", stroke_color="#4E342E")),
    ])
    return lyr


def _make_prop_banana() -> VectorLayer:
    lyr = VectorLayer(name="ចេក (Banana)")
    lyr.tracks["x"].default_value = 640.0
    lyr.tracks["y"].default_value = 420.0
    lyr.paths.append(make_ellipse_path(0, 0, 28, 10, ShapeStyle(fill_color="#FDD835", stroke_color="#5D4037")))
    return lyr


def _make_prop_bill() -> VectorLayer:
    lyr = VectorLayer(name="វិក្កយបត្រ ($250)")
    lyr.tracks["x"].default_value = 640.0
    lyr.tracks["y"].default_value = 420.0
    lyr.paths.extend([
        make_rectangle_path(-30, -40, 60, 80, ShapeStyle(fill_color="#FFFDE7", stroke_color="#3E2723")),
        make_rectangle_path(-18, -20, 36, 8, ShapeStyle(fill_color="#E53935", stroke_enabled=False)),
    ])
    return lyr


def _make_nat_sun() -> VectorLayer:
    lyr = VectorLayer(name="ព្រះអាទិត្យ (Sun)")
    lyr.paths.append(
        make_ellipse_path(
            0, 0, 52, 52,
            ShapeStyle(
                fill_color="#FFEE58", stroke_color="#FBC02D", stroke_width=3.0,
                glow_enabled=True, glow_color="#FFF59D", glow_width=28.0,
            ),
            "Sun",
        )
    )
    lyr.tracks["scale_x"].set_keyframe(0, 1.0, InterpolationType.SMOOTH)
    lyr.tracks["scale_x"].set_keyframe(36, 1.07, InterpolationType.SMOOTH)
    lyr.tracks["scale_x"].loop_mode = "pingpong"
    lyr.tracks["scale_y"].set_keyframe(0, 1.0, InterpolationType.SMOOTH)
    lyr.tracks["scale_y"].set_keyframe(36, 1.07, InterpolationType.SMOOTH)
    lyr.tracks["scale_y"].loop_mode = "pingpong"
    return lyr


def _make_nat_clouds() -> VectorLayer:
    lyr = VectorLayer(name="ពពក (Clouds)")
    lyr.paths.extend([
        make_ellipse_path(-35, 0, 65, 24, ShapeStyle(fill_color="#FFFFFF", stroke_enabled=False, shadow_enabled=True, shadow_offset_x=4, shadow_offset_y=5), "Cloud1"),
        make_ellipse_path(10, -14, 42, 22, ShapeStyle(fill_color="#FFFFFF", stroke_enabled=False), "Cloud1b"),
    ])
    lyr.tracks["x"].set_keyframe(0, 0.0, InterpolationType.LINEAR)
    lyr.tracks["x"].set_keyframe(180, 140.0, InterpolationType.LINEAR)
    lyr.tracks["x"].loop_mode = "pingpong"
    return lyr


def _make_nat_tree() -> VectorLayer:
    lyr = VectorLayer(name="ដើមឈើ (Tree)")
    lyr.paths.extend([
        make_rectangle_path(-14, -40, 28, 170, ShapeStyle(fill_color="#5D4037", stroke_color="#3E2723", shadow_enabled=True), "Trunk"),
        make_ellipse_path(0, -75, 72, 60, ShapeStyle(fill_color="#4CAF50", stroke_color="#2E7D32", shadow_enabled=True), "Canopy1"),
        make_ellipse_path(-42, -58, 46, 42, ShapeStyle(fill_color="#66BB6A", stroke_color="#2E7D32"), "Canopy2"),
        make_ellipse_path(42, -58, 46, 42, ShapeStyle(fill_color="#43A047", stroke_color="#2E7D32"), "Canopy3"),
    ])
    lyr.tracks["rotation"].set_keyframe(0, -1.5, InterpolationType.SMOOTH)
    lyr.tracks["rotation"].set_keyframe(42, 1.5, InterpolationType.SMOOTH)
    lyr.tracks["rotation"].loop_mode = "pingpong"
    return lyr


def _make_nat_palm() -> VectorLayer:
    lyr = VectorLayer(name="ដើមត្នោត (Palm Tree)")
    lyr.paths.extend([
        make_rectangle_path(-12, -50, 24, 240, ShapeStyle(fill_color="#6D4C41", stroke_color="#3E2723", shadow_enabled=True), "PalmTrunk"),
        make_ellipse_path(-55, -55, 58, 16, ShapeStyle(fill_color="#388E3C", stroke_color="#1B5E20"), "LeafL"),
        make_ellipse_path(55, -55, 58, 16, ShapeStyle(fill_color="#2E7D32", stroke_color="#1B5E20"), "LeafR"),
        make_ellipse_path(0, -82, 20, 50, ShapeStyle(fill_color="#43A047", stroke_color="#1B5E20"), "LeafTop"),
    ])
    lyr.tracks["rotation"].set_keyframe(0, -1.2, InterpolationType.SMOOTH)
    lyr.tracks["rotation"].set_keyframe(48, 1.2, InterpolationType.SMOOTH)
    lyr.tracks["rotation"].loop_mode = "pingpong"
    return lyr


def _make_nat_ground() -> VectorLayer:
    lyr = VectorLayer(name="ដី និង ស្មៅ (Ground)")
    lyr.paths.extend([
        make_ellipse_path(-280, -15, 360, 75, ShapeStyle(fill_color="#A5D6A7", stroke_enabled=False), "HillL"),
        make_ellipse_path(280, -15, 380, 85, ShapeStyle(fill_color="#A5D6A7", stroke_enabled=False), "HillR"),
        make_rectangle_path(-640, -10, 1280, 220, ShapeStyle(fill_color="#81C784", stroke_enabled=False), "Grass"),
        make_rectangle_path(-640, 65, 1280, 85, ShapeStyle(fill_color="#D7CCC8", stroke_enabled=False), "DirtRoad"),
    ])
    return lyr


def _make_nat_house() -> VectorLayer:
    lyr = VectorLayer(name="ផ្ទះខ្មែរ (Village House)")
    lyr.paths.extend([
        make_rectangle_path(-75, 25, 15, 130, ShapeStyle(fill_color="#5D4037", stroke_color="#3E2723"), "Stilt1"),
        make_rectangle_path(60, 25, 15, 130, ShapeStyle(fill_color="#5D4037", stroke_color="#3E2723"), "Stilt2"),
        make_rectangle_path(-85, -55, 170, 90, ShapeStyle(fill_color="#8D6E63", stroke_color="#3E2723", shadow_enabled=True), "Body"),
        make_rectangle_path(-40, -25, 40, 40, ShapeStyle(fill_color="#FFF59D", stroke_color="#3E2723", glow_enabled=True, glow_color="#FFEE58", glow_width=12.0), "Window"),
        VectorPath(name="Roof", points=[VectorPoint(Vec2(-105, -55)), VectorPoint(Vec2(0, -125)), VectorPoint(Vec2(105, -55))], closed=True, style=ShapeStyle(fill_color="#6D4C41", stroke_color="#3E2723", shadow_enabled=True)),
    ])
    return lyr


_LIBRARY_ICON_CACHE: dict[tuple[str, int], QIcon] = {}


def _render_preview_icon(layer: Layer) -> QIcon:
    sz = 84
    img = QImage(sz, sz, QImage.Format.Format_RGBA8888)
    img.fill(QColor("#232730"))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    layer.tracks["x"].default_value = 0.0
    layer.tracks["y"].default_value = 0.0
    if isinstance(layer, Mesh3DLayer):
        p.translate(sz / 2.0, sz / 2.0)
        p.scale(0.36, 0.36)
        old_x = layer.tracks["x"].default_value
        old_y = layer.tracks["y"].default_value
        layer.tracks["x"].default_value = 0.0
        layer.tracks["y"].default_value = 0.0
        _render_layer(p, layer, 0.0, show_bones=False)
        layer.tracks["x"].default_value = old_x
        layer.tracks["y"].default_value = old_y
        p.end()
        return QIcon(QPixmap.fromImage(img))

    if isinstance(layer, VectorLayer) and layer.paths:
        xs = [pt.pos.x for vp in layer.paths for pt in vp.points]
        ys = [pt.pos.y for vp in layer.paths for pt in vp.points]
        if xs and ys:
            cx_l = 0.5 * (min(xs) + max(xs))
            cy_l = 0.5 * (min(ys) + max(ys))
            span = max(40.0, max(max(xs) - min(xs), max(ys) - min(ys)))
            sc = min(0.45, 64.0 / span)
            p.translate(sz / 2.0, sz / 2.0)
            p.scale(sc, sc)
            p.translate(-cx_l, -cy_l)
            _render_layer(p, layer, 0.0, show_bones=False)
            p.end()
            return QIcon(QPixmap.fromImage(img))

    if isinstance(layer, BoneLayer) and layer.children:
        xs: list[float] = []
        ys: list[float] = []
        def _collect_pts(items) -> None:
            for it in items:
                if isinstance(it, VectorLayer):
                    for vp in it.paths:
                        for pt in vp.points:
                            xs.append(pt.pos.x)
                            ys.append(pt.pos.y)
                if getattr(it, "children", None):
                    _collect_pts(it.children)
        _collect_pts(layer.children)
        if xs and ys:
            cx_l = 0.5 * (min(xs) + max(xs))
            cy_l = 0.5 * (min(ys) + max(ys))
            span = max(48.0, max(max(xs) - min(xs), max(ys) - min(ys)))
            sc = min(0.50, 68.0 / span)
            p.translate(sz / 2.0, sz / 2.0)
            p.scale(sc, sc)
            p.translate(-cx_l, -cy_l)
            _render_layer(p, layer, 0.0, show_bones=False)
            p.end()
            return QIcon(QPixmap.fromImage(img))

    p.translate(sz / 2.0, sz / 2.0)
    p.scale(0.18, 0.18)
    layer.tracks["y"].default_value = 60.0
    _render_layer(p, layer, 0.0, show_bones=False)
    p.end()
    return QIcon(QPixmap.fromImage(img))


class _DraggableLibraryList(QListWidget):
    """QListWidget that encodes the selected asset key into MIME data for canvas drop."""

    MIME_TYPE = "application/x-cartoon-library-key"

    def startDrag(self, _supportedActions) -> None:
        item = self.currentItem()
        if item is None:
            return
        key = str(item.data(Qt.ItemDataRole.UserRole) or "")
        if not key:
            return
        mime = QMimeData()
        mime.setData(self.MIME_TYPE, key.encode("utf-8"))
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.setPixmap(item.icon().pixmap(64, 64))
        drag.exec(Qt.DropAction.CopyAction)


class LibraryPanel(QWidget):
    """Visual Asset Library to browse, right-click, and drag-and-drop Characters, BGs, and Props."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._factories: dict[str, Callable[[], Layer]] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)

        self._cat_combo = QComboBox()
        self._cat_combo.currentIndexChanged.connect(lambda _i: self._repopulate_list_only())
        layout.addWidget(self._cat_combo)

        self._list = _DraggableLibraryList()
        self._list.setViewMode(QListWidget.ViewMode.IconMode)
        self._list.setIconSize(QSize(84, 84))
        self._list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self._list.setSpacing(8)
        self._list.setDragEnabled(True)
        self._list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._list.customContextMenuRequested.connect(self._open_context_menu)
        self._list.itemDoubleClicked.connect(lambda _it: self._add_selected())
        layout.addWidget(self._list)

        from src.ui.modern_icons import make_studio_icon
        add_btn = QPushButton("Add Selected to Scene")
        self._add_btn = add_btn
        add_btn.setIcon(make_studio_icon("plus", size=14))
        add_btn.setIconSize(QSize(14, 14))
        add_btn.clicked.connect(self._add_selected)
        layout.addWidget(add_btn)

        lib_row = QHBoxLayout()
        save_char_btn = QPushButton("Save Selected to Library")
        self._save_char_btn = save_char_btn
        save_char_btn.setIcon(make_studio_icon("save", size=14))
        save_char_btn.setIconSize(QSize(14, 14))
        save_char_btn.setToolTip("Save selected character, tree, sun, ground, or prop into library/")
        save_char_btn.clicked.connect(self._save_selected_to_library)
        lib_row.addWidget(save_char_btn)

        refresh_btn = QPushButton("Refresh")
        self._refresh_btn = refresh_btn
        refresh_btn.setIcon(make_studio_icon("refresh", size=14))
        refresh_btn.setIconSize(QSize(14, 14))
        refresh_btn.setToolTip("Reload assets from library/ folders")
        refresh_btn.clicked.connect(self.refresh_library)
        lib_row.addWidget(refresh_btn)
        layout.addLayout(lib_row)

        self.refresh_library()

    def refresh_icons(self) -> None:
        from src.ui.modern_icons import make_studio_icon
        for attr, nm in (("_add_btn", "plus"), ("_save_char_btn", "save"), ("_refresh_btn", "refresh")):
            b = getattr(self, attr, None)
            if b is not None:
                b.setIcon(make_studio_icon(nm, size=14))

    def _sync_category_combo(self) -> None:
        prev_data = self._cat_combo.currentData() if self._cat_combo.count() else "all"
        self._cat_combo.blockSignals(True)
        self._cat_combo.clear()
        self._cat_combo.addItem("All Assets (ទាំងអស់)", "all")
        self._cat_combo.addItem("Built-in: Cinematic Trees, 3D Roads & Water", "builtin_cine")
        self._cat_combo.addItem("Built-in: 3D Models (ផ្ទះ តួអង្គ ដើមឈើ 3D)", "builtin_3d")
        self._cat_combo.addItem("Built-in: Characters (តួអង្គមនុស្ស)", "builtin_char")
        self._cat_combo.addItem("Built-in: Animals (សត្វ គ្រប់ឆ្អឹង)", "builtin_animal")
        self._cat_combo.addItem("Built-in: Fantasy & Robot (ហ្វង់តាស៊ី & រ៉ូបូត)", "builtin_fantasy")
        self._cat_combo.addItem("Built-in: Vehicles & Boats (យានយន្ត & ទូក)", "builtin_veh")
        self._cat_combo.addItem("Built-in: Scenery & Nature (ធម្មជាតិ ភ្នំ វាលស្រែ បឹង ផ្លូវ)", "builtin_nat")
        self._cat_combo.addItem("Built-in: Backgrounds (ផ្ទៃខាងក្រោយ)", "builtin_bg")
        self._cat_combo.addItem("Built-in: Props (សម្ភារៈ)", "builtin_prop")
        moho_lib = Path(__file__).resolve().parents[3] / "assets" / "Resources" / "Support" / "Common" / "Library"
        if moho_lib.is_dir():
            self._cat_combo.addItem("Moho Resources: Library (រូបភាព/Props)", "moho_res_lib")

        lib_root = get_library_root()
        for folder in list_library_folders(lib_root):
            rel = folder.relative_to(lib_root).as_posix()
            self._cat_combo.addItem(f"📁 {rel}", f"folder:{rel}")

        idx = self._cat_combo.findData(prev_data)
        self._cat_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self._cat_combo.blockSignals(False)

    def refresh_library(self) -> None:
        self._sync_category_combo()
        self._repopulate_list_only()

    def _repopulate_list_only(self) -> None:
        self._list.clear()
        self._factories.clear()
        self._populate()

    def _save_selected_to_library(self) -> None:
        layer = self._state.get_selected_layer()
        if layer is None:
            QMessageBox.information(self, "Asset Library", "Please select a character or layer first.")
            return
        cat_data = str(self._cat_combo.currentData() or "all")
        custom_dir: Path | None = None
        if cat_data.startswith("folder:"):
            rel = cat_data[len("folder:"):]
            custom_dir = get_library_root() / rel
            cat_label = rel
        else:
            lname = layer.name.lower()
            if isinstance(layer, BoneLayer):
                cat_label = "characters"
            elif any(k in lname for k in ("tree", "ដើម", "sun", "អាទិត្យ", "cloud", "ពពក", "ground", "ដី", "house", "ផ្ទះ", "bg_", "scenery")):
                cat_label = "scenery"
            else:
                cat_label = "props"
        saved = save_asset_to_library(
            layer,
            category=cat_label,
            width=self._state.doc.width,
            height=self._state.doc.height,
            fps=self._state.doc.fps,
            lib_dir=custom_dir,
        )
        self.refresh_library()
        QMessageBox.information(self, "Saved to Library", f"Saved '{layer.name}' ({cat_label}) to:\n{saved}")

    def _populate(self) -> None:
        cx = self._state.doc.width / 2.0
        cy = self._state.doc.height * 0.65
        cat_data = str(self._cat_combo.currentData() or "all") if hasattr(self, "_cat_combo") else "all"

        char_dir = Path(__file__).resolve().parent.parent.parent.parent / "assets" / "characters" / "Khmer_Moho_Modular_HD"
        def _make_3d_asset(kind: str, label_name: str) -> Mesh3DLayer:
            _nm, verts, faces, fcols, base_col = create_primitive_mesh3d_data(kind, scale_px=60.0)
            lyr = Mesh3DLayer(
                name=label_name,
                vertices=verts,
                faces=faces,
                face_color=base_col,
                face_colors=fcols,
            )
            lyr.tracks["x"].default_value = cx
            lyr.tracks["y"].default_value = cy * 0.85
            lyr.tracks["rotate_x"].default_value = 16.0
            lyr.tracks["rotate_y"].default_value = -25.0
            return lyr

        entries: list[tuple[str, str, Callable[[], Layer]]] = [
            ("3d_house", "🏠 3D House (ផ្ទះ 3D)", lambda: _make_3d_asset("house", "🏠 3D House")),
            ("3d_khmer_house", "🏛️ 3D Khmer House (ផ្ទះខ្មែរ 3D)", lambda: _make_3d_asset("khmer_house", "🏛️ 3D Khmer House")),
            ("3d_character", "🧑 3D Character (តួអង្គ 3D)", lambda: _make_3d_asset("character", "🧑 3D Character")),
            ("3d_robot", "🤖 3D Robot (រ៉ូបូត 3D)", lambda: _make_3d_asset("robot", "🤖 3D Robot")),
            ("3d_tree", "🌲 3D Pine Tree (ដើមឈើ 3D)", lambda: _make_3d_asset("tree", "🌲 3D Pine Tree")),
            ("3d_oak_tree", "🌳 3D Oak Tree (ដើមឈើធំ 3D)", lambda: _make_3d_asset("oak_tree", "🌳 3D Oak Tree")),
            ("3d_palm", "🌴 3D Palm Tree (ដើមត្នោត 3D)", lambda: _make_3d_asset("palm", "🌴 3D Palm Tree")),
            ("3d_car", "🚗 3D Car (ឡាន 3D)", lambda: _make_3d_asset("car", "🚗 3D Car")),
            ("3d_tower", "🏢 3D Building (អគារ 3D)", lambda: _make_3d_asset("building", "🏢 3D Building")),
            ("char_cambodian_farmer", "🧑‍🌾 ពូកសិករខ្មែរ (Cambodian Farmer)", lambda: create_cambodian_farmer_rig(x=cx, y=cy - 40)),
            ("char_template", "⭐ Standard Template Rig (តួអង្គគំរូ)", lambda: create_standard_template_rig(x=cx, y=cy - 60)),
            ("char_boy", "👦 ក្មេងប្រុស (Boy Rig)", lambda: build_rig_boy(cx, cy)),
            ("char_girl", "👧 ក្មេងស្រី (Girl Rig)", lambda: build_rig_girl(cx, cy)),
            ("char_ajruk", "អាជ្រូក (CHAR_01)", lambda: build_char_01_ajruk(cx, cy)),
            ("char_athat", "អាធាត់ (CHAR_02)", lambda: build_char_02_athat(cx, cy)),
            ("char_ghost", "ខ្មោចនាងសក់វែង", lambda: build_char_03_ghost(cx, cy - 120)),
            ("animal_red_fox", "🦊 កញ្ជ្រោងក្រហម (Red Fox Rig)", lambda: build_rig_red_fox(cx, cy)),
            ("animal_dog", "🐶 ឆ្កែ (Dog Rig)", lambda: build_rig_dog(cx, cy)),
            ("animal_cat", "🐱 ឆ្មា (Cat Rig)", lambda: build_rig_cat(cx, cy)),
            ("animal_rabbit", "🐰 ទន្សាយ (Rabbit Rig)", lambda: build_rig_rabbit(cx, cy)),
            ("animal_bird", "🐦 បក្សី (Bird Rig)", lambda: build_rig_bird(cx, cy - 100)),
            ("animal_fish", "🐠 ត្រី (Fish Rig)", lambda: build_rig_fish(cx, cy - 60)),
            ("animal_elephant", "🐘 ដំរី (Elephant Rig)", lambda: build_rig_elephant(cx, cy)),
            ("fantasy_robot", "🤖 រ៉ូបូត (Robot Rig)", lambda: build_rig_robot(cx, cy)),
            ("fantasy_dragon", "🐉 នាគ (Dragon Rig)", lambda: build_rig_dragon(cx, cy - 20)),
            ("veh_motorbike", "🏍️ ម៉ូតូ (Motorbike)", lambda: build_veh_motorbike(cx, cy)),
            ("veh_car_sedan", "🚗 ឡាន (Sedan Car)", lambda: build_veh_car_sedan(cx, cy)),
            ("veh_pickup", "🛻 ឡានភីកអាប់ (Pickup Truck)", lambda: build_veh_pickup(cx, cy)),
            ("veh_bus", "🚌 ឡានក្រុង (Bus)", lambda: build_veh_bus(cx, cy)),
            ("veh_tuktuk", "🚕 កង់បី / ទុកទុក (Tuk-Tuk)", lambda: build_veh_tuktuk(cx, cy)),
            ("veh_bicycle", "🚲 កង់ (Bicycle)", lambda: build_veh_bicycle(cx, cy)),
            ("veh_boat", "🚤 ទូក (Wooden Boat)", lambda: build_veh_boat(cx, cy)),
            ("nat_sun", "ព្រះអាទិត្យ (Sun)", _make_nat_sun),
            ("nat_clouds", "ពពក (Clouds)", _make_nat_clouds),
            ("nat_mountains", "⛰️ ភ្នំ (Mountains)", lambda: build_nat_mountains(cx, cy * 0.85)),
            ("nat_fog", "🌫️ អ័ព្ទ (Fog / Mist)", lambda: build_nat_fog(cx, cy * 0.85)),
            ("nat_rice", "🌾 វាលស្រែ (Rice Field)", lambda: build_nat_rice_field(cx, cy * 1.15)),
            ("nat_lake", "🌊 ទឹក & បឹង (Water & Lake)", lambda: build_nat_lake(cx, cy * 1.1)),
            ("nat_road", "🛣️ ផ្លូវថ្នល់ (Road)", lambda: build_nat_road(cx, cy * 1.25)),
            ("nat_palm_hd", "🌴 ដើមត្នោតខ្មែរ (Sugar Palm HD)", lambda: build_nat_palm_hd(cx, cy)),
            ("nat_tree", "ដើមឈើ (Tree)", _make_nat_tree),
            ("nat_palm", "ដើមត្នោត (Palm)", _make_nat_palm),
            ("nat_ground", "ដី និង ស្មៅ (Ground)", _make_nat_ground),
            ("nat_house", "ផ្ទះខ្មែរ (House)", _make_nat_house),
            ("bg_01", "BG_01 ភូមិពេលល្ងាច", lambda: build_background("BG_01")),
            ("bg_02", "BG_02 ព្រៃពេលយប់", lambda: build_background("BG_02")),
            ("bg_04", "BG_04 ផ្ទះខ្មោច", lambda: build_background("BG_04")),
            ("bg_05", "BG_05 ហាងបាយខ្មោច", lambda: build_background("BG_05")),
            ("prop_chicken", "មាន់អាំង", _make_prop_chicken),
            ("prop_banana", "ចេក", _make_prop_banana),
            ("prop_bill", "វិក្កយបត្រ $250", _make_prop_bill),
            ("prop_fx_fire", "🔥 Liquid Fire", _make_fx_liquid_fire),
            ("prop_fx_water", "💧 Liquid Water", _make_fx_liquid_water),
            ("prop_fx_curver", "🐍 Curver Tentacle", _make_fx_curver_tentacle),
            ("prop_fx_rain", "🌧️ Rain Particles", _make_fx_rain),
            ("prop_fx_smoke", "💨 Smoke Particles", _make_fx_smoke),
            ("prop_fx_birds", "🐦 Bird Flock", _make_fx_birds),
        ]
        if DEFAULT_PRAMIK_DIR.exists():
            entries.insert(
                0,
                ("char_pramik", "ប្រមិក (Pramik)", lambda: create_pramik_rig(x=cx, y=cy * 0.78)),
            )
        if char_dir.exists():
            entries.insert(
                0,
                ("char_khmer_hd", "តួអង្គខ្មែរ HD", lambda d=char_dir: create_khmer_modular_rig(d, x=cx, y=cy)),
            )

        def _matches_builtin(key: str) -> bool:
            if cat_data == "all":
                return True
            if cat_data == "builtin_cine":
                return key.startswith("cine_")
            if cat_data == "builtin_3d":
                return key.startswith("3d_")
            if cat_data == "builtin_char":
                return key.startswith("char_")
            if cat_data == "builtin_animal":
                return key.startswith("animal_")
            if cat_data == "builtin_fantasy":
                return key.startswith("fantasy_")
            if cat_data == "builtin_veh":
                return key.startswith("veh_")
            if cat_data == "builtin_nat":
                return key.startswith("nat_") or key.startswith(("cine_tree_", "cine_road_", "cine_water_"))
            if cat_data == "builtin_bg":
                return key.startswith("bg_") or key.startswith("cine_road_")
            if cat_data == "builtin_prop":
                return key.startswith("prop_") or key.startswith("cine_fx_")
            return False

        # Register cinematic trees, 3D perspective roads, volumetric FX & reflective water
        from src.core.presets.cinematic_library import build_cinematic_entries, get_thumb_path
        cine_entries = build_cinematic_entries(cx, cy)
        for ckey, clabel, cthumb, cfactory in cine_entries:
            self._factories[ckey] = cfactory
            if not _matches_builtin(ckey):
                continue
            tp = get_thumb_path(cthumb)
            if tp.exists():
                ico = QIcon(str(tp))
            else:
                ck = (ckey, 0)
                ico = _LIBRARY_ICON_CACHE.get(ck)
                if ico is None:
                    ico = _render_preview_icon(cfactory())
                    _LIBRARY_ICON_CACHE[ck] = ico
            item = QListWidgetItem(ico, clabel)
            item.setData(Qt.ItemDataRole.UserRole, ckey)
            self._list.addItem(item)

        for key, label, factory in entries:
            self._factories[key] = factory
            if not _matches_builtin(key):
                continue
            ck = (key, 0)
            ico = _LIBRARY_ICON_CACHE.get(ck)
            if ico is None:
                ico = _render_preview_icon(factory())
                _LIBRARY_ICON_CACHE[ck] = ico
            item = QListWidgetItem(ico, label)
            item.setData(Qt.ItemDataRole.UserRole, key)
            self._list.addItem(item)

        # Load saved assets from all folders/subfolders inside library/
        lib_root = get_library_root()
        target_folder_rel = cat_data[len("folder:"):] if cat_data.startswith("folder:") else None
        if cat_data == "all" or target_folder_rel is not None:
            for asset_path in list_all_library_anim_files(lib_root):
                rel_folder = asset_path.parent.relative_to(lib_root).as_posix()
                if target_folder_rel is not None and not (
                    rel_folder == target_folder_rel or rel_folder.startswith(target_folder_rel + "/")
                ):
                    continue
                is_bg = any(k in asset_path.stem.lower() for k in ("bg_", "ground", "ដី"))
                key = f"{'bg_file' if is_bg else 'lib_file'}:{asset_path}"

                def _load_asset(p: Path = asset_path) -> Layer:
                    cdoc = load_project(p)
                    if cdoc.layers:
                        import uuid
                        lyr = cdoc.layers[0]
                        lyr.id = uuid.uuid4().hex[:8]
                        return lyr
                    return VectorLayer(name=p.stem)

                self._factories[key] = _load_asset
                try:
                    mtime_ns = asset_path.stat().st_mtime_ns
                    ck = (key, mtime_ns)
                    ico = _LIBRARY_ICON_CACHE.get(ck)
                    if ico is None:
                        ico = _render_preview_icon(_load_asset())
                        _LIBRARY_ICON_CACHE[ck] = ico
                    group_tag = f"[{rel_folder}] " if rel_folder != "." else ""
                    item = QListWidgetItem(ico, f"{group_tag}{asset_path.stem}")
                    item.setToolTip(str(asset_path))
                    item.setData(Qt.ItemDataRole.UserRole, key)
                    self._list.addItem(item)
                except Exception:
                    continue

        if cat_data == "moho_res_lib":
            from src.core.model.layers import ImageLayer
            moho_lib = Path(__file__).resolve().parents[3] / "assets" / "Resources" / "Support" / "Common" / "Library"
            if moho_lib.is_dir():
                for png in sorted(moho_lib.rglob("*.png"))[:80]:
                    key = f"moho_img:{png}"

                    def _make_img(p: Path = png) -> Layer:
                        return ImageLayer(name=p.stem, image_path=str(p))

                    self._factories[key] = _make_img
                    item = QListWidgetItem(QIcon(str(png)), png.stem)
                    item.setToolTip(str(png))
                    item.setData(Qt.ItemDataRole.UserRole, key)
                    self._list.addItem(item)

    def create_layer_for_key(self, key: str) -> Layer | None:
        factory = self._factories.get(key)
        return factory() if factory is not None else None

    def _add_selected(self, edit_after: bool = False) -> None:
        item = self._list.currentItem()
        if item is None:
            return
        key = str(item.data(Qt.ItemDataRole.UserRole) or "")
        layer = self.create_layer_for_key(key)
        if layer is None:
            return
        own_tx = self._state.begin_undo_transaction(f"Add Library Asset: {layer.name}")
        if key.startswith("bg_"):
            self._state.doc.layers.insert(0, layer)
        else:
            self._state._insert_layer_at_active(layer, allow_into_container=False)
        self._state.selected_layer_id = layer.id
        self._state.selected_layer_ids = [layer.id]
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.document_changed.emit()
        self._state.selection_changed.emit()
        self._state.scene_dirty.emit()
        if edit_after:
            from src.core.model.layers import BoneLayer
            if isinstance(layer, BoneLayer):
                from src.ui.dialogs.character_editor_dialog import CharacterEditorDialog
                CharacterEditorDialog(layer, self._state, self).exec()

    def _open_context_menu(self, pos: QPoint) -> None:
        item = self._list.itemAt(pos)
        if item is None:
            return
        self._list.setCurrentItem(item)
        key = str(item.data(Qt.ItemDataRole.UserRole) or "")
        menu = QMenu(self)
        menu.addAction("Add to Scene", lambda: self._add_selected(edit_after=False))
        if key.startswith("char_"):
            menu.addAction("Add & Edit Character Bones...", lambda: self._add_selected(edit_after=True))
        menu.exec(self._list.viewport().mapToGlobal(pos))
