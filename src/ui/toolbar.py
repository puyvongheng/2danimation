from __future__ import annotations

from PySide6.QtCore import QMimeData, QPoint, QRect, QSize, Qt
from PySide6.QtGui import QColor, QCursor, QDrag, QLinearGradient, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from src.core.model.types import ToolType
from src.state.studio_state import StudioState
from src.ui.components.color_swatch import DraggableColorButton
from src.ui.components.color_widget import IllustratorColorWidget
from src.ui.components.dropdown import FlyoutItem
from src.ui.components.icon_button import ToolButton
from src.ui.icons import make_action_icon, make_tool_icon


class ToolbarPanel(QWidget):
    """Flexible, scrollable icon toolbar that reflows columns when resized."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._buttons: dict[ToolType, QPushButton] = {}
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._cols = 2
        self.setMinimumWidth(42)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setObjectName("ModernToolPalette")
        self._scroll = scroll
        content = QWidget()
        self._content = content
        self._grid = QGridLayout(content)
        self._grid.setContentsMargins(2, 2, 2, 4)
        self._grid.setSpacing(2)
        self._grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        scroll.setWidget(content)
        outer.addWidget(scroll)

        def _flyout_for(tool: ToolType) -> list[FlyoutItem]:
            def _shape(kind: str):
                def _run():
                    self._state.draw_shape_kind = kind
                    self._state.set_tool(ToolType.DRAW_SHAPE)
                return _run

            if tool in (ToolType.DRAW_SHAPE, ToolType.RECTANGLE):
                return [
                    FlyoutItem("Rectangle Tool", "(E)", make_tool_icon(ToolType.RECTANGLE), _shape("rectangle")),
                    FlyoutItem("Ellipse / Oval Tool", "", make_tool_icon(ToolType.ELLIPSE), _shape("ellipse")),
                    FlyoutItem("Polygon Tool (ពហុកោណ)", "", make_tool_icon(ToolType.DRAW_SHAPE), _shape("polygon")),
                    FlyoutItem("Star Tool (ផ្កាយ)", "", make_tool_icon(ToolType.DRAW_SHAPE), _shape("star")),
                    FlyoutItem("Triangle Tool", "", make_tool_icon(ToolType.DRAW_SHAPE), _shape("triangle")),
                    FlyoutItem("Arrow Tool", "", make_tool_icon(ToolType.DRAW_SHAPE), _shape("arrow")),
                    FlyoutItem("Line Segment Tool", "(\\)", make_tool_icon(ToolType.PEN), _shape("line")),
                ]
            if tool == ToolType.SELECT:
                return [
                    FlyoutItem("Select Points (Box / Lasso)", "(G)", make_tool_icon(ToolType.SELECT), lambda: self._state.set_tool(ToolType.SELECT)),
                    FlyoutItem("Transform Points", "(T)", make_tool_icon(ToolType.TRANSFORM_POINTS), lambda: self._state.set_tool(ToolType.TRANSFORM_POINTS)),
                    FlyoutItem("Shape Builder Tool (បូក/កាត់រាង)", "(Shift+M)", make_tool_icon(ToolType.SHAPE_BUILDER), lambda: self._state.set_tool(ToolType.SHAPE_BUILDER)),
                ]
            if tool == ToolType.PEN:
                return [
                    FlyoutItem("Pen / Add Point Tool", "(A)", make_tool_icon(ToolType.PEN), lambda: self._state.set_tool(ToolType.PEN)),
                    FlyoutItem("Curvature Tool", "(C)", make_tool_icon(ToolType.CURVATURE), lambda: self._state.set_tool(ToolType.CURVATURE)),
                ]
            if tool == ToolType.BRUSH:
                return [
                    FlyoutItem("Freehand Brush Tool", "(F)", make_tool_icon(ToolType.BRUSH), lambda: self._state.set_tool(ToolType.BRUSH)),
                    FlyoutItem("Blob Brush Tool", "(Shift+B)", make_tool_icon(ToolType.BLOB_BRUSH), lambda: self._state.set_tool(ToolType.BLOB_BRUSH)),
                    FlyoutItem("Scatter Brush Tool", "", make_tool_icon(ToolType.SCATTER_BRUSH), lambda: self._state.set_tool(ToolType.SCATTER_BRUSH)),
                ]
            if tool in (ToolType.CROP_IMAGE, ToolType.IMAGE_MASK, ToolType.MAGIC_WAND):
                return [
                    FlyoutItem("Magic Wand Cutout (PS)", "", make_tool_icon(ToolType.MAGIC_WAND), lambda: self._state.set_tool(ToolType.MAGIC_WAND)),
                    FlyoutItem("Auto Remove Background (1-Click)", "", make_tool_icon(ToolType.MAGIC_WAND), lambda: self._state.remove_image_background()),
                    FlyoutItem("Crop Image", "", make_tool_icon(ToolType.CROP_IMAGE), lambda: self._state.set_tool(ToolType.CROP_IMAGE)),
                    FlyoutItem("Layer Mask / Soft Eraser Brush", "", make_tool_icon(ToolType.IMAGE_MASK), lambda: self._state.set_tool(ToolType.IMAGE_MASK)),
                ]
            if tool == ToolType.LINE_WIDTH:
                return [
                    FlyoutItem("Line Width Tool", "(W)", make_tool_icon(ToolType.LINE_WIDTH), lambda: self._state.set_tool(ToolType.LINE_WIDTH)),
                    FlyoutItem("Offset Path / Sticker Outline (+12px)", "", make_tool_icon(ToolType.DRAW_SHAPE), lambda: self._state.offset_selected_path(12.0, True)),
                    FlyoutItem("Copy Style", "(Ctrl+Alt+C)", make_action_icon("copy_style"), lambda: self._state.copy_selected_style()),
                    FlyoutItem("Paste Style", "(Ctrl+Alt+V)", make_action_icon("paste_style"), lambda: self._state.paste_style_to_selected()),
                ]
            if tool == ToolType.ERASER:
                return [
                    FlyoutItem("Eraser Tool", "(Shift+E)", make_tool_icon(ToolType.ERASER), lambda: self._state.set_tool(ToolType.ERASER)),
                    FlyoutItem("Scissors Tool", "(C)", make_tool_icon(ToolType.DELETE_EDGE), lambda: self._state.set_tool(ToolType.DELETE_EDGE)),
                    FlyoutItem("Knife / Simplify", "", make_tool_icon(ToolType.POINT_REDUCTION), lambda: self._state.set_tool(ToolType.POINT_REDUCTION)),
                    FlyoutItem("Split Curve", "", make_tool_icon(ToolType.CURVATURE), self._state.split_curve_on_selected_layer),
                    FlyoutItem("Subtract Front Cut", "", make_tool_icon(ToolType.ERASER), lambda: self._state.boolean_merge_selected_layer("subtract")),
                ]
            if tool == ToolType.TRANSFORM:
                return [
                    FlyoutItem("Rotate Tool", "(R)", make_tool_icon(ToolType.TRANSFORM), lambda: self._state.set_tool(ToolType.TRANSFORM)),
                    FlyoutItem("Reflect / Pivot Tool", "(O)", make_tool_icon(ToolType.SET_ORIGIN), lambda: self._state.set_tool(ToolType.SET_ORIGIN)),
                    FlyoutItem("Flip Horizontal", "", make_action_icon("flip_layer"), lambda: self._state.flip_selected_layer(True)),
                    FlyoutItem("Shear Tool", "", make_tool_icon(ToolType.SHEAR_POINTS), lambda: self._state.set_tool(ToolType.SHEAR_POINTS)),
                    FlyoutItem("Reshape Tool", "", make_tool_icon(ToolType.TRANSFORM_POINTS), lambda: self._state.set_tool(ToolType.TRANSFORM_POINTS)),
                    FlyoutItem("Free Transform Tool", "(E)", make_tool_icon(ToolType.TRANSFORM), lambda: self._state.set_tool(ToolType.TRANSFORM)),
                    FlyoutItem("Puppet Warp Tool (Mesh Pin)", "", make_tool_icon(ToolType.PUPPET_WARP), lambda: self._state.set_tool(ToolType.PUPPET_WARP)),
                ]
            return []

        _TOOL_BTN_STYLE = (
            "QPushButton { background: transparent; border: 1px solid transparent; border-radius: 0px; padding: 0px; margin: 0px; }"
            "QPushButton:hover { background: #222938; border: 1px solid #384357; }"
            "QPushButton:checked { background: #2563EB; border: 1px solid #60A5FA; }"
        )

        def _make_tool_btn(tool: ToolType, tip: str, shortcut: str | None = None) -> QPushButton:
            flyout = _flyout_for(tool)
            btn = ToolButton(tool, self._open_advanced_options, flyout_items=flyout)
            btn.setIcon(make_tool_icon(tool))
            btn.setIconSize(QSize(22, 22))
            btn.setFixedSize(28, 28)
            btn.setStyleSheet(_TOOL_BTN_STYLE)
            extra = "Hold / Right-click for Flyout | Double-click for Options" if flyout else "Double-click / Right-click for Advanced Options"
            btn.setToolTip(f"{tip}\n[{extra}]")
            btn.setCheckable(True)
            if shortcut:
                btn.setShortcut(shortcut)
            btn.clicked.connect(lambda _checked, t=tool: self._on_tool_btn_clicked(t))
            self._group.addButton(btn)
            self._buttons[tool] = btn
            return btn

        self._action_buttons: list[tuple[QPushButton, str]] = []

        def _make_action_btn(icon_key: str, tip: str, slot) -> QPushButton:
            btn = QPushButton()
            btn.setIcon(make_action_icon(icon_key))
            btn.setIconSize(QSize(20, 20))
            btn.setFixedSize(28, 28)
            btn.setStyleSheet(_TOOL_BTN_STYLE)
            btn.setToolTip(tip)
            btn.clicked.connect(slot)
            self._action_buttons.append((btn, icon_key))
            return btn

        def _section_header(title: str, key: str) -> QPushButton:
            from PySide6.QtWidgets import QSizePolicy
            btn = QPushButton(f"▾ {title}")
            btn.setProperty("section_key", key)
            btn.setObjectName("ToolSectionHeader")
            btn.setCheckable(True)
            btn.setChecked(True)
            btn.setMinimumWidth(0)
            btn.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            btn.toggled.connect(lambda checked, b=btn, t=title: (b.setText(f"{'▾' if checked else '▸'} {t}"), self._reflow(self._cols)))
            return btn

        def _make_color_btn(icon_key: str, tip: str, slot, get_color) -> QPushButton:
            btn = DraggableColorButton(get_color)
            btn.setIcon(make_action_icon(icon_key))
            btn.setIconSize(QSize(20, 20))
            btn.setFixedSize(28, 28)
            btn.setStyleSheet(_TOOL_BTN_STYLE)
            btn.setToolTip(f"{tip}\n[Click to pick color | Drag onto Canvas shape to apply]")
            btn.clicked.connect(slot)
            return btn

        self._fill_btn = None
        self._stroke_btn = _make_color_btn("stroke", "Stroke Color", self._pick_stroke, lambda: self._state.active_stroke_color)
        self._sync_color_buttons()

        self._sections: list[tuple[QLabel, list[QWidget]]] = [
            (_section_header("Draw", "draw"), [
                _make_tool_btn(ToolType.SELECT, "Select Points (G) — Click or drag Lasso to select points", "G"),
                _make_tool_btn(ToolType.TRANSFORM_POINTS, "Transform Points (T) — Move, Scale, Rotate selected points"),
                _make_tool_btn(ToolType.PEN, "Add Point / Pen (A) — Click to add & connect points"),
                _make_tool_btn(ToolType.CURVATURE, "Curvature (C) — Drag point to Smooth or Peak curve", "C"),
                _make_tool_btn(ToolType.BRUSH, "Freehand Brush (F) — Draw freehand strokes (Stylus pressure)", "F"),
                _make_tool_btn(ToolType.DRAW_SHAPE, "Draw Shape (E) — Rectangle, Ellipse, Polygon, Star, Triangle, Arrow, Line", "E"),
                _make_tool_btn(ToolType.SHAPE_BUILDER, "Shape Builder (Shift+M) — Drag across overlapping shapes to Combine, Alt+Click to Subtract", "Shift+M"),
                _make_tool_btn(ToolType.BLOB_BRUSH, "Blob Brush (Shift+B) — Paint thick filled shapes", "Shift+B"),
                _make_tool_btn(ToolType.SCATTER_BRUSH, "Scatter Brush — Paint scattered grass/rice/clipboard shapes along stroke"),
                _make_tool_btn(ToolType.ERASER, "Eraser (Shift+E) — Erase vector fills or cut segments", "Shift+E"),
                _make_tool_btn(ToolType.POINT_REDUCTION, "Point Reduction — Drag over dense points to simplify"),
                _make_tool_btn(ToolType.DELETE_EDGE, "Delete Edge (D) — Click segment to delete edge", "D"),
                _make_tool_btn(ToolType.MAGNET, "Magnet (X) — Pull/push multiple points in radius", "X"),
                _make_tool_btn(ToolType.PERSPECTIVE_POINTS, "Perspective Points — 3D corner perspective warp"),
                _make_tool_btn(ToolType.SHEAR_POINTS, "Shear Points — Skew points horizontally/vertically"),
                _make_tool_btn(ToolType.BEND_POINTS, "Bend Points — Bend vector points in an arc"),
                _make_tool_btn(ToolType.NOISE, "Noise — Jitter/roughen vector lines and points"),
            ]),
            (_section_header("Text & Motion", "text"), [
                _make_tool_btn(ToolType.TEXT, "Text Tool (T) — Click on Stage to add Khmer / English Text"),
                _make_action_btn("text_styles_18", "Video Text Styles (18) — 3D Gold, Neon, CapCut Box, Comic, Glass, Chrome...", lambda: self._open_text_styles_dialog(0)),
                _make_action_btn("text_motions_12", "Live Pop-In Motions (16) — Elastic, Pop Bounce, Slam, Whip, Flip 3D, Spin...", lambda: self._open_text_styles_dialog(1)),
                _make_action_btn("object_motion_presets", "100 Studio Motions Library (1–100) — Entrances, Exits, Camera, Cartoon, Particles, Weather, Glitch, Loops, UI", lambda: self._open_text_styles_dialog(2)),
            ]),
            (_section_header("Fill", "fill"), [
                _make_tool_btn(ToolType.SELECT_SHAPE, "Select Shape (Q) — Click shape to select Fill/Stroke", "Q"),
                _make_tool_btn(ToolType.CREATE_SHAPE, "Create Shape (U) — Convert selected path into filled shape", "U"),
                _make_tool_btn(ToolType.PAINT_BUCKET, "Paint Bucket (K) — Fill closed shape immediately", "K"),
                _make_tool_btn(ToolType.DELETE_SHAPE, "Delete Shape — Click a shape to remove its fill/stroke"),
                _make_tool_btn(ToolType.LINE_WIDTH, "Line Width (W) — Drag point left/right to resize stroke", "W"),
                _make_tool_btn(ToolType.HIDE_EDGE, "Hide Edge (Shift+H) — Click segment to hide/show outline", "Shift+H"),
                _make_tool_btn(ToolType.STROKE_EXPOSURE, "Stroke Exposure — Drag left/right to animate stroke trim"),
                _make_tool_btn(ToolType.CURVE_PROFILE, "Curve Profile — Apply variable taper/profile along curve"),
                _make_tool_btn(ToolType.COLOR_POINTS, "Color Points — Paint color/rim-light onto Vector points"),
                _make_tool_btn(ToolType.GRADIENT, "Gradient Tool — Drag on canvas for Linear/Radial gradient & add multiple color stops"),
                _make_tool_btn(ToolType.EYEDROPPER, "Eyedropper (I) — Sample Fill/Stroke color & width", "I"),
                self._stroke_btn,
            ]),
            (_section_header("Bone", "bone"), [
                _make_tool_btn(ToolType.SELECT_BONE, "Select Bone (B)", "B"),
                _make_tool_btn(ToolType.ADD_BONE, "Add Bone (A) — Drag to create bone (Click for Pin Bone)", "A"),
                _make_tool_btn(ToolType.POSE_BONE, "Transform Bone (T) — Drag bone to rotate, tip to stretch", "T"),
                _make_tool_btn(ToolType.IK_POSE, "Manipulate Bones (Z) — Drag bone chain with IK", "Z"),
                _make_tool_btn(ToolType.REPARENT_BONE, "Reparent Bone (P) — Drag Child to Parent (or empty space to unparent)", "P"),
                _make_tool_btn(ToolType.BONE_STRENGTH, "Bone Strength (S) — Drag on bone to resize magnetic strength (0..1000)", "S"),
                _make_action_btn("vitruvian_bones", "Vitruvian Bones — Group / switch selected bones", lambda: self._open_bone_constraints()),
                _make_tool_btn(ToolType.SKETCH_BONES, "Sketch Bones — Freehand draw a chain of bones"),
                _make_tool_btn(ToolType.OFFSET_BONE, "Offset Bone — Drag bone at Frame 0 to offset into position on Frame 1+"),
                _make_tool_btn(ToolType.BIND_POINTS, "Bind Points (I) — Click bone to select, click/drag points, Space to bind", "I"),
                _make_action_btn("bone_physics", "Bone Physics — Toggle / configure Bone Dynamics", lambda: self._open_bone_constraints(enable_dynamics=True)),
                _make_tool_btn(ToolType.FORCE, "Force — Wind & Gravity Dynamics (Drag on canvas to adjust Wind Direction & Strength)"),
            ]),
            (_section_header("Special", "special"), [
                _make_tool_btn(ToolType.CROP_IMAGE, "Crop (C) — Drag cropping handles to crop the selected image"),
                _make_tool_btn(ToolType.MAGIC_WAND, "Magic Wand / Auto Remove BG — Click background on Image to cut out cleanly"),
                _make_tool_btn(ToolType.IMAGE_MASK, "Layer Mask / Soft Eraser Brush — Soft-erase or restore ANY layer (Vector, Image, Group, Text) [Hold Alt to restore]"),
                _make_tool_btn(ToolType.PUPPET_WARP, "Puppet Warp (Mesh Pin) — Click mesh to place Pins & drag to straighten or pose body/limbs (Alt+Drag to Rotate)"),
                _make_action_btn("layer_vector", "✨ Image to Vector (Unlimited-SVG) — Convert PNG/JPG image into editable Vector shapes", self._open_unlimited_svg_dialog),
                _make_action_btn("split_image_parts", "✂ Split Image Parts (Connected Components) — បំបែកដុំរូបភាព PNG ដាច់ៗពីគ្នាជា Layer", self._split_selected_image_parts),
                _make_tool_btn(ToolType.PARTICLE_TOOL, "Particle Layer — Turn a particle layer on/off & configure Particle Options"),
                _make_tool_btn(ToolType.AUDIO_VISUALIZER, "Audio Spectrum / Visualizer — Add & configure music rhythm visualizer"),
                _make_tool_btn(ToolType.LIGHT, "💡 Light / Spotlight — 1-Click Campfire, Side-Face & 3D Volumetric Rays (Drag on canvas to aim)"),
                _make_action_btn("fog_smoke", "🌫️ Fog / Smoke Layer (អ័ព្ទ / ផ្សែង) — Add animated volumetric mist & drifting smoke", self._add_fog_smoke_layer),
                _make_tool_btn(ToolType.WIND_FIELD, "Wind Field (ខ្យល់) — Click/drag on stage to place or aim a Wind Layer blowing dynamic bones"),
                _make_action_btn("color_filter", "🎨 Color / Filter — Color LUT, Lightroom Grading, Face Filter & Green Screen", self._open_color_fx_dialog),
                _make_action_btn("video_360_track", "🌐 360° Video Tracker — Track 360° Equirectangular video & ground 2D Cartoon on 3D table plane", self._open_360_tracker_dialog),
            ]),
            (_section_header("Layer", "layer"), [
                _make_tool_btn(ToolType.TRANSFORM, "Transform Layer (M) — Resize / Rotate / Move", "M"),
                _make_tool_btn(ToolType.SET_ORIGIN, "Set Layer Origin / Pivot (O)", "O"),
                _make_tool_btn(ToolType.ROTATE_LAYER_XY, "Rotate Layer XY — 3D rotate layer around X and Y axes"),
                _make_tool_btn(ToolType.SHEAR_LAYER, "Shear Layer — Skew/shear layer along X, Y, Z"),
                _make_tool_btn(ToolType.FOLLOW_PATH, "Follow Path — ចុចលើ Vector Path ដើម្បីឱ្យ Object រត់តាមខ្សែ (ដូច Moho)"),
                _make_tool_btn(ToolType.MOTION_PATH, "Motion Path — Select/delete 'x' frames, move keyframes, curve handles"),
                _make_tool_btn(ToolType.MOTION_ADD_POINT, "Add Motion Keyframe — Click any 'x' on Motion Path to create a point and drag it"),
                _make_tool_btn(ToolType.MOTION_SPACING, "Motion Spacing — រំកិលចំណុច 'x' តាមខ្សែកោង (ញឹកដើម / រង្វើលចុង) ដោយមិនប៉ះពាល់ទ្រង់ទ្រាយខ្សែ"),
                _make_action_btn("flip_layer", "Flip Layer Horizontally (ឆ្វេង-ស្តាំ)", lambda: self._state.flip_selected_layer(True)),
            ]),
            (_section_header("Camera", "camera"), [
                _make_tool_btn(ToolType.CAMERA, "Track Camera (4) — Drag to move camera X/Y", "4"),
                _make_tool_btn(ToolType.ZOOM_CAMERA, "Zoom Camera (5) — Drag up/down to zoom camera", "5"),
                _make_tool_btn(ToolType.ROLL_CAMERA, "Roll Camera (6) — Drag to roll/rotate camera", "6"),
                _make_tool_btn(ToolType.PANTILT_CAMERA, "Pan/Tilt Camera (7) — Drag to 3D pan/tilt camera", "7"),
                _make_tool_btn(ToolType.ORBIT_CAMERA, "3D Orbit Camera (8) — Drag to orbit 3D camera freely (Shift: Pan, Alt: Zoom)", "8"),
                _make_tool_btn(ToolType.DOLLY_CAMERA, "Dolly Camera 3D — Drag up/down to push camera in/out in 3D depth (Shift: Strafe X/Y)"),
                _make_tool_btn(ToolType.FOCUS_CAMERA, "Focus / Frame Camera — Click any layer to center & frame it in 3D, drag to orbit"),
                _make_tool_btn(ToolType.FLY_CAMERA, "3D Fly Camera — Drag up/down to fly forward/back, left/right to turn (Shift: Elevate/Strafe)"),
            ]),
            (_section_header("3D", "scene3d"), [
                _make_tool_btn(ToolType.SCENE3D_SELECT, "3D Move / Depth — Drag layer X/Y on canvas (Shift+Drag: Z Depth)"),
                _make_tool_btn(ToolType.SCENE3D_ADD_MESH, "Add 3D Mesh — Click canvas to place a live 3D Mesh (Cube, House, Tree, Sphere...)"),
                _make_tool_btn(ToolType.SCENE3D_EXTRUDE, "Extrude 3D — Drag up/down on Vector layer to extrude live 3D depth"),
                _make_tool_btn(ToolType.SCENE3D_ROTATE, "3D Rotate / Scale — Drag horizontally/vertically to rotate 3D Yaw/Pitch (Alt: Scale)"),
                _make_tool_btn(ToolType.SCENE3D_ORBIT, "3D Orbit View — Free 360° Moho Pro 3D workspace orbit"),
            ]),
            (_section_header("Workspace", "workspace"), [
                _make_tool_btn(ToolType.HAND, "Pan Workspace (H) — Drag to pan canvas", "H"),
                _make_tool_btn(ToolType.ZOOM_WORKSPACE, "Zoom Workspace — Drag to zoom canvas view"),
                _make_tool_btn(ToolType.ROTATE_WORKSPACE, "Rotate Workspace — Drag to rotate/fit view"),
                _make_tool_btn(ToolType.ORBIT_WORKSPACE, "Orbit (9) — 3D Orbit Workspace", "9"),
                _make_tool_btn(ToolType.PANTILT_WORKSPACE, "Pan/Tilt Workspace 3D — Drag to 3D pan/tilt workspace view only (does not animate camera)"),
            ]),
        ]

        self._on_tool_changed(self._state.active_tool)
        self._state.selection_changed.connect(self._update_context_visibility)
        self._state.document_changed.connect(self._update_context_visibility)
        self._state.scene_dirty.connect(lambda: self._update_context_visibility() if not self._state.is_playing else None)
        self._last_was_f0 = self._state.current_frame == 0
        self._state.frame_changed.connect(self._on_frame_changed_vis)
        self._state.frame_changed.connect(lambda _f: self._sync_color_buttons())
        self._state.selection_changed.connect(self._update_context_visibility)
        self._state.selection_changed.connect(self._sync_color_buttons)
        self._state.scene_dirty.connect(lambda: self._sync_color_buttons() if not self._state.is_playing else None)
        self._state.tool_changed.connect(self._on_tool_changed)
        self._update_context_visibility()
        self._color_widget = IllustratorColorWidget(self._state, self._sync_color_buttons, self)
        outer.addWidget(self._color_widget, 0, Qt.AlignmentFlag.AlignHCenter)
        self.apply_theme_styles()

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        bg = "#F1F5F9" if light else "#14171D"
        bdr = "#CBD5E1" if light else "#282E3A"
        hdr_bg = "#E2E8F0" if light else "#191D26"
        hdr_fg = "#475569" if light else "#94A3B8"
        hov = "#DBEAFE" if light else "#222938"
        hov_bdr = "#93C5FD" if light else "#384357"
        acc = "#2563EB"
        acc_bdr = "#60A5FA"
        self.setStyleSheet(
            f"QWidget#ModernToolPalette {{ background-color: {bg}; border-right: 1px solid {bdr}; }}"
            f"QScrollArea {{ background-color: {bg}; border: none; }}"
            "QWidget#ModernToolPalette QPushButton { background: transparent; border: 1px solid transparent; border-radius: 0px; padding: 0px; margin: 0px; }"
            f"QWidget#ModernToolPalette QPushButton:hover {{ background: {hov}; border: 1px solid {hov_bdr}; }}"
            f"QWidget#ModernToolPalette QPushButton:checked {{ background: {acc}; border: 1px solid {acc_bdr}; }}"
            f"QWidget#ModernToolPalette QPushButton#ToolSectionHeader {{ background: {hdr_bg}; border: none; border-top: 1px solid {bdr}; border-bottom: 1px solid {bdr}; "
            f"color: {hdr_fg}; font-size: 9px; font-weight: 700; padding: 3px 3px; margin: 2px 0px 1px 0px; text-align: left; border-radius: 0px; }}"
            f"QWidget#ModernToolPalette QPushButton#ToolSectionHeader:hover {{ background: {hov}; color: {acc if light else '#38BDF8'}; }}"
        )
        if hasattr(self, "_content"):
            self._content.setStyleSheet(f"background-color: {bg};")

    def refresh_icons(self) -> None:
        """Reload all tool/action icons so they adapt dynamically to Light or Dark mode."""
        from src.ui.icons import make_action_icon, make_tool_icon
        for tool, btn in self._buttons.items():
            btn.setIcon(make_tool_icon(tool))
        for btn, key in getattr(self, "_action_buttons", []):
            btn.setIcon(make_action_icon(key))
        self.update()

    def _open_bone_constraints(self, enable_dynamics: bool = False) -> None:
        from src.core.model.layers import BoneLayer
        lyr = self._state.get_selected_layer()
        bl = lyr if isinstance(lyr, BoneLayer) else self._state._find_enclosing_bone_layer(self._state.selected_layer_id)
        if bl is None:
            bl = next((l for l in self._state.doc.layers if isinstance(l, BoneLayer)), None)
        if bl is None or not bl.bones:
            return
        bid = self._state.selected_bone_id or bl.bones[0].id
        bone = bl.get_bone(bid)
        if bone is None:
            return
        if enable_dynamics and not bone.dynamics_enabled:
            bone.dynamics_enabled = True
            self._state.scene_dirty.emit()
        from src.ui.dialogs.bone_constraints_dialog import BoneConstraintsDialog
        BoneConstraintsDialog(self._state, bl, bone, self).exec()

    def _viewport(self):
        win = self.window()
        return getattr(win, "viewport", None)

    def _zoom_in(self) -> None:
        vp = self._viewport()
        if vp is not None:
            vp.zoom_in()

    def _zoom_out(self) -> None:
        vp = self._viewport()
        if vp is not None:
            vp.zoom_out()

    def _fit_view(self) -> None:
        vp = self._viewport()
        if vp is not None:
            vp.fit_to_view()

    def _section_visible(self, key: str) -> bool:
        from src.core.model.layers import VectorLayer

        sel = self._state.get_selected_layer()
        if key in ("draw", "fill"):
            return isinstance(sel, VectorLayer)
        if key == "bone":
            return sel is not None and self._state._find_enclosing_bone_layer(sel.id) is not None
        return True

    def _on_frame_changed_vis(self, f: int) -> None:
        is_f0 = (f == 0)
        if is_f0 != self._last_was_f0:
            self._last_was_f0 = is_f0
            if not self._state.is_playing:
                self._update_context_visibility()

    def _update_context_visibility(self) -> None:
        from PySide6.QtWidgets import QGraphicsOpacityEffect
        from src.core.model.layers import BoneLayer, ImageLayer, ParticleLayer, TextLayer, VectorLayer

        fr = self._state.current_frame
        is_f0 = fr == 0
        sel = self._state.get_selected_layer()
        if hasattr(self, "_color_widget"):
            self._color_widget.setVisible(isinstance(sel, (VectorLayer, TextLayer)))
        is_img = isinstance(sel, ImageLayer)
        is_vec = isinstance(sel, VectorLayer)
        is_bone_lyr = isinstance(sel, BoneLayer)
        is_particle = isinstance(sel, ParticleLayer)
        enclosing_bone = self._state._find_enclosing_bone_layer(sel.id) if sel is not None else None
        has_bones = enclosing_bone is not None and len(enclosing_bone.bones) >= 1
        bone_tools = {
            ToolType.SELECT_BONE,
            ToolType.ADD_BONE,
            ToolType.POSE_BONE,
            ToolType.IK_POSE,
            ToolType.REPARENT_BONE,
            ToolType.BONE_STRENGTH,
            ToolType.SKETCH_BONES,
            ToolType.OFFSET_BONE,
            ToolType.FORCE,
        }
        has_sel_bone = bool(self._state.selected_bone_id or getattr(self._state, "selected_bone_ids", None))
        for t, btn in self._buttons.items():
            enabled = True
            if t in bone_tools:
                enabled = (enclosing_bone is not None) and (is_f0 or t not in self._state.FRAME0_ONLY_TOOLS)
                if t == ToolType.ADD_BONE and has_sel_bone:
                    enabled = False
            elif t == ToolType.BIND_POINTS:
                enabled = (
                    has_bones
                    and not is_bone_lyr
                    and is_vec
                    and (is_f0 or t not in self._state.FRAME0_ONLY_TOOLS)
                )
            elif t in self._state.FRAME0_ONLY_TOOLS:
                enabled = is_f0
            elif t == ToolType.CROP_IMAGE:
                enabled = is_img
            elif t == ToolType.PARTICLE_TOOL:
                enabled = is_particle
            btn.setEnabled(enabled)
            if enabled:
                btn.setGraphicsEffect(None)
            else:
                eff = QGraphicsOpacityEffect(btn)
                eff.setOpacity(0.50)
                btn.setGraphicsEffect(eff)
        self._reflow(self._cols)

    def _reflow(self, cols: int) -> None:
        self._cols = max(1, cols)
        while self._grid.count():
            self._grid.takeAt(0)
        row = 0
        for hdr, items in self._sections:
            sec_key = str(hdr.property("section_key") or "")
            sec_vis = self._section_visible(sec_key)
            hdr.setVisible(sec_vis)
            if not sec_vis:
                for w in items:
                    w.setVisible(False)
                continue
            self._grid.addWidget(hdr, row, 0, 1, self._cols + 1)
            row += 1
            expanded = hdr.isChecked() if isinstance(hdr, QPushButton) else True
            col = 0
            for w in items:
                w.setVisible(expanded)
                if expanded:
                    self._grid.addWidget(w, row, col)
                    col += 1
                    if col >= self._cols:
                        col = 0
                        row += 1
            if expanded and col != 0:
                row += 1
        for c in range(self._cols):
            self._grid.setColumnStretch(c, 0)
            self._grid.setColumnMinimumWidth(c, 0)
        self._grid.setColumnStretch(self._cols, 1)
        self._grid.setRowStretch(row + 1, 1)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        new_cols = max(1, (self.width() - 4) // 28)
        if new_cols != self._cols:
            self._reflow(new_cols)

    def _on_tool_changed(self, tool: ToolType) -> None:
        mapped = ToolType.DRAW_SHAPE if tool in (ToolType.RECTANGLE, ToolType.ELLIPSE, ToolType.DRAW_SHAPE) else tool
        if mapped in self._buttons:
            self._buttons[mapped].setChecked(True)
        if mapped == ToolType.DRAW_SHAPE and ToolType.DRAW_SHAPE in self._buttons:
            kind = "ellipse" if tool == ToolType.ELLIPSE else ("rectangle" if tool == ToolType.RECTANGLE else getattr(self._state, "draw_shape_kind", "rectangle"))
            icon_t = ToolType.ELLIPSE if kind == "ellipse" else (ToolType.RECTANGLE if kind == "rectangle" else ToolType.DRAW_SHAPE)
            self._buttons[ToolType.DRAW_SHAPE].setIcon(make_tool_icon(icon_t))

    def _build_advanced_options_dialog(self, tool: ToolType) -> QDialog:
        """Create a tool-specific Advanced Options dialog (Photoshop / Illustrator / Moho style)."""
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Advanced Options — {tool.value.replace('_', ' ').title()}")
        dlg.setMinimumWidth(290)
        vlay = QVBoxLayout(dlg)
        form = QFormLayout()

        if tool in (
            ToolType.BRUSH,
            ToolType.PEN,
            ToolType.RECTANGLE,
            ToolType.ELLIPSE,
            ToolType.DRAW_SHAPE,
            ToolType.BLOB_BRUSH,
            ToolType.ERASER,
            ToolType.POINT_REDUCTION,
            ToolType.CURVATURE,
            ToolType.DELETE_EDGE,
            ToolType.MAGNET,
            ToolType.TRANSFORM_POINTS,
            ToolType.PERSPECTIVE_POINTS,
            ToolType.SHEAR_POINTS,
            ToolType.BEND_POINTS,
            ToolType.NOISE,
            ToolType.LINE_WIDTH,
            ToolType.SELECT_SHAPE,
            ToolType.PAINT_BUCKET,
            ToolType.CREATE_SHAPE,
            ToolType.EYEDROPPER,
            ToolType.HIDE_EDGE,
            ToolType.COLOR_POINTS,
        ):
            from PySide6.QtWidgets import QComboBox, QFileDialog
            from src.ui.icons import get_all_brush_entries
            if tool == ToolType.DRAW_SHAPE:
                from src.core.model.shapes import DRAW_SHAPE_CATALOG
                shape_cb = QComboBox()
                for sid, slbl in [
                    ("rectangle", "Rectangle (ចតុកោណ)"),
                    ("ellipse", "Circle / Ellipse (រង្វង់)"),
                    ("polygon", "Polygon (ពហុកោណ)"),
                    ("triangle", "Triangle (ត្រីកោណ)"),
                    ("star", "Star (ផ្កាយ)"),
                    ("arrow", "Arrow (ព្រួញ)"),
                    ("line", "Line (បន្ទាត់ត្រង់)"),
                ] + [(sid, slbl) for sid, slbl, _cat in DRAW_SHAPE_CATALOG]:
                    shape_cb.addItem(slbl, sid)
                cur_s = shape_cb.findData(getattr(self._state, "draw_shape_kind", "rectangle"))
                if cur_s >= 0:
                    shape_cb.setCurrentIndex(cur_s)
                shape_cb.currentIndexChanged.connect(
                    lambda i: setattr(self._state, "draw_shape_kind", str(shape_cb.itemData(i) or "rectangle"))
                )
                form.addRow("Shape Type:", shape_cb)
            preset_cb = QComboBox()
            preset_cb.setIconSize(QSize(72, 18))

            def _populate_presets() -> None:
                preset_cb.blockSignals(True)
                preset_cb.clear()
                for pid, plbl, picon in get_all_brush_entries(dark_bg=True):
                    preset_cb.addItem(picon, plbl, pid)
                cur_idx = preset_cb.findData(self._state.brush_preset)
                if cur_idx >= 0:
                    preset_cb.setCurrentIndex(cur_idx)
                preset_cb.blockSignals(False)

            _populate_presets()
            preset_cb.currentIndexChanged.connect(lambda i: setattr(self._state, "brush_preset", str(preset_cb.itemData(i) or "ink")))
            form.addRow("Brush Style:", preset_cb)

            def _import_abr_from_dlg() -> None:
                abr_path, _ = QFileDialog.getOpenFileName(
                    dlg,
                    "Import Brush (.abr / .animbrush / .png)",
                    "",
                    "Brush Files (*.abr *.animbrush *.png);;Photoshop Brushes (*.abr);;Shareable Brush (*.animbrush);;PNG (*.png)",
                )
                if abr_path:
                    from src.core.brushes.abr_loader import import_brush_file
                    tips = import_brush_file(abr_path)
                    if tips:
                        self._state.brush_preset = tips[0].preset_id
                        _populate_presets()

            def _create_brush_from_sel_dlg() -> None:
                from PySide6.QtWidgets import QInputDialog
                from src.core.brushes.abr_loader import create_custom_brush
                from src.core.model.layers import ImageLayer, VectorLayer
                from src.engine.renderer import rasterize_layer_to_brush_alpha

                lyr = self._state.get_selected_layer()
                if not isinstance(lyr, (VectorLayer, ImageLayer)):
                    return
                alpha = rasterize_layer_to_brush_alpha(lyr, self._state.selected_path_idx, float(self._state.current_frame))
                if alpha is None or alpha.max() <= 4:
                    return
                bname, ok = QInputDialog.getText(dlg, "Create Brush", "Brush Name:", text=lyr.name)
                if ok and bname.strip():
                    tip = create_custom_brush(bname.strip(), alpha)
                    self._state.brush_preset = tip.preset_id
                    _populate_presets()

            def _export_brush_from_dlg() -> None:
                from src.core.brushes.abr_loader import export_brush_to_file, get_abr_tip

                tip = get_abr_tip(self._state.brush_preset)
                if tip is None:
                    return
                out_p, _ = QFileDialog.getSaveFileName(dlg, "Save Shareable Brush", f"{tip.name}.animbrush", "Shareable Brush (*.animbrush)")
                if out_p:
                    export_brush_to_file(tip.preset_id, out_p)

            mk_brush_btn = QPushButton("+ Create Brush from Selection")
            mk_brush_btn.clicked.connect(_create_brush_from_sel_dlg)
            form.addRow("", mk_brush_btn)
            imp_abr_btn = QPushButton("Import Brush (.abr / .animbrush / .png)...")
            imp_abr_btn.clicked.connect(_import_abr_from_dlg)
            form.addRow("", imp_abr_btn)
            exp_abr_btn = QPushButton("Save / Share Selected Brush...")
            exp_abr_btn.clicked.connect(_export_brush_from_dlg)
            form.addRow("", exp_abr_btn)
            sz = QDoubleSpinBox(); sz.setRange(1.0, 60.0); sz.setValue(self._state.brush_size)
            sz.valueChanged.connect(lambda v: setattr(self._state, "brush_size", v))
            op = QDoubleSpinBox(); op.setRange(0.05, 1.0); op.setSingleStep(0.05); op.setValue(self._state.brush_opacity)
            op.valueChanged.connect(lambda v: setattr(self._state, "brush_opacity", v))
            weld = QCheckBox("Auto-Weld Ends"); weld.setChecked(self._state.brush_auto_weld)
            weld.toggled.connect(lambda c: setattr(self._state, "brush_auto_weld", c))
            taper = QCheckBox("Taper Ends"); taper.setChecked(self._state.brush_taper)
            taper.toggled.connect(lambda c: setattr(self._state, "brush_taper", c))
            smooth_sp = QDoubleSpinBox(); smooth_sp.setRange(0.0, 100.0); smooth_sp.setSingleStep(5.0); smooth_sp.setSuffix("%")
            smooth_sp.setValue(float(getattr(self._state, "brush_smoothing", 40.0)))
            smooth_sp.valueChanged.connect(lambda v: setattr(self._state, "brush_smoothing", float(v)))
            form.addRow("Smoothing (%):", smooth_sp)
            form.addRow("Brush / Stroke Size:", sz)
            form.addRow("Opacity:", op)
            form.addRow(weld, taper)
            vlay.addLayout(form)
            for lbl, fn in [
                ("Unite / Join Shapes (ផ្សារភ្ជាប់)", lambda: self._state.boolean_merge_selected_layer("unite")),
                ("Subtract Front (កាត់ចេញ)", lambda: self._state.boolean_merge_selected_layer("subtract")),
                ("Intersect Shapes", lambda: self._state.boolean_merge_selected_layer("intersect")),
                ("Weld Crossings", self._state.weld_crossings_on_selected_layer),
                ("Split Curve (Subdivide)", self._state.split_curve_on_selected_layer),
                ("Copy Vector Style", self._state.copy_selected_style),
                ("Paste Vector Style", self._state.paste_style_to_selected),
            ]:
                b = QPushButton(lbl); b.clicked.connect(fn); vlay.addWidget(b)
        elif tool in (ToolType.SELECT_BONE, ToolType.ADD_BONE, ToolType.REPARENT_BONE, ToolType.BONE_STRENGTH, ToolType.OFFSET_BONE, ToolType.BIND_POINTS, ToolType.SKETCH_BONES, ToolType.POSE_BONE, ToolType.IK_POSE):
            show_b = QCheckBox("Show Bones on Stage"); show_b.setChecked(self._state.show_bones)
            show_b.toggled.connect(lambda c: (setattr(self._state, "show_bones", c), self._state.scene_dirty.emit()))
            vlay.addWidget(show_b)
            for lbl, fn in [
                ("Auto Flexi-Bind Layer", self._state.auto_bind_selected_layer),
                ("Bind Layer 100% to Bone", self._state.bind_selected_layer_to_bone),
                ("Create Smooth Joint for Bone Pair", self._state.create_smooth_joint),
                ("Make Smart Bone Dial", self._state.make_smart_bone_dial),
                ("Reset Selected Bone", self._state.reset_selected_bone),
                ("Reset All Rigging", self._state.reset_all_rigging),
            ]:
                b = QPushButton(lbl); b.clicked.connect(fn); vlay.addWidget(b)
        elif tool in (ToolType.CAMERA, ToolType.HAND):
            vp = self._viewport()
            row = QHBoxLayout()
            for lbl, mode in [("Track (4)", "track"), ("Roll (6)", "roll"), ("Orbit (7)", "orbit")]:
                b = QPushButton(lbl)
                if vp is not None:
                    b.clicked.connect(lambda _c, m=mode: (setattr(vp, "_camera_submode", m), self._state.set_tool(ToolType.CAMERA)))
                row.addWidget(b)
            vlay.addLayout(row)
            if vp is not None:
                for lbl, fn in [("Reset Camera View", vp.reset_view), ("Fit Stage to View", vp.fit_to_view)]:
                    b = QPushButton(lbl); b.clicked.connect(fn); vlay.addWidget(b)
        else:
            mpath = QCheckBox("Show Motion Path"); mpath.setChecked(self._state.show_motion_path)
            mpath.toggled.connect(lambda c: (setattr(self._state, "show_motion_path", c), self._state.scene_dirty.emit()))
            onion = QCheckBox("Onion Skin"); onion.setChecked(self._state.onion_skin)
            onion.toggled.connect(lambda c: (setattr(self._state, "onion_skin", c), self._state.scene_dirty.emit()))
            vlay.addWidget(mpath); vlay.addWidget(onion)
            for lbl, fn in [
                ("Flip Horizontally", lambda: self._state.flip_selected_layer(True)),
                ("Flip Vertically", lambda: self._state.flip_selected_layer(False)),
                ("Raise Shape Order", lambda: self._state.reorder_selected_shape(1)),
                ("Lower Shape Order", lambda: self._state.reorder_selected_shape(-1)),
            ]:
                b = QPushButton(lbl); b.clicked.connect(fn); vlay.addWidget(b)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(dlg.accept)
        vlay.addWidget(close_btn)
        return dlg

    def _on_tool_btn_clicked(self, tool: ToolType) -> None:
        self._state.set_tool(tool)
        if tool == ToolType.AUDIO_VISUALIZER:
            self._open_audio_visualizer_dialog()
        elif tool == ToolType.LIGHT:
            self._open_light_dialog()

    def _open_light_dialog(self) -> None:
        from src.ui.dialogs.light_dialog import LightDialog
        dlg = getattr(self, "_light_dlg", None)
        if dlg is None:
            dlg = LightDialog(self._state, self.window() or self)
            self._light_dlg = dlg
        dlg.ensure_layer()
        dlg.sync_from_layer()
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _open_360_tracker_dialog(self) -> None:
        from src.ui.dialogs.video_360_tracker_dialog import Video360TrackerDialog
        dlg = Video360TrackerDialog(self._state, self.window() or self)
        dlg.exec()

    def _open_text_styles_dialog(self, initial_tab: int = 0) -> None:
        from src.core.model.layers import TextLayer
        from src.ui.dialogs.text_styles_dialog import TextStylesDialog
        sel = self._state.get_selected_layer()
        dlg = TextStylesDialog(
            self._state,
            sel if isinstance(sel, TextLayer) else None,
            self.window() or self,
            initial_tab=initial_tab,
        )
        dlg.exec()

    def _open_object_motion_presets_dialog(self) -> None:
        self._open_text_styles_dialog(initial_tab=1)

    def _open_unlimited_svg_dialog(self) -> None:
        from src.ui.dialogs.unlimited_svg_dialog import UnlimitedSvgDialog

        UnlimitedSvgDialog(self._state, self.window() or self).exec()

    def _add_fog_smoke_layer(self) -> None:
        from src.core.model.layers import ParticleLayer
        doc = self._state.doc
        lyr = ParticleLayer(
            name="🌫️ Fog / Smoke (អ័ព្ទ-ផ្សែង)",
            particle_preset="fog",
            particle_count=42,
            lifetime=96.0,
            velocity=2.2,
            spread=28.0,
            direction=0.0,
            gravity=-0.04,
            particle_size=24.0,
            color_start="#E2E8F0",
            color_end="#CBD5E1",
            emitter_width=float(doc.width),
            emitter_height=float(doc.height),
        )
        self._state.begin_undo_transaction("Add Fog / Smoke Layer")
        self._state._insert_layer_at_active(lyr, allow_into_container=False)
        self._state.select_layer(lyr.id)
        self._state.commit_undo_transaction()
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()

    def _split_selected_image_parts(self) -> None:
        parts = self._state.split_image_layer_connected_components()
        if not parts:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.information(
                self.window(),
                "Split Image Parts",
                "សូមជ្រើសរើស Image Layer (PNG Transparent) ដែលមានដុំរូបភាពដាច់ៗពីគ្នាជាមុនសិន។",
            )

    def _open_color_fx_dialog(self) -> None:
        from src.ui.dialogs.color_fx_dialog import ColorFxDialog
        dlg = getattr(self, "_color_fx_dlg", None)
        if dlg is None:
            dlg = ColorFxDialog(self._state, self.window() or self)
            self._color_fx_dlg = dlg
        dlg.sync_from_layer()
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _open_audio_visualizer_dialog(self) -> None:
        from src.core.model.layers import AudioVisualizerLayer
        from src.ui.dialogs.audio_visualizer_dialog import AudioVisualizerDialog
        lyr = self._state.get_selected_layer()
        if not isinstance(lyr, AudioVisualizerLayer):
            lyr = next((l for l in self._state.doc.layers if isinstance(l, AudioVisualizerLayer)), None)
        if lyr is None:
            lyr = self._state.add_layer("audio_visualizer")
        else:
            self._state.select_layer(lyr.id)
        if isinstance(lyr, AudioVisualizerLayer):
            AudioVisualizerDialog(self._state, lyr, self).exec()

    def _open_advanced_options(self, tool: ToolType) -> None:
        self._state.set_tool(tool)
        if tool == ToolType.AUDIO_VISUALIZER:
            self._open_audio_visualizer_dialog()
            return
        if tool == ToolType.LIGHT:
            self._open_light_dialog()
            return
        dlg = self._build_advanced_options_dialog(tool)
        dlg.move(QCursor.pos())
        dlg.exec()

    def _pick_fill(self) -> None:
        from src.ui.components.color_widget import pick_color_with_alpha
        hx = pick_color_with_alpha(self._state.active_fill_color, self, "Fill Color")
        if hx is not None:
            self._state.apply_color_to_selection(hx, target="fill")
            self._sync_color_buttons()

    def _pick_stroke(self) -> None:
        from src.ui.components.color_widget import pick_color_with_alpha
        hx = pick_color_with_alpha(self._state.active_stroke_color, self, "Stroke Color")
        if hx is not None:
            self._state.apply_color_to_selection(hx, target="stroke")
            self._sync_color_buttons()

    def _sync_color_buttons(self) -> None:
        fill_col = self._state.active_fill_color
        stroke_col = self._state.active_stroke_color
        lyr = self._state.get_selected_layer()
        from src.core.model.layers import VectorLayer
        if isinstance(lyr, VectorLayer) and lyr.paths:
            from src.core.interpolation.evaluator import evaluate_track
            pidx = self._state.selected_path_idx
            vp = lyr.paths[pidx] if pidx is not None and 0 <= pidx < len(lyr.paths) else lyr.paths[-1]
            fr = float(self._state.current_frame)
            fc_tr = lyr.point_tracks.get(f"{vp.id}:fill_color")
            sc_tr = lyr.point_tracks.get(f"{vp.id}:stroke_color")
            fill_col = str(evaluate_track(fc_tr, fr)) if fc_tr is not None else vp.style.fill_color
            stroke_col = str(evaluate_track(sc_tr, fr)) if sc_tr is not None else vp.style.stroke_color
        if self._fill_btn is not None:
            self._fill_btn.setStyleSheet(
                f"background-color: {fill_col}; padding: 0px;"
            )
        if self._stroke_btn is not None:
            self._stroke_btn.setStyleSheet(
                f"border: 3px solid {stroke_col}; padding: 0px;"
            )
        if hasattr(self, "_color_widget"):
            self._color_widget.update()
