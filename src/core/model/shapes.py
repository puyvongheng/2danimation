from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from src.core.math.vec2 import Vec2
from src.core.model.types import ShapeStyle


@dataclass
class VectorPoint:
    """A Bezier control point with optional bone skinning weights and Moho 14.3 brush attrs."""

    pos: Vec2
    handle_in: Vec2 | None = None
    handle_out: Vec2 | None = None
    bone_weights: dict[str, float] = field(default_factory=dict)
    width: float = 1.0
    opacity: float = 1.0
    color_drift: float = 0.0
    point_color: str | None = None  # Per-point shading/highlight color


@dataclass
class VectorPath:
    """A drawable vector shape composed of VectorPoints."""

    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    name: str = "Shape"
    points: list[VectorPoint] = field(default_factory=list)
    closed: bool = True
    style: ShapeStyle = field(default_factory=ShapeStyle)
    liquid_op: str = "combine"  # "combine", "subtract", "intersect", "blend"
    hidden_edges: list[int] = field(default_factory=list)
    start_frame: int = 0  # Frame when this shape first appears (0 = always visible)
    subpaths: list[list[VectorPoint]] = field(default_factory=list)  # Optional compound subpaths (holes)
    triangles: list[tuple[int, int, int]] = field(default_factory=list)  # Optional Delaunay triangle indices
    rest_points: list[Vec2] = field(default_factory=list)  # Snapshot of rest vertex positions for Smart Warp meshes


def make_rectangle_path(
    x: float,
    y: float,
    width: float,
    height: float,
    style: ShapeStyle | None = None,
    name: str = "Rectangle",
) -> VectorPath:
    pts = [
        VectorPoint(Vec2(x, y)),
        VectorPoint(Vec2(x + width, y)),
        VectorPoint(Vec2(x + width, y + height)),
        VectorPoint(Vec2(x, y + height)),
    ]
    return VectorPath(name=name, points=pts, closed=True, style=style or ShapeStyle())


def make_ellipse_path(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    style: ShapeStyle | None = None,
    name: str = "Ellipse",
) -> VectorPath:
    # 4-point cubic Bezier circle approximation (kappa = 0.5522847498)
    k = 0.5522847498
    kx = rx * k
    ky = ry * k
    pts = [
        VectorPoint(Vec2(cx, cy - ry), Vec2(cx - kx, cy - ry), Vec2(cx + kx, cy - ry)),
        VectorPoint(Vec2(cx + rx, cy), Vec2(cx + rx, cy - ky), Vec2(cx + rx, cy + ky)),
        VectorPoint(Vec2(cx, cy + ry), Vec2(cx + kx, cy + ry), Vec2(cx - kx, cy + ry)),
        VectorPoint(Vec2(cx - rx, cy), Vec2(cx - rx, cy + ky), Vec2(cx - rx, cy - ky)),
    ]
    return VectorPath(name=name, points=pts, closed=True, style=style or ShapeStyle())


def make_triangle_path(
    x: float,
    y: float,
    width: float,
    height: float,
    style: ShapeStyle | None = None,
    name: str = "Triangle",
) -> VectorPath:
    pts = [
        VectorPoint(Vec2(x + width * 0.5, y)),
        VectorPoint(Vec2(x + width, y + height)),
        VectorPoint(Vec2(x, y + height)),
    ]
    return VectorPath(name=name, points=pts, closed=True, style=style or ShapeStyle())


def make_star_path(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    spikes: int = 5,
    inner_ratio: float = 0.45,
    style: ShapeStyle | None = None,
    name: str = "Star",
) -> VectorPath:
    import math

    pts: list[VectorPoint] = []
    total = max(3, spikes) * 2
    for i in range(total):
        angle = -math.pi / 2.0 + (2.0 * math.pi * i) / total
        r_scale = 1.0 if i % 2 == 0 else inner_ratio
        pts.append(VectorPoint(Vec2(cx + math.cos(angle) * rx * r_scale, cy + math.sin(angle) * ry * r_scale)))
    return VectorPath(name=name, points=pts, closed=True, style=style or ShapeStyle())


def make_polygon_path(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    sides: int = 6,
    style: ShapeStyle | None = None,
    name: str = "Polygon",
) -> VectorPath:
    """Create a regular N-sided polygon centered at (cx, cy)."""
    import math

    n = max(3, int(sides))
    pts = [
        VectorPoint(
            Vec2(
                cx + math.cos(-math.pi / 2.0 + (2.0 * math.pi * i) / n) * rx,
                cy + math.sin(-math.pi / 2.0 + (2.0 * math.pi * i) / n) * ry,
            )
        )
        for i in range(n)
    ]
    return VectorPath(name=name, points=pts, closed=True, style=style or ShapeStyle())


def make_arrow_path(
    x: float,
    y: float,
    width: float,
    height: float,
    style: ShapeStyle | None = None,
    name: str = "Arrow",
) -> VectorPath:
    head_x = x + width * 0.6
    y_top_shaft = y + height * 0.28
    y_bot_shaft = y + height * 0.72
    pts = [
        VectorPoint(Vec2(x, y_top_shaft)),
        VectorPoint(Vec2(head_x, y_top_shaft)),
        VectorPoint(Vec2(head_x, y)),
        VectorPoint(Vec2(x + width, y + height * 0.5)),
        VectorPoint(Vec2(head_x, y + height)),
        VectorPoint(Vec2(head_x, y_bot_shaft)),
        VectorPoint(Vec2(x, y_bot_shaft)),
    ]
    return VectorPath(name=name, points=pts, closed=True, style=style or ShapeStyle())


def make_line_path(
    p0: Vec2,
    p1: Vec2,
    style: ShapeStyle | None = None,
    name: str = "Line",
) -> VectorPath:
    st = style or ShapeStyle()
    st.fill_enabled = False
    pts = [VectorPoint(Vec2(p0.x, p0.y)), VectorPoint(Vec2(p1.x, p1.y))]
    return VectorPath(name=name, points=pts, closed=False, style=st)


_KAPPA_ROUNDED = 0.5522847498


def build_rounded_box_points(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    radii: tuple[float, float, float, float],
) -> list[VectorPoint]:
    """Build clockwise VectorPoints for a box with per-corner radii (TL, TR, BR, BL)."""
    nx0, nx1 = (x0, x1) if x0 <= x1 else (x1, x0)
    ny0, ny1 = (y0, y1) if y0 <= y1 else (y1, y0)
    w = max(2.0, nx1 - nx0)
    h = max(2.0, ny1 - ny0)
    cap = max(0.0, min(w, h) * 0.5 - 0.5)

    r_list = []
    for rv in radii:
        r = max(0.0, min(cap, float(rv)))
        r_list.append(0.0 if r < 0.75 else r)
    r_tl, r_tr, r_br, r_bl = r_list

    # Enforce non-overlapping adjacent corners proportionally.
    if r_tl + r_tr > w - 1.0 and (r_tl + r_tr) > 1e-6:
        s = (w - 1.0) / (r_tl + r_tr)
        r_tl *= s
        r_tr *= s
    if r_tr + r_br > h - 1.0 and (r_tr + r_br) > 1e-6:
        s = (h - 1.0) / (r_tr + r_br)
        r_tr *= s
        r_br *= s
    if r_br + r_bl > w - 1.0 and (r_br + r_bl) > 1e-6:
        s = (w - 1.0) / (r_br + r_bl)
        r_br *= s
        r_bl *= s
    if r_bl + r_tl > h - 1.0 and (r_bl + r_tl) > 1e-6:
        s = (h - 1.0) / (r_bl + r_tl)
        r_bl *= s
        r_tl *= s

    pts: list[VectorPoint] = []
    k = _KAPPA_ROUNDED

    # Top-Left (TL)
    if r_tl <= 0.0:
        pts.append(VectorPoint(Vec2(nx0, ny0)))
    else:
        pts.append(VectorPoint(Vec2(nx0, ny0 + r_tl), handle_in=None, handle_out=Vec2(nx0, ny0 + r_tl - k * r_tl)))
        pts.append(VectorPoint(Vec2(nx0 + r_tl, ny0), handle_in=Vec2(nx0 + r_tl - k * r_tl, ny0), handle_out=None))

    # Top-Right (TR)
    if r_tr <= 0.0:
        pts.append(VectorPoint(Vec2(nx1, ny0)))
    else:
        pts.append(VectorPoint(Vec2(nx1 - r_tr, ny0), handle_in=None, handle_out=Vec2(nx1 - r_tr + k * r_tr, ny0)))
        pts.append(VectorPoint(Vec2(nx1, ny0 + r_tr), handle_in=Vec2(nx1, ny0 + r_tr - k * r_tr), handle_out=None))

    # Bottom-Right (BR)
    if r_br <= 0.0:
        pts.append(VectorPoint(Vec2(nx1, ny1)))
    else:
        pts.append(VectorPoint(Vec2(nx1, ny1 - r_br), handle_in=None, handle_out=Vec2(nx1, ny1 - r_br + k * r_br)))
        pts.append(VectorPoint(Vec2(nx1 - r_br, ny1), handle_in=Vec2(nx1 - r_br + k * r_br, ny1), handle_out=None))

    # Bottom-Left (BL)
    if r_bl <= 0.0:
        pts.append(VectorPoint(Vec2(nx0, ny1)))
    else:
        pts.append(VectorPoint(Vec2(nx0 + r_bl, ny1), handle_in=None, handle_out=Vec2(nx0 + r_bl - k * r_bl, ny1)))
        pts.append(VectorPoint(Vec2(nx0, ny1 - r_bl), handle_in=Vec2(nx0, ny1 - r_bl + k * r_bl), handle_out=None))

    return pts


def detect_box_corners(
    vp: VectorPath,
) -> tuple[float, float, float, float, tuple[float, float, float, float]] | None:
    """Detect whether a closed VectorPath is a sharp or rounded rectangle.

    Returns (x0, y0, x1, y1, (r_tl, r_tr, r_br, r_bl)) or None.
    """
    if not vp.closed or vp.subpaths or vp.triangles:
        return None
    pts = vp.points
    n = len(pts)
    if n < 4 or n > 8:
        return None

    xs = [pt.pos.x for pt in pts]
    ys = [pt.pos.y for pt in pts]
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    w = x1 - x0
    h = y1 - y0
    if w < 4.0 or h < 4.0:
        return None

    eps = min(2.0, max(0.5, min(w, h) * 0.004))

    def _has_curved_handle(pt: VectorPoint) -> bool:
        if pt.handle_in is not None and pt.handle_in.distance_to(pt.pos) > 0.25:
            return True
        if pt.handle_out is not None and pt.handle_out.distance_to(pt.pos) > 0.25:
            return True
        return False

    for pt in pts:
        on_edge = (
            abs(pt.pos.x - x0) <= eps
            or abs(pt.pos.x - x1) <= eps
            or abs(pt.pos.y - y0) <= eps
            or abs(pt.pos.y - y1) <= eps
        )
        if not on_edge:
            return None

    corners_spec = (
        (x0, y0, y0, x0, 1.0, 1.0),    # 0: TL
        (x1, y0, y0, x1, -1.0, 1.0),   # 1: TR
        (x1, y1, y1, x1, -1.0, -1.0),  # 2: BR
        (x0, y1, y1, x0, 1.0, -1.0),   # 3: BL
    )

    if n == 4:
        matched: set[int] = set()
        for cx, cy, _hy, _vx, _dx, _dy in corners_spec:
            found = next(
                (
                    i for i, pt in enumerate(pts)
                    if abs(pt.pos.x - cx) <= eps and abs(pt.pos.y - cy) <= eps and not _has_curved_handle(pt)
                ),
                None,
            )
            if found is None or found in matched:
                return None
            matched.add(found)
        return (x0, y0, x1, y1, (0.0, 0.0, 0.0, 0.0))

    used: set[int] = set()
    radii = [0.0, 0.0, 0.0, 0.0]

    for c_idx, (cx, cy, edge_hy, edge_vx, dx_in, dy_in) in enumerate(corners_spec):
        sharp_idx = next(
            (
                i for i, pt in enumerate(pts)
                if i not in used
                and abs(pt.pos.x - cx) <= eps
                and abs(pt.pos.y - cy) <= eps
                and not _has_curved_handle(pt)
            ),
            None,
        )
        if sharp_idx is not None:
            used.add(sharp_idx)
            radii[c_idx] = 0.0
            continue

        # Rounded corner: find closest point on horizontal edge and closest point on vertical edge.
        best_h: tuple[float, int] | None = None
        best_v: tuple[float, int] | None = None
        for i, pt in enumerate(pts):
            if i in used:
                continue
            if abs(pt.pos.y - edge_hy) <= eps:
                dist_x = (pt.pos.x - cx) * dx_in
                if 0.25 < dist_x <= w * 0.5 + eps:
                    if best_h is None or dist_x < best_h[0]:
                        best_h = (dist_x, i)
            if abs(pt.pos.x - edge_vx) <= eps:
                dist_y = (pt.pos.y - cy) * dy_in
                if 0.25 < dist_y <= h * 0.5 + eps:
                    if best_v is None or dist_y < best_v[0]:
                        best_v = (dist_y, i)

        if best_h is None or best_v is None:
            return None
        rx, ih = best_h
        ry, iv = best_v
        if ih == iv:
            return None
        if (ih - iv) % n not in (1, n - 1):
            return None
        if abs(rx - ry) > max(2.0, min(w, h) * 0.025):
            return None

        # Verify the segment between ih and iv uses handles pointing inward along the arc (not an uncurved chamfer).
        p_h, p_v = pts[ih], pts[iv]
        has_arc_handle = False
        if (iv - ih) % n == 1:
            h1, h2 = p_h.handle_out, p_v.handle_in
        else:
            h1, h2 = p_v.handle_out, p_h.handle_in
        for hp in (h1, h2):
            if hp is not None:
                if (x0 - eps <= hp.x <= x1 + eps) and (y0 - eps <= hp.y <= y1 + eps):
                    if hp.distance_to(p_h.pos) > 0.25 and hp.distance_to(p_v.pos) > 0.25:
                        has_arc_handle = True
        if not has_arc_handle:
            return None

        used.add(ih)
        used.add(iv)
        radii[c_idx] = 0.5 * (rx + ry)

    if len(used) != n:
        return None
    if (
        radii[0] + radii[1] > w + eps
        or radii[2] + radii[3] > w + eps
        or radii[0] + radii[3] > h + eps
        or radii[1] + radii[2] > h + eps
    ):
        return None

    return (x0, y0, x1, y1, (radii[0], radii[1], radii[2], radii[3]))


# Catalog of extended 2D shapes: (kind_id, display_label, category)
DRAW_SHAPE_CATALOG: tuple[tuple[str, str, str], ...] = (
    ("rounded_rect", "Rounded Rectangle (ជ្រុងមូល)", "Basic"),
    ("capsule", "Capsule / Pill (គ្រាប់ថ្នាំ)", "Basic"),
    ("pentagon", "Pentagon (បញ្ចកោណ 5)", "Polygons"),
    ("hexagon", "Hexagon (ឆកោណ 6)", "Polygons"),
    ("octagon", "Octagon (អដ្ឋកោណ 8)", "Polygons"),
    ("right_triangle", "Right Triangle (ត្រីកោណកែង)", "Polygons"),
    ("rhombus", "Rhombus / Diamond (ចតុកោណស្មើ)", "Polygons"),
    ("parallelogram", "Parallelogram (ប្រលេឡូក្រាម)", "Polygons"),
    ("trapezoid", "Trapezoid (ចតុកោណព្នាយ)", "Polygons"),
    ("kite", "Kite (រាងខ្លែង)", "Polygons"),
    ("cross", "Cross / Plus (សញ្ញាបូក)", "Symbols"),
    ("chevron", "Chevron / Pointer (ព្រួញទិស)", "Symbols"),
    ("checkmark", "Checkmark (សញ្ញាធីក)", "Symbols"),
    ("shield", "Shield / Tag (ខែល / ស្លាក)", "Symbols"),
    ("speech_bubble", "Speech Bubble (ប្រអប់សន្ទនា)", "Symbols"),
    ("heart", "Heart (បេះដូង)", "Organic & Curves"),
    ("crescent", "Crescent / Moon (ព្រះចន្ទ)", "Organic & Curves"),
    ("teardrop", "Teardrop (តំណក់ទឹក)", "Organic & Curves"),
    ("leaf", "Leaf (ស្លឹកឈើ)", "Organic & Curves"),
    ("arch", "Arch / Dome (ខ្លោងទ្វារ)", "Organic & Curves"),
    ("semicircle", "Semicircle (កន្លះរង្វង់)", "Organic & Curves"),
    ("pacman", "Pac-Man / Wedge (ចំណិតរង្វង់)", "Organic & Curves"),
    ("clover", "Clover / 4-Petal (ផ្កា ៤ ស្លឹក)", "Badges"),
    ("burst", "Starburst (ផ្កាយ ១២ កាំ)", "Badges"),
    ("wave_badge", "Scalloped Badge (ផ្ការលក)", "Badges"),
)


def make_named_shape_path(
    kind: str,
    x: float,
    y: float,
    width: float,
    height: float,
    style: ShapeStyle | None = None,
) -> VectorPath:
    """Build any extended 2D geometric or organic VectorPath inside bounding box (x, y, width, height)."""
    import math

    st = style or ShapeStyle()
    cx, cy = x + width * 0.5, y + height * 0.5
    rx, ry = width * 0.5, height * 0.5

    def _poly(pts_xy: list[tuple[float, float]], name: str) -> VectorPath:
        return VectorPath(
            name=name,
            points=[VectorPoint(Vec2(px, py)) for px, py in pts_xy],
            closed=True,
            style=st,
        )

    if kind == "rounded_rect":
        r = min(width, height) * 0.22
        return VectorPath(name="RoundedRect", points=build_rounded_box_points(x, y, x + width, y + height, (r, r, r, r)), closed=True, style=st)
    if kind == "capsule":
        r = min(width, height) * 0.5
        return VectorPath(name="Capsule", points=build_rounded_box_points(x, y, x + width, y + height, (r, r, r, r)), closed=True, style=st)
    if kind == "arch":
        r = min(rx, height * 0.65)
        return VectorPath(name="Arch", points=build_rounded_box_points(x, y, x + width, y + height, (r, r, 0.0, 0.0)), closed=True, style=st)
    if kind == "pentagon":
        return make_polygon_path(cx, cy, rx, ry, sides=5, style=st, name="Pentagon")
    if kind == "hexagon":
        return make_polygon_path(cx, cy, rx, ry, sides=6, style=st, name="Hexagon")
    if kind == "octagon":
        return make_polygon_path(cx, cy, rx, ry, sides=8, style=st, name="Octagon")
    if kind == "burst":
        return make_star_path(cx, cy, rx, ry, spikes=12, inner_ratio=0.70, style=st, name="Starburst")
    if kind == "right_triangle":
        return _poly([(x, y), (x + width, y + height), (x, y + height)], "RightTriangle")
    if kind == "rhombus":
        return _poly([(cx, y), (x + width, cy), (cx, y + height), (x, cy)], "Rhombus")
    if kind == "parallelogram":
        sk = width * 0.22
        return _poly([(x + sk, y), (x + width, y), (x + width - sk, y + height), (x, y + height)], "Parallelogram")
    if kind == "trapezoid":
        inset = width * 0.20
        return _poly([(x + inset, y), (x + width - inset, y), (x + width, y + height), (x, y + height)], "Trapezoid")
    if kind == "kite":
        return _poly([(cx, y), (x + width, y + height * 0.36), (cx, y + height), (x, y + height * 0.36)], "Kite")
    if kind == "cross":
        x1, x2 = x + width * 0.34, x + width * 0.66
        y1, y2 = y + height * 0.34, y + height * 0.66
        return _poly(
            [(x1, y), (x2, y), (x2, y1), (x + width, y1), (x + width, y2), (x2, y2),
             (x2, y + height), (x1, y + height), (x1, y2), (x, y2), (x, y1), (x1, y1)],
            "Cross",
        )
    if kind == "chevron":
        dx = width * 0.30
        return _poly([(x, y), (x + width - dx, y), (x + width, cy), (x + width - dx, y + height), (x, y + height), (x + dx, cy)], "Chevron")
    if kind == "checkmark":
        return _poly(
            [(x + width * 0.14, y + height * 0.56), (x + width * 0.38, y + height * 0.80),
             (x + width * 0.88, y + height * 0.22), (x + width, y + height * 0.34),
             (x + width * 0.38, y + height), (x, y + height * 0.68)],
            "Checkmark",
        )
    if kind == "shield":
        pts = [
            VectorPoint(Vec2(x, y)),
            VectorPoint(Vec2(x + width, y)),
            VectorPoint(Vec2(x + width, y + height * 0.55), handle_out=Vec2(x + width, y + height * 0.82)),
            VectorPoint(Vec2(cx, y + height), handle_in=Vec2(x + width * 0.72, y + height * 0.94), handle_out=Vec2(x + width * 0.28, y + height * 0.94)),
            VectorPoint(Vec2(x, y + height * 0.55), handle_in=Vec2(x, y + height * 0.82)),
        ]
        return VectorPath(name="Shield", points=pts, closed=True, style=st)
    if kind == "speech_bubble":
        bh = height * 0.78
        return _poly(
            [(x, y), (x + width, y), (x + width, y + bh),
             (x + width * 0.42, y + bh), (x + width * 0.22, y + height), (x + width * 0.25, y + bh),
             (x, y + bh)],
            "SpeechBubble",
        )
    if kind == "heart":
        pts = [
            VectorPoint(Vec2(cx, y + height * 0.26), handle_in=Vec2(cx - width * 0.10, y + height * 0.04), handle_out=Vec2(cx + width * 0.10, y + height * 0.04)),
            VectorPoint(Vec2(x + width, y + height * 0.32), handle_in=Vec2(x + width * 0.86, y), handle_out=Vec2(x + width, y + height * 0.60)),
            VectorPoint(Vec2(cx, y + height), handle_in=Vec2(x + width * 0.72, y + height * 0.80), handle_out=Vec2(x + width * 0.28, y + height * 0.80)),
            VectorPoint(Vec2(x, y + height * 0.32), handle_in=Vec2(x, y + height * 0.60), handle_out=Vec2(x + width * 0.14, y)),
        ]
        return VectorPath(name="Heart", points=pts, closed=True, style=st)
    if kind == "crescent":
        pts = [
            VectorPoint(Vec2(x + width * 0.78, y + height * 0.06), handle_out=Vec2(x - width * 0.15, y - height * 0.02)),
            VectorPoint(Vec2(x + width * 0.06, cy), handle_in=Vec2(x + width * 0.06, y + height * 0.20), handle_out=Vec2(x + width * 0.06, y + height * 0.80)),
            VectorPoint(Vec2(x + width * 0.78, y + height * 0.94), handle_in=Vec2(x - width * 0.15, y + height * 1.02), handle_out=Vec2(x + width * 0.36, y + height * 0.84)),
            VectorPoint(Vec2(x + width * 0.44, cy), handle_in=Vec2(x + width * 0.44, y + height * 0.68), handle_out=Vec2(x + width * 0.44, y + height * 0.32)),
        ]
        pts[0].handle_in = Vec2(x + width * 0.36, y + height * 0.16)
        return VectorPath(name="Crescent", points=pts, closed=True, style=st)
    if kind == "teardrop":
        pts = [
            VectorPoint(Vec2(cx, y), handle_out=Vec2(x + width * 0.72, y + height * 0.34)),
            VectorPoint(Vec2(x + width, y + height * 0.64), handle_in=Vec2(x + width, y + height * 0.48), handle_out=Vec2(x + width, y + height * 0.86)),
            VectorPoint(Vec2(cx, y + height), handle_in=Vec2(x + width * 0.78, y + height), handle_out=Vec2(x + width * 0.22, y + height)),
            VectorPoint(Vec2(x, y + height * 0.64), handle_in=Vec2(x, y + height * 0.86), handle_out=Vec2(x, y + height * 0.48)),
        ]
        pts[0].handle_in = Vec2(x + width * 0.28, y + height * 0.34)
        return VectorPath(name="Teardrop", points=pts, closed=True, style=st)
    if kind == "leaf":
        pts = [
            VectorPoint(Vec2(x, y + height), handle_out=Vec2(x + width * 0.05, y + height * 0.18)),
            VectorPoint(Vec2(x + width, y), handle_in=Vec2(x + width * 0.45, y - height * 0.05), handle_out=Vec2(x + width * 0.95, y + height * 0.82)),
        ]
        pts[0].handle_in = Vec2(x + width * 0.55, y + height * 1.05)
        return VectorPath(name="Leaf", points=pts, closed=True, style=st)
    if kind == "semicircle":
        k = 0.5522847498
        pts = [
            VectorPoint(Vec2(x, y + height), handle_out=Vec2(x, y + height - k * height)),
            VectorPoint(Vec2(cx, y), handle_in=Vec2(cx - k * rx, y), handle_out=Vec2(cx + k * rx, y)),
            VectorPoint(Vec2(x + width, y + height), handle_in=Vec2(x + width, y + height - k * height)),
        ]
        return VectorPath(name="Semicircle", points=pts, closed=True, style=st)
    if kind == "pacman":
        pts = [VectorPoint(Vec2(cx, cy))]
        steps = 12
        a0, a1 = math.radians(32.0), math.radians(328.0)
        for i in range(steps + 1):
            ang = a0 + (a1 - a0) * (i / steps)
            pts.append(VectorPoint(Vec2(cx + math.cos(ang) * rx, cy + math.sin(ang) * ry)))
        return VectorPath(name="PacMan", points=pts, closed=True, style=st)
    if kind == "clover":
        pts: list[VectorPoint] = []
        for i in range(4):
            a_mid = (math.pi * 0.5) * i + math.pi * 0.25
            px = cx + math.cos(a_mid) * rx * 0.28
            py = cy + math.sin(a_mid) * ry * 0.28
            a_next = a_mid + math.pi * 0.5
            pts.append(
                VectorPoint(
                    Vec2(px, py),
                    handle_in=Vec2(cx + math.cos(a_mid - 0.35) * rx * 1.15, cy + math.sin(a_mid - 0.35) * ry * 1.15),
                    handle_out=Vec2(cx + math.cos(a_mid + 0.35) * rx * 1.15, cy + math.sin(a_mid + 0.35) * ry * 1.15),
                )
            )
            _ = a_next
        return VectorPath(name="Clover", points=pts, closed=True, style=st)
    if kind == "wave_badge":
        lobes = 10
        pts = []
        for i in range(lobes):
            a0 = 2.0 * math.pi * i / lobes
            a_mid = 2.0 * math.pi * (i + 0.5) / lobes
            pts.append(
                VectorPoint(
                    Vec2(cx + math.cos(a0) * rx * 0.80, cy + math.sin(a0) * ry * 0.80),
                    handle_in=Vec2(cx + math.cos(a0 - 0.25) * rx * 1.10, cy + math.sin(a0 - 0.25) * ry * 1.10),
                    handle_out=Vec2(cx + math.cos(a_mid) * rx * 1.10, cy + math.sin(a_mid) * ry * 1.10),
                )
            )
        return VectorPath(name="WaveBadge", points=pts, closed=True, style=st)

    return make_rectangle_path(x, y, width, height, st)
