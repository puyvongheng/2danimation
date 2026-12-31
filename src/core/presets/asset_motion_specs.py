"""Pure-Python metadata, motion descriptions, and CSS @keyframes for Library Live Animated Assets.

Zero PySide6 imports so specs are headless-testable and reusable across exporters.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AssetMotionSpec:
    kind: str
    category: str  # "trees", "3d_scenes", "animated", "fx"
    badge: str = "LIVE"  # "LIVE" or "ANIMATED"
    description: str = "Smooth looping procedural motion preview."
    tags: tuple[str, ...] = ()
    css_keyframes: str = ""


_ASSET_MOTION_BY_KEY: dict[str, AssetMotionSpec] = {
    "cine_tree_banyan": AssetMotionSpec(
        kind="banyan",
        category="trees",
        badge="LIVE",
        description="Hanging aerial roots swaying gently in the breeze + canopy breathing.",
        tags=("tree", "khmer", "roots", "wind", "ដើមពោធិ៍", "ដើមជ្រៃ"),
        css_keyframes=(
            "@keyframes rootSway {\n"
            "  0%, 100% { transform: rotate(-3.5deg); }\n"
            "  50% { transform: rotate(3.8deg); }\n"
            "}\n"
            "@keyframes canopyBreath {\n"
            "  0%, 100% { transform: scale(1, 1); }\n"
            "  50% { transform: scale(1.028, 0.985); }\n"
            "}"
        ),
    ),
    "cine_tree_mango": AssetMotionSpec(
        kind="mango",
        category="trees",
        badge="LIVE",
        description="Golden mangoes gently bobbing beneath a sunlit breathing canopy.",
        tags=("tree", "fruit", "mango", "ដើមស្វាយ"),
        css_keyframes=(
            "@keyframes canopySway {\n"
            "  0%, 100% { transform: rotate(-1.8deg) scale(1, 1); }\n"
            "  50% { transform: rotate(1.8deg) scale(1.02, 0.99); }\n"
            "}\n"
            "@keyframes fruitBob {\n"
            "  0%, 100% { transform: translateY(0px) rotate(-4deg); }\n"
            "  50% { transform: translateY(3px) rotate(4deg); }\n"
            "}"
        ),
    ),
    "cine_tree_oak": AssetMotionSpec(
        kind="oak",
        category="trees",
        badge="LIVE",
        description="Full layered forest crown swaying with drifting dappled leaves.",
        tags=("tree", "forest", "oak", "ដើមឈើ"),
        css_keyframes=(
            "@keyframes oakCrownSway {\n"
            "  0%, 100% { transform: translateX(-2px) scale(1.0); }\n"
            "  50% { transform: translateX(2.5px) scale(1.024, 0.988); }\n"
            "}\n"
            "@keyframes leafDrift {\n"
            "  0% { transform: translate(0, 0) rotate(0deg); opacity: 0.95; }\n"
            "  100% { transform: translate(-18px, 34px) rotate(140deg); opacity: 0; }\n"
            "}"
        ),
    ),
    "cine_tree_sakura": AssetMotionSpec(
        kind="sakura",
        category="trees",
        badge="LIVE",
        description="Delicate pink blossom crown with swirling falling sakura petals.",
        tags=("tree", "sakura", "cherry", "pink", "ដើមសាគូរ៉ា"),
        css_keyframes=(
            "@keyframes sakuraSway {\n"
            "  0%, 100% { transform: rotate(-2.2deg); }\n"
            "  50% { transform: rotate(2.4deg); }\n"
            "}\n"
            "@keyframes petalFall {\n"
            "  0% { transform: translate(0, -10px) rotate(0deg); opacity: 0; }\n"
            "  18% { opacity: 1; }\n"
            "  100% { transform: translate(-26px, 54px) rotate(220deg); opacity: 0; }\n"
            "}"
        ),
    ),
    "cine_tree_maple": AssetMotionSpec(
        kind="maple",
        category="trees",
        badge="LIVE",
        description="Warm autumn maple canopy swaying with drifting crimson leaves.",
        tags=("tree", "autumn", "maple", "ដើមម៉េផល"),
        css_keyframes=(
            "@keyframes mapleSway {\n"
            "  0%, 100% { transform: rotate(-2.5deg); }\n"
            "  50% { transform: rotate(2.5deg); }\n"
            "}"
        ),
    ),
    "cine_tree_acacia": AssetMotionSpec(
        kind="acacia",
        category="trees",
        badge="LIVE",
        description="Wide savanna umbrella canopy rippling gently in warm wind.",
        tags=("tree", "savanna", "acacia", "sunset"),
        css_keyframes=(
            "@keyframes acaciaWave {\n"
            "  0%, 100% { transform: skewX(-2deg); }\n"
            "  50% { transform: skewX(2deg); }\n"
            "}"
        ),
    ),
    "cine_tree_pine": AssetMotionSpec(
        kind="pine",
        category="trees",
        badge="LIVE",
        description="Layered alpine pine tiers bending rhythmically in mountain wind.",
        tags=("tree", "pine", "mountain", "ដើមស្រល់"),
        css_keyframes=(
            "@keyframes pineBend {\n"
            "  0%, 100% { transform: rotate(-1.6deg); }\n"
            "  50% { transform: rotate(1.9deg); }\n"
            "}"
        ),
    ),
    "cine_tree_coconut": AssetMotionSpec(
        kind="palm",
        category="trees",
        badge="LIVE",
        description="Tropical palm fronds arching and fluttering in coastal breeze.",
        tags=("tree", "coconut", "palm", "beach", "ដើមដូង"),
        css_keyframes=(
            "@keyframes palmFrondSway {\n"
            "  0%, 100% { transform: rotate(-4.5deg); }\n"
            "  50% { transform: rotate(4.2deg); }\n"
            "}"
        ),
    ),
    "cine_tree_sugar_palm": AssetMotionSpec(
        kind="sugar_palm",
        category="trees",
        badge="LIVE",
        description="Iconic Cambodian sugar palm crown rustling above a curved trunk.",
        tags=("tree", "khmer", "sugar palm", "ដើមត្នោត"),
        css_keyframes=(
            "@keyframes sugarPalmSway {\n"
            "  0%, 100% { transform: rotate(-2.8deg); }\n"
            "  50% { transform: rotate(3.2deg); }\n"
            "}"
        ),
    ),
    "cine_tree_willow": AssetMotionSpec(
        kind="willow",
        category="trees",
        badge="LIVE",
        description="Long cascading willow curtains swaying lazily over the ground.",
        tags=("tree", "willow", "water", "ដើមស្លឹកយំ"),
        css_keyframes=(
            "@keyframes willowCurtain {\n"
            "  0%, 100% { transform: skewX(-5deg); }\n"
            "  50% { transform: skewX(5deg); }\n"
            "}"
        ),
    ),
    "cine_tree_bamboo": AssetMotionSpec(
        kind="bamboo",
        category="trees",
        badge="LIVE",
        description="Tall bamboo culms swaying with staggered phase lag and rustling leaves.",
        tags=("tree", "bamboo", "grove", "ឫស្សី"),
        css_keyframes=(
            "@keyframes bambooFlex {\n"
            "  0%, 100% { transform: rotate(-3.2deg); }\n"
            "  50% { transform: rotate(3.4deg); }\n"
            "}"
        ),
    ),
    "nat_tree": AssetMotionSpec(
        kind="oak",
        category="trees",
        badge="LIVE",
        description="Stylized vector forest tree with smooth canopy sway.",
        tags=("tree", "nature", "ដើមឈើ"),
        css_keyframes=(
            "@keyframes treeSway {\n"
            "  0%, 100% { transform: rotate(-1.5deg); }\n"
            "  50% { transform: rotate(1.5deg); }\n"
            "}"
        ),
    ),
    "nat_palm": AssetMotionSpec(
        kind="palm",
        category="trees",
        badge="LIVE",
        description="Vector palm tree bending rhythmically in tropical wind.",
        tags=("tree", "palm", "ដើមត្នោត"),
        css_keyframes=(
            "@keyframes palmSway {\n"
            "  0%, 100% { transform: rotate(-2.4deg); }\n"
            "  50% { transform: rotate(2.4deg); }\n"
            "}"
        ),
    ),
    "nat_palm_hd": AssetMotionSpec(
        kind="sugar_palm",
        category="trees",
        badge="LIVE",
        description="High-detail Khmer sugar palm gently rippling in the afternoon wind.",
        tags=("tree", "palm", "khmer", "ដើមត្នោត"),
        css_keyframes=(
            "@keyframes palmHdSway {\n"
            "  0%, 100% { transform: rotate(-2.2deg); }\n"
            "  50% { transform: rotate(2.6deg); }\n"
            "}"
        ),
    ),
    "nat_sun": AssetMotionSpec(
        kind="sun",
        category="animated",
        badge="ANIMATED",
        description="Glowing solar core pulsing smoothly with rotating warm corona rays.",
        tags=("sun", "sky", "glow", "ព្រះអាទិត្យ"),
        css_keyframes=(
            "@keyframes sunPulse {\n"
            "  0%, 100% { transform: scale(1) rotate(0deg); }\n"
            "  50% { transform: scale(1.07) rotate(180deg); }\n"
            "}\n"
            "@keyframes raySpin {\n"
            "  from { transform: rotate(0deg); }\n"
            "  to { transform: rotate(360deg); }\n"
            "}"
        ),
    ),
    "nat_clouds": AssetMotionSpec(
        kind="clouds",
        category="animated",
        badge="ANIMATED",
        description="Soft layered clouds drifting smoothly across the horizon.",
        tags=("cloud", "sky", "drift", "ពពក"),
        css_keyframes=(
            "@keyframes cloudDrift {\n"
            "  0%, 100% { transform: translateX(-18px); }\n"
            "  50% { transform: translateX(18px); }\n"
            "}"
        ),
    ),
    "prop_fx_fire": AssetMotionSpec(
        kind="fire",
        category="animated",
        badge="LIVE",
        description="Flickering liquid fire flame core with rising glowing ember sparks.",
        tags=("fx", "fire", "flame", "liquid"),
        css_keyframes=(
            "@keyframes flameFlicker {\n"
            "  0%, 100% { transform: scale(1, 1) skewX(-2deg); }\n"
            "  50% { transform: scale(1.06, 1.12) skewX(3deg); }\n"
            "}\n"
            "@keyframes emberRise {\n"
            "  0% { transform: translateY(0px); opacity: 1; }\n"
            "  100% { transform: translateY(-42px); opacity: 0; }\n"
            "}"
        ),
    ),
    "prop_fx_water": AssetMotionSpec(
        kind="water",
        category="animated",
        badge="LIVE",
        description="Liquid water droplet bouncing into a rippling reflective surface.",
        tags=("fx", "water", "liquid", "ripple"),
        css_keyframes=(
            "@keyframes waterRipple {\n"
            "  0%, 100% { transform: scaleX(1.0); opacity: 0.9; }\n"
            "  50% { transform: scaleX(1.16); opacity: 0.5; }\n"
            "}"
        ),
    ),
    "prop_fx_rain": AssetMotionSpec(
        kind="rain",
        category="animated",
        badge="LIVE",
        description="Diagonal rainfall streaks with repeating surface splash droplets.",
        tags=("fx", "rain", "weather", "ភ្លៀង"),
        css_keyframes=(
            "@keyframes rainFall {\n"
            "  0% { transform: translate(8px, -24px); opacity: 0; }\n"
            "  25% { opacity: 0.9; }\n"
            "  100% { transform: translate(-14px, 46px); opacity: 0; }\n"
            "}"
        ),
    ),
}

DEFAULT_3D_CSS = (
    "@keyframes scene3dOrbit {\n"
    "  0%, 100% { transform: perspective(600px) rotateY(-18deg) rotateX(12deg); }\n"
    "  50% { transform: perspective(600px) rotateY(18deg) rotateX(16deg); }\n"
    "}\n"
    "@keyframes scene3dFloat {\n"
    "  0%, 100% { transform: translateY(0px); }\n"
    "  50% { transform: translateY(-6px); }\n"
    "}"
)


def classify_asset_motion(key: str, label: str = "") -> AssetMotionSpec | None:
    """Return live motion spec for trees, 3D scenes, and animated FX assets."""
    if key in _ASSET_MOTION_BY_KEY:
        return _ASSET_MOTION_BY_KEY[key]
    low_k = key.lower()
    low_l = label.lower()
    if low_k.startswith("3d_") or "cine_road_" in low_k or "cine_water_" in low_k:
        kind = "3d_scene"
        desc = "Slow turntable 3D perspective orbit with subtle floating studio depth."
        if "house" in low_k:
            kind = "3d_house"
            desc = "Stylized 3D house turntable orbit showcasing roof, walls, and soft shadow."
        elif "tree" in low_k or "oak" in low_k or "palm" in low_k:
            kind = "3d_tree"
            desc = "Rotating 3D foliage asset with gentle parallax depth lighting."
        elif "car" in low_k:
            kind = "3d_car"
            desc = "Stylized 3D vehicle turntable preview with subtle suspension bounce."
        elif "road" in low_k:
            kind = "3d_road"
            desc = "Scrolling 3D perspective road vanishing toward a glowing horizon."
        elif "water" in low_k:
            kind = "water"
            desc = "Animated reflective water surface with shimmering horizon ripples."
        return AssetMotionSpec(
            kind=kind,
            category="3d_scenes",
            badge="ANIMATED",
            description=desc,
            tags=("3d", "scene", "orbit", "ឈុត 3D"),
            css_keyframes=DEFAULT_3D_CSS,
        )
    if "tree" in low_k or "banyan" in low_l or "ដើម" in label:
        return AssetMotionSpec(
            kind="oak",
            category="trees",
            badge="LIVE",
            description="Organic canopy breathing and gentle wind sway.",
            tags=("tree", "wind", "ដើមឈើ"),
            css_keyframes=(
                "@keyframes canopyBreath {\n"
                "  0%, 100% { transform: scale(1, 1); }\n"
                "  50% { transform: scale(1.028, 0.985); }\n"
                "}"
            ),
        )
    if any(t in low_k for t in ("prop_fx_", "cine_fx_")):
        return AssetMotionSpec(
            kind="fire" if "fire" in low_k else ("water" if "water" in low_k else "clouds"),
            category="animated",
            badge="ANIMATED",
            description="Continuous procedural FX motion loop.",
            tags=("fx", "animated"),
            css_keyframes=(
                "@keyframes fxLoop {\n"
                "  0%, 100% { transform: translateY(0px) scale(1); }\n"
                "  50% { transform: translateY(-4px) scale(1.05); }\n"
                "}"
            ),
        )
    return None
