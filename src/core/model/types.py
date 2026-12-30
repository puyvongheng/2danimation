from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class LayerType(str, Enum):
    VECTOR = "vector"
    IMAGE = "image"
    VIDEO = "video"
    SUBTITLE = "subtitle"
    BONE = "bone"
    GROUP = "group"
    SWITCH = "switch"
    PARTICLE = "particle"
    MESH3D = "mesh3d"
    TEXT = "text"
    REFERENCE = "reference"
    PATCH = "patch"
    AUDIO_VISUALIZER = "audio_visualizer"
    FILTER = "filter"
    LIGHT = "light"
    WIND = "wind"


class InterpolationType(str, Enum):
    LINEAR = "linear"
    SMOOTH = "smooth"
    STEP = "step"
    BEZIER = "bezier"
    EASE_IN = "ease_in"
    EASE_OUT = "ease_out"
    EASE_IN_OUT = "ease_in_out"
    BACK_IN = "back_in"
    BACK_OUT = "back_out"
    BOUNCE = "bounce"
    BOUNCE_1 = "bounce_1"
    BOUNCE_2 = "bounce_2"
    BOUNCE_3 = "bounce_3"
    BOUNCE_4 = "bounce_4"
    BOUNCE_5 = "bounce_5"
    BOUNCE_6 = "bounce_6"
    ELASTIC = "elastic"
    STAGGER = "stagger"
    CYCLE = "cycle"
    NOISY = "noisy"


class ToolType(str, Enum):
    SELECT = "select"
    TRANSFORM_POINTS = "transform_points"
    TRANSFORM = "transform"
    PEN = "pen"
    CURVATURE = "curvature"
    BRUSH = "brush"
    DRAW_SHAPE = "draw_shape"
    BLOB_BRUSH = "blob_brush"
    SCATTER_BRUSH = "scatter_brush"
    ERASER = "eraser"
    POINT_REDUCTION = "point_reduction"
    DELETE_EDGE = "delete_edge"
    MAGNET = "magnet"
    PERSPECTIVE_POINTS = "perspective_points"
    SHEAR_POINTS = "shear_points"
    BEND_POINTS = "bend_points"
    NOISE = "noise"
    TEXT = "text"
    SELECT_SHAPE = "select_shape"
    PAINT_BUCKET = "paint_bucket"
    CREATE_SHAPE = "create_shape"
    DELETE_SHAPE = "delete_shape"
    EYEDROPPER = "eyedropper"
    LINE_WIDTH = "line_width"
    HIDE_EDGE = "hide_edge"
    STROKE_EXPOSURE = "stroke_exposure"
    CURVE_PROFILE = "curve_profile"
    COLOR_POINTS = "color_points"
    GRADIENT = "gradient"
    RECTANGLE = "rectangle"
    ELLIPSE = "ellipse"
    ADD_BONE = "add_bone"
    SKETCH_BONES = "sketch_bones"
    SELECT_BONE = "select_bone"
    REPARENT_BONE = "reparent_bone"
    BONE_STRENGTH = "bone_strength"
    OFFSET_BONE = "offset_bone"
    BIND_POINTS = "bind_points"
    POSE_BONE = "pose_bone"
    IK_POSE = "ik_pose"
    FORCE = "force"
    CAMERA = "camera"
    ZOOM_CAMERA = "zoom_camera"
    ROLL_CAMERA = "roll_camera"
    PANTILT_CAMERA = "pantilt_camera"
    ORBIT_CAMERA = "orbit_camera"
    DOLLY_CAMERA = "dolly_camera"
    FOCUS_CAMERA = "focus_camera"
    FLY_CAMERA = "fly_camera"
    HAND = "hand"
    ZOOM_WORKSPACE = "zoom_workspace"
    ROTATE_WORKSPACE = "rotate_workspace"
    ORBIT_WORKSPACE = "orbit_workspace"
    PANTILT_WORKSPACE = "pantilt_workspace"
    SET_ORIGIN = "set_origin"
    ROTATE_LAYER_XY = "rotate_layer_xy"
    SHEAR_LAYER = "shear_layer"
    FOLLOW_PATH = "follow_path"
    MOTION_PATH = "motion_path"
    MOTION_ADD_POINT = "motion_add_point"
    MOTION_SPACING = "motion_spacing"
    CROP_IMAGE = "crop_image"
    IMAGE_MASK = "image_mask"
    PARTICLE_TOOL = "particle_tool"
    AUDIO_VISUALIZER = "audio_visualizer"
    LIGHT = "light"
    WIND_FIELD = "wind_field"
    SCENE3D_SELECT = "scene3d_select"
    SCENE3D_ADD_MESH = "scene3d_add_mesh"
    SCENE3D_EXTRUDE = "scene3d_extrude"
    SCENE3D_ROTATE = "scene3d_rotate"
    SCENE3D_ORBIT = "scene3d_orbit"
    SHAPE_BUILDER = "shape_builder"
    MAGIC_WAND = "magic_wand"
    PUPPET_WARP = "puppet_warp"


@dataclass
class Transform2D:
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0
    rotation: float = 0.0
    rotate_x: float = 0.0
    rotate_y: float = 0.0
    scale_x: float = 1.0
    scale_y: float = 1.0
    opacity: float = 1.0


@dataclass
class ShapeStyle:
    fill_color: str = "#4FC3F7"
    fill_enabled: bool = True
    stroke_color: str = "#1A1A2E"
    stroke_width: float = 3.0
    stroke_enabled: bool = True
    stroke_cap: str = "round"      # "butt", "round", "square"
    stroke_join: str = "round"     # "miter", "round", "bevel"
    stroke_dashed: bool = False
    extra_strokes: list[dict] = field(default_factory=list)  # Multi-stroke stack: [{color, width, enabled, cap, join, dashed}]
    opacity: float = 1.0
    glow_enabled: bool = False
    glow_color: str = "#83D9FF"
    glow_width: float = 10.0
    glow_blur: float = 16.0
    glow_intensity: float = 1.0
    glow_spread: float = 0.0
    halo_only: bool = False
    shadow_enabled: bool = False
    shadow_color: str = "#000000"
    shadow_offset_x: float = 6.0
    shadow_offset_y: float = 6.0
    drift_color: str = "#FF7043"
    brush_preset: str = "ink"
    fill_brush_preset: str = "none"
    brush_align_to_curve: bool = True
    brush_random_order: bool = True
    brush_merge_alpha: bool = False
    brush_tint_stroke: bool = True
    brush_line_boil: bool = False
    brush_jitter_angle: float = 0.0
    brush_spacing: float = 0.30
    brush_size_amp: float = 0.0
    brush_size_scale: float = 0.30
    brush_rand_interval: int = 1
    brush_angle_drift: float = 0.0
    gradient_enabled: bool = False
    gradient_color2: str = "#1E88E5"
    gradient_angle: float = 90.0
    gradient_type: str = "linear"  # "linear", "radial", or "conical"
    gradient_stops: list[tuple[float, str]] = field(default_factory=list)  # [(pos 0..1, hex_color), ...]
    gradient_p1: tuple[float, float] | None = None
    gradient_p2: tuple[float, float] | None = None
    soft_edge: float = 0.0
    texture_path: str = ""
    texture_repeat: str = "tile"  # "tile" or "dont_repeat"
    texture_scale: float = 1.0
    texture_rotation: float = 0.0
    texture_offset_x: float = 0.0
    texture_offset_y: float = 0.0
    fill_effect: str = "plain"
    fill_effect2: str = "plain"
    stroke_effect: str = "plain"
    shaded_angle: float = 135.0
    shaded_offset: float = 16.0
    shaded_blur: float = 10.0
    crayon_density: int = 90
    crayon_line_width: float = 4.0
    splotchy_scale: float = 48.0
    spots_scale: float = 36.0


@dataclass
class CameraState:
    x: float = 0.0
    y: float = 0.0
    zoom: float = 1.0
    rotation: float = 0.0
    pitch_x: float = 0.0
    yaw_y: float = 0.0


@dataclass
class AudioTrack:
    id: str
    name: str
    file_path: str
    start_frame: int = 0
    volume: float = 1.0
    pan: float = 0.0  # -1.0 (left) .. 0.0 (center) .. +1.0 (right)
    waveform_peaks: list[float] = field(default_factory=list)
    character_id: str = ""
    category: str = "voice"  # "voice", "bg", "sfx"
