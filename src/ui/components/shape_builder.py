"""Interactive Illustrator-style Shape Builder boolean engine (QPainterPath <-> VectorPath)."""
from __future__ import annotations

import copy
import uuid

from PySide6.QtGui import QPainterPath, QTransform

from src.core.math.vec2 import Vec2
from src.core.math.vector_ops import set_point_curvature, simplify_points_rdp
from src.core.model.layers import VectorLayer
from src.core.model.shapes import VectorPath, VectorPoint
from src.core.model.types import ShapeStyle


def vector_path_to_qpath(vp: VectorPath) -> QPainterPath:
    """Convert a VectorPath (local coords) to a Qt QPainterPath."""
    qp = QPainterPath()
    pts = vp.points
    if not pts:
        return qp
    qp.moveTo(pts[0].pos.x, pts[0].pos.y)
    n = len(pts)
    limit = n if vp.closed else n - 1
    for i in range(limit):
        p0 = pts[i]
        p1 = pts[(i + 1) % n]
        if p0.handle_out is not None or p1.handle_in is not None:
            c1 = p0.handle_out or p0.pos
            c2 = p1.handle_in or p1.pos
            qp.cubicTo(c1.x, c1.y, c2.x, c2.y, p1.pos.x, p1.pos.y)
        else:
            qp.lineTo(p1.pos.x, p1.pos.y)
    if vp.closed:
        qp.closeSubpath()
    return qp


def qpath_to_vector_paths(
    qp: QPainterPath,
    template_style: ShapeStyle,
    name: str = "Built Shape",
    simplify_tol: float = 1.2,
) -> list[VectorPath]:
    """Convert a QPainterPath result back into clean editable VectorPath(s)."""
    polys = qp.toSubpathPolygons(QTransform())
    out: list[VectorPath] = []
    for poly in polys:
        if len(poly) < 3:
            continue
        raw = [Vec2(pt.x(), pt.y()) for pt in poly]
        # Drop duplicate closing vertex if present
        if len(raw) > 2 and raw[0].distance_to(raw[-1]) < 0.75:
            raw.pop()
        if len(raw) < 3:
            continue
        vpts = [VectorPoint(pos=p) for p in raw]
        vpts = simplify_points_rdp(vpts, simplify_tol)
        if len(vpts) < 3:
            continue
        vp = VectorPath(
            id=uuid.uuid4().hex[:8],
            name=name,
            points=vpts,
            closed=True,
            style=copy.deepcopy(template_style),
        )
        # Keep gentle smooth curves where curvature isn't sharp corner
        for i in range(len(vp.points)):
            p_prev = vp.points[(i - 1) % len(vp.points)].pos
            p_curr = vp.points[i].pos
            p_next = vp.points[(i + 1) % len(vp.points)].pos
            v1 = p_curr - p_prev
            v2 = p_next - p_curr
            if v1.length() > 1e-4 and v2.length() > 1e-4:
                cos_a = (v1.x * v2.x + v1.y * v2.y) / (v1.length() * v2.length())
                if cos_a > 0.72:
                    set_point_curvature(vp, i, 0.45)
        out.append(vp)
    return out


def shape_builder_merge(state, layer: VectorLayer, path_indices: list[int]) -> bool:
    """Merge (Combine +) two or more touched VectorPaths inside *layer*."""
    uniq = sorted({int(i) for i in path_indices if 0 <= int(i) < len(layer.paths)})
    if len(uniq) < 2:
        return False
    qpaths = [vector_path_to_qpath(layer.paths[i]) for i in uniq]
    merged = QPainterPath(qpaths[0])
    for qp in qpaths[1:]:
        merged = merged.united(qp)
    if merged.isEmpty():
        return False
    built = qpath_to_vector_paths(merged, layer.paths[uniq[0]].style, name="Merged Shape")
    if not built:
        return False

    state.begin_undo_transaction("Shape Builder Combine (+)")
    insert_at = uniq[0]
    for i in reversed(uniq):
        layer.paths.pop(i)
    for k, np_path in enumerate(built):
        layer.paths.insert(insert_at + k, np_path)
    state.selected_path_idx = insert_at
    state.selected_path_indices = [insert_at]
    state.commit_undo_transaction()
    state.selection_changed.emit()
    state.scene_dirty.emit()
    return True


def shape_builder_subtract(state, layer: VectorLayer, cutter_idx: int) -> bool:
    """Subtract (Alt+Click -) *cutter_idx* from all overlapping shapes beneath it."""
    if not (0 <= cutter_idx < len(layer.paths)):
        return False
    cutter_qp = vector_path_to_qpath(layer.paths[cutter_idx])
    c_rect = cutter_qp.boundingRect()
    targets: list[tuple[int, QPainterPath]] = []
    for idx, vp in enumerate(layer.paths):
        if idx == cutter_idx or not vp.points:
            continue
        t_qp = vector_path_to_qpath(vp)
        if t_qp.boundingRect().intersects(c_rect) and not t_qp.intersected(cutter_qp).isEmpty():
            targets.append((idx, t_qp))

    state.begin_undo_transaction("Shape Builder Subtract (−)")
    new_paths: list[VectorPath] = []
    t_map = {idx: qp for idx, qp in targets}
    for idx, vp in enumerate(layer.paths):
        if idx == cutter_idx:
            continue
        if idx in t_map:
            res_qp = t_map[idx].subtracted(cutter_qp)
            if not res_qp.isEmpty():
                new_paths.extend(qpath_to_vector_paths(res_qp, vp.style, name=vp.name))
        else:
            new_paths.append(vp)
    layer.paths = new_paths
    state.selected_path_idx = 0 if layer.paths else None
    state.selected_path_indices = [0] if layer.paths else []
    state.commit_undo_transaction()
    state.selection_changed.emit()
    state.scene_dirty.emit()
    return True
