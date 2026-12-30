from __future__ import annotations

import numpy as np

from src.core.interpolation.evaluator import evaluate_track
from src.core.math.vec2 import Vec2
from src.core.model.layers import ImageLayer, Layer, VectorLayer
from src.core.model.shapes import VectorPath, VectorPoint, make_rectangle_path
from src.core.model.types import ShapeStyle
from src.core.rigging.solver import BoneWorldPose, deform_layer_local_point_with_bones, deform_point_with_bones


def compute_quad_homography(src: list[Vec2], dst: list[Vec2]) -> np.ndarray | None:
    """Compute a 3x3 true-perspective homography matrix mapping 4 src corners to 4 dst corners."""
    if len(src) != 4 or len(dst) != 4:
        return None
    A = []
    for s, d in zip(src, dst):
        sx, sy, dx, dy = s.x, s.y, d.x, d.y
        A.append([-sx, -sy, -1.0, 0.0, 0.0, 0.0, sx * dx, sy * dx, dx])
        A.append([0.0, 0.0, 0.0, -sx, -sy, -1.0, sx * dy, sy * dy, dy])
    try:
        _, _, vt = np.linalg.svd(np.asarray(A, dtype=np.float64))
        H = vt[-1].reshape(3, 3)
        if not np.all(np.isfinite(H)) or abs(float(np.linalg.det(H))) < 1e-10:
            return None
        if abs(H[2, 2]) > 1e-8:
            H = H / H[2, 2]
        return H if np.all(np.isfinite(H)) else None
    except np.linalg.LinAlgError:
        return None


def apply_homography(H: np.ndarray, pt: Vec2) -> Vec2:
    v = H @ np.array([pt.x, pt.y, 1.0], dtype=np.float64)
    w = v[2] if abs(v[2]) > 1e-8 else 1e-8
    return Vec2(float(v[0] / w), float(v[1] / w))


def eval_mesh_quad_points(
    mesh_layer: VectorLayer,
    frame: float,
    rest_poses: dict[str, BoneWorldPose] | None = None,
    curr_poses: dict[str, BoneWorldPose] | None = None,
    ancestors_below_bone: list[Layer] | tuple[Layer, ...] | None = None,
) -> tuple[list[Vec2], list[Vec2]]:
    """Return (rest_points, current_points) for the primary path of a Quad/Warp Mesh layer."""
    if not mesh_layer.paths:
        return [], []
    vp = mesh_layer.paths[0]
    rp_saved = getattr(vp, "rest_points", None)
    if rp_saved and len(rp_saved) == len(vp.points):
        rest_pts = [Vec2(p.x, p.y) for p in rp_saved]
    else:
        rest_pts = [p.pos for p in vp.points]
    curr_pts: list[Vec2] = []
    for idx, pt in enumerate(vp.points):
        px, py = pt.pos.x, pt.pos.y
        if mesh_layer.point_tracks:
            tx = mesh_layer.point_tracks.get(f"{vp.id}:{idx}:x")
            ty = mesh_layer.point_tracks.get(f"{vp.id}:{idx}:y")
            if tx is not None:
                px = float(evaluate_track(tx, frame))
            if ty is not None:
                py = float(evaluate_track(ty, frame))
        if rest_poses and curr_poses and pt.bone_weights:
            p = deform_layer_local_point_with_bones(
                Vec2(px, py),
                pt.bone_weights,
                mesh_layer,
                frame,
                rest_poses,
                curr_poses,
                ancestors_below_bone=ancestors_below_bone,
            )
            px, py = p.x, p.y
        curr_pts.append(Vec2(px, py))
    return rest_pts, curr_pts


def deform_point_by_mesh(
    pt: Vec2,
    rest_pts: list[Vec2],
    curr_pts: list[Vec2],
    homography: np.ndarray | None = None,
) -> Vec2:
    """Deform a 2D point by true-perspective Quad Homography or IDW multi-point Smart Warp."""
    if homography is not None:
        return apply_homography(homography, pt)
    if not rest_pts or len(rest_pts) != len(curr_pts):
        return pt
    w_sum = 0.0
    dx_sum = 0.0
    dy_sum = 0.0
    for r, c in zip(rest_pts, curr_pts):
        d_sq = (pt.x - r.x) ** 2 + (pt.y - r.y) ** 2
        if d_sq < 1e-6:
            return c
        w = 1.0 / (d_sq + 1.0)
        w_sum += w
        dx_sum += (c.x - r.x) * w
        dy_sum += (c.y - r.y) * w
    return Vec2(pt.x + dx_sum / w_sum, pt.y + dy_sum / w_sum)


def create_auto_quad_mesh_for_layer(target_layer: Layer) -> VectorLayer:
    """Automatically generate a 4-point Quad Mesh bounding the target VectorLayer or ImageLayer."""
    x0, y0, w, h = 0.0, 0.0, 200.0, 200.0
    if isinstance(target_layer, ImageLayer):
        w = target_layer.width if target_layer.width > 0 else 200.0
        h = target_layer.height if target_layer.height > 0 else 200.0
    elif isinstance(target_layer, VectorLayer) and target_layer.paths:
        xs = [pt.pos.x for vp in target_layer.paths for pt in vp.points]
        ys = [pt.pos.y for vp in target_layer.paths for pt in vp.points]
        if xs and ys:
            x0, y0 = min(xs) - 8.0, min(ys) - 8.0
            w = max(20.0, max(xs) - min(xs) + 16.0)
            h = max(20.0, max(ys) - min(ys) + 16.0)

    quad = make_rectangle_path(
        x0, y0, w, h,
        ShapeStyle(fill_enabled=False, stroke_color="#FFB74D", stroke_width=2.5),
        name="QuadMesh",
    )
    quad.rest_points = [Vec2(p.pos.x, p.pos.y) for p in quad.points]
    return VectorLayer(
        name=f"Quad Mesh ({target_layer.name})",
        mesh_enabled=True,
        paths=[quad],
    )


def parse_grid_mesh_dims(vpath_name: str) -> tuple[int, int] | None:
    """Parse 'GridMesh:CxR' into (cols, rows) if valid."""
    if not vpath_name.startswith("GridMesh:"):
        return None
    try:
        parts = vpath_name.split(":", 1)[1].lower().split("x")
        if len(parts) == 2:
            cols, rows = int(parts[0]), int(parts[1])
            if cols >= 1 and rows >= 1:
                return (cols, rows)
    except (ValueError, IndexError):
        pass
    return None


def _try_build_alpha_contour_mesh(
    image_path: str,
    target_w: float,
    target_h: float,
    cols: int,
    rows: int,
) -> tuple[list[VectorPoint], list[tuple[int, int, int]]] | None:
    """Trace a PNG's alpha silhouette and build a Moho-style Delaunay TriMesh."""
    from pathlib import Path

    p = Path(image_path)
    if not p.exists():
        return None
    try:
        import cv2
        from PIL import Image
        from scipy.spatial import Delaunay
    except ImportError:
        return None

    with Image.open(p) as im:
        rgba = im.convert("RGBA")
        alpha = np.asarray(rgba, dtype=np.uint8)[..., 3]

    orig_h, orig_w = alpha.shape[:2]
    if orig_h < 4 or orig_w < 4:
        return None
    if not (np.any(alpha <= 12) and np.any(alpha > 12)):
        return None

    # Work at <= 360px max side for fast, clean contour extraction
    max_dim = max(orig_w, orig_h)
    work_scale = min(1.0, 360.0 / float(max_dim))
    if work_scale < 1.0:
        mw = max(8, int(round(orig_w * work_scale)))
        mh = max(8, int(round(orig_h * work_scale)))
        alpha_work = cv2.resize(alpha, (mw, mh), interpolation=cv2.INTER_AREA)
    else:
        mw, mh = orig_w, orig_h
        alpha_work = alpha

    mask = (alpha_work > 12).astype(np.uint8) * 255
    pad_px = max(3, int(round(min(mw, mh) * 0.032)))
    ksize = pad_px * 2 + 1
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ksize, ksize))
    dilated = cv2.dilate(mask, kernel, iterations=1)

    contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    main_cnt = max(contours, key=cv2.contourArea)
    if cv2.contourArea(main_cnt) < 16.0:
        return None

    perim = cv2.arcLength(main_cnt, True)
    eps = max(1.5, 0.005 * perim)
    approx = cv2.approxPolyDP(main_cnt, eps, True).reshape(-1, 2)
    if len(approx) < 6:
        return None

    # Resample long edges so boundary points are evenly spaced for smooth bending
    pts_2d: list[tuple[float, float]] = []
    max_edge = max(12.0, min(mw, mh) * 0.14)
    n_b = len(approx)
    for i in range(n_b):
        x0, y0 = float(approx[i][0]), float(approx[i][1])
        x1, y1 = float(approx[(i + 1) % n_b][0]), float(approx[(i + 1) % n_b][1])
        pts_2d.append((x0, y0))
        d = float(np.hypot(x1 - x0, y1 - y0))
        if d > max_edge:
            steps = int(np.ceil(d / max_edge))
            for s in range(1, steps):
                t = s / float(steps)
                pts_2d.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))

    # Add interior grid vertices strictly inside the contour
    xs_b = [pt[0] for pt in pts_2d]
    ys_b = [pt[1] for pt in pts_2d]
    bx0, bx1 = min(xs_b), max(xs_b)
    by0, by1 = min(ys_b), max(ys_b)
    min_clear = max(4.0, min(bx1 - bx0, by1 - by0) * 0.06)
    cnt_f = approx.astype(np.float32)

    for r in range(1, rows + 1):
        gy = by0 + (by1 - by0) * r / float(rows + 1)
        for c in range(1, cols + 1):
            gx = bx0 + (bx1 - bx0) * c / float(cols + 1)
            if cv2.pointPolygonTest(cnt_f, (float(gx), float(gy)), True) >= min_clear:
                pts_2d.append((float(gx), float(gy)))

    arr_pts = np.asarray(pts_2d, dtype=np.float64)
    if len(arr_pts) < 3:
        return None
    tri = Delaunay(arr_pts)
    kept_tris: list[tuple[int, int, int]] = []
    for a, b, c in tri.simplices:
        cx = float((arr_pts[a, 0] + arr_pts[b, 0] + arr_pts[c, 0]) / 3.0)
        cy = float((arr_pts[a, 1] + arr_pts[b, 1] + arr_pts[c, 1]) / 3.0)
        if cv2.pointPolygonTest(cnt_f, (cx, cy), False) >= 0.0:
            kept_tris.append((int(a), int(b), int(c)))
    if not kept_tris:
        return None

    sx = target_w / float(mw)
    sy = target_h / float(mh)
    vpts = [VectorPoint(pos=Vec2(float(px * sx), float(py * sy))) for px, py in pts_2d]
    return vpts, kept_tris


def create_grid_mesh_for_layer(target_layer: Layer, cols: int = 5, rows: int = 5) -> VectorLayer:
    """Generate a Moho-style contour-fitted TriMesh for transparent PNGs or a triangulated grid."""
    cols = max(1, min(16, int(cols)))
    rows = max(1, min(16, int(rows)))
    x0, y0, w, h = 0.0, 0.0, 200.0, 200.0
    if isinstance(target_layer, ImageLayer):
        w = target_layer.width if target_layer.width > 0 else 200.0
        h = target_layer.height if target_layer.height > 0 else 200.0
        if target_layer.image_path:
            contour_res = _try_build_alpha_contour_mesh(target_layer.image_path, w, h, cols, rows)
            if contour_res is not None:
                c_pts, c_tris = contour_res
                mesh_path = VectorPath(
                    name="TriMesh:Contour",
                    points=c_pts,
                    closed=False,
                    triangles=c_tris,
                    rest_points=[Vec2(p.pos.x, p.pos.y) for p in c_pts],
                    style=ShapeStyle(fill_enabled=False, stroke_color="#2563EB", stroke_width=1.4),
                )
                return VectorLayer(
                    name=f"{target_layer.name} (Warp)",
                    mesh_enabled=True,
                    paths=[mesh_path],
                )
    elif isinstance(target_layer, VectorLayer) and target_layer.paths:
        xs = [pt.pos.x for vp in target_layer.paths for pt in vp.points]
        ys = [pt.pos.y for vp in target_layer.paths for pt in vp.points]
        if xs and ys:
            x0, y0 = min(xs) - 8.0, min(ys) - 8.0
            w = max(20.0, max(xs) - min(xs) + 16.0)
            h = max(20.0, max(ys) - min(ys) + 16.0)

    pts: list[VectorPoint] = []
    for r in range(rows + 1):
        py = y0 + (h * r) / rows
        for c in range(cols + 1):
            px = x0 + (w * c) / cols
            pts.append(VectorPoint(pos=Vec2(px, py)))

    tris: list[tuple[int, int, int]] = []
    for r in range(rows):
        for c in range(cols):
            i00 = r * (cols + 1) + c
            i10 = i00 + 1
            i01 = i00 + (cols + 1)
            i11 = i01 + 1
            tris.append((i00, i10, i11))
            tris.append((i00, i11, i01))

    grid_path = VectorPath(
        name=f"GridMesh:{cols}x{rows}",
        points=pts,
        closed=False,
        triangles=tris,
        rest_points=[Vec2(p.pos.x, p.pos.y) for p in pts],
        style=ShapeStyle(fill_enabled=False, stroke_color="#2563EB", stroke_width=1.4),
    )
    return VectorLayer(
        name=f"Grid Mesh ({target_layer.name})",
        mesh_enabled=True,
        paths=[grid_path],
    )
