"""Tool usage hint strings and bottom single-line ToolHintBar widget."""
from __future__ import annotations

from PySide6.QtWidgets import QLabel, QWidget

from src.core.model.types import ToolType
from src.state.studio_state import StudioState

TOOL_DISPLAY_NAMES: dict[ToolType, str] = {
    ToolType.SELECT: "Select Points",
    ToolType.TRANSFORM_POINTS: "Transform Points",
    ToolType.PEN: "Add Point / Pen",
    ToolType.CURVATURE: "Curvature",
    ToolType.BRUSH: "Freehand Brush",
    ToolType.DRAW_SHAPE: "Draw Shape",
    ToolType.RECTANGLE: "Rectangle",
    ToolType.ELLIPSE: "Ellipse",
    ToolType.SHAPE_BUILDER: "Shape Builder",
    ToolType.BLOB_BRUSH: "Blob Brush",
    ToolType.SCATTER_BRUSH: "Scatter Brush",
    ToolType.ERASER: "Eraser",
    ToolType.POINT_REDUCTION: "Point Reduction",
    ToolType.DELETE_EDGE: "Delete Edge",
    ToolType.MAGNET: "Magnet",
    ToolType.PERSPECTIVE_POINTS: "Perspective Points",
    ToolType.SHEAR_POINTS: "Shear Points",
    ToolType.BEND_POINTS: "Bend Points",
    ToolType.NOISE: "Noise",
    ToolType.TEXT: "Text",
    ToolType.SELECT_SHAPE: "Select Shape",
    ToolType.CREATE_SHAPE: "Create Shape",
    ToolType.PAINT_BUCKET: "Paint Bucket",
    ToolType.DELETE_SHAPE: "Delete Shape",
    ToolType.LINE_WIDTH: "Line Width",
    ToolType.HIDE_EDGE: "Hide Edge",
    ToolType.STROKE_EXPOSURE: "Stroke Exposure",
    ToolType.CURVE_PROFILE: "Curve Profile",
    ToolType.COLOR_POINTS: "Color Points",
    ToolType.GRADIENT: "Gradient",
    ToolType.EYEDROPPER: "Eyedropper",
    ToolType.SELECT_BONE: "Select Bone",
    ToolType.ADD_BONE: "Add Bone",
    ToolType.POSE_BONE: "Transform Bone",
    ToolType.IK_POSE: "Manipulate Bones",
    ToolType.REPARENT_BONE: "Reparent Bone",
    ToolType.BONE_STRENGTH: "Bone Strength",
    ToolType.SKETCH_BONES: "Sketch Bones",
    ToolType.OFFSET_BONE: "Offset Bone",
    ToolType.BIND_POINTS: "Bind Points",
    ToolType.FORCE: "Force",
    ToolType.CROP_IMAGE: "Crop Image",
    ToolType.MAGIC_WAND: "Magic Wand",
    ToolType.IMAGE_MASK: "Layer Mask",
    ToolType.PUPPET_WARP: "Puppet Warp",
    ToolType.PARTICLE_TOOL: "Particle Layer",
    ToolType.AUDIO_VISUALIZER: "Audio Visualizer",
    ToolType.LIGHT: "Spotlight",
    ToolType.WIND_FIELD: "Wind Field",
    ToolType.TRANSFORM: "Transform Layer",
    ToolType.SET_ORIGIN: "Set Origin",
    ToolType.ROTATE_LAYER_XY: "Rotate Layer XY",
    ToolType.SHEAR_LAYER: "Shear Layer",
    ToolType.FOLLOW_PATH: "Follow Path",
    ToolType.MOTION_PATH: "Motion Path",
    ToolType.MOTION_ADD_POINT: "Add Motion Point",
    ToolType.MOTION_SPACING: "Motion Spacing",
    ToolType.CAMERA: "Track Camera",
    ToolType.ZOOM_CAMERA: "Zoom Camera",
    ToolType.ROLL_CAMERA: "Roll Camera",
    ToolType.PANTILT_CAMERA: "Pan/Tilt Camera",
    ToolType.ORBIT_CAMERA: "3D Orbit Camera",
    ToolType.DOLLY_CAMERA: "Dolly Camera",
    ToolType.FOCUS_CAMERA: "Focus Camera",
    ToolType.FLY_CAMERA: "3D Fly Camera",
    ToolType.SCENE3D_SELECT: "3D Move / Depth",
    ToolType.SCENE3D_ADD_MESH: "Add 3D Mesh",
    ToolType.SCENE3D_EXTRUDE: "Extrude 3D",
    ToolType.SCENE3D_ROTATE: "3D Rotate",
    ToolType.SCENE3D_ORBIT: "3D Orbit",
    ToolType.HAND: "Pan Workspace",
    ToolType.ZOOM_WORKSPACE: "Zoom Workspace",
    ToolType.ROTATE_WORKSPACE: "Rotate Workspace",
    ToolType.ORBIT_WORKSPACE: "Orbit Workspace",
    ToolType.PANTILT_WORKSPACE: "Pan/Tilt Workspace",
}


def get_tool_display_name(tool: ToolType) -> str:
    """Return human-readable toolbar/option-bar display name for *tool*."""
    return TOOL_DISPLAY_NAMES.get(tool, tool.value.replace("_", " ").title())


TOOL_USAGE_HINTS: dict[ToolType, str] = {
    ToolType.SELECT: "Select points by clicking or dragging a selection box / lasso (hold <Shift> to add, <Alt> to subtract)  [G]",
    ToolType.TRANSFORM_POINTS: "Drag selected points to move, drag handles to scale or rotate (hold <Shift> to constrain)  [T]",
    ToolType.PEN: "Click to add & connect points, drag to curve, double-click or press <Enter> to finish  [A]",
    ToolType.CURVATURE: "Drag side to side to adjust the curvature through the selected points (hold <ctrl/cmd> to select points)  [C]",
    ToolType.BRUSH: "Freehand Brush (Shift=Straight line, Alt+Drag=Resize, Ctrl=Erase, [ / ]=Size)  [F]",
    ToolType.DRAW_SHAPE: "Click and drag to draw shapes (hold <Shift> for uniform proportions, <Alt> from center)  [E]",
    ToolType.RECTANGLE: "Click and drag to draw a rectangle (hold <Shift> for square, <Alt> from center)",
    ToolType.ELLIPSE: "Click and drag to draw an ellipse (hold <Shift> for circle, <Alt> from center)",
    ToolType.SHAPE_BUILDER: "Drag across overlapping shapes to merge them (hold <Alt>+Drag to subtract/erase regions)",
    ToolType.BLOB_BRUSH: "Blob Brush (Auto-Merge same fill, Shift=Straight, Alt+Drag=Resize, Ctrl=Erase)  [Shift+B]",
    ToolType.SCATTER_BRUSH: "Drag on canvas to scatter Clipboard, Grass, or Rice clumps",
    ToolType.ERASER: "Drag over strokes or fills to erase vector paths  [Shift+E]",
    ToolType.POINT_REDUCTION: "Drag over dense vector curves to simplify and reduce point count",
    ToolType.DELETE_EDGE: "Click on a segment between two points to delete that edge  [D]",
    ToolType.MAGNET: "Click and drag to pull or push nearby points within the magnet radius  [X]",
    ToolType.PERSPECTIVE_POINTS: "Drag corner handles to apply 3D perspective warp to selected points",
    ToolType.SHEAR_POINTS: "Drag handles to skew/shear selected points horizontally or vertically",
    ToolType.BEND_POINTS: "Click and drag to bend selected vector points along a smooth arc",
    ToolType.NOISE: "Click and drag to add organic jitter/noise to selected vector points",
    ToolType.TEXT: "Click on the Stage to create or edit Khmer / English text layers",
    ToolType.SELECT_SHAPE: "Click on a shape to select it (↑/↓ reorder shape, Shift+↑/↓ to top/bottom, <Shift> multi-select, <Alt> deselect)  [Q]",
    ToolType.CREATE_SHAPE: "Select closed points, then click Create Shape or press <Space> to fill & stroke  [U]",
    ToolType.PAINT_BUCKET: "Click inside any closed vector region to fill it with the active style  [K]",
    ToolType.DELETE_SHAPE: "Click on any filled shape to remove its Fill and Stroke",
    ToolType.LINE_WIDTH: "Drag left/right or up/down to adjust line width on selected points (hold Ctrl + drag to lasso-select points)  [W]",
    ToolType.HIDE_EDGE: "Click on a curve segment to hide or show its outline stroke  [Shift+H]",
    ToolType.STROKE_EXPOSURE: "Drag left/right along a curve to trim and animate stroke start/end exposure",
    ToolType.CURVE_PROFILE: "Click and drag to apply a variable width profile along a vector curve",
    ToolType.COLOR_POINTS: "Click points to tint local vertex color and rim-lighting",
    ToolType.GRADIENT: "Drag on canvas to set gradient line/circle; click line to add color stops, double-click stop to change color/transparency",
    ToolType.EYEDROPPER: "Click any shape on the Stage to sample its Fill/Stroke color & width  [I]",
    ToolType.SELECT_BONE: "Click or drag box/lasso to select bones (hold <Ctrl>+Drag to draw Lasso, <Shift> to multi-select)  [B]",
    ToolType.ADD_BONE: "Click and drag from parent bone to create a new child bone (click once for Pin Bone)  [A]",
    ToolType.POSE_BONE: "Drag a bone to rotate, drag its tip to scale, or drag base to translate  [T]",
    ToolType.IK_POSE: "Manipulate a group of bones (using inverse kinematics) (hold <Alt> to rotate a single bone)  [Z]",
    ToolType.FORCE: "Drag on canvas to adjust Wind direction & strength (hold <Shift> to constrain angle)",
    ToolType.REPARENT_BONE: "Click a child bone and drag to a new parent bone (click empty space to unparent)  [P]",
    ToolType.BONE_STRENGTH: "Drag left/right on bone(s) to resize strength • Drag/Ctrl+Drag to Lasso-select multiple • Shift+Click to toggle  [S]",
    ToolType.SKETCH_BONES: "Drag to sketch new bones or pose a selected chain (hold <alt> to select a bone)",
    ToolType.OFFSET_BONE: "At Frame 0, drag a bone to offset its rest position for clean rigging",
    ToolType.BIND_POINTS: "Select a bone, click/lasso vector points, then press <Space> or click Bind Points  [I]",
    ToolType.TRANSFORM: "Drag inside box to move layer, drag handles to scale or rotate (hold <Shift> to constrain)  [M]",
    ToolType.SET_ORIGIN: "Click on the Stage to set the layer's rotation/scale pivot origin  [O]",
    ToolType.ROTATE_LAYER_XY: "Drag horizontally/vertically to rotate the layer in 3D X/Y space",
    ToolType.SHEAR_LAYER: "Drag on the Stage to skew/shear the entire layer",
    ToolType.FOLLOW_PATH: "Click on a Vector Path to attach and animate this layer along the curve",
    ToolType.MOTION_PATH: "Drag box or <Shift>+Click 'x' to multi-select (<Delete> remove, <+> add frame), click path to add keyframe, drag to curve",
    ToolType.MOTION_ADD_POINT: "Click any 'x' on the Motion Path to create a new keyframe point and drag it smoothly",
    ToolType.MOTION_SPACING: "Drag any 'x' along the Motion Path to slide timing spacing (dense start / wide end) without changing the curve shape",
    ToolType.CROP_IMAGE: "Drag the cropping handles around the selected image layer to crop it  [C]",
    ToolType.MAGIC_WAND: "Click on a background color to remove it (adjust Tolerance, Feather & Contiguous above)",
    ToolType.IMAGE_MASK: "Layer Mask / Soft Eraser Brush — Paint to soft-erase ANY layer (hold <Alt> or switch to Restore to paint back)",
    ToolType.PUPPET_WARP: "Puppet Warp (Mesh Pin) — Auto-creates a Puppet Mesh layer above the image for Bones; click mesh to drop/drag Pins or switch to Bind Points [I]",
    ToolType.PARTICLE_TOOL: "Toggle particle emission on/off or adjust Particle Options above",
    ToolType.AUDIO_VISUALIZER: "Audio Spectrum / Visualizer — Select a song and customize radial/bar spectrum settings",
    ToolType.LIGHT: "Spotlight — Drag on stage to move light position (hold <Shift>+Drag to aim direction & resize radius)",
    ToolType.WIND_FIELD: "Wind Field (ខ្យល់) — Click/drag on stage to create or aim a Wind Layer (<Ctrl>+Drag: Move, <Alt>+Drag: Radius)",
    ToolType.CAMERA: "Click and drag to pan the camera X/Y position (hold <Shift> to constrain)  [4]",
    ToolType.ZOOM_CAMERA: "Click and drag up/down to zoom the camera lens in or out  [5]",
    ToolType.ROLL_CAMERA: "Click and drag to roll/rotate the camera view  [6]",
    ToolType.PANTILT_CAMERA: "Click and drag to pan and tilt the camera in 3D space  [7]",
    ToolType.ORBIT_CAMERA: "Click and drag to freely orbit the 3D camera (<Shift>+Drag: Pan, <Alt>+Drag: Zoom)  [8]",
    ToolType.DOLLY_CAMERA: "Click and drag up/down to dolly the 3D camera in/out (<Shift>+Drag: Strafe X/Y)",
    ToolType.FOCUS_CAMERA: "Click any layer to center & frame the 3D camera on it; drag to orbit around it",
    ToolType.FLY_CAMERA: "3D Fly Camera: Drag up/down to fly forward/back, left/right to turn (<Shift>+Drag: Elevate/Strafe)",
    ToolType.HAND: "Click and drag to pan the workspace view (or hold <Space>+Drag anytime)  [H]",
    ToolType.ZOOM_WORKSPACE: "Click and drag up/down to zoom the workspace view (or use Mouse Wheel)",
    ToolType.ROTATE_WORKSPACE: "Click and drag to rotate the workspace canvas view",
    ToolType.ORBIT_WORKSPACE: "Click and drag to orbit the workspace in 3D space  [9]",
    ToolType.PANTILT_WORKSPACE: "Click and drag to 3D pan/tilt the workspace preview only (does not move or keyframe the Camera)",
    ToolType.SCENE3D_SELECT: "3D Move / Depth: Drag layer X/Y on Stage (<Shift>+Drag up/down for 3D Z Depth)",
    ToolType.SCENE3D_ADD_MESH: "Add 3D Mesh: Choose 3D primitive above and click on the Stage to place a live 3D MeshLayer",
    ToolType.SCENE3D_EXTRUDE: "Extrude 3D: Drag up/down on a Vector Layer to set live 3D extrusion depth, or convert to Mesh3D",
    ToolType.SCENE3D_ROTATE: "3D Rotate: Drag horizontally/vertically to rotate 3D Yaw/Pitch (<Alt>+Drag: Scale)",
    ToolType.SCENE3D_ORBIT: "3D Orbit: Drag anywhere on Stage to orbit 360° around 2D & 3D layers together",
}


class ToolHintBar(QLabel):
    """Moho-style single-line usage & shortcut hint bar directly below ToolOptionsBar."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self.setFixedHeight(22)
        self.apply_theme_styles()
        self._state.tool_changed.connect(self._update_hint)
        self._update_hint(self._state.active_tool)

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        bg = "#F1F5F9" if light else "#14171D"
        fg = "#475569" if light else "#8592A6"
        bdr = "#CBD5E1" if light else "#282E3A"
        self.setStyleSheet(
            "QLabel {"
            f"  background-color: {bg};"
            f"  color: {fg};"
            f"  border-bottom: 1px solid {bdr};"
            "  padding: 0px 8px;"
            "  font-size: 10px;"
            "}"
        )

    def _update_hint(self, tool: ToolType) -> None:
        self.setText(TOOL_USAGE_HINTS.get(tool, f"{tool.value.replace('_', ' ').title()} Tool"))
