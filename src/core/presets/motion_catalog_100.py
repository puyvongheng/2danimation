"""Catalog of 100 Studio Motion Presets across 10 categories (ZERO PySide6 imports).

Single source of truth for the unified Styles & Motion Studio panel,
Command Palette, `motion_applier_100.py`, and headless automated tests.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MotionPreset100:
    id: str
    number: int
    category: str
    title: str
    description: str
    icon_key: str
    target_kind: str  # "layer" | "camera" | "text" | "particle" | "fx" | "shape" | "ui"


MOTION_CATEGORIES_100: tuple[tuple[str, str], ...] = (
    ("all", "All (100)"),
    ("entrances", "1. Entrances"),
    ("exits", "2. Exits"),
    ("camera", "3. Camera"),
    ("text", "4. Text"),
    ("character", "5. Cartoon"),
    ("particles", "6. Particles"),
    ("weather", "7. Weather"),
    ("glitch", "8. Glitch/FX"),
    ("loops", "9. Loops"),
    ("ui", "10. UI"),
)

MOTION_PRESETS_100: tuple[MotionPreset100, ...] = (
    # 1. Entrances & Pop-Ins (1–10)
    MotionPreset100("fade_in", 1, "entrances", "Fade In", "Smooth opacity reveal from 0% to 100%", "fade", "layer"),
    MotionPreset100("slide_up", 2, "entrances", "Slide Up", "Enters upward from below with easing", "slide_u", "layer"),
    MotionPreset100("slide_down", 3, "entrances", "Slide Down", "Drops smoothly into place from above", "slide_d", "layer"),
    MotionPreset100("slide_left_right", 4, "entrances", "Slide Left / Right", "Enters horizontally from either edge", "slide_l", "layer"),
    MotionPreset100("zoom_in_pop", 5, "entrances", "Zoom In Pop", "Scales 0% to 100% with slight overshoot", "pop", "layer"),
    MotionPreset100("elastic_bounce_in", 6, "entrances", "Elastic Bounce In", "Springs past target scale before settling", "elastic", "layer"),
    MotionPreset100("flip_in_xy", 7, "entrances", "Flip In X/Y", "3D card flip reveal along X/Y axis", "flip3d", "layer"),
    MotionPreset100("expand_unfold", 8, "entrances", "Expand / Unfold", "Opens outward from center or folded edge", "expand", "layer"),
    MotionPreset100("blur_to_sharp", 9, "entrances", "Blur-to-Sharp Reveal", "Gaussian blur into crisp focus", "blur", "fx"),
    MotionPreset100("drop_and_thud", 10, "entrances", "Drop & Thud", "Falls under gravity with landing squash", "jump", "layer"),

    # 2. Exits & Transitions (11–20)
    MotionPreset100("fade_out", 11, "exits", "Fade Out", "Smooth opacity dissolve to transparent", "fade", "layer"),
    MotionPreset100("whip_pan_blur", 12, "exits", "Whip Pan Blur", "Fast horizontal swipe with blur", "whip", "layer"),
    MotionPreset100("cross_dissolve", 13, "exits", "Cross Dissolve", "Seamless opacity blend transition", "dissolve", "layer"),
    MotionPreset100("wipe_left_right", 14, "exits", "Wipe Left / Right", "Linear slide-and-fade edge wipe", "slide_r", "layer"),
    MotionPreset100("iris_close_open", 15, "exits", "Iris Close / Open", "Scales down tightly into center point", "ring", "layer"),
    MotionPreset100("zoom_through", 16, "exits", "Zoom Through", "Pushes past subject into next scene", "zoom_in", "layer"),
    MotionPreset100("page_peel_turn", 17, "exits", "Page Peel / Turn", "3D curl & twist away from edge", "flip3d", "layer"),
    MotionPreset100("luma_ink_bleed", 18, "exits", "Luma / Ink Bleed", "Bright dissolve with glow spread", "glow", "fx"),
    MotionPreset100("shatter_fracture", 19, "exits", "Shatter / Fracture", "Pixelated burst & scatter exit", "shatter", "fx"),
    MotionPreset100("morph_cut", 20, "exits", "Morph Cut", "Smooth elastic scale-skew blend", "blob", "layer"),

    # 3. Camera & Cinematography (21–30)
    MotionPreset100("cam_dolly_in", 21, "camera", "Slow Push-In (Dolly In)", "Subtle forward zoom to build focus", "zoom_in", "camera"),
    MotionPreset100("cam_dolly_out", 22, "camera", "Pull-Back (Dolly Out)", "Moves backward to reveal scene", "zoom_out", "camera"),
    MotionPreset100("cam_truck_pan", 23, "camera", "Truck / Pan", "Steady horizontal glide across scene", "slide_r", "camera"),
    MotionPreset100("cam_tilt_up_down", 24, "camera", "Tilt Up / Down", "Vertical camera pivot reveal", "slide_u", "camera"),
    MotionPreset100("cam_shake_handheld", 25, "camera", "Camera Shake (Handheld)", "Organic micro-jitter for realism", "shake", "camera"),
    MotionPreset100("cam_impact_shake", 26, "camera", "Impact Shake", "Short high-intensity hit jolt", "slam", "camera"),
    MotionPreset100("cam_dutch_roll", 27, "camera", "Dutch Angle Roll", "Tilts horizon line for tension", "swing", "camera"),
    MotionPreset100("cam_3d_orbit", 28, "camera", "3D Orbit / Arc", "Circles smoothly around subject", "spin", "camera"),
    MotionPreset100("cam_dolly_zoom", 29, "camera", "Dolly Zoom (Vertigo)", "Zooms lens while dollying opposite", "expand", "camera"),
    MotionPreset100("cam_parallax_scroll", 30, "camera", "Parallax Scroll", "Multi-layer depth glide motion", "wave", "camera"),

    # 4. Kinetic Typography & Text (31–40)
    MotionPreset100("txt_typewriter", 31, "text", "Typewriter", "Reveals text char-by-char with cursor", "type", "text"),
    MotionPreset100("txt_split_word", 32, "text", "Split Word Stagger", "Words pop in sequentially", "pop", "text"),
    MotionPreset100("txt_letter_cascade", 33, "text", "Letter Cascade", "Letters wave or drop in order", "wave", "text"),
    MotionPreset100("txt_kinetic_stretch", 34, "text", "Kinetic Stretch", "Dynamic elastic beat stretch", "elastic", "text"),
    MotionPreset100("txt_marker_sweep", 35, "text", "Highlight Marker Sweep", "Animated color bar behind text", "expand", "text"),
    MotionPreset100("txt_underline_draw", 36, "text", "Underline Draw", "Stroke draws left-to-right under text", "line", "text"),
    MotionPreset100("txt_glitch_decode", 37, "text", "Glitch Text Decode", "Scrambled flicker decode flash", "glitch", "text"),
    MotionPreset100("txt_3d_extrude_rot", 38, "text", "3D Extrude Rotate", "Block text tilts/spins in 3D", "flip3d", "text"),
    MotionPreset100("txt_neon_flicker", 39, "text", "Neon Flicker On", "Power-on buzz & glow flicker", "glow", "text"),
    MotionPreset100("txt_counter_roll", 40, "text", "Counter Roll / Odometer", "Animated counting pop cadence", "pulse", "text"),

    # 5. Character & Cartoon Physics (41–50)
    MotionPreset100("char_squash_stretch", 41, "character", "Squash & Stretch", "Volume-preserving elastic rubber", "elastic", "layer"),
    MotionPreset100("char_anticipation", 42, "character", "Anticipation Pullback", "Small wind-up before fast move", "whip", "layer"),
    MotionPreset100("char_follow_through", 43, "character", "Follow-Through & Overlap", "Secondary lag wobble after stop", "swing", "layer"),
    MotionPreset100("char_walk_cycle", 44, "character", "Walk Cycle", "Looping stride bob & sway", "jump", "layer"),
    MotionPreset100("char_run_cycle", 45, "character", "Run Cycle", "Forward lean & fast bounce loop", "whip", "layer"),
    MotionPreset100("char_idle_breathing", 46, "character", "Idle Breathing", "Subtle vertical rise/fall loop", "float", "layer"),
    MotionPreset100("char_eye_blink", 47, "character", "Eye Blink", "Quick vertical close/open snap", "blink", "layer"),
    MotionPreset100("char_lipsync_snap", 48, "character", "Lip-Sync Phoneme Snap", "Rhythmic stepped speech pulse", "pulse", "layer"),
    MotionPreset100("char_rubber_hose", 49, "character", "Rubber Hose Swing", "Bendy boneless arc swing loop", "swing", "layer"),
    MotionPreset100("char_spring_damping", 50, "character", "Spring Damping", "Soft wobble settling after stop", "elastic", "layer"),

    # 6. Particles & Energy FX (51–60)
    MotionPreset100("fx_sparks_burst", 51, "particles", "Sparks & Ember Burst", "Glowing fragments erupting outward", "spark", "particle"),
    MotionPreset100("fx_smoke_puff", 52, "particles", "Smoke Puff", "Soft expanding cloud dissipating", "cloud", "particle"),
    MotionPreset100("fx_explosion_blast", 53, "particles", "Explosion Blast", "Core flash + shockwave + debris", "slam", "particle"),
    MotionPreset100("fx_lightning_arc", 54, "particles", "Lightning Arc", "Jagged electric bolt flicker", "bolt", "particle"),
    MotionPreset100("fx_energy_aura", 55, "particles", "Energy Charge Aura", "Rising power rings & glowing wisps", "glow", "particle"),
    MotionPreset100("fx_laser_sweep", 56, "particles", "Laser Beam Sweep", "High-intensity sweeping beam", "line", "shape"),
    MotionPreset100("fx_confetti_pop", 57, "particles", "Confetti Pop", "Colorful paper fluttering down", "spark", "particle"),
    MotionPreset100("fx_magic_dust", 58, "particles", "Magic Dust Trail", "Sparkling trail along motion", "spark", "particle"),
    MotionPreset100("fx_shockwave_ripple", 59, "particles", "Shockwave Ripple", "Expanding circular impact ring", "ring", "shape"),
    MotionPreset100("fx_star_hit_burst", 60, "particles", "Star / Radial Hit Burst", "Sharp comic spikes on impact", "pop", "shape"),

    # 7. Weather & Nature FX (61–70)
    MotionPreset100("wx_rain_streaks", 61, "weather", "Rain Streaks", "Diagonal falling rain & splashes", "rain", "particle"),
    MotionPreset100("wx_snowfall_drift", 62, "weather", "Snowfall Drift", "Gently swaying snow flakes", "snow", "particle"),
    MotionPreset100("wx_wind_sway", 63, "weather", "Wind Sway", "Rhythmic gust shear sway loop", "wave", "layer"),
    MotionPreset100("wx_fire_flicker", 64, "weather", "Fire Flicker", "Rising orange/yellow flames", "fire", "particle"),
    MotionPreset100("wx_water_ripple", 65, "weather", "Water Ripple", "Concentric liquid rings spreading", "ring", "shape"),
    MotionPreset100("wx_water_splash", 66, "weather", "Water Splash", "Upward crown & flying droplets", "drop", "particle"),
    MotionPreset100("wx_fog_mist", 67, "weather", "Fog / Mist Drift", "Low-opacity drifting mist layer", "cloud", "particle"),
    MotionPreset100("wx_leaves_falling", 68, "weather", "Leaves Falling", "Tumbling foliage drifting down", "leaf", "particle"),
    MotionPreset100("wx_floating_bubbles", 69, "weather", "Floating Bubbles", "Translucent rising wobble bubbles", "ring", "particle"),
    MotionPreset100("wx_sun_god_rays", 70, "weather", "Sun Rays / God Rays", "Soft angled shifting light shafts", "glow", "particle"),

    # 8. Glow, Glitch & Distortion (71–80)
    MotionPreset100("gl_rgb_split", 71, "glitch", "RGB Split / Chromatic", "Red/cyan channel flash glitch", "glitch", "fx"),
    MotionPreset100("gl_vhs_tracking", 72, "glitch", "VHS Tracking Glitch", "Horizontal tear & static grain", "shake", "fx"),
    MotionPreset100("gl_digital_blocks", 73, "glitch", "Digital Block Corruption", "Random macro-block pixel shift", "shatter", "fx"),
    MotionPreset100("gl_hologram_scan", 74, "glitch", "Hologram Scanlines", "Translucent cyan flicker loop", "glow", "fx"),
    MotionPreset100("gl_neon_pulse", 75, "glitch", "Neon Pulse Glow", "Rhythmic breathing edge glow", "glow", "fx"),
    MotionPreset100("gl_light_sweep", 76, "glitch", "Light Sweep / Sheen", "Glossy gradient sweep across surface", "expand", "fx"),
    MotionPreset100("gl_film_burn", 77, "glitch", "Film Burn / Light Leak", "Warm amber vintage flare bleed", "fire", "fx"),
    MotionPreset100("gl_liquid_wave", 78, "glitch", "Liquid Wave Warp", "Organic sinusoidal shear ripple", "wave", "layer"),
    MotionPreset100("gl_kaleidoscope", 79, "glitch", "Kaleidoscope Mirror", "Symmetrical radial mirror spin", "spin", "layer"),
    MotionPreset100("gl_strobe_flash", 80, "glitch", "Strobe Flash", "Rapid bright-dark pulse rhythm", "bolt", "fx"),

    # 9. Shapes, Lines & Loops (81–90)
    MotionPreset100("sh_svg_line_draw", 81, "loops", "SVG Line Draw (Trim Path)", "Vector stroke draws continuously", "line", "shape"),
    MotionPreset100("sh_speed_lines", 82, "loops", "Speed Lines (Anime)", "Radial rushing action lines", "whip", "shape"),
    MotionPreset100("sh_liquid_blob", 83, "loops", "Liquid Blob Morph", "Organic jelly morphing loop", "blob", "layer"),
    MotionPreset100("sh_isometric_float", 84, "loops", "Isometric Float", "Gentle vertical levitation loop", "float", "layer"),
    MotionPreset100("sh_orbit_satellites", 85, "loops", "Orbiting Satellites", "Circular orbiting path motion", "spin", "layer"),
    MotionPreset100("sh_pulse_rings", 86, "loops", "Concentric Pulse Rings", "Radar circles expanding & fading", "ring", "shape"),
    MotionPreset100("sh_spinner_loader", 87, "loops", "Spinner / Circular Loader", "Continuous 360° additive spin", "spin", "layer"),
    MotionPreset100("sh_pendulum_swing", 88, "loops", "Pendulum Swing", "Rhythmic decelerating arc swing", "swing", "layer"),
    MotionPreset100("sh_heartbeat_pulse", 89, "loops", "Heartbeat Pulse", "Double-tap bum-bum scale thump", "pulse", "layer"),
    MotionPreset100("sh_bg_gradient", 90, "loops", "Seamless BG Gradient", "Slow shifting aurora gradient", "dissolve", "fx"),

    # 10. UI & Micro-Interactions (91–100)
    MotionPreset100("ui_card_lift", 91, "ui", "Card Lift on Hover", "Subtle rise + deepening shadow", "slide_u", "ui"),
    MotionPreset100("ui_3d_card_tilt", 92, "ui", "3D Card Tilt", "Perspective X/Y tilt sway", "flip3d", "ui"),
    MotionPreset100("ui_magnetic_btn", 93, "ui", "Magnetic Button", "Gentle spring pull toward center", "elastic", "ui"),
    MotionPreset100("ui_toggle_slide", 94, "ui", "Toggle Switch Slide", "Crisp ease slide + tint shift", "slide_r", "ui"),
    MotionPreset100("ui_ripple_click", 95, "ui", "Ripple Click Effect", "Expanding tap ripple ring", "ring", "shape"),
    MotionPreset100("ui_skeleton_shimmer", 96, "ui", "Skeleton Shimmer", "Metallic sheen gradient sweep", "expand", "fx"),
    MotionPreset100("ui_tooltip_nudge", 97, "ui", "Tooltip Fade & Nudge", "Crisp fade-in upward pop nudge", "pop", "ui"),
    MotionPreset100("ui_accordion_expand", 98, "ui", "Accordion Expand", "Smooth vertical height unfold", "expand", "ui"),
    MotionPreset100("ui_toast_slide", 99, "ui", "Notification Toast Slide", "Slide in, hold, auto-dismiss", "slide_d", "ui"),
    MotionPreset100("ui_focus_ring_pulse", 100, "ui", "Focus Ring Pulse", "Soft glowing pulsing border", "glow", "fx"),
)

MOTION_PRESET_100_MAP: dict[str, MotionPreset100] = {p.id: p for p in MOTION_PRESETS_100}
