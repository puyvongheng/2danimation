"""Pure-Python W3C SVG parser converting SVG strings/files into editable VectorPaths.

Zero PySide6 imports (`src/core/` architecture rule). Supports Unlimited-SVG (2048x2048
viewBox unpadding), VTracer spline SVGs, compound paths with holes, affine transform
stacks, gradients, and all SVG path commands (M/L/H/V/C/S/Q/T/A/Z).
"""

from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from src.core.math.vec2 import Vec2
from src.core.model.shapes import VectorPath, VectorPoint
from src.core.model.types import ShapeStyle

Affine2D = tuple[float, float, float, float, float, float]  # (a, b, c, d, e, f)
_IDENTITY_AFFINE: Affine2D = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)

_TOKEN_RE = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_TRANSFORM_FN_RE = re.compile(r"([a-zA-Z]+)\s*\(([^)]*)\)")
_NUM_RE = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")

_NAMED_COLORS: dict[str, str] = {
    "black": "#000000",
    "white": "#FFFFFF",
    "red": "#FF0000",
    "green": "#008000",
    "lime": "#00FF00",
    "blue": "#0000FF",
    "yellow": "#FFFF00",
    "cyan": "#00FFFF",
    "aqua": "#00FFFF",
    "magenta": "#FF00FF",
    "fuchsia": "#FF00FF",
    "gray": "#808080",
    "grey": "#808080",
    "silver": "#C0C0C0",
    "maroon": "#800000",
    "olive": "#808000",
    "purple": "#800080",
    "teal": "#008080",
    "navy": "#000080",
    "orange": "#FFA500",
    "pink": "#FFC0CB",
    "brown": "#A52A2A",
    "gold": "#FFD700",
    "coral": "#FF7F50",
    "tomato": "#FF6347",
    "salmon": "#FA8072",
    "khaki": "#F0E68C",
    "plum": "#DDA0DD",
    "violet": "#EE82EE",
    "indigo": "#4B0082",
    "turquoise": "#40E0D0",
    "skyblue": "#87CEEB",
    "steelblue": "#4682B4",
    "royalblue": "#4169E1",
    "dodgerblue": "#1E90FF",
    "slategray": "#708090",
    "slategrey": "#708090",
    "dimgray": "#696969",
    "dimgrey": "#696969",
    "lightgray": "#D3D3D3",
    "lightgrey": "#D3D3D3",
    "darkgray": "#A9A9A9",
    "darkgrey": "#A9A9A9",
    "whitesmoke": "#F5F5F5",
    "ivory": "#FFFFF0",
    "beige": "#F5F5DC",
    "wheat": "#F5DEB3",
    "tan": "#D2B48C",
    "chocolate": "#D2691E",
    "crimson": "#DC143C",
    "firebrick": "#B22222",
    "darkred": "#8B0000",
    "darkgreen": "#006400",
    "darkblue": "#00008B",
    "darkorange": "#FF8C00",
    "deeppink": "#FF1493",
    "hotpink": "#FF69B4",
}

_SKIP_CONTAINER_TAGS = frozenset({"defs", "clipPath", "mask", "pattern", "symbol", "marker", "metadata", "style", "title", "desc"})


def _mul_affine(m1: Affine2D, m2: Affine2D) -> Affine2D:
    a1, b1, c1, d1, e1, f1 = m1
    a2, b2, c2, d2, e2, f2 = m2
    return (
        a1 * a2 + c1 * b2,
        b1 * a2 + d1 * b2,
        a1 * c2 + c1 * d2,
        b1 * c2 + d1 * d2,
        a1 * e2 + c1 * f2 + e1,
        b1 * e2 + d1 * f2 + f1,
    )


def _apply_affine(m: Affine2D, pt: Vec2) -> Vec2:
    a, b, c, d, e, f = m
    return Vec2(a * pt.x + c * pt.y + e, b * pt.x + d * pt.y + f)


def _affine_scale(m: Affine2D) -> float:
    a, b, c, d, _, _ = m
    sx = math.hypot(a, b)
    sy = math.hypot(c, d)
    return 0.5 * (sx + sy) if (sx > 1e-6 and sy > 1e-6) else 1.0


def _parse_transform_attr(raw: str | None) -> Affine2D:
    if not raw:
        return _IDENTITY_AFFINE
    cur = _IDENTITY_AFFINE
    for m in _TRANSFORM_FN_RE.finditer(raw):
        fn = m.group(1).strip().lower()
        nums = [float(v) for v in _NUM_RE.findall(m.group(2))]
        step = _IDENTITY_AFFINE
        if fn == "matrix" and len(nums) >= 6:
            step = (nums[0], nums[1], nums[2], nums[3], nums[4], nums[5])
        elif fn == "translate" and len(nums) >= 1:
            tx = nums[0]
            ty = nums[1] if len(nums) >= 2 else 0.0
            step = (1.0, 0.0, 0.0, 1.0, tx, ty)
        elif fn == "scale" and len(nums) >= 1:
            sx = nums[0]
            sy = nums[1] if len(nums) >= 2 else sx
            step = (sx, 0.0, 0.0, sy, 0.0, 0.0)
        elif fn == "rotate" and len(nums) >= 1:
            rad = math.radians(nums[0])
            ca, sa = math.cos(rad), math.sin(rad)
            if len(nums) >= 3:
                cx, cy = nums[1], nums[2]
                step = _mul_affine((1.0, 0.0, 0.0, 1.0, cx, cy), _mul_affine((ca, sa, -sa, ca, 0.0, 0.0), (1.0, 0.0, 0.0, 1.0, -cx, -cy)))
            else:
                step = (ca, sa, -sa, ca, 0.0, 0.0)
        elif fn == "skewx" and len(nums) >= 1:
            step = (1.0, 0.0, math.tan(math.radians(nums[0])), 1.0, 0.0, 0.0)
        elif fn == "skewy" and len(nums) >= 1:
            step = (1.0, math.tan(math.radians(nums[0])), 0.0, 1.0, 0.0, 0.0)
        cur = _mul_affine(cur, step)
    return cur


def _parse_float_len(raw: str | None, default: float = 0.0) -> float:
    if not raw:
        return default
    m = _NUM_RE.search(str(raw))
    return float(m.group(0)) if m else default


def _parse_css_color(raw: str | None) -> tuple[str | None, float]:
    """Return (hex_rgb_or_None_if_disabled, alpha_multiplier)."""
    if raw is None:
        return None, 1.0
    s = raw.strip()
    if not s or s.lower() in ("none", "transparent"):
        return None, 0.0 if s.lower() == "transparent" else 1.0
    low = s.lower()
    if low in _NAMED_COLORS:
        return _NAMED_COLORS[low], 1.0
    if s.startswith("#"):
        hx = s[1:].strip()
        if len(hx) == 3:
            return f"#{hx[0]*2}{hx[1]*2}{hx[2]*2}".upper(), 1.0
        if len(hx) == 4:
            a = int(hx[3] * 2, 16) / 255.0
            return f"#{hx[0]*2}{hx[1]*2}{hx[2]*2}".upper(), a
        if len(hx) == 6:
            return f"#{hx}".upper(), 1.0
        if len(hx) == 8:
            a = int(hx[6:8], 16) / 255.0
            return f"#{hx[:6]}".upper(), a
    if low.startswith("rgb"):
        nums = [float(v) for v in _NUM_RE.findall(s)]
        if len(nums) >= 3:
            body = s[s.find("(") + 1 : s.rfind(")")] if "(" in s and ")" in s else s
            parts = [pt for pt in re.split(r"[\s,/]+", body.strip()) if pt]
            r = max(0, min(255, int(round(nums[0] * 2.55 if (len(parts) > 0 and "%" in parts[0]) else nums[0]))))
            g = max(0, min(255, int(round(nums[1] * 2.55 if (len(parts) > 1 and "%" in parts[1]) else nums[1]))))
            b = max(0, min(255, int(round(nums[2] * 2.55 if (len(parts) > 2 and "%" in parts[2]) else nums[2]))))
            if len(nums) >= 4:
                a_raw = nums[3] * 0.01 if (len(parts) > 3 and "%" in parts[3]) else nums[3]
                a = max(0.0, min(1.0, a_raw))
            else:
                a = 1.0
            return f"#{r:02X}{g:02X}{b:02X}", a
    if low.startswith("hsl"):
        import colorsys
        nums = [float(v) for v in _NUM_RE.findall(s)]
        if len(nums) >= 3:
            body = s[s.find("(") + 1 : s.rfind(")")] if "(" in s and ")" in s else s
            parts = [pt for pt in re.split(r"[\s,/]+", body.strip()) if pt]
            h = (nums[0] % 360.0) / 360.0
            s_is_pct = (len(parts) > 1 and "%" in parts[1]) or nums[1] > 1.0
            l_is_pct = (len(parts) > 2 and "%" in parts[2]) or nums[2] > 1.0
            sat = max(0.0, min(1.0, nums[1] * 0.01 if s_is_pct else nums[1]))
            lum = max(0.0, min(1.0, nums[2] * 0.01 if l_is_pct else nums[2]))
            rf, gf, bf = colorsys.hls_to_rgb(h, lum, sat)
            r = max(0, min(255, int(round(rf * 255.0))))
            g = max(0, min(255, int(round(gf * 255.0))))
            b = max(0, min(255, int(round(bf * 255.0))))
            if len(nums) >= 4:
                a_raw = nums[3] * 0.01 if (len(parts) > 3 and "%" in parts[3]) else nums[3]
                a = max(0.0, min(1.0, a_raw))
            else:
                a = 1.0
            return f"#{r:02X}{g:02X}{b:02X}", a
    return None, 1.0


def _collect_gradients(root: ET.Element) -> dict[str, tuple[str, list[tuple[float, str]]]]:
    """Parse <linearGradient> and <radialGradient> stops keyed by element id (with href inheritance)."""
    grads: dict[str, tuple[str, list[tuple[float, str]]]] = {}
    href_refs: dict[str, tuple[str, str]] = {}
    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        if tag not in ("linearGradient", "radialGradient"):
            continue
        gid = elem.attrib.get("id", "").strip()
        if not gid:
            continue
        gtype = "radial" if tag == "radialGradient" else "linear"
        stops: list[tuple[float, str]] = []
        for ch in elem:
            if ch.tag.split("}")[-1] != "stop":
                continue
            attrs = dict(ch.attrib)
            if "style" in attrs:
                for kv in attrs["style"].split(";"):
                    if ":" in kv:
                        k, v = kv.split(":", 1)
                        attrs[k.strip()] = v.strip()
            off_raw = attrs.get("offset", "0").strip()
            off = _parse_float_len(off_raw, 0.0)
            if "%" in off_raw:
                off *= 0.01
            off = max(0.0, min(1.0, off))
            scol, sa = _parse_css_color(attrs.get("stop-color", "#000000"))
            stop_op_raw = attrs.get("stop-opacity")
            stop_op = max(0.0, min(1.0, _parse_float_len(stop_op_raw, 1.0))) if stop_op_raw is not None else 1.0
            eff_a = max(0.0, min(1.0, sa * stop_op))
            hex_rgb = scol or "#000000"
            if eff_a < 0.999 and hex_rgb.startswith("#") and len(hex_rgb) == 7:
                hex_stop = f"#{int(round(eff_a * 255.0)):02X}{hex_rgb[1:]}"
            else:
                hex_stop = hex_rgb
            stops.append((off, hex_stop))
        if stops:
            grads[gid] = (gtype, stops)
        else:
            ref = (
                elem.attrib.get("href")
                or elem.attrib.get("{http://www.w3.org/1999/xlink}href")
                or ""
            ).strip()
            if ref.startswith("#"):
                href_refs[gid] = (gtype, ref[1:])
    # Resolve chained href / xlink:href gradient stop inheritance (cycle-guarded)
    for gid, (gtype, parent_id) in href_refs.items():
        seen = {gid}
        cur = parent_id
        while cur and cur not in seen:
            seen.add(cur)
            if cur in grads:
                grads[gid] = (gtype, list(grads[cur][1]))
                break
            nxt = href_refs.get(cur)
            cur = nxt[1] if nxt else ""
    return grads


def _arc_to_cubics(
    x0: float,
    y0: float,
    rx: float,
    ry: float,
    phi_deg: float,
    large_arc: bool,
    sweep: bool,
    x1: float,
    y1: float,
) -> list[tuple[Vec2, Vec2, Vec2]]:
    """Convert an SVG elliptical arc into 1..4 cubic Bezier segments (c1, c2, end)."""
    if (abs(x0 - x1) < 1e-7 and abs(y0 - y1) < 1e-7) or rx <= 1e-7 or ry <= 1e-7:
        return [(Vec2(x0, y0), Vec2(x1, y1), Vec2(x1, y1))]
    rx = abs(rx)
    ry = abs(ry)
    phi = math.radians(phi_deg % 360.0)
    cp, sp = math.cos(phi), math.sin(phi)

    dx2 = (x0 - x1) * 0.5
    dy2 = (y0 - y1) * 0.5
    x1p = cp * dx2 + sp * dy2
    y1p = -sp * dx2 + cp * dy2

    lam = (x1p * x1p) / (rx * rx) + (y1p * y1p) / (ry * ry)
    if lam > 1.0:
        sq_l = math.sqrt(lam)
        rx *= sq_l
        ry *= sq_l

    rx2, ry2 = rx * rx, ry * ry
    x1p2, y1p2 = x1p * x1p, y1p * y1p
    num = max(0.0, rx2 * ry2 - rx2 * y1p2 - ry2 * x1p2)
    den = max(1e-12, rx2 * y1p2 + ry2 * x1p2)
    coef = math.sqrt(num / den)
    if large_arc == sweep:
        coef = -coef
    cxp = coef * (rx * y1p / ry)
    cyp = coef * (-ry * x1p / rx)

    cx = cp * cxp - sp * cyp + (x0 + x1) * 0.5
    cy = sp * cxp + cp * cyp + (y0 + y1) * 0.5

    def _vec_ang(ux: float, uy: float, vx: float, vy: float) -> float:
        dot = ux * vx + uy * vy
        mag = max(1e-12, math.hypot(ux, uy) * math.hypot(vx, vy))
        ang = math.acos(max(-1.0, min(1.0, dot / mag)))
        return -ang if (ux * vy - uy * vx) < 0.0 else ang

    vx1, vy1 = (x1p - cxp) / rx, (y1p - cyp) / ry
    vx2, vy2 = (-x1p - cxp) / rx, (-y1p - cyp) / ry
    theta1 = _vec_ang(1.0, 0.0, vx1, vy1)
    dtheta = _vec_ang(vx1, vy1, vx2, vy2)
    if not sweep and dtheta > 0:
        dtheta -= math.tau
    elif sweep and dtheta < 0:
        dtheta += math.tau

    segs = max(1, int(math.ceil(abs(dtheta) / (math.pi * 0.5))))
    dt = dtheta / segs
    alpha = (4.0 / 3.0) * math.tan(dt * 0.25)

    def _pt_on_arc(th: float) -> tuple[float, float, float, float]:
        ct, st = math.cos(th), math.sin(th)
        px = cx + cp * rx * ct - sp * ry * st
        py = cy + sp * rx * ct + cp * ry * st
        dx = -cp * rx * st - sp * ry * ct
        dy = -sp * rx * st + cp * ry * ct
        return px, py, dx, dy

    out: list[tuple[Vec2, Vec2, Vec2]] = []
    t_cur = theta1
    px0, py0, dx0, dy0 = _pt_on_arc(t_cur)
    for _ in range(segs):
        t_nxt = t_cur + dt
        px1, py1, dx1, dy1 = _pt_on_arc(t_nxt)
        c1 = Vec2(px0 + alpha * dx0, py0 + alpha * dy0)
        c2 = Vec2(px1 - alpha * dx1, py1 - alpha * dy1)
        out.append((c1, c2, Vec2(px1, py1)))
        t_cur = t_nxt
        px0, py0, dx0, dy0 = px1, py1, dx1, dy1
    return out


def parse_svg_path_d(d_str: str) -> list[tuple[list[VectorPoint], bool]]:
    """Parse an SVG `<path d="...">` string into `[(points, is_closed), ...]` subpaths."""
    tokens = _TOKEN_RE.findall(d_str)
    if not tokens:
        return []

    subpaths: list[tuple[list[VectorPoint], bool]] = []
    cur_pts: list[VectorPoint] = []
    cur_closed = False

    cx, cy = 0.0, 0.0
    sx, sy = 0.0, 0.0
    last_cmd = ""
    last_cubic_ctrl: Vec2 | None = None
    last_quad_ctrl: Vec2 | None = None

    idx = 0
    n_tok = len(tokens)

    def _is_cmd(tok: str) -> bool:
        return len(tok) == 1 and tok.isalpha()

    def _next_num() -> float:
        nonlocal idx
        val = float(tokens[idx])
        idx += 1
        return val

    def _next_flag() -> bool:
        nonlocal idx
        tok = tokens[idx]
        # Compact SVG arc flags like "a10 10 0 0110 10" can concatenate flags
        if tok in ("0", "1"):
            idx += 1
            return tok == "1"
        if len(tok) > 1 and tok[0] in ("0", "1") and "." not in tok[:2]:
            flag = tok[0] == "1"
            tokens[idx] = tok[1:]
            return flag
        val = float(tok)
        idx += 1
        return abs(val) > 0.5

    def _flush_subpath() -> None:
        nonlocal cur_pts, cur_closed
        if len(cur_pts) >= 2:
            if cur_closed and len(cur_pts) >= 3 and cur_pts[0].pos.distance_to(cur_pts[-1].pos) < 1e-3:
                if cur_pts[-1].handle_in is not None:
                    cur_pts[0].handle_in = cur_pts[-1].handle_in
                cur_pts.pop()
            if len(cur_pts) >= 2:
                subpaths.append((cur_pts, cur_closed))
        cur_pts = []
        cur_closed = False

    cmd = ""
    while idx < n_tok:
        if _is_cmd(tokens[idx]):
            cmd = tokens[idx]
            idx += 1
        elif not cmd:
            break

        if cmd in ("M", "m"):
            _flush_subpath()
            rx = _next_num()
            ry = _next_num()
            if cmd == "m":
                cx += rx
                cy += ry
            else:
                cx, cy = rx, ry
            sx, sy = cx, cy
            cur_pts = [VectorPoint(pos=Vec2(cx, cy))]
            cur_closed = False
            last_cubic_ctrl = None
            last_quad_ctrl = None
            last_cmd = cmd
            cmd = "l" if cmd == "m" else "L"
        elif cmd in ("Z", "z"):
            cur_closed = True
            cx, cy = sx, sy
            _flush_subpath()
            last_cubic_ctrl = None
            last_quad_ctrl = None
            last_cmd = cmd
            cmd = ""
        elif cmd in ("L", "l"):
            x = _next_num()
            y = _next_num()
            if cmd == "l":
                x += cx
                y += cy
            cx, cy = x, y
            if not cur_pts:
                cur_pts.append(VectorPoint(pos=Vec2(cx, cy)))
            elif cur_pts[-1].pos.distance_to(Vec2(cx, cy)) > 1e-5:
                cur_pts.append(VectorPoint(pos=Vec2(cx, cy)))
            last_cubic_ctrl = None
            last_quad_ctrl = None
            last_cmd = cmd
        elif cmd in ("H", "h"):
            x = _next_num()
            cx = (cx + x) if cmd == "h" else x
            if not cur_pts or cur_pts[-1].pos.distance_to(Vec2(cx, cy)) > 1e-5:
                cur_pts.append(VectorPoint(pos=Vec2(cx, cy)))
            last_cubic_ctrl = None
            last_quad_ctrl = None
            last_cmd = cmd
        elif cmd in ("V", "v"):
            y = _next_num()
            cy = (cy + y) if cmd == "v" else y
            if not cur_pts or cur_pts[-1].pos.distance_to(Vec2(cx, cy)) > 1e-5:
                cur_pts.append(VectorPoint(pos=Vec2(cx, cy)))
            last_cubic_ctrl = None
            last_quad_ctrl = None
            last_cmd = cmd
        elif cmd in ("C", "c"):
            x1, y1 = _next_num(), _next_num()
            x2, y2 = _next_num(), _next_num()
            x, y = _next_num(), _next_num()
            if cmd == "c":
                x1 += cx
                y1 += cy
                x2 += cx
                y2 += cy
                x += cx
                y += cy
            if not cur_pts:
                cur_pts.append(VectorPoint(pos=Vec2(cx, cy)))
            c1 = Vec2(x1, y1)
            c2 = Vec2(x2, y2)
            end = Vec2(x, y)
            if c1.distance_to(cur_pts[-1].pos) > 1e-4:
                cur_pts[-1].handle_out = c1
            hin = c2 if c2.distance_to(end) > 1e-4 else None
            cur_pts.append(VectorPoint(pos=end, handle_in=hin))
            cx, cy = x, y
            last_cubic_ctrl = c2
            last_quad_ctrl = None
            last_cmd = cmd
        elif cmd in ("S", "s"):
            x2, y2 = _next_num(), _next_num()
            x, y = _next_num(), _next_num()
            if cmd == "s":
                x2 += cx
                y2 += cy
                x += cx
                y += cy
            if not cur_pts:
                cur_pts.append(VectorPoint(pos=Vec2(cx, cy)))
            if last_cmd in ("C", "c", "S", "s") and last_cubic_ctrl is not None:
                c1 = Vec2(2.0 * cx - last_cubic_ctrl.x, 2.0 * cy - last_cubic_ctrl.y)
            else:
                c1 = Vec2(cx, cy)
            c2 = Vec2(x2, y2)
            end = Vec2(x, y)
            if c1.distance_to(cur_pts[-1].pos) > 1e-4:
                cur_pts[-1].handle_out = c1
            hin = c2 if c2.distance_to(end) > 1e-4 else None
            cur_pts.append(VectorPoint(pos=end, handle_in=hin))
            cx, cy = x, y
            last_cubic_ctrl = c2
            last_quad_ctrl = None
            last_cmd = cmd
        elif cmd in ("Q", "q"):
            qx, qy = _next_num(), _next_num()
            x, y = _next_num(), _next_num()
            if cmd == "q":
                qx += cx
                qy += cy
                x += cx
                y += cy
            if not cur_pts:
                cur_pts.append(VectorPoint(pos=Vec2(cx, cy)))
            p0 = Vec2(cx, cy)
            q = Vec2(qx, qy)
            end = Vec2(x, y)
            c1 = Vec2(p0.x + (2.0 / 3.0) * (q.x - p0.x), p0.y + (2.0 / 3.0) * (q.y - p0.y))
            c2 = Vec2(end.x + (2.0 / 3.0) * (q.x - end.x), end.y + (2.0 / 3.0) * (q.y - end.y))
            if c1.distance_to(cur_pts[-1].pos) > 1e-4:
                cur_pts[-1].handle_out = c1
            hin = c2 if c2.distance_to(end) > 1e-4 else None
            cur_pts.append(VectorPoint(pos=end, handle_in=hin))
            cx, cy = x, y
            last_quad_ctrl = q
            last_cubic_ctrl = None
            last_cmd = cmd
        elif cmd in ("T", "t"):
            x, y = _next_num(), _next_num()
            if cmd == "t":
                x += cx
                y += cy
            if not cur_pts:
                cur_pts.append(VectorPoint(pos=Vec2(cx, cy)))
            if last_cmd in ("Q", "q", "T", "t") and last_quad_ctrl is not None:
                q = Vec2(2.0 * cx - last_quad_ctrl.x, 2.0 * cy - last_quad_ctrl.y)
            else:
                q = Vec2(cx, cy)
            p0 = Vec2(cx, cy)
            end = Vec2(x, y)
            c1 = Vec2(p0.x + (2.0 / 3.0) * (q.x - p0.x), p0.y + (2.0 / 3.0) * (q.y - p0.y))
            c2 = Vec2(end.x + (2.0 / 3.0) * (q.x - end.x), end.y + (2.0 / 3.0) * (q.y - end.y))
            if c1.distance_to(cur_pts[-1].pos) > 1e-4:
                cur_pts[-1].handle_out = c1
            hin = c2 if c2.distance_to(end) > 1e-4 else None
            cur_pts.append(VectorPoint(pos=end, handle_in=hin))
            cx, cy = x, y
            last_quad_ctrl = q
            last_cubic_ctrl = None
            last_cmd = cmd
        elif cmd in ("A", "a"):
            rx = _next_num()
            ry = _next_num()
            rot = _next_num()
            large_arc = _next_flag()
            sweep = _next_flag()
            x = _next_num()
            y = _next_num()
            if cmd == "a":
                x += cx
                y += cy
            if not cur_pts:
                cur_pts.append(VectorPoint(pos=Vec2(cx, cy)))
            for c1, c2, end in _arc_to_cubics(cx, cy, rx, ry, rot, large_arc, sweep, x, y):
                if c1.distance_to(cur_pts[-1].pos) > 1e-4:
                    cur_pts[-1].handle_out = c1
                hin = c2 if c2.distance_to(end) > 1e-4 else None
                cur_pts.append(VectorPoint(pos=end, handle_in=hin))
            cx, cy = x, y
            last_cubic_ctrl = None
            last_quad_ctrl = None
            last_cmd = cmd
        else:
            break

    _flush_subpath()
    return subpaths


def _ellipse_points(cx: float, cy: float, rx: float, ry: float) -> list[VectorPoint]:
    k = 0.5522847498
    kx, ky = rx * k, ry * k
    return [
        VectorPoint(Vec2(cx, cy - ry), handle_in=Vec2(cx - kx, cy - ry), handle_out=Vec2(cx + kx, cy - ry)),
        VectorPoint(Vec2(cx + rx, cy), handle_in=Vec2(cx + rx, cy - ky), handle_out=Vec2(cx + rx, cy + ky)),
        VectorPoint(Vec2(cx, cy + ry), handle_in=Vec2(cx + kx, cy + ry), handle_out=Vec2(cx - kx, cy + ry)),
        VectorPoint(Vec2(cx - rx, cy), handle_in=Vec2(cx - rx, cy + ky), handle_out=Vec2(cx - rx, cy - ky)),
    ]


def _transform_points(pts: list[VectorPoint], mat: Affine2D) -> list[VectorPoint]:
    if mat == _IDENTITY_AFFINE:
        return pts
    out: list[VectorPoint] = []
    for p in pts:
        npos = _apply_affine(mat, p.pos)
        nhin = _apply_affine(mat, p.handle_in) if p.handle_in is not None else None
        nhout = _apply_affine(mat, p.handle_out) if p.handle_out is not None else None
        out.append(VectorPoint(pos=npos, handle_in=nhin, handle_out=nhout))
    return out


def _sanitize_svg_xml(svg_text: str) -> str:
    """Extract `<svg ...>...</svg>` from raw/markdown text and repair truncated closing tags."""
    s = svg_text.strip()
    start = s.find("<svg")
    if start >= 0:
        s = s[start:]
    end = s.rfind("</svg>")
    if end >= 0:
        s = s[: end + 6]
    elif s.startswith("<svg"):
        # Streaming LLM outputs truncated at max_tokens: drop incomplete trailing tag and close <svg>
        last_gt = s.rfind(">")
        last_lt = s.rfind("<")
        if last_lt > last_gt:
            s = s[:last_lt]
        open_gs = len(re.findall(r"<g\b(?![^>]*/>)", s)) - len(re.findall(r"</g\s*>", s))
        s = s + ("</g>" * max(0, open_gs)) + "</svg>"
    # Strip XML external entity declarations if any, and bare '&' outside entities
    s = re.sub(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)", "&amp;", s)
    return s


def parse_svg_to_vector_paths(
    svg_text: str,
    *,
    target_size: tuple[float, float] | None = None,
    unpad_unlimited_svg_2048: tuple[int, int] | None = None,
) -> tuple[list[VectorPath], tuple[float, float]]:
    """Parse an SVG string into `(vector_paths, (view_w, view_h))`.

    * `unpad_unlimited_svg_2048=(orig_w, orig_h)` reverses Unlimited-SVG's
      `ImageOps.pad((2048, 2048), color=(127, 127, 127))` coordinate framing so
      paths align 1-to-1 with an ImageLayer of size `(orig_w, orig_h)`.
    * `target_size=(dst_w, dst_h)` scales the SVG's viewBox into `(dst_w, dst_h)`.
    """
    cleaned = _sanitize_svg_xml(svg_text)
    if not cleaned:
        return [], (0.0, 0.0)
    root = ET.fromstring(cleaned)
    grads = _collect_gradients(root)

    vb_x, vb_y = 0.0, 0.0
    vb_w = _parse_float_len(root.attrib.get("width"), 0.0)
    vb_h = _parse_float_len(root.attrib.get("height"), 0.0)
    vb_raw = root.attrib.get("viewBox") or root.attrib.get("viewbox")
    if vb_raw:
        vb_nums = [float(v) for v in _NUM_RE.findall(vb_raw)]
        if len(vb_nums) >= 4:
            vb_x, vb_y, vb_w, vb_h = vb_nums[0], vb_nums[1], vb_nums[2], vb_nums[3]
    if vb_w <= 0.0:
        vb_w = 2048.0 if unpad_unlimited_svg_2048 else 512.0
    if vb_h <= 0.0:
        vb_h = 2048.0 if unpad_unlimited_svg_2048 else 512.0

    root_mat = _IDENTITY_AFFINE
    out_w, out_h = vb_w, vb_h
    if unpad_unlimited_svg_2048 is not None:
        orig_w, orig_h = max(1, int(unpad_unlimited_svg_2048[0])), max(1, int(unpad_unlimited_svg_2048[1]))
        pad_scale = min(vb_w / float(orig_w), vb_h / float(orig_h))
        pad_x = (vb_w - orig_w * pad_scale) * 0.5
        pad_y = (vb_h - orig_h * pad_scale) * 0.5
        inv_s = 1.0 / max(1e-6, pad_scale)
        root_mat = (inv_s, 0.0, 0.0, inv_s, -(vb_x + pad_x) * inv_s, -(vb_y + pad_y) * inv_s)
        out_w, out_h = float(orig_w), float(orig_h)
    elif target_size is not None and target_size[0] > 0 and target_size[1] > 0:
        sx = float(target_size[0]) / max(1e-6, vb_w)
        sy = float(target_size[1]) / max(1e-6, vb_h)
        root_mat = (sx, 0.0, 0.0, sy, -vb_x * sx, -vb_y * sy)
        out_w, out_h = float(target_size[0]), float(target_size[1])
    elif abs(vb_x) > 1e-6 or abs(vb_y) > 1e-6:
        root_mat = (1.0, 0.0, 0.0, 1.0, -vb_x, -vb_y)

    results: list[VectorPath] = []

    def _merge_style_attrs(parent_style: dict[str, str], elem: ET.Element) -> dict[str, str]:
        st = dict(parent_style)
        for k in ("fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "opacity", "fill-opacity", "stroke-opacity", "display", "visibility"):
            if k in elem.attrib:
                st[k] = elem.attrib[k].strip()
        if "style" in elem.attrib:
            for item in elem.attrib["style"].split(";"):
                if ":" in item:
                    k, v = item.split(":", 1)
                    st[k.strip().lower()] = v.strip()
        return st

    def _build_shape_style(st_dict: dict[str, str], mat: Affine2D, is_closed_default: bool) -> ShapeStyle | None:
        if st_dict.get("display", "").lower() == "none" or st_dict.get("visibility", "").lower() == "hidden":
            return None
        op = max(0.0, min(1.0, _parse_float_len(st_dict.get("opacity"), 1.0)))
        fill_raw = st_dict.get("fill")
        stroke_raw = st_dict.get("stroke")

        grad_enabled = False
        grad_type = "linear"
        grad_stops: list[tuple[float, str]] = []
        grad_c2 = "#1E88E5"

        if fill_raw and fill_raw.strip().lower().startswith("url("):
            gid = fill_raw.strip()[4:-1].strip().strip("'\"#")
            if gid in grads:
                grad_type, grad_stops = grads[gid]
                grad_enabled = len(grad_stops) >= 2
                fill_col = grad_stops[0][1]
                grad_c2 = grad_stops[-1][1]
                fill_a = 1.0
                fill_on = True
            else:
                fill_col, fill_a, fill_on = "#808080", 1.0, True
        elif fill_raw is None:
            # W3C SVG default fill is black (#000000) unless explicitly fill="none"
            fill_col, fill_a, fill_on = "#000000", 1.0, is_closed_default
        else:
            parsed_fc, fill_a = _parse_css_color(fill_raw)
            fill_on = parsed_fc is not None and fill_a > 1e-4
            fill_col = parsed_fc or "#000000"

        fill_op = max(0.0, min(1.0, _parse_float_len(st_dict.get("fill-opacity"), 1.0))) * fill_a

        if stroke_raw is None:
            stroke_on = False
            stroke_col = "#1A1A2E"
            stroke_a = 1.0
        else:
            parsed_sc, stroke_a = _parse_css_color(stroke_raw)
            stroke_on = parsed_sc is not None and stroke_a > 1e-4
            stroke_col = parsed_sc or "#1A1A2E"
        stroke_op = max(0.0, min(1.0, _parse_float_len(st_dict.get("stroke-opacity"), 1.0))) * stroke_a
        sw = _parse_float_len(st_dict.get("stroke-width"), 1.0) * _affine_scale(mat)
        if sw <= 1e-4:
            stroke_on = False

        if not fill_on and not stroke_on:
            return None

        eff_op = op * (fill_op if fill_on and not stroke_on else (stroke_op if stroke_on and not fill_on else max(fill_op, stroke_op)))
        cap_raw = st_dict.get("stroke-linecap", "round").lower()
        join_raw = st_dict.get("stroke-linejoin", "round").lower()
        return ShapeStyle(
            fill_color=fill_col,
            fill_enabled=fill_on,
            stroke_color=stroke_col,
            stroke_enabled=stroke_on,
            stroke_width=max(0.25, sw) if stroke_on else 1.0,
            stroke_cap=cap_raw if cap_raw in ("butt", "round", "square") else "round",
            stroke_join=join_raw if join_raw in ("miter", "round", "bevel") else "round",
            opacity=max(0.01, min(1.0, eff_op)),
            gradient_enabled=grad_enabled,
            gradient_type=grad_type,
            gradient_color2=grad_c2,
            gradient_stops=list(grad_stops),
        )

    def _walk(elem: ET.Element, parent_mat: Affine2D, parent_style: dict[str, str]) -> None:
        tag = elem.tag.split("}")[-1]
        if tag in _SKIP_CONTAINER_TAGS:
            return
        local_mat = _parse_transform_attr(elem.attrib.get("transform"))
        mat = _mul_affine(parent_mat, local_mat)
        st_dict = _merge_style_attrs(parent_style, elem)
        el_name = elem.attrib.get("id") or f"SVG_{tag}_{len(results) + 1}"

        if tag == "path":
            d_str = elem.attrib.get("d", "")
            subs = parse_svg_path_d(d_str)
            if subs:
                any_closed = any(cl for _, cl in subs)
                style = _build_shape_style(st_dict, mat, is_closed_default=True)
                if style is not None:
                    tf_subs = [(_transform_points(pts, mat), cl) for pts, cl in subs if len(pts) >= 2]
                    if tf_subs:
                        if len(tf_subs) == 1:
                            pts0, cl0 = tf_subs[0]
                            results.append(VectorPath(name=el_name, points=pts0, closed=cl0 or style.fill_enabled, style=style))
                        elif all(cl or style.fill_enabled for _, cl in tf_subs):
                            all_sp = [pts for pts, _ in tf_subs]
                            results.append(
                                VectorPath(
                                    name=el_name,
                                    points=list(all_sp[0]),
                                    closed=True,
                                    style=style,
                                    subpaths=all_sp,
                                )
                            )
                        else:
                            for s_i, (pts_i, cl_i) in enumerate(tf_subs):
                                results.append(
                                    VectorPath(
                                        name=f"{el_name}_{s_i + 1}",
                                        points=pts_i,
                                        closed=cl_i or (any_closed and style.fill_enabled),
                                        style=ShapeStyle(**style.__dict__),
                                    )
                                )
        elif tag == "rect":
            x = _parse_float_len(elem.attrib.get("x"), 0.0)
            y = _parse_float_len(elem.attrib.get("y"), 0.0)
            w = _parse_float_len(elem.attrib.get("width"), 0.0)
            h = _parse_float_len(elem.attrib.get("height"), 0.0)
            if w > 0.0 and h > 0.0:
                style = _build_shape_style(st_dict, mat, is_closed_default=True)
                if style is not None:
                    rx = min(w * 0.5, max(0.0, _parse_float_len(elem.attrib.get("rx"), 0.0)))
                    ry = min(h * 0.5, max(0.0, _parse_float_len(elem.attrib.get("ry"), rx)))
                    if rx <= 0.0 and ry > 0.0:
                        rx = min(w * 0.5, ry)
                    if rx > 1e-4 and ry > 1e-4:
                        k = 0.5522847498
                        kx, ky = rx * k, ry * k
                        pts = [
                            VectorPoint(Vec2(x + rx, y), handle_in=Vec2(x + rx - kx, y)),
                            VectorPoint(Vec2(x + w - rx, y), handle_out=Vec2(x + w - rx + kx, y)),
                            VectorPoint(Vec2(x + w, y + ry), handle_in=Vec2(x + w, y + ry - ky)),
                            VectorPoint(Vec2(x + w, y + h - ry), handle_out=Vec2(x + w, y + h - ry + ky)),
                            VectorPoint(Vec2(x + w - rx, y + h), handle_in=Vec2(x + w - rx + kx, y + h)),
                            VectorPoint(Vec2(x + rx, y + h), handle_out=Vec2(x + rx - kx, y + h)),
                            VectorPoint(Vec2(x, y + h - ry), handle_in=Vec2(x, y + h - ry + ky)),
                            VectorPoint(Vec2(x, y + ry), handle_out=Vec2(x, y + ry - ky)),
                        ]
                    else:
                        pts = [
                            VectorPoint(Vec2(x, y)),
                            VectorPoint(Vec2(x + w, y)),
                            VectorPoint(Vec2(x + w, y + h)),
                            VectorPoint(Vec2(x, y + h)),
                        ]
                    results.append(VectorPath(name=el_name, points=_transform_points(pts, mat), closed=True, style=style))
        elif tag in ("circle", "ellipse"):
            cx_e = _parse_float_len(elem.attrib.get("cx"), 0.0)
            cy_e = _parse_float_len(elem.attrib.get("cy"), 0.0)
            if tag == "circle":
                rx_e = ry_e = _parse_float_len(elem.attrib.get("r"), 0.0)
            else:
                rx_e = _parse_float_len(elem.attrib.get("rx"), 0.0)
                ry_e = _parse_float_len(elem.attrib.get("ry"), 0.0)
            if rx_e > 0.0 and ry_e > 0.0:
                style = _build_shape_style(st_dict, mat, is_closed_default=True)
                if style is not None:
                    pts = _ellipse_points(cx_e, cy_e, rx_e, ry_e)
                    results.append(VectorPath(name=el_name, points=_transform_points(pts, mat), closed=True, style=style))
        elif tag in ("polygon", "polyline"):
            nums = [float(v) for v in _NUM_RE.findall(elem.attrib.get("points", ""))]
            if len(nums) >= 4:
                is_poly = tag == "polygon"
                style = _build_shape_style(st_dict, mat, is_closed_default=is_poly)
                if style is not None:
                    pts = [VectorPoint(Vec2(nums[i], nums[i + 1])) for i in range(0, len(nums) - 1, 2)]
                    results.append(VectorPath(name=el_name, points=_transform_points(pts, mat), closed=is_poly, style=style))
        elif tag == "line":
            x1 = _parse_float_len(elem.attrib.get("x1"), 0.0)
            y1 = _parse_float_len(elem.attrib.get("y1"), 0.0)
            x2 = _parse_float_len(elem.attrib.get("x2"), 0.0)
            y2 = _parse_float_len(elem.attrib.get("y2"), 0.0)
            style = _build_shape_style(st_dict, mat, is_closed_default=False)
            if style is not None:
                style.fill_enabled = False
                pts = [VectorPoint(Vec2(x1, y1)), VectorPoint(Vec2(x2, y2))]
                results.append(VectorPath(name=el_name, points=_transform_points(pts, mat), closed=False, style=style))

        for child in elem:
            _walk(child, mat, st_dict)

    _walk(root, root_mat, {})

    # If unpadding Unlimited-SVG 2048x2048 letterboxed output, drop any full-2048 gray pad backdrop
    if unpad_unlimited_svg_2048 is not None and len(results) >= 2:
        first = results[0]
        if len(first.points) == 4 and first.style.fill_color.upper() in ("#7F7F7F", "#808080", "#7E7E7E"):
            xs = [p.pos.x for p in first.points]
            ys = [p.pos.y for p in first.points]
            if (max(xs) - min(xs)) > out_w * 1.02 or (max(ys) - min(ys)) > out_h * 1.02:
                results.pop(0)

    return results, (out_w, out_h)


def parse_svg_file_to_vector_paths(
    svg_path: str | Path,
    *,
    target_size: tuple[float, float] | None = None,
) -> list[VectorPath]:
    """Read an `.svg` file from disk and parse all shapes into `VectorPath` objects."""
    svg_text = Path(svg_path).read_text(encoding="utf-8-sig", errors="replace")
    paths, _ = parse_svg_to_vector_paths(svg_text, target_size=target_size)
    return paths
