"""Pure-Python + NumPy Lightweight 3D Low-Poly Scene Builder Core.

Zero PySide6 imports (follows AGENTS.md architecture boundary):
- Extrudes 2D vector templates (house, roof, mountain, road, tree, building)
  and custom 2D polygons / SVG paths into low-poly 3D meshes.
- Handles 3D perspective projection, painter's-algorithm face sorting with
  directional lighting, grid snapping, and mouse ray-to-ground intersection.
- Serializes / deserializes lightweight JSON scene files.
"""
from __future__ import annotations

import json
import math
import re
import uuid
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Scene3DObject:
    """Single low-poly 3D object extruded from a 2D template or custom polygon."""

    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    name: str = "House"
    kind: str = "box"  # "box", "roof", "mountain", "road", "tree", "custom"
    x: float = 0.0
    y: float = 0.0  # Elevation above ground grid (0 = on ground)
    z: float = 0.0
    width: float = 2.0
    height: float = 2.0  # Extrusion height
    depth: float = 2.0
    rotation_y: float = 0.0  # Degrees around vertical Y axis
    scale: float = 1.0
    color: str = "#E2E8F0"
    polygon_2d: list[tuple[float, float]] = field(default_factory=list)  # Normalized [-1, 1] XZ footprint

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "kind": self.kind,
            "x": round(self.x, 4),
            "y": round(self.y, 4),
            "z": round(self.z, 4),
            "width": round(self.width, 4),
            "height": round(self.height, 4),
            "depth": round(self.depth, 4),
            "rotation_y": round(self.rotation_y, 2),
            "scale": round(self.scale, 4),
            "color": self.color,
            "polygon_2d": [[round(px, 4), round(pz, 4)] for px, pz in self.polygon_2d],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Scene3DObject:
        raw_poly = data.get("polygon_2d") or []
        poly = [(float(p[0]), float(p[1])) for p in raw_poly if isinstance(p, (list, tuple)) and len(p) >= 2]
        return cls(
            id=str(data.get("id") or uuid.uuid4().hex[:8]),
            name=str(data.get("name") or "Object"),
            kind=str(data.get("kind") or "box"),
            x=float(data.get("x", 0.0)),
            y=float(data.get("y", 0.0)),
            z=float(data.get("z", 0.0)),
            width=float(data.get("width", 2.0)),
            height=float(data.get("height", 2.0)),
            depth=float(data.get("depth", 2.0)),
            rotation_y=float(data.get("rotation_y", 0.0)),
            scale=float(data.get("scale", 1.0)),
            color=str(data.get("color") or "#E2E8F0"),
            polygon_2d=poly,
        )


@dataclass
class Scene3DDocument:
    """Lightweight JSON-serializable 3D low-poly scene layout."""

    objects: list[Scene3DObject] = field(default_factory=list)
    grid_size: float = 1.0
    snap_enabled: bool = True
    camera_yaw: float = 40.0
    camera_pitch: float = 30.0
    camera_dist: float = 18.0
    camera_target: tuple[float, float, float] = (0.0, 0.5, 0.0)

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": 1,
            "grid_size": self.grid_size,
            "snap_enabled": self.snap_enabled,
            "camera": {
                "yaw": round(self.camera_yaw, 2),
                "pitch": round(self.camera_pitch, 2),
                "dist": round(self.camera_dist, 3),
                "target": [round(v, 3) for v in self.camera_target],
            },
            "objects": [o.to_dict() for o in self.objects],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Scene3DDocument:
        cam = data.get("camera") or {}
        tgt = cam.get("target") or [0.0, 0.5, 0.0]
        return cls(
            objects=[Scene3DObject.from_dict(d) for d in (data.get("objects") or []) if isinstance(d, dict)],
            grid_size=max(0.25, float(data.get("grid_size", 1.0))),
            snap_enabled=bool(data.get("snap_enabled", True)),
            camera_yaw=float(cam.get("yaw", 40.0)),
            camera_pitch=float(cam.get("pitch", 30.0)),
            camera_dist=max(2.0, float(cam.get("dist", 18.0))),
            camera_target=(float(tgt[0]), float(tgt[1]), float(tgt[2])) if len(tgt) >= 3 else (0.0, 0.5, 0.0),
        )


def create_template_object(template_id: str, x: float = 0.0, z: float = 0.0) -> Scene3DObject:
    """Create a ready-to-use low-poly 3D object from a built-in template."""
    presets: dict[str, dict[str, Any]] = {
        "house": dict(name="🏠 House Body", kind="box", width=2.4, height=2.0, depth=2.4, color="#F1F5F9"),
        "roof": dict(name="🔺 Gable Roof", kind="roof", width=2.7, height=1.4, depth=2.7, y=2.0, color="#EF4444"),
        "mountain": dict(name="⛰️ Mountain", kind="mountain", width=4.6, height=4.2, depth=4.6, color="#22C55E"),
        "road": dict(name="🛣️ Road Strip", kind="road", width=2.4, height=0.14, depth=10.0, color="#475569"),
        "building": dict(name="🏢 Tower", kind="box", width=2.4, height=5.2, depth=2.4, color="#94A3B8"),
        "tree": dict(name="🌲 Pine Tree", kind="tree", width=1.4, height=2.8, depth=1.4, color="#16A34A"),
        "water": dict(name="🌊 River / Pond", kind="road", width=3.5, height=0.10, depth=8.0, color="#38BDF8"),
    }
    spec = dict(presets.get(template_id, presets["house"]))
    spec["x"] = float(x)
    spec["z"] = float(z)
    return Scene3DObject(**spec)


def create_demo_village_scene() -> Scene3DDocument:
    """Create a starter low-poly village layout (road + houses + roofs + mountains + trees)."""
    doc = Scene3DDocument()
    doc.objects = [
        create_template_object("road", x=0.0, z=0.0),
        create_template_object("house", x=-3.0, z=-1.0),
        create_template_object("roof", x=-3.0, z=-1.0),
        Scene3DObject(name="🏠 House 2", kind="box", x=3.0, y=0.0, z=1.0, width=2.6, height=2.2, depth=2.4, color="#FEF3C7"),
        Scene3DObject(name="🔺 Roof 2", kind="roof", x=3.0, y=2.2, z=1.0, width=2.9, height=1.3, depth=2.7, color="#F97316"),
        create_template_object("mountain", x=-5.0, z=-6.0),
        Scene3DObject(name="⛰️ Peak 2", kind="mountain", x=4.0, y=0.0, z=-6.0, width=5.4, height=5.0, depth=5.0, color="#15803D"),
        create_template_object("tree", x=-3.0, z=2.5),
        create_template_object("tree", x=3.0, z=-2.5),
    ]
    return doc


def snap_value(val: float, grid_size: float, enabled: bool) -> float:
    if not enabled or grid_size <= 1e-6:
        return val
    return round(val / grid_size) * grid_size


def extrude_object_to_mesh(obj: Scene3DObject) -> tuple[list[tuple[float, float, float]], list[tuple[list[int], str]]]:
    """Generate world-space low-poly vertices and (face_indices, hex_color) list for *obj*."""
    w = max(0.1, obj.width * obj.scale)
    h = max(0.05, obj.height * obj.scale)
    d = max(0.1, obj.depth * obj.scale)
    hw, hd = w * 0.5, d * 0.5
    local_verts: list[tuple[float, float, float]] = []
    faces: list[tuple[list[int], str]] = []

    if obj.kind == "roof":
        # Gable triangular prism roof
        local_verts = [
            (-hw, 0.0, -hd), (hw, 0.0, -hd), (hw, 0.0, hd), (-hw, 0.0, hd),
            (0.0, h, -hd), (0.0, h, hd),
        ]
        faces = [
            ([0, 3, 2, 1], obj.color),
            ([0, 1, 4], obj.color),
            ([2, 3, 5], obj.color),
            ([1, 2, 5, 4], obj.color),
            ([3, 0, 4, 5], obj.color),
        ]
    elif obj.kind == "mountain":
        # 5-sided low-poly mountain peak with snow-cap hint on upper peak
        n_sides = 6
        local_verts = []
        for i in range(n_sides):
            ang = (2.0 * math.pi * i) / n_sides
            jitter = 1.0 if i % 2 == 0 else 0.82
            local_verts.append((math.cos(ang) * hw * jitter, 0.0, math.sin(ang) * hd * jitter))
        local_verts.append((0.0, h, 0.0))  # apex
        apex = n_sides
        for i in range(n_sides):
            nxt = (i + 1) % n_sides
            faces.append(([i, nxt, apex], obj.color))
        faces.append((list(range(n_sides - 1, -1, -1)), obj.color))
    elif obj.kind == "tree":
        # Trunk box + pyramid foliage
        tw, th = hw * 0.28, h * 0.36
        local_verts = [
            (-tw, 0.0, -tw), (tw, 0.0, -tw), (tw, 0.0, tw), (-tw, 0.0, tw),
            (-tw, th, -tw), (tw, th, -tw), (tw, th, tw), (-tw, th, tw),
            (-hw, th, -hd), (hw, th, -hd), (hw, th, hd), (-hw, th, hd),
            (0.0, h, 0.0),
        ]
        trunk_col = "#78350F"
        faces = [
            ([0, 1, 5, 4], trunk_col), ([1, 2, 6, 5], trunk_col),
            ([2, 3, 7, 6], trunk_col), ([3, 0, 4, 7], trunk_col),
            ([8, 9, 12], obj.color), ([9, 10, 12], obj.color),
            ([10, 11, 12], obj.color), ([11, 8, 12], obj.color),
            ([8, 11, 10, 9], obj.color),
        ]
    elif obj.kind == "custom" and len(obj.polygon_2d) >= 3:
        # Extrude arbitrary 2D vector polygon along Y from 0 to h
        n = len(obj.polygon_2d)
        # Ensure counter-clockwise winding in XZ so outward normals are consistent
        area2 = sum(
            obj.polygon_2d[i][0] * obj.polygon_2d[(i + 1) % n][1]
            - obj.polygon_2d[(i + 1) % n][0] * obj.polygon_2d[i][1]
            for i in range(n)
        )
        poly = list(reversed(obj.polygon_2d)) if area2 < 0 else list(obj.polygon_2d)
        for px, pz in poly:
            local_verts.append((px * hw, 0.0, pz * hd))
        for px, pz in poly:
            local_verts.append((px * hw, h, pz * hd))
        # Bottom & top caps
        faces.append((list(range(n - 1, -1, -1)), obj.color))
        faces.append((list(range(n, 2 * n)), obj.color))
        # Side walls
        for i in range(n):
            nxt = (i + 1) % n
            faces.append(([i, nxt, n + nxt, n + i], obj.color))
    else:
        # Box / Road / Building extrusion
        local_verts = [
            (-hw, 0.0, -hd), (hw, 0.0, -hd), (hw, 0.0, hd), (-hw, 0.0, hd),
            (-hw, h, -hd), (hw, h, -hd), (hw, h, hd), (-hw, h, hd),
        ]
        faces = [
            ([0, 3, 2, 1], obj.color),  # bottom
            ([4, 5, 6, 7], obj.color),  # top
            ([0, 1, 5, 4], obj.color),  # front
            ([2, 3, 7, 6], obj.color),  # back
            ([1, 2, 6, 5], obj.color),  # right
            ([3, 0, 4, 7], obj.color),  # left
        ]

    # Transform to world space (Rotate Y + Translate X, Y, Z)
    rad = math.radians(obj.rotation_y)
    ca, sa = math.cos(rad), math.sin(rad)
    world_verts = [
        (vx * ca - vz * sa + obj.x, vy + obj.y, vx * sa + vz * ca + obj.z)
        for (vx, vy, vz) in local_verts
    ]
    return world_verts, faces


def camera_basis(yaw_deg: float, pitch_deg: float, dist: float, target: tuple[float, float, float]):
    """Return (cam_pos, right, up, forward) orthonormal camera basis vectors."""
    yaw = math.radians(yaw_deg)
    pitch = math.radians(max(-85.0, min(85.0, pitch_deg)))
    cp, sp = math.cos(pitch), math.sin(pitch)
    cy, sy = math.cos(yaw), math.sin(yaw)

    cam_x = target[0] + dist * cp * sy
    cam_y = target[1] + dist * sp
    cam_z = target[2] + dist * cp * cy
    cam_pos = (cam_x, cam_y, cam_z)

    # Forward vector from camera toward target
    fx, fy, fz = target[0] - cam_x, target[1] - cam_y, target[2] - cam_z
    flen = max(1e-6, math.sqrt(fx * fx + fy * fy + fz * fz))
    fwd = (fx / flen, fy / flen, fz / flen)

    # Right = normalize(fwd x world_up(0, 1, 0))
    rx, ry, rz = -fwd[2], 0.0, fwd[0]
    rlen = max(1e-6, math.sqrt(rx * rx + rz * rz))
    if rlen < 1e-5:
        right = (1.0, 0.0, 0.0)
    else:
        right = (rx / rlen, 0.0, rz / rlen)

    # Up = right x fwd
    ux = right[1] * fwd[2] - right[2] * fwd[1]
    uy = right[2] * fwd[0] - right[0] * fwd[2]
    uz = right[0] * fwd[1] - right[1] * fwd[0]
    up = (ux, uy, uz)
    return cam_pos, right, up, fwd


def project_point_3d(
    pt: tuple[float, float, float],
    cam_pos: tuple[float, float, float],
    right: tuple[float, float, float],
    up: tuple[float, float, float],
    fwd: tuple[float, float, float],
    vp_w: float,
    vp_h: float,
    fov_scale: float = 1.15,
) -> tuple[float, float, float] | None:
    """Project a 3D world point to 2D screen (sx, sy, depth_z). Returns None if behind camera."""
    dx, dy, dz = pt[0] - cam_pos[0], pt[1] - cam_pos[1], pt[2] - cam_pos[2]
    cz = dx * fwd[0] + dy * fwd[1] + dz * fwd[2]
    if cz <= 0.15:
        return None
    cx = dx * right[0] + dy * right[1] + dz * right[2]
    cy = dx * up[0] + dy * up[1] + dz * up[2]
    focal = min(vp_w, vp_h) * fov_scale
    sx = vp_w * 0.5 + (cx / cz) * focal
    sy = vp_h * 0.5 - (cy / cz) * focal
    return sx, sy, cz


def raycast_ground_plane(
    sx: float,
    sy: float,
    vp_w: float,
    vp_h: float,
    yaw_deg: float,
    pitch_deg: float,
    dist: float,
    target: tuple[float, float, float],
    plane_y: float = 0.0,
    fov_scale: float = 1.15,
) -> tuple[float, float] | None:
    """Intersect a screen pixel ray with horizontal plane Y = plane_y -> (world_x, world_z)."""
    cam_pos, right, up, fwd = camera_basis(yaw_deg, pitch_deg, dist, target)
    focal = max(1.0, min(vp_w, vp_h) * fov_scale)
    nx = (sx - vp_w * 0.5) / focal
    ny = (vp_h * 0.5 - sy) / focal
    rdx = fwd[0] + nx * right[0] + ny * up[0]
    rdy = fwd[1] + nx * right[1] + ny * up[1]
    rdz = fwd[2] + nx * right[2] + ny * up[2]
    if abs(rdy) < 1e-5:
        return None
    t = (plane_y - cam_pos[1]) / rdy
    if t <= 0.0:
        return None
    return cam_pos[0] + rdx * t, cam_pos[2] + rdz * t


def normalize_2d_polygon(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Center and normalize a 2D polygon into [-1, 1] range for 3D extrusion."""
    if len(pts) < 3:
        return []
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    cx = (min(xs) + max(xs)) * 0.5
    cy = (min(ys) + max(ys)) * 0.5
    span = max(1e-4, max(max(xs) - min(xs), max(ys) - min(ys)) * 0.5)
    return [((x - cx) / span, (y - cy) / span) for x, y in pts]


def parse_svg_polygon(svg_path: str | Path) -> list[tuple[float, float]]:
    """Parse the first usable 2D polygon / rect / path from an .svg file into normalized [-1, 1] points."""
    tree = ET.parse(str(svg_path))
    root = tree.getroot()
    pts: list[tuple[float, float]] = []
    for elem in root.iter():
        tag = elem.tag.split("}")[-1].lower()
        if tag in ("polygon", "polyline"):
            nums = [float(v) for v in re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", elem.attrib.get("points", ""))]
            if len(nums) >= 6:
                pts = [(nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]
                break
        elif tag == "rect":
            x = float(elem.attrib.get("x", 0.0))
            y = float(elem.attrib.get("y", 0.0))
            w = float(elem.attrib.get("width", 100.0))
            h = float(elem.attrib.get("height", 100.0))
            pts = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
            break
        elif tag == "path":
            d = elem.attrib.get("d", "")
            tokens = re.findall(r"[MmLlHhVvZz]|[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", d)
            cx, cy = 0.0, 0.0
            cmd = ""
            i = 0
            cur_pts: list[tuple[float, float]] = []
            while i < len(tokens):
                tk = tokens[i]
                if tk.isalpha():
                    cmd = tk
                    i += 1
                    continue
                if cmd in ("M", "L") and i + 1 < len(tokens):
                    cx, cy = float(tokens[i]), float(tokens[i + 1])
                    cur_pts.append((cx, cy))
                    i += 2
                elif cmd in ("m", "l") and i + 1 < len(tokens):
                    cx += float(tokens[i])
                    cy += float(tokens[i + 1])
                    cur_pts.append((cx, cy))
                    i += 2
                elif cmd == "H":
                    cx = float(tokens[i])
                    cur_pts.append((cx, cy))
                    i += 1
                elif cmd == "h":
                    cx += float(tokens[i])
                    cur_pts.append((cx, cy))
                    i += 1
                elif cmd == "V":
                    cy = float(tokens[i])
                    cur_pts.append((cx, cy))
                    i += 1
                elif cmd == "v":
                    cy += float(tokens[i])
                    cur_pts.append((cx, cy))
                    i += 1
                else:
                    i += 1
            if len(cur_pts) >= 3:
                pts = cur_pts
                break
    return normalize_2d_polygon(pts)


def save_scene3d_json(scene: Scene3DDocument, path: str | Path) -> None:
    Path(path).write_text(json.dumps(scene.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")


def load_scene3d_json(path: str | Path) -> Scene3DDocument:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return Scene3DDocument.from_dict(raw)


def create_primitive_mesh3d_data(
    kind: str,
    scale_px: float = 55.0,
    color: str | None = None,
) -> tuple[str, list[tuple[float, float, float]], list[list[int]], list[str], str]:
    """Generate centered stage-ready (name, vertices, faces, face_colors, base_color) for a Mesh3DLayer."""
    k = str(kind or "cube").lower()
    s = max(10.0, float(scale_px))

    def _from_scene_objs(label: str, objs: list[Scene3DObject], default_col: str):
        all_v: list[tuple[float, float, float]] = []
        all_f: list[list[int]] = []
        all_c: list[str] = []
        for o in objs:
            ov, of = extrude_object_to_mesh(o)
            base_idx = len(all_v)
            all_v.extend(ov)
            for f_idxs, f_hex in of:
                if len(f_idxs) == 3:
                    all_f.append([base_idx + int(f_idxs[0]), base_idx + int(f_idxs[1]), base_idx + int(f_idxs[2])])
                    all_c.append(f_hex)
                elif len(f_idxs) >= 4:
                    for i in range(1, len(f_idxs) - 1):
                        all_f.append([base_idx + int(f_idxs[0]), base_idx + int(f_idxs[i]), base_idx + int(f_idxs[i + 1])])
                        all_c.append(f_hex)
        if not all_v:
            return label, [], [], [], default_col
        cy = (min(v[1] for v in all_v) + max(v[1] for v in all_v)) * 0.5
        cx = (min(v[0] for v in all_v) + max(v[0] for v in all_v)) * 0.5
        cz = (min(v[2] for v in all_v) + max(v[2] for v in all_v)) * 0.5
        stage_v = [((vx - cx) * s, -(vy - cy) * s, (vz - cz) * s) for (vx, vy, vz) in all_v]
        return label, stage_v, all_f, all_c, default_col

    def _append_box(all_v, all_f, all_c, cx_b: float, cy_b: float, cz_b: float, w_b: float, h_b: float, d_b: float, col_b: str) -> None:
        o_b = Scene3DObject(kind="box", x=cx_b, y=cy_b, z=cz_b, width=w_b, height=h_b, depth=d_b, color=col_b)
        ov, of = extrude_object_to_mesh(o_b)
        bidx = len(all_v)
        all_v.extend(ov)
        for f_idxs, f_hex in of:
            for ti in range(1, len(f_idxs) - 1):
                all_f.append([bidx + f_idxs[0], bidx + f_idxs[ti], bidx + f_idxs[ti + 1]])
                all_c.append(f_hex)

    def _append_sphere(all_v, all_f, all_c, cx_s: float, cy_s: float, cz_s: float, rad_x: float, rad_y: float, rad_z: float, col_s: str, rings: int = 8, segs: int = 12) -> None:
        bidx = len(all_v)
        for ir in range(rings + 1):
            phi = math.pi * ir / rings
            for iseg in range(segs):
                theta = 2.0 * math.pi * iseg / segs
                all_v.append((
                    cx_s + rad_x * math.sin(phi) * math.cos(theta),
                    cy_s - rad_y * math.cos(phi),
                    cz_s + rad_z * math.sin(phi) * math.sin(theta),
                ))
        for ir in range(rings):
            for iseg in range(segs):
                nseg = (iseg + 1) % segs
                a = bidx + ir * segs + iseg
                b = bidx + ir * segs + nseg
                c = bidx + (ir + 1) * segs + iseg
                d = bidx + (ir + 1) * segs + nseg
                if ir > 0:
                    all_f.append([a, b, d]); all_c.append(col_s)
                if ir < rings - 1:
                    all_f.append([a, d, c]); all_c.append(col_s)

    def _append_cone(all_v, all_f, all_c, cx_c: float, cy_base: float, cz_c: float, rad_c: float, h_c: float, col_c: str, segs: int = 12) -> None:
        bidx = len(all_v)
        all_v.append((cx_c, cy_base, cz_c))
        all_v.append((cx_c, cy_base + h_c, cz_c))
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            all_v.append((cx_c + math.cos(a) * rad_c, cy_base, cz_c + math.sin(a) * rad_c))
        for i in range(segs):
            p0 = bidx + 2 + i
            p1 = bidx + 2 + ((i + 1) % segs)
            all_f.append([bidx, p0, p1]); all_c.append(col_c)
            all_f.append([bidx + 1, p1, p0]); all_c.append(col_c)

    def _finalize_mesh(label: str, all_v, all_f, all_c, default_col: str):
        if not all_v:
            return label, [], [], [], default_col
        cy = (min(v[1] for v in all_v) + max(v[1] for v in all_v)) * 0.5
        cx = (min(v[0] for v in all_v) + max(v[0] for v in all_v)) * 0.5
        cz = (min(v[2] for v in all_v) + max(v[2] for v in all_v)) * 0.5
        stage_v = [((vx - cx) * s, -(vy - cy) * s, (vz - cz) * s) for (vx, vy, vz) in all_v]
        return label, stage_v, all_f, all_c, default_col

    if k == "house":
        wall_col = color or "#FEF3C7"
        objs = [
            Scene3DObject(kind="box", x=0.0, y=-0.22, z=0.0, width=2.8, height=0.22, depth=2.6, color="#64748B"),  # foundation
            Scene3DObject(kind="box", x=0.0, y=0.0, z=0.0, width=2.4, height=1.9, depth=2.2, color=wall_col),      # main walls
            Scene3DObject(kind="roof", x=0.0, y=1.9, z=0.0, width=2.8, height=1.3, depth=2.5, color="#EA580C"),     # gable roof
            Scene3DObject(kind="box", x=0.65, y=2.1, z=-0.45, width=0.38, height=0.95, depth=0.38, color="#9A3412"), # chimney
            Scene3DObject(kind="box", x=0.0, y=0.0, z=1.12, width=0.56, height=1.05, depth=0.08, color="#78350F"),  # front door
            Scene3DObject(kind="box", x=-0.72, y=0.72, z=1.12, width=0.45, height=0.45, depth=0.08, color="#7DD3FC"), # window L
            Scene3DObject(kind="box", x=0.72, y=0.72, z=1.12, width=0.45, height=0.45, depth=0.08, color="#7DD3FC"),  # window R
        ]
        return _from_scene_objs("3D House", objs, wall_col)
    if k == "khmer_house":
        wall_col = color or "#B45309"
        objs = [
            Scene3DObject(kind="box", x=-0.95, y=0.0, z=-0.85, width=0.2, height=1.0, depth=0.2, color="#78350F"),
            Scene3DObject(kind="box", x=0.95, y=0.0, z=-0.85, width=0.2, height=1.0, depth=0.2, color="#78350F"),
            Scene3DObject(kind="box", x=-0.95, y=0.0, z=0.85, width=0.2, height=1.0, depth=0.2, color="#78350F"),
            Scene3DObject(kind="box", x=0.95, y=0.0, z=0.85, width=0.2, height=1.0, depth=0.2, color="#78350F"),
            Scene3DObject(kind="box", x=0.0, y=0.95, z=0.0, width=2.4, height=0.18, depth=2.1, color="#92400E"),
            Scene3DObject(kind="box", x=0.0, y=1.13, z=0.0, width=2.1, height=1.4, depth=1.8, color=wall_col),
            Scene3DObject(kind="roof", x=0.0, y=2.53, z=0.0, width=2.6, height=1.25, depth=2.2, color="#D97706"),
            Scene3DObject(kind="box", x=0.0, y=1.13, z=0.92, width=0.52, height=0.95, depth=0.08, color="#451A03"),
            Scene3DObject(kind="box", x=0.0, y=0.45, z=1.25, width=0.65, height=0.55, depth=0.65, color="#92400E"),
        ]
        return _from_scene_objs("3D Khmer House", objs, wall_col)
    if k == "character":
        av, af, ac = [], [], []
        skin = color or "#FDE68A"
        _append_sphere(av, af, ac, 0.0, 2.35, 0.0, 0.52, 0.56, 0.52, skin, rings=10, segs=14)         # head
        _append_sphere(av, af, ac, -0.18, 2.38, 0.44, 0.08, 0.09, 0.07, "#1E293B", rings=6, segs=8)   # left eye
        _append_sphere(av, af, ac, 0.18, 2.38, 0.44, 0.08, 0.09, 0.07, "#1E293B", rings=6, segs=8)    # right eye
        _append_sphere(av, af, ac, 0.0, 2.55, -0.04, 0.54, 0.42, 0.54, "#334155", rings=8, segs=12)    # hair cap
        _append_box(av, af, ac, 0.0, 0.92, 0.0, 0.92, 0.95, 0.52, "#38BDF8")                           # torso
        _append_box(av, af, ac, -0.64, 0.95, 0.0, 0.28, 0.88, 0.28, skin)                              # arm L
        _append_box(av, af, ac, 0.64, 0.95, 0.0, 0.28, 0.88, 0.28, skin)                               # arm R
        _append_box(av, af, ac, -0.24, 0.0, 0.0, 0.34, 0.92, 0.36, "#1E3A8A")                          # leg L
        _append_box(av, af, ac, 0.24, 0.0, 0.0, 0.34, 0.92, 0.36, "#1E3A8A")                           # leg R
        return _finalize_mesh("3D Character", av, af, ac, skin)
    if k == "robot":
        av, af, ac = [], [], []
        body_c = color or "#64748B"
        _append_box(av, af, ac, 0.0, 1.92, 0.0, 0.88, 0.72, 0.78, body_c)      # head
        _append_box(av, af, ac, 0.0, 2.15, 0.41, 0.64, 0.24, 0.08, "#22D3EE")  # visor
        _append_box(av, af, ac, 0.0, 2.64, 0.0, 0.08, 0.32, 0.08, "#F59E0B")   # antenna
        _append_box(av, af, ac, 0.0, 0.85, 0.0, 1.15, 1.05, 0.68, "#475569")   # torso
        _append_box(av, af, ac, 0.0, 1.25, 0.36, 0.36, 0.36, 0.08, "#38BDF8")  # core
        _append_box(av, af, ac, -0.78, 0.88, 0.0, 0.32, 0.96, 0.32, body_c)    # arm L
        _append_box(av, af, ac, 0.78, 0.88, 0.0, 0.32, 0.96, 0.32, body_c)     # arm R
        _append_box(av, af, ac, -0.32, 0.0, 0.0, 0.38, 0.85, 0.42, "#334155")  # leg L
        _append_box(av, af, ac, 0.32, 0.0, 0.0, 0.38, 0.85, 0.42, "#334155")   # leg R
        return _finalize_mesh("3D Robot", av, af, ac, body_c)
    if k == "roof":
        o = create_template_object("roof", 0.0, 0.0)
        if color:
            o.color = color
        return _from_scene_objs("3D Roof", [o], o.color)
    if k == "mountain":
        o = create_template_object("mountain", 0.0, 0.0)
        if color:
            o.color = color
        return _from_scene_objs("3D Mountain", [o], o.color)
    if k == "tree":
        av, af, ac = [], [], []
        leaf_c = color or "#16A34A"
        _append_box(av, af, ac, 0.0, 0.0, 0.0, 0.34, 1.05, 0.34, "#78350F")
        _append_cone(av, af, ac, 0.0, 0.85, 0.0, 1.10, 1.25, "#15803D", segs=12)
        _append_cone(av, af, ac, 0.0, 1.55, 0.0, 0.86, 1.10, leaf_c, segs=12)
        _append_cone(av, af, ac, 0.0, 2.20, 0.0, 0.58, 0.95, "#22C55E", segs=12)
        return _finalize_mesh("3D Pine Tree", av, af, ac, leaf_c)
    if k == "oak_tree":
        av, af, ac = [], [], []
        leaf_c = color or "#22C55E"
        _append_box(av, af, ac, 0.0, 0.0, 0.0, 0.42, 1.35, 0.42, "#78350F")
        _append_sphere(av, af, ac, 0.0, 1.95, 0.0, 1.05, 0.88, 1.05, leaf_c, rings=8, segs=12)
        _append_sphere(av, af, ac, -0.62, 1.72, 0.35, 0.72, 0.65, 0.72, "#16A34A", rings=7, segs=10)
        _append_sphere(av, af, ac, 0.65, 1.78, -0.25, 0.75, 0.68, 0.75, "#15803D", rings=7, segs=10)
        return _finalize_mesh("3D Oak Tree", av, af, ac, leaf_c)
    if k == "palm":
        av, af, ac = [], [], []
        leaf_c = color or "#16A34A"
        for seg_i in range(5):
            _append_box(av, af, ac, seg_i * 0.08, seg_i * 0.52, 0.0, 0.28 - seg_i * 0.02, 0.56, 0.28 - seg_i * 0.02, "#92400E")
        top_x, top_y = 0.36, 2.65
        for fi in range(6):
            ang = fi * math.tau / 6.0
            fx = top_x + math.cos(ang) * 0.85
            fz = math.sin(ang) * 0.85
            _append_box(av, af, ac, fx, top_y - 0.12, fz, 0.95, 0.12, 0.36, leaf_c if fi % 2 == 0 else "#22C55E")
        _append_sphere(av, af, ac, top_x - 0.15, top_y - 0.18, 0.15, 0.16, 0.16, 0.16, "#78350F", rings=6, segs=8)
        _append_sphere(av, af, ac, top_x + 0.18, top_y - 0.18, -0.10, 0.16, 0.16, 0.16, "#78350F", rings=6, segs=8)
        return _finalize_mesh("3D Palm Tree", av, af, ac, leaf_c)
    if k == "car":
        car_c = color or "#EF4444"
        objs = [
            Scene3DObject(kind="box", x=0.0, y=0.25, z=0.0, width=2.8, height=0.62, depth=1.45, color=car_c),
            Scene3DObject(kind="box", x=-0.1, y=0.87, z=0.0, width=1.55, height=0.55, depth=1.22, color="#DC2626"),
            Scene3DObject(kind="box", x=0.70, y=0.90, z=0.0, width=0.14, height=0.42, depth=1.12, color="#7DD3FC"),
            Scene3DObject(kind="box", x=-0.85, y=0.0, z=0.72, width=0.52, height=0.52, depth=0.22, color="#1E293B"),
            Scene3DObject(kind="box", x=0.85, y=0.0, z=0.72, width=0.52, height=0.52, depth=0.22, color="#1E293B"),
            Scene3DObject(kind="box", x=-0.85, y=0.0, z=-0.72, width=0.52, height=0.52, depth=0.22, color="#1E293B"),
            Scene3DObject(kind="box", x=0.85, y=0.0, z=-0.72, width=0.52, height=0.52, depth=0.22, color="#1E293B"),
        ]
        return _from_scene_objs("3D Car", objs, car_c)
    if k in ("building", "tower"):
        b_col = color or "#94A3B8"
        objs = [
            Scene3DObject(kind="box", x=0.0, y=0.0, z=0.0, width=2.2, height=5.0, depth=2.2, color=b_col),
            Scene3DObject(kind="box", x=0.0, y=5.0, z=0.0, width=1.5, height=0.65, depth=1.5, color="#475569"),
            Scene3DObject(kind="box", x=0.0, y=1.1, z=1.12, width=1.6, height=0.45, depth=0.08, color="#7DD3FC"),
            Scene3DObject(kind="box", x=0.0, y=2.2, z=1.12, width=1.6, height=0.45, depth=0.08, color="#7DD3FC"),
            Scene3DObject(kind="box", x=0.0, y=3.3, z=1.12, width=1.6, height=0.45, depth=0.08, color="#7DD3FC"),
            Scene3DObject(kind="box", x=0.0, y=4.2, z=1.12, width=1.6, height=0.45, depth=0.08, color="#7DD3FC"),
        ]
        return _from_scene_objs("3D Tower", objs, b_col)
    if k == "cylinder":
        n = 16
        r = s * 0.9
        hh = s * 1.1
        verts: list[tuple[float, float, float]] = [(0.0, -hh, 0.0), (0.0, hh, 0.0)]
        for i in range(n):
            a = 2.0 * math.pi * i / n
            verts.append((math.cos(a) * r, -hh, math.sin(a) * r))
            verts.append((math.cos(a) * r, hh, math.sin(a) * r))
        faces: list[list[int]] = []
        for i in range(n):
            t0 = 2 + 2 * i
            b0 = t0 + 1
            t1 = 2 + 2 * ((i + 1) % n)
            b1 = t1 + 1
            faces.append([0, t1, t0])
            faces.append([1, b0, b1])
            faces.append([t0, t1, b1])
            faces.append([t0, b1, b0])
        col = color or "#60A5FA"
        return "3D Cylinder", verts, faces, [col] * len(faces), col
    if k == "cone":
        n = 16
        r = s * 0.95
        hh = s * 1.2
        verts = [(0.0, -hh, 0.0), (0.0, hh, 0.0)]
        for i in range(n):
            a = 2.0 * math.pi * i / n
            verts.append((math.cos(a) * r, hh, math.sin(a) * r))
        faces = []
        for i in range(n):
            b0 = 2 + i
            b1 = 2 + ((i + 1) % n)
            faces.append([0, b1, b0])
            faces.append([1, b0, b1])
        col = color or "#F59E0B"
        return "3D Cone", verts, faces, [col] * len(faces), col
    if k == "sphere":
        rings, segs = 10, 16
        r = s * 1.05
        verts = []
        for ir in range(rings + 1):
            phi = math.pi * ir / rings
            for iseg in range(segs):
                theta = 2.0 * math.pi * iseg / segs
                verts.append((
                    r * math.sin(phi) * math.cos(theta),
                    -r * math.cos(phi),
                    r * math.sin(phi) * math.sin(theta),
                ))
        faces = []
        for ir in range(rings):
            for iseg in range(segs):
                nseg = (iseg + 1) % segs
                a = ir * segs + iseg
                b = ir * segs + nseg
                c = (ir + 1) * segs + iseg
                d = (ir + 1) * segs + nseg
                if ir > 0:
                    faces.append([a, b, d])
                if ir < rings - 1:
                    faces.append([a, d, c])
        col = color or "#38BDF8"
        return "3D Sphere", verts, faces, [col] * len(faces), col

    # Default "cube"
    col = color or "#90CAF9"
    o = Scene3DObject(name="3D Cube", kind="box", width=2.0, height=2.0, depth=2.0, color=col)
    return _from_scene_objs("3D Cube", [o], col)


def extrude_polygon_to_mesh3d_data(
    pts_2d: list[tuple[float, float]],
    depth_px: float = 80.0,
    color: str = "#38BDF8",
) -> tuple[list[tuple[float, float, float]], list[list[int]], list[str]]:
    """Extrude a 2D closed polygon (pixel coords) into centered Mesh3DLayer vertices, faces, colors."""
    if len(pts_2d) < 3:
        return [], [], []
    xs = [p[0] for p in pts_2d]
    ys = [p[1] for p in pts_2d]
    cx = (min(xs) + max(xs)) * 0.5
    cy = (min(ys) + max(ys)) * 0.5
    hz = max(4.0, float(depth_px) * 0.5)
    n = len(pts_2d)
    verts: list[tuple[float, float, float]] = [(px - cx, py - cy, hz) for px, py in pts_2d]
    verts.extend((px - cx, py - cy, -hz) for px, py in pts_2d)
    faces: list[list[int]] = []
    # Front cap & Back cap fan triangulation around polygon centroid (front = +Z, back = -Z)
    for i in range(1, n - 1):
        faces.append([0, i, i + 1])
        faces.append([n, n + i + 1, n + i])
    # Side walls
    for i in range(n):
        j = (i + 1) % n
        faces.append([i, j, n + j])
        faces.append([i, n + j, n + i])
    return verts, faces, [color] * len(faces)
