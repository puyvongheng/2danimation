from __future__ import annotations

import math
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QCursor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

from src.core.model.types import ToolType

_ICONS_DIR = Path(__file__).resolve().parents[2] / "assets" / "icons"
_RESOURCES_DIR = Path(__file__).resolve().parents[2] / "assets" / "Resources"
_RESOURCES_ICON_DIRS: tuple[Path, ...] = (
    _RESOURCES_DIR / "Support" / "Scripts" / "Tool",
    _RESOURCES_DIR / "Support" / "Scripts" / "Tool_pro",
    _RESOURCES_DIR / "Images" / "playback",
    _RESOURCES_DIR / "Images" / "ScriptResources",
    _RESOURCES_DIR / "Images" / "lib_moho",
    _RESOURCES_DIR / "Images" / "timeline",
    _RESOURCES_DIR / "Images" / "display",
    _RESOURCES_DIR / "Icons",
)
_ICON_CACHE: dict[str, QIcon] = {}

_TOOL_MOHO_MAP: dict[ToolType, str] = {
    ToolType.SELECT: "lm_select_points",
    ToolType.TRANSFORM_POINTS: "lm_transform_points",
    ToolType.TRANSFORM: "lm_transform_layer",
    ToolType.PEN: "lm_add_point",
    ToolType.CURVATURE: "lm_curvature",
    ToolType.BRUSH: "lm_freehand",
    ToolType.DRAW_SHAPE: "lm_shape",
    ToolType.BLOB_BRUSH: "lm_brush",
    ToolType.SCATTER_BRUSH: "lm_scatter_brush",
    ToolType.ERASER: "lm_eraser",
    ToolType.POINT_REDUCTION: "lm_pointreduction",
    ToolType.DELETE_EDGE: "lm_delete_edge",
    ToolType.MAGNET: "lm_magnet",
    ToolType.PERSPECTIVE_POINTS: "lm_perspective_points",
    ToolType.SHEAR_POINTS: "lm_shear_points",
    ToolType.BEND_POINTS: "lm_bend_points",
    ToolType.NOISE: "lm_noise",
    ToolType.TEXT: "lm_insert_text",
    ToolType.SELECT_SHAPE: "lm_select_shape",
    ToolType.PAINT_BUCKET: "lm_paint_bucket",
    ToolType.CREATE_SHAPE: "lm_create_shape",
    ToolType.DELETE_SHAPE: "lm_delete_shape",
    ToolType.EYEDROPPER: "lm_eyedropper",
    ToolType.LINE_WIDTH: "lm_line_width",
    ToolType.HIDE_EDGE: "lm_hide_edge",
    ToolType.STROKE_EXPOSURE: "lm_curve_exposure",
    ToolType.CURVE_PROFILE: "lm_curve_profile",
    ToolType.COLOR_POINTS: "lm_colorpoints",
    ToolType.RECTANGLE: "rectangle",
    ToolType.ELLIPSE: "oval",
    ToolType.ADD_BONE: "lm_add_bone",
    ToolType.SKETCH_BONES: "lm_sketch_bones",
    ToolType.SELECT_BONE: "lm_select_bone",
    ToolType.REPARENT_BONE: "lm_reparent_bone",
    ToolType.BONE_STRENGTH: "lm_bone_strength",
    ToolType.OFFSET_BONE: "lm_offset_bone",
    ToolType.BIND_POINTS: "lm_bind_layer",
    ToolType.POSE_BONE: "lm_transform_bone",
    ToolType.IK_POSE: "lm_manipulate_bones",
    ToolType.FORCE: "lm_force",
    ToolType.CAMERA: "lm_track_camera",
    ToolType.ZOOM_CAMERA: "lm_zoom_camera",
    ToolType.ROLL_CAMERA: "lm_roll_camera",
    ToolType.PANTILT_CAMERA: "lm_pantilt_camera",
    ToolType.HAND: "lm_pan_workspace",
    ToolType.ZOOM_WORKSPACE: "lm_zoom_workspace",
    ToolType.ROTATE_WORKSPACE: "lm_rotate_workspace",
    ToolType.ORBIT_WORKSPACE: "lm_orbit_workspace",
    ToolType.SET_ORIGIN: "lm_set_origin",
    ToolType.ROTATE_LAYER_XY: "lm_rotate_layer_xy",
    ToolType.SHEAR_LAYER: "lm_shear_layer",
    ToolType.FOLLOW_PATH: "lm_follow_curve",
}

_ACTION_MOHO_MAP: dict[str, str] = {
    "bind": "lm_bind_layer",
    "follow_path": "lm_follow_curve",
    "zoom_in": "lm_zoom_workspace",
    "layer_switch": "lm_switch_layer",
    "play": "play",
    "pause": "stop",
    "skip_forward": "forward",
    "vitruvian_bones": "lm_bone_groups",
    "bone_physics": "lm_bone_physics",
    "bone_force": "lm_force",
}

_TOOL_PNG_MAP: dict[ToolType, str] = {
    ToolType.SELECT: "select_point",
    ToolType.TRANSFORM: "transform_points",
    ToolType.PEN: "vector_draw",
    ToolType.BRUSH: "liquid_shape",
    ToolType.RECTANGLE: "rectangle",
    ToolType.ELLIPSE: "ellipse",
    ToolType.SELECT_BONE: "select_bone",
    ToolType.REPARENT_BONE: "reparent_bone",
    ToolType.BONE_STRENGTH: "bone_strength",
    ToolType.OFFSET_BONE: "offset_bone",
    ToolType.ADD_BONE: "add_bone",
    ToolType.POSE_BONE: "transform_bone",
    ToolType.IK_POSE: "manipulate_bone",
    ToolType.SKETCH_BONES: "offset_bone",
    ToolType.SET_ORIGIN: "pin_bone",
    ToolType.MAGNET: "bone_strength",
    ToolType.CAMERA: "camera",
    ToolType.HAND: "hand",
}

_ACTION_PNG_MAP: dict[str, str] = {
    "bind": "reparent_bone",
    "fill": "fill",
    "stroke": "stroke",
    "zoom_in": "zoom_in",
    "zoom_out": "zoom_out",
    "fit": "fit",
    "layer_vector": "layer_vector",
    "layer_group": "layer_folder",
    "wrap_group": "layer_folder",
    "layer_switch": "switch_layer",
    "up": "up",
    "down": "down",
    "dup": "dup",
    "del": "del",
    "flip_layer": "flip_layer",
    "play": "play",
    "pause": "pause",
    "skip_forward": "skip_forward",
    "loop": "loop",
    "preview": "preview_image",
    "extrude_3d": "extrude_3d",
    "auto_lip_sync": "auto_lip_sync",
    "follow_path": "follow_path",
}


def clear_icon_cache() -> None:
    _ICON_CACHE.clear()
    try:
        from src.ui.modern_icons import clear_modern_icon_cache
        clear_modern_icon_cache()
    except Exception:
        pass
    try:
        from src.ui.components.layer_tree import clear_layer_icon_caches
        clear_layer_icon_caches()
    except Exception:
        pass


def _adapt_icon_pixmap(pm: QPixmap, light: bool) -> QPixmap:
    """Adapt monochrome strokes of Moho/app PNG icons so all strokes are uniform dark (light mode) or crisp white (dark mode)."""
    from PySide6.QtGui import QImage
    import numpy as np
    img = pm.toImage().convertToFormat(QImage.Format.Format_ARGB32)
    w, h = img.width(), img.height()
    ptr = img.bits()
    arr = np.frombuffer(ptr, dtype=np.uint8).reshape((h, w, 4)).copy()
    b, g, r, a = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2], arr[:, :, 3]
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    neutral = (a > 8) & ((mx - mn) <= 50)
    if light:
        mask = neutral & (mn >= 160)
        if np.any(mask):
            arr[mask, 0] = np.clip(275 - b[mask].astype(np.int16), 28, 75).astype(np.uint8)
            arr[mask, 1] = np.clip(275 - g[mask].astype(np.int16), 28, 75).astype(np.uint8)
            arr[mask, 2] = np.clip(275 - r[mask].astype(np.int16), 28, 75).astype(np.uint8)
    else:
        # In dark mode, convert dark/black neutral strokes to crisp white so icons are uniformly white
        mask = neutral & (mx < 175)
        if np.any(mask):
            arr[mask, 0] = 242  # B
            arr[mask, 1] = 238  # G
            arr[mask, 2] = 234  # R
    out = QImage(arr.data, w, h, w * 4, QImage.Format.Format_ARGB32).copy()
    return QPixmap.fromImage(out)


def _tint_light_icon_pixmap(pm: QPixmap) -> QPixmap:
    return _adapt_icon_pixmap(pm, light=True)


def _find_icon_path(name: str, search_resources: bool = False) -> Path | None:
    if search_resources:
        for directory in _RESOURCES_ICON_DIRS:
            for suffix in ("@2x.png", ".png"):
                p = directory / f"{name}{suffix}"
                if p.is_file():
                    return p
    p = _ICONS_DIR / f"{name}.png"
    return p if p.is_file() else None


def _load_png_icon(name: str, search_resources: bool = False) -> QIcon | None:
    """Load and cache a PNG icon, dynamically adapting light/dark contrast to active theme."""
    from src.ui.theme import is_light_mode
    light = is_light_mode()
    cache_key = f"{'light:' if light else 'dark:'}{'res:' if search_resources else ''}{name}"
    if cache_key in _ICON_CACHE:
        return _ICON_CACHE[cache_key]
    path = _find_icon_path(name, search_resources=search_resources)
    if path is None:
        return None
    pm = QPixmap(str(path))
    if pm.isNull():
        return None
    if search_resources:
        adapted = _adapt_icon_pixmap(pm, light=light)
        icon = QIcon()
        icon.addPixmap(adapted, QIcon.Mode.Normal, QIcon.State.Off)
        icon.addPixmap(pm if light else adapted, QIcon.Mode.Normal, QIcon.State.On)
        icon.addPixmap(adapted, QIcon.Mode.Active, QIcon.State.Off)
        icon.addPixmap(pm if light else adapted, QIcon.Mode.Active, QIcon.State.On)
    else:
        icon = QIcon(pm)
    _ICON_CACHE[cache_key] = icon
    return icon


def _make_canvas(size: int = 20) -> tuple[QPixmap, QPainter]:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    return pm, p


_CURSOR_CACHE: dict[ToolType, QCursor] = {}

_BOTTOM_LEFT_HOTSPOT_TOOLS = {
    ToolType.EYEDROPPER,
    ToolType.PAINT_BUCKET,
    ToolType.PEN,
    ToolType.BRUSH,
    ToolType.BLOB_BRUSH,
    ToolType.ERASER,
}


def make_move_cursor(dpr: float = 1.0) -> QCursor:
    """Crisp custom Move cursor: solid center dot with 4 open chevron arrows (Up/Down/Left/Right)."""
    dpr = max(1.0, float(dpr))
    ckey = ("__custom_move__", round(dpr, 2))
    cached = _CURSOR_CACHE.get(ckey)  # type: ignore[arg-type]
    if cached is not None:
        return cached

    logical = 20
    phys = max(1, int(round(logical * dpr)))
    pm = QPixmap(phys, phys)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    cx = logical * 0.5
    cy = logical * 0.5

    def _draw_shape(stroke_col: QColor, line_w: float, dot_r: float) -> None:
        pen = QPen(stroke_col, line_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        r0, r1, wing, back = 3.8, 8.5, 2.7, 5.8
        # Up
        p.drawLine(QPointF(cx, cy - r0), QPointF(cx, cy - r1))
        p.drawLine(QPointF(cx - wing, cy - back), QPointF(cx, cy - r1))
        p.drawLine(QPointF(cx + wing, cy - back), QPointF(cx, cy - r1))
        # Down
        p.drawLine(QPointF(cx, cy + r0), QPointF(cx, cy + r1))
        p.drawLine(QPointF(cx - wing, cy + back), QPointF(cx, cy + r1))
        p.drawLine(QPointF(cx + wing, cy + back), QPointF(cx, cy + r1))
        # Left
        p.drawLine(QPointF(cx - r0, cy), QPointF(cx - r1, cy))
        p.drawLine(QPointF(cx - back, cy - wing), QPointF(cx - r1, cy))
        p.drawLine(QPointF(cx - back, cy + wing), QPointF(cx - r1, cy))
        # Right
        p.drawLine(QPointF(cx + r0, cy), QPointF(cx + r1, cy))
        p.drawLine(QPointF(cx + back, cy - wing), QPointF(cx + r1, cy))
        p.drawLine(QPointF(cx + back, cy + wing), QPointF(cx + r1, cy))
        # Solid center dot
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(stroke_col)
        p.drawEllipse(QPointF(cx, cy), dot_r, dot_r)

    _draw_shape(QColor("#FFFFFF"), 3.0, 3.0)
    _draw_shape(QColor("#111827"), 1.45, 2.15)
    p.end()

    cur = QCursor(pm, logical // 2, logical // 2)
    _CURSOR_CACHE[ckey] = cur  # type: ignore[index]
    return cur


def make_rotate_cursor(dpr: float = 1.0) -> QCursor:
    """Crisp custom Rotate cursor: 270-degree circular arc with solid right-pointing arrowhead at 12 o'clock."""
    dpr = max(1.0, float(dpr))
    ckey = ("__custom_rotate__", round(dpr, 2))
    cached = _CURSOR_CACHE.get(ckey)  # type: ignore[arg-type]
    if cached is not None:
        return cached

    logical = 20
    phys = max(1, int(round(logical * dpr)))
    pm = QPixmap(phys, phys)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    cx = logical * 0.5
    cy = logical * 0.5 + 0.6
    r = 6.2
    arc_rect = QRectF(cx - r, cy - r, r * 2.0, r * 2.0)

    # Solid triangular arrowhead at top (12 o'clock) pointing right
    head = QPolygonF([
        QPointF(cx - 0.6, cy - r - 2.9),
        QPointF(cx + 3.6, cy - r),
        QPointF(cx - 0.6, cy - r + 2.9),
    ])

    # White outer halo for visibility on dark & light backgrounds
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor("#FFFFFF"), 3.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
    p.drawArc(arc_rect, 90 * 16, 270 * 16)
    p.setPen(QPen(QColor("#FFFFFF"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(QColor("#FFFFFF"))
    p.drawPolygon(head)

    # Crisp dark arc + arrowhead
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor("#111827"), 1.75, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
    p.drawArc(arc_rect, 90 * 16, 270 * 16)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#111827"))
    p.drawPolygon(head)
    p.end()

    cur = QCursor(pm, logical // 2, logical // 2)
    _CURSOR_CACHE[ckey] = cur  # type: ignore[index]
    return cur


def make_tool_cursor(tool: ToolType) -> QCursor:
    """Return a Moho-style tool cursor from assets/Resources (*_cursor.png) or tool icon."""
    if tool in _CURSOR_CACHE:
        return _CURSOR_CACHE[tool]
    if tool == ToolType.PUPPET_WARP:
        # Photoshop-style crisp pushpin + '+' cursor with hotspot at needle tip
        pm_p = QPixmap(24, 24)
        pm_p.fill(Qt.GlobalColor.transparent)
        cp = QPainter(pm_p)
        cp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        # Needle down-left to (4, 20)
        cp.setPen(QPen(QColor("#FFFFFF"), 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        cp.drawLine(QPointF(10.5, 13.5), QPointF(4.0, 20.0))
        cp.setPen(QPen(QColor("#0F172A"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        cp.drawLine(QPointF(10.5, 13.5), QPointF(4.0, 20.0))
        # Tilted pushpin head + collar
        pin_poly = QPolygonF([
            QPointF(13.5, 4.5),
            QPointF(19.5, 10.5),
            QPointF(16.0, 12.2),
            QPointF(14.5, 16.0),
            QPointF(8.0, 9.5),
            QPointF(11.8, 8.0),
        ])
        cp.setPen(QPen(QColor("#FFFFFF"), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        cp.setBrush(QColor("#FFFFFF"))
        cp.drawPolygon(pin_poly)
        cp.setPen(QPen(QColor("#0F172A"), 1.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        cp.setBrush(QColor("#0F172A"))
        cp.drawPolygon(pin_poly)
        # Small '+' indicator
        cp.setPen(QPen(QColor("#FFFFFF"), 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        cp.drawLine(QPointF(17.5, 15.0), QPointF(17.5, 20.0))
        cp.drawLine(QPointF(15.0, 17.5), QPointF(20.0, 17.5))
        cp.setPen(QPen(QColor("#0F172A"), 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        cp.drawLine(QPointF(17.5, 15.0), QPointF(17.5, 20.0))
        cp.drawLine(QPointF(15.0, 17.5), QPointF(20.0, 17.5))
        cp.end()
        cur = QCursor(pm_p, 4, 20)
        _CURSOR_CACHE[tool] = cur
        return cur
    if tool == ToolType.TRANSFORM_POINTS:
        cur = make_move_cursor(1.0)
        _CURSOR_CACHE[tool] = cur
        return cur
    if tool == ToolType.HAND:
        cur = QCursor(Qt.CursorShape.OpenHandCursor)
        _CURSOR_CACHE[tool] = cur
        return cur
    if tool in (
        ToolType.DRAW_SHAPE,
        ToolType.RECTANGLE,
        ToolType.ELLIPSE,
        ToolType.PEN,
        ToolType.BRUSH,
        ToolType.BLOB_BRUSH,
        ToolType.ERASER,
        ToolType.ADD_BONE,
        ToolType.SKETCH_BONES,
        ToolType.SET_ORIGIN,
    ):
        pm_c = QPixmap(24, 24)
        pm_c.fill(Qt.GlobalColor.transparent)
        cp = QPainter(pm_c)
        cp.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        # High-contrast crosshair visible on both white and dark canvases
        cp.setPen(QPen(QColor("#0F172A"), 3.0))
        cp.drawLine(12, 3, 12, 9)
        cp.drawLine(12, 15, 12, 21)
        cp.drawLine(3, 12, 9, 12)
        cp.drawLine(15, 12, 21, 12)
        cp.setPen(QPen(QColor("#FFFFFF"), 1.2))
        cp.drawLine(12, 3, 12, 9)
        cp.drawLine(12, 15, 12, 21)
        cp.drawLine(3, 12, 9, 12)
        cp.drawLine(15, 12, 21, 12)
        cp.setPen(Qt.PenStyle.NoPen)
        cp.setBrush(QBrush(QColor("#38BDF8")))
        cp.drawRect(11, 11, 2, 2)
        cp.end()
        cur = QCursor(pm_c, 12, 12)
        _CURSOR_CACHE[tool] = cur
        return cur
    moho_base = _TOOL_MOHO_MAP.get(tool)
    pm: QPixmap | None = None
    if moho_base:
        p = _find_icon_path(f"{moho_base}_cursor", search_resources=True)
        if p is not None:
            raw_pm = QPixmap(str(p))
            if not raw_pm.isNull():
                pm = raw_pm.scaled(24, 24, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    if pm is None and tool in (
        ToolType.EYEDROPPER, ToolType.PAINT_BUCKET, ToolType.PEN, ToolType.BRUSH,
        ToolType.BLOB_BRUSH, ToolType.ERASER, ToolType.DRAW_SHAPE, ToolType.RECTANGLE,
        ToolType.ELLIPSE, ToolType.ADD_BONE, ToolType.SKETCH_BONES, ToolType.SET_ORIGIN,
    ):
        pm = make_tool_icon(tool).pixmap(22, 22)
    if pm is not None and not pm.isNull():
        if tool in _BOTTOM_LEFT_HOTSPOT_TOOLS:
            hx, hy = 2, max(0, pm.height() - 3)
        elif tool in (ToolType.SELECT, ToolType.SELECT_BONE, ToolType.SELECT_SHAPE, ToolType.TRANSFORM, ToolType.TRANSFORM_POINTS):
            hx, hy = 3, 3
        else:
            hx, hy = pm.width() // 2, pm.height() // 2
        cur = QCursor(pm, hx, hy)
    else:
        cur = QCursor(Qt.CursorShape.ArrowCursor)
    _CURSOR_CACHE[tool] = cur
    return cur


def make_tool_icon(tool: ToolType) -> QIcon:
    """Return a crisp 2x HiDPI Lucide/Figma-style vector tool icon, with PNG/vector fallback."""
    try:
        from src.ui.modern_tool_icons import make_modern_tool_icon
        return make_modern_tool_icon(tool)
    except Exception:
        pass
    moho_name = _TOOL_MOHO_MAP.get(tool)
    if moho_name:
        cached = _load_png_icon(moho_name, search_resources=True)
        if cached is not None:
            return cached
    png_name = _TOOL_PNG_MAP.get(tool)
    if png_name:
        cached = _load_png_icon(png_name)
        if cached is not None:
            return cached

    pm, p = _make_canvas(24)
    from src.ui.theme import is_light_mode
    fg = QColor("#1E293B" if is_light_mode() else "#E6EDF3")
    accent = QColor("#2563EB" if is_light_mode() else "#60A5FA")
    amber = QColor("#D97706" if is_light_mode() else "#FFB74D")
    p.setPen(QPen(fg, 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))

    if tool == ToolType.SELECT:
        poly = QPolygonF([
            QPointF(5, 3), QPointF(5, 16), QPointF(8.5, 12.5),
            QPointF(11.5, 17), QPointF(13.5, 16), QPointF(10.5, 11.5),
            QPointF(15, 11.5),
        ])
        p.setBrush(QBrush(fg))
        p.drawPolygon(poly)

    elif tool == ToolType.SCATTER_BRUSH:
        # Curved brush trail with scattered grass/sparkle shapes along it
        trail = QPainterPath(QPointF(4, 18))
        trail.quadTo(QPointF(11, 13), QPointF(19, 6))
        p.setPen(QPen(fg, 1.5, Qt.PenStyle.DashLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(trail)
        p.setPen(QPen(QColor("#84CC16"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for bx, by, ang in ((6.0, 15.0, -35.0), (11.5, 11.0, 15.0), (16.5, 7.5, -20.0)):
            p.save()
            p.translate(bx, by)
            p.rotate(ang)
            p.drawLine(QPointF(0.0, 2.5), QPointF(0.0, -2.5))
            p.drawLine(QPointF(0.0, 0.5), QPointF(-2.0, -1.8))
            p.drawLine(QPointF(0.0, 0.5), QPointF(2.0, -1.5))
            p.restore()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor("#38BDF8")))
        for sx, sy in ((5.5, 9.0), (14.5, 16.5), (19.0, 12.5)):
            p.drawEllipse(QPointF(sx, sy), 1.4, 1.4)

    elif tool == ToolType.MOTION_PATH:
        path = QPainterPath(QPointF(4, 18))
        path.quadTo(QPointF(12, 3), QPointF(20, 14))
        p.setPen(QPen(QColor("#84CC16"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        p.setPen(QPen(fg, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for cx, cy in ((8.5, 11.5), (15.5, 10.5)):
            p.drawLine(QPointF(cx - 1.5, cy - 1.5), QPointF(cx + 1.5, cy + 1.5))
            p.drawLine(QPointF(cx - 1.5, cy + 1.5), QPointF(cx + 1.5, cy - 1.5))
        p.setPen(QPen(QColor("#111827"), 1.2))
        p.setBrush(QBrush(QColor("#A3E635")))
        p.drawEllipse(QPointF(4, 18), 2.4, 2.4)
        p.setBrush(QBrush(QColor("#FFFFFF")))
        p.drawEllipse(QPointF(20, 14), 2.4, 2.4)

    elif tool == ToolType.MOTION_ADD_POINT:
        path = QPainterPath(QPointF(3, 18))
        path.quadTo(QPointF(11, 5), QPointF(20, 14))
        p.setPen(QPen(QColor("#84CC16"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        p.setPen(QPen(QColor("#111827"), 1.2))
        p.setBrush(QBrush(QColor("#FFFFFF")))
        p.drawEllipse(QPointF(11.5, 10.5), 3.0, 3.0)
        p.setPen(QPen(accent, 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(17.5, 3.5), QPointF(17.5, 8.5))
        p.drawLine(QPointF(15.0, 6.0), QPointF(20.0, 6.0))

    elif tool == ToolType.MOTION_SPACING:
        # Curved green motion path with dense ticks at start & wide ticks at end + cyan slide arrows
        path = QPainterPath(QPointF(3, 19))
        path.quadTo(QPointF(10, 4), QPointF(21, 13))
        p.setPen(QPen(QColor("#84CC16"), 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        # Dense 'x' ticks near start, spaced near end
        p.setPen(QPen(QColor("#FFFFFF"), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for t_s in (0.14, 0.25, 0.39, 0.62, 0.88):
            pt = path.pointAtPercent(t_s)
            p.drawLine(QPointF(pt.x() - 1.6, pt.y() - 1.6), QPointF(pt.x() + 1.6, pt.y() + 1.6))
            p.drawLine(QPointF(pt.x() + 1.6, pt.y() - 1.6), QPointF(pt.x() - 1.6, pt.y() + 1.6))
        # Cyan horizontal slide arrows at bottom
        p.setPen(QPen(QColor("#38BDF8"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawLine(QPointF(8.0, 19.5), QPointF(19.5, 19.5))
        p.drawLine(QPointF(10.5, 17.5), QPointF(8.0, 19.5))
        p.drawLine(QPointF(10.5, 21.5), QPointF(8.0, 19.5))
        p.drawLine(QPointF(17.0, 17.5), QPointF(19.5, 19.5))
        p.drawLine(QPointF(17.0, 21.5), QPointF(19.5, 19.5))

    elif tool == ToolType.AUDIO_VISUALIZER:
        p.setPen(QPen(QColor("#38BDF8"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawEllipse(QPointF(12, 12), 5.0, 5.0)
        p.setPen(QPen(fg, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for i in range(12):
            ang = (2.0 * math.pi * i) / 12.0
            ca, sa = math.cos(ang), math.sin(ang)
            r1 = 7.5 + (2.5 if i % 2 == 0 else 1.0)
            p.drawLine(QPointF(12 + ca * 5.2, 12 + sa * 5.2), QPointF(12 + ca * r1, 12 + sa * r1))

    elif tool == ToolType.TRANSFORM:
        p.setPen(QPen(accent, 1.6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(QRectF(4, 4, 12, 12))
        p.setBrush(QBrush(QColor("#FFFFFF")))
        for hx, hy in [(4, 4), (16, 4), (4, 16), (16, 16)]:
            p.drawRect(QRectF(hx - 1.8, hy - 1.8, 3.6, 3.6))

    elif tool == ToolType.PEN:
        path = QPainterPath()
        path.moveTo(10, 3)
        path.lineTo(15, 11)
        path.lineTo(12, 16)
        path.lineTo(8, 16)
        path.lineTo(5, 11)
        path.closeSubpath()
        p.setBrush(QBrush(accent))
        p.drawPath(path)
        p.drawLine(10, 3, 10, 10)

    elif tool == ToolType.BRUSH:
        path = QPainterPath()
        path.moveTo(4, 15)
        path.cubicTo(6, 7, 13, 12, 16, 4)
        p.setPen(QPen(accent, 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)

    elif tool == ToolType.RECTANGLE:
        p.setBrush(QBrush(QColor(96, 165, 250, 70)))
        p.drawRoundedRect(QRectF(3.5, 4.5, 13, 11), 1.5, 1.5)

    elif tool == ToolType.ELLIPSE:
        p.setBrush(QBrush(QColor(96, 165, 250, 70)))
        p.drawEllipse(QRectF(3.5, 4.5, 13, 11))

    elif tool == ToolType.ADD_BONE:
        p.setPen(QPen(amber, 1.8))
        p.setBrush(QBrush(QColor(255, 183, 77, 100)))
        poly = QPolygonF([QPointF(4, 16), QPointF(6, 10), QPointF(15, 5), QPointF(10, 14)])
        p.drawPolygon(poly)
        p.setPen(QPen(QColor("#81C784"), 2.0))
        p.drawLine(14, 14, 18, 14)
        p.drawLine(16, 12, 16, 16)

    elif tool == ToolType.SELECT_BONE:
        p.setPen(QPen(amber, 1.8))
        p.setBrush(QBrush(QColor(255, 183, 77, 110)))
        poly = QPolygonF([QPointF(4, 16), QPointF(6, 10), QPointF(15, 5), QPointF(10, 14)])
        p.drawPolygon(poly)
        ptr = QPolygonF([QPointF(12, 11), QPointF(12, 18), QPointF(14.5, 16), QPointF(17.5, 16)])
        p.setPen(QPen(fg, 1.3))
        p.setBrush(QBrush(fg))
        p.drawPolygon(ptr)

    elif tool == ToolType.POSE_BONE:
        p.setPen(QPen(amber, 1.8))
        p.setBrush(QBrush(QColor(255, 183, 77, 110)))
        poly = QPolygonF([QPointF(4, 16), QPointF(6, 10), QPointF(15, 5), QPointF(10, 14)])
        p.drawPolygon(poly)
        p.setPen(QPen(accent, 1.6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(2, 2, 11, 11), 30 * 16, 150 * 16)

    elif tool == ToolType.IK_POSE:
        p.setPen(QPen(amber, 2.0))
        p.drawLine(4, 16, 9, 8)
        p.drawLine(9, 8, 16, 5)
        p.setPen(QPen(QColor("#FF5252"), 1.6))
        p.setBrush(QBrush(QColor("#FF5252")))
        p.drawEllipse(QPointF(16, 5), 2.5, 2.5)

    elif tool == ToolType.LIGHT:
        # Glowing spotlight / bulb icon
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(251, 191, 36, 65))
        p.drawEllipse(QPointF(10, 9), 8.0, 8.0)
        p.setPen(QPen(amber, 1.6))
        p.setBrush(QBrush(QColor("#FDE68A")))
        p.drawEllipse(QPointF(10, 8), 4.5, 4.5)
        p.setPen(QPen(fg, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(8, 14, 12, 14)
        p.drawLine(8.5, 16.5, 11.5, 16.5)

    elif tool == ToolType.CAMERA:
        p.setBrush(QBrush(QColor(186, 104, 200, 90)))
        p.drawRoundedRect(QRectF(3, 6, 10, 8), 1.5, 1.5)
        cam_lens = QPolygonF([QPointF(13, 9), QPointF(17, 6.5), QPointF(17, 13.5), QPointF(13, 11)])
        p.drawPolygon(cam_lens)

    elif tool == ToolType.HAND:
        p.setPen(QPen(fg, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(QColor(230, 237, 243, 65)))
        hand_poly = QPolygonF([
            QPointF(6.5, 16.5),
            QPointF(5.0, 12.5),
            QPointF(3.5, 9.8),
            QPointF(4.8, 9.0),
            QPointF(6.5, 11.2),
            QPointF(6.5, 5.2),
            QPointF(8.1, 5.2),
            QPointF(8.1, 9.5),
            QPointF(8.8, 3.8),
            QPointF(10.5, 3.8),
            QPointF(10.5, 9.5),
            QPointF(11.3, 4.4),
            QPointF(12.9, 4.4),
            QPointF(12.9, 10.0),
            QPointF(13.7, 6.4),
            QPointF(15.2, 6.8),
            QPointF(14.5, 13.2),
            QPointF(12.8, 16.5),
        ])
        p.drawPolygon(hand_poly)

    elif tool == ToolType.TRANSFORM_POINTS:
        p.setPen(QPen(accent, 1.6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(QRectF(4, 4, 14, 14))
        p.setBrush(QBrush(QColor("#FFFFFF")))
        for hx, hy in [(4, 4), (18, 4), (4, 18), (18, 18)]:
            p.drawRect(QRectF(hx - 1.8, hy - 1.8, 3.6, 3.6))

    elif tool == ToolType.CURVATURE:
        path = QPainterPath()
        path.moveTo(4, 16)
        path.quadTo(11, 4, 19, 16)
        p.setPen(QPen(accent, 1.9))
        p.drawPath(path)
        p.setBrush(QBrush(amber))
        p.setPen(QPen(fg, 1.1))
        p.drawEllipse(QPointF(11, 9.5), 2.5, 2.5)

    elif tool == ToolType.DRAW_SHAPE:
        p.setPen(QPen(accent, 1.7))
        p.setBrush(QBrush(QColor(96, 165, 250, 75)))
        p.drawRect(QRectF(4, 5, 10, 10))
        p.setBrush(QBrush(QColor(255, 183, 77, 130)))
        p.setPen(QPen(amber, 1.6))
        p.drawEllipse(QRectF(9, 9, 10, 10))

    elif tool == ToolType.BLOB_BRUSH:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(accent))
        p.drawEllipse(QPointF(9, 13), 5.5, 4.5)
        p.drawEllipse(QPointF(14, 9), 4.2, 4.0)
        p.drawEllipse(QPointF(15, 14), 3.8, 3.5)

    elif tool == ToolType.ERASER:
        p.setPen(QPen(fg, 1.5))
        p.setBrush(QBrush(QColor("#F472B6")))
        poly = QPolygonF([QPointF(5, 13), QPointF(12, 5), QPointF(19, 10), QPointF(12, 18)])
        p.drawPolygon(poly)
        p.drawLine(8, 10, 14, 15)

    elif tool == ToolType.POINT_REDUCTION:
        p.setPen(QPen(accent, 1.7))
        p.drawLine(4, 14, 11, 7)
        p.drawLine(11, 7, 19, 11)
        p.setBrush(QBrush(fg))
        for px, py in [(4, 14), (19, 11)]:
            p.drawEllipse(QPointF(px, py), 2.0, 2.0)
        p.setPen(QPen(QColor("#F87171"), 1.6))
        p.drawLine(9, 5, 13, 9)
        p.drawLine(13, 5, 9, 9)

    elif tool == ToolType.DELETE_EDGE:
        p.setPen(QPen(fg, 1.6))
        p.drawLine(4, 15, 9, 11)
        p.drawLine(14, 8, 19, 5)
        p.setPen(QPen(QColor("#F87171"), 1.8))
        p.drawLine(9, 7, 14, 12)
        p.drawLine(14, 7, 9, 12)

    elif tool == ToolType.PERSPECTIVE_POINTS:
        p.setPen(QPen(accent, 1.6))
        p.setBrush(QBrush(QColor(96, 165, 250, 60)))
        poly = QPolygonF([QPointF(6, 5), QPointF(17, 7), QPointF(19, 18), QPointF(4, 16)])
        p.drawPolygon(poly)

    elif tool == ToolType.SHEAR_POINTS:
        p.setPen(QPen(accent, 1.6))
        p.setBrush(QBrush(QColor(96, 165, 250, 60)))
        poly = QPolygonF([QPointF(8, 5), QPointF(19, 5), QPointF(15, 17), QPointF(4, 17)])
        p.drawPolygon(poly)

    elif tool == ToolType.BEND_POINTS:
        path = QPainterPath()
        path.moveTo(5, 16)
        path.quadTo(11, 4, 18, 16)
        path.lineTo(15, 18)
        path.quadTo(11, 9, 8, 18)
        path.closeSubpath()
        p.setPen(QPen(accent, 1.5))
        p.setBrush(QBrush(QColor(96, 165, 250, 75)))
        p.drawPath(path)

    elif tool == ToolType.NOISE:
        path = QPainterPath()
        path.moveTo(3, 12)
        path.lineTo(7, 6)
        path.lineTo(10, 16)
        path.lineTo(14, 5)
        path.lineTo(17, 15)
        path.lineTo(20, 9)
        p.setPen(QPen(amber, 1.8))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

    elif tool == ToolType.SELECT_SHAPE:
        p.setPen(QPen(accent, 1.5))
        p.setBrush(QBrush(QColor(96, 165, 250, 90)))
        p.drawRoundedRect(QRectF(4, 5, 13, 12), 2, 2)
        ptr = QPolygonF([QPointF(12, 11), QPointF(12, 20), QPointF(15, 17.5), QPointF(19, 17.5)])
        p.setPen(QPen(fg, 1.2))
        p.setBrush(QBrush(fg))
        p.drawPolygon(ptr)

    elif tool == ToolType.PAINT_BUCKET:
        p.setPen(QPen(fg, 1.5))
        p.setBrush(QBrush(QColor("#38BDF8")))
        poly = QPolygonF([QPointF(5, 11), QPointF(12, 4), QPointF(18, 10), QPointF(11, 17)])
        p.drawPolygon(poly)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor("#38BDF8")))
        p.drawEllipse(QPointF(18, 16), 2.5, 3.2)

    elif tool == ToolType.CREATE_SHAPE:
        p.setPen(QPen(accent, 1.6))
        p.setBrush(QBrush(QColor(96, 165, 250, 75)))
        p.drawRect(QRectF(4, 6, 12, 12))
        p.setPen(QPen(amber, 2.0))
        p.drawLine(16, 4, 16, 10)
        p.drawLine(13, 7, 19, 7)

    elif tool == ToolType.EYEDROPPER:
        p.setPen(QPen(fg, 1.7))
        p.drawLine(6, 18, 14, 10)
        p.setBrush(QBrush(QColor("#F472B6")))
        p.drawEllipse(QPointF(16, 8), 3.0, 3.0)
        p.setPen(QPen(QColor("#38BDF8"), 2.0))
        p.drawPoint(5, 19)

    elif tool == ToolType.LINE_WIDTH:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(fg))
        poly = QPolygonF([QPointF(4, 13), QPointF(19, 7), QPointF(19, 16), QPointF(4, 14)])
        p.drawPolygon(poly)

    elif tool == ToolType.HIDE_EDGE:
        p.setPen(QPen(fg, 1.8, Qt.PenStyle.DashLine))
        p.drawLine(4, 16, 19, 6)
        p.setPen(QPen(QColor("#F87171"), 1.6))
        p.drawLine(9, 8, 14, 13)
        p.drawLine(14, 8, 9, 13)

    elif tool == ToolType.COLOR_POINTS:
        p.setPen(QPen(fg, 1.5))
        p.setBrush(QBrush(QColor("#F472B6")))
    elif tool == ToolType.GRADIENT:
        from PySide6.QtGui import QLinearGradient
        lg = QLinearGradient(3, 3, 21, 21)
        lg.setColorAt(0.0, QColor("#F59E0B"))
        lg.setColorAt(0.5, QColor("#EC4899"))
        lg.setColorAt(1.0, QColor("#38BDF8"))
        p.setPen(QPen(fg, 1.3))
        p.setBrush(QBrush(lg))
        p.drawRoundedRect(QRectF(3.5, 3.5, 17, 17), 3.0, 3.0)
        p.setPen(QPen(QColor("#FFFFFF"), 1.6))
        p.drawLine(QPointF(6.5, 17.5), QPointF(17.5, 6.5))
        p.setBrush(QBrush(QColor("#F59E0B")))
        p.setPen(QPen(QColor("#0F172A"), 1.0))
        p.drawEllipse(QPointF(6.5, 17.5), 2.5, 2.5)
        p.setBrush(QBrush(QColor("#38BDF8")))
        p.drawEllipse(QPointF(17.5, 6.5), 2.5, 2.5)
        p.drawEllipse(QPointF(8, 10), 3.2, 3.2)
        p.setBrush(QBrush(QColor("#38BDF8")))
        p.drawEllipse(QPointF(15, 14), 3.2, 3.2)
        p.setBrush(QBrush(amber))
        p.drawEllipse(QPointF(14, 6), 2.5, 2.5)

    elif tool == ToolType.TEXT:
        p.setPen(QPen(fg, 2.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(5, 5, 19, 5)
        p.drawLine(12, 5, 12, 19)
        p.setPen(QPen(accent, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(8.5, 19, 15.5, 19)

    elif tool == ToolType.CROP_IMAGE:
        p.setPen(QPen(fg, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(7, 4, 7, 17)
        p.drawLine(7, 17, 20, 17)
        p.setPen(QPen(accent, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(4, 7, 17, 7)
        p.drawLine(17, 7, 17, 20)

    elif tool == ToolType.IMAGE_MASK:
        p.setPen(QPen(fg, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(5, 19, 15, 9)
        p.setPen(QPen(accent, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(15, 9, 18, 6)
        p.drawPoint(12, 5)
        p.drawPoint(19, 11)
        p.drawPoint(16, 4)

    elif tool == ToolType.PANTILT_WORKSPACE:
        # 3D perspective stage frame + cyan vertical tilt arc (distinct from Camera Pan/Tilt)
        p.setPen(QPen(fg, 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        frame_poly = QPolygonF([
            QPointF(4.0, 6.5),
            QPointF(15.5, 4.5),
            QPointF(15.5, 19.5),
            QPointF(4.0, 17.5),
        ])
        p.drawPolygon(frame_poly)
        p.setPen(QPen(accent, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(QRectF(12.5, 5.0, 7.5, 14.0), -65 * 16, 130 * 16)
        # Top & bottom tiny arrowheads on the tilt arc
        p.drawLine(QPointF(18.0, 6.2), QPointF(19.8, 8.2))
        p.drawLine(QPointF(18.0, 6.2), QPointF(16.2, 8.2))
        p.drawLine(QPointF(18.0, 17.8), QPointF(19.8, 15.8))
        p.drawLine(QPointF(18.0, 17.8), QPointF(16.2, 15.8))

    elif tool == ToolType.ORBIT_CAMERA:
        # 3D Orbit ring + camera body inside
        p.setPen(QPen(accent, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(3.0, 12.0, 18.0, 8.0), 190 * 16, 160 * 16)
        p.drawArc(QRectF(3.0, 4.0, 18.0, 8.0), 15 * 16, 150 * 16)
        p.setPen(QPen(fg, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(QColor(56, 189, 248, 55)))
        p.drawRoundedRect(QRectF(6.5, 8.5, 8.0, 6.5), 1.5, 1.5)
        p.drawPolygon(QPolygonF([QPointF(14.5, 10.5), QPointF(17.8, 8.8), QPointF(17.8, 14.8), QPointF(14.5, 13.0)]))

    elif tool == ToolType.DOLLY_CAMERA:
        # Camera + Z-depth push/pull arrows
        p.setPen(QPen(fg, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(QColor(52, 211, 153, 55)))
        p.drawRoundedRect(QRectF(4.0, 5.5, 9.0, 7.0), 1.5, 1.5)
        p.drawPolygon(QPolygonF([QPointF(13.0, 7.2), QPointF(16.5, 5.5), QPointF(16.5, 12.5), QPointF(13.0, 10.8)]))
        p.setPen(QPen(QColor("#34D399"), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(6.0, 17.5), QPointF(18.5, 17.5))
        p.drawLine(QPointF(6.0, 17.5), QPointF(8.5, 15.2))
        p.drawLine(QPointF(6.0, 17.5), QPointF(8.5, 19.8))
        p.drawLine(QPointF(18.5, 17.5), QPointF(16.0, 15.2))
        p.drawLine(QPointF(18.5, 17.5), QPointF(16.0, 19.8))

    elif tool == ToolType.FOCUS_CAMERA:
        # Amber target corner brackets + centered camera
        p.setPen(QPen(QColor("#FBBF24"), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for bx, by, sx, sy in ((4, 4, 1, 1), (20, 4, -1, 1), (4, 20, 1, -1), (20, 20, -1, -1)):
            p.drawLine(QPointF(bx, by), QPointF(bx + 3.5 * sx, by))
            p.drawLine(QPointF(bx, by), QPointF(bx, by + 3.5 * sy))
        p.setPen(QPen(fg, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(QColor(251, 191, 36, 55)))
        p.drawRoundedRect(QRectF(7.0, 9.0, 7.5, 6.0), 1.3, 1.3)
        p.drawPolygon(QPolygonF([QPointF(14.5, 10.6), QPointF(17.5, 9.2), QPointF(17.5, 14.8), QPointF(14.5, 13.4)]))

    elif tool == ToolType.FLY_CAMERA:
        # 3D perspective floor grid + violet flight chevron
        p.setPen(QPen(QColor("#A78BFA"), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(4.0, 19.5), QPointF(8.5, 12.5))
        p.drawLine(QPointF(20.0, 19.5), QPointF(15.5, 12.5))
        p.drawLine(QPointF(6.0, 16.5), QPointF(18.0, 16.5))
        p.setPen(QPen(fg, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(QColor(167, 139, 250, 75)))
        p.drawPolygon(QPolygonF([QPointF(12.0, 3.5), QPointF(17.5, 12.5), QPointF(12.0, 10.2), QPointF(6.5, 12.5)]))

    elif tool == ToolType.PARTICLE_TOOL:
        p.setPen(QPen(fg, 1.6))
        p.drawRect(5, 4, 14, 16)
        p.setPen(Qt.PenStyle.NoPen)
        for px, py, pr, col in [(9, 9, 1.8, "#38BDF8"), (14, 8, 1.5, "#FBBF24"), (12, 13, 1.9, "#34D399"), (9, 16, 1.5, "#F472B6"), (15, 15, 1.7, "#60A5FA")]:
            p.setBrush(QBrush(QColor(col)))
            p.drawEllipse(QPointF(px, py), pr, pr)

    elif tool == ToolType.WIND_FIELD:
        # Sky-blue Wind Field ring + 3 flowing gust waves
        p.setPen(QPen(QColor("#38BDF8"), 1.3, Qt.PenStyle.DashLine))
        p.setBrush(QBrush(QColor(56, 189, 248, 28)))
        p.drawEllipse(QPointF(12, 12), 8.5, 8.5)
        p.setPen(QPen(QColor("#E0F2FE"), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        # Top wave + curl
        p.drawLine(QPointF(5.0, 9.0), QPointF(15.0, 9.0))
        p.drawArc(QRectF(12.5, 5.2, 4.2, 3.8), -90 * 16, 220 * 16)
        # Middle stream
        p.setPen(QPen(QColor("#38BDF8"), 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(4.0, 12.2), QPointF(19.0, 12.2))
        p.drawLine(QPointF(19.0, 12.2), QPointF(16.5, 10.2))
        p.drawLine(QPointF(19.0, 12.2), QPointF(16.5, 14.2))
        # Bottom wave + curl
        p.setPen(QPen(QColor("#7DD3FC"), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(6.0, 15.5), QPointF(14.0, 15.5))
        p.drawArc(QRectF(11.8, 15.5, 4.0, 3.6), -130 * 16, 220 * 16)

    elif tool == ToolType.SCENE3D_SELECT:
        # Isometric 3D cube + selection cursor arrow
        p.setPen(QPen(accent, 1.5))
        p.setBrush(QBrush(QColor(56, 189, 248, 70)))
        p.drawPolygon(QPolygonF([QPointF(11, 3), QPointF(19, 7), QPointF(11, 11), QPointF(3, 7)]))
        p.setBrush(QBrush(QColor(56, 189, 248, 35)))
        p.drawPolygon(QPolygonF([QPointF(3, 7), QPointF(11, 11), QPointF(11, 19), QPointF(3, 15)]))
        p.drawPolygon(QPolygonF([QPointF(19, 7), QPointF(19, 15), QPointF(11, 19), QPointF(11, 11)]))
        p.setPen(QPen(QColor("#0F172A"), 1.0))
        p.setBrush(QBrush(fg))
        p.drawPolygon(QPolygonF([QPointF(14, 11), QPointF(14, 21), QPointF(16.8, 18.4), QPointF(20.5, 18.4)]))

    elif tool == ToolType.SCENE3D_ADD_MESH:
        p.setPen(QPen(accent, 1.5))
        p.setBrush(QBrush(QColor(56, 189, 248, 75)))
        p.drawPolygon(QPolygonF([QPointF(10, 4), QPointF(17, 7.5), QPointF(10, 11), QPointF(3, 7.5)]))
        p.setBrush(QBrush(QColor(56, 189, 248, 40)))
        p.drawPolygon(QPolygonF([QPointF(3, 7.5), QPointF(10, 11), QPointF(10, 19), QPointF(3, 15.5)]))
        p.drawPolygon(QPolygonF([QPointF(17, 7.5), QPointF(17, 15.5), QPointF(10, 19), QPointF(10, 11)]))
        p.setPen(QPen(QColor("#4ADE80"), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(18, 13.5), QPointF(18, 20.5))
        p.drawLine(QPointF(14.5, 17), QPointF(21.5, 17))

    elif tool == ToolType.SCENE3D_EXTRUDE:
        # 3D extruded prism + upward push/pull arrow
        p.setPen(QPen(accent, 1.5))
        p.setBrush(QBrush(QColor(56, 189, 248, 45)))
        p.drawPolygon(QPolygonF([QPointF(4, 15), QPointF(11, 12), QPointF(19, 15), QPointF(12, 19)]))
        p.setBrush(QBrush(QColor(56, 189, 248, 95)))
        p.drawPolygon(QPolygonF([QPointF(5, 7), QPointF(12, 4.5), QPointF(18, 7), QPointF(11.5, 10)]))
        p.setPen(QPen(amber, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(11.5, 14), QPointF(11.5, 6.5))
        p.drawLine(QPointF(9.0, 9.0), QPointF(11.5, 6.5))
        p.drawLine(QPointF(14.0, 9.0), QPointF(11.5, 6.5))

    elif tool == ToolType.SCENE3D_ROTATE:
        p.setPen(QPen(accent, 1.4))
        p.setBrush(QBrush(QColor(56, 189, 248, 60)))
        p.drawPolygon(QPolygonF([QPointF(12, 5), QPointF(18, 8), QPointF(12, 11), QPointF(6, 8)]))
        p.drawPolygon(QPolygonF([QPointF(6, 8), QPointF(12, 11), QPointF(12, 16), QPointF(6, 13)]))
        p.drawPolygon(QPolygonF([QPointF(18, 8), QPointF(18, 13), QPointF(12, 16), QPointF(12, 11)]))
        p.setPen(QPen(amber, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(3, 12, 18, 8), 195 * 16, 150 * 16)
        p.drawLine(QPointF(17.5, 15.5), QPointF(20.5, 16.5))

    elif tool == ToolType.SCENE3D_ORBIT:
        p.setPen(QPen(accent, 1.4))
        p.setBrush(QBrush(QColor(56, 189, 248, 50)))
        p.drawPolygon(QPolygonF([QPointF(12, 5), QPointF(17, 7.5), QPointF(12, 10), QPointF(7, 7.5)]))
        p.drawPolygon(QPolygonF([QPointF(7, 7.5), QPointF(12, 10), QPointF(12, 15.5), QPointF(7, 13)]))
        p.drawPolygon(QPolygonF([QPointF(17, 7.5), QPointF(17, 13), QPointF(12, 15.5), QPointF(12, 10)]))
        p.setPen(QPen(fg, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(2.5, 2.5, 19, 19), 20 * 16, 290 * 16)
        p.drawLine(QPointF(18.5, 6.0), QPointF(21.0, 9.0))

    elif tool == ToolType.SHAPE_BUILDER:
        # Overlapping square & circle + emerald + combine indicator
        p.setPen(QPen(fg, 1.5))
        p.setBrush(QBrush(QColor(56, 189, 248, 85)))
        p.drawRect(3, 4, 11, 11)
        p.drawEllipse(QPointF(14.5, 14.5), 6.2, 6.2)
        p.setPen(QPen(QColor("#4ADE80"), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(15, 4), QPointF(15, 10))
        p.drawLine(QPointF(12, 7), QPointF(18, 7))

    elif tool == ToolType.MAGIC_WAND:
        # Magic wand diagonal stick + sparkles
        p.setPen(QPen(fg, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(4, 20), QPointF(14, 10))
        p.setPen(QPen(amber, 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(14, 10), QPointF(17, 7))
        for sx, sy in [(18, 3.5), (20.5, 9), (12, 4.5)]:
            p.drawPoint(QPointF(sx, sy))

    elif tool == ToolType.PUPPET_WARP:
        # Mesh triangle grid + Photoshop pushpin
        p.setPen(QPen(accent, 1.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(QColor(56, 189, 248, 30)))
        mesh_pts = [QPointF(3.5, 19.5), QPointF(11.5, 20.5), QPointF(20.0, 17.5), QPointF(12.5, 12.5), QPointF(5.0, 11.0)]
        p.drawPolygon(QPolygonF([mesh_pts[0], mesh_pts[1], mesh_pts[3]]))
        p.drawPolygon(QPolygonF([mesh_pts[1], mesh_pts[2], mesh_pts[3]]))
        p.drawPolygon(QPolygonF([mesh_pts[0], mesh_pts[3], mesh_pts[4]]))
        # Pushpin needle & thumbtack silhouette
        p.setPen(QPen(fg, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(11.2, 12.8), QPointF(6.5, 17.5))
        pin_head = QPolygonF([
            QPointF(13.5, 3.5),
            QPointF(20.0, 10.0),
            QPointF(16.6, 11.4),
            QPointF(15.0, 14.8),
            QPointF(9.2, 9.0),
            QPointF(12.4, 7.4),
        ])
        p.setPen(QPen(fg, 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(fg))
        p.drawPolygon(pin_head)

    p.end()
    return QIcon(pm)


def make_action_icon(kind: str) -> QIcon:
    """Return a crisp 2x HiDPI Studio vector icon, falling back to PNG/legacy vector."""
    if kind == "layer_switch":
        return make_layer_type_icon("switch", expanded=True)
    if kind == "layer_bone":
        return make_layer_type_icon("bone", expanded=True)
    _MODERN_ACTION_MAP: dict[str, tuple[str, str | None, int]] = {
        "play": ("play", "#FFFFFF", 16),
        "pause": ("pause", "#FFFFFF", 16),
        "loop": ("loop", None, 16),
        "skip_forward": ("skip_end", None, 16),
        "skip_start": ("skip_start", None, 16),
        "skip_end": ("skip_end", None, 16),
        "zoom_in": ("zoom_in", None, 16),
        "zoom_out": ("zoom_out", None, 16),
        "fit": ("fit", None, 16),
        "save": ("save", None, 16),
        "dup": ("copy", None, 16),
        "copy": ("copy", None, 16),
        "paste": ("paste", None, 16),
        "copy_style": ("copy", None, 16),
        "paste_style": ("paste", None, 16),
        "trash": ("trash", None, 16),
        "del": ("trash", None, 16),
        "up": ("arrow_up", None, 16),
        "down": ("arrow_down", None, 16),
        "undo": ("undo", None, 16),
        "redo": ("redo", None, 16),
        "wrap_group": ("folder_plus", None, 16),
        "layer_group": ("folder", None, 16),
        "layer_folder": ("folder", None, 16),
        "layer_more": ("more_h", None, 16),
        "layer_motion": ("motion_diamond", None, 16),
        "layer_shapes": ("shapes_stack", None, 16),
        "layer_audio": ("volume", None, 16),
        "volume": ("volume", None, 16),
        "bind": ("bind", None, 16),
        "flip_layer": ("flip_h", None, 16),
        "flip_h": ("flip_h", None, 16),
        "flip_v": ("flip_v", None, 16),
        "flip_x": ("flip_h", None, 16),
        "flip_y": ("flip_v", None, 16),
        "split_image_parts": ("split_parts", None, 16),
        "fog_smoke": ("fog_cloud", None, 16),
        "color_filter": ("rgb_filter", None, 16),
        "video_360_track": ("globe", None, 16),
        "auto_lip_sync": ("mic", None, 16),
        "moho_action_new": ("file_new", None, 14),
        "moho_action_ref": ("file_ref", None, 14),
        "moho_action_copy": ("copy", None, 14),
        "moho_action_del": ("trash", None, 14),
        "moho_action_import": ("file_import", None, 14),
        "moho_action_export": ("file_export", None, 14),
        "vitruvian_bones": ("layers", None, 16),
        "bone_physics": ("activity", None, 16),
        "bone_force": ("bolt", None, 16),
        "motion_graph": ("graphs", None, 16),
        "text_styles_18": ("fx_sparkles", None, 16),
        "text_motions_12": ("bolt", None, 16),
        "object_motion_presets": ("motion_diamond", None, 16),
    }
    mapped = _MODERN_ACTION_MAP.get(kind)
    if mapped is not None:
        from src.ui.modern_icons import make_studio_icon
        m_name, m_col, m_sz = mapped
        return make_studio_icon(m_name, color=m_col, size=m_sz)
    moho_name = _ACTION_MOHO_MAP.get(kind)
    if moho_name:
        cached = _load_png_icon(moho_name, search_resources=True)
        if cached is not None:
            return cached
    png_name = _ACTION_PNG_MAP.get(kind)
    if png_name:
        cached = _load_png_icon(png_name)
        if cached is not None:
            return cached
    pm, p = _make_canvas(18)
    fg = QColor("#E6EDF3")
    p.setPen(QPen(fg, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    if kind == "layer_audio":
        p.setPen(QPen(QColor("#38BDF8"), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QColor(56, 189, 248, 95))
        spk = QPolygonF([
            QPointF(3.0, 7.0), QPointF(6.5, 7.0), QPointF(10.5, 3.5),
            QPointF(10.5, 14.5), QPointF(6.5, 11.0), QPointF(3.0, 11.0),
        ])
        p.drawPolygon(spk)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(10.0, 6.0, 4.0, 6.0), -55 * 16, 110 * 16)
        p.drawArc(QRectF(11.0, 3.8, 5.5, 10.4), -55 * 16, 110 * 16)
        p.end()
        return QIcon(pm)
    if kind == "split_image_parts":
        p.setPen(QPen(QColor("#38BDF8"), 1.3))
        p.setBrush(QColor(56, 189, 248, 85))
        p.drawRoundedRect(3, 3, 7, 7, 1.5, 1.5)
        p.drawRoundedRect(12, 3, 7, 7, 1.5, 1.5)
        p.drawRoundedRect(7, 12, 8, 7, 1.5, 1.5)
        p.setPen(QPen(QColor("#FBBF24"), 1.2, Qt.PenStyle.DashLine))
        p.drawLine(11, 2, 11, 11)
        p.end()
        return QIcon(pm)
    if kind == "fog_smoke":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(226, 232, 240, 185))
        p.drawEllipse(2, 8, 9, 7)
        p.drawEllipse(6, 5, 10, 8)
        p.drawEllipse(11, 8, 8, 7)
        p.setBrush(QColor(148, 163, 184, 110))
        p.drawEllipse(4, 12, 13, 5)
        p.end()
        return QIcon(pm)
    if kind == "color_filter":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(239, 68, 68, 210))
        p.drawEllipse(5, 2, 8, 8)
        p.setBrush(QColor(34, 197, 94, 210))
        p.drawEllipse(2, 7, 8, 8)
        p.setBrush(QColor(56, 189, 248, 210))
        p.drawEllipse(8, 7, 8, 8)
        p.end()
        return QIcon(pm)
    if kind == "video_360_track":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#38BDF8"), 1.5))
        p.drawEllipse(QPointF(9.0, 9.0), 6.5, 6.5)
        p.setPen(QPen(QColor("#2DD4BF"), 1.2))
        p.drawEllipse(QPointF(9.0, 9.0), 6.5, 2.5)
        p.setPen(QPen(QColor("#FBBF24"), 1.4))
        p.drawLine(QPointF(9.0, 5.5), QPointF(9.0, 12.5))
        p.drawLine(QPointF(5.5, 9.0), QPointF(12.5, 9.0))
        p.end()
        return QIcon(pm)
    if kind == "flip_h":
        p.drawPolygon(QPolygonF([QPointF(4, 3), QPointF(11, 3), QPointF(14, 6), QPointF(14, 15), QPointF(4, 15)]))
        p.setPen(QPen(QColor("#38BDF8"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(5.5, 9.5), QPointF(12.5, 9.5))
        p.drawLine(QPointF(5.5, 9.5), QPointF(7.5, 7.8))
        p.drawLine(QPointF(5.5, 9.5), QPointF(7.5, 11.2))
        p.drawLine(QPointF(12.5, 9.5), QPointF(10.5, 7.8))
        p.drawLine(QPointF(12.5, 9.5), QPointF(10.5, 11.2))
    elif kind == "flip_v":
        p.drawPolygon(QPolygonF([QPointF(4, 3), QPointF(11, 3), QPointF(14, 6), QPointF(14, 15), QPointF(4, 15)]))
        p.setPen(QPen(QColor("#38BDF8"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(9.0, 5.5), QPointF(9.0, 13.0))
        p.drawLine(QPointF(9.0, 5.5), QPointF(7.3, 7.5))
        p.drawLine(QPointF(9.0, 5.5), QPointF(10.7, 7.5))
        p.drawLine(QPointF(9.0, 13.0), QPointF(7.3, 11.0))
        p.drawLine(QPointF(9.0, 13.0), QPointF(10.7, 11.0))
    elif kind == "bind":
        p.setPen(QPen(QColor("#4FC3F7"), 1.8))
        p.drawEllipse(QRectF(3, 5, 6, 8))
        p.drawEllipse(QRectF(9, 5, 6, 8))
    elif kind == "fill":
        p.setBrush(QBrush(QColor("#4FC3F7")))
        p.drawRoundedRect(QRectF(3, 4, 10, 10), 2, 2)
        p.setBrush(QBrush(QColor("#FFD54F")))
        p.drawEllipse(QPointF(14, 13), 2.5, 2.5)
    elif kind == "stroke":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(fg, 2.2))
        p.drawRect(QRectF(3.5, 3.5, 11, 11))
    elif kind == "zoom_in":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(fg, 1.6))
        p.drawEllipse(QRectF(3, 3, 9, 9))
        p.drawLine(11, 11, 15, 15)
        p.drawLine(5.5, 7.5, 9.5, 7.5)
        p.drawLine(7.5, 5.5, 7.5, 9.5)
    elif kind == "zoom_out":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(fg, 1.6))
        p.drawEllipse(QRectF(3, 3, 9, 9))
        p.drawLine(11, 11, 15, 15)
        p.drawLine(5.5, 7.5, 9.5, 7.5)
    elif kind == "fit":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#81C784"), 1.6))
        p.drawRect(QRectF(3.5, 3.5, 11, 11))
        p.drawLine(3.5, 9, 6, 9)
        p.drawLine(12, 9, 14.5, 9)
    elif kind == "layer_vector":
        p.setBrush(QBrush(QColor("#60A5FA")))
        p.drawEllipse(QRectF(3, 3, 10, 10))
        p.setPen(QPen(QColor("#81C784"), 2.0))
        p.drawLine(12, 13, 16, 13)
        p.drawLine(14, 11, 14, 15)
    elif kind == "layer_bone":
        from src.ui.theme import is_light_mode
        stroke = QColor("#1E293B" if is_light_mode() else "#F8FAFC")
        p.setPen(QPen(stroke, 1.45, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(_build_classic_bone_path(9.0, 9.0, 0.78))
    elif kind == "layer_switch":
        p.setPen(QPen(QColor("#4FC3F7"), 1.8))
        p.drawLine(3, 6, 11, 6)
        p.drawLine(8, 3, 11, 6)
        p.drawLine(15, 12, 7, 12)
        p.drawLine(10, 9, 7, 12)
    elif kind in ("layer_group", "wrap_group"):
        p.setPen(QPen(QColor("#FFD54F"), 1.6))
        p.setBrush(QBrush(QColor(255, 213, 79, 70)))
        p.drawRoundedRect(QRectF(2.5, 4, 13, 10), 1.5, 1.5)
    elif kind == "up":
        p.drawLine(9, 4, 9, 14)
        p.drawLine(5, 8, 9, 4)
        p.drawLine(13, 8, 9, 4)
    elif kind == "down":
        p.drawLine(9, 4, 9, 14)
        p.drawLine(5, 10, 9, 14)
        p.drawLine(13, 10, 9, 14)
    elif kind == "dup":
        p.drawRect(QRectF(3, 6, 8, 9))
        p.drawRect(QRectF(7, 3, 8, 9))
    elif kind == "del":
        p.setPen(QPen(QColor("#FF5252"), 1.8))
        p.drawLine(4, 4, 14, 14)
        p.drawLine(14, 4, 4, 14)
    elif kind == "vis":
        p.setPen(QPen(QColor("#4FC3F7"), 1.7))
        p.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        path.moveTo(2, 9)
        path.quadTo(9, 3, 16, 9)
        path.quadTo(9, 15, 2, 9)
        p.drawPath(path)
        p.setBrush(QBrush(QColor("#4FC3F7")))
        p.drawEllipse(QPointF(9, 9), 2.3, 2.3)
    elif kind == "lock":
        p.setPen(QPen(QColor("#FFB74D"), 1.7))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(5.5, 3, 7, 7), 0, 180 * 16)
        p.setBrush(QBrush(QColor(255, 183, 77, 140)))
        p.drawRoundedRect(QRectF(4, 7.5, 10, 7.5), 1.5, 1.5)
    elif kind == "add_scene":
        from src.ui.theme import is_light_mode
        stroke = QColor("#1E293B" if is_light_mode() else "#E6EDF3")
        p.setPen(QPen(stroke, 1.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(2.5, 4.0, 11.5, 9.5), 1.5, 1.5)
        p.drawLine(QPointF(2.5, 7.0), QPointF(14.0, 7.0))
        p.setPen(QPen(QColor("#22C55E"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(13.5, 11.0), QPointF(13.5, 16.0))
        p.drawLine(QPointF(11.0, 13.5), QPointF(16.0, 13.5))
    elif kind in ("add_key", "del_key"):
        from src.ui.theme import is_light_mode
        stroke = QColor("#1E293B" if is_light_mode() else "#E6EDF3")
        diamond = QPolygonF([QPointF(8.0, 3.0), QPointF(13.0, 8.5), QPointF(8.0, 14.0), QPointF(3.0, 8.5)])
        p.setPen(QPen(stroke, 1.3))
        p.setBrush(QBrush(QColor("#38BDF8" if kind == "add_key" else "#94A3B8")))
        p.drawPolygon(diamond)
        if kind == "add_key":
            p.setPen(QPen(QColor("#22C55E"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(13.5, 11.0), QPointF(13.5, 16.0))
            p.drawLine(QPointF(11.0, 13.5), QPointF(16.0, 13.5))
        else:
            p.setPen(QPen(QColor("#EF4444"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(11.0, 13.5), QPointF(16.0, 13.5))
    elif kind == "onion_skin":
        p.setPen(QPen(QColor("#FB923C"), 1.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(2.5, 4.5, 8.5, 9.0))
        p.setPen(QPen(QColor("#38BDF8"), 1.5))
        p.drawEllipse(QRectF(7.0, 4.5, 8.5, 9.0))
    elif kind in ("moho_action_new", "moho_action_ref", "moho_action_copy", "moho_action_del", "moho_action_import", "moho_action_export"):
        from src.ui.theme import is_light_mode
        ink = QColor("#1E293B" if is_light_mode() else "#CBD5E1")
        p.setPen(QPen(ink, 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        if kind == "moho_action_new":
            p.drawRect(QRectF(4.0, 2.5, 9.5, 13.0))
            p.drawLine(QPointF(10.5, 2.5), QPointF(13.5, 5.5))
        elif kind == "moho_action_ref":
            p.drawRect(QRectF(5.5, 2.5, 9.5, 13.0))
            p.drawLine(QPointF(1.5, 9.0), QPointF(9.0, 9.0))
            p.drawLine(QPointF(6.5, 6.5), QPointF(9.0, 9.0))
            p.drawLine(QPointF(6.5, 11.5), QPointF(9.0, 9.0))
        elif kind == "moho_action_copy":
            p.drawRect(QRectF(2.5, 3.0, 7.0, 9.5))
            p.drawRect(QRectF(8.5, 5.5, 7.0, 9.5))
            p.drawLine(QPointF(6.0, 9.0), QPointF(11.5, 9.0))
            p.drawLine(QPointF(9.5, 7.0), QPointF(11.5, 9.0))
            p.drawLine(QPointF(9.5, 11.0), QPointF(11.5, 9.0))
        elif kind == "moho_action_del":
            p.drawLine(QPointF(3.5, 5.0), QPointF(14.5, 5.0))
            p.drawRect(QRectF(6.5, 2.5, 5.0, 2.5))
            p.drawRect(QRectF(4.8, 5.0, 8.4, 10.5))
            p.drawLine(QPointF(7.5, 7.5), QPointF(7.5, 13.0))
            p.drawLine(QPointF(10.5, 7.5), QPointF(10.5, 13.0))
        elif kind == "moho_action_import":
            p.drawRect(QRectF(3.0, 2.5, 9.0, 12.0))
            p.drawLine(QPointF(13.0, 7.0), QPointF(13.0, 14.5))
            p.drawLine(QPointF(10.5, 12.0), QPointF(13.0, 14.5))
            p.drawLine(QPointF(15.5, 12.0), QPointF(13.0, 14.5))
        elif kind == "moho_action_export":
            p.drawRect(QRectF(3.0, 3.5, 9.0, 12.0))
            p.drawLine(QPointF(13.0, 11.5), QPointF(13.0, 4.0))
            p.drawLine(QPointF(10.5, 6.5), QPointF(13.0, 4.0))
            p.drawLine(QPointF(15.5, 6.5), QPointF(13.0, 4.0))
    elif kind == "cc_subtitles":
        from src.ui.theme import is_light_mode
        stroke = QColor("#1E293B" if is_light_mode() else "#E6EDF3")
        p.setPen(QPen(stroke, 1.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(2.5, 4.0, 13.0, 10.0), 2.0, 2.0)
        p.drawLine(QPointF(5.0, 8.0), QPointF(13.0, 8.0))
        p.drawLine(QPointF(5.0, 11.0), QPointF(10.5, 11.0))
    elif kind == "smooth_path":
        p.setPen(QPen(QColor("#38BDF8"), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        path = QPainterPath()
        path.moveTo(3.0, 13.5)
        path.cubicTo(6.0, 3.5, 12.0, 14.5, 15.0, 4.5)
        p.drawPath(path)
        p.setBrush(QBrush(QColor("#FACC15")))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(3.0, 13.5), 1.8, 1.8)
        p.drawEllipse(QPointF(15.0, 4.5), 1.8, 1.8)
    elif kind == "motion_graph":
        from src.ui.theme import is_light_mode
        axis_col = QColor("#475569" if is_light_mode() else "#94A3B8")
        p.setPen(QPen(axis_col, 1.3))
        p.drawLine(QPointF(3.0, 3.0), QPointF(3.0, 15.0))
        p.drawLine(QPointF(3.0, 15.0), QPointF(15.5, 15.0))
        p.setPen(QPen(QColor("#38BDF8"), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        path = QPainterPath()
        path.moveTo(3.5, 14.0)
        path.cubicTo(8.0, 14.0, 9.5, 4.5, 15.0, 4.5)
        p.drawPath(path)
    elif kind == "half_height":
        from src.ui.theme import is_light_mode
        stroke = QColor("#1E293B" if is_light_mode() else "#E6EDF3")
        p.setPen(QPen(stroke, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(3.5, 3.0), QPointF(14.5, 3.0))
        p.drawLine(QPointF(3.5, 15.0), QPointF(14.5, 15.0))
        p.drawLine(QPointF(9.0, 4.5), QPointF(9.0, 13.5))
        p.drawLine(QPointF(6.5, 7.0), QPointF(9.0, 4.5))
        p.drawLine(QPointF(11.5, 7.0), QPointF(9.0, 4.5))
        p.drawLine(QPointF(6.5, 11.0), QPointF(9.0, 13.5))
        p.drawLine(QPointF(11.5, 11.0), QPointF(9.0, 13.5))
    elif kind in ("undo", "redo", "copy", "paste", "flip_x", "flip_y", "trash"):
        from src.ui.theme import is_light_mode
        stroke = QColor("#1E293B" if is_light_mode() else "#E6EDF3")
        p.setPen(QPen(stroke, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        if kind == "undo":
            path = QPainterPath(QPointF(4.0, 7.0))
            path.lineTo(11.5, 7.0)
            path.cubicTo(15.0, 7.0, 15.0, 13.5, 11.5, 13.5)
            path.lineTo(6.0, 13.5)
            p.drawPath(path)
            p.drawLine(QPointF(6.8, 4.2), QPointF(3.8, 7.0))
            p.drawLine(QPointF(6.8, 9.8), QPointF(3.8, 7.0))
        elif kind == "redo":
            path = QPainterPath(QPointF(14.0, 7.0))
            path.lineTo(6.5, 7.0)
            path.cubicTo(3.0, 7.0, 3.0, 13.5, 6.5, 13.5)
            path.lineTo(12.0, 13.5)
            p.drawPath(path)
            p.drawLine(QPointF(11.2, 4.2), QPointF(14.2, 7.0))
            p.drawLine(QPointF(11.2, 9.8), QPointF(14.2, 7.0))
        elif kind == "copy":
            p.drawRoundedRect(QRectF(3.2, 6.2, 8.2, 8.6), 1.4, 1.4)
            p.drawRoundedRect(QRectF(6.6, 3.2, 8.2, 8.6), 1.4, 1.4)
        elif kind == "paste":
            p.drawRoundedRect(QRectF(3.2, 3.4, 7.6, 9.6), 1.4, 1.4)
            p.drawRoundedRect(QRectF(7.2, 5.2, 7.6, 9.6), 1.4, 1.4)
        elif kind == "flip_x":
            # Two mirrored vertical triangles <| |> (exact CapCut Flip X icon)
            left_tri = QPolygonF([QPointF(7.8, 3.2), QPointF(7.8, 14.8), QPointF(3.2, 14.8)])
            right_tri = QPolygonF([QPointF(10.2, 3.2), QPointF(14.8, 14.8), QPointF(10.2, 14.8)])
            p.drawPolygon(left_tri)
            p.drawPolygon(right_tri)
        elif kind == "flip_y":
            # Two mirrored horizontal triangles (exact CapCut Flip Y icon)
            top_tri = QPolygonF([QPointF(3.2, 7.8), QPointF(14.8, 7.8), QPointF(3.2, 3.2)])
            bot_tri = QPolygonF([QPointF(3.2, 10.2), QPointF(14.8, 10.2), QPointF(3.2, 14.8)])
            p.drawPolygon(top_tri)
            p.drawPolygon(bot_tri)
        elif kind == "trash":
            p.drawLine(QPointF(3.2, 5.2), QPointF(14.8, 5.2))
            p.drawLine(QPointF(6.8, 3.2), QPointF(11.2, 3.2))
            p.drawRoundedRect(QRectF(4.6, 5.2, 8.8, 9.8), 1.2, 1.2)
    elif kind in ("layer_add", "layer_ref", "layer_motion", "layer_shapes", "layer_more"):
        from src.ui.theme import is_light_mode
        stroke = QColor("#1E293B" if is_light_mode() else "#E6EDF3")
        p.setPen(QPen(stroke, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        if kind == "layer_add":
            # Stacked diamond layers + bottom-right circular (+) badge with clean cutout gap
            p.setPen(QPen(stroke, 1.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.setBrush(QBrush(stroke))
            top_diamond = QPolygonF([
                QPointF(7.8, 2.2),
                QPointF(14.8, 6.3),
                QPointF(7.8, 10.4),
                QPointF(1.2, 6.3),
            ])
            p.drawPolygon(top_diamond)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(stroke, 1.65, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawPolyline(QPolygonF([
                QPointF(2.8, 8.8),
                QPointF(1.2, 9.8),
                QPointF(7.8, 13.8),
                QPointF(9.6, 12.8),
            ]))
            # Cutout ring around the bottom-right (+) badge
            cx, cy = 12.8, 12.6
            p.save()
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(Qt.GlobalColor.transparent))
            p.drawEllipse(QPointF(cx, cy), 5.0, 5.0)
            p.restore()
            # Solid badge circle with knocked-out (+)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(stroke))
            p.drawEllipse(QPointF(cx, cy), 4.1, 4.1)
            p.save()
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
            p.setPen(QPen(Qt.GlobalColor.transparent, 1.65, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(cx, cy - 2.1), QPointF(cx, cy + 2.1))
            p.drawLine(QPointF(cx - 2.1, cy), QPointF(cx + 2.1, cy))
            p.restore()
        elif kind == "layer_ref":
            p.drawRoundedRect(QRectF(2.8, 6.2, 7.2, 5.6), 2.6, 2.6)
            p.setPen(QPen(QColor("#38BDF8"), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawRoundedRect(QRectF(8.0, 6.2, 7.2, 5.6), 2.6, 2.6)
        elif kind == "layer_motion":
            # Modern motion comet / animated diamond
            p.setPen(QPen(QColor("#38BDF8"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(2.2, 6.0), QPointF(6.5, 6.0))
            p.drawLine(QPointF(3.2, 9.5), QPointF(7.2, 9.5))
            p.drawLine(QPointF(2.2, 13.0), QPointF(6.0, 13.0))
            p.setPen(QPen(stroke, 1.5))
            p.setBrush(QBrush(QColor(56, 189, 248, 90)))
            diamond = QPolygonF([QPointF(11.8, 3.2), QPointF(16.0, 9.0), QPointF(11.8, 14.8), QPointF(7.6, 9.0)])
            p.drawPolygon(diamond)
        elif kind == "layer_shapes":
            p.drawPolygon(QPolygonF([QPointF(9.0, 3.0), QPointF(15.2, 7.0), QPointF(9.0, 11.0), QPointF(2.8, 7.0)]))
            p.setPen(QPen(QColor("#38BDF8"), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPolyline(QPolygonF([QPointF(3.2, 10.6), QPointF(9.0, 14.4), QPointF(14.8, 10.6)]))
        elif kind == "layer_more":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(stroke))
            p.drawEllipse(QPointF(4.2, 9.0), 1.7, 1.7)
            p.setBrush(QBrush(QColor("#38BDF8")))
            p.drawEllipse(QPointF(9.0, 9.0), 1.7, 1.7)
            p.setBrush(QBrush(stroke))
            p.drawEllipse(QPointF(13.8, 9.0), 1.7, 1.7)
    elif kind in (
        "skip_start", "skip_end", "split_clip", "import_video", "blur_glass",
        "trim_video", "merge_videos", "ripple_cut", "speaker_on", "speaker_muted",
        "video_track", "voice_track", "music_track", "sfx_track", "opacity",
    ):
        from src.ui.theme import is_light_mode
        stroke = QColor("#1E293B" if is_light_mode() else "#E2E8F0")
        accent = QColor("#0284C7" if is_light_mode() else "#38BDF8")
        p.setPen(QPen(stroke, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        if kind == "skip_start":
            p.drawLine(QPointF(4.2, 4.0), QPointF(4.2, 14.0))
            p.setBrush(QBrush(stroke))
            p.drawPolygon(QPolygonF([QPointF(13.8, 4.2), QPointF(13.8, 13.8), QPointF(6.5, 9.0)]))
        elif kind == "skip_end":
            p.setBrush(QBrush(stroke))
            p.drawPolygon(QPolygonF([QPointF(4.2, 4.2), QPointF(4.2, 13.8), QPointF(11.5, 9.0)]))
            p.drawLine(QPointF(13.8, 4.0), QPointF(13.8, 14.0))
        elif kind == "split_clip":
            p.setBrush(QBrush(QColor(56, 189, 248, 45)))
            p.drawRoundedRect(QRectF(2.2, 5.2, 5.0, 7.6), 1.2, 1.2)
            p.drawRoundedRect(QRectF(10.8, 5.2, 5.0, 7.6), 1.2, 1.2)
            p.setPen(QPen(QColor("#F43F5E"), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(9.0, 2.5), QPointF(9.0, 15.5))
        elif kind == "import_video":
            p.drawRoundedRect(QRectF(2.5, 4.2, 13.0, 9.6), 1.8, 1.8)
            p.setPen(QPen(QColor("#4ADE80"), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(9.0, 5.8), QPointF(9.0, 11.8))
            p.drawLine(QPointF(6.8, 9.6), QPointF(9.0, 11.8))
            p.drawLine(QPointF(11.2, 9.6), QPointF(9.0, 11.8))
        elif kind == "blur_glass":
            p.setBrush(QBrush(QColor(148, 163, 184, 70)))
            p.drawRoundedRect(QRectF(2.8, 4.2, 12.4, 9.6), 2.2, 2.2)
            p.setPen(QPen(accent, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(5.5, 11.0), QPointF(9.5, 7.0))
            p.drawLine(QPointF(9.2, 11.2), QPointF(12.2, 8.2))
        elif kind == "trim_video":
            p.setPen(QPen(accent, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPolyline(QPolygonF([QPointF(6.0, 3.8), QPointF(3.5, 3.8), QPointF(3.5, 14.2), QPointF(6.0, 14.2)]))
            p.drawPolyline(QPolygonF([QPointF(12.0, 3.8), QPointF(14.5, 3.8), QPointF(14.5, 14.2), QPointF(12.0, 14.2)]))
            p.setPen(QPen(stroke, 1.4))
            p.drawLine(QPointF(6.5, 9.0), QPointF(11.5, 9.0))
        elif kind == "merge_videos":
            p.setBrush(QBrush(QColor(56, 189, 248, 55)))
            p.drawRoundedRect(QRectF(2.2, 4.5, 6.0, 9.0), 1.4, 1.4)
            p.drawRoundedRect(QRectF(9.8, 4.5, 6.0, 9.0), 1.4, 1.4)
            p.setPen(QPen(QColor("#4ADE80"), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(6.8, 9.0), QPointF(11.2, 9.0))
        elif kind == "ripple_cut":
            p.drawRoundedRect(QRectF(2.4, 5.2, 4.6, 7.6), 1.1, 1.1)
            p.drawRoundedRect(QRectF(11.0, 5.2, 4.6, 7.6), 1.1, 1.1)
            p.setPen(QPen(QColor("#F59E0B"), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(11.0, 9.0), QPointF(7.2, 9.0))
            p.drawLine(QPointF(9.0, 7.2), QPointF(7.2, 9.0))
            p.drawLine(QPointF(9.0, 10.8), QPointF(7.2, 9.0))
        elif kind == "speaker_on":
            p.setBrush(QBrush(stroke))
            p.drawPolygon(QPolygonF([QPointF(3.2, 7.2), QPointF(6.0, 7.2), QPointF(9.4, 4.2), QPointF(9.4, 13.8), QPointF(6.0, 10.8), QPointF(3.2, 10.8)]))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(accent, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(QRectF(9.2, 6.0, 3.8, 6.0), -60 * 16, 120 * 16)
            p.drawArc(QRectF(10.5, 4.2, 5.0, 9.6), -60 * 16, 120 * 16)
        elif kind == "speaker_muted":
            p.setBrush(QBrush(QColor("#94A3B8")))
            p.setPen(QPen(QColor("#94A3B8"), 1.3))
            p.drawPolygon(QPolygonF([QPointF(3.0, 7.2), QPointF(5.8, 7.2), QPointF(9.0, 4.2), QPointF(9.0, 13.8), QPointF(5.8, 10.8), QPointF(3.0, 10.8)]))
            p.setPen(QPen(QColor("#EF4444"), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(11.2, 6.6), QPointF(15.2, 11.4))
            p.drawLine(QPointF(15.2, 6.6), QPointF(11.2, 11.4))
        elif kind == "video_track":
            p.setPen(QPen(QColor("#60A5FA"), 1.5))
            p.setBrush(QBrush(QColor(59, 130, 246, 55)))
            p.drawRoundedRect(QRectF(2.5, 4.2, 13.0, 9.6), 1.8, 1.8)
            p.setBrush(QBrush(QColor("#E2E8F0")))
            p.drawPolygon(QPolygonF([QPointF(7.6, 6.4), QPointF(7.6, 11.6), QPointF(11.6, 9.0)]))
        elif kind == "voice_track":
            p.setPen(QPen(QColor("#38BDF8"), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawRoundedRect(QRectF(6.8, 2.8, 4.4, 7.2), 2.2, 2.2)
            p.drawArc(QRectF(4.8, 5.2, 8.4, 6.6), 180 * 16, 180 * 16)
            p.drawLine(QPointF(9.0, 11.8), QPointF(9.0, 14.8))
            p.drawLine(QPointF(6.5, 14.8), QPointF(11.5, 14.8))
        elif kind == "music_track":
            p.setPen(QPen(QColor("#34D399"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(6.6, 12.2), QPointF(6.6, 4.6))
            p.drawLine(QPointF(13.2, 11.2), QPointF(13.2, 3.6))
            p.drawLine(QPointF(6.6, 4.6), QPointF(13.2, 3.6))
            p.setBrush(QBrush(QColor("#34D399")))
            p.drawEllipse(QPointF(5.2, 12.6), 2.0, 1.6)
            p.drawEllipse(QPointF(11.8, 11.6), 2.0, 1.6)
        elif kind == "sfx_track":
            p.setPen(QPen(QColor("#FBBF24"), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.setBrush(QBrush(QColor(251, 191, 36, 90)))
            star = QPolygonF([
                QPointF(9.0, 2.4), QPointF(10.6, 7.4), QPointF(15.6, 9.0), QPointF(10.6, 10.6),
                QPointF(9.0, 15.6), QPointF(7.4, 10.6), QPointF(2.4, 9.0), QPointF(7.4, 7.4),
            ])
            p.drawPolygon(star)
        elif kind == "opacity":
            p.setPen(QPen(stroke, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.setBrush(Qt.BrushStyle.NoBrush)
            drop = QPainterPath()
            drop.moveTo(9.0, 2.6)
            drop.cubicTo(12.2, 6.4, 13.8, 9.2, 13.8, 11.4)
            drop.cubicTo(13.8, 13.9, 11.7, 15.4, 9.0, 15.4)
            drop.cubicTo(6.3, 15.4, 4.2, 13.9, 4.2, 11.4)
            drop.cubicTo(4.2, 9.2, 5.8, 6.4, 9.0, 2.6)
            drop.closeSubpath()
            p.drawPath(drop)
    p.end()
    return QIcon(pm)


def _draw_layer_badges(p: QPainter, locked: bool, masked: bool, is_ref: bool) -> None:
    if masked:
        # Moho Masking badge: circle inside a square (bottom-right)
        p.setPen(QPen(QColor("#0F172A"), 1.0))
        p.setBrush(QBrush(QColor("#E2E8F0")))
        p.drawRoundedRect(QRectF(11.0, 11.0, 8.0, 8.0), 1.5, 1.5)
        p.setBrush(QBrush(QColor("#0F172A")))
        p.drawEllipse(QPointF(15.0, 15.0), 2.1, 2.1)
    if is_ref:
        # Moho Reference Layer badge: curved arrow (bottom-left)
        p.setPen(QPen(QColor("#38BDF8"), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(1.5, 10.5, 7.0, 7.0), 90 * 16, 160 * 16)
        p.drawLine(QPointF(5.5, 11.0), QPointF(8.5, 11.0))
        p.drawLine(QPointF(6.8, 9.4), QPointF(8.5, 11.0))
        p.drawLine(QPointF(6.8, 12.6), QPointF(8.5, 11.0))
    if locked:
        p.setPen(QPen(QColor("#B91C1C"), 1.2))
        p.setBrush(QBrush(QColor("#EF4444")))
        p.drawRoundedRect(QRectF(11.5, 11.0, 7.0, 7.0), 1.5, 1.5)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(12.8, 8.2, 4.4, 4.4), 0, 180 * 16)


def _build_classic_bone_path(cx: float, cy: float, scale: float = 1.0) -> QPainterPath:
    """Return a clean, symmetric horizontal bone outline QPainterPath centered at (cx, cy)."""
    def pt(x: float, y: float) -> QPointF:
        return QPointF(cx + x * scale, cy + y * scale)

    bp = QPainterPath()
    bp.moveTo(pt(-4.2, -2.2))
    bp.lineTo(pt(4.2, -2.2))
    bp.cubicTo(pt(5.4, -2.2), pt(5.8, -5.0), pt(7.6, -5.0))
    bp.cubicTo(pt(9.6, -5.0), pt(10.2, -1.6), pt(8.6, 0.0))
    bp.cubicTo(pt(10.2, 1.6), pt(9.6, 5.0), pt(7.6, 5.0))
    bp.cubicTo(pt(5.8, 5.0), pt(5.4, 2.2), pt(4.2, 2.2))
    bp.lineTo(pt(-4.2, 2.2))
    bp.cubicTo(pt(-5.4, 2.2), pt(-5.8, 5.0), pt(-7.6, 5.0))
    bp.cubicTo(pt(-9.6, 5.0), pt(-10.2, 1.6), pt(-8.6, 0.0))
    bp.cubicTo(pt(-10.2, -1.6), pt(-9.6, -5.0), pt(-7.6, -5.0))
    bp.cubicTo(pt(-5.8, -5.0), pt(-5.4, -2.2), pt(-4.2, -2.2))
    bp.closeSubpath()
    return bp


def make_layer_type_icon(
    layer_type_value: str,
    expanded: bool = False,
    locked: bool = False,
    *,
    masked: bool = False,
    is_ref: bool = False,
    is_fbf: bool = False,
) -> QIcon:
    """Return a Moho-style icon for each LayerType + Masking/Reference/Lock badges."""
    kind = "fbf" if (is_fbf and layer_type_value == "switch") else layer_type_value
    if kind == "bone":
        from src.ui.theme import is_light_mode
        pm = QPixmap(48, 48)
        pm.setDevicePixelRatio(2.0)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        stroke = QColor("#1E293B" if is_light_mode() else "#F8FAFC")
        p.setPen(QPen(stroke, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(_build_classic_bone_path(12.0, 12.0, 1.0))
        _draw_layer_badges(p, locked, masked, is_ref)
        p.end()
        return QIcon(pm)

    if kind in ("group", "switch"):
        pm = QPixmap(48, 48)
        pm.setDevicePixelRatio(2.0)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        folder_col = QColor("#F59E0B" if kind in ("group", "bone") else "#38BDF8")
        back_col = folder_col.darker(125)
        p.setPen(QPen(QColor("#78350F" if kind in ("group", "bone") else "#0369A1"), 1.25))
        p.setBrush(QBrush(back_col))
        tab_poly = QPolygonF([QPointF(2, 4), QPointF(9, 4), QPointF(11.5, 6.5), QPointF(21, 6.5), QPointF(21, 20), QPointF(2, 20)])
        p.drawPolygon(tab_poly)
        p.setBrush(QBrush(folder_col))
        if expanded:
            front_poly = QPolygonF([QPointF(2, 20), QPointF(4.5, 10.5), QPointF(22.5, 10.5), QPointF(20, 20)])
        else:
            front_poly = QPolygonF([QPointF(2, 8), QPointF(21, 8), QPointF(21, 20), QPointF(2, 20)])
        p.drawPolygon(front_poly)
        if kind == "switch":
            # Crisp 2x HiDPI switch arrows (⇄) on folder
            p.setPen(QPen(QColor("#FFFFFF"), 1.75, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawLine(QPointF(7.5, 13.0), QPointF(16.5, 13.0))
            p.drawLine(QPointF(14.0, 10.8), QPointF(16.5, 13.0))
            p.drawLine(QPointF(14.0, 15.2), QPointF(16.5, 13.0))
            p.drawLine(QPointF(16.5, 17.2), QPointF(7.5, 17.2))
            p.drawLine(QPointF(10.0, 15.0), QPointF(7.5, 17.2))
            p.drawLine(QPointF(10.0, 19.4), QPointF(7.5, 17.2))
        _draw_layer_badges(p, locked, masked, is_ref)
        p.end()
        return QIcon(pm)

    if kind == "video":
        pm, p = _make_canvas(20)
        p.setPen(QPen(QColor("#38BDF8"), 1.4))
        p.setBrush(QBrush(QColor(56, 189, 248, 35)))
        p.drawRoundedRect(QRectF(2.5, 4.0, 15.0, 12.0), 2.0, 2.0)
        p.setBrush(QBrush(QColor("#38BDF8")))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF([QPointF(8.0, 7.0), QPointF(8.0, 13.0), QPointF(13.5, 10.0)]))
        _draw_layer_badges(p, locked, masked, is_ref)
        p.end()
        return QIcon(pm)

    if kind == "subtitle":
        pm, p = _make_canvas(20)
        p.setPen(QPen(QColor("#38BDF8"), 1.4))
        p.setBrush(QBrush(QColor(56, 189, 248, 30)))
        p.drawRoundedRect(QRectF(2.5, 4.0, 15.0, 12.0), 2.0, 2.0)
        p.drawLine(QPointF(5.0, 8.5), QPointF(15.0, 8.5))
        p.drawLine(QPointF(5.0, 12.0), QPointF(12.0, 12.0))
        _draw_layer_badges(p, locked, masked, is_ref)
        p.end()
        return QIcon(pm)

    if kind == "fbf":
        pm, p = _make_canvas(20)
        # Stacked papers + pen
        p.setPen(QPen(QColor("#64748B"), 1.1))
        p.setBrush(QBrush(QColor("#CBD5E1")))
        p.drawRect(QRectF(5.5, 2.5, 11.0, 12.0))
        p.setBrush(QBrush(QColor("#F8FAFC")))
        p.drawRect(QRectF(3.0, 5.0, 11.0, 12.0))
        p.setPen(QPen(QColor("#2563EB"), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(10.0, 13.5), QPointF(16.5, 7.0))
        _draw_layer_badges(p, locked, masked, is_ref)
        p.end()
        return QIcon(pm)

    if kind == "particle":
        pm = QPixmap(48, 48)
        pm.setDevicePixelRatio(2.0)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        folder_col = QColor("#A855F7")
        back_col = folder_col.darker(125)
        p.setPen(QPen(QColor("#581C87"), 1.25))
        p.setBrush(QBrush(back_col))
        p.drawPolygon(QPolygonF([QPointF(2, 4), QPointF(9, 4), QPointF(11.5, 6.5), QPointF(21, 6.5), QPointF(21, 20), QPointF(2, 20)]))
        p.setBrush(QBrush(folder_col))
        if expanded:
            p.drawPolygon(QPolygonF([QPointF(2, 20), QPointF(4.5, 10.5), QPointF(22.5, 10.5), QPointF(20, 20)]))
        else:
            p.drawPolygon(QPolygonF([QPointF(2, 8), QPointF(21, 8), QPointF(21, 20), QPointF(2, 20)]))
        p.setPen(Qt.PenStyle.NoPen)
        for px, py, pr, col in [
            (9.0, 14.0, 1.5, "#FFFFFF"),
            (13.5, 12.8, 1.8, "#FDE047"),
            (16.5, 16.0, 1.4, "#FFFFFF"),
            (11.2, 17.4, 1.3, "#67E8F9"),
        ]:
            p.setBrush(QBrush(QColor(col)))
            p.drawEllipse(QPointF(px, py), pr, pr)
        _draw_layer_badges(p, locked, masked, is_ref)
        p.end()
        return QIcon(pm)
    if kind == "patch":
        pm = QPixmap(48, 48)
        pm.setDevicePixelRatio(2.0)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(QPen(QColor("#0F766E"), 1.3))
        p.setBrush(QBrush(QColor("#2DD4BF")))
        p.drawEllipse(QPointF(12.0, 12.0), 8.2, 8.2)
        p.setPen(QPen(QColor("#FFFFFF"), 1.5, Qt.PenStyle.DashLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(12.0, 12.0), 4.8, 4.8)
        _draw_layer_badges(p, locked, masked, is_ref)
        p.end()
        return QIcon(pm)

    if kind == "wind":
        return make_tool_icon(ToolType.WIND_FIELD)

    if kind in ("warp", "curver"):
        pm = QPixmap(40, 40)
        pm.setDevicePixelRatio(2.0)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(QPen(QColor("#CBD5E1"), 1.25, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        # Moho Pro triangulated wireframe mesh icon
        pts = [QPointF(4, 10), QPointF(10, 4), QPointF(16, 8), QPointF(14, 15), QPointF(7, 16)]
        p.drawPolygon(QPolygonF(pts))
        center = QPointF(10.0, 10.5)
        for pt in pts:
            p.drawLine(center, pt)
        _draw_layer_badges(p, locked, masked, is_ref)
        p.end()
        return QIcon(pm)

    mapping = {
        "vector": "layer_vector",
        "image": "preview",
        "patch": "bind",
        "curver": "follow_path",
        "reference": "dup",
        "note": "dup",
    }
    base = make_action_icon(mapping.get(kind, "layer_vector"))
    if not (locked or masked or is_ref):
        return base
    pm = base.pixmap(20, 20)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    _draw_layer_badges(p, locked, masked, is_ref)
    p.end()
    return QIcon(pm)


BRUSH_PRESETS: list[tuple[str, str]] = [
    ("ink", "Smooth Ink (ទឹកខ្មៅរលូន)"),
    ("fountain_pen", "Manga G-Pen (ប៊ិចគូរតុក្កតា)"),
    ("pencil", "Graphite Pencil (ខ្មៅដៃគំនូរ)"),
    ("marker", "Chisel Marker (ហ្វឺតគូររូប)"),
    ("airbrush", "Soft Airbrush (បាញ់ថ្នាំទន់)"),
    ("watercolor", "Watercolor Wash (ពណ៌ទឹក)"),
    ("oil_paint", "Oil Paint Bristle (ថ្នាំប្រេង)"),
    ("dry_brush", "Dry Brush (ជក់ស្ងួត)"),
    ("charcoal", "Charcoal (ធ្យូង)"),
    ("chalk", "Chalk / Pastel (ដីស)"),
    ("crayon", "Wax Crayon (ខ្មៅដៃពណ៌)"),
    ("spray", "Speckle Spray (បាញ់អុចៗ)"),
    ("calligraphy", "Calligraphy (សរសេរអក្សរផ្ចង់)"),
    ("drift", "Color Drift (ប្តូរពណ៌)"),
    ("rainbow", "Rainbow Ribbon (ឥន្ទធនូ)"),
    ("neon", "Neon Glow (ភ្លឺ Neon)"),
    ("sparkle", "Sparkle Magic (ផ្កាភ្លើង)"),
    ("stars", "Star Trail (ផ្កាយតូចៗ)"),
    ("hearts", "Heart Trail (បេះដូង)"),
    ("leaves", "Foliage Leaves (ស្លឹកឈើ)"),
    ("fur", "Fur / Grass (រោមសត្វ / ស្មៅ)"),
    ("cloud", "Cloud Puff (ពពកទន់)"),
    ("dotted", "Dotted Beads (ចំណុចមូល)"),
    ("dashed", "Dashed Sketch (បន្ទាត់ដាច់)"),
    ("stitch", "Sewing Stitch (ថ្នេរដេរ)"),
    ("chain", "Chain Links (ច្រវាក់)"),
    ("zigzag", "Zigzag / Lightning (រលក / ផ្លេកបន្ទោរ)"),
    ("double_line", "Double Outline (បន្ទាត់គូ)"),
    ("sumi_e", "Sumi-e Ink Wash (ទឹកខ្មៅគំនូរជប៉ុន)"),
    ("pointed_nib", "Pointed Ink Nib (ប៊ិចចុងស្រួច)"),
    ("fan_bristle", "Fan Bristle (ជក់រាងផ្លិត)"),
    ("rough_bristle", "Rough Round Bristle (ជក់រោមគ្រើម)"),
    ("dirty_ink", "Dirty Ink Splatter (ទឹកខ្មៅប្រឡាក់)"),
    ("ink_spray", "Ink Mist / Granular (បាញ់អ័ព្ទទឹកខ្មៅ)"),
    ("erodible_sketch", "Erodible Sketch (ខ្មៅដៃគូរព្រាង)"),
    ("flat_angle", "Flat Angled Chisel (ជក់សំប៉ែតកែង)"),
    ("stipple_wash", "Stipple Ink Wash (ពណ៌ទឹកអុចៗ)"),
    ("hatched_pen", "Cross-Hatch Sketch (ប៊ិចគូសខ្វែង)"),
    ("wet_bleed", "Wet-on-Wet Bleed (ទឹកខ្មៅជ្រាបសើម)"),
    ("broken_dry", "Broken Dry Edge (ជក់ស្ងួតដាច់ៗ)"),
    ("pencil_sketchy_01", "Pencil Sketchy 01 (ខ្មៅដៃគូរព្រាង ០១)"),
    ("pencil_sketchy_02", "Pencil Sketchy 02 (ខ្មៅដៃគូរព្រាង ០២)"),
    ("pencil_flat", "Pencil Flat (ខ្មៅដៃសំប៉ែត)"),
    ("pencil_shader", "Pencil Shader (ខ្មៅដៃផាត់ស្រមោល)"),
    ("pencil_noisy", "Pencil Noisy (ខ្មៅដៃគ្រាប់ល្អិត)"),
    # Pro Natural Media Brush Engine presets
    ("pencil_2b", "2B Sketch (ខ្មៅដៃ 2B)"),
    ("pencil_6b", "6B Soft Graphite (ខ្មៅដៃ 6B)"),
    ("pencil_03mm", "0.3mm Mechanical (ខ្មៅដៃ 0.3mm)"),
    ("pencil_shading", "Textured Shading (គូសស្រមោល)"),
    ("pencil_crosshatch", "Crosshatch Graphite (បន្ទាត់ខ្វែង)"),
    ("wc_sable_round", "Pointed Round Sable (ពណ៌ទឹករោមសត្វ)"),
    ("wc_mop", "Wet Mop Brush (ជក់ Mop លាបទឹក)"),
    ("wc_bloom", "Blooming Wash (ពណ៌ទឹករីក)"),
    ("wc_dry_wet", "Dry-on-Wet (ស្ងួតលើសើម)"),
    ("wc_pooling", "Wet-on-Wet Pooling (ថ្លុកពណ៌ទឹក)"),
    ("wc_splatter", "Watercolor Splatter (ដំណក់ពណ៌ទឹក)"),
    ("oil_hog_bristle", "Thick Hog Bristle (ជក់រោមជ្រូក)"),
    ("oil_impasto_flat", "Impasto Flat (ថ្នាំប្រេងលើកផុស)"),
    ("oil_filbert", "Wet Blending Filbert (ជក់ Filbert)"),
    ("oil_fan", "Fan Brush (ជក់ផ្លិត)"),
    ("oil_palette_knife", "Palette Knife (កាំបិតលាយថ្នាំ)"),
    ("oil_wet_blender", "Creamy Wet Blender (ជក់លាយទន់)"),
    ("tip_01mm", "0.1mm Micro Tech Liner (ប៊ិច 0.1mm)"),
    ("tip_sable_rigger", "Pointed Sable Rigger (ជក់សរសៃវែង)"),
    ("tip_script_liner", "Script Liner (ប៊ិចអក្សររត់)"),
    ("tip_dip_pen", "Calligraphy Dip Pen (ប៉ាកកាជ្រលក់)"),
    ("tip_detail_sable", "Fine Detail Sable (ជក់លម្អិត)"),
    ("dry_vine_charcoal", "Vine Charcoal (ធ្យូងទន់)"),
    ("dry_chalk_pastel", "Chalk Pastel (ដីស Pastel)"),
    ("dry_bristle", "Dry Bristle (ជក់ស្ងួតគ្រើម)"),
    ("dry_conte", "Conté Crayon (ដីស Conté)"),
    ("smudge_tortillon", "Soft Tortillon (បំពង់ក្រដាសដុស)"),
    ("smudge_wet", "Wet Smudge (ដុសលាយសើម)"),
    ("smudge_finger", "Finger Blender (ដុសលាយទន់)"),
]


def make_brush_preview_icon(preset_id: str) -> QIcon:
    """Render a 76x18 visual stroke preview thumbnail for a brush preset."""
    from src.core.brushes.natural_media import get_natural_brush_spec, get_natural_stroke_path
    if get_natural_brush_spec(preset_id) is not None:
        sp = get_natural_stroke_path(preset_id)
        if sp.exists():
            pm_n = QPixmap(str(sp))
            if not pm_n.isNull():
                return QIcon(pm_n.scaled(76, 18, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation))
    pm = QPixmap(76, 18)
    pm.fill(QColor("#181B22"))
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    path = QPainterPath()
    path.moveTo(6, 12)
    path.cubicTo(26, 2, 50, 16, 70, 6)

    if preset_id == "neon":
        for w, a in [(9.0, 50), (6.0, 110)]:
            p.setPen(QPen(QColor(0, 229, 255, a), w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPath(path)
        p.setPen(QPen(QColor("#FFFFFF"), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
    elif preset_id == "watercolor":
        p.setPen(QPen(QColor(79, 195, 247, 90), 8.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
        p.setPen(QPen(QColor(255, 112, 67, 110), 4.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
    elif preset_id == "charcoal":
        p.setPen(QPen(QColor(200, 210, 225, 90), 6.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
        p.setPen(QPen(QColor("#E6EDF3"), 3.2, Qt.PenStyle.DashDotLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
    elif preset_id == "chalk":
        p.setPen(QPen(QColor("#FFE082"), 3.8, Qt.PenStyle.DotLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
    elif preset_id == "drift":
        from PySide6.QtGui import QLinearGradient
        grad = QLinearGradient(6, 9, 70, 9)
        grad.setColorAt(0.0, QColor("#38BDF8"))
        grad.setColorAt(1.0, QColor("#FF7043"))
        p.setPen(QPen(QBrush(grad), 4.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
    elif preset_id == "calligraphy":
        p.setPen(QPen(QColor("#A78BFA"), 5.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        p.drawPath(path)
    elif preset_id == "dotted":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor("#4ADE80")))
        for i in range(8):
            pt = path.pointAtPercent(i / 7.0)
            p.drawEllipse(pt, 2.4, 2.4)
    elif preset_id == "dashed":
        p.setPen(QPen(QColor("#FBBF24"), 3.0, Qt.PenStyle.DashLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
    elif preset_id == "sparkle":
        p.setPen(QPen(QColor(244, 114, 182, 130), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor("#FDE047")))
        for i in range(6):
            pt = path.pointAtPercent(i / 5.0)
            p.drawEllipse(pt, 2.0 if i % 2 == 0 else 1.2, 2.0 if i % 2 == 0 else 1.2)
    elif preset_id == "fountain_pen":
        p.setPen(QPen(QColor("#F8FAFC"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
        p.setPen(QPen(QColor("#38BDF8"), 4.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        mid_p = QPainterPath()
        mid_p.moveTo(path.pointAtPercent(0.2))
        mid_p.cubicTo(path.pointAtPercent(0.4), path.pointAtPercent(0.6), path.pointAtPercent(0.8))
        p.drawPath(mid_p)
    elif preset_id == "pencil":
        p.setPen(QPen(QColor(203, 213, 225, 160), 1.8, Qt.PenStyle.DotLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
        p.setPen(QPen(QColor(226, 232, 240, 200), 1.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path.translated(0.6, -0.5))
    elif preset_id == "marker":
        p.setPen(QPen(QColor(251, 146, 60, 170), 7.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        p.drawPath(path)
    elif preset_id == "airbrush":
        for w, a in [(11.0, 28), (7.5, 55), (4.2, 115)]:
            p.setPen(QPen(QColor(56, 189, 248, a), w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPath(path)
    elif preset_id == "oil_paint":
        for dy, col_h, w in [(-2.0, "#F97316", 3.0), (0.0, "#FACC15", 3.4), (2.0, "#EF4444", 2.8)]:
            p.setPen(QPen(QColor(col_h), w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPath(path.translated(0.0, dy))
    elif preset_id == "dry_brush":
        for dy, w, st_l in [(-2.2, 1.4, Qt.PenStyle.DashLine), (0.0, 2.2, Qt.PenStyle.DashDotLine), (2.2, 1.2, Qt.PenStyle.DotLine)]:
            p.setPen(QPen(QColor("#E2E8F0"), w, st_l, Qt.PenCapStyle.RoundCap))
            p.drawPath(path.translated(0.0, dy))
    elif preset_id == "crayon":
        p.setPen(QPen(QColor(251, 113, 133, 120), 6.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
        p.setPen(QPen(QColor("#FDA4AF"), 2.4, Qt.PenStyle.DotLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path.translated(0.0, -1.2))
        p.drawPath(path.translated(0.0, 1.2))
    elif preset_id == "spray":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor("#93C5FD")))
        for i in range(18):
            pt = path.pointAtPercent(i / 17.0)
            ox = ((i * 7) % 5 - 2) * 1.6
            oy = ((i * 11) % 5 - 2) * 1.4
            p.drawEllipse(QPointF(pt.x() + ox, pt.y() + oy), 1.3, 1.3)
    elif preset_id == "rainbow":
        from PySide6.QtGui import QLinearGradient
        grad = QLinearGradient(6, 9, 70, 9)
        for pos, ch in [(0.0, "#EF4444"), (0.2, "#F59E0B"), (0.4, "#EAB308"), (0.6, "#22C55E"), (0.8, "#3B82F6"), (1.0, "#A855F7")]:
            grad.setColorAt(pos, QColor(ch))
        p.setPen(QPen(QBrush(grad), 5.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
    elif preset_id == "stars":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor("#FDE047")))
        for i in range(5):
            pt = path.pointAtPercent(0.1 + i * 0.2)
            p.drawEllipse(pt, 2.8, 1.2)
            p.drawEllipse(pt, 1.2, 2.8)
    elif preset_id == "hearts":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor("#FB7185")))
        for i in range(5):
            pt = path.pointAtPercent(0.1 + i * 0.2)
            p.drawEllipse(QPointF(pt.x() - 1.4, pt.y() - 1.0), 1.8, 1.8)
            p.drawEllipse(QPointF(pt.x() + 1.4, pt.y() - 1.0), 1.8, 1.8)
            p.drawPolygon(QPolygonF([QPointF(pt.x() - 3.0, pt.y() - 0.2), QPointF(pt.x() + 3.0, pt.y() - 0.2), QPointF(pt.x(), pt.y() + 3.4)]))
    elif preset_id == "leaves":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor("#4ADE80")))
        for i in range(6):
            pt = path.pointAtPercent(0.08 + i * 0.16)
            p.save()
            p.translate(pt)
            p.rotate(-35 if i % 2 == 0 else 35)
            p.drawEllipse(QPointF(0, 0), 4.0, 1.9)
            p.restore()
    elif preset_id == "fur":
        p.setPen(QPen(QColor("#CBD5E1"), 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for i in range(14):
            t = i / 13.0
            pt = path.pointAtPercent(t)
            p.drawLine(QPointF(pt.x() - 1.5, pt.y() + 3.5), QPointF(pt.x() + 2.5, pt.y() - 3.5))
    elif preset_id == "cloud":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(226, 232, 240, 145)))
        for i in range(8):
            pt = path.pointAtPercent(i / 7.0)
            p.drawEllipse(pt, 5.2, 4.4)
    elif preset_id == "stitch":
        p.setPen(QPen(QColor("#F8FAFC"), 2.0, Qt.PenStyle.DashLine, Qt.PenCapStyle.FlatCap))
        p.drawPath(path)
    elif preset_id == "chain":
        p.setPen(QPen(QColor("#94A3B8"), 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for i in range(6):
            pt = path.pointAtPercent(0.08 + i * 0.165)
            p.drawEllipse(pt, 4.2, 2.2)
    elif preset_id == "zigzag":
        zp = QPainterPath()
        for i in range(13):
            pt = path.pointAtPercent(i / 12.0)
            off = -3.2 if i % 2 == 0 else 3.2
            if i == 0:
                zp.moveTo(pt.x(), pt.y() + off)
            else:
                zp.lineTo(pt.x(), pt.y() + off)
        p.setPen(QPen(QColor("#38BDF8"), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(zp)
    elif preset_id == "double_line":
        p.setPen(QPen(QColor("#E6EDF3"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path.translated(0.0, -2.5))
        p.drawPath(path.translated(0.0, 2.5))
    elif preset_id == "sumi_e":
        for w_s, a_s in [(9.0, 45), (5.5, 95), (2.4, 220)]:
            p.setPen(QPen(QColor(230, 237, 243, a_s), w_s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPath(path)
    elif preset_id == "pointed_nib":
        for i in range(18):
            t0, t1 = i / 18.0, (i + 1) / 18.0
            w_n = 1.0 + 3.8 * math.sin(math.pi * t0)
            p.setPen(QPen(QColor("#E6EDF3"), w_n, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(path.pointAtPercent(t0), path.pointAtPercent(t1))
    elif preset_id in ("fan_bristle", "rough_bristle"):
        for dy_b, a_b in [(-3.0, 140), (-1.2, 210), (1.0, 190), (2.8, 130)]:
            pen_b = QPen(QColor(230, 237, 243, a_b), 1.1, Qt.PenStyle.DashLine if preset_id == "fan_bristle" else Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            p.setPen(pen_b)
            p.drawPath(path.translated(0.0, dy_b))
    elif preset_id == "dirty_ink":
        p.setPen(QPen(QColor("#E6EDF3"), 4.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(230, 237, 243, 180)))
        for k in range(14):
            pt = path.pointAtPercent(k / 13.0)
            ox = ((k * 19 % 7) - 3) * 1.4
            oy = ((k * 23 % 7) - 3) * 1.3
            p.drawEllipse(QPointF(pt.x() + ox, pt.y() + oy), 1.1, 1.1)
    elif preset_id in ("ink_spray", "stipple_wash"):
        if preset_id == "stipple_wash":
            p.setPen(QPen(QColor(200, 210, 225, 70), 7.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPath(path)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(230, 237, 243, 190)))
        for k in range(28):
            pt = path.pointAtPercent(k / 27.0)
            ox = math.sin(k * 2.7) * 4.2
            oy = math.cos(k * 3.9) * 3.6
            p.drawEllipse(QPointF(pt.x() + ox, pt.y() + oy), 0.9, 0.9)
    elif preset_id == "erodible_sketch":
        for dy_s, a_s in [(-1.4, 150), (0.0, 210), (1.4, 120)]:
            p.setPen(QPen(QColor(220, 226, 235, a_s), 1.2, Qt.PenStyle.DotLine, Qt.PenCapStyle.RoundCap))
            p.drawPath(path.translated(dy_s * 0.5, dy_s))
    elif preset_id == "flat_angle":
        p.setPen(QPen(QColor("#E6EDF3"), 4.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap, Qt.PenJoinStyle.MiterJoin))
        p.drawPath(path)
    elif preset_id == "hatched_pen":
        p.setPen(QPen(QColor("#E6EDF3"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
        p.setPen(QPen(QColor(230, 237, 243, 175), 1.0))
        for k in range(12):
            pt = path.pointAtPercent(k / 11.0)
            p.drawLine(QPointF(pt.x() - 2.5, pt.y() - 3.2), QPointF(pt.x() + 2.5, pt.y() + 3.2))
    elif preset_id == "wet_bleed":
        p.setPen(QPen(QColor(180, 200, 230, 75), 8.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
        p.setPen(QPen(QColor(230, 237, 243, 190), 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
    elif preset_id == "broken_dry":
        bd_pen = QPen(QColor("#E6EDF3"), 4.0, Qt.PenStyle.DashDotDotLine, Qt.PenCapStyle.FlatCap)
        p.setPen(bd_pen)
        p.drawPath(path)
    elif preset_id == "pencil_sketchy_01":
        p.setPen(QPen(QColor("#60A5FA"), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
        p.setPen(QPen(QColor(96, 165, 250, 120), 1.0, Qt.PenStyle.DotLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path.translated(0.6, -1.2))
    elif preset_id == "pencil_sketchy_02":
        for dy_p, a_p in ((-1.3, 140), (0.0, 225), (1.3, 140)):
            p.setPen(QPen(QColor(96, 165, 250, a_p), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPath(path.translated(0.0, dy_p))
    elif preset_id == "pencil_flat":
        p.setPen(QPen(QColor(96, 165, 250, 175), 6.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        p.drawPath(path)
        p.setPen(QPen(QColor(24, 27, 34, 90), 1.1, Qt.PenStyle.DashLine))
        p.drawPath(path)
    elif preset_id == "pencil_shader":
        for w_sh, a_sh in ((9.5, 45), (6.0, 95), (3.0, 165)):
            p.setPen(QPen(QColor(96, 165, 250, a_sh), w_sh, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPath(path)
    elif preset_id == "pencil_noisy":
        p.setPen(Qt.PenStyle.NoPen)
        for k in range(34):
            pt = path.pointAtPercent(k / 33.0)
            ox = math.sin(k * 3.1) * 4.5
            oy = math.cos(k * 4.7) * 4.0
            p.setBrush(QBrush(QColor(96, 165, 250, 110 + (k * 37) % 120)))
            p.drawEllipse(QPointF(pt.x() + ox, pt.y() + oy), 0.85, 0.85)
    else:
        p.setPen(QPen(QColor("#E6EDF3"), 3.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)

    p.end()
    return QIcon(pm)


def make_abr_preview_icon(tip, dark_bg: bool = True) -> QIcon:
    """Build a crisp 76x18 thumbnail icon from an AbrBrushTip alpha mask."""
    import numpy as np
    from PySide6.QtGui import QImage

    if getattr(tip, "rgba", None) is not None:
        src_rgba = np.ascontiguousarray(tip.rgba, dtype=np.uint8)
        h, w = src_rgba.shape[:2]
        qimg = QImage(src_rgba.data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
    else:
        alpha = tip.alpha
        h, w = alpha.shape[:2]
        rgba = np.empty((h, w, 4), dtype=np.uint8)
        rgb = (230, 237, 243) if dark_bg else (24, 32, 48)
        rgba[..., 0], rgba[..., 1], rgba[..., 2] = rgb
        rgba[..., 3] = alpha
        qimg = QImage(rgba.data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
    pix = QPixmap.fromImage(qimg).scaled(
        76, 18, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
    )
    return QIcon(pix)


def make_shape_preview_icon(kind: str, size: int = 18) -> QIcon:
    """Render a crisp miniature vector icon for any DRAW_SHAPE_CATALOG shape."""
    key = f"shape_preview:{kind}:{size}"
    if key in _ICON_CACHE:
        return _ICON_CACHE[key]
    from src.core.model.shapes import ShapeStyle, make_named_shape_path

    pad = max(2.0, size * 0.14)
    vp = make_named_shape_path(kind, pad, pad, size - 2.0 * pad, size - 2.0 * pad, ShapeStyle())
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    qp = QPainterPath()
    pts = vp.points
    if pts:
        qp.moveTo(pts[0].pos.x, pts[0].pos.y)
        n = len(pts)
        seg_count = n if vp.closed else n - 1
        for i in range(seg_count):
            a = pts[i]
            b = pts[(i + 1) % n]
            if a.handle_out is not None or b.handle_in is not None:
                c1 = a.handle_out if a.handle_out is not None else a.pos
                c2 = b.handle_in if b.handle_in is not None else b.pos
                qp.cubicTo(c1.x, c1.y, c2.x, c2.y, b.pos.x, b.pos.y)
            else:
                qp.lineTo(b.pos.x, b.pos.y)
        if vp.closed:
            qp.closeSubpath()
    p.setBrush(QColor(56, 189, 248, 55))
    p.setPen(QPen(QColor("#E6EDF3"), 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawPath(qp)
    p.end()
    ico = QIcon(pm)
    _ICON_CACHE[key] = ico
    return ico


def get_all_brush_entries(dark_bg: bool = True) -> list[tuple[str, str, QIcon]]:
    """Return (preset_id, label, icon) for built-in presets plus all saved .abr brushes."""
    from src.core.brushes.abr_loader import load_saved_abr_packs

    out: list[tuple[str, str, QIcon]] = [
        (pid, plbl, make_brush_preview_icon(pid)) for pid, plbl in BRUSH_PRESETS
    ]
    for tip in load_saved_abr_packs():
        out.append((tip.preset_id, f"{tip.pack_name} — {tip.name}", make_abr_preview_icon(tip, dark_bg=dark_bg)))
    return out
