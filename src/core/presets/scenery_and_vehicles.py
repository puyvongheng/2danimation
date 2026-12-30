"""Built-in Vehicles (Motorbike, Cars, Bicycle, Boat) and Khmer Scenery (Lake, Rice Field, Fog, Palm, Mountains, Road).

Pure Python (zero PySide6 imports) — safe for headless core tests and serialization.
"""
from __future__ import annotations

import math

from src.core.math.vec2 import Vec2
from src.core.model.layers import GroupLayer, Layer, VectorLayer
from src.core.model.shapes import (
    VectorPath,
    VectorPoint,
    make_ellipse_path,
    make_line_path,
    make_rectangle_path,
)
from src.core.model.types import ShapeStyle


def _st(
    fill: str,
    stroke: str = "#1E293B",
    sw: float = 2.6,
    *,
    stroke_on: bool = True,
    fill_on: bool = True,
    grad2: str = "",
    grad_ang: float = 90.0,
    opacity: float = 1.0,
    soft_edge: float = 0.0,
    glow_on: bool = False,
    glow_col: str = "#FEF08A",
    glow_w: float = 12.0,
) -> ShapeStyle:
    return ShapeStyle(
        fill_color=fill,
        fill_enabled=fill_on,
        stroke_color=stroke,
        stroke_width=sw,
        stroke_enabled=stroke_on,
        gradient_enabled=bool(grad2),
        gradient_color2=grad2 or fill,
        gradient_angle=grad_ang,
        opacity=opacity,
        soft_edge=soft_edge,
        glow_enabled=glow_on,
        glow_color=glow_col,
        glow_width=glow_w,
    )


def _poly(pts: list[tuple[float, float]], style: ShapeStyle, name: str = "Poly", closed: bool = True) -> VectorPath:
    return VectorPath(
        name=name,
        closed=closed,
        style=style,
        points=[VectorPoint(Vec2(float(x), float(y))) for x, y in pts],
    )


def _smooth_poly(pts: list[tuple[float, float]], style: ShapeStyle, name: str = "SmoothPoly") -> VectorPath:
    vp = _poly(pts, style, name, closed=True)
    n = len(vp.points)
    for i in range(n):
        p_prev = vp.points[(i - 1) % n].pos
        p_cur = vp.points[i].pos
        p_next = vp.points[(i + 1) % n].pos
        tangent = (p_next - p_prev) * 0.22
        vp.points[i].handle_in = p_cur - tangent
        vp.points[i].handle_out = p_cur + tangent
    return vp


def _wheel_paths(cx: float, cy: float, r: float, rim_col: str = "#CBD5E1", spokes: int = 6) -> list[VectorPath]:
    paths = [
        make_ellipse_path(cx, cy, r, r, _st("#1E293B", "#0F172A", 2.8, grad2="#334155"), "Tire"),
        make_ellipse_path(cx, cy, r * 0.62, r * 0.62, _st(rim_col, "#475569", 2.0), "Rim"),
    ]
    for i in range(spokes):
        a = math.radians(i * (180.0 / max(1, spokes)))
        dx, dy = math.cos(a) * r * 0.56, math.sin(a) * r * 0.56
        paths.append(make_line_path(Vec2(cx - dx, cy - dy), Vec2(cx + dx, cy + dy), _st("#64748B", "#64748B", 1.8, fill_on=False), f"Spoke{i}"))
    paths.append(make_ellipse_path(cx, cy, r * 0.2, r * 0.2, _st("#475569", "#0F172A", 1.5), "Hub"))
    return paths


def _centered(lyr: VectorLayer, x: float, y: float) -> VectorLayer:
    lyr.tracks["x"].default_value = float(x)
    lyr.tracks["y"].default_value = float(y)
    return lyr


# ---------------------------------------------------------------------------
# VEHICLES & BOATS (យានយន្ត & ទូក)
# ---------------------------------------------------------------------------
def build_veh_motorbike(x: float = 640.0, y: float = 460.0) -> VectorLayer:
    red = _st("#EF4444", "#7F1D1D", 2.8, grad2="#B91C1C")
    chrome = _st("#E2E8F0", "#475569", 2.2, grad2="#94A3B8")
    dark = _st("#1E293B", "#0F172A", 2.4)
    paths = [
        # Exhaust pipe
        _poly([(-85, 22), (-15, 22), (-10, 32), (-88, 34)], chrome, "Exhaust"),
        # Rear & front wheels
        *_wheel_paths(-62, 26, 28, "#E2E8F0", spokes=6),
        *_wheel_paths(66, 26, 28, "#E2E8F0", spokes=6),
        # Engine block & frame
        make_rectangle_path(-22, -4, 42, 30, _st("#64748B", "#1E293B", 2.2, grad2="#475569"), "Engine"),
        # Rear fender & body fairing
        _smooth_poly([(-86, -12), (-36, -24), (-4, -18), (38, -28), (54, -10), (14, 12), (-52, 8)], red, "Body"),
        # Seat
        _smooth_poly([(-62, -18), (-16, -24), (-4, -14), (-52, -10)], dark, "Seat"),
        # Front fork
        _poly([(40, -48), (50, -48), (72, 26), (62, 26)], chrome, "Fork"),
        # Handlebars & mirror
        make_line_path(Vec2(44, -48), Vec2(28, -56), _st("#0F172A", "#0F172A", 4.5, fill_on=False), "Handlebar"),
        make_ellipse_path(24, -60, 7, 4, chrome, "Mirror"),
        # Windshield & glowing headlight
        _poly([(46, -48), (64, -64), (70, -44), (54, -36)], _st("#BAE6FD", "#0284C7", 1.8, opacity=0.72), "Windshield"),
        make_ellipse_path(66, -28, 10, 8, _st("#FEF08A", "#CA8A04", 2.0, glow_on=True, glow_col="#FDE047", glow_w=16.0), "Headlight"),
    ]
    return _centered(VectorLayer(name="🏍️ ម៉ូតូ (Motorbike)", paths=paths), x, y)


def build_veh_car_sedan(x: float = 640.0, y: float = 460.0) -> VectorLayer:
    body = _st("#2563EB", "#1E3A8A", 3.0, grad2="#1D4ED8")
    glass = _st("#BAE6FD", "#0F172A", 2.4, grad2="#7DD3FC")
    chrome = _st("#E2E8F0", "#475569", 2.0)
    paths = [
        # Shadow
        make_ellipse_path(0, 42, 132, 12, _st("#0F172A", stroke_on=False, opacity=0.22), "Shadow"),
        # Main lower chassis
        _smooth_poly([(-124, 24), (-122, -6), (-92, -14), (88, -14), (124, -2), (124, 24)], body, "Chassis"),
        # Cabin roof
        _smooth_poly([(-72, -12), (-44, -48), (38, -48), (74, -12)], body, "Cabin"),
        # Windows (rear + front)
        _poly([(-60, -14), (-38, -41), (-4, -41), (-4, -14)], glass, "WinRear"),
        _poly([(4, -14), (4, -41), (34, -41), (62, -14)], glass, "WinFront"),
        # Bumpers & Headlight/Taillight
        make_rectangle_path(-128, 12, 16, 12, chrome, "RearBumper"),
        make_rectangle_path(112, 12, 18, 12, chrome, "FrontBumper"),
        make_ellipse_path(-118, -2, 7, 6, _st("#EF4444", "#7F1D1D", 1.5, glow_on=True, glow_col="#EF4444", glow_w=10.0), "TailLight"),
        make_ellipse_path(118, 0, 8, 6, _st("#FEF08A", "#CA8A04", 1.5, glow_on=True, glow_col="#FDE047", glow_w=14.0), "HeadLight"),
        # Door handle
        make_rectangle_path(-12, -2, 14, 4, chrome, "Handle"),
        # Wheels
        *_wheel_paths(-74, 26, 24, "#E2E8F0", spokes=5),
        *_wheel_paths(74, 26, 24, "#E2E8F0", spokes=5),
    ]
    return _centered(VectorLayer(name="🚗 ឡាន (Sedan Car)", paths=paths), x, y)


def build_veh_pickup(x: float = 640.0, y: float = 460.0) -> VectorLayer:
    paint = _st("#059669", "#064E3B", 3.0, grad2="#047857")
    glass = _st("#BAE6FD", "#0F172A", 2.4, grad2="#7DD3FC")
    chrome = _st("#CBD5E1", "#334155", 2.0)
    paths = [
        make_ellipse_path(0, 44, 146, 13, _st("#0F172A", stroke_on=False, opacity=0.22), "Shadow"),
        # Cargo bed + body
        _poly([(-138, 22), (-138, -22), (-18, -22), (-18, -56), (56, -56), (82, -20), (138, -14), (138, 22)], paint, "TruckBody"),
        # Cargo rail & front window
        make_rectangle_path(-134, -28, 112, 7, chrome, "BedRail"),
        _poly([(-8, -22), (-8, -48), (48, -48), (72, -22)], glass, "CabGlass"),
        # Front grille & lights
        make_rectangle_path(126, -10, 14, 22, chrome, "Grille"),
        make_ellipse_path(132, -8, 7, 6, _st("#FEF08A", "#CA8A04", 1.5, glow_on=True, glow_col="#FDE047", glow_w=14.0), "Headlight"),
        make_ellipse_path(-134, -10, 5, 8, _st("#EF4444", "#7F1D1D", 1.5), "Taillight"),
        # Heavy offroad wheels
        *_wheel_paths(-86, 26, 28, "#CBD5E1", spokes=6),
        *_wheel_paths(84, 26, 28, "#CBD5E1", spokes=6),
    ]
    return _centered(VectorLayer(name="🛻 ឡានភីកអាប់ (Pickup Truck)", paths=paths), x, y)


def build_veh_bus(x: float = 640.0, y: float = 450.0) -> VectorLayer:
    yellow = _st("#F59E0B", "#78350F", 3.0, grad2="#D97706")
    stripe = _st("#1E293B", stroke_on=False)
    glass = _st("#BAE6FD", "#0F172A", 2.2, grad2="#7DD3FC")
    paths = [
        make_ellipse_path(0, 52, 160, 14, _st("#0F172A", stroke_on=False, opacity=0.22), "Shadow"),
        # Bus shell
        _smooth_poly([(-154, 30), (-154, -54), (-140, -64), (134, -64), (154, -36), (154, 30)], yellow, "BusBody"),
        make_rectangle_path(-152, 2, 304, 10, stripe, "Stripe"),
        # 5 passenger windows + windshield
        *[make_rectangle_path(-138 + i * 44, -48, 36, 32, glass, f"Win{i}") for i in range(5)],
        _poly([(86, -48), (128, -48), (146, -24), (146, -12), (86, -12)], glass, "Windshield"),
        # Roof AC unit & headlight
        make_rectangle_path(-48, -74, 68, 10, _st("#E2E8F0", "#475569", 2.0), "RoofAC"),
        make_ellipse_path(148, 14, 7, 7, _st("#FEF08A", "#CA8A04", 1.5, glow_on=True, glow_col="#FDE047", glow_w=14.0), "Headlight"),
        *_wheel_paths(-96, 32, 26, "#E2E8F0", spokes=6),
        *_wheel_paths(96, 32, 26, "#E2E8F0", spokes=6),
    ]
    return _centered(VectorLayer(name="🚌 ឡានក្រុង (Bus)", paths=paths), x, y)


def build_veh_tuktuk(x: float = 640.0, y: float = 460.0) -> VectorLayer:
    gold = _st("#FACC15", "#854D0E", 2.8, grad2="#EAB308")
    canopy = _st("#0F766E", "#134E4A", 2.8, grad2="#115E59")
    red = _st("#DC2626", "#7F1D1D", 2.6)
    paths = [
        # Canopy roof & poles
        _smooth_poly([(-96, -54), (-84, -72), (38, -72), (56, -46), (-96, -46)], canopy, "Canopy"),
        make_line_path(Vec2(-86, -46), Vec2(-86, 4), _st("#CBD5E1", "#CBD5E1", 4.0, fill_on=False), "PoleBack"),
        make_line_path(Vec2(14, -46), Vec2(20, 4), _st("#CBD5E1", "#CBD5E1", 4.0, fill_on=False), "PoleMid"),
        # Passenger carriage + moto front
        _smooth_poly([(-94, 24), (-94, -8), (-22, -8), (-16, 24)], red, "Carriage"),
        _smooth_poly([(-18, 22), (8, -6), (54, -22), (76, 16), (36, 24)], gold, "MotoFront"),
        # Seat cushion inside
        make_rectangle_path(-86, -4, 42, 16, _st("#78350F", "#451A03", 2.0), "Seat"),
        # Headlight
        make_ellipse_path(68, -14, 8, 7, _st("#FEF08A", "#CA8A04", 1.8, glow_on=True, glow_col="#FDE047", glow_w=14.0), "Headlight"),
        # Wheels (rear remork + front moto)
        *_wheel_paths(-62, 28, 24, "#FDE047", spokes=6),
        *_wheel_paths(64, 28, 24, "#E2E8F0", spokes=6),
    ]
    return _centered(VectorLayer(name="🚕 កង់បី / ទុកទុក (Tuk-Tuk)", paths=paths), x, y)


def build_veh_bicycle(x: float = 640.0, y: float = 460.0) -> VectorLayer:
    frame = _st("#0EA5E9", "#0EA5E9", 4.5, fill_on=False)
    dark = _st("#1E293B", "#0F172A", 2.2)
    paths = [
        *_wheel_paths(-56, 22, 28, "#CBD5E1", spokes=8),
        *_wheel_paths(56, 22, 28, "#CBD5E1", spokes=8),
        # Diamond frame
        make_line_path(Vec2(-56, 22), Vec2(-8, 22), frame, "Chainstay"),
        make_line_path(Vec2(-56, 22), Vec2(-22, -18), frame, "Seatstay"),
        make_line_path(Vec2(-8, 22), Vec2(-26, -30), frame, "Seattube"),
        make_line_path(Vec2(-22, -18), Vec2(36, -22), frame, "Toptube"),
        make_line_path(Vec2(-8, 22), Vec2(36, -22), frame, "Downtube"),
        make_line_path(Vec2(32, -38), Vec2(56, 22), frame, "Fork"),
        # Saddle, handlebars, pedal crank
        _poly([(-38, -32), (-14, -32), (-18, -26), (-36, -26)], dark, "Saddle"),
        make_line_path(Vec2(32, -38), Vec2(20, -44), _st("#475569", "#475569", 4.0, fill_on=False), "Handlebars"),
        make_ellipse_path(-8, 22, 9, 9, _st("#94A3B8", "#334155", 2.0), "Crank"),
    ]
    return _centered(VectorLayer(name="🚲 កង់ (Bicycle)", paths=paths), x, y)


def build_veh_boat(x: float = 640.0, y: float = 470.0) -> VectorLayer:
    wood1 = _st("#B45309", "#451A03", 3.0, grad2="#78350F")
    wood2 = _st("#D97706", "#451A03", 2.5)
    water = _st("#38BDF8", "#0284C7", 2.0, opacity=0.75)
    paths = [
        # Water ripple under hull
        make_ellipse_path(0, 32, 138, 12, water, "Ripple"),
        # Curved wooden hull (traditional longtail / river boat)
        _smooth_poly([(-132, -12), (-96, 28), (94, 28), (138, -18), (96, -2), (-92, -2)], wood1, "Hull"),
        # Gunwale trim & benches
        _poly([(-114, -4), (116, -6), (108, 4), (-106, 4)], wood2, "Rim"),
        make_rectangle_path(-46, -2, 22, 8, wood2, "Bench1"),
        make_rectangle_path(18, -2, 22, 8, wood2, "Bench2"),
        # Wooden paddle
        make_line_path(Vec2(-18, -28), Vec2(26, 26), _st("#78350F", "#78350F", 4.0, fill_on=False), "OarShaft"),
        make_ellipse_path(28, 28, 14, 6, wood2, "OarBlade"),
    ]
    return _centered(VectorLayer(name="🚤 ទូក (Wooden Boat)", paths=paths), x, y)


# ---------------------------------------------------------------------------
# KHMER NATURE & SCENERY (ទឹក បឹង វាលស្រែ អ័ព្ទ ដើមត្នោត ភ្នំ ផ្លូវថ្នល់)
# ---------------------------------------------------------------------------
def build_nat_lake(x: float = 640.0, y: float = 520.0) -> VectorLayer:
    lake_grad = _st("#38BDF8", "#0369A1", 2.6, grad2="#0284C7", grad_ang=90.0)
    shore = _st("#86EFAC", "#15803D", 2.2, grad2="#22C55E")
    lily = _st("#16A34A", "#14532D", 1.8)
    paths = [
        _smooth_poly([(-380, -34), (-220, -56), (40, -60), (280, -48), (380, -24), (380, 90), (-380, 90)], shore, "Shore"),
        _smooth_poly([(-340, -18), (-180, -42), (70, -44), (310, -26), (340, 38), (160, 72), (-180, 68), (-340, 32)], lake_grad, "LakeWater"),
        # Shimmering reflection lines
        make_ellipse_path(-60, -8, 95, 5, _st("#E0F2FE", stroke_on=False, opacity=0.55), "Shimmer1"),
        make_ellipse_path(90, 18, 70, 4, _st("#E0F2FE", stroke_on=False, opacity=0.45), "Shimmer2"),
        # Lily pads & pink lotus
        make_ellipse_path(-190, 26, 22, 9, lily, "Lily1"),
        make_ellipse_path(-155, 34, 16, 7, lily, "Lily2"),
        make_ellipse_path(-190, 20, 9, 7, _st("#F472B6", "#BE185D", 1.5), "Lotus"),
    ]
    return _centered(VectorLayer(name="🌊 ទឹក & បឹង (Water & Lake)", paths=paths), x, y)


def build_nat_rice_field(x: float = 640.0, y: float = 540.0) -> VectorLayer:
    f_back = _st("#84CC16", "#3F6212", 2.0, grad2="#65A30D")
    f_mid = _st("#65A30D", "#365314", 2.2, grad2="#4D7C0F")
    f_front = _st("#A3E635", "#3F6212", 2.4, grad2="#65A30D")
    bund = _st("#854D0E", "#451A03", 1.8)
    paths = [
        _poly([(-640, -40), (640, -40), (640, 40), (-640, 40)], f_back, "BackPaddy"),
        _poly([(-640, 20), (640, 10), (640, 100), (-640, 100)], f_mid, "MidPaddy"),
        _poly([(-640, 75), (640, 65), (640, 180), (-640, 180)], f_front, "FrontPaddy"),
        # Earth bunds (ភ្លឺស្រែ)
        _poly([(-640, 14), (640, 4), (640, 14), (-640, 24)], bund, "Bund1"),
        _poly([(-640, 68), (640, 58), (640, 70), (-640, 80)], bund, "Bund2"),
        # Rice stalk clumps
        *[
            _poly([(-420 + i * 110, 120), (-428 + i * 110, 88), (-418 + i * 110, 118), (-410 + i * 110, 84), (-402 + i * 110, 120)],
                  _st("#FACC15", "#713F12", 1.5), f"Stalk{i}")
            for i in range(8)
        ],
    ]
    return _centered(VectorLayer(name="🌾 វាលស្រែ (Rice Field)", paths=paths), x, y)


def build_nat_fog(x: float = 640.0, y: float = 420.0) -> VectorLayer:
    mist1 = _st("#F8FAFC", stroke_on=False, opacity=0.45, soft_edge=18.0)
    mist2 = _st("#E2E8F0", stroke_on=False, opacity=0.38, soft_edge=22.0)
    mist3 = _st("#FFFFFF", stroke_on=False, opacity=0.52, soft_edge=14.0)
    paths = [
        make_ellipse_path(-160, 14, 240, 38, mist2, "FogBackL"),
        make_ellipse_path(140, 8, 260, 42, mist2, "FogBackR"),
        make_ellipse_path(-40, 24, 300, 32, mist1, "FogMid"),
        make_ellipse_path(90, 36, 220, 24, mist3, "FogFront"),
    ]
    return _centered(VectorLayer(name="🌫️ អ័ព្ទ (Fog / Mist)", paths=paths), x, y)


def build_nat_palm_hd(x: float = 640.0, y: float = 470.0) -> VectorLayer:
    trunk = _st("#78350F", "#451A03", 2.6, grad2="#92400E")
    frond = _st("#15803D", "#052E16", 2.2, grad2="#22C55E")
    frond_dk = _st("#166534", "#052E16", 2.2)
    nut = _st("#4D7C0F", "#1A2E05", 1.8)
    paths = [
        # Segmented curved sugar palm trunk
        _smooth_poly([(-18, 130), (-12, 40), (-6, -45), (-5, -110), (7, -110), (8, -45), (14, 40), (22, 130)], trunk, "Trunk"),
        # Back fronds
        _poly([(0, -110), (-78, -148), (-118, -120), (-62, -122)], frond_dk, "FrondBL"),
        _poly([(2, -110), (78, -148), (118, -120), (62, -122)], frond_dk, "FrondBR"),
        _poly([(0, -112), (-32, -172), (0, -184), (32, -172)], frond_dk, "FrondTop"),
        # Palm fruit cluster (ផ្លែត្នោត)
        make_ellipse_path(-10, -96, 8, 9, nut, "PalmNut1"),
        make_ellipse_path(8, -95, 8, 9, nut, "PalmNut2"),
        make_ellipse_path(0, -88, 8, 9, nut, "PalmNut3"),
        # Front drooping fronds
        _poly([(0, -110), (-92, -118), (-122, -74), (-64, -92)], frond, "FrondFL"),
        _poly([(2, -110), (92, -118), (122, -74), (64, -92)], frond, "FrondFR"),
        _poly([(0, -110), (-48, -158), (-78, -142), (-34, -124)], frond, "FrondMidL"),
        _poly([(2, -110), (48, -158), (78, -142), (34, -124)], frond, "FrondMidR"),
    ]
    return _centered(VectorLayer(name="🌴 ដើមត្នោតខ្មែរ (Sugar Palm)", paths=paths), x, y)


def build_nat_mountains(x: float = 640.0, y: float = 400.0) -> VectorLayer:
    far = _st("#93C5FD", "#60A5FA", 1.8, grad2="#64748B", grad_ang=90.0)
    mid = _st("#475569", "#1E293B", 2.2, grad2="#334155", grad_ang=90.0)
    near = _st("#15803D", "#052E16", 2.4, grad2="#166534", grad_ang=90.0)
    paths = [
        _poly([(-640, 120), (-380, -95), (-140, 45), (120, -120), (390, 25), (640, -60), (640, 120)], far, "MtnFar"),
        _poly([(-640, 120), (-490, -25), (-240, 75), (-20, -70), (220, 60), (460, -55), (640, 120)], mid, "MtnMid"),
        _poly([(-640, 120), (-320, 20), (-80, 95), (160, 15), (420, 90), (640, 35), (640, 120)], near, "HillsFront"),
    ]
    return _centered(VectorLayer(name="⛰️ ភ្នំ (Mountains)", paths=paths), x, y)


def build_nat_road(x: float = 640.0, y: float = 590.0) -> VectorLayer:
    asphalt = _st("#334155", "#0F172A", 2.5, grad2="#1E293B")
    shoulder = _st("#78716C", "#44403C", 1.8)
    white_line = _st("#F8FAFC", stroke_on=False)
    yellow_dash = _st("#FACC15", stroke_on=False)
    paths = [
        make_rectangle_path(-640, -62, 1280, 14, shoulder, "ShoulderTop"),
        make_rectangle_path(-640, -48, 1280, 108, asphalt, "Asphalt"),
        make_rectangle_path(-640, 60, 1280, 14, shoulder, "ShoulderBot"),
        make_rectangle_path(-640, -42, 1280, 4, white_line, "EdgeTop"),
        make_rectangle_path(-640, 50, 1280, 4, white_line, "EdgeBot"),
        *[make_rectangle_path(-580 + i * 160, 2, 86, 8, yellow_dash, f"Dash{i}") for i in range(8)],
    ]
    return _centered(VectorLayer(name="🛣️ ផ្លូវថ្នល់ (Road)", paths=paths), x, y)
