"""Modular 2D animation rendering subsystems.

Each module owns one focused rendering responsibility with explicit parameters
and zero circular dependencies back to `src.engine.renderer`:
- `context.py`: `RenderPassContext` & blend mode lookup
- `media_cache.py`: image/video/LUT caching and Photoshop-style media grading/FX
- `vector_brushes.py`: Bézier path builder, liquid booleans, ABR & variable brush strokes
- `rig_overlay.py`: bone rigging overlay, bone binding transforms, WindLayer streaks
- `mesh3d.py`: 3D mesh projection & mask/mesh/curver child traversal
- `vector_layer.py`: VectorLayer backdrop blur, wireframe guides, fills, 3D extrude, strokes
- `layer_dispatch.py`: unified per-layer pipeline (matte, mask brush, repeat, FX, dispatch)
- `lighting.py`: Spotlight / Campfire / Side Rim Light + Gaussian edge blur cache
- `text_renderer.py`: Khmer/Unicode animated text (Typing, Bounce, Pop, Wave, Glitch)
- `audio_visualizer.py`: FFT audio spectrum (Circle, Bars, Mirror, Wave, Beat Stars, Children)
- `particles.py`: Procedural & child-layer particle emitter with rain collision splash
- `layer_fx.py`: Offscreen layer styles (drop shadow, blur, shading, outline, glow, rim)
"""
from __future__ import annotations

from src.engine.rendering.audio_visualizer import render_audio_visualizer_layer
from src.engine.rendering.context import RenderPassContext, _BLEND_MODES
from src.engine.rendering.layer_dispatch import render_layer_node
from src.engine.rendering.layer_fx import (
    has_layer_style_fx,
    invalidate_layer_fx_cache,
    render_layer_with_style_fx,
)
from src.engine.rendering.lighting import render_light_layer, render_light_layer_3d_gizmo
from src.engine.rendering.media_cache import (
    _apply_media_fx,
    _get_cached_image,
    _get_cached_image_lod,
    _get_video_frame_qimage,
    clear_all_render_caches,
    configure_cache_limits,
    get_render_cache_bytes,
    invalidate_image_cache,
)
from src.engine.rendering.mesh3d import (
    _collect_mask_clip_path,
    _collect_meshes_and_curvers,
    _render_masked_children,
    _render_mesh3d_layer,
)
from src.engine.rendering.particles import render_particle_layer
from src.engine.rendering.rig_overlay import (
    _apply_bone_binding_transform,
    _draw_bone_overlay,
    _render_wind_layer,
)
from src.engine.rendering.text_renderer import render_text_layer
from src.engine.rendering.vector_brushes import (
    _build_liquid_qpath,
    _build_qpath,
    _draw_variable_brush_stroke,
    _effective_hidden_edges,
    _get_abr_tinted_qimage,
    _noisify_qpath,
)

__all__ = [
    "RenderPassContext",
    "clear_all_render_caches",
    "configure_cache_limits",
    "get_render_cache_bytes",
    "has_layer_style_fx",
    "invalidate_image_cache",
    "invalidate_layer_fx_cache",
    "render_audio_visualizer_layer",
    "render_layer_node",
    "render_layer_with_style_fx",
    "render_light_layer",
    "render_light_layer_3d_gizmo",
    "render_particle_layer",
    "render_text_layer",
]
