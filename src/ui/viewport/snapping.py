"""Snapping and smart-guide engine for the viewport stage."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QRectF, Qt

from src.core.interpolation.evaluator import evaluate_layer_transform
from src.core.math.vec2 import Vec2
from src.core.model.layers import Layer, VectorLayer

if TYPE_CHECKING:
    from src.ui.viewport.widget import ViewportWidget


class SnapEngine:
    """Computes 2D, Figma-style equal-spacing, resize, draw-shape, and 3D snap guides."""

    def __init__(self, viewport: ViewportWidget) -> None:
        self._vp = viewport

    def _grid_step(self) -> float | None:
        vp = self._vp
        if not bool(getattr(vp, "_snap_to_grid", False)):
            return None
        return max(4.0, float(getattr(vp, "_grid_size", 20.0) or 20.0))

    def snap_stage_point_to_guides(self, pt: Vec2, disabled: bool = False) -> Vec2:
        """Snap a stage-space point to the nearest horizontal/vertical guideline or grid."""
        vp = self._vp
        vp._active_snap_x = None
        vp._active_snap_y = None
        vp._active_spacing_guides = []
        vp._active_3d_snap_lines.clear()
        grid_step = self._grid_step()
        has_guides = vp._show_guides and (bool(vp._guides_h) or bool(vp._guides_v))
        if disabled or (not has_guides and grid_step is None):
            return pt
        thresh = 10.0 / max(0.1, vp._view_zoom)
        nx, ny = pt.x, pt.y
        if has_guides:
            best_dx = thresh
            for gx in vp._guides_v:
                d = abs(pt.x - gx)
                if d < best_dx:
                    best_dx = d
                    nx = gx
                    vp._active_snap_x = gx
            best_dy = thresh
            for gy in vp._guides_h:
                d = abs(pt.y - gy)
                if d < best_dy:
                    best_dy = d
                    ny = gy
                    vp._active_snap_y = gy
        if grid_step is not None:
            if vp._active_snap_x is None:
                nx = round(pt.x / grid_step) * grid_step
            if vp._active_snap_y is None:
                ny = round(pt.y / grid_step) * grid_step
        return Vec2(nx, ny)

    def compute_equal_spacing_snap(
        self,
        moved: QRectF,
        others: list[QRectF],
        thresh: float,
    ) -> tuple[float | None, float | None, list[tuple[str, float, float, float, float]]]:
        """Compute Figma/Illustrator-style equal-spacing snap along X and Y against sibling rects."""
        guides: list[tuple[str, float, float, float, float]] = []
        snap_dx, best_h_guides = self._equal_spacing_axis(moved, others, thresh, horizontal=True)
        if best_h_guides:
            guides.extend(best_h_guides)
        snap_dy, best_v_guides = self._equal_spacing_axis(moved, others, thresh, horizontal=False)
        if best_v_guides:
            guides.extend(best_v_guides)
        return snap_dx, snap_dy, guides

    def _equal_spacing_axis(
        self,
        moved: QRectF,
        others: list[QRectF],
        thresh: float,
        *,
        horizontal: bool,
    ) -> tuple[float | None, list[tuple[str, float, float, float, float]]]:
        """Compute equal-spacing candidates along one axis (horizontal='h' or vertical='v')."""
        tag = "h" if horizontal else "v"
        m_size = moved.height() if horizontal else moved.width()
        m_cross_a = moved.top() if horizontal else moved.left()
        m_cross_b = moved.bottom() if horizontal else moved.right()
        m_start = moved.left() if horizontal else moved.top()
        m_end = moved.right() if horizontal else moved.bottom()
        m_span = moved.width() if horizontal else moved.height()
        m_center_main = moved.center().x() if horizontal else moved.center().y()
        m_center_cross = moved.center().y() if horizontal else moved.center().x()

        sibs = [
            ob for ob in others
            if not (
                (ob.bottom() if horizontal else ob.right()) < m_cross_a - max(m_size, (ob.height() if horizontal else ob.width())) * 1.2
                or (ob.top() if horizontal else ob.left()) > m_cross_b + max(m_size, (ob.height() if horizontal else ob.width())) * 1.2
            )
        ]
        sibs.sort(key=(lambda r: r.left()) if horizontal else (lambda r: r.top()))

        best_err = thresh
        snap_delta: float | None = None
        best_guides: list[tuple[str, float, float, float, float]] = []

        def _mid_cross(r1: QRectF, r2: QRectF) -> float:
            if horizontal:
                lo, hi = max(r1.top(), r2.top()), min(r1.bottom(), r2.bottom())
                return 0.5 * (lo + hi) if hi > lo else 0.5 * (r1.center().y() + r2.center().y())
            return 0.5 * (r1.center().x() + r2.center().x())

        for i in range(len(sibs) - 1):
            a, b = sibs[i], sibs[i + 1]
            a_start = a.left() if horizontal else a.top()
            a_end = a.right() if horizontal else a.bottom()
            b_start = b.left() if horizontal else b.top()
            b_end = b.right() if horizontal else b.bottom()
            a_cross = a.center().y() if horizontal else a.center().x()
            b_cross = b.center().y() if horizontal else b.center().x()

            g = b_start - a_end
            if g <= 0.5:
                continue
            if m_start >= b_end - thresh:
                adj = (b_end + g) - m_start
                if abs(adj) < best_err:
                    best_err = abs(adj)
                    snap_delta = adj
                    c1 = _mid_cross(a, b)
                    c2 = _mid_cross(b, moved) if horizontal else 0.5 * (b_cross + m_center_cross)
                    best_guides = [(tag, a_end, b_start, c1, g), (tag, b_end, m_start + adj, c2, g)]
            if m_end <= a_start + thresh:
                adj = (a_start - g) - m_end
                if abs(adj) < best_err:
                    best_err = abs(adj)
                    snap_delta = adj
                    c1 = _mid_cross(moved, a) if horizontal else 0.5 * (m_center_cross + a_cross)
                    c2 = _mid_cross(a, b)
                    best_guides = [(tag, m_end + adj, a_start, c1, g), (tag, a_end, b_start, c2, g)]

        for i in range(len(sibs) - 1):
            a, b = sibs[i], sibs[i + 1]
            a_end = a.right() if horizontal else a.bottom()
            b_start = b.left() if horizontal else b.top()
            a_cross = a.center().y() if horizontal else a.center().x()
            b_cross = b.center().y() if horizontal else b.center().x()
            if a_end < m_center_main < b_start:
                avail = b_start - a_end - m_span
                if avail > 1.0:
                    g = avail * 0.5
                    adj = (a_end + g) - m_start
                    if abs(adj) < best_err:
                        best_err = abs(adj)
                        snap_delta = adj
                        c1 = 0.5 * (m_center_cross + a_cross)
                        c2 = 0.5 * (m_center_cross + b_cross)
                        best_guides = [(tag, a_end, m_start + adj, c1, g), (tag, m_end + adj, b_start, c2, g)]

        return snap_delta, best_guides

    def snap_rect_move_to_guides(
        self,
        start_x: float,
        start_y: float,
        start_bounds: QRectF | None,
        raw_dx: float,
        raw_dy: float,
        sibling_rects: list[QRectF],
        disabled: bool = False,
    ) -> tuple[float, float]:
        """Snap a dragged bounding box to stage center/edges, ruler guides, sibling edges/centers, and equal-spacing gaps."""
        vp = self._vp
        vp._active_snap_x = None
        vp._active_snap_y = None
        vp._active_spacing_guides = []
        vp._active_3d_snap_lines.clear()
        new_x = start_x + raw_dx
        new_y = start_y + raw_dy
        if disabled or start_bounds is None:
            return new_x, new_y
        dw, dh = float(vp._state.doc.width), float(vp._state.doc.height)
        xs_targets: list[float] = [0.0, dw * 0.5, dw]
        ys_targets: list[float] = [0.0, dh * 0.5, dh]
        if vp._show_guides:
            xs_targets.extend(vp._guides_v)
            ys_targets.extend(vp._guides_h)
        for ob in sibling_rects:
            xs_targets.extend((ob.left(), ob.center().x(), ob.right()))
            ys_targets.extend((ob.top(), ob.center().y(), ob.bottom()))

        thresh = 7.0 / max(0.1, vp._view_zoom)
        moved = start_bounds.translated(raw_dx, raw_dy)
        best_abs_x = thresh
        best_adj_x = 0.0
        for cx in (moved.center().x(), moved.left(), moved.right()):
            for gx in xs_targets:
                d = gx - cx
                if abs(d) < best_abs_x:
                    best_abs_x = abs(d)
                    best_adj_x = d
                    vp._active_snap_x = gx

        best_abs_y = thresh
        best_adj_y = 0.0
        for cy in (moved.center().y(), moved.top(), moved.bottom()):
            for gy in ys_targets:
                d = gy - cy
                if abs(d) < best_abs_y:
                    best_abs_y = abs(d)
                    best_adj_y = d
                    vp._active_snap_y = gy

        sp_dx, sp_dy, sp_guides = self.compute_equal_spacing_snap(moved, sibling_rects, thresh)
        kept_guides: list[tuple[str, float, float, float, float]] = []
        snapped_sp_x = False
        snapped_sp_y = False
        if sp_dx is not None and (vp._active_snap_x is None or abs(sp_dx) <= best_abs_x + 1.0):
            best_adj_x = sp_dx
            vp._active_snap_x = None
            snapped_sp_x = True
            kept_guides.extend(g for g in sp_guides if g[0] == "h")
        if sp_dy is not None and (vp._active_snap_y is None or abs(sp_dy) <= best_abs_y + 1.0):
            best_adj_y = sp_dy
            vp._active_snap_y = None
            snapped_sp_y = True
            kept_guides.extend(g for g in sp_guides if g[0] == "v")
        vp._active_spacing_guides = kept_guides

        grid_step = self._grid_step()
        if grid_step is not None:
            if vp._active_snap_x is None and not snapped_sp_x:
                best_adj_x = round(moved.left() / grid_step) * grid_step - moved.left()
            if vp._active_snap_y is None and not snapped_sp_y:
                best_adj_y = round(moved.top() / grid_step) * grid_step - moved.top()

        return new_x + best_adj_x, new_y + best_adj_y

    def collect_sibling_layer_rects(self, exclude_ids: set[str]) -> list[QRectF]:
        """Collect bounding rects of visible sibling root layers excluding full-canvas backdrops and FX overlays."""
        vp = self._vp
        dw, dh = float(vp._state.doc.width), float(vp._state.doc.height)
        cf = float(vp._state.current_frame)
        rects: list[QRectF] = []
        for other in vp._state.doc.layers:
            if not other.visible or other.id in exclude_ids:
                continue
            if getattr(other, "hide_in_editing", False) or getattr(other, "dont_render", False):
                continue
            if getattr(other, "layer_type", None) and other.layer_type.value in ("light", "particle", "audio_visualizer"):
                continue
            ob = vp._compute_layer_bounds(other, cf)
            if ob is None or (ob.width() >= dw * 0.92 and ob.height() >= dh * 0.92):
                continue
            rects.append(ob)
        return rects

    def snap_layer_move_to_guides(
        self,
        start_x: float,
        start_y: float,
        start_bounds: QRectF | None,
        raw_dx: float,
        raw_dy: float,
        disabled: bool = False,
    ) -> tuple[float, float]:
        """Snap a dragged layer's edges/center/spacing to stage, siblings, and ruler guides."""
        vp = self._vp
        sel_ids = set(vp._state.selected_layer_ids or ([vp._state.selected_layer_id] if vp._state.selected_layer_id else []))
        sibling_rects = self.collect_sibling_layer_rects(sel_ids)
        return self.snap_rect_move_to_guides(
            start_x, start_y, start_bounds, raw_dx, raw_dy, sibling_rects, disabled=disabled
        )

    def collect_draw_snap_rects(self, exclude_path_indices: set[int] | None = None) -> list[QRectF]:
        """Collect bounding rects of existing shapes on the active VectorLayer + sibling layers for Figma snap."""
        vp = self._vp
        frame = float(vp._state.current_frame)
        rects: list[QRectF] = []
        sel_id = vp._state.selected_layer_id
        layer = vp._state.get_selected_layer()
        if isinstance(layer, VectorLayer):
            qtf = vp._get_layer_world_qtransform(layer, frame)
            excl = exclude_path_indices or set()
            for idx, vp_path in enumerate(layer.paths):
                if idx in excl or int(frame + 1e-6) < getattr(vp_path, "start_frame", 0) or not vp_path.points:
                    continue
                qp = vp._build_animated_local_qpath(layer, vp_path, frame)
                if not qp.isEmpty():
                    rects.append(qtf.map(qp).boundingRect())
        if sel_id:
            rects.extend(self.collect_sibling_layer_rects({sel_id}))
        return rects

    def snap_draw_shape_points(
        self, p0: Vec2, p1: Vec2, modifiers: Qt.KeyboardModifier, update_guides: bool = False
    ) -> tuple[Vec2, Vec2]:
        """Snap drawn shape endpoint to sibling edges/centers and matching width/height dimensions."""
        vp = self._vp
        shift = bool(modifiers & Qt.KeyboardModifier.ShiftModifier)
        alt = bool(modifiers & Qt.KeyboardModifier.AltModifier)
        ctrl = bool(modifiers & Qt.KeyboardModifier.ControlModifier)

        if shift:
            dx, dy = p1.x - p0.x, p1.y - p0.y
            side = max(abs(dx), abs(dy))
            p1 = Vec2(p0.x + (side if dx >= 0 else -side), p0.y + (side if dy >= 0 else -side))

        sx0, sy0 = p0.x, p0.y
        sx1, sy1 = p1.x, p1.y

        if update_guides:
            vp._active_snap_x = None
            vp._active_snap_y = None
            vp._active_spacing_guides = []
        if ctrl:
            return p0, p1

        doc = vp._state.doc
        tol = 8.0 / max(0.2, float(vp._view_zoom))
        refs = self.collect_draw_snap_rects()

        x_targets = [0.0, doc.width * 0.5, doc.width]
        y_targets = [0.0, doc.height * 0.5, doc.height]
        if vp._show_guides:
            x_targets.extend(vp._guides_v)
            y_targets.extend(vp._guides_h)
        for r in refs:
            x_targets.extend((r.left(), r.center().x(), r.right()))
            y_targets.extend((r.top(), r.center().y(), r.bottom()))

        snap_x = None
        best_dx = tol
        for xt in x_targets:
            d = abs(sx1 - xt)
            if d < best_dx:
                best_dx = d
                sx1 = xt
                snap_x = xt

        snap_y = None
        best_dy = tol
        for yt in y_targets:
            d = abs(sy1 - yt)
            if d < best_dy:
                best_dy = d
                sy1 = yt
                snap_y = yt

        eq_guides: list[tuple[str, float, float, float, float]] = []
        w_cur = abs(sx1 - sx0) * (2.0 if alt else 1.0)
        h_cur = abs(sy1 - sy0) * (2.0 if alt else 1.0)
        cur_left = min(sx0, sx1) if not alt else sx0 - abs(sx1 - sx0)
        cur_top = min(sy0, sy1) if not alt else sy0 - abs(sy1 - sy0)
        cur_bottom = max(sy0, sy1) if not alt else sy0 + abs(sy1 - sy0)
        cur_right = max(sx0, sx1) if not alt else sx0 + abs(sx1 - sx0)

        best_dw = tol
        matched_w_rect = None
        for r in refs:
            rw = r.width()
            if rw > 8.0 and abs(w_cur - rw) < best_dw:
                best_dw = abs(w_cur - rw)
                matched_w_rect = r
        if matched_w_rect is not None and not shift:
            rw = matched_w_rect.width()
            half = rw * 0.5 if alt else rw
            sx1 = sx0 + (half if sx1 >= sx0 else -half)
            snap_x = None
            cur_left = min(sx0, sx1) if not alt else sx0 - half
            cur_right = max(sx0, sx1) if not alt else sx0 + half
            eq_guides.append(("h", matched_w_rect.left(), matched_w_rect.right(), matched_w_rect.bottom() + 14.0, rw))
            eq_guides.append(("h", cur_left, cur_right, cur_bottom + 14.0, rw))

        best_dh = tol
        matched_h_rect = None
        for r in refs:
            rh = r.height()
            if rh > 8.0 and abs(h_cur - rh) < best_dh:
                best_dh = abs(h_cur - rh)
                matched_h_rect = r
        if matched_h_rect is not None and not shift:
            rh = matched_h_rect.height()
            half = rh * 0.5 if alt else rh
            sy1 = sy0 + (half if sy1 >= sy0 else -half)
            snap_y = None
            cur_top = min(sy0, sy1) if not alt else sy0 - half
            cur_bottom = max(sy0, sy1) if not alt else sy0 + half
            eq_guides.append(("v", matched_h_rect.top(), matched_h_rect.bottom(), matched_h_rect.right() + 14.0, rh))
            eq_guides.append(("v", cur_top, cur_bottom, cur_right + 14.0, rh))

        grid_step = self._grid_step()
        if grid_step is not None and not shift:
            if snap_x is None and matched_w_rect is None:
                sx1 = round(sx1 / grid_step) * grid_step
            if snap_y is None and matched_h_rect is None:
                sy1 = round(sy1 / grid_step) * grid_step

        if update_guides:
            vp._active_snap_x = snap_x
            vp._active_snap_y = snap_y
            vp._active_spacing_guides = eq_guides
        return p0, Vec2(sx1, sy1)

    def snap_resize_scales(
        self,
        box: QRectF,
        ax: float,
        ay: float,
        sx: float,
        sy: float,
        has_x: bool,
        has_y: bool,
        handle: str,
        *,
        exclude_path_indices: set[int] | None = None,
        disabled: bool = False,
        keep_aspect: bool = False,
    ) -> tuple[float, float]:
        """Snap scale factors during bounding-box resize against sibling edges/centers and dimensions."""
        vp = self._vp
        vp._active_snap_x = None
        vp._active_snap_y = None
        vp._active_spacing_guides = []
        if disabled or (not has_x and not has_y):
            return sx, sy

        refs = self.collect_draw_snap_rects(exclude_path_indices=exclude_path_indices)
        has_guides = vp._show_guides and (bool(vp._guides_v) or bool(vp._guides_h))
        if not refs and not has_guides:
            return sx, sy

        tol = 8.0 / max(0.2, float(vp._view_zoom))
        doc = vp._state.doc
        bw = max(1e-6, box.width())
        bh = max(1e-6, box.height())

        nl = ax + (box.left() - ax) * sx
        nr = ax + (box.right() - ax) * sx
        nt = ay + (box.top() - ay) * sy
        nb = ay + (box.bottom() - ay) * sy
        cur_left, cur_right = min(nl, nr), max(nl, nr)
        cur_top, cur_bottom = min(nt, nb), max(nt, nb)
        cur_w = cur_right - cur_left
        cur_h = cur_bottom - cur_top

        x_targets = [0.0, doc.width * 0.5, doc.width]
        y_targets = [0.0, doc.height * 0.5, doc.height]
        if vp._show_guides:
            x_targets.extend(vp._guides_v)
            y_targets.extend(vp._guides_h)
        for r in refs:
            x_targets.extend((r.left(), r.center().x(), r.right()))
            y_targets.extend((r.top(), r.center().y(), r.bottom()))

        snap_x = None
        snap_y = None
        eq_guides: list[tuple[str, float, float, float, float]] = []

        if has_x:
            edge_x = nl if "L" in handle else nr
            edge_x0 = box.left() if "L" in handle else box.right()
            denom_x = edge_x0 - ax
            best_dx = tol
            best_sx = sx
            for xt in x_targets:
                d = abs(edge_x - xt)
                if d < best_dx and abs(denom_x) > 1e-4:
                    best_dx = d
                    best_sx = (xt - ax) / denom_x
                    snap_x = xt
            best_dw = tol
            matched_w_rect = None
            for r in refs:
                rw = r.width()
                if rw > 8.0 and abs(cur_w - rw) < best_dw:
                    best_dw = abs(cur_w - rw)
                    matched_w_rect = r
            if matched_w_rect is not None:
                rw = matched_w_rect.width()
                best_sx = (rw / bw) * (1.0 if sx >= 0 else -1.0)
                snap_x = None
                nl = ax + (box.left() - ax) * best_sx
                nr = ax + (box.right() - ax) * best_sx
                cur_left, cur_right = min(nl, nr), max(nl, nr)
                off_y = 14.0 / max(0.2, float(vp._view_zoom))
                eq_guides.append(("h", matched_w_rect.left(), matched_w_rect.right(), matched_w_rect.bottom() + off_y, rw))
                eq_guides.append(("h", cur_left, cur_right, cur_bottom + off_y, rw))
            sx = best_sx
            if keep_aspect:
                sy = sx

        if has_y and not (keep_aspect and (snap_x is not None or any(g[0] == "h" for g in eq_guides))):
            edge_y = nt if "T" in handle else nb
            edge_y0 = box.top() if "T" in handle else box.bottom()
            denom_y = edge_y0 - ay
            best_dy = tol
            best_sy = sy
            for yt in y_targets:
                d = abs(edge_y - yt)
                if d < best_dy and abs(denom_y) > 1e-4:
                    best_dy = d
                    best_sy = (yt - ay) / denom_y
                    snap_y = yt
            best_dh = tol
            matched_h_rect = None
            for r in refs:
                rh = r.height()
                if rh > 8.0 and abs(cur_h - rh) < best_dh:
                    best_dh = abs(cur_h - rh)
                    matched_h_rect = r
            if matched_h_rect is not None:
                rh = matched_h_rect.height()
                best_sy = (rh / bh) * (1.0 if sy >= 0 else -1.0)
                snap_y = None
                nt = ay + (box.top() - ay) * best_sy
                nb = ay + (box.bottom() - ay) * best_sy
                cur_top, cur_bottom = min(nt, nb), max(nt, nb)
                off_x = 14.0 / max(0.2, float(vp._view_zoom))
                eq_guides.append(("v", matched_h_rect.top(), matched_h_rect.bottom(), matched_h_rect.right() + off_x, rh))
                eq_guides.append(("v", cur_top, cur_bottom, cur_right + off_x, rh))
            sy = best_sy
            if keep_aspect:
                sx = sy

        vp._active_snap_x = snap_x
        vp._active_snap_y = snap_y
        vp._active_spacing_guides = eq_guides
        return sx, sy

    def layer_3d_world_center(self, layer: Layer, frame: float) -> tuple[float, float, float]:
        """Return (wx, wy, wz) 3D center of `layer` in stage space for 3D Figma snap guides."""
        tf = evaluate_layer_transform(layer, frame)
        doc = self._vp._state.doc
        cx, cy = doc.width / 2.0, doc.height / 2.0
        if isinstance(layer, VectorLayer) and layer.paths:
            xs: list[float] = []
            ys: list[float] = []
            for vp_path in layer.paths:
                for p in vp_path.points:
                    xs.append(p.pos.x)
                    ys.append(p.pos.y)
            if xs and ys:
                lx = (min(xs) + max(xs)) * 0.5
                ly = (min(ys) + max(ys)) * 0.5
                return (lx + tf.x, ly + tf.y, float(tf.z))
        px = layer.origin_x if abs(layer.origin_x) > 1e-3 else cx
        py = layer.origin_y if abs(layer.origin_y) > 1e-3 else cy
        return (px + tf.x, py + tf.y, float(tf.z))

    def snap_3d_layer_move(
        self,
        layer: Layer,
        nx: float,
        ny: float,
        nz: float,
        *,
        snap_x: bool = True,
        snap_y: bool = True,
        snap_z: bool = True,
        disabled: bool = False,
    ) -> tuple[float, float, float]:
        """Snap 3D layer X/Y/Z to sibling layers & stage center, populating _active_3d_snap_lines."""
        vp = self._vp
        vp._active_3d_snap_lines.clear()
        if disabled:
            return (nx, ny, nz)
        frame = float(vp._state.current_frame)
        doc = vp._state.doc
        tf_cur = evaluate_layer_transform(layer, frame)
        cx_cur, cy_cur, _ = self.layer_3d_world_center(layer, frame)
        off_x = cx_cur - tf_cur.x
        off_y = cy_cur - tf_cur.y
        mx, my, mz = off_x + nx, off_y + ny, nz
        tol = 10.0 / max(0.2, float(vp._view_zoom))

        targets: list[tuple[float, float, float]] = [(doc.width * 0.5, doc.height * 0.5, 0.0)]
        for sib in vp._iter_layers(doc.layers):
            if sib.id == layer.id or not sib.visible:
                continue
            if getattr(sib, "hide_in_editing", False) or getattr(sib, "dont_render", False):
                continue
            targets.append(self.layer_3d_world_center(sib, frame))

        best_dx, best_tx_pt = tol, None
        best_dy, best_ty_pt = tol, None
        best_dz, best_tz_pt = tol, None
        for tx, ty, tz in targets:
            if snap_x and abs(mx - tx) < best_dx:
                best_dx = abs(mx - tx)
                best_tx_pt = (tx, ty, tz)
            if snap_y and abs(my - ty) < best_dy:
                best_dy = abs(my - ty)
                best_ty_pt = (tx, ty, tz)
            if snap_z and abs(mz - tz) < best_dz:
                best_dz = abs(mz - tz)
                best_tz_pt = (tx, ty, tz)

        if best_tx_pt is not None:
            tx, ty, tz = best_tx_pt
            nx += tx - mx
            mx = tx
            vp._active_3d_snap_lines.append(((mx, my, mz), (tx, ty, tz), f"X {nx:.0f}"))
        if best_ty_pt is not None:
            tx, ty, tz = best_ty_pt
            ny += ty - my
            my = ty
            vp._active_3d_snap_lines.append(((mx, my, mz), (tx, ty, tz), f"Y {ny:.0f}"))
        if best_tz_pt is not None:
            tx, ty, tz = best_tz_pt
            nz = tz
            mz = tz
            vp._active_3d_snap_lines.append(((mx, my, mz), (tx, ty, tz), f"Z {nz:.0f}"))
        return (nx, ny, nz)
