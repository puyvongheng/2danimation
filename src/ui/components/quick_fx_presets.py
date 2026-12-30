"""Shared 1-click Shape Style FX, Layer FX presets, and Quick Vector actions.

Reused by both `MohoStylePanel` and `ToolOptionsBar` so preset definitions and
appliers live in a single maintainable module.
"""
from __future__ import annotations

from typing import Callable

from PySide6.QtWidgets import QMenu

from src.core.math.vector_ops import set_point_curvature
from src.core.model.layers import Layer, VectorLayer
from src.core.model.types import ShapeStyle
from src.engine.rendering.layer_fx import invalidate_layer_fx_cache
from src.state.studio_state import StudioState

# (id, short_label, tooltip, swatch_hex)
SHAPE_STYLE_PRESETS: list[tuple[str, str, str, str]] = [
    ("flat", "Flat", "Clean flat fill with crisp dark stroke", "#4FC3F7"),
    ("sticker_white", "Sticker", "Bold white outer sticker border + soft fill", "#FFFFFF"),
    ("neon_cyan", "Neon", "Electric cyan glow outline & dark core", "#00F5FF"),
    ("neon_pink", "Cyber", "Magenta cyberpunk neon glow", "#FF2E97"),
    ("soft_shadow", "Shadow", "Shaded cartoon fill with soft drop shadow", "#6366F1"),
    ("sunset_grad", "Sunset", "Warm orange-to-pink diagonal gradient", "#FB7185"),
    ("ocean_grad", "Ocean", "Cool cyan-to-royal-blue gradient", "#0EA5E9"),
    ("gold_metal", "Gold", "Metallic gold sheen gradient", "#F59E0B"),
    ("glass_blur", "Glass", "Translucent frosted glass + backdrop blur (14 px)", "#BAE6FD"),
    ("comic_ink", "Comic", "Bold thick ink stroke with double border", "#FACC15"),
    ("crayon_sketch", "Crayon", "Hand-drawn crayon texture fill & soft edge", "#34D399"),
    ("fire_glow", "Fire", "Warm glowing fire gradient & halo", "#F97316"),
    ("pastel_pop", "Pastel", "Soft mint fill with lavender outline", "#A7F3D0"),
    ("outline_only", "Line", "No fill, crisp rounded outline stroke", "#94A3B8"),
    ("reset", "Reset", "Reset shape style to studio defaults", "#64748B"),
]

# (id, short_label, tooltip, swatch_hex)
LAYER_FX_PRESETS: list[tuple[str, str, str, str]] = [
    ("sticker", "Sticker", "White sticker border + drop shadow", "#FFFFFF"),
    ("neon", "Neon", "Cyan outer glow / neon light", "#00F5FF"),
    ("neon_pink", "Pink", "Magenta neon outer glow", "#FF2E97"),
    ("rim", "Rim", "Warm directional rim edge light", "#FFF3B0"),
    ("shadow", "Shadow", "Soft directional drop shadow", "#475569"),
    ("oval_shadow", "Oval", "Ground / oval contact shadow below layer", "#334155"),
    ("gradient", "Grad", "Cyan-to-violet gradient overlay", "#8B5CF6"),
    ("tint", "Tint", "Colorize / fill overlay tint", "#F43F5E"),
    ("blur", "Blur", "Soft focus layer blur (10 px)", "#93C5FD"),
    ("reset", "Clear", "Clear all layer FX & shadows", "#64748B"),
]


def _target_styles(state: StudioState) -> tuple[VectorLayer | None, list[ShapeStyle]]:
    """Return (active_vector_layer, target_styles_list) for the current selection."""
    lyr = state.get_selected_layer()
    if not isinstance(lyr, VectorLayer) or not lyr.paths:
        return (lyr if isinstance(lyr, VectorLayer) else None), []
    idxs = [i for i in getattr(state, "selected_path_indices", []) if 0 <= i < len(lyr.paths)]
    if not idxs:
        pidx = getattr(state, "selected_path_idx", None)
        if pidx is not None and 0 <= pidx < len(lyr.paths):
            idxs = [pidx]
        else:
            idxs = [len(lyr.paths) - 1]
    return lyr, [lyr.paths[i].style for i in idxs]


def _reset_shape_style_fields(st: ShapeStyle) -> None:
    d = ShapeStyle()
    st.fill_color = d.fill_color
    st.fill_enabled = d.fill_enabled
    st.stroke_color = d.stroke_color
    st.stroke_enabled = d.stroke_enabled
    st.stroke_width = d.stroke_width
    st.stroke_cap = "round"
    st.stroke_join = "round"
    st.stroke_dashed = False
    st.extra_strokes = []
    st.opacity = 1.0
    st.glow_enabled = False
    st.halo_only = False
    st.shadow_enabled = False
    st.gradient_enabled = False
    st.gradient_stops = []
    st.soft_edge = 0.0
    st.fill_effect = "plain"
    st.fill_effect2 = "plain"
    st.stroke_effect = "plain"
    st.texture_path = ""


def _apply_preset_to_style(st: ShapeStyle, preset_id: str, vec_layer: VectorLayer | None) -> None:
    _reset_shape_style_fields(st)
    if vec_layer is not None and preset_id != "glass_blur":
        if preset_id == "reset":
            vec_layer.backdrop_blur = 0.0
    if preset_id == "flat":
        st.fill_color = "#4FC3F7"
        st.stroke_color = "#1A1A2E"
        st.stroke_width = 3.0
    elif preset_id == "sticker_white":
        st.fill_color = "#38BDF8"
        st.stroke_color = "#0F172A"
        st.stroke_width = 3.5
        st.extra_strokes = [{"color": "#FFFFFF", "width": 14.0, "enabled": True, "cap": "round", "join": "round", "dashed": False}]
        st.shadow_enabled = True
        st.shadow_color = "#00000066"
        st.shadow_offset_x = 5.0
        st.shadow_offset_y = 6.0
    elif preset_id == "neon_cyan":
        st.fill_color = "#082F49"
        st.stroke_color = "#00F5FF"
        st.stroke_width = 4.0
        st.glow_enabled = True
        st.glow_color = "#00F5FF"
        st.glow_width = 16.0
        st.glow_blur = 22.0
        st.glow_intensity = 1.25
        st.fill_effect = "halo"
    elif preset_id == "neon_pink":
        st.fill_color = "#2E0823"
        st.stroke_color = "#FF2E97"
        st.stroke_width = 4.0
        st.glow_enabled = True
        st.glow_color = "#FF2E97"
        st.glow_width = 16.0
        st.glow_blur = 22.0
        st.glow_intensity = 1.25
        st.fill_effect = "halo"
    elif preset_id == "soft_shadow":
        st.fill_color = "#6366F1"
        st.stroke_color = "#1E1B4B"
        st.stroke_width = 2.5
        st.fill_effect = "shaded"
        st.shaded_angle = 135.0
        st.shaded_offset = 14.0
        st.shaded_blur = 12.0
        st.shadow_enabled = True
        st.shadow_color = "#0F172A88"
        st.shadow_offset_x = 8.0
        st.shadow_offset_y = 10.0
    elif preset_id == "sunset_grad":
        st.fill_color = "#FB923C"
        st.stroke_color = "#7C2D12"
        st.stroke_width = 2.5
        st.gradient_enabled = True
        st.gradient_color2 = "#EC4899"
        st.gradient_angle = 45.0
        st.gradient_type = "linear"
        st.fill_effect = "gradient"
    elif preset_id == "ocean_grad":
        st.fill_color = "#22D3EE"
        st.stroke_color = "#0C4A6E"
        st.stroke_width = 2.5
        st.gradient_enabled = True
        st.gradient_color2 = "#2563EB"
        st.gradient_angle = 135.0
        st.gradient_type = "linear"
        st.fill_effect = "gradient"
    elif preset_id == "gold_metal":
        st.fill_color = "#FDE047"
        st.stroke_color = "#78350F"
        st.stroke_width = 3.0
        st.gradient_enabled = True
        st.gradient_color2 = "#D97706"
        st.gradient_angle = 90.0
        st.gradient_type = "linear"
        st.gradient_stops = [(0.0, "#FEF08A"), (0.45, "#F59E0B"), (0.65, "#FDE68A"), (1.0, "#92400E")]
        st.fill_effect = "gradient"
        st.fill_effect2 = "shaded"
    elif preset_id == "glass_blur":
        st.fill_color = "#FFFFFF38"
        st.stroke_color = "#FFFFFFAA"
        st.stroke_width = 2.0
        st.gradient_enabled = True
        st.gradient_color2 = "#BAE6FD28"
        st.gradient_angle = 135.0
        st.fill_effect = "gradient"
        if vec_layer is not None:
            vec_layer.backdrop_blur = 14.0
    elif preset_id == "comic_ink":
        st.fill_color = "#FACC15"
        st.stroke_color = "#0F172A"
        st.stroke_width = 6.0
        st.extra_strokes = [{"color": "#FFFFFF", "width": 12.0, "enabled": True, "cap": "round", "join": "round", "dashed": False}]
        st.shadow_enabled = True
        st.shadow_color = "#0F172A"
        st.shadow_offset_x = 5.0
        st.shadow_offset_y = 5.0
    elif preset_id == "crayon_sketch":
        st.fill_color = "#34D399"
        st.stroke_color = "#064E3B"
        st.stroke_width = 4.5
        st.fill_effect = "crayon"
        st.stroke_effect = "crayon"
        st.crayon_density = 95
        st.crayon_line_width = 4.0
        st.soft_edge = 1.2
    elif preset_id == "fire_glow":
        st.fill_color = "#FDE047"
        st.stroke_color = "#EA580C"
        st.stroke_width = 3.5
        st.gradient_enabled = True
        st.gradient_color2 = "#DC2626"
        st.gradient_angle = 90.0
        st.fill_effect = "gradient"
        st.fill_effect2 = "halo"
        st.glow_enabled = True
        st.glow_color = "#FB923C"
        st.glow_width = 14.0
        st.glow_blur = 18.0
        st.glow_intensity = 1.15
    elif preset_id == "pastel_pop":
        st.fill_color = "#A7F3D0"
        st.stroke_color = "#8B5CF6"
        st.stroke_width = 4.0
        st.soft_edge = 0.8
    elif preset_id == "outline_only":
        st.fill_enabled = False
        st.stroke_enabled = True
        st.stroke_color = "#0F172A"
        st.stroke_width = 4.5
        st.stroke_cap = "round"
        st.stroke_join = "round"


def apply_shape_style_preset(state: StudioState, preset_id: str) -> bool:
    """Apply a 1-click Shape Style FX preset to selected shape(s) or active defaults."""
    vec_layer, styles = _target_styles(state)
    if styles:
        own_tx = state.begin_undo_transaction(f"Style Preset: {preset_id}")
        for st in styles:
            _apply_preset_to_style(st, preset_id, vec_layer)
        if own_tx:
            state.commit_undo_transaction()
        if vec_layer is not None:
            invalidate_layer_fx_cache(vec_layer.id)
    else:
        tmp = ShapeStyle()
        _apply_preset_to_style(tmp, preset_id, None)
        state.active_fill_color = tmp.fill_color
        state.active_stroke_color = tmp.stroke_color
        state.draw_auto_fill = bool(tmp.fill_enabled)
        state.draw_auto_stroke = bool(tmp.stroke_enabled)
    state.scene_dirty.emit()
    return True


def _clear_layer_fx(layer: Layer) -> None:
    layer.fill_overlay_enabled = False
    layer.colorize_enabled = False
    layer.gradient_overlay_enabled = False
    layer.outline_enabled = False
    layer.outer_glow_enabled = False
    layer.rim_light_enabled = False
    layer.inner_glow_enabled = False
    layer.drop_shadow = False
    layer.shading_enabled = False
    layer.layer_blur = 0.0
    layer.contact_shadow_enabled = False


def apply_layer_fx_preset(state: StudioState, preset_id: str) -> bool:
    """Apply a 1-click Layer Style FX preset directly to the selected layer."""
    layer = state.get_selected_layer()
    if layer is None:
        return False
    own_tx = state.begin_undo_transaction(f"Layer FX: {preset_id}")
    _clear_layer_fx(layer)
    if preset_id == "sticker":
        layer.outline_enabled = True
        layer.outline_width = 8.0
        layer.outline_color = "#FFFFFF"
        layer.outline_opacity = 1.0
        layer.drop_shadow = True
        layer.shadow_color = "#0F172A"
        layer.shadow_offset = 10.0
        layer.shadow_blur = 10.0
        layer.shadow_opacity = 0.45
    elif preset_id == "neon":
        layer.outer_glow_enabled = True
        layer.outer_glow_color = "#00F5FF"
        layer.outer_glow_radius = 24.0
        layer.outer_glow_intensity = 1.15
    elif preset_id == "neon_pink":
        layer.outer_glow_enabled = True
        layer.outer_glow_color = "#FF2E97"
        layer.outer_glow_radius = 24.0
        layer.outer_glow_intensity = 1.15
    elif preset_id == "rim":
        layer.rim_light_enabled = True
        layer.rim_light_color = "#FFF3B0"
        layer.rim_light_angle = 135.0
        layer.rim_light_width = 10.0
        layer.rim_light_blur = 8.0
        layer.rim_light_intensity = 0.95
    elif preset_id == "shadow":
        layer.drop_shadow = True
        layer.shadow_color = "#0F172A"
        layer.shadow_offset = 16.0
        layer.shadow_blur = 16.0
        layer.shadow_opacity = 0.50
        layer.shadow_direction = -45.0
    elif preset_id == "oval_shadow":
        layer.contact_shadow_enabled = True
        layer.contact_shadow_blur = 6.0
        layer.contact_shadow_opacity = 0.40
        layer.contact_shadow_scale_x = 1.05
        layer.contact_shadow_scale_y = 0.25
        layer.contact_shadow_offset_x = 0.0
        layer.contact_shadow_offset_y = 6.0
        layer.contact_shadow_color = "#000000"
    elif preset_id == "gradient":
        layer.gradient_overlay_enabled = True
        layer.gradient_overlay_start = "#38BDF8"
        layer.gradient_overlay_end = "#8B5CF6"
        layer.gradient_overlay_angle = 90.0
        layer.gradient_overlay_opacity = 0.75
    elif preset_id == "tint":
        layer.fill_overlay_enabled = True
        layer.fill_overlay_color = "#F43F5E"
        layer.colorize_enabled = True
        layer.colorize_color = "#F43F5E"
        layer.fill_overlay_opacity = 0.70
        layer.fill_overlay_mode = "normal"
    elif preset_id == "blur":
        layer.layer_blur = 10.0
    if own_tx:
        state.commit_undo_transaction()
    invalidate_layer_fx_cache(layer.id)
    state.scene_dirty.emit()
    return True


def apply_all_points_curvature(state: StudioState, curvature: float, viewport=None) -> int:
    """Apply Smooth (1.0) or Peak (0.0) curvature to selected points, or all points on active layer."""
    layer = state.get_selected_layer()
    if not isinstance(layer, VectorLayer) or not layer.paths:
        return 0
    sel_pts = getattr(viewport, "_selected_vector_points", set()) if viewport is not None else set()
    own_tx = state.begin_undo_transaction("Smooth / Peak Points")
    n = 0
    if sel_pts:
        for pi, pti in sel_pts:
            if 0 <= pi < len(layer.paths) and 0 <= pti < len(layer.paths[pi].points):
                set_point_curvature(layer.paths[pi], pti, curvature)
                n += 1
    else:
        for vp in layer.paths:
            for i in range(len(vp.points)):
                set_point_curvature(vp, i, curvature)
                n += 1
    if own_tx:
        state.commit_undo_transaction()
    state.scene_dirty.emit()
    return n


def populate_quick_fx_menu(
    menu: QMenu,
    state: StudioState,
    open_layer_fx_cb: Callable[[], None] | None = None,
) -> None:
    """Populate a dropdown menu with 1-click Shape Style FX & Layer FX presets."""
    shape_m = menu.addMenu("🎨 Shape Style FX (ផ្ទៃ/ស៊ុម)")
    for pid, plbl, ptip, _hx in SHAPE_STYLE_PRESETS:
        act = shape_m.addAction(f"{plbl} — {ptip}")
        act.triggered.connect(lambda _c=False, k=pid: apply_shape_style_preset(state, k))
    layer_m = menu.addMenu("✨ Layer FX (ស្រទាប់ទាំងមូល)")
    for pid, plbl, ptip, _hx in LAYER_FX_PRESETS:
        act = layer_m.addAction(f"{plbl} — {ptip}")
        act.triggered.connect(lambda _c=False, k=pid: apply_layer_fx_preset(state, k))
    menu.addSeparator()
    for pid, plbl, _ptip, _hx in SHAPE_STYLE_PRESETS[:6]:
        menu.addAction(f"⚡ {plbl}", lambda _c=False, k=pid: apply_shape_style_preset(state, k))
    if open_layer_fx_cb is not None:
        menu.addSeparator()
        menu.addAction("⚙ All Layer FX Settings...", open_layer_fx_cb)


def populate_quick_vector_menu(menu: QMenu, state: StudioState, viewport=None) -> None:
    """Populate a dropdown menu with 1-click Vector drawing & editing actions."""
    bool_m = menu.addMenu("🔗 Combine / Boolean")
    bool_m.addAction("Unite Shapes (+)", lambda: state.boolean_merge_selected_layer("unite"))
    bool_m.addAction("Subtract Front Shape (−)", lambda: state.boolean_merge_selected_layer("subtract"))
    bool_m.addAction("Intersect Shapes (∩)", lambda: state.boolean_merge_selected_layer("intersect"))

    off_m = menu.addMenu("⬚ Offset Path / Sticker")
    off_m.addAction("Sticker Outline (+10 px)", lambda: state.offset_selected_path(10.0, True))
    off_m.addAction("Wide Sticker (+18 px)", lambda: state.offset_selected_path(18.0, True))
    off_m.addAction("Inset Path (−6 px)", lambda: state.offset_selected_path(-6.0, False))

    menu.addSeparator()
    menu.addAction("◯ Smooth All Points", lambda: apply_all_points_curvature(state, 1.0, viewport))
    menu.addAction("△ Peak / Sharp All Points", lambda: apply_all_points_curvature(state, 0.0, viewport))
    menu.addAction("✂ Split Curve (Add Points)", state.split_curve_on_selected_layer)
    menu.addAction("⊗ Weld Crossings", state.weld_crossings_on_selected_layer)
    menu.addAction("⟲ Toggle Open / Closed Path", state.toggle_selected_path_closed)

    menu.addSeparator()
    rep_m = menu.addMenu("✦ Repeat (Radial / Grid / Mirror)")
    rep_m.addAction("Radial (វិលជុំវិញជារង្វង់)", lambda: state.set_repeat_mode("radial"))
    rep_m.addAction("Grid (ក្រឡាការ៉ូ)", lambda: state.set_repeat_mode("grid"))
    rep_m.addAction("Mirror (ឆ្លុះឆ្វេង-ស្ដាំ)", lambda: state.set_repeat_mode("mirror"))
    rep_m.addAction("Off (បិទ Repeat)", lambda: state.set_repeat_mode("none"))

    prof_m = menu.addMenu("〰 Stroke Width Profile")
    for k, lbl in [
        ("uniform", "Uniform (ស្មើ)"),
        ("taper_both", "Taper Both Ends (ចុងស្រួច)"),
        ("taper_end", "Taper End (គល់ធំ-ចុងតូច)"),
        ("taper_start", "Taper Start (គល់តូច-ចុងធំ)"),
        ("random", "Random Sketch"),
    ]:
        prof_m.addAction(lbl, lambda _c=False, pk=k: state.apply_stroke_width_profile(pk))

    menu.addSeparator()
    menu.addAction("↔ Flip Horizontal", lambda: state.flip_selected_layer(True))
    menu.addAction("↕ Flip Vertical", lambda: state.flip_selected_layer(False))
    menu.addAction("▲ Raise Shape", lambda: state.reorder_selected_shape(1))
    menu.addAction("▼ Lower Shape", lambda: state.reorder_selected_shape(-1))
    menu.addAction("📦 Triangulate 2D Mesh", state.triangulate_2d_mesh)
