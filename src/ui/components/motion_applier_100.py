"""Undoable runtime applier for all 100 Studio Motion Presets.

Works across ALL layer types (`GroupLayer`, `BoneLayer`, `VectorLayer`,
`ImageLayer`, `TextLayer`, `SwitchLayer`, `ParticleLayer`, `Mesh3DLayer`),
`doc.camera_tracks`, Layer Style FX tracks, and spawns real Particle/FX Vector
overlays for Energy, Weather, and Shape effects.
"""
from __future__ import annotations

import math

from src.core.interpolation.evaluator import evaluate_layer_transform
from src.core.math.vec2 import Vec2
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import Layer, ParticleLayer, TextLayer, VectorLayer
from src.core.model.shapes import ShapeStyle, VectorPath, VectorPoint, make_ellipse_path, make_rectangle_path
from src.core.model.types import InterpolationType
from src.core.presets.motion_catalog_100 import MOTION_PRESET_100_MAP
from src.state.studio_state import StudioState
from src.ui.components.layer_motion_dialog import (
    _anchor_f0,
    _auto_center_pivot_for_motion,
    _ensure_track,
    apply_layer_motion_preset,
)


def _kf_cycle(tr: KeyframeTrack, f0: int, f1: int, v0: float, vm: float, v1: float | None = None, *, additive: bool = False) -> None:
    _anchor_f0(tr, v0, f0)
    fm = f0 + max(2, (f1 - f0) // 2)
    tr.set_keyframe(f0, v0, InterpolationType.SMOOTH)
    tr.set_keyframe(fm, vm, InterpolationType.SMOOTH)
    kf = tr.set_keyframe(f1, v0 if v1 is None else v1, InterpolationType.CYCLE)
    kf.cycle_mode, kf.cycle_target, kf.cycle_additive = "absolute", f0, additive


def _spawn_particle_fx(state: StudioState, name: str, preset: str, *, count: int = 55, vel: float = 12.0, dir_deg: float = 90.0, spread: float = 40.0, grav: float = 0.2, life: float = 48.0, size: float = 6.0, color: str = "#FFFFFF") -> ParticleLayer:
    pl = ParticleLayer(
        name=name,
        particle_preset=preset,
        particle_count=count,
        velocity=vel,
        direction=dir_deg,
        spread=spread,
        gravity=grav,
        lifetime=life,
        particle_size=size,
        color_start=color,
        color_end=color,
        emitter_width=float(state.doc.width),
        emitter_height=float(state.doc.height) * 0.25,
    )
    pl.tracks["x"].default_value = float(state.doc.width) * 0.5
    pl.tracks["y"].default_value = float(state.doc.height) * 0.5
    state.doc.layers.append(pl)
    state.selected_layer_id = pl.id
    return pl


def _spawn_ring_fx(state: StudioState, name: str, color: str, f0: int, dur_f: int, *, strokes: int = 1, loop: bool = False) -> VectorLayer:
    cx = float(state.doc.width) * 0.5
    cy = float(state.doc.height) * 0.5
    paths = [
        make_ellipse_path(0.0, 0.0, 56.0 + i * 26.0, 56.0 + i * 26.0, ShapeStyle(fill_enabled=False, stroke_color=color, stroke_width=4.5 - i * 0.8))
        for i in range(strokes)
    ]
    vl = VectorLayer(name=name, paths=paths)
    vl.tracks["x"].default_value = cx
    vl.tracks["y"].default_value = cy
    f1 = f0 + dur_f
    for tr_s in (vl.tracks["scale_x"], vl.tracks["scale_y"]):
        tr_s.set_keyframe(f0, 0.15, InterpolationType.EASE_OUT)
        kf = tr_s.set_keyframe(f1, 2.6, InterpolationType.CYCLE if loop else InterpolationType.SMOOTH)
        if loop:
            kf.cycle_mode, kf.cycle_target = "absolute", f0
    vl.tracks["opacity"].set_keyframe(f0, 0.95, InterpolationType.EASE_OUT)
    kf_op = vl.tracks["opacity"].set_keyframe(f1, 0.0, InterpolationType.CYCLE if loop else InterpolationType.SMOOTH)
    if loop:
        kf_op.cycle_mode, kf_op.cycle_target = "absolute", f0
    state.doc.layers.append(vl)
    state.selected_layer_id = vl.id
    return vl


def _spawn_star_burst(state: StudioState, f0: int, dur_f: int) -> VectorLayer:
    cx = float(state.doc.width) * 0.5
    cy = float(state.doc.height) * 0.5
    pts: list[VectorPoint] = []
    for i in range(20):
        ang = (math.tau * i) / 20.0
        r = 140.0 if i % 2 == 0 else 58.0
        pts.append(VectorPoint(pos=Vec2(math.cos(ang) * r, math.sin(ang) * r)))
    vp = VectorPath(name="Hit Burst", points=pts, closed=True, style=ShapeStyle(fill_color="#FACC15", stroke_color="#EF4444", stroke_width=4.0))
    vl = VectorLayer(name="Star Hit Burst", paths=[vp])
    vl.tracks["x"].default_value = cx
    vl.tracks["y"].default_value = cy
    f1 = f0 + max(6, dur_f // 2)
    for tr_s in (vl.tracks["scale_x"], vl.tracks["scale_y"]):
        tr_s.set_keyframe(f0, 0.1, InterpolationType.BACK_OUT)
        tr_s.set_keyframe(f0 + max(3, dur_f // 5), 1.25, InterpolationType.SMOOTH)
        tr_s.set_keyframe(f1, 1.5, InterpolationType.SMOOTH)
    vl.tracks["opacity"].set_keyframe(f0, 1.0, InterpolationType.LINEAR)
    vl.tracks["opacity"].set_keyframe(f1, 0.0, InterpolationType.EASE_IN)
    state.doc.layers.append(vl)
    state.selected_layer_id = vl.id
    return vl


def _spawn_speed_lines(state: StudioState, f0: int, dur_f: int) -> VectorLayer:
    cx = float(state.doc.width) * 0.5
    cy = float(state.doc.height) * 0.5
    paths: list[VectorPath] = []
    for i in range(24):
        ang = (math.tau * i) / 24.0
        r0 = 200.0 + (i % 3) * 45.0
        r1 = 760.0
        paths.append(VectorPath(
            name=f"SL{i}",
            points=[
                VectorPoint(pos=Vec2(math.cos(ang) * r0, math.sin(ang) * r0)),
                VectorPoint(pos=Vec2(math.cos(ang) * r1, math.sin(ang) * r1)),
            ],
            closed=False,
            style=ShapeStyle(fill_enabled=False, stroke_color="#FFFFFF", stroke_width=3.5 if i % 2 == 0 else 2.0),
        ))
    vl = VectorLayer(name="Anime Speed Lines", paths=paths)
    vl.tracks["x"].default_value = cx
    vl.tracks["y"].default_value = cy
    kf = vl.tracks["rotation"].set_keyframe(f0, 0.0, InterpolationType.LINEAR)
    kf2 = vl.tracks["rotation"].set_keyframe(f0 + dur_f, 18.0, InterpolationType.CYCLE)
    kf2.cycle_mode, kf2.cycle_target, kf2.cycle_additive = "absolute", f0, True
    _kf_cycle(vl.tracks["scale_x"], f0, f0 + max(4, dur_f // 3), 1.0, 1.08)
    _kf_cycle(vl.tracks["scale_y"], f0, f0 + max(4, dur_f // 3), 1.0, 1.08)
    state.doc.layers.append(vl)
    state.selected_layer_id = vl.id
    return vl


def apply_motion_preset_100(state: StudioState, preset_id: str, duration_sec: float = 0.8) -> tuple[bool, str]:
    """Apply ANY of the 100 Studio Motion Presets cleanly in one undo transaction.

    Returns `(success, user_feedback_message)`.
    """
    preset = MOTION_PRESET_100_MAP.get(preset_id)
    if preset is None:
        return False, f"Unknown motion preset: {preset_id}"

    fps = max(1, int(getattr(state.doc, "fps", 24) or 24))
    dur_f = max(6, int(round(max(0.15, float(duration_sec)) * fps)))
    f0 = max(0, int(state.current_frame))
    f1 = f0 + dur_f
    fm = f0 + max(2, dur_f // 2)
    doc = state.doc
    lyr = state.get_selected_layer()

    # Fast delegation for presets that already match exact LayerMotion presets
    _direct_delegate = {
        "fade_in": "fade_in",
        "fade_out": "fade_out",
        "slide_up": "slide_up",
        "slide_down": "slide_down",
        "slide_left_right": "slide_left",
        "zoom_in_pop": "pop_in",
        "elastic_bounce_in": "elastic_stretch",
        "flip_in_xy": "flip_3d_x",
        "drop_and_thud": "drop_bounce",
        "whip_pan_blur": "slide_left_whip",
        "wipe_left_right": "slide_right_out",
        "char_squash_stretch": "elastic_stretch",
        "char_spring_damping": "elastic_stretch",
        "char_rubber_hose": "loop_swing",
        "sh_liquid_blob": "loop_jelly",
        "sh_isometric_float": "loop_float",
        "sh_spinner_loader": "loop_spin",
        "sh_pendulum_swing": "loop_swing",
    }
    if preset_id in _direct_delegate and lyr is not None:
        ok = apply_layer_motion_preset(state, _direct_delegate[preset_id], duration_sec)
        return ok, f"Applied #{preset.number} {preset.title} to '{lyr.name}'"

    own_tx = state.begin_undo_transaction(f"Motion #{preset.number}: {preset.title}")
    msg = f"Applied #{preset.number} {preset.title}"
    try:
        # ---- 3. CAMERA PRESETS (21–30) ----
        if preset.category == "camera":
            ct = doc.camera_tracks
            if preset_id == "cam_dolly_in":
                tz = ct["zoom"]
                _anchor_f0(tz, tz.default_value, f0)
                tz.set_keyframe(f0, tz.default_value, InterpolationType.SMOOTH)
                tz.set_keyframe(f1, tz.default_value * 1.35, InterpolationType.SMOOTH)
            elif preset_id == "cam_dolly_out":
                tz = ct["zoom"]
                _anchor_f0(tz, tz.default_value, f0)
                tz.set_keyframe(f0, tz.default_value * 1.35, InterpolationType.SMOOTH)
                tz.set_keyframe(f1, max(0.2, tz.default_value), InterpolationType.SMOOTH)
            elif preset_id == "cam_truck_pan":
                tx = ct["x"]
                _anchor_f0(tx, tx.default_value, f0)
                tx.set_keyframe(f0, tx.default_value - 180.0, InterpolationType.SMOOTH)
                tx.set_keyframe(f1, tx.default_value + 180.0, InterpolationType.SMOOTH)
            elif preset_id == "cam_tilt_up_down":
                ty = ct["y"]
                _anchor_f0(ty, ty.default_value, f0)
                ty.set_keyframe(f0, ty.default_value + 140.0, InterpolationType.SMOOTH)
                ty.set_keyframe(f1, ty.default_value - 140.0, InterpolationType.SMOOTH)
            elif preset_id == "cam_shake_handheld":
                tn = ct["noise_amp"]
                tn.set_keyframe(f0, 8.0, InterpolationType.SMOOTH)
                tn.set_keyframe(f1, 6.0, InterpolationType.SMOOTH)
            elif preset_id == "cam_impact_shake":
                tn = ct["noise_amp"]
                _anchor_f0(tn, 0.0, f0)
                tn.set_keyframe(f0, 28.0, InterpolationType.EASE_OUT)
                tn.set_keyframe(f0 + max(4, dur_f // 2), 0.0, InterpolationType.SMOOTH)
            elif preset_id == "cam_dutch_roll":
                tr = ct["rotation"]
                _anchor_f0(tr, tr.default_value, f0)
                tr.set_keyframe(f0, tr.default_value, InterpolationType.SMOOTH)
                tr.set_keyframe(f1, tr.default_value + 12.0, InterpolationType.SMOOTH)
            elif preset_id == "cam_3d_orbit":
                tp = ct.setdefault("yaw_y", KeyframeTrack("yaw_y", 0.0))
                _anchor_f0(tp, tp.default_value, f0)
                tp.set_keyframe(f0, tp.default_value - 25.0, InterpolationType.SMOOTH)
                tp.set_keyframe(f1, tp.default_value + 25.0, InterpolationType.SMOOTH)
            elif preset_id == "cam_dolly_zoom":
                tz = ct.setdefault("zoom", KeyframeTrack("zoom", 1.0))
                tp = ct.setdefault("pitch_x", KeyframeTrack("pitch_x", 0.0))
                _anchor_f0(tz, tz.default_value, f0)
                _anchor_f0(tp, tp.default_value, f0)
                tz.set_keyframe(f0, tz.default_value, InterpolationType.SMOOTH)
                tz.set_keyframe(f1, tz.default_value * 1.45, InterpolationType.SMOOTH)
                tp.set_keyframe(f0, tp.default_value, InterpolationType.SMOOTH)
                tp.set_keyframe(f1, tp.default_value + 12.0, InterpolationType.SMOOTH)
            elif preset_id == "cam_parallax_scroll":
                tx = ct.setdefault("x", KeyframeTrack("x", 0.0))
                tp = ct.setdefault("yaw_y", KeyframeTrack("yaw_y", 0.0))
                _anchor_f0(tx, tx.default_value, f0)
                _anchor_f0(tp, tp.default_value, f0)
                tx.set_keyframe(f0, tx.default_value - 120.0, InterpolationType.SMOOTH)
                tx.set_keyframe(f1, tx.default_value + 120.0, InterpolationType.SMOOTH)
                tp.set_keyframe(f0, -8.0, InterpolationType.SMOOTH)
                tp.set_keyframe(f1, 8.0, InterpolationType.SMOOTH)
            msg += " (Camera Tracks)"

        # ---- 6 & 7. PARTICLE / WEATHER / SHAPE SPAWNERS ----
        elif preset_id in (
            "fx_sparks_burst", "fx_smoke_puff", "fx_explosion_blast", "fx_lightning_arc",
            "fx_energy_aura", "fx_confetti_pop", "fx_magic_dust", "wx_rain_streaks",
            "wx_snowfall_drift", "wx_fire_flicker", "wx_water_splash", "wx_fog_mist",
            "wx_leaves_falling", "wx_floating_bubbles", "wx_sun_god_rays",
        ):
            spec = {
                "fx_sparks_burst": ("Sparks & Embers", "sparks", dict(count=70, vel=18.0, dir_deg=-90.0, spread=120.0, grav=0.35, color="#FACC15", size=5.0)),
                "fx_smoke_puff": ("Smoke Puff", "smoke", dict(count=36, vel=5.0, dir_deg=-90.0, spread=80.0, grav=-0.08, color="#CBD5E1", size=18.0)),
                "fx_explosion_blast": ("Explosion Blast", "fire", dict(count=85, vel=20.0, dir_deg=-90.0, spread=360.0, grav=0.18, color="#F97316", size=14.0)),
                "fx_lightning_arc": ("Lightning Arc", "sparks", dict(count=50, vel=24.0, dir_deg=90.0, spread=35.0, grav=0.0, color="#7DD3FC", size=6.0)),
                "fx_energy_aura": ("Energy Aura", "sparks", dict(count=60, vel=10.0, dir_deg=-90.0, spread=60.0, grav=-0.12, color="#38BDF8", size=7.0)),
                "fx_confetti_pop": ("Confetti Pop", "confetti", dict(count=80, vel=14.0, dir_deg=-90.0, spread=110.0, grav=0.22, color="#F472B6", size=8.0)),
                "fx_magic_dust": ("Magic Dust", "sparkles", dict(count=65, vel=6.0, dir_deg=0.0, spread=360.0, grav=-0.03, color="#FEF08A", size=5.0)),
                "wx_rain_streaks": ("Rain Streaks", "rain", dict(count=120, vel=22.0, dir_deg=102.0, spread=10.0, grav=0.45, color="#93C5FD", size=5.0)),
                "wx_snowfall_drift": ("Snowfall Drift", "snow", dict(count=90, vel=3.2, dir_deg=90.0, spread=40.0, grav=0.03, color="#F8FAFC", size=6.0)),
                "wx_fire_flicker": ("Fire Flicker", "fire", dict(count=65, vel=8.5, dir_deg=-90.0, spread=45.0, grav=-0.18, color="#FB923C", size=12.0)),
                "wx_water_splash": ("Water Splash", "rain", dict(count=75, vel=15.0, dir_deg=-90.0, spread=95.0, grav=0.45, color="#38BDF8", size=6.0)),
                "wx_fog_mist": ("Fog / Mist", "fog", dict(count=38, vel=2.2, dir_deg=0.0, spread=20.0, grav=0.0, color="#E2E8F0", size=34.0)),
                "wx_leaves_falling": ("Falling Leaves", "leaves", dict(count=48, vel=4.0, dir_deg=105.0, spread=55.0, grav=0.05, color="#4ADE80", size=10.0)),
                "wx_floating_bubbles": ("Floating Bubbles", "bubbles", dict(count=40, vel=3.8, dir_deg=-90.0, spread=40.0, grav=-0.06, color="#7DD3FC", size=10.0)),
                "wx_sun_god_rays": ("Sun God Rays", "sparkles", dict(count=32, vel=2.5, dir_deg=120.0, spread=20.0, grav=0.0, color="#FEF08A", size=24.0)),
            }
            nm, pr, kw = spec[preset_id]
            _spawn_particle_fx(state, nm, pr, **kw)
            if preset_id == "fx_explosion_blast":
                _spawn_ring_fx(state, "Explosion Shockwave", "#FDBA74", f0, dur_f)
                doc.camera_tracks["noise_amp"].set_keyframe(f0, 22.0, InterpolationType.EASE_OUT)
                doc.camera_tracks["noise_amp"].set_keyframe(f0 + max(5, dur_f // 2), 0.0, InterpolationType.SMOOTH)
            msg += f" (Created '{nm}' Layer)"

        elif preset_id in ("fx_shockwave_ripple", "wx_water_ripple", "sh_pulse_rings", "ui_ripple_click"):
            col_map = {
                "fx_shockwave_ripple": "#38BDF8",
                "wx_water_ripple": "#0EA5E9",
                "sh_pulse_rings": "#22D3EE",
                "ui_ripple_click": "#60A5FA",
            }
            _spawn_ring_fx(
                state,
                preset.title,
                col_map[preset_id],
                f0,
                dur_f,
                strokes=3 if preset_id in ("wx_water_ripple", "sh_pulse_rings") else 1,
                loop=(preset_id == "sh_pulse_rings"),
            )
            msg += f" (Created '{preset.title}' Layer)"

        elif preset_id == "fx_star_hit_burst":
            _spawn_star_burst(state, f0, dur_f)
            msg += " (Created Hit Burst Layer)"

        elif preset_id == "sh_speed_lines":
            _spawn_speed_lines(state, f0, dur_f)
            msg += " (Created Anime Speed Lines)"

        elif preset_id == "fx_laser_sweep":
            cy = float(doc.height) * 0.5
            vp = make_rectangle_path(-float(doc.width) * 0.6, -5.0, float(doc.width) * 1.2, 10.0, ShapeStyle(fill_color="#EF4444", stroke_color="#FEF08A", stroke_width=3.0))
            vl = VectorLayer(name="Laser Beam Sweep", paths=[vp])
            vl.tracks["x"].default_value = float(doc.width) * 0.5
            vl.tracks["y"].set_keyframe(f0, cy - 220.0, InterpolationType.EASE_OUT)
            vl.tracks["y"].set_keyframe(f1, cy + 220.0, InterpolationType.SMOOTH)
            vl.tracks["opacity"].set_keyframe(f0, 0.0, InterpolationType.LINEAR)
            vl.tracks["opacity"].set_keyframe(f0 + 3, 1.0, InterpolationType.LINEAR)
            vl.tracks["opacity"].set_keyframe(f1, 0.0, InterpolationType.EASE_IN)
            vl.outer_glow_enabled = True
            vl.outer_glow_color = "#EF4444"
            vl.outer_glow_radius = 18.0
            doc.layers.append(vl)
            state.selected_layer_id = vl.id
            msg += " (Created Laser Beam Layer)"

        # ---- LAYER-TARGETED PRESETS ----
        else:
            if lyr is None:
                return False, f"Select a layer first to apply '{preset.title}'."
            _auto_center_pivot_for_motion(lyr, float(f0))
            tf = evaluate_layer_transform(lyr, float(f0))
            bx, by, bsx, bsy, brot, bop = tf.x, tf.y, tf.scale_x, tf.scale_y, tf.rotation, tf.opacity
            tr_x = _ensure_track(lyr, "x", bx)
            tr_y = _ensure_track(lyr, "y", by)
            tr_sx = _ensure_track(lyr, "scale_x", bsx)
            tr_sy = _ensure_track(lyr, "scale_y", bsy)
            tr_rot = _ensure_track(lyr, "rotation", brot)
            tr_op = _ensure_track(lyr, "opacity", bop)

            # Text kinetic presets (Category 4)
            if preset.category == "text" and isinstance(lyr, TextLayer):
                t_mode_map = {
                    "txt_typewriter": "typing",
                    "txt_split_word": "word_pop",
                    "txt_letter_cascade": "char_wave",
                    "txt_kinetic_stretch": "elastic_stretch",
                    "txt_marker_sweep": "reveal_clip",
                    "txt_underline_draw": "reveal_clip",
                    "txt_glitch_decode": "glitch",
                    "txt_3d_extrude_rot": "flip_3d_x",
                    "txt_neon_flicker": "glitch",
                    "txt_counter_roll": "type_bounce",
                }
                lyr.motion_mode = t_mode_map.get(preset_id, "pop")
                lyr.typing_start_frame = f0
                if preset_id == "txt_marker_sweep":
                    lyr.box_enabled = True
                    lyr.box_style = "solid"
                    lyr.box_color = "#FACC15"
                    lyr.box_alpha = 255
                    lyr.text_color = "#111827"
                elif preset_id == "txt_3d_extrude_rot":
                    lyr.extrude_3d_depth = 14.0
                elif preset_id == "txt_neon_flicker":
                    lyr.text_glow_color = "#38BDF8"
                    lyr.text_glow_radius = 22.0
            elif preset_id in ("blur_to_sharp",):
                tr_b = _ensure_track(lyr, "layer_blur", 0.0)
                _anchor_f0(tr_b, 0.0, f0)
                tr_b.set_keyframe(f0, 26.0, InterpolationType.EASE_OUT)
                tr_b.set_keyframe(f1, 0.0, InterpolationType.SMOOTH)
                _anchor_f0(tr_op, bop, f0)
                tr_op.set_keyframe(f0, 0.15, InterpolationType.EASE_OUT)
                tr_op.set_keyframe(f1, max(0.05, bop), InterpolationType.SMOOTH)
            elif preset_id == "expand_unfold":
                _anchor_f0(tr_sx, bsx, f0)
                tr_sx.set_keyframe(f0, 0.04, InterpolationType.EASE_OUT)
                tr_sx.set_keyframe(f1, bsx, InterpolationType.SMOOTH)
            elif preset_id in ("cross_dissolve", "ui_tooltip_nudge"):
                _anchor_f0(tr_op, bop, f0)
                _anchor_f0(tr_y, by, f0)
                tr_op.set_keyframe(f0, 0.0, InterpolationType.SMOOTH)
                tr_op.set_keyframe(f1, max(0.05, bop), InterpolationType.SMOOTH)
                if preset_id == "ui_tooltip_nudge":
                    tr_y.set_keyframe(f0, by + 18.0, InterpolationType.EASE_OUT)
                    tr_y.set_keyframe(f1, by, InterpolationType.SMOOTH)
            elif preset_id == "iris_close_open":
                _anchor_f0(tr_sx, bsx, f0)
                _anchor_f0(tr_sy, bsy, f0)
                tr_sx.set_keyframe(f0, bsx, InterpolationType.EASE_IN)
                tr_sy.set_keyframe(f0, bsy, InterpolationType.EASE_IN)
                tr_sx.set_keyframe(f1, 0.0, InterpolationType.SMOOTH)
                tr_sy.set_keyframe(f1, 0.0, InterpolationType.SMOOTH)
            elif preset_id == "zoom_through":
                _anchor_f0(tr_sx, bsx, f0)
                _anchor_f0(tr_sy, bsy, f0)
                _anchor_f0(tr_op, bop, f0)
                tr_sx.set_keyframe(f0, bsx, InterpolationType.EASE_IN)
                tr_sy.set_keyframe(f0, bsy, InterpolationType.EASE_IN)
                tr_sx.set_keyframe(f1, bsx * 4.5, InterpolationType.SMOOTH)
                tr_sy.set_keyframe(f1, bsy * 4.5, InterpolationType.SMOOTH)
                tr_op.set_keyframe(f0, max(0.05, bop), InterpolationType.EASE_IN)
                tr_op.set_keyframe(f1, 0.0, InterpolationType.SMOOTH)
            elif preset_id == "page_peel_turn":
                tr_ry = _ensure_track(lyr, "rotate_y", 0.0)
                tr_sk = _ensure_track(lyr, "shear_x", 0.0)
                _anchor_f0(tr_ry, 0.0, f0)
                _anchor_f0(tr_sk, 0.0, f0)
                tr_ry.set_keyframe(f0, 0.0, InterpolationType.EASE_IN)
                tr_ry.set_keyframe(f1, -95.0, InterpolationType.SMOOTH)
                tr_sk.set_keyframe(f0, 0.0, InterpolationType.EASE_IN)
                tr_sk.set_keyframe(f1, 0.35, InterpolationType.SMOOTH)
            elif preset_id == "luma_ink_bleed":
                lyr.outer_glow_enabled = True
                lyr.outer_glow_color = "#FFFFFF"
                tr_gl = _ensure_track(lyr, "outer_glow_radius", 8.0)
                tr_gl.set_keyframe(f0, 4.0, InterpolationType.EASE_IN)
                tr_gl.set_keyframe(f1, 64.0, InterpolationType.SMOOTH)
                tr_op.set_keyframe(f0, max(0.05, bop), InterpolationType.EASE_IN)
                tr_op.set_keyframe(f1, 0.0, InterpolationType.SMOOTH)
            elif preset_id == "shatter_fracture":
                tr_px = _ensure_track(lyr, "pixelation", 0)
                tr_px.set_keyframe(f0, 1, InterpolationType.EASE_IN)
                tr_px.set_keyframe(f1, 36, InterpolationType.SMOOTH)
                tr_op.set_keyframe(f0, max(0.05, bop), InterpolationType.EASE_IN)
                tr_op.set_keyframe(f1, 0.0, InterpolationType.SMOOTH)
            elif preset_id == "morph_cut":
                _kf_cycle(tr_sx, f0, f1, bsx, bsx * 1.25)
                _kf_cycle(tr_sy, f0, f1, bsy, bsy * 0.78)
            elif preset_id == "char_anticipation":
                _anchor_f0(tr_x, bx, f0)
                _anchor_f0(tr_sx, bsx, f0)
                _anchor_f0(tr_sy, bsy, f0)
                f_wind = f0 + max(2, dur_f // 4)
                tr_x.set_keyframe(f0, bx, InterpolationType.SMOOTH)
                tr_x.set_keyframe(f_wind, bx - 48.0, InterpolationType.SMOOTH)
                tr_x.set_keyframe(f1, bx + 210.0, InterpolationType.BACK_OUT)
                tr_sx.set_keyframe(f_wind, bsx * 0.86, InterpolationType.SMOOTH)
                tr_sy.set_keyframe(f_wind, bsy * 1.14, InterpolationType.SMOOTH)
                tr_sx.set_keyframe(f1, bsx, InterpolationType.SMOOTH)
                tr_sy.set_keyframe(f1, bsy, InterpolationType.SMOOTH)
            elif preset_id == "char_follow_through":
                tr_sk = _ensure_track(lyr, "shear_x", 0.0)
                _anchor_f0(tr_sk, 0.0, f0)
                for frac, sv in ((0.0, 0.0), (0.25, -0.22), (0.50, 0.14), (0.75, -0.07), (1.0, 0.0)):
                    tr_sk.set_keyframe(f0 + int(round(frac * dur_f)), sv, InterpolationType.SMOOTH)
            elif preset_id in ("char_walk_cycle", "char_run_cycle"):
                fast = (preset_id == "char_run_cycle")
                lift = 36.0 if fast else 18.0
                tilt = 9.0 if fast else 4.0
                _kf_cycle(tr_y, f0, f0 + max(6, dur_f // 2), by, by - lift)
                _kf_cycle(tr_rot, f0, f1, brot - tilt, brot + tilt)
            elif preset_id == "char_idle_breathing":
                _kf_cycle(tr_sy, f0, f0 + max(10, dur_f * 2), bsy, bsy * 1.05)
                _kf_cycle(tr_y, f0, f0 + max(10, dur_f * 2), by, by - 5.0)
            elif preset_id == "char_eye_blink":
                _anchor_f0(tr_sy, bsy, f0)
                tr_sy.set_keyframe(f0, bsy, InterpolationType.SMOOTH)
                tr_sy.set_keyframe(f0 + 3, bsy * 0.08, InterpolationType.SMOOTH)
                tr_sy.set_keyframe(f0 + 6, bsy, InterpolationType.SMOOTH)
            elif preset_id == "char_lipsync_snap":
                step = max(2, dur_f // 6)
                for i, sy_m in enumerate((1.0, 1.18, 0.88, 1.14, 0.92, 1.08, 1.0)):
                    kf = tr_sy.set_keyframe(f0 + i * step, bsy * sy_m, InterpolationType.CYCLE if i == 6 else InterpolationType.STEP)
                    if i == 6:
                        kf.cycle_mode, kf.cycle_target = "absolute", f0
            elif preset_id in ("wx_wind_sway", "gl_liquid_wave"):
                tr_sk = _ensure_track(lyr, "shear_x", 0.0)
                _kf_cycle(tr_sk, f0, f0 + max(12, dur_f), -0.10, 0.10)
            elif preset_id == "gl_rgb_split":
                lyr.outer_glow_enabled = True
                lyr.outer_glow_color = "#00E5FF"
                tr_x.set_keyframe(f0, bx - 10.0, InterpolationType.STEP)
                tr_x.set_keyframe(f0 + 2, bx + 10.0, InterpolationType.STEP)
                tr_x.set_keyframe(f0 + 4, bx - 6.0, InterpolationType.STEP)
                tr_x.set_keyframe(f0 + 6, bx, InterpolationType.STEP)
            elif preset_id == "gl_vhs_tracking":
                lyr.comp_noise = max(int(getattr(lyr, "comp_noise", 0)), 26)
                tr_x.set_keyframe(f0, bx, InterpolationType.STEP)
                tr_x.set_keyframe(f0 + 3, bx + 22.0, InterpolationType.STEP)
                tr_x.set_keyframe(f0 + 5, bx - 14.0, InterpolationType.STEP)
                tr_x.set_keyframe(f0 + 8, bx, InterpolationType.STEP)
            elif preset_id == "gl_digital_blocks":
                tr_px = _ensure_track(lyr, "pixelation", 0)
                for i, pv in enumerate((1, 14, 4, 20, 8, 1)):
                    tr_px.set_keyframe(f0 + i * max(2, dur_f // 5), pv, InterpolationType.STEP)
            elif preset_id == "gl_hologram_scan":
                lyr.fill_overlay_enabled = True
                lyr.fill_overlay_color = "#38BDF8"
                lyr.fill_overlay_opacity = 0.45
                _kf_cycle(tr_op, f0, f0 + 8, max(0.2, bop * 0.55), max(0.2, bop))
            elif preset_id in ("gl_neon_pulse", "ui_focus_ring_pulse"):
                lyr.outer_glow_enabled = True
                lyr.outer_glow_color = "#38BDF8"
                tr_gi = _ensure_track(lyr, "outer_glow_intensity", 0.85)
                _kf_cycle(tr_gi, f0, f1, 0.35, 1.45)
            elif preset_id in ("gl_light_sweep", "ui_skeleton_shimmer", "sh_bg_gradient"):
                lyr.gradient_overlay_enabled = True
                lyr.gradient_overlay_opacity = 0.55
                tr_ga = _ensure_track(lyr, "gradient_overlay_angle", 90.0)
                _kf_cycle(tr_ga, f0, f1, 0.0, 180.0, 360.0, additive=True)
            elif preset_id == "gl_film_burn":
                lyr.art_style = "vintage"
                lyr.comp_noise = max(int(getattr(lyr, "comp_noise", 0)), 18)
                lyr.outer_glow_enabled = True
                lyr.outer_glow_color = "#F97316"
                _kf_cycle(_ensure_track(lyr, "outer_glow_intensity", 0.8), f0, f1, 0.2, 1.2)
            elif preset_id == "gl_kaleidoscope":
                lyr.repeat_mode = "radial"
                lyr.repeat_count = 6
                _kf_cycle(tr_rot, f0, f1, brot, brot + 180.0, brot + 360.0, additive=True)
            elif preset_id == "gl_strobe_flash":
                step = max(2, dur_f // 8)
                for i in range(9):
                    tr_op.set_keyframe(f0 + i * step, bop if i % 2 == 0 else 0.12, InterpolationType.STEP)
            elif preset_id == "sh_svg_line_draw":
                if isinstance(lyr, VectorLayer) and lyr.paths:
                    for vp in lyr.paths:
                        tr_se = _ensure_track(lyr, f"stroke_end:{vp.id}", 1.0)
                        tr_se.set_keyframe(f0, 0.0, InterpolationType.EASE_OUT)
                        tr_se.set_keyframe(f1, 1.0, InterpolationType.SMOOTH)
                else:
                    _anchor_f0(tr_sx, bsx, f0)
                    tr_sx.set_keyframe(f0, 0.02, InterpolationType.EASE_OUT)
                    tr_sx.set_keyframe(f1, bsx, InterpolationType.SMOOTH)
            elif preset_id == "sh_orbit_satellites":
                tr_x.set_keyframe(f0, bx + 90.0, InterpolationType.SMOOTH)
                tr_x.set_keyframe(f0 + dur_f // 4, bx, InterpolationType.SMOOTH)
                tr_x.set_keyframe(fm, bx - 90.0, InterpolationType.SMOOTH)
                tr_x.set_keyframe(f0 + (3 * dur_f) // 4, bx, InterpolationType.SMOOTH)
                kx = tr_x.set_keyframe(f1, bx + 90.0, InterpolationType.CYCLE)
                kx.cycle_mode, kx.cycle_target = "absolute", f0
                tr_y.set_keyframe(f0, by, InterpolationType.SMOOTH)
                tr_y.set_keyframe(f0 + dur_f // 4, by - 55.0, InterpolationType.SMOOTH)
                tr_y.set_keyframe(fm, by, InterpolationType.SMOOTH)
                tr_y.set_keyframe(f0 + (3 * dur_f) // 4, by + 55.0, InterpolationType.SMOOTH)
                ky = tr_y.set_keyframe(f1, by, InterpolationType.CYCLE)
                ky.cycle_mode, ky.cycle_target = "absolute", f0
            elif preset_id == "sh_heartbeat_pulse":
                s = max(2, dur_f // 8)
                for off, mul in ((0, 1.0), (s, 1.18), (s * 2, 1.02), (s * 3, 1.14), (s * 4, 1.0)):
                    for tr_s, bv in ((tr_sx, bsx), (tr_sy, bsy)):
                        kf = tr_s.set_keyframe(f0 + off, bv * mul, InterpolationType.CYCLE if off == s * 4 else InterpolationType.SMOOTH)
                        if off == s * 4:
                            kf.cycle_mode, kf.cycle_target = "absolute", f0
            elif preset_id == "ui_card_lift":
                lyr.drop_shadow = True
                _anchor_f0(tr_y, by, f0)
                tr_y.set_keyframe(f0, by, InterpolationType.EASE_OUT)
                tr_y.set_keyframe(f1, by - 16.0, InterpolationType.SMOOTH)
                tr_so = _ensure_track(lyr, "shadow_offset", 10.0)
                tr_so.set_keyframe(f0, 6.0, InterpolationType.EASE_OUT)
                tr_so.set_keyframe(f1, 24.0, InterpolationType.SMOOTH)
            elif preset_id == "ui_3d_card_tilt":
                _kf_cycle(_ensure_track(lyr, "rotate_y", 0.0), f0, f1, -18.0, 18.0)
                _kf_cycle(_ensure_track(lyr, "rotate_x", 0.0), f0, f1, 8.0, -8.0)
            elif preset_id == "ui_magnetic_btn":
                _kf_cycle(tr_x, f0, f1, bx - 14.0, bx + 14.0)
                _kf_cycle(tr_sx, f0, f1, bsx, bsx * 1.06)
                _kf_cycle(tr_sy, f0, f1, bsy, bsy * 1.06)
            elif preset_id == "ui_toggle_slide":
                _anchor_f0(tr_x, bx, f0)
                tr_x.set_keyframe(f0, bx, InterpolationType.EASE_OUT)
                tr_x.set_keyframe(f1, bx + 64.0, InterpolationType.SMOOTH)
            elif preset_id == "ui_accordion_expand":
                _anchor_f0(tr_sy, bsy, f0)
                tr_sy.set_keyframe(f0, 0.04, InterpolationType.EASE_OUT)
                tr_sy.set_keyframe(f1, bsy, InterpolationType.SMOOTH)
            elif preset_id == "ui_toast_slide":
                _anchor_f0(tr_y, by, f0)
                _anchor_f0(tr_op, bop, f0)
                tr_y.set_keyframe(f0, by + 120.0, InterpolationType.EASE_OUT)
                tr_y.set_keyframe(f0 + max(3, dur_f // 4), by, InterpolationType.SMOOTH)
                tr_y.set_keyframe(f0 + max(6, (dur_f * 3) // 4), by, InterpolationType.EASE_IN)
                tr_y.set_keyframe(f1 + dur_f // 2, by + 120.0, InterpolationType.SMOOTH)
                tr_op.set_keyframe(f0, 0.0, InterpolationType.EASE_OUT)
                tr_op.set_keyframe(f0 + max(3, dur_f // 4), max(0.05, bop), InterpolationType.SMOOTH)
                tr_op.set_keyframe(f1 + dur_f // 2, 0.0, InterpolationType.SMOOTH)
            else:
                # Non-text fallback for any kinetic typography ID applied onto a Group/Vector/Image
                _anchor_f0(tr_sx, bsx, f0)
                _anchor_f0(tr_sy, bsy, f0)
                tr_sx.set_keyframe(f0, bsx * 0.25, InterpolationType.BACK_OUT)
                tr_sy.set_keyframe(f0, bsy * 0.25, InterpolationType.BACK_OUT)
                tr_sx.set_keyframe(f1, bsx, InterpolationType.SMOOTH)
                tr_sy.set_keyframe(f1, bsy, InterpolationType.SMOOTH)
            msg += f" → '{lyr.name}'"
    finally:
        if own_tx:
            state.commit_undo_transaction()

    state.scene_dirty.emit()
    state.document_changed.emit()
    return True, msg
