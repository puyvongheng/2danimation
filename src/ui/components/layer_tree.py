"""Reusable Illustrator-style layer tree widget and thumbnail/icon helpers."""
from __future__ import annotations

from collections import OrderedDict

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QIcon, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemDelegate,
    QAbstractItemView,
    QStyle,
    QStyleOptionViewItem,
    QTreeWidget,
    QTreeWidgetItem,
    QWidget,
)

from src.core.model.layers import BoneLayer, GroupLayer, ImageLayer, Layer, ParticleLayer, SwitchLayer, VectorLayer, WindLayer
from src.core.rigging.solver import solve_bone_layer_poses
from src.engine.renderer import _render_layer
from src.state.studio_state import StudioState
from src.ui.panels.console import log_action


def estimate_layer_rect(layer: Layer, frame: float) -> QRectF | None:
    if isinstance(layer, VectorLayer) and layer.paths:
        xs = [pt.pos.x for p in layer.paths for pt in p.points]
        ys = [pt.pos.y for p in layer.paths for pt in p.points]
        if xs and ys:
            return QRectF(min(xs), min(ys), max(4.0, max(xs) - min(xs)), max(4.0, max(ys) - min(ys)))
    elif isinstance(layer, ImageLayer):
        return QRectF(0.0, 0.0, max(10.0, layer.width), max(10.0, layer.height))
    elif isinstance(layer, BoneLayer):
        poses = solve_bone_layer_poses(layer, frame)
        if poses:
            xs = [p.origin.x for p in poses.values()] + [p.tip.x for p in poses.values()]
            ys = [p.origin.y for p in poses.values()] + [p.tip.y for p in poses.values()]
            return QRectF(min(xs) - 55, min(ys) - 55, max(80.0, max(xs) - min(xs) + 110), max(80.0, max(ys) - min(ys) + 110))
    elif isinstance(layer, (GroupLayer, SwitchLayer, WindLayer)) and layer.children:
        rect: QRectF | None = None
        for c in layer.children:
            cr = estimate_layer_rect(c, frame)
            if cr is not None:
                rect = cr if rect is None else rect.united(cr)
        return rect
    return None


def _new_hidpi_icon_pixmap(size: int = 18, scale: float = 2.0) -> tuple[QPixmap, QPainter]:
    pm = QPixmap(int(size * scale), int(size * scale))
    pm.setDevicePixelRatio(scale)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    return pm, p


_EYE_ICON_CACHE: dict[tuple[bool, bool], QIcon] = {}
_LOCK_ICON_CACHE: dict[tuple[bool, bool], QIcon] = {}
_TARGET_ICON_CACHE: dict[bool, QIcon] = {}
_GROUP_THUMB_CACHE: dict[tuple[int, int], QIcon] = {}


def clear_layer_icon_caches() -> None:
    _EYE_ICON_CACHE.clear()
    _LOCK_ICON_CACHE.clear()


def make_layer_eye_icon(visible: bool) -> QIcon:
    from src.ui.theme import is_light_mode
    light = is_light_mode()
    key = (bool(visible), light)
    cached = _EYE_ICON_CACHE.get(key)
    if cached is not None:
        return cached
    pm = QPixmap(36, 36)
    pm.setDevicePixelRatio(2.0)
    pm.fill(Qt.GlobalColor.transparent)
    if not visible:
        ic = QIcon(pm)
        _EYE_ICON_CACHE[key] = ic
        return ic
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    from PySide6.QtGui import QPainterPath

    stroke_col = QColor("#334155" if light else "#CBD5E1")
    eye = QPainterPath()
    eye.moveTo(2.2, 9.0)
    eye.quadTo(9.0, 3.2, 15.8, 9.0)
    eye.quadTo(9.0, 14.8, 2.2, 9.0)
    eye.closeSubpath()
    p.setPen(QPen(stroke_col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(eye)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(stroke_col)
    p.drawEllipse(QPointF(9.0, 9.0), 2.3, 2.3)
    p.end()
    ic = QIcon(pm)
    _EYE_ICON_CACHE[key] = ic
    return ic


def make_layer_lock_icon(locked: bool) -> QIcon:
    from src.ui.theme import is_light_mode
    light = is_light_mode()
    key = (bool(locked), light)
    cached = _LOCK_ICON_CACHE.get(key)
    if cached is not None:
        return cached
    pm = QPixmap(36, 36)
    pm.setDevicePixelRatio(2.0)
    pm.fill(Qt.GlobalColor.transparent)
    if not locked:
        ic = QIcon(pm)
        _LOCK_ICON_CACHE[key] = ic
        return ic
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    stroke_col = QColor("#334155" if light else "#CBD5E1")
    p.setPen(QPen(stroke_col, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawArc(QRectF(6.0, 3.2, 6.0, 6.0), 0, 180 * 16)
    p.drawRect(QRectF(4.2, 8.2, 9.6, 6.8))
    p.end()
    ic = QIcon(pm)
    _LOCK_ICON_CACHE[key] = ic
    return ic


def make_layer_target_icon(selected: bool) -> QIcon:
    key = bool(selected)
    cached = _TARGET_ICON_CACHE.get(key)
    if cached is not None:
        return cached
    pm = QPixmap(36, 36)
    pm.setDevicePixelRatio(2.0)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(QPen(QColor("#93C5FD") if selected else QColor("#94A3B8"), 1.4))
    p.drawEllipse(QRectF(4.0, 4.0, 10.0, 10.0))
    if selected:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#93C5FD"))
        p.drawEllipse(QPointF(9.0, 9.0), 2.2, 2.2)
    p.end()
    ic = QIcon(pm)
    _TARGET_ICON_CACHE[key] = ic
    return ic


def render_path_thumbnail(vp) -> QIcon:
    """Render an Illustrator-style white-card thumbnail for a single VectorPath (2x HiDPI sharp)."""
    pts = vp.points
    st = vp.style
    thumb_key = (
        "path",
        vp.id,
        len(pts),
        round(pts[0].pos.x, 1) if pts else 0.0,
        round(pts[0].pos.y, 1) if pts else 0.0,
        round(pts[-1].pos.x, 1) if pts else 0.0,
        round(pts[-1].pos.y, 1) if pts else 0.0,
        st.fill_color,
        st.fill_enabled,
        st.stroke_color,
        st.stroke_enabled,
        round(float(st.stroke_width), 2),
        round(float(st.opacity), 2),
    )
    cached = _LAYER_THUMB_CACHE.get(thumb_key)
    if cached is not None:
        _LAYER_THUMB_CACHE.move_to_end(thumb_key)
        return cached
    tw, th = 36, 26
    dpr = 2.0
    img = QImage(int(tw * dpr), int(th * dpr), QImage.Format.Format_RGBA8888)
    img.fill(QColor("#ffffff"))
    painter = QPainter(img)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    painter.scale(dpr, dpr)
    if vp.points:
        xs = [pt.pos.x for pt in vp.points]
        ys = [pt.pos.y for pt in vp.points]
        bw = max(4.0, max(xs) - min(xs))
        bh = max(4.0, max(ys) - min(ys))
        cx = (min(xs) + max(xs)) / 2.0
        cy = (min(ys) + max(ys)) / 2.0
        scale = min((tw - 8) / bw, (th - 6) / bh)
        painter.translate(tw / 2.0, th / 2.0)
        painter.scale(scale, scale)
        painter.translate(-cx, -cy)
        tmp = VectorLayer(name="_thumb", paths=[vp])
        _render_layer(painter, tmp, 0.0, show_bones=False)
    painter.resetTransform()
    painter.scale(dpr, dpr)
    painter.setPen(QPen(QColor("#64748b"), 1.0))
    painter.drawRect(0, 0, tw - 1, th - 1)
    painter.end()
    pm = QPixmap.fromImage(img)
    pm.setDevicePixelRatio(dpr)
    ic_out = QIcon(pm)
    _LAYER_THUMB_CACHE[thumb_key] = ic_out
    _LAYER_THUMB_CACHE.move_to_end(thumb_key)
    while len(_LAYER_THUMB_CACHE) > _LAYER_THUMB_CACHE_MAX:
        _LAYER_THUMB_CACHE.popitem(last=False)
    return ic_out


_LAYER_THUMB_CACHE: OrderedDict[tuple, QIcon] = OrderedDict()
_LAYER_THUMB_CACHE_MAX: int = 64


def configure_thumb_cache_limit(low_ram: bool) -> None:
    global _LAYER_THUMB_CACHE_MAX
    _LAYER_THUMB_CACHE_MAX = 32 if low_ram else 64
    while len(_LAYER_THUMB_CACHE) > _LAYER_THUMB_CACHE_MAX:
        _LAYER_THUMB_CACHE.popitem(last=False)


def clear_layer_thumb_cache() -> None:
    _LAYER_THUMB_CACHE.clear()


def _layer_thumb_sig(layer: Layer, frame: float) -> tuple:
    f_key = int(round(frame))
    if isinstance(layer, VectorLayer):
        paths = layer.paths
        p_sig = ()
        if paths:
            p0, p1 = paths[0], paths[-1]
            p_sig = (
                len(paths),
                p0.id,
                len(p0.points),
                (round(p0.points[0].pos.x, 1), round(p0.points[0].pos.y, 1)) if p0.points else (),
                getattr(p0.style, "fill_color", ""),
                getattr(p0.style, "stroke_color", ""),
                round(float(getattr(p0.style, "stroke_width", 0.0)), 1),
                p1.id,
                len(p1.points),
                getattr(p1.style, "fill_color", ""),
            )
        has_tracks = bool(layer.point_tracks or layer.tracks)
        return ("vec", layer.id, p_sig, f_key if has_tracks else 0)
    if isinstance(layer, ImageLayer):
        return ("img", layer.id, getattr(layer, "image_path", ""), round(float(layer.width), 1), round(float(layer.height), 1))
    if isinstance(layer, BoneLayer):
        return ("bone", layer.id, len(layer.bones), f_key if layer.bones else 0)
    return (layer.layer_type.value, layer.id, layer.name, f_key if getattr(layer, "tracks", None) else 0)


def render_layer_thumbnail(layer: Layer, width: int, height: int, frame: float, tw: int = 48, th: int = 32) -> QIcon:
    """Render an auto-zoomed, centered Illustrator-style white-card thumbnail at (tw x th) with 2x HiDPI."""
    tw = max(16, int(tw))
    th = max(14, int(th))
    dpr = 2.0
    if isinstance(layer, GroupLayer):
        gkey = (tw, th)
        cached_g = _GROUP_THUMB_CACHE.get(gkey)
        if cached_g is not None:
            return cached_g
        from PySide6.QtGui import QBrush, QPainterPath

        img = QImage(int(tw * dpr), int(th * dpr), QImage.Format.Format_RGBA8888)
        img.fill(Qt.GlobalColor.transparent)
        painter = QPainter(img)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.scale(dpr, dpr)
        fw = min(float(tw) - 4.0, (float(th) - 2.0) * 1.28)
        fh = fw / 1.28
        fx = (tw - fw) * 0.5
        fy = (th - fh) * 0.5
        back = QPainterPath()
        back.moveTo(fx, fy + fh * 0.14)
        back.quadTo(fx, fy, fx + fw * 0.12, fy)
        back.lineTo(fx + fw * 0.38, fy)
        back.lineTo(fx + fw * 0.48, fy + fh * 0.16)
        back.lineTo(fx + fw * 0.90, fy + fh * 0.16)
        back.quadTo(fx + fw, fy + fh * 0.16, fx + fw, fy + fh * 0.28)
        back.lineTo(fx + fw, fy + fh * 0.88)
        back.quadTo(fx + fw, fy + fh, fx + fw * 0.90, fy + fh)
        back.lineTo(fx + fw * 0.10, fy + fh)
        back.quadTo(fx, fy + fh, fx, fy + fh * 0.88)
        back.closeSubpath()
        painter.setPen(QPen(QColor("#92400E"), 1.2))
        painter.setBrush(QBrush(QColor("#D97706")))
        painter.drawPath(back)

        front = QRectF(fx, fy + fh * 0.26, fw, fh * 0.74)
        painter.setPen(QPen(QColor("#78350F"), 1.2))
        painter.setBrush(QBrush(QColor("#FBBF24")))
        painter.drawRoundedRect(front, 2.2, 2.2)
        painter.setPen(QPen(QColor("#FDE68A"), 1.0))
        painter.drawLine(QPointF(fx + 2.0, fy + fh * 0.28 + 1.0), QPointF(fx + fw - 2.0, fy + fh * 0.28 + 1.0))
        painter.end()
        pm = QPixmap.fromImage(img)
        pm.setDevicePixelRatio(dpr)
        ic_g = QIcon(pm)
        _GROUP_THUMB_CACHE[gkey] = ic_g
        return ic_g

    thumb_key = (tw, th, _layer_thumb_sig(layer, frame))
    cached_t = _LAYER_THUMB_CACHE.get(thumb_key)
    if cached_t is not None:
        _LAYER_THUMB_CACHE.move_to_end(thumb_key)
        return cached_t

    img = QImage(int(tw * dpr), int(th * dpr), QImage.Format.Format_RGBA8888)

    img.fill(QColor("#ffffff"))
    painter = QPainter(img)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    painter.scale(dpr, dpr)

    bounds = estimate_layer_rect(layer, frame)
    saved_vis = layer.visible
    layer.visible = True
    try:
        if bounds is not None and bounds.width() > 0 and bounds.height() > 0:
            scale = min((tw - 6) / bounds.width(), (th - 6) / bounds.height())
            painter.translate(tw / 2.0, th / 2.0)
            painter.scale(scale, scale)
            if isinstance(layer, BoneLayer):
                from src.core.interpolation.evaluator import evaluate_layer_transform
                tf = evaluate_layer_transform(layer, frame)
                painter.translate(-(bounds.center().x() + tf.x), -(bounds.center().y() + tf.y))
                _render_layer(painter, layer, frame, show_bones=True, _skip_fx=True)
            else:
                painter.translate(-bounds.center().x(), -bounds.center().y())
                saved = {}
                defaults = {"x": 0.0, "y": 0.0, "rotation": 0.0, "scale_x": 1.0, "scale_y": 1.0}
                for k, dv in defaults.items():
                    tr = layer.tracks.get(k)
                    if tr is not None:
                        saved[k] = (tr.default_value, tr.keyframes)
                        tr.default_value = dv
                        tr.keyframes = []
                try:
                    _render_layer(painter, layer, frame, show_bones=False, _skip_fx=True)
                finally:
                    for k, (dv, kfs) in saved.items():
                        layer.tracks[k].default_value = dv
                        layer.tracks[k].keyframes = kfs
        else:
            scale = min(tw / max(1.0, float(width)), th / max(1.0, float(height)))
            painter.scale(scale, scale)
            _render_layer(painter, layer, frame, show_bones=True, _skip_fx=True)
    finally:
        layer.visible = saved_vis

    painter.resetTransform()
    painter.scale(dpr, dpr)
    painter.setPen(QPen(QColor("#64748b"), 1.0))
    painter.drawRect(0, 0, tw - 1, th - 1)
    painter.end()
    pm = QPixmap.fromImage(img)
    pm.setDevicePixelRatio(dpr)
    ic_out = QIcon(pm)
    _LAYER_THUMB_CACHE[thumb_key] = ic_out
    _LAYER_THUMB_CACHE.move_to_end(thumb_key)
    while len(_LAYER_THUMB_CACHE) > _LAYER_THUMB_CACHE_MAX:
        _LAYER_THUMB_CACHE.popitem(last=False)
    return ic_out


class LayerTreeWidget(QTreeWidget):
    """QTreeWidget supporting drag-and-drop layer parenting into Bone/Group/Switch layers."""

    rowDoubleClicked = Signal(object, int, QPoint)
    inlineEditFinished = Signal()

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._collapsed_ids: set[str] = set()
        self._all_collapsed = False
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(False)  # Replaced by modern animated drop-gap overlay
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self._drag_hover: dict | None = None
        self._drag_line_y: float = 0.0
        self._drag_gap_t: float = 0.0
        self._drag_pulse_phase: float = 0.0
        from PySide6.QtCore import QTimer
        self._drag_anim_timer = QTimer(self)
        self._drag_anim_timer.setInterval(24)
        self._drag_anim_timer.timeout.connect(self._tick_drag_anim)

    def _tick_drag_anim(self) -> None:
        if self._drag_hover is None:
            self._drag_anim_timer.stop()
            return
        self._drag_pulse_phase += 0.24
        self._drag_gap_t = min(1.0, self._drag_gap_t + 0.24)
        tgt_y = float(self._drag_hover.get("line_y", 0.0))
        if abs(self._drag_line_y - tgt_y) < 0.6:
            self._drag_line_y = tgt_y
        else:
            self._drag_line_y += (tgt_y - self._drag_line_y) * 0.42
        self.viewport().update()

    def _clear_drag_hover(self) -> None:
        if self._drag_hover is not None or self._drag_anim_timer.isActive():
            self._drag_hover = None
            self._drag_gap_t = 0.0
            self._drag_anim_timer.stop()
            self.viewport().update()

    def _compute_drop_preview(self, pos: QPoint) -> dict:
        """Compute exact drop target slot, visual rect, indent, and pill label."""
        vw = max(1, self.viewport().width())
        vh = max(1, self.viewport().height())
        dragged = self.currentItem()
        drag_lid = dragged.data(0, Qt.ItemDataRole.UserRole) if dragged is not None else None
        is_shape_drag = bool(dragged is not None and isinstance(dragged.data(0, Qt.ItemDataRole.UserRole + 3), tuple))
        target = self.itemAt(pos)
        if target is None:
            # Find bottom-most visible item so the user sees exact root-bottom gap
            last_y = 4
            root_cnt = self.topLevelItemCount()
            if root_cnt > 0:
                last_it = self.topLevelItem(root_cnt - 1)
                while last_it.isExpanded() and last_it.childCount() > 0:
                    last_it = last_it.child(last_it.childCount() - 1)
                last_y = self.visualRect(self.indexFromItem(last_it, 0)).bottom() + 1
            last_y = min(vh - 6, max(4, last_y))
            return {
                "mode": "root_bottom",
                "target": None,
                "target_id": None,
                "rect": QRect(2, last_y - 5, vw - 4, 10),
                "line_y": float(last_y),
                "indent_x": 10,
                "label": "↓ Root Bottom",
                "color": "#38BDF8",
            }
        # Compute full row span rect across columns
        r_col0 = self.visualRect(self.indexFromItem(target, 0))
        row_rect = QRect(0, r_col0.top(), vw, r_col0.height())
        rel_y = (pos.y() - row_rect.top()) / float(max(1, row_rect.height()))
        tgt_id = target.data(0, Qt.ItemDataRole.UserRole)
        bone_info = target.data(0, Qt.ItemDataRole.UserRole + 1)

        if not is_shape_drag and isinstance(bone_info, tuple) and len(bone_info) == 2:
            return {
                "mode": "bind_bone",
                "target": target,
                "target_id": tgt_id,
                "rect": row_rect.adjusted(2, 1, -2, -1),
                "line_y": float(row_rect.center().y()),
                "indent_x": max(10, r_col0.left() + 8),
                "label": "Bind Bone",
                "color": "#10B981",
            }

        # Container layers accept drops inside the middle 50% band (25%..75%)
        tgt_lyr = self._state.doc.find_layer(str(tgt_id)) if (tgt_id and not is_shape_drag) else None
        is_container = isinstance(tgt_lyr, (BoneLayer, GroupLayer, SwitchLayer, ParticleLayer, WindLayer))
        if tgt_id and drag_lid and str(tgt_id) == str(drag_lid):
            return {
                "mode": "invalid",
                "target": target,
                "target_id": tgt_id,
                "rect": row_rect,
                "line_y": float(row_rect.center().y()),
                "indent_x": 10,
                "label": "",
                "color": "#64748B",
            }

        depth = 0
        par = target.parent()
        while par is not None:
            depth += 1
            par = par.parent()
        is_left_outdent = (not is_shape_drag) and target.parent() is not None and pos.x() < 28
        indent_x = 10 if is_left_outdent else max(10, 14 + depth * self.indentation())

        if is_container and 0.24 <= rel_y <= 0.76:
            return {
                "mode": "into",
                "target": target,
                "target_id": tgt_id,
                "rect": row_rect.adjusted(2, 1, -2, -1),
                "line_y": float(row_rect.center().y()),
                "indent_x": max(10, 14 + (depth + 1) * self.indentation()),
                "label": f"↳ Inside {tgt_lyr.name[:14]}",
                "color": "#38BDF8",
            }

        if rel_y < 0.5:
            ly = row_rect.top()
            mode = "outdent_above" if is_left_outdent else "above"
            lbl = "↖ Root Above" if is_left_outdent else "↑ Insert Above"
        else:
            ly = row_rect.bottom() + 1
            mode = "outdent_below" if is_left_outdent else "below"
            lbl = "↙ Root Below" if is_left_outdent else "↓ Insert Below"
        return {
            "mode": mode,
            "target": target,
            "target_id": tgt_id,
            "rect": QRect(indent_x, ly - 6, max(20, vw - indent_x - 4), 12),
            "line_y": float(ly),
            "indent_x": indent_x,
            "label": lbl,
            "color": "#60A5FA" if is_left_outdent else "#38BDF8",
        }

    def is_pos_on_item_text(self, item: QTreeWidgetItem, column: int, pos: QPoint) -> bool:
        """Return True when viewport pos lands directly on the item's rendered text label."""
        idx = self.indexFromItem(item, column)
        if not idx.isValid():
            return False
        opt = QStyleOptionViewItem()
        opt.initFrom(self)
        opt.rect = self.visualRect(idx)
        opt.decorationSize = self.iconSize()
        opt.features = QStyleOptionViewItem.ViewItemFeature.HasDisplay
        if not item.icon(column).isNull():
            opt.features |= QStyleOptionViewItem.ViewItemFeature.HasDecoration
        text_rect = self.style().subElementRect(QStyle.SubElement.SE_ItemViewItemText, opt, self)
        fm = QFontMetrics(item.font(column) if item.font(column).pointSize() > 0 else self.font())
        text_w = fm.horizontalAdvance(item.text(column))
        hit_rect = QRect(
            text_rect.left(),
            text_rect.top(),
            min(text_rect.width(), max(16, text_w + 8)),
            text_rect.height(),
        )
        return hit_rect.contains(pos)

    def is_pos_on_item_icon(self, item: QTreeWidgetItem, column: int, pos: QPoint) -> bool:
        """Return True only when pos is inside the item's thumbnail/decoration icon."""
        if item.icon(column).isNull():
            return False
        idx = self.indexFromItem(item, column)
        if not idx.isValid():
            return False
        opt = QStyleOptionViewItem()
        opt.initFrom(self)
        opt.rect = self.visualRect(idx)
        opt.decorationSize = self.iconSize()
        opt.features = QStyleOptionViewItem.ViewItemFeature.HasDecoration | QStyleOptionViewItem.ViewItemFeature.HasDisplay
        ico_rect = self.style().subElementRect(QStyle.SubElement.SE_ItemViewItemDecoration, opt, self)
        return ico_rect.adjusted(-2, -2, 2, 2).contains(pos)

    def mouseDoubleClickEvent(self, event) -> None:
        pos = event.position().toPoint()
        item = self.itemAt(pos)
        col = self.columnAt(pos.x())
        if item is not None:
            self.rowDoubleClicked.emit(item, col, pos)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def closeEditor(self, editor: QWidget, hint: QAbstractItemDelegate.EndEditHint) -> None:
        super().closeEditor(editor, hint)
        self.inlineEditFinished.emit()

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        elif event.source() is self:
            info = self._compute_drop_preview(event.position().toPoint())
            self._drag_hover = info
            self._drag_line_y = float(info["line_y"])
            self._drag_gap_t = 0.0
            self._drag_anim_timer.start()
            event.acceptProposedAction()
            self.viewport().update()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        elif event.source() is self:
            info = self._compute_drop_preview(event.position().toPoint())
            if self._drag_hover is None:
                self._drag_line_y = float(info["line_y"])
                self._drag_gap_t = 0.0
            elif self._drag_hover.get("mode") != info.get("mode") or self._drag_hover.get("target") is not info.get("target"):
                self._drag_gap_t = 0.32
            self._drag_hover = info
            if not self._drag_anim_timer.isActive():
                self._drag_anim_timer.start()
            if info["mode"] == "invalid":
                event.ignore()
            else:
                event.acceptProposedAction()
            self.viewport().update()
        else:
            super().dragMoveEvent(event)

    def dragLeaveEvent(self, event) -> None:
        self._clear_drag_hover()
        super().dragLeaveEvent(event)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        info = self._drag_hover
        if not info or info.get("mode") == "invalid":
            return
        import math as _math
        from PySide6.QtGui import QBrush
        p = QPainter(self.viewport())
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        vw = float(self.viewport().width())
        pulse = 0.5 + 0.5 * _math.sin(self._drag_pulse_phase)
        t_gap = max(0.0, min(1.0, self._drag_gap_t))
        mode = str(info["mode"])
        accent = QColor(str(info.get("color", "#38BDF8")))
        lbl = str(info.get("label", ""))

        if mode in ("into", "bind_bone"):
            rr = QRectF(info["rect"])
            fill_c = QColor(accent)
            fill_c.setAlpha(int((34 + 22 * pulse) * t_gap))
            p.setBrush(QBrush(fill_c))
            border_c = QColor(accent)
            border_c.setAlpha(int((200 + 55 * pulse) * max(0.45, t_gap)))
            p.setPen(QPen(border_c, 2.0))
            p.drawRect(rr.adjusted(0.5, 0.5, -0.5, -0.5))
            # Crisp left docking bar accent
            p.fillRect(QRectF(rr.left(), rr.top(), 4.0, rr.height()), accent)
            if lbl:
                fm = p.fontMetrics()
                pw = min(140.0, fm.horizontalAdvance(lbl) + 14.0)
                ph = 18.0
                pr = QRectF(rr.right() - pw - 6.0, rr.center().y() - ph * 0.5, pw, ph)
                p.setPen(QPen(accent, 1.0))
                p.setBrush(QBrush(QColor("#0F172A")))
                p.drawRect(pr)
                p.setPen(QColor("#E0F2FE" if mode == "into" else "#D1FAE5"))
                p.drawText(pr, Qt.AlignmentFlag.AlignCenter, lbl)
        else:
            # Smooth animated vertical gap band + glowing Figma/AE insertion bar!
            ly = self._drag_line_y
            ix = float(info.get("indent_x", 10))
            gap_h = (10.0 + 4.0 * pulse) * t_gap
            band = QRectF(ix, ly - gap_h * 0.5, max(24.0, vw - ix - 4.0), gap_h)
            band_fill = QColor(accent)
            band_fill.setAlpha(int((36 + 24 * pulse) * t_gap))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(band_fill))
            p.drawRect(band)

            # Soft outer glow under insertion line
            glow_c = QColor(accent)
            glow_c.setAlpha(int(95 * (0.65 + 0.35 * pulse)))
            p.setPen(QPen(glow_c, 5.0))
            p.drawLine(QPointF(ix + 3.0, ly), QPointF(vw - 6.0, ly))

            # Razor-crisp bright insertion line
            p.setPen(QPen(accent, 2.2))
            p.drawLine(QPointF(ix + 3.0, ly), QPointF(vw - 6.0, ly))

            # Iconic circular glowing anchor dot on left edge showing exact nesting depth!
            p.setBrush(QBrush(QColor("#FFFFFF")))
            p.setPen(QPen(accent, 2.2))
            p.drawEllipse(QPointF(ix + 3.0, ly), 4.2, 4.2)

            # If outdenting to root, draw subtle dashed guide at root left margin
            if mode.startswith("outdent"):
                p.setPen(QPen(QColor("#60A5FA"), 1.2, Qt.PenStyle.DashLine))
                p.drawLine(QPointF(6.0, max(2.0, ly - 16.0)), QPointF(6.0, ly + 16.0))

            if lbl:
                fm = p.fontMetrics()
                pw = fm.horizontalAdvance(lbl) + 12.0
                ph = 16.0
                py_b = max(2.0, min(float(self.viewport().height()) - ph - 2.0, ly - ph * 0.5))
                pr = QRectF(max(ix + 16.0, vw - pw - 14.0), py_b, pw, ph)
                p.setPen(QPen(accent, 1.0))
                p.setBrush(QBrush(QColor("#0F172A")))
                p.drawRect(pr)
                p.setPen(QColor("#E0F2FE"))
                p.drawText(pr, Qt.AlignmentFlag.AlignCenter, lbl)
        p.end()

    def dropEvent(self, event) -> None:
        preview = self._compute_drop_preview(event.position().toPoint())
        self._clear_drag_hover()
        if event.mimeData().hasUrls():
            for u in event.mimeData().urls():
                if u.isLocalFile():
                    self._state.import_media_file(u.toLocalFile())
            event.acceptProposedAction()
            return
        dragged = self.currentItem()
        if dragged is None:
            event.ignore()
            return
        # Handle drag-and-drop reordering of Vector <Shapes> in the tree
        shape_pair = dragged.data(0, Qt.ItemDataRole.UserRole + 3)
        if isinstance(shape_pair, tuple) and len(shape_pair) == 2:
            src_lid, src_pidx = str(shape_pair[0]), int(shape_pair[1])
            target = preview["target"]
            if target is None:
                event.ignore()
                return
            tgt_shape = target.data(0, Qt.ItemDataRole.UserRole + 3)
            if isinstance(tgt_shape, tuple) and len(tgt_shape) == 2:
                tgt_lid, tgt_pidx = str(tgt_shape[0]), int(tgt_shape[1])
                pos_str = "below" if "below" in preview["mode"] else "above"
                ok_s = self._state.move_vector_path(src_lid, src_pidx, tgt_lid, tgt_pidx, pos_str)
            else:
                tgt_lid = target.data(0, Qt.ItemDataRole.UserRole)
                if not tgt_lid:
                    event.ignore()
                    return
                ok_s = self._state.move_vector_path(src_lid, src_pidx, str(tgt_lid), None, "above")
            log_action("Shape Drag & Drop", ok_s, f"shape=({src_lid},{src_pidx})")
            if ok_s:
                event.accept()
            else:
                event.ignore()
            return
        layer_id = dragged.data(0, Qt.ItemDataRole.UserRole)
        if not layer_id or preview["mode"] == "invalid":
            event.ignore()
            return
        target = preview["target"]
        target_id = preview["target_id"]
        mode = preview["mode"]
        if mode == "bind_bone" and target is not None:
            bone_info = target.data(0, Qt.ItemDataRole.UserRole + 1)
            bone_layer_id, bone_id = bone_info
            ok_bind = self._state.bind_layer_to_specific_bone(layer_id, str(bone_layer_id), str(bone_id))
            log_action("Drop Layer on Bone", ok_bind, f"layer={layer_id} -> bone={bone_id}")
            if ok_bind:
                event.accept()
                return
            event.ignore()
            return

        if mode == "root_bottom" or target is None:
            ok = self._state.move_layer_into(layer_id, None, at_bottom=True)
            pos_lbl = "root_bottom"
        elif mode in ("outdent_above", "outdent_below"):
            top_parent = target
            while top_parent.parent() is not None:
                top_parent = top_parent.parent()
            top_id = top_parent.data(0, Qt.ItemDataRole.UserRole)
            if top_id:
                ok = self._state.move_layer_relative(
                    layer_id, str(top_id),
                    "above" if mode == "outdent_above" else "below",
                )
                pos_lbl = "outdent"
            else:
                ok = self._state.move_layer_into(layer_id, None, at_bottom=True)
                pos_lbl = "root_bottom"
        elif mode == "above" and target_id:
            ok = self._state.move_layer_relative(layer_id, str(target_id), "above")
            pos_lbl = "above"
        elif mode == "below" and target_id:
            ok = self._state.move_layer_relative(layer_id, str(target_id), "below")
            pos_lbl = "below"
        elif mode == "into" and target_id:
            ok = self._state.move_layer_relative(layer_id, str(target_id), "into")
            pos_lbl = "into"
        else:
            ok = self._state.move_layer_into(layer_id, None)
            pos_lbl = "root"

        log_action("Layer Drag & Drop", ok, f"layer={layer_id} -> target={target_id} ({pos_lbl})")
        if ok:
            event.accept()
        else:
            event.ignore()
