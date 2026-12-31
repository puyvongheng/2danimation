from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from src.core.model.bones import Bone, SmartBoneAction
from src.core.model.keyframes import KeyframeTrack
from src.core.model.shapes import VectorPath
from src.core.model.types import LayerType


def _default_transform_tracks() -> dict[str, KeyframeTrack]:
    return {
        "x": KeyframeTrack("x", 0.0),
        "y": KeyframeTrack("y", 0.0),
        "z": KeyframeTrack("z", 0.0),
        "rotation": KeyframeTrack("rotation", 0.0),
        "rotate_x": KeyframeTrack("rotate_x", 0.0),
        "rotate_y": KeyframeTrack("rotate_y", 0.0),
        "scale_x": KeyframeTrack("scale_x", 1.0),
        "scale_y": KeyframeTrack("scale_y", 1.0),
        "opacity": KeyframeTrack("opacity", 1.0),
        "path_progress": KeyframeTrack("path_progress", 0.0),
    }


@dataclass
class PuppetPin:
    """Interactive control pin for Photoshop-style non-destructive Puppet Warp."""

    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    rest_x: float = 0.0
    rest_y: float = 0.0
    x: float = 0.0
    y: float = 0.0
    rotation: float = 0.0
    depth: float = 0.0
    bound_bone_id: str | None = None


@dataclass
class PuppetMesh:
    """Triangulated mesh and control pins attached to an ImageLayer or VectorLayer."""

    enabled: bool = True
    mode: str = "normal"  # "rigid", "normal", "distort"
    density: str = "normal"  # "fewer", "normal", "more"
    expansion: float = 4.0
    show_mesh: bool = True
    rest_points: list[tuple[float, float]] = field(default_factory=list)
    triangles: list[tuple[int, int, int]] = field(default_factory=list)
    pins: list[PuppetPin] = field(default_factory=list)


@dataclass
class Layer:
    """Base class for all scene layers."""

    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    name: str = "Layer"
    layer_type: LayerType = LayerType.VECTOR
    visible: bool = True
    locked: bool = False
    solo: bool = False
    clip_start_frame: int = 0
    clip_end_frame: int = 0  # 0 = full timeline
    # Green Screen / Face Filter / Color LUT & Lightroom Grading (for VideoLayer & ImageLayer)
    chroma_key_enabled: bool = False
    chroma_key_color: str = "#00B140"
    chroma_key_tolerance: float = 0.28
    chroma_key_softness: float = 0.12
    face_smooth: float = 0.0
    face_brighten: float = 0.0
    color_lut: str = "none"
    color_exposure: float = 0.0
    color_contrast: float = 0.0
    color_saturation: float = 0.0
    color_temperature: float = 0.0
    color_highlights: float = 0.0
    color_shadows: float = 0.0
    color_brilliance: float = 0.0
    color_sharpen: float = 0.0
    color_clarity: float = 0.0
    color_whites: float = 0.0
    color_blacks: float = 0.0
    color_hue: float = 0.0
    color_fade: float = 0.0
    color_vignette: float = 0.0
    color_grain: float = 0.0
    displacement_strength: float = 0.0  # Cloth/fabric fold wave displacement (0..1)
    # Live Repeat (Radial / Grid / Mirror)
    repeat_mode: str = "none"  # "none", "radial", "grid", "mirror"
    repeat_count: int = 8
    repeat_radius: float = 0.0
    repeat_cols: int = 3
    repeat_rows: int = 3
    repeat_spacing_x: float = 160.0
    repeat_spacing_y: float = 160.0
    repeat_mirror_axis: str = "x"  # "x", "y", "both"
    label_color: str = ""  # Optional UI badge color for Layer Color Coding
    tags: list[str] = field(default_factory=list)
    origin_x: float = 0.0  # Custom Layer Pivot / Origin X
    origin_y: float = 0.0  # Custom Layer Pivot / Origin Y
    bound_bone_id: str | None = None  # For layer binding inside a BoneLayer
    mask_mode: str = "none"  # "none", "hide_all", "reveal_all", "do_not_mask", "mask", "mask_invisible", "subtract_invisible", "clear_add", "clear_add_invisible"
    expand_mask_pixel: bool = False
    clip_children: bool = False  # Frame Overflow: Clip remaining children inside first child shape
    matte_layer_id: str | None = None  # Track Matte source layer ID
    matte_mode: str = "none"  # "none", "alpha", "alpha_inv"
    mask_strokes: list[tuple] = field(default_factory=list)  # (lx, ly, radius, erase[, softness, opacity])
    curver_layer_id: str | None = None  # Optional Curver VectorLayer ID deforming this layer
    mesh_layer_id: str | None = None  # Optional Quad/Smart Warp Mesh VectorLayer ID
    physics_mode: str = "none"  # "none", "dynamic", "static"
    physics_bounce: float = 0.65
    auto_scale_z: bool = False  # Keep visual size constant when moving in 3D Z-depth
    extrude_3d_depth: float = 0.0  # Dynamic 3D thickness/extrusion when viewed in 3D space
    face_camera: bool = False  # Auto-Orient / Billboard to always face the 3D camera
    face_camera_mode: str = "none"  # "none", "x_axis", "y_axis", "all_axes"
    blend_mode: str = "normal"  # "normal", "multiply", "screen", "add", "overlay"
    layer_blur: float = 0.0
    drop_shadow: bool = False
    shadow_offset: float = 14.0
    shadow_blur: float = 12.0
    shadow_color: str = "#000000"
    shadow_direction: float = -45.0
    shadow_opacity: float = 0.45
    perspective_shadow: bool = False
    perspective_shadow_blur: float = 8.9
    perspective_shadow_scale: float = 1.0
    perspective_shadow_shear: float = 0.0
    contact_shadow_enabled: bool = False
    contact_shadow_blur: float = 0.0
    contact_shadow_opacity: float = 0.38
    contact_shadow_scale_x: float = 1.0
    contact_shadow_scale_y: float = 0.25
    contact_shadow_offset_x: float = 0.0
    contact_shadow_offset_y: float = 6.0
    contact_shadow_color: str = "#000000"
    shading_enabled: bool = False
    shading_offset: float = 18.0
    shading_blur: float = 10.0
    shading_color: str = "#000000"
    shading_direction: float = 315.0
    shading_inverted: bool = False
    shading_contraction: float = 0.0
    # Layer Style FX (Photoshop / Moho Group & Layer Styles)
    outline_enabled: bool = False
    outline_width: float = 5.0
    outline_color: str = "#FFFFFF"
    outline_opacity: float = 1.0
    fill_overlay_enabled: bool = False
    fill_overlay_color: str = "#38BDF8"
    fill_overlay_opacity: float = 0.70
    fill_overlay_mode: str = "normal"  # "normal", "multiply", "screen", "overlay", "color"
    gradient_overlay_enabled: bool = False
    gradient_overlay_start: str = "#38BDF8"
    gradient_overlay_end: str = "#8B5CF6"
    gradient_overlay_angle: float = 90.0
    gradient_overlay_opacity: float = 0.65
    outer_glow_enabled: bool = False
    outer_glow_color: str = "#38BDF8"
    outer_glow_radius: float = 18.0
    outer_glow_intensity: float = 0.85
    rim_light_enabled: bool = False
    rim_light_color: str = "#FFF3B0"
    rim_light_angle: float = 135.0
    rim_light_width: float = 10.0
    rim_light_blur: float = 8.0
    rim_light_intensity: float = 0.85
    inner_glow_enabled: bool = False
    inner_glow_color: str = "#FFFFFF"
    inner_glow_radius: float = 12.0
    inner_glow_intensity: float = 0.65
    motion_blur: bool = False
    wavy_noise: bool = False
    noisy_fills: bool = False
    noise_animated: bool = False
    noise_extra_sketchy: bool = False
    noise_offset: float = 6.0
    noise_scale: float = 48.0
    noise_interval: int = 1
    noise_line_count: int = 1
    follow_path_layer_id: str | None = None
    follow_path_rotate: bool = True
    layer_color: str = "Plain"
    hide_in_editing: bool = False
    dont_render: bool = False
    ignored_by_layer_selector: bool = False
    animated_effects: bool = False
    auto_shading_threshold: int = 0
    comp_noise: int = 0
    pixelation: int = 0
    art_style: str = "none"  # "none", "rough_paper", "canvas", "sketch", "crosshatch", "watercolor", "oil_paint", "halftone", "charcoal", "vintage", "posterize", "stipple", "woodcut", "pixelate"
    art_style_strength: float = 0.72
    art_style_scale: float = 1.0
    art_style_animate: bool = False
    art_style_interval: int = 2
    art_noise_color: bool = False
    flip_h: bool = False
    flip_v: bool = False
    scale_compensation: bool = True
    use_hsv_modifier: bool = False
    immune_to_camera: bool = False
    immune_to_dof: bool = False
    embedded_script: str = ""
    comments: str = ""
    show_paths: bool = True
    show_fills: bool = True
    show_strokes: bool = True
    show_shape_effects: bool = True
    show_brushes: bool = True
    show_masking: bool = True
    show_layer_effects: bool = True
    show_labels: bool = True
    show_images: bool = True
    animated_layer_order: bool = False
    sort_layers_by_depth: bool = False
    sort_by_true_distance: bool = False
    layer_order_track: KeyframeTrack = field(default_factory=lambda: KeyframeTrack("layer_order", ""))
    tracks: dict[str, KeyframeTrack] = field(default_factory=_default_transform_tracks)
    # Spatial Bezier motion-path handles per segment start_frame: (dx1, dy1, dx2, dy2)
    motion_handles: dict[int, tuple[float, float, float, float]] = field(default_factory=dict)
    # Per-segment timing spacing exponent along the motion path (1.0=even, >1=dense start/wide end, <1=wide start/dense end)
    motion_timing: dict[int, float] = field(default_factory=dict)
    # Auto-rotate layer heading to follow its Bezier motion path tangent (e.g., rocket / arrow / bird)
    orient_to_motion_path: bool = False
    orient_angle_offset: float = 0.0  # degrees: 0=right (→), 90=up (↑), 180=left (←), -90=down (↓)
    puppet_mesh: PuppetMesh | None = None
    children: list[Layer] = field(default_factory=list)


@dataclass
class VectorLayer(Layer):
    layer_type: LayerType = LayerType.VECTOR
    paths: list[VectorPath] = field(default_factory=list)
    backdrop_blur: float = 0.0  # Frosted-glass blur radius for hiding/censoring video underneath
    # Optional per-point animation tracks keyed by "{path_id}:{point_idx}:x|y"
    point_tracks: dict[str, KeyframeTrack] = field(default_factory=dict)
    liquid_shapes_enabled: bool = False
    curver_enabled: bool = False
    compressible_curver: bool = True
    curver_width: float = 140.0
    mesh_enabled: bool = False
    animated_shape_order: bool = False
    gap_filling: bool = False
    antialiasing: bool = True
    frame_dependent_warping: bool = False
    vector_3d_mode: str = "none"  # "none", "extrude", "inflate", "lathe"
    vector_3d_depth: float = 28.0


@dataclass
class ImageLayer(Layer):
    layer_type: LayerType = LayerType.IMAGE
    image_path: str = ""
    width: float = 0.0
    height: float = 0.0
    crop_rect: tuple[float, float, float, float] | None = None  # normalized (u0, v0, u1, v1) in [0, 1]
    warp_using_bones: bool = True
    nearest_neighbor: bool = False
    higher_quality_rendering: bool = False
    unwrapped: bool = False
    premultiplied_alpha: bool = False
    loop_movie: bool = False
    play_backwards: bool = False
    persist_first_frame: bool = False
    persist_last_frame: bool = False
    movie_fps: int = 0
    toon_effect: bool = False
    toon_edge_level: int = 216
    toon_gray_level: int = 96
    toon_black_level: int = 32
    toon_saturation: int = 60
    toon_lightness: int = 0
    toon_quantization: int = 6


@dataclass
class BoneLayer(Layer):
    layer_type: LayerType = LayerType.BONE
    bones: list[Bone] = field(default_factory=list)
    # Keyed by "{bone_id}:angle" or "{bone_id}:x" or "{bone_id}:y"
    bone_tracks: dict[str, KeyframeTrack] = field(default_factory=dict)
    smart_actions: list[SmartBoneAction] = field(default_factory=list)
    action_clips: list[dict[str, object]] = field(default_factory=list)
    camera_turn_bone_id: str | None = None
    camera_turn_sensitivity: float = 1.0
    force_enabled: bool = False
    binding_mode: str = "flexible"
    allow_nested_control: bool = True

    def __post_init__(self) -> None:
        force_defaults = {
            "wind_direction": 0.0,
            "wind_strength": 0.0,
            "wind_turbulent_amp": 40.0,
            "wind_turbulent_freq": 20.0,
            "gravity_strength": 0.0,
            "gravity_direction": 270.0,
        }
        for name, default in force_defaults.items():
            self.tracks.setdefault(name, KeyframeTrack(property_name=name, default_value=default))

    def get_bone(self, bone_id: str) -> Bone | None:
        for b in self.bones:
            if b.id == bone_id:
                return b
        return None


@dataclass
class GroupLayer(Layer):
    layer_type: LayerType = LayerType.GROUP
    physics_enabled: bool = False
    physics_gravity: float = 0.65


@dataclass
class ParticleLayer(Layer):
    """Procedural animated particle emitter (Rain, Smoke, Fire, Snow, Sparkles, Bird Flocks)."""

    layer_type: LayerType = LayerType.PARTICLE
    particle_preset: str = "rain"  # "rain", "smoke", "fire", "snow", "sparkles", "birds"
    particle_count: int = 60
    lifetime: float = 0.0
    velocity: float = 12.0
    spread: float = 35.0
    direction: float = 90.0  # degrees (90=down, -90=up, 0=right)
    gravity: float = 0.25
    particle_size: float = 6.0
    color_start: str = "#81D4FA"
    color_end: str = "#E1F5FE"
    emitter_width: float = 1280.0
    emitter_height: float = 0.0
    emitter_depth: float = 0.25
    particles_on: bool = True
    velocity_spread: float = 0.25
    damping: float = 0.0
    accel_angle: float = 90.0
    orient_particles: bool = False
    evenly_spaced: bool = False
    on_at_start: bool = True
    full_speed_start: bool = True
    static_mode: bool = False
    tile_mode: bool = False
    tile_margin: float = 0.0
    depth_sort: bool = True
    z_spread: float = 0.0
    randomize_phase: bool = False
    seed: int = 0


@dataclass
class Mesh3DLayer(Layer):
    """Imported 3D .obj mesh or Moho 3D primitive layer rendered in true 3D space."""

    layer_type: LayerType = LayerType.MESH3D
    obj_path: str = ""
    vertices: list[tuple[float, float, float]] = field(default_factory=list)
    faces: list[list[int]] = field(default_factory=list)
    face_color: str = "#90CAF9"
    face_colors: list[str] = field(default_factory=list)
    material_preset: str = "plastic"  # "plastic", "metal", "wood", "glass"
    roughness: float = 0.35
    metallic: float = 0.0
    light_azimuth: float = 35.0
    light_elevation: float = 55.0
    light_intensity: float = 1.0
    cast_shadow: bool = False
    map_art_path: str = ""


@dataclass
class TextLayer(Layer):
    """Animated Khmer/Unicode text layer with Motion Typing, Pop, and Wave effects."""

    layer_type: LayerType = LayerType.TEXT
    text: str = "សួស្តី! 2D Cartoon Studio"
    font_family: str = "Khmer OS"
    font_size: float = 46.0
    align: str = "left"  # "left", "center", "right"
    bold: bool = True
    italic: bool = False
    text_color: str = "#FFFFFF"
    outline_color: str = "#1A1A2E"
    outline_width: float = 4.0
    line_spacing: float = 1.2
    letter_spacing: float = 0.0
    gradient_enabled: bool = False
    gradient_color_end: str = "#38BDF8"
    gradient_angle: float = 0.0
    motion_mode: str = "typing"  # "none", "typing", "bounce", "pop", "fade", "slide_up", "wave", "glitch", "word_pop", "char_wave", "type_bounce", "reveal_clip"
    typing_start_frame: int = 0
    end_frame: int = -1  # -1 = visible until end; >= 0 = hide after end_frame (CC style)
    typing_speed: float = 0.5  # chars per frame
    show_cursor: bool = True
    anchor_mode: str = "top"  # "top" (y is visual top edge) or "baseline"
    max_width: float = 0.0  # > 20 enables auto word-wrap
    box_enabled: bool = False
    box_color: str = "#0F172A"
    box_alpha: int = 215
    box_radius: float = 12.0
    box_padding: float = 14.0
    box_border_color: str = "#38BDF8"
    box_border_width: float = 1.8
    box_style: str = "solid"  # "solid", "dashed", "comic", "double", "pill"
    text_style_preset: str = "none"
    text_extrude_color: str = ""
    text_glow_color: str = ""
    text_glow_radius: float = 0.0
    text_rgb_split: float = 0.0
    text_hollow: bool = False
    text_path_layer_id: str | None = None
    path_offset: float = 0.0


@dataclass
class SwitchLayer(Layer):
    """Displays only one child layer per keyframe (used for mouth shapes / hand poses)."""

    layer_type: LayerType = LayerType.SWITCH
    active_child_track: KeyframeTrack = field(
        default_factory=lambda: KeyframeTrack("active_child", "")
    )
    angle_switch_enabled: bool = False
    angle_switch_mirror: bool = True


@dataclass
class ReferenceLayer(Layer):
    """Live mirror/instance of another Layer (for reflections, shadows, or synced duplicates)."""

    layer_type: LayerType = LayerType.REFERENCE
    source_layer_id: str | None = None


@dataclass
class FilterLayer(Layer):
    """Non-destructive Color LUT, Lightroom Grading, Face Filter, and Chroma Key adjustment layer."""

    layer_type: LayerType = LayerType.FILTER
    name: str = "Color / Filter"


@dataclass
class LightLayer(Layer):
    """Interactive 2D Spotlight / Campfire / Side Rim Light layer with ambient darkness cutout."""

    layer_type: LayerType = LayerType.LIGHT
    name: str = "💡 Light / Spotlight"
    light_style: str = "spotlight"  # "spotlight", "campfire", "side_rim"
    light_x: float = 480.0
    light_y: float = 360.0
    light_color: str = "#FFB74D"
    ambient_color: str = "#0A102A"
    ambient_darkness: float = 0.78
    radius: float = 280.0
    softness: float = 0.65
    intensity: float = 0.85
    cone_angle: float = 120.0
    direction_deg: float = 0.0
    flicker: float = 0.15
    edge_blur: float = 18.0
    light_z: float = 120.0
    volumetric_rays: int = 7


@dataclass
class PatchLayer(Layer):
    """Hides joint seam lines (elbow/knee) by clipping a circular patch of target_layer_id."""

    layer_type: LayerType = LayerType.PATCH
    target_layer_id: str | None = None
    patch_radius: float = 24.0


@dataclass
class VideoLayer(Layer):
    """Non-destructive streaming Video layer (supports long 5h+ movies without pre-decoding)."""

    layer_type: LayerType = LayerType.VIDEO
    video_path: str = ""
    width: float = 1280.0
    height: float = 720.0
    start_frame: int = 0
    source_start_frame: int = 0
    fps: float = 24.0
    duration_frames: int = 0
    loop: bool = False


@dataclass
class SubtitleLayer(Layer):
    """Movable, hideable, deletable CC / Subtitles layer in the Layer Stack."""

    layer_type: LayerType = LayerType.SUBTITLE
    width: float = 960.0
    height: float = 72.0
    font_family: str = "Khmer OS Battambang"
    font_size: float = 24.0
    text_color: str = "#FFFFFF"
    bg_color: str = "#111111"
    bg_alpha: int = 195


@dataclass
class AudioVisualizerLayer(Layer):
    """Audio Spectrum / Visualizer layer reacting to music rhythm & frequency bands."""

    layer_type: LayerType = LayerType.AUDIO_VISUALIZER
    audio_path: str = ""
    vis_style: str = "circle"  # "circle", "bars", "mirror", "wave"
    bar_count: int = 64
    radius: float = 130.0
    bar_width: float = 6.0
    bar_height: float = 110.0
    sensitivity: float = 1.4
    smoothing: float = 0.45
    color: str = "#FFFFFF"
    color2: str = "#38BDF8"
    gradient_enabled: bool = True
    glow_enabled: bool = True
    mirror_symmetry: bool = True
    rotation_speed: float = 0.0
    start_frame: int = 0
    audio_track_id: str = ""
    show_time_on_canvas: bool = False
    bone_bindings: list[dict] = field(default_factory=list)
    spectrum_frames: list[list[float]] = field(default_factory=list)


@dataclass
class WindLayer(Layer):
    """Directional / Global Wind Field layer blowing dynamic bones & rendering airflow FX."""

    layer_type: LayerType = LayerType.WIND
    wind_angle: float = 0.0  # Degrees: 0=right, 90=up, 180=left, 270=down
    wind_strength: float = 65.0  # 0..200
    wind_radius: float = 280.0  # Spatial zone radius in px (ignored when global_wind=True)
    global_wind: bool = False  # If True, blows entire stage regardless of distance
    turbulence: float = 35.0  # Gust wave turbulence 0..100
    frequency: float = 18.0  # Wave speed 1..100
    stream_count: int = 8  # Number of wind airflow lines 1..40
    wind_random: float = 0.0  # Randomness of wind lines & gusts 0..100
    wind_curve: float = 35.0  # Curvature/wave bend of wind lines 0..100
    wind_pattern: str = "flow"  # "flow", "arrows", "circular", "up_down", "wave_curve"
    show_wind_fx: bool = True  # Draw animated flowing air streaks on canvas
    wind_color: str = "#7DD3FC"
