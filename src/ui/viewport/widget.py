from __future__ import annotations

from collections import OrderedDict
import math
import time

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import (
    QBrush,
    QColor,
    QContextMenuEvent,
    QCursor,
    QDragEnterEvent,
    QDropEvent,
    QImage,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QTabletEvent,
    QTransform,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QMenu,
    QPlainTextEdit,
    QWidget,
)

from src.core.interpolation.evaluator import (
    evaluate_camera,
    evaluate_layer_transform,
    evaluate_track,
)
from src.core.math.vec2 import Vec2
from src.core.model.layers import BoneLayer, GroupLayer, ImageLayer, Layer, SwitchLayer, TextLayer, VectorLayer, WindLayer
from src.core.model.shapes import VectorPath, VectorPoint
from src.core.model.types import ShapeStyle, ToolType
from src.engine.renderer import render_document_frame
from src.engine.rendering import invalidate_layer_fx_cache
from src.state.studio_state import StudioState
from src.ui.components.contextual_bar import IsolationBanner
from src.ui.theme import is_light_mode
from src.ui.viewport.geometry import ViewportGeometry
from src.ui.viewport.overlays import (
    BoneOverlay,
    Gizmo3DOverlay,
    GuidesOverlay,
    MotionPathOverlay,
    PuppetOverlay,
    VectorOverlay,
)
from src.ui.viewport.snapping import SnapEngine
from src.ui.viewport.tools import (
    CameraToolMixin,
    DrawToolMixin,
    FillToolMixin,
    LayerToolMixin,
    RiggingToolMixin,
    Scene3DToolMixin,
    SpecialToolMixin,
    ViewportToolRegistry,
    WorkspaceToolMixin,
)


class ViewportWidget(
    DrawToolMixin,
    FillToolMixin,
    RiggingToolMixin,
    SpecialToolMixin,
    LayerToolMixin,
    CameraToolMixin,
    Scene3DToolMixin,
    WorkspaceToolMixin,
    QWidget,
):
    """Interactive 2D animation stage with pan/zoom, drawing, and bone posing."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self.setMinimumSize(140, 100)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self._view_zoom = 0.65
        self._view_pan = QPointF(40.0, 20.0)
        self._view_rotation = 0.0
        self._has_auto_fitted = False
        self._dragging = False
        self._panning = False
        self._space_held = False
        self._show_camera_guides = True
        self._show_rulers = True
        self._show_guides = True
        self._show_safe_margins = False
        self._show_rule_of_thirds = False
        self._show_center_crosshair = False
        self._show_camera_path = False
        self._snap_to_grid = False
        self._grid_size: float = 20.0
        self._guides_h: list[float] = []
        self._guides_v: list[float] = []
        self._dragging_guide: tuple[str, int] | None = None
        self._active_snap_x: float | None = None
        self._active_snap_y: float | None = None
        self._active_spacing_guides: list[tuple[str, float, float, float, float]] = []
        self._active_3d_snap_lines: list[tuple[tuple[float, float, float], tuple[float, float, float], str]] = []
        self._drag_layer_start_xy: tuple[float, float] | None = None
        self._drag_layer_start_bounds: QRectF | None = None
        self._radius_start_rect: tuple[float, float, float, float] | None = None
        self._camera_preview_mode = False
        self._camera_submode = "track"
        self._tracing_image: QImage | None = None

        self._drag_start_screen = QPointF()
        self._drag_start_stage = Vec2()
        self._drag_curr_stage = Vec2()
        self._prev_stage_pt = Vec2()
        self._last_tablet_pressure: float | None = None

        self._brush_points: list[Vec2] = []
        self._brush_pressures: list[float] = []
        self._brush_raw_pt: Vec2 | None = None
        self._pen_points: list[VectorPoint] = []
        self._pen_active_path: tuple[int, int] | None = None
        self._pen_dragging_handles: bool = False
        self._orbiting_3d: bool = False
        self._drag_bone_tip = False
        self._bone_drag_handle: str | None = None
        self._bone_drag_start_pos: Vec2 | None = None
        self._bone_drag_start_strength: float = 100.0
        self._bone_drag_start_offset: Vec2 = Vec2()
        self._noise_orig_pts: dict[tuple[int, int], tuple[Vec2, Vec2 | None, Vec2 | None]] = {}
        self._reparent_child_id: str | None = None
        self._reparent_prev_selected: str | None = None
        self._active_motion_edit: tuple | None = None
        self._selected_motion_keyframe: int | None = None
        self._selected_motion_x_frames: set[tuple[str, int]] = set()
        self._marquee_selecting_motion_x: bool = False
        self._marquee_base_motion_x: set[tuple[str, int]] = set()
        self._motion_curv_base: float = 0.55
        self._image_mask_radius: float = 28.0
        self._image_mask_softness: float = 0.55
        self._image_mask_opacity: float = 1.0
        self._image_mask_mode: str = "erase"
        self._active_crop_handle: str | None = None
        self._motion_path_samples: list[tuple[int, int, int, QPointF]] = []
        self._bone_motion_samples: list[tuple[int, int, int, QPointF]] = []
        self._motion_key_pts: list[tuple[str, int, QPointF]] = []
        self._motion_x_pts: list[tuple[str, int, int, int, QPointF]] = []
        self._motion_handle_pts: list[tuple[int, int, int, QPointF]] = []
        self._editing_vector_layer_id: str | None = None
        self._editing_path_idx: int | None = None
        self._inline_text_edit: QPlainTextEdit | None = None
        self._editing_text_layer_id: str | None = None
        self._inline_text_orig: str = ""
        self._inline_text_syncing: bool = False
        self._active_vector_point: tuple[int, int] | None = None
        self._selected_vector_points: set[tuple[int, int]] = set()
        self._show_bound_overlay: bool = True
        self._marquee_selecting_points: bool = False
        self._lasso_mode: bool = False
        self._active_lasso_drag: bool = False
        self._lasso_points: list[Vec2] = []
        self._marquee_base_points: set[tuple[int, int]] = set()
        self._marquee_world_pts_cache: list[tuple[tuple[int, int], QPointF]] = []
        self._marquee_selecting_bones: bool = False
        self._marquee_base_bones: list[str] = []
        self._point_drag_orig_pos: dict[tuple[int, int], Vec2] = {}
        self._point_drag_dirty: bool = False
        self._active_vector_handle: tuple[int, int, str] | None = None
        self._active_scale_handle: str | None = None
        self._scale_start_bounds: QRectF | None = None
        self._scale_start_xy: tuple[float, float] = (0.0, 0.0)
        self._scale_start_sx = 1.0
        self._scale_start_sy = 1.0
        self._scale_start_rot = 0.0
        self._pt_box_handle: str | None = None
        self._pt_box_start_bounds: QRectF | None = None
        self._pt_box_snapshot: dict[tuple[int, int], tuple[Vec2, Vec2 | None, Vec2 | None, Vec2]] = {}
        self._pt_box_rot_deg: float = 0.0
        self._pt_box_base_rot_deg: float = 0.0
        self._pt_box_persistent_rot: dict[tuple[str, frozenset[tuple[int, int]]], float] = {}
        self._pt_box_base_scale: tuple[float, float] = (1.0, 1.0)
        self._pt_box_persistent_scale: dict[tuple[str, frozenset[tuple[int, int]]], tuple[float, float]] = {}
        self._pt_box_pivot: Vec2 | None = None
        self._pt_box_pivot_start: Vec2 | None = None
        self._curvature_start_vals: dict[tuple[int, int], float] = {}
        self._warp_orig_pts: list | None = None
        self._warp_bounds: tuple[float, float, float, float] | None = None
        self._hover_stage_pt: Vec2 | None = None
        self._live_corner_drag: dict | None = None
        self._hover_live_corner: int | None = None
        self._active_live_corners: set[int] = set()
        self._active_live_corner_target: tuple[str, int] | None = None
        self._active_puppet_pin_id: str | None = None
        self._hover_puppet_pin_id: str | None = None
        self._puppet_drag_mode: str | None = None
        self._puppet_pin_start: tuple[float, float, float] = (0.0, 0.0, 0.0)
        self._gizmo_3d_drag: dict | None = None
        self._gizmo_3d_hover_axis: str | None = None
        self._shape_badge_rects: list[tuple[int, QRectF]] = []
        self._checker_brush: QBrush | None = None
        self._scene_rev: int = 0
        self._stage_cache_pm: QPixmap | None = None
        self._stage_cache_key: tuple | None = None
        self._stage_cache_pan: QPointF = QPointF()
        self._stage_cache_zoom: float = 1.0
        self._stage_cache_size: QSize = QSize()
        self._frame_lru_cache: OrderedDict[tuple, tuple[QPixmap, int]] = OrderedDict()
        self._frame_lru_bytes: int = 0
        _low_ram = bool(getattr(self._state, "low_ram_mode", False))
        self._frame_lru_max_bytes: int = (20 if _low_ram else 48) * 1024 * 1024
        self._frame_lru_max_items: int = 16 if _low_ram else 36
        self._drag_active_layer_cache: tuple | None = None
        self._last_render_ms: float = 0.0
        self._eyedropper_hover_pos: QPointF | None = None
        self._eyedropper_hover_color: QColor | None = None
        self._hover_layer_rect: QRectF | None = None
        self._hover_layer_name: str = ""
        self._hover_layer_id: str | None = None
        self._hud_text: str = ""
        self._sb_layer_id: str | None = None
        self._sb_path_indices: list[int] = []
        self._sb_subtract_mode: bool = False
        self._sb_hover_idx: int | None = None
        self._force_crisp_rerender: bool = False
        self._crisp_zoom_timer = QTimer(self)
        self._crisp_zoom_timer.setSingleShot(True)
        self._crisp_zoom_timer.setInterval(120)
        self._crisp_zoom_timer.timeout.connect(self._on_crisp_zoom_timeout)

        self._isolation_banner = IsolationBanner(self._state, self)
        self._geom = ViewportGeometry(self)
        self._snap_engine = SnapEngine(self)
        self._guides_overlay = GuidesOverlay(self)
        self._vector_overlay = VectorOverlay(self)
        self._bone_overlay = BoneOverlay(self)
        self._motion_overlay = MotionPathOverlay(self)
        self._gizmo_3d_overlay = Gizmo3DOverlay(self)
        self._puppet_overlay = PuppetOverlay(self)
        self._tool_registry = ViewportToolRegistry(self)

        self._fitted_doc_id: int = id(self._state.doc)
        self._state.scene_dirty.connect(self._on_scene_dirty)
        self._state.frame_changed.connect(
            lambda _f: (
                setattr(self, "_hover_layer_rect", None),
                setattr(self, "_hover_layer_id", None),
                self._sync_overlay_widgets(),
                self.update(),
            )
        )
        self._state.selection_changed.connect(lambda: (self._sync_vector_edit_state(), self._sync_overlay_widgets()))
        self._state.tool_changed.connect(
            lambda _t: (self._sync_vector_edit_state(), self._apply_tool_cursor(), self._sync_overlay_widgets(), self.update())
        )
        self._apply_tool_cursor()
        self._state.document_changed.connect(self._on_document_changed_cache)

    def _sync_vector_edit_state(self) -> None:
        if (
            self._editing_vector_layer_id != self._state.selected_layer_id
            or self._state.active_tool in (
                ToolType.SELECT_BONE,
                ToolType.POSE_BONE,
                ToolType.ADD_BONE,
                ToolType.IK_POSE,
                ToolType.TRANSFORM,
                ToolType.HAND,
                ToolType.ZOOM_WORKSPACE,
                ToolType.ROTATE_WORKSPACE,
                ToolType.ORBIT_WORKSPACE,
                ToolType.PANTILT_WORKSPACE,
                ToolType.CAMERA,
                ToolType.ZOOM_CAMERA,
                ToolType.ROLL_CAMERA,
                ToolType.PANTILT_CAMERA,
                ToolType.ORBIT_CAMERA,
                ToolType.DOLLY_CAMERA,
                ToolType.FOCUS_CAMERA,
                ToolType.FLY_CAMERA,
            )
        ):
            self._editing_vector_layer_id = None
            self._editing_path_idx = None
            self._active_vector_point = None
            self._selected_vector_points.clear()
            self._marquee_selecting_points = False
            self._marquee_selecting_motion_x = False
            self._marquee_base_motion_x.clear()
            self._marquee_base_points.clear()
            self._point_drag_orig_pos.clear()
            self._active_vector_handle = None
            self._pen_points.clear()
            self._pen_active_path = None
            self._pt_box_handle = None
            self._pt_box_start_bounds = None
            self._pt_box_snapshot.clear()
            self._pt_box_rot_deg = 0.0
            self._pt_box_pivot = None
            self._pt_box_pivot_start = None
        self._live_corner_drag = None
        self._hover_live_corner = None
        if self._active_live_corner_target is not None:
            _lc_info = self._get_live_corner_box_info()
            if _lc_info is None or (_lc_info["layer"].id, _lc_info["path_idx"]) != self._active_live_corner_target:
                self._active_live_corners.clear()
                self._active_live_corner_target = None
        if self._state.active_tool != ToolType.SELECT_SHAPE:
            self._shape_badge_rects.clear()
        tree_picked = getattr(self._state, "_shape_tree_picked", None)
        if tree_picked is not None:
            self._state._shape_tree_picked = None
            tp_lyr_id, tp_idx = tree_picked
            tp_lyr = self._state.doc.find_layer(tp_lyr_id)
            if isinstance(tp_lyr, VectorLayer) and 0 <= tp_idx < len(tp_lyr.paths):
                if self._state.active_tool not in (
                    ToolType.TRANSFORM_POINTS,
                    ToolType.SELECT,
                    ToolType.SELECT_SHAPE,
                    ToolType.CURVATURE,
                    ToolType.LINE_WIDTH,
                    ToolType.BIND_POINTS,
                    ToolType.EYEDROPPER,
                    ToolType.PAINT_BUCKET,
                ):
                    self._state.set_tool(ToolType.TRANSFORM_POINTS)
                self._editing_vector_layer_id = tp_lyr.id
                self._editing_path_idx = None
                self._active_vector_point = None
                self._selected_vector_points = {
                    (tp_idx, pti) for pti in range(len(tp_lyr.paths[tp_idx].points))
                }
                self._pt_box_pivot = None
                self._pt_box_rot_deg = 0.0
                self._state.live_transform_changed.emit()
                self.update()
        pasted = getattr(self._state, "_just_pasted_paths", None)
        if pasted is not None:
            self._state._just_pasted_paths = None
            p_lyr_id, p_indices = pasted
            if (
                self._state.active_tool in (ToolType.TRANSFORM_POINTS, ToolType.SELECT)
                and p_lyr_id == self._state.selected_layer_id
            ):
                lyr = self._state.doc.find_layer(p_lyr_id)
                if isinstance(lyr, VectorLayer):
                    self._editing_vector_layer_id = lyr.id
                    self._editing_path_idx = None
                    self._selected_vector_points = {
                        (pi, pti)
                        for pi in p_indices
                        if 0 <= pi < len(lyr.paths)
                        for pti in range(len(lyr.paths[pi].points))
                    }
                    self._active_vector_point = None
        self.update()

    def _sync_selected_path_indices_from_points(self, layer: VectorLayer | None) -> None:
        if isinstance(layer, VectorLayer) and layer.paths and self._selected_vector_points:
            p_ids = sorted({pi for (pi, _pti) in self._selected_vector_points if 0 <= pi < len(layer.paths)})
        else:
            p_ids = []
        self._state.selected_path_indices = p_ids
        self._state.selected_path_idx = p_ids[-1] if p_ids else None

    def _get_editable_vector_layer(self) -> VectorLayer | None:
        if self._editing_vector_layer_id and self._editing_vector_layer_id == self._state.selected_layer_id:
            layer = self._state.doc.find_layer(self._editing_vector_layer_id)
            if isinstance(layer, VectorLayer) and layer.visible:
                return layer
        if self._state.active_tool in (
            ToolType.SELECT,
            ToolType.BIND_POINTS,
            ToolType.TRANSFORM_POINTS,
            ToolType.PERSPECTIVE_POINTS,
            ToolType.SHEAR_POINTS,
            ToolType.BEND_POINTS,
            ToolType.CURVATURE,
            ToolType.LINE_WIDTH,
            ToolType.MAGNET,
            ToolType.POINT_REDUCTION,
            ToolType.PEN,
            ToolType.BRUSH,
            ToolType.BLOB_BRUSH,
            ToolType.ERASER,
            ToolType.DELETE_EDGE,
            ToolType.NOISE,
            ToolType.SELECT_SHAPE,
            ToolType.PAINT_BUCKET,
            ToolType.CREATE_SHAPE,
            ToolType.DELETE_SHAPE,
            ToolType.HIDE_EDGE,
            ToolType.STROKE_EXPOSURE,
            ToolType.CURVE_PROFILE,
            ToolType.COLOR_POINTS,
            ToolType.GRADIENT,
        ):
            layer = self._state.get_selected_layer()
            if isinstance(layer, SwitchLayer) and layer.visible:
                active_id = str(evaluate_track(layer.active_child_track, float(self._state.current_frame)))
                child = next((c for c in layer.children if c.id == active_id and isinstance(c, VectorLayer) and c.visible), None)
                if child is None:
                    child = next((c for c in layer.children if isinstance(c, VectorLayer) and c.visible), None)
                return child
            if isinstance(layer, VectorLayer) and layer.visible:
                return layer
        return None

    def _draw_bound_overlay(self, painter: QPainter) -> None:
        """When Bind Points (I) + Show Bound is active, highlight all bound objects and points on canvas."""
        self._vector_overlay.draw_bound_overlay(painter)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            super().mouseDoubleClickEvent(event)
            return
        if self._state.active_tool == ToolType.GRADIENT:
            gh = self._tool_registry._handlers.get(ToolType.GRADIENT)
            if gh is not None and gh.on_double_click(event, self._screen_to_stage(event.position())):
                event.accept()
                return
        if self._state.active_tool == ToolType.PEN and (self._pen_points or self._pen_active_path is not None):
            self._finish_pen_path(closed=False)
            self._pen_active_path = None
            self.update()
            event.accept()
            return
        stage_pt = self._screen_to_stage(event.position())
        frame = float(self._state.current_frame)
        if self._state.active_tool in (ToolType.TRANSFORM, ToolType.SELECT, ToolType.TEXT):
            sel_lyr = self._state.get_selected_layer()
            if isinstance(sel_lyr, TextLayer) and sel_lyr.visible and not sel_lyr.locked:
                srect = self._compute_layer_bounds(sel_lyr, frame)
                if srect is not None and srect.adjusted(-10, -10, 10, 10).contains(QPointF(stage_pt.x, stage_pt.y)):
                    self._begin_inline_text_edit(sel_lyr)
                    event.accept()
                    return
            hit_t = self._pick_layer_at(stage_pt)
            if isinstance(hit_t, TextLayer) and not hit_t.locked:
                self._begin_inline_text_edit(hit_t)
                event.accept()
                return
        if self._state.active_tool in (
            ToolType.SELECT_BONE, ToolType.POSE_BONE, ToolType.IK_POSE,
            ToolType.ADD_BONE, ToolType.BONE_STRENGTH, ToolType.OFFSET_BONE,
            ToolType.REPARENT_BONE, ToolType.BIND_POINTS, ToolType.SKETCH_BONES,
        ):
            hit_b = self._hit_test_any_bone(stage_pt)
            if hit_b is not None:
                bl, bid = hit_b
                self._state.select_layer(bl.id)
                self._state.select_bone(bid)
                bone = bl.get_bone(bid)
                if bone is not None:
                    from src.ui.dialogs.bone_constraints_dialog import BoneConstraintsDialog
                    dlg = BoneConstraintsDialog(self._state, bl, bone, self)
                    dlg.exec()
                    event.accept()
                    return
        layer = self._state.get_selected_layer()
        hit_any = self._pick_layer_at(stage_pt)
        if self._state.active_tool in (ToolType.TRANSFORM, ToolType.SELECT):
            hov_lyr = None
            if (
                self._hover_layer_id
                and self._hover_layer_rect is not None
                and self._hover_layer_rect.adjusted(-6, -6, 6, 6).contains(QPointF(stage_pt.x, stage_pt.y))
            ):
                hov_lyr = self._state.doc.find_layer(self._hover_layer_id)
            if hov_lyr is None:
                hov_lyr = hit_any
            if hov_lyr is not None and hov_lyr.id != (layer.id if layer is not None else None):
                self._hover_layer_rect = None
                self._hover_layer_name = ""
                self._hover_layer_id = None
                self._state.selected_path_idx = None
                self._editing_path_idx = None
                self._state.select_layer(hov_lyr.id)
                self._sync_overlay_widgets()
                self.update()
                return
        if hit_any is not None and isinstance(hit_any, (GroupLayer, BoneLayer)) and self._state.active_tool in (ToolType.TRANSFORM, ToolType.SELECT):
            self._state.set_isolation_group(hit_any.id)
            self._sync_overlay_widgets()
            self.update()
            return
        if layer is None or not isinstance(layer, VectorLayer):
            if hit_any is not None:
                layer = hit_any
                self._state.select_layer(hit_any.id)
        if isinstance(layer, VectorLayer) and layer.paths:
            inv, inv_ok = self._get_layer_world_qtransform(layer, frame).inverted()
            if inv_ok:
                local_pt = inv.map(QPointF(stage_pt.x, stage_pt.y))
                for p_idx in range(len(layer.paths) - 1, -1, -1):
                    vp = layer.paths[p_idx]
                    if not vp.points:
                        continue
                    qp = self._build_animated_local_qpath(layer, vp, frame)
                    hit_ok = qp.contains(local_pt) if vp.closed else qp.boundingRect().adjusted(-6, -6, 6, 6).contains(local_pt)
                    if hit_ok:
                        self._state.selected_layer_id = layer.id
                        self._state.selected_path_idx = p_idx
                        self._editing_vector_layer_id = layer.id
                        self._editing_path_idx = p_idx
                        self._state.selection_changed.emit()
                        self.update()
                        return
        # Double-clicking empty space exits sub-path isolation
        # and clears Transform Points selection/box
        if self._state.active_tool == ToolType.TRANSFORM_POINTS:
            self._selected_vector_points.clear()
            self._active_vector_point = None
            self._active_vector_handle = None
            self._pt_box_handle = None
            self._pt_box_start_bounds = None
            self._pt_box_snapshot.clear()
            self._pt_box_rot_deg = 0.0
            self._pt_box_pivot = None
            self._pt_box_pivot_start = None
        if self._state.selected_path_idx is not None:
            self._state.selected_path_idx = None
            self._editing_path_idx = None
            self._state.selection_changed.emit()
        elif getattr(self._state, "isolated_group_id", None) is not None and self._pick_layer_at(stage_pt) is None:
            self._state.set_isolation_group(None)
        self._sync_overlay_widgets()
        self.update()

    def _screen_to_stage(self, pos: QPointF) -> Vec2:
        if abs(self._view_rotation) > 1e-4:
            vc = QPointF(self.width() * 0.5, self.height() * 0.5)
            dx, dy = pos.x() - vc.x(), pos.y() - vc.y()
            rad = math.radians(-self._view_rotation)
            pos = QPointF(
                vc.x() + dx * math.cos(rad) - dy * math.sin(rad),
                vc.y() + dx * math.sin(rad) + dy * math.cos(rad),
            )
        x = (pos.x() - self._view_pan.x()) / max(0.001, self._view_zoom)
        y = (pos.y() - self._view_pan.y()) / max(0.001, self._view_zoom)
        return Vec2(x, y)

    def _apply_view_transform(self, p: QPainter) -> None:
        if abs(self._view_rotation) > 1e-4:
            vc = QPointF(self.width() * 0.5, self.height() * 0.5)
            p.translate(vc)
            p.rotate(self._view_rotation)
            p.translate(-vc)
        p.translate(self._view_pan)
        p.scale(self._view_zoom, self._view_zoom)

    def zoom_in(self) -> None:
        self._view_zoom = min(32.0, self._view_zoom * 1.2)
        self.update()

    def zoom_out(self) -> None:
        self._view_zoom = max(0.005, self._view_zoom * 0.83)
        self.update()

    def reset_view(self) -> None:
        self.fit_to_view()

    def fit_to_view(self) -> None:
        doc = self._state.doc
        w = max(1.0, float(doc.width))
        h = max(1.0, float(doc.height))
        vw = max(100.0, float(self.width()) - 40.0)
        vh = max(80.0, float(self.height()) - 40.0)
        z = max(0.005, min(vw / w, vh / h) * 0.92)
        self._view_zoom = z
        self._view_rotation = 0.0
        self._view_pan = QPointF((self.width() - w * z) * 0.5, (self.height() - h * z) * 0.5)
        self.update()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if not self._has_auto_fitted and self.width() > 50 and self.height() > 50:
            self._has_auto_fitted = True
            self.fit_to_view()

    def set_tracing_image(self, path: str | None) -> None:
        if not path:
            self._tracing_image = None
        else:
            img = QImage(path)
            self._tracing_image = None if img.isNull() else img
        self.update()

    def _current_style(self) -> ShapeStyle:
        sw = max(0.0, float(getattr(self._state, "active_stroke_width", max(1.0, self._state.brush_size * 0.4))))
        draw_fill = bool(getattr(self._state, "draw_auto_fill", True))
        draw_stroke = bool(getattr(self._state, "draw_auto_stroke", True)) and sw > 0.0
        return ShapeStyle(
            fill_enabled=draw_fill,
            fill_color=self._state.active_fill_color,
            stroke_enabled=draw_stroke,
            stroke_color=self._state.active_stroke_color,
            stroke_width=sw,
            brush_preset=getattr(self._state, "brush_preset", "none"),
        )

    def _clear_frame_lru_cache(self) -> None:
        self._frame_lru_cache.clear()
        self._frame_lru_bytes = 0

    def _set_dragging(self, active: bool) -> None:
        self._dragging = active
        self._state.is_interacting = active
        if not active:
            self._drag_split_cache = None
            self._drag_active_layer_cache = None

    def _find_root_layer_id(self, target_id: str | None) -> str | None:
        if not target_id:
            return None
        def _contains(node, tid: str) -> bool:
            if node.id == tid:
                return True
            return any(_contains(ch, tid) for ch in (getattr(node, "children", None) or []))
        for r in self._state.doc.layers:
            if _contains(r, target_id):
                return r.id
        return None

    def _invalidate_layer_family_fx(self, layer_id: str | None) -> None:
        keep_vec = self._state.active_tool in (
            ToolType.TRANSFORM, ToolType.SET_ORIGIN, ToolType.ROTATE_LAYER_XY, ToolType.SHEAR_LAYER,
            ToolType.CAMERA, ToolType.ZOOM_CAMERA, ToolType.ROLL_CAMERA, ToolType.PANTILT_CAMERA,
            ToolType.ORBIT_CAMERA, ToolType.DOLLY_CAMERA, ToolType.FOCUS_CAMERA, ToolType.FLY_CAMERA,
        ) and not (self._state.selected_path_idx is not None or bool(getattr(self._state, "selected_path_indices", None)))
        if not layer_id:
            invalidate_layer_fx_cache(keep_vector_cache=keep_vec)
            return
        invalidate_layer_fx_cache(layer_id, keep_vector_cache=keep_vec)
        doc = self._state.doc

        def _walk_parent(nodes: list, target: str, path: list[str]) -> list[str] | None:
            for n in nodes:
                cur = [*path, n.id]
                if n.id == target:
                    return cur
                ch = getattr(n, "children", None)
                if ch:
                    res = _walk_parent(ch, target, cur)
                    if res is not None:
                        return res
            return None

        anc = _walk_parent(doc.layers, layer_id, [])
        if anc:
            for aid in anc:
                invalidate_layer_fx_cache(aid, keep_vector_cache=keep_vec)
        node = doc.find_layer(layer_id)
        if node is not None and getattr(node, "children", None):
            stack = list(node.children)
            while stack:
                c = stack.pop()
                invalidate_layer_fx_cache(c.id, keep_vector_cache=keep_vec)
                if getattr(c, "children", None):
                    stack.extend(c.children)

    def _on_scene_dirty(self) -> None:
        self._scene_rev += 1
        self._clear_frame_lru_cache()
        if self._state.is_interacting:
            self._invalidate_layer_family_fx(self._state.selected_layer_id)
        else:
            self._drag_split_cache = None
            self._drag_active_layer_cache = None
            self._invalidate_layer_family_fx(self._state.selected_layer_id)
        self._sync_overlay_widgets()
        self.update()

    def _sync_overlay_widgets(self) -> None:
        if self._editing_text_layer_id is not None:
            if self._state.selected_layer_id != self._editing_text_layer_id:
                self._commit_inline_text_edit(cancel=False)
            else:
                self._position_inline_text_editor()
        iso_id = getattr(self._state, "isolated_group_id", None)
        if iso_id:
            grp = self._state.doc.find_layer(iso_id)
            if grp is not None:
                self._isolation_banner.set_group_name(grp.name)
                bx = max(8, (self.width() - self._isolation_banner.width()) // 2)
                self._isolation_banner.move(bx, 8)
                self._isolation_banner.show()
            else:
                self._isolation_banner.hide()
        else:
            self._isolation_banner.hide()

    def _get_view_qtransform(self) -> QTransform:
        qt = QTransform()
        self._apply_view_transform_on_qtf(qt)
        return qt

    def _apply_view_transform_on_qtf(self, qt: QTransform) -> None:
        if abs(self._view_rotation) > 1e-4:
            vcx, vcy = self.width() * 0.5, self.height() * 0.5
            qt.translate(vcx, vcy)
            qt.rotate(self._view_rotation)
            qt.translate(-vcx, -vcy)
        qt.translate(self._view_pan.x(), self._view_pan.y())
        qt.scale(self._view_zoom, self._view_zoom)

    def apply_memory_settings(self, low_ram: bool) -> None:
        """Apply normal vs. Low-RAM frame LRU cache budget immediately."""
        self._frame_lru_max_bytes = (20 if low_ram else 48) * 1024 * 1024
        self._frame_lru_max_items = 16 if low_ram else 36
        while self._frame_lru_bytes > self._frame_lru_max_bytes or len(self._frame_lru_cache) > self._frame_lru_max_items:
            if not self._frame_lru_cache:
                self._frame_lru_bytes = 0
                break
            _, (_, old_b) = self._frame_lru_cache.popitem(last=False)
            self._frame_lru_bytes = max(0, self._frame_lru_bytes - old_b)

    def evict_doc_view_memory(self, doc_obj_id: int) -> None:
        """Remove saved pan/zoom/rotation state for a closed document tab."""
        views = self.__dict__.get("_doc_view_memory")
        if views is not None:
            views.pop(doc_obj_id, None)

    def _on_document_changed_cache(self) -> None:
        self._scene_rev += 1
        self._stage_cache_pm = None
        self._stage_cache_key = None
        self._clear_frame_lru_cache()
        self._drag_split_cache = None
        self._drag_active_layer_cache = None
        self._last_render_ms = 0.0
        self._pt_box_persistent_rot.clear()
        self._pt_box_persistent_scale.clear()
        invalidate_layer_fx_cache()
        cur_doc_id = id(self._state.doc)
        prev_doc_id = getattr(self, "_fitted_doc_id", None)
        if cur_doc_id != prev_doc_id:
            # Remember each tab's own pan/zoom/rotation so switching tabs never re-centers an existing project
            views = self.__dict__.setdefault("_doc_view_memory", {})
            if prev_doc_id is not None:
                views[prev_doc_id] = (self._view_zoom, QPointF(self._view_pan), self._view_rotation)
            self._fitted_doc_id = cur_doc_id
            saved = views.get(cur_doc_id)
            if saved is not None:
                self._view_zoom, self._view_pan, self._view_rotation = saved[0], QPointF(saved[1]), saved[2]
                self.update()
            else:
                self.fit_to_view()
                self._schedule_settled_refit()
        else:
            self.update()

    def _schedule_settled_refit(self) -> None:
        """New tab: layout (docks/timeline) settles after the switch, so re-fit once with the final size
        unless the user already panned/zoomed. Prevents the stage appearing off-center then jumping."""
        from PySide6.QtCore import QTimer

        snap = [(self._view_zoom, self._view_pan.x(), self._view_pan.y(), self._view_rotation)]
        doc_id = self._fitted_doc_id

        def _refit() -> None:
            from shiboken6 import isValid
            if not isValid(self) or doc_id != self._fitted_doc_id:
                return
            cur = (self._view_zoom, self._view_pan.x(), self._view_pan.y(), self._view_rotation)
            if cur == snap[0]:
                self.fit_to_view()
                snap[0] = (self._view_zoom, self._view_pan.x(), self._view_pan.y(), self._view_rotation)

        QTimer.singleShot(0, self, _refit)
        QTimer.singleShot(160, self, _refit)

    def _emit_slow_render_diag(self, dt_ms: float, eff_scale: float, eff_qual: str) -> None:
        from src.core.model.layers import VectorLayer
        from src.engine.rendering import has_layer_style_fx
        from src.ui.panels.console.console_panel import log_event

        doc = self._state.doc
        n_layers = 0
        n_fx = 0
        n_paths = 0
        n_pts = 0
        stack = list(doc.layers)
        while stack:
            lyr = stack.pop()
            n_layers += 1
            if has_layer_style_fx(lyr):
                n_fx += 1
            if isinstance(lyr, VectorLayer):
                n_paths += len(lyr.paths)
                n_pts += sum(len(vp.points) for vp in lyr.paths)
            ch = getattr(lyr, "children", None)
            if ch:
                stack.extend(ch)
        reasons: list[str] = []
        if n_layers > 100:
            reasons.append(f"many_layers={n_layers}")
        if n_fx > 4:
            reasons.append(f"layer_fx={n_fx}")
        if n_pts > 2500:
            reasons.append(f"dense_points={n_pts}")
        if not reasons:
            reasons.append(f"layers={n_layers}, shapes={n_paths}, pts={n_pts}")
        fps_est = 1000.0 / max(1.0, dt_ms)
        log_event(
            "PERF",
            f"Slow frame {dt_ms:.0f}ms ({fps_est:.1f} fps) | scale={eff_scale:.2f} qual={eff_qual} | {', '.join(reasons)}",
        )

    def _on_crisp_zoom_timeout(self) -> None:
        self._force_crisp_rerender = True
        self.update()

    def paintEvent(self, _event) -> None:
        self._paint_pass_id = getattr(self, "_paint_pass_id", 0) + 1
        self._in_paint_pass = True
        painter = QPainter(self)
        try:
            self._paint_viewport(painter)
        finally:
            self._in_paint_pass = False
            if painter.isActive():
                painter.end()

    def _paint_viewport(self, painter: QPainter) -> None:
        painter.fillRect(self.rect(), QColor("#DCE1EA" if is_light_mode() else "#181B22"))

        is_preview = self._camera_preview_mode
        cache_key = (
            self._scene_rev,
            float(self._state.current_frame),
            is_preview,
            False if is_preview else self._state.show_bones,
            False if is_preview else self._state.onion_skin,
            (
                int(getattr(self._state, "onion_before", 2)),
                int(getattr(self._state, "onion_after", 1)),
                int(getattr(self._state, "onion_step", 1)),
                round(float(getattr(self._state, "onion_opacity", 0.28)), 2),
            ) if (not is_preview and self._state.onion_skin) else None,
            None if is_preview else self._state.selected_bone_id,
            tuple(self._state.selected_bone_ids) if not is_preview else (),
            self._state.show_subtitles,
            self._state.display_quality,
            True if is_preview else self._state.show_fills,
            True if is_preview else self._state.show_strokes,
            True if is_preview else self._state.show_images,
            False if is_preview else self._state.fade_unselected_layers,
            self._state.selected_layer_id,
            round(self._state.view_3d_progress, 3),
            round(self._state.view_3d_pitch, 2),
            round(self._state.view_3d_yaw, 2),
            round(float(getattr(self._state, "view_3d_explode", 0.0)), 3),
            bool(getattr(self._state, "view_3d_show_grid", True)),
            bool(getattr(self._state, "view_3d_show_planes", False)),
            round(self._view_rotation, 2),
            round(float(self.devicePixelRatioF()), 2),
            bool(getattr(self._state, "pattern_preview", False)),
            getattr(self._state, "isolated_group_id", None),
        )

        is_marquee_only = bool(
            self._marquee_selecting_points
            or self._marquee_selecting_bones
            or getattr(self, "_marquee_selecting_layers", False)
            or self._active_lasso_drag
        )
        is_live_drag = (not is_marquee_only) and (
            self._orbiting_3d
            or self._gizmo_3d_drag is not None
            or self._live_corner_drag is not None
            or self._pt_box_handle is not None
            or self._active_vector_point is not None
            or self._active_vector_handle is not None
            or getattr(self, "_motion_drag_handle", None) is not None
            or getattr(self, "_motion_drag_frame", None) is not None
            or (
                self._dragging
                and self._state.active_tool not in (
                    ToolType.SELECT,
                    ToolType.SELECT_SHAPE,
                    ToolType.SELECT_BONE,
                    ToolType.HAND,
                    ToolType.ZOOM_WORKSPACE,
                )
            )
        )

        # Fast-path: reuse cached stage pixmap ONLY if it covers the entire viewport (never crop on zoom-out/pan)
        can_use_cache = (
            not is_live_drag
            and not self._force_crisp_rerender
            and self._stage_cache_pm is not None
            and self._stage_cache_key == cache_key
            and self.width() > 0
            and self.height() > 0
        )
        same_view = False
        rel_scale = 1.0
        dx = 0.0
        dy = 0.0
        if can_use_cache:
            same_view = (
                self._stage_cache_pan == self._view_pan
                and abs(self._stage_cache_zoom - self._view_zoom) < 1e-6
                and self._stage_cache_size == self.size()
            )
            if not same_view:
                rel_scale = self._view_zoom / max(0.001, self._stage_cache_zoom)
                dx = self._view_pan.x() - self._stage_cache_pan.x() * rel_scale
                dy = self._view_pan.y() - self._stage_cache_pan.y() * rel_scale
                cached_rect = QRectF(
                    dx,
                    dy,
                    self._stage_cache_size.width() * rel_scale,
                    self._stage_cache_size.height() * rel_scale,
                )
                if abs(self._view_rotation) > 1e-4 or not cached_rect.adjusted(1.5, 1.5, -1.5, -1.5).contains(QRectF(self.rect())):
                    can_use_cache = False

        if can_use_cache:
            if same_view:
                painter.drawPixmap(0, 0, self._stage_cache_pm)
            else:
                painter.save()
                painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
                painter.translate(dx, dy)
                painter.scale(rel_scale, rel_scale)
                painter.drawPixmap(0, 0, self._stage_cache_pm)
                painter.restore()
                self._crisp_zoom_timer.start()
        elif is_live_drag:
            self._stage_cache_key = None
            doc = self._state.doc
            f_cur = float(self._state.current_frame)
            root_id = self._find_root_layer_id(self._state.selected_layer_id)
            can_split = (
                root_id is not None
                and not is_preview
                and not self._state.onion_skin
                and not self._state.view_3d_enabled
                and not self._orbiting_3d
                and self._state.active_tool not in (
                    ToolType.CAMERA, ToolType.ZOOM_CAMERA, ToolType.ROLL_CAMERA, ToolType.PANTILT_CAMERA,
                    ToolType.ORBIT_CAMERA, ToolType.DOLLY_CAMERA, ToolType.FOCUS_CAMERA, ToolType.FLY_CAMERA,
                    ToolType.ZOOM_WORKSPACE, ToolType.ROTATE_WORKSPACE, ToolType.PANTILT_WORKSPACE, ToolType.HAND,
                )
            )
            if can_split:
                from src.core.model.layers import FilterLayer, LightLayer, PatchLayer, ReferenceLayer
                sel_obj = self._state.get_selected_layer()
                r_idx = next((i for i, l in enumerate(doc.layers) if l.id == root_id), -1)
                if getattr(sel_obj, "mesh_enabled", False) or getattr(sel_obj, "curver_enabled", False) or isinstance(sel_obj, WindLayer) or self._state.active_tool in (ToolType.FORCE, ToolType.WIND_FIELD):
                    can_split = False
                elif r_idx < 0 or any(isinstance(l, (FilterLayer, LightLayer, ReferenceLayer, PatchLayer)) for l in doc.layers[r_idx + 1 :]) or any(abs(evaluate_layer_transform(l, f_cur).z) > 1e-4 for l in doc.layers):
                    can_split = False
                elif abs(evaluate_camera(doc, f_cur).yaw_y) > 1e-4 or abs(evaluate_camera(doc, f_cur).pitch_x) > 1e-4:
                    can_split = False
            if can_split and self.width() > 0 and self.height() > 0:
                dpr = max(1.0, float(self.devicePixelRatioF()))
                pw = max(1, int(round(self.width() * dpr)))
                ph = max(1, int(round(self.height() * dpr)))
                cam_now = evaluate_camera(doc, f_cur)
                split_key = (
                    id(doc),
                    f_cur,
                    root_id,
                    pw,
                    ph,
                    dpr,
                    round(self._view_zoom, 4),
                    round(self._view_pan.x(), 1),
                    round(self._view_pan.y(), 1),
                    round(self._view_rotation, 2),
                    round(cam_now.x, 1),
                    round(cam_now.y, 1),
                    round(cam_now.zoom, 4),
                    round(cam_now.rotation, 2),
                    self._state.show_subtitles,
                    self._state.display_quality,
                    self._state.show_fills,
                    self._state.show_strokes,
                    self._state.show_images,
                    self._state.fade_unselected_layers,
                    bool(getattr(self._state, "pattern_preview", False)),
                    getattr(self._state, "isolated_group_id", None),
                )
                scache = getattr(self, "_drag_split_cache", None)
                if scache is None or scache[0] != split_key:
                    def _render_slice(s_kind: str, draw_bg: bool, subs: bool) -> QPixmap:
                        qim_s = QImage(pw, ph, QImage.Format.Format_ARGB32_Premultiplied)
                        qim_s.setDevicePixelRatio(dpr)
                        qim_s.fill(Qt.GlobalColor.transparent)
                        cp_s = QPainter(qim_s)
                        try:
                            self._apply_view_transform(cp_s)
                            render_document_frame(
                                cp_s, doc, f_cur,
                                show_bones=self._state.show_bones,
                                onion_skin=False,
                                selected_bone_id=self._state.selected_bone_id,
                                show_subtitles=subs,
                                display_quality=self._state.display_quality,
                                show_fills=self._state.show_fills,
                                show_strokes=self._state.show_strokes,
                                show_images=self._state.show_images,
                                fade_unselected_layers=self._state.fade_unselected_layers,
                                selected_layer_id=self._state.selected_layer_id,
                                selected_bone_ids=self._state.selected_bone_ids,
                                pattern_preview=bool(getattr(self._state, "pattern_preview", False)),
                                isolated_group_id=getattr(self._state, "isolated_group_id", None),
                                layer_slice=(s_kind, root_id),
                                draw_stage_bg=draw_bg,
                            )
                        finally:
                            if cp_s.isActive():
                                cp_s.end()
                        return QPixmap.fromImage(qim_s)

                    bg_pm = _render_slice("before", True, False)
                    fg_pm = _render_slice("after", False, self._state.show_subtitles)
                    self._drag_split_cache = (split_key, bg_pm, fg_pm)
                else:
                    _, bg_pm, fg_pm = scache

                painter.drawPixmap(0, 0, bg_pm)
                use_active_proxy = (
                    self._state.active_tool == ToolType.TRANSFORM
                    and (self._active_scale_handle is None or self._active_scale_handle in ("MOVE", "TL", "TR", "BL", "BR", "T", "B", "L", "R", "ROT"))
                    and self._multi_tf_start is None
                    and self._state.selected_layer_id == root_id
                )
                drew_proxy = False
                if use_active_proxy:
                    root_lyr = doc.find_layer(root_id)
                    if isinstance(root_lyr, VectorLayer) and (
                        self._state.selected_path_idx is not None
                        or bool(getattr(self._state, "selected_path_indices", None))
                    ):
                        root_lyr = None
                    if root_lyr is not None:
                        curr_qtf = self._get_layer_world_qtransform(root_lyr, f_cur)
                        acache = self._drag_active_layer_cache
                        if acache is None or acache[0] != split_key:
                            active_pm = _render_slice("only", False, False)
                            self._drag_active_layer_cache = (split_key, active_pm, QTransform(curr_qtf))
                            init_qtf = curr_qtf
                        else:
                            _, active_pm, init_qtf = acache
                        inv_init, ok_init = init_qtf.inverted()
                        view_qtf = self._get_view_qtransform()
                        inv_view, ok_view = view_qtf.inverted()
                        if ok_init and ok_view:
                            screen_delta = inv_view * inv_init * curr_qtf * view_qtf
                            painter.save()
                            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
                            painter.setTransform(screen_delta, True)
                            painter.drawPixmap(0, 0, active_pm)
                            painter.restore()
                            drew_proxy = True
                if not drew_proxy:
                    painter.save()
                    self._apply_view_transform(painter)
                    render_document_frame(
                        painter, doc, f_cur,
                        show_bones=self._state.show_bones,
                        onion_skin=False,
                        selected_bone_id=self._state.selected_bone_id,
                        show_subtitles=False,
                        display_quality="low" if self._last_render_ms > 75.0 else ("medium" if self._last_render_ms > 35.0 else self._state.display_quality),
                        show_fills=self._state.show_fills,
                        show_strokes=self._state.show_strokes,
                        show_images=self._state.show_images,
                        fade_unselected_layers=self._state.fade_unselected_layers,
                        selected_layer_id=self._state.selected_layer_id,
                        selected_bone_ids=self._state.selected_bone_ids,
                        pattern_preview=bool(getattr(self._state, "pattern_preview", False)),
                        isolated_group_id=getattr(self._state, "isolated_group_id", None),
                        layer_slice=("only", root_id),
                        draw_stage_bg=False,
                    )
                    painter.restore()
                painter.drawPixmap(0, 0, fg_pm)
            else:
                painter.save()
                self._apply_view_transform(painter)
                render_document_frame(
                    painter,
                    self._state.doc,
                    float(self._state.current_frame),
                    show_bones=False if is_preview else self._state.show_bones,
                    onion_skin=False if is_preview else self._state.onion_skin,
                    selected_bone_id=None if is_preview else self._state.selected_bone_id,
                    show_subtitles=self._state.show_subtitles,
                    display_quality=self._state.display_quality,
                    show_fills=True if is_preview else self._state.show_fills,
                    show_strokes=True if is_preview else self._state.show_strokes,
                    show_images=True if is_preview else self._state.show_images,
                    fade_unselected_layers=False if is_preview else self._state.fade_unselected_layers,
                    selected_layer_id=self._state.selected_layer_id,
                    selected_bone_ids=None if is_preview else self._state.selected_bone_ids,
                    view_3d_progress=self._state.view_3d_progress,
                    view_3d_pitch=self._state.view_3d_pitch,
                    view_3d_yaw=self._state.view_3d_yaw,
                    view_3d_explode=float(getattr(self._state, "view_3d_explode", 0.0)),
                    view_3d_show_grid=False if is_preview else bool(getattr(self._state, "view_3d_show_grid", True)),
                    view_3d_show_planes=False if is_preview else bool(getattr(self._state, "view_3d_show_planes", False)),
                    onion_before=int(getattr(self._state, "onion_before", 2)),
                    onion_after=int(getattr(self._state, "onion_after", 1)),
                    onion_step=int(getattr(self._state, "onion_step", 1)),
                    onion_opacity=float(getattr(self._state, "onion_opacity", 0.28)),
                    onion_outlines_only=bool(getattr(self._state, "onion_outlines_only", False)),
                    onion_colored_fills=bool(getattr(self._state, "onion_colored_fills", True)),
                    onion_selected_layer_only=bool(getattr(self._state, "onion_selected_layer_only", False)),
                    onion_draw_behind=bool(getattr(self._state, "onion_draw_behind", True)),
                    onion_before_color=str(getattr(self._state, "onion_before_color", "#D9383A")),
                    onion_after_color=str(getattr(self._state, "onion_after_color", "#4ADE80")),
                    pattern_preview=bool(getattr(self._state, "pattern_preview", False)),
                    isolated_group_id=getattr(self._state, "isolated_group_id", None),
                )
                painter.restore()
        else:
            self._force_crisp_rerender = False
            dpr = max(1.0, float(self.devicePixelRatioF()))
            is_heavy_motion = (
                bool(getattr(self._state, "is_playing", False))
                or is_live_drag
                or self._panning
                or self._crisp_zoom_timer.isActive()
            ) and self._last_render_ms > 28.0
            eff_scale = 1.0 if bool(getattr(self._state, "is_playing", False)) else (0.50 if (is_heavy_motion and self._last_render_ms > 60.0) else (0.65 if is_heavy_motion else 1.0))
            eff_qual = self._state.display_quality

            lru_key = (
                cache_key,
                self.width(),
                self.height(),
                round(self._view_zoom, 4),
                round(self._view_pan.x(), 1),
                round(self._view_pan.y(), 1),
                round(eff_scale, 2),
                eff_qual,
            )
            hit = self._frame_lru_cache.get(lru_key) if not is_live_drag else None
            if hit is not None:
                pm, _nbytes = hit
                self._frame_lru_cache.move_to_end(lru_key)
                self._stage_cache_pm = pm
                self._stage_cache_key = cache_key
                self._stage_cache_pan = QPointF(self._view_pan)
                self._stage_cache_zoom = float(self._view_zoom)
                self._stage_cache_size = self.size()
                if eff_scale < 0.99:
                    painter.save()
                    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
                    painter.drawPixmap(self.rect(), pm)
                    painter.restore()
                else:
                    painter.drawPixmap(0, 0, pm)
            else:
                t0 = time.perf_counter()
                eff_dpr = dpr * eff_scale
                pw = max(1, int(round(self.width() * eff_dpr)))
                ph = max(1, int(round(self.height() * eff_dpr)))
                qim = QImage(pw, ph, QImage.Format.Format_ARGB32_Premultiplied)
                qim.setDevicePixelRatio(eff_dpr)
                qim.fill(Qt.GlobalColor.transparent)
                cp = QPainter(qim)
                try:
                    self._apply_view_transform(cp)
                    render_document_frame(
                        cp,
                        self._state.doc,
                        float(self._state.current_frame),
                        show_bones=False if is_preview else self._state.show_bones,
                        onion_skin=False if is_preview else self._state.onion_skin,
                        selected_bone_id=None if is_preview else self._state.selected_bone_id,
                        show_subtitles=self._state.show_subtitles,
                        display_quality=eff_qual,
                        show_fills=True if is_preview else self._state.show_fills,
                        show_strokes=True if is_preview else self._state.show_strokes,
                        show_images=True if is_preview else self._state.show_images,
                        fade_unselected_layers=False if is_preview else self._state.fade_unselected_layers,
                        selected_layer_id=self._state.selected_layer_id,
                        selected_bone_ids=None if is_preview else self._state.selected_bone_ids,
                        view_3d_progress=self._state.view_3d_progress,
                        view_3d_pitch=self._state.view_3d_pitch,
                        view_3d_yaw=self._state.view_3d_yaw,
                        view_3d_explode=float(getattr(self._state, "view_3d_explode", 0.0)),
                        view_3d_show_grid=False if is_preview else bool(getattr(self._state, "view_3d_show_grid", True)),
                        view_3d_show_planes=False if is_preview else bool(getattr(self._state, "view_3d_show_planes", False)),
                        onion_before=int(getattr(self._state, "onion_before", 2)),
                        onion_after=int(getattr(self._state, "onion_after", 1)),
                        onion_step=int(getattr(self._state, "onion_step", 1)),
                        onion_opacity=float(getattr(self._state, "onion_opacity", 0.28)),
                        onion_outlines_only=bool(getattr(self._state, "onion_outlines_only", False)),
                        onion_colored_fills=bool(getattr(self._state, "onion_colored_fills", True)),
                        onion_selected_layer_only=bool(getattr(self._state, "onion_selected_layer_only", False)),
                        onion_draw_behind=bool(getattr(self._state, "onion_draw_behind", True)),
                        onion_before_color=str(getattr(self._state, "onion_before_color", "#D9383A")),
                        onion_after_color=str(getattr(self._state, "onion_after_color", "#4ADE80")),
                        pattern_preview=bool(getattr(self._state, "pattern_preview", False)),
                        isolated_group_id=getattr(self._state, "isolated_group_id", None),
                    )
                finally:
                    if cp.isActive():
                        cp.end()
                dt_ms = (time.perf_counter() - t0) * 1000.0
                # Estimate equivalent full-res frame time for adaptive scaling
                est_full_ms = dt_ms / max(0.25, eff_scale * eff_scale)
                self._last_render_ms = est_full_ms if self._last_render_ms <= 0.0 else (self._last_render_ms * 0.65 + est_full_ms * 0.35)
                if dt_ms > 55.0:
                    now_perf = time.perf_counter()
                    if now_perf - getattr(self, "_last_perf_log_t", 0.0) >= 3.0:
                        self._last_perf_log_t = now_perf
                        self._emit_slow_render_diag(dt_ms, eff_scale, eff_qual)

                pm = QPixmap.fromImage(qim)
                nbytes = pw * ph * 4
                if nbytes <= self._frame_lru_max_bytes:
                    self._frame_lru_cache[lru_key] = (pm, nbytes)
                    self._frame_lru_bytes += nbytes
                    while self._frame_lru_bytes > self._frame_lru_max_bytes or len(self._frame_lru_cache) > getattr(self, "_frame_lru_max_items", 36):
                        _, (_, old_b) = self._frame_lru_cache.popitem(last=False)
                        self._frame_lru_bytes = max(0, self._frame_lru_bytes - old_b)

                self._stage_cache_pm = pm
                self._stage_cache_key = cache_key
                self._stage_cache_pan = QPointF(self._view_pan)
                self._stage_cache_zoom = float(self._view_zoom)
                self._stage_cache_size = self.size()
                if eff_scale < 0.99:
                    painter.save()
                    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
                    painter.drawPixmap(self.rect(), pm)
                    painter.restore()
                    if not getattr(self._state, "is_playing", False):
                        self._crisp_zoom_timer.start()
                else:
                    painter.drawPixmap(0, 0, pm)

        painter.save()
        self._apply_view_transform(painter)

        if not is_preview and self._tracing_image is not None:
            painter.save()
            painter.setOpacity(0.30)
            painter.drawImage(QRectF(0, 0, self._state.doc.width, self._state.doc.height), self._tracing_image)
            painter.restore()

        if self._show_camera_guides or is_preview:
            self._draw_camera_frame(painter)
        if not is_preview and getattr(self, "_snap_to_grid", False):
            self._guides_overlay.draw_snap_grid(painter)
        if not is_preview and getattr(self, "_show_camera_path", False):
            self._guides_overlay.draw_camera_path(painter)

        if not is_preview and (self._show_guides or self._active_snap_x is not None or self._active_snap_y is not None or self._active_spacing_guides):
            self._draw_guidelines(painter)
        if not is_preview and getattr(self._state, "symmetry_mode", "off") != "off":
            self._draw_symmetry_guides(painter)
        if not is_preview and (
            getattr(self, "_show_safe_margins", False)
            or getattr(self, "_show_rule_of_thirds", False)
            or getattr(self, "_show_center_crosshair", False)
        ):
            self._guides_overlay.draw_composition_guides(painter)

        if not is_preview:
            self._draw_hover_layer_highlight(painter)
            self._draw_motion_path(painter)
            self._draw_selection_frame(painter)
            self._draw_image_special_overlay(painter)
            self._draw_shape_checker_selection(painter)
            self._draw_vector_edit_points(painter)
            self._draw_bound_overlay(painter)
            self._draw_point_transform_box(painter)
            self._draw_live_corner_widgets(painter)
            self._draw_transform_bone_handles(painter)
            self._draw_reparent_arrows(painter)
            self._draw_force_gizmo(painter)
            self._draw_light_gizmo(painter)
            self._draw_particle_emitter_overlay(painter)
            self._draw_tool_preview(painter)
            self._draw_shape_builder_overlay(painter)
            self._draw_puppet_warp_overlay(painter)
            if self._state.active_tool == ToolType.GRADIENT:
                gh_ov = self._tool_registry._handlers.get(ToolType.GRADIENT)
                if gh_ov is not None:
                    gh_ov.draw_overlay(painter)
            self._draw_3d_snap_guides(painter)
            self._draw_3d_axis_gizmo(painter)
            if getattr(self._state, "show_labels", False):
                self._guides_overlay.draw_layer_labels(painter)

        painter.restore()
        if not is_preview:
            self._draw_transform_hud(painter)
            self._draw_eyedropper_loupe(painter)
        if not is_preview and self._show_rulers:
            self._draw_rulers(painter)

    def clear_guidelines(self) -> None:
        self._guides_h.clear()
        self._guides_v.clear()
        self.update()

    def _draw_hover_layer_highlight(self, painter: QPainter) -> None:
        self._guides_overlay.draw_hover_layer_highlight(painter)

    def _draw_shape_builder_overlay(self, painter: QPainter) -> None:
        self._vector_overlay.draw_shape_builder_overlay(painter)

    def _sample_stage_pixel_color(self, screen_pos: QPointF) -> QColor | None:
        """Fast 1x1 pixel color sample from the cached stage pixmap at *screen_pos*."""
        return self._guides_overlay.sample_stage_pixel_color(screen_pos)

    def _draw_eyedropper_loupe(self, painter: QPainter) -> None:
        """Draw a Photoshop-style live dual-color ring around the Eyedropper cursor."""
        self._guides_overlay.draw_eyedropper_loupe(painter)

    def leaveEvent(self, event) -> None:
        if self._eyedropper_hover_pos is not None:
            self._eyedropper_hover_pos = None
            self._eyedropper_hover_color = None
            self.update()
        super().leaveEvent(event)

    def _draw_transform_hud(self, painter: QPainter) -> None:
        self._guides_overlay.draw_transform_hud(painter)

    def _draw_guidelines(self, painter: QPainter) -> None:
        self._guides_overlay.draw_guidelines(painter)

    def _draw_symmetry_guides(self, painter: QPainter) -> None:
        """Draw crisp dashed symmetry axis line(s) on the canvas for Mirror, 4-Way, and Mandala modes."""
        self._guides_overlay.draw_symmetry_guides(painter)

    def _draw_safe_margins(self, painter: QPainter) -> None:
        """Draw Broadcast Action Safe (90%) and Title Safe (80%) margins."""
        self._guides_overlay.draw_safe_margins(painter)

    def _snap_stage_point_to_guides(self, pt: Vec2, disabled: bool = False) -> Vec2:
        """Snap a stage-space point to the nearest horizontal/vertical guideline."""
        return self._snap_engine.snap_stage_point_to_guides(pt, disabled=disabled)

    def _compute_equal_spacing_snap(
        self,
        moved: QRectF,
        others: list[QRectF],
        thresh: float,
    ) -> tuple[float | None, float | None, list[tuple[str, float, float, float, float]]]:
        """Compute Figma/Illustrator-style equal-spacing snap along X and Y against sibling rects."""
        return self._snap_engine.compute_equal_spacing_snap(moved, others, thresh)

    def _snap_rect_move_to_guides(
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
        return self._snap_engine.snap_rect_move_to_guides(
            start_x, start_y, start_bounds, raw_dx, raw_dy, sibling_rects, disabled=disabled
        )

    def _collect_sibling_layer_rects(self, exclude_ids: set[str]) -> list[QRectF]:
        return self._snap_engine.collect_sibling_layer_rects(exclude_ids)

    def _snap_layer_move_to_guides(
        self,
        start_x: float,
        start_y: float,
        start_bounds: QRectF | None,
        raw_dx: float,
        raw_dy: float,
        disabled: bool = False,
    ) -> tuple[float, float]:
        """Snap a dragged layer's edges/center/spacing to Stage center/edges, sibling layers (Smart Guides), & ruler guides."""
        return self._snap_engine.snap_layer_move_to_guides(
            start_x, start_y, start_bounds, raw_dx, raw_dy, disabled=disabled
        )

    def _draw_rulers(self, painter: QPainter) -> None:
        self._guides_overlay.draw_rulers(painter)

    def _draw_camera_frame(self, painter: QPainter) -> None:
        self._guides_overlay.draw_camera_frame(painter)

    def _find_layer_chain(self, target_id: str) -> list[Layer]:
        return self._geom.find_layer_chain(target_id)

    def _get_layer_parent_qtransform(self, layer: Layer, frame: float) -> QTransform:
        """World QTransform up to `layer`'s parent + bound bone, just before `layer`'s own transform."""
        return self._geom.get_layer_parent_qtransform(layer, frame)

    def _get_parent_world_qtransform(self, layer: Layer, frame: float) -> QTransform:
        return self._geom.get_layer_parent_qtransform(layer, frame)

    def _compute_layer_persp_qtransform(self, root_layer: Layer, frame: float) -> QTransform:
        """Compute the exact 3D perspective QTransform used by renderer.py for a root layer."""
        return self._geom.compute_layer_persp_qtransform(root_layer, frame)

    def _get_layer_world_qtransform(self, layer: Layer, frame: float, include_self: bool = True) -> QTransform:
        return self._geom.get_layer_world_qtransform(layer, frame, include_self=include_self)

    def _vector_layer_local_rect(self, layer: VectorLayer, frame: float) -> QRectF | None:
        """Tight local-space bounding rect of a VectorLayer's curves (including bone/point deformation & stroke)."""
        return self._geom.vector_layer_local_rect(layer, frame)

    def _visible_children_for_bounds(self, layer: Layer, frame: float) -> list[Layer]:
        return self._geom.visible_children_for_bounds(layer, frame)

    def _compute_layer_bounds(self, layer: Layer, frame: float) -> QRectF | None:
        return self._geom.compute_layer_bounds(layer, frame)

    def _rot_handle_points(self, box: QRectF, cx_pt: QPointF, inv_zoom: float) -> tuple[QPointF, QPointF]:
        return self._geom.rot_handle_points(box, cx_pt, inv_zoom)

    def _draw_trajectory_polyline(
        self,
        painter: QPainter,
        pts: list[tuple[int, QPointF]],
        key_frames: set[int],
        line_color: QColor,
        mk_kind: str = "layer",
    ) -> None:
        self._motion_overlay.draw_trajectory_polyline(painter, pts, key_frames, line_color, mk_kind=mk_kind)

    def _layer_local_center_offset(self, layer: Layer, frame: float) -> QPointF:
        return self._geom.layer_local_center_offset(layer, frame)

    def _iter_layers(self, items):
        return self._geom.iter_layers(items)

    def _draw_motion_path(self, painter: QPainter) -> None:
        self._motion_overlay.draw_motion_path(painter)

    def _draw_image_special_overlay(self, painter: QPainter) -> None:
        self._vector_overlay.draw_image_special_overlay(painter)

    def _image_layer_local_rect(self, layer: ImageLayer) -> QRectF:
        """Return tight local-space rect for ImageLayer respecting crop_rect and non-transparent alpha bounds."""
        return self._geom.image_layer_local_rect(layer)

    def _compute_layer_oriented_box(self, layer: Layer, frame: float) -> tuple[QRectF, float] | None:
        """Return (unrotated_world_rect_centered_at_world_center, world_rot_deg) so TransformBox rotates with layer."""
        return self._geom.compute_layer_oriented_box(layer, frame)

    def _draw_selection_frame(self, painter: QPainter) -> None:
        self._vector_overlay.draw_selection_frame(painter)

    def _vector_point_raw_local_pos(self, layer: VectorLayer, vpath: VectorPath, idx: int, frame: float) -> QPointF:
        return self._geom.vector_point_raw_local_pos(layer, vpath, idx, frame)

    def _vector_point_local_pos(self, layer: VectorLayer, vpath: VectorPath, idx: int, frame: float) -> QPointF:
        return self._geom.vector_point_local_pos(layer, vpath, idx, frame)

    def _deform_handle_local(self, layer: VectorLayer, vpath: VectorPath, idx: int, raw_h: Vec2, frame: float) -> QPointF:
        return self._geom.deform_handle_local(layer, vpath, idx, raw_h, frame)

    def _undeform_handle_local(self, layer: VectorLayer, vpath: VectorPath, idx: int, local_deformed: Vec2, frame: float) -> Vec2:
        return self._geom.undeform_handle_local(layer, vpath, idx, local_deformed, frame)

    def _build_animated_local_qpath(self, layer: VectorLayer, vp: VectorPath, frame: float) -> QPainterPath:
        """Build a local-space QPainterPath for *vp* evaluated at *frame* (including point & bone deformation)."""
        return self._geom.build_animated_local_qpath(layer, vp, frame)

    def _draw_shape_checker_selection(self, painter: QPainter) -> None:
        self._vector_overlay.draw_shape_checker_selection(painter)

    def _draw_vector_edit_points(self, painter: QPainter) -> None:
        self._vector_overlay.draw_vector_edit_points(painter)

    def _draw_point_transform_box(self, painter: QPainter) -> None:
        """Draw Moho Transform Points (T) 9-circle coral-red bounding frame around selected points."""
        self._vector_overlay.draw_point_transform_box(painter)

    def _draw_transform_bone_handles(self, painter: QPainter) -> None:
        """Keep selected bone visual clean (single base joint dot rendered by _draw_bone_overlay)."""
        return

    def _draw_particle_emitter_overlay(self, painter: QPainter) -> None:
        self._bone_overlay.draw_particle_emitter_overlay(painter)

    def _draw_light_gizmo(self, painter: QPainter) -> None:
        self._bone_overlay.draw_light_gizmo(painter)

    def _draw_force_gizmo(self, painter: QPainter) -> None:
        self._bone_overlay.draw_force_gizmo(painter)

    def _draw_reparent_arrows(self, painter: QPainter) -> None:
        self._bone_overlay.draw_reparent_arrows(painter)

    def _draw_tool_preview(self, painter: QPainter) -> None:
        t = self._state.active_tool
        handler = self._tool_registry.get(t)
        if handler is not None:
            handler.draw_preview(painter, t)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        md = event.mimeData()
        if md.hasFormat("application/x-cartoon-library-key") or md.hasFormat("application/x-color-hex"):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event: QDragEnterEvent) -> None:
        md = event.mimeData()
        if md.hasUrls() or md.hasFormat("application/x-cartoon-library-key") or md.hasFormat("application/x-color-hex"):
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        md = event.mimeData()
        if md.hasUrls():
            msgs = [self._state.import_media_file(u.toLocalFile()) for u in md.urls() if u.isLocalFile()]
            if msgs:
                event.acceptProposedAction()
                return
        if md.hasFormat("application/x-color-hex"):
            hex_col = bytes(md.data("application/x-color-hex")).decode("utf-8", errors="replace").strip()
            stage_pt = self._screen_to_stage(event.position())
            deep = self._pick_deepest_vector_at(stage_pt, allow_open_interior=True)
            if deep is not None:
                v_layer, p_idx = deep
                self._state.select_layer(v_layer.id)
                self._state.selected_path_idx = p_idx
                seg = self._find_nearest_segment(v_layer, stage_pt, max_dist=9.0)
                target = "stroke" if (seg is not None and seg[0] == p_idx) else "fill"
                self._state.apply_color_to_selection(hex_col, target=target, layer=v_layer, path_idx=p_idx)
            else:
                self._state.apply_color_to_selection(hex_col, target="fill")
            self.update()
            event.acceptProposedAction()
            return
        mime_key = "application/x-cartoon-library-key"
        if not md.hasFormat(mime_key):
            super().dropEvent(event)
            return
        key = bytes(md.data(mime_key)).decode("utf-8", errors="replace")
        win = self.window()
        lib_panel = getattr(win, "library_panel", None)
        if lib_panel is None:
            return
        layer = lib_panel.create_layer_for_key(key)
        if layer is None:
            return
        stage_pt = self._screen_to_stage(event.position())
        if key.startswith("bg_"):
            self._state.doc.layers.insert(0, layer)
        else:
            layer.tracks["x"].default_value = stage_pt.x
            layer.tracks["y"].default_value = stage_pt.y
            self._state.doc.layers.append(layer)
        self._state.selected_layer_id = layer.id
        self._state.document_changed.emit()
        self._state.selection_changed.emit()
        self._state.scene_dirty.emit()
        event.acceptProposedAction()

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:
        if self._state.view_3d_enabled:
            event.accept()
            return
        from PySide6.QtWidgets import QMenu

        menu = QMenu(self)
        layer = self._state.get_selected_layer()
        is_tf_tool = self._state.active_tool in (
            ToolType.TRANSFORM,
            ToolType.TRANSFORM_POINTS,
            ToolType.SHEAR_LAYER,
            ToolType.PERSPECTIVE_POINTS,
            ToolType.SHEAR_POINTS,
            ToolType.BEND_POINTS,
        )

        def _rotate_delta(deg: float) -> None:
            if layer is None:
                return
            tf = evaluate_layer_transform(layer, float(self._state.current_frame))
            self._state.set_layer_property_keyframe(layer, "rotation", tf.rotation + deg)

        if layer is not None and is_tf_tool:
            is_vec = isinstance(layer, VectorLayer)
            menu.addAction("Free Transform", lambda: self._state.set_tool(ToolType.TRANSFORM))
            menu.addAction("Scale", lambda: self._state.set_tool(ToolType.TRANSFORM))
            menu.addAction("Rotate", lambda: self._state.set_tool(ToolType.TRANSFORM))
            menu.addAction("Skew", lambda: self._state.set_tool(ToolType.SHEAR_POINTS if is_vec else ToolType.SHEAR_LAYER))
            menu.addAction("Distort", lambda: self._state.set_tool(ToolType.PERSPECTIVE_POINTS if is_vec else ToolType.TRANSFORM))
            menu.addAction("Perspective", lambda: self._state.set_tool(ToolType.PERSPECTIVE_POINTS if is_vec else ToolType.TRANSFORM))
            menu.addAction("Warp", self._state.create_warp_mesh_layer)
            menu.addSeparator()
            from src.ui.dialogs.layer_settings.widgets import make_layer_fx_icon
            from src.ui.icons import make_action_icon, make_tool_icon
            act_cas = menu.addAction("Content-Aware Scale")
            act_cas.setEnabled(False)
            menu.addAction(make_tool_icon(ToolType.PUPPET_WARP), "Puppet Warp", self._state.create_warp_mesh_layer)
            menu.addSeparator()
            menu.addAction(make_tool_icon(ToolType.ROTATE_WORKSPACE), "Rotate 180°", lambda: _rotate_delta(180.0))
            menu.addAction(make_tool_icon(ToolType.ROTATE_WORKSPACE), "Rotate 90° Clockwise", lambda: _rotate_delta(90.0))
            menu.addAction(make_tool_icon(ToolType.ROTATE_WORKSPACE), "Rotate 90° Counter Clockwise", lambda: _rotate_delta(-90.0))
            menu.addSeparator()
            menu.addAction(make_action_icon("flip_layer"), "Flip Horizontal", lambda: self._state.flip_selected_layer(True))
            menu.addAction(make_action_icon("flip_layer"), "Flip Vertical", lambda: self._state.flip_selected_layer(False))
            menu.addSeparator()
            menu.addAction(make_layer_fx_icon("tab_general", 16), "Layer Settings...", lambda: self._open_layer_settings_dialog(layer))
        else:
            from src.ui.dialogs.layer_settings.widgets import make_layer_fx_icon
            from src.ui.icons import make_action_icon, make_tool_icon
            menu.addAction(make_action_icon("dup"), "Copy (Ctrl+C)", self._state.copy_selected)
            menu.addAction(make_action_icon("dup"), "Paste (Ctrl+V)", self._state.paste_selected)
            if layer is not None:
                menu.addAction(make_action_icon("dup"), "Duplicate Layer (Ctrl+J)", lambda: self._state.duplicate_layer(layer.id))
                menu.addSeparator()
                menu.addAction(make_tool_icon(ToolType.ROTATE_WORKSPACE), "Rotate 180°", lambda: _rotate_delta(180.0))
                menu.addAction(make_tool_icon(ToolType.ROTATE_WORKSPACE), "Rotate 90° Clockwise", lambda: _rotate_delta(90.0))
                menu.addAction(make_tool_icon(ToolType.ROTATE_WORKSPACE), "Rotate 90° Counter Clockwise", lambda: _rotate_delta(-90.0))
                menu.addAction(make_action_icon("flip_layer"), "Flip Horizontal", lambda: self._state.flip_selected_layer(True))
                menu.addAction(make_action_icon("flip_layer"), "Flip Vertical", lambda: self._state.flip_selected_layer(False))
                menu.addAction(make_action_icon("up"), "Bring Forward (Ctrl+])", lambda: self._state.move_layer_relative(layer.id, 1))
                menu.addAction(make_action_icon("down"), "Send Backward (Ctrl+[)", lambda: self._state.move_layer_relative(layer.id, -1))
                if isinstance(layer, ImageLayer):
                    menu.addSeparator()
                    menu.addAction(
                        make_action_icon("layer_vector"),
                        "✨ Convert Image to Vector (Unlimited-SVG)...",
                        lambda l=layer: self._open_unlimited_svg_dialog(l),
                    )
                if not isinstance(layer, BoneLayer):
                    menu.addSeparator()
                    menu.addAction(make_tool_icon(ToolType.PUPPET_WARP), "Create Warp Mesh Layer", self._state.create_warp_mesh_layer)
                menu.addSeparator()
                menu.addAction(make_layer_fx_icon("tab_general", 16), "Layer Settings...", lambda: self._open_layer_settings_dialog(layer))
                menu.addAction(make_action_icon("del"), "Delete (Del)", self._state.delete_selected_object)
            menu.addSeparator()
            menu.addAction(make_action_icon("zoom_in"), "Fit View", self.fit_to_view)
            menu.addAction(make_action_icon("zoom_in"), "Zoom 100%", lambda: (setattr(self, "_view_zoom", 1.0), self.update()))
        menu.exec(event.globalPos())

    def _open_unlimited_svg_dialog(self, layer=None) -> None:
        from src.ui.dialogs.unlimited_svg_dialog import UnlimitedSvgDialog

        UnlimitedSvgDialog(
            self._state,
            self.window() or self,
            image_layer=layer if isinstance(layer, ImageLayer) else None,
        ).exec()

    def _open_layer_settings_dialog(self, layer) -> None:
        from src.ui.dialogs.layer_settings_dialog import LayerSettingsDialog

        LayerSettingsDialog(self._state, layer, self).exec()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_T and event.modifiers() == Qt.KeyboardModifier.NoModifier:
            layer = self._state.get_selected_layer()
            self._state.set_tool(ToolType.POSE_BONE if isinstance(layer, BoneLayer) else ToolType.TRANSFORM_POINTS)
            event.accept()
            return
        if event.key() == Qt.Key.Key_A and event.modifiers() == Qt.KeyboardModifier.NoModifier:
            layer = self._state.get_selected_layer()
            self._state.set_tool(ToolType.ADD_BONE if isinstance(layer, BoneLayer) else ToolType.PEN)
            event.accept()
            return
        if event.key() == Qt.Key.Key_I and event.modifiers() == Qt.KeyboardModifier.NoModifier:
            self._state.set_tool(ToolType.BIND_POINTS)
            event.accept()
            return
        if self._state.active_tool == ToolType.SELECT_SHAPE and event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            delta = (9999 if shift else 1) if event.key() == Qt.Key.Key_Up else (-9999 if shift else -1)
            if self._state.reorder_selected_shape(delta):
                self.update()
                event.accept()
                return
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            win = self.window()
            tl = getattr(win, "timeline_panel", None)
            ds = getattr(tl, "_dope_sheet", None) if tl is not None else None
            if ds is not None and getattr(ds, "_selected_kfs", None):
                if ds.delete_selected_keyframes() > 0:
                    self.update()
                    event.accept()
                    return
            if self.delete_selected_puppet_pin() or self.delete_selected_motion_frames() or self.delete_selected_points() or self._state.delete_selected_object():
                self.update()
                event.accept()
                return
        if event.key() in (Qt.Key.Key_Plus, Qt.Key.Key_Equal) and (
            self._state.active_tool == ToolType.MOTION_PATH or self._selected_motion_x_frames
        ):
            if self.add_motion_frames(1):
                event.accept()
                return
        if event.key() == Qt.Key.Key_Space:
            if (
                self._state.active_tool == ToolType.BIND_POINTS
                and not event.isAutoRepeat()
                and self._bind_selected_points_action()
            ):
                event.accept()
                return
            if (
                self._state.active_tool == ToolType.CREATE_SHAPE
                and not event.isAutoRepeat()
                and self._create_shape_from_active()
            ):
                event.accept()
                return
            self._space_held = True
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            event.accept()
            return
        if event.key() == Qt.Key.Key_Escape:
            if getattr(self._state, "isolated_group_id", None) is not None:
                self._state.set_isolation_group(None)
                event.accept()
                return
            if self._state.active_tool in (
                ToolType.HAND, ToolType.ZOOM_WORKSPACE, ToolType.ROTATE_WORKSPACE,
                ToolType.ORBIT_WORKSPACE, ToolType.PANTILT_WORKSPACE,
            ):
                # Moho 14 Workspace Esc: reset pan/zoom/rotation and exit 3D orbit back to Front 2D
                self._view_zoom = 1.0
                self._view_pan = QPointF(0.0, 0.0)
                self._view_rotation = 0.0
                if self._state.view_3d_enabled:
                    self._state.set_view_3d_orbit(0.0, 0.0, enable=False)
                self.reset_view()
                self.update()
                event.accept()
                return
            if self._selected_vector_points or self._active_vector_point is not None or self._state.selected_bone_ids:
                self._selected_vector_points.clear()
                self._active_vector_point = None
                self._state.selected_bone_ids = []
                self._state.selected_bone_id = None
                self._state.selection_changed.emit()
                self.update()
                event.accept()
                return
        if self._state.active_tool == ToolType.GRADIENT:
            gh = self._tool_registry._handlers.get(ToolType.GRADIENT)
            if gh is not None and gh.on_double_click(event, self._screen_to_stage(event.position())):
                event.accept()
                return
        if self._state.active_tool == ToolType.PEN and (self._pen_points or self._pen_active_path is not None):
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Escape):
                if event.key() == Qt.Key.Key_Escape:
                    self._pen_points.clear()
                else:
                    self._finish_pen_path(closed=False)
                self._pen_active_path = None
                self.update()
                event.accept()
                return
        if event.key() in (Qt.Key.Key_BracketLeft, Qt.Key.Key_BracketRight) or event.nativeScanCode() in (26, 27) or event.text() in ("[", "]", "{", "}", "«", "»", "ឥ", "ឱ"):
            is_shrink = (
                event.key() == Qt.Key.Key_BracketLeft
                or event.nativeScanCode() == 26
                or event.text() in ("[", "{", "«", "ឥ")
            )
            self.window()._adjust_brush_size(-1 if is_shrink else 1) if hasattr(self.window(), "_adjust_brush_size") else None
            event.accept()
            return
        if event.key() in (Qt.Key.Key_4, Qt.Key.Key_5, Qt.Key.Key_6, Qt.Key.Key_7, Qt.Key.Key_8):
            cam_tool_map = {
                Qt.Key.Key_4: ToolType.CAMERA,
                Qt.Key.Key_5: ToolType.ZOOM_CAMERA,
                Qt.Key.Key_6: ToolType.ROLL_CAMERA,
                Qt.Key.Key_7: ToolType.PANTILT_CAMERA,
                Qt.Key.Key_8: ToolType.ORBIT_CAMERA,
            }
            self._state.set_tool(cam_tool_map[event.key()])
            self.update()
            event.accept()
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Space:
            self._space_held = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
        super().keyReleaseEvent(event)

    def wheelEvent(self, event: QWheelEvent) -> None:
        dy = float(event.angleDelta().y())
        if abs(dy) < 1e-3:
            dy = float(event.pixelDelta().y()) * 1.5
        if abs(dy) < 1e-3:
            return
        factor = math.pow(1.0012, max(-360.0, min(360.0, dy)))
        if self._state.active_tool == ToolType.ZOOM_CAMERA and not self._space_held:
            cam = evaluate_camera(self._state.doc, float(self._state.current_frame))
            self._state.set_camera_property_keyframe("zoom", max(0.001, min(1000.0, cam.zoom * factor)))
            self.update()
            return
        new_zoom = max(0.005, min(32.0, self._view_zoom * factor))
        cursor = event.position()
        stage_pt = self._screen_to_stage(cursor)
        self._view_zoom = new_zoom
        self._view_pan = QPointF(cursor.x() - stage_pt.x * new_zoom, cursor.y() - stage_pt.y * new_zoom)
        if self._last_render_ms > 24.0:
            self._crisp_zoom_timer.start()
        self.update()

    def tabletEvent(self, event: QTabletEvent) -> None:
        if event.type() in (QTabletEvent.Type.TabletPress, QTabletEvent.Type.TabletMove):
            self._last_tablet_pressure = max(0.05, min(1.0, float(event.pressure())))
        elif event.type() == QTabletEvent.Type.TabletRelease:
            self._last_tablet_pressure = None
        event.ignore()

    def _is_layer_visible_at_frame(self, lyr: Layer, frame: float) -> bool:
        """Return True iff *lyr* is actually visible at *frame* (respects clip range & opacity track)."""
        return self._geom.is_layer_visible_at_frame(lyr, frame)

    @staticmethod
    def _active_switch_children(sw: SwitchLayer, frame: float) -> list[Layer]:
        """Return the currently active child of a SwitchLayer at *frame* (matching renderer.py)."""
        return ViewportGeometry.active_switch_children(sw, frame)

    def _pick_layer_at(self, stage_pt: Vec2) -> Layer | None:
        return self._geom.pick_layer_at(stage_pt)

    def _pick_deepest_vector_at(
        self,
        stage_pt: Vec2,
        allow_open_interior: bool = False,
    ) -> tuple[VectorLayer, int] | None:
        return self._geom.pick_deepest_vector_at(stage_pt, allow_open_interior=allow_open_interior)

    def eventFilter(self, obj, ev) -> bool:
        if self._handle_inline_text_key_event(obj, ev):
            return True
        return super().eventFilter(obj, ev)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if getattr(self, "_editing_text_layer_id", None) is not None:
            self._commit_inline_text_edit(cancel=False)
        if (
            not self._space_held
            and (
                (self._state.view_3d_enabled and self._state.view_3d_progress > 0.08)
                or self._state.active_tool == ToolType.SCENE3D_SELECT
            )
            and event.button() == Qt.MouseButton.LeftButton
        ):
            st_pt = self._screen_to_stage(event.position())
            giz_hit = self._hit_test_3d_axis_gizmo(st_pt)
            if giz_hit is not None:
                axis = giz_hit["axis"]
                lyr = giz_hit["layer"]
                tf_cur = evaluate_layer_transform(lyr, float(self._state.current_frame))
                start_val = tf_cur.x if axis == "x" else (tf_cur.y if axis == "y" else tf_cur.z)
                self._gizmo_3d_drag = {
                    "layer_id": lyr.id,
                    "axis": axis,
                    "start_val": float(start_val),
                    "cur_val": float(start_val),
                    "dir2d": giz_hit["dir2d"],
                    "scale": float(giz_hit["scale"]),
                }
                self._set_dragging(True)
                self._drag_start_stage = st_pt
                self._drag_start_screen = event.position()
                self._state.begin_undo_transaction(f"3D Move {axis.upper()}")
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
                self.update()
                return
        if not self._space_held and (
            (self._state.active_tool in (ToolType.ORBIT_WORKSPACE, ToolType.PANTILT_WORKSPACE, ToolType.SCENE3D_ORBIT) and event.button() == Qt.MouseButton.LeftButton)
            or (
                self._state.view_3d_enabled
                and (
                    event.button() == Qt.MouseButton.RightButton
                    or (
                        event.button() == Qt.MouseButton.LeftButton
                        and (
                            bool(event.modifiers() & Qt.KeyboardModifier.AltModifier)
                            or self._state.active_tool in (ToolType.SELECT, ToolType.HAND)
                        )
                    )
                )
            )
        ):
            self._begin_3d_orbit(event.position())
            return
        if event.button() == Qt.MouseButton.MiddleButton or (
            event.button() == Qt.MouseButton.LeftButton and (self._space_held or self._state.active_tool == ToolType.HAND)
        ):
            self._begin_pan(event.position())
            return
        if event.button() != Qt.MouseButton.LeftButton:
            return

        pos = event.position()
        stage_pt = self._screen_to_stage(pos)
        if self._show_rulers and pos.y() < 20.0 and pos.x() >= 20.0:
            self._guides_h.append(stage_pt.y)
            self._dragging_guide = ("h", len(self._guides_h) - 1)
            self.update()
            return
        if self._show_rulers and pos.x() < 20.0 and pos.y() >= 20.0:
            self._guides_v.append(stage_pt.x)
            self._dragging_guide = ("v", len(self._guides_v) - 1)
            self.update()
            return
        if self._try_press_motion_path(event, stage_pt):
            return
        if self._show_guides and self._state.active_tool in (ToolType.SELECT, ToolType.HAND):
            tol = 6.0 / max(0.1, self._view_zoom)
            for idx, gy in enumerate(self._guides_h):
                if abs(stage_pt.y - gy) <= tol:
                    self._dragging_guide = ("h", idx)
                    return
            for idx, gx in enumerate(self._guides_v):
                if abs(stage_pt.x - gx) <= tol:
                    self._dragging_guide = ("v", idx)
                    return

        self._set_dragging(True)
        self._drag_start_screen = event.position()
        self._prev_zoom_pos = event.position()
        self._prev_rot_screen = event.position()
        self._drag_start_stage = stage_pt
        self._drag_curr_stage = stage_pt

        tool = self._state.active_tool
        self._state.begin_undo_transaction(f"Tool: {tool.value}")

        if not self._space_held and tool in (
            ToolType.TRANSFORM,
            ToolType.TRANSFORM_POINTS,
            ToolType.SELECT,
            ToolType.RECTANGLE,
            ToolType.DRAW_SHAPE,
        ):
            corner_hit = self._hit_test_live_corner_widget(stage_pt)
            if corner_hit is not None:
                self._start_live_corner_drag(corner_hit, stage_pt, event.modifiers())
                if self._live_corner_drag is not None:
                    self.setCursor(Qt.CursorShape.PointingHandCursor)
                    self.update()
                    return
            elif self._active_live_corners:
                self._active_live_corners.clear()
                self._active_live_corner_target = None
                self.update()

        handler = self._tool_registry.get(tool)
        if handler is not None:
            handler.on_press(event, stage_pt, tool)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        self._hover_stage_pt = self._screen_to_stage(event.position())
        if self._dragging_guide is not None:
            kind, idx = self._dragging_guide
            st = self._screen_to_stage(event.position())
            if kind == "h" and 0 <= idx < len(self._guides_h):
                self._guides_h[idx] = st.y
            elif kind == "v" and 0 <= idx < len(self._guides_v):
                self._guides_v[idx] = st.x
            self.update()
            return
        if self._panning:
            self._step_pan(event.position())
            return

        if self._orbiting_3d:
            self._step_3d_orbit(event.position())
            return

        if not self._dragging:
            if not self._space_held and (
                (self._state.view_3d_enabled and self._state.view_3d_progress > 0.08)
                or self._state.active_tool == ToolType.SCENE3D_SELECT
            ):
                ax_hit = self._hit_test_3d_axis_gizmo(self._hover_stage_pt)
                new_ax = ax_hit["axis"] if ax_hit is not None else None
                if new_ax != self._gizmo_3d_hover_axis:
                    self._gizmo_3d_hover_axis = new_ax
                    self.update()
                if ax_hit is not None:
                    self.setCursor(Qt.CursorShape.PointingHandCursor)
                    return
            elif self._gizmo_3d_hover_axis is not None:
                self._gizmo_3d_hover_axis = None
                self.update()
            if not self._space_held and self._state.active_tool in (
                ToolType.TRANSFORM,
                ToolType.TRANSFORM_POINTS,
                ToolType.SELECT,
                ToolType.RECTANGLE,
                ToolType.DRAW_SHAPE,
            ):
                corner_hit = self._hit_test_live_corner_widget(self._hover_stage_pt)
                new_hover = corner_hit["corner_idx"] if corner_hit is not None else None
                if new_hover != self._hover_live_corner:
                    self._hover_live_corner = new_hover
                    self.update()
                if corner_hit is not None:
                    self.setCursor(Qt.CursorShape.PointingHandCursor)
                    return
            elif self._hover_live_corner is not None:
                self._hover_live_corner = None
                self._apply_tool_cursor()
                self.update()
            if not self._space_held and self._state.active_tool in (
                ToolType.TRANSFORM,
                ToolType.SELECT,
                ToolType.TRANSFORM_POINTS,
                ToolType.PEN,
                ToolType.CURVATURE,
                ToolType.MOTION_PATH,
                ToolType.MOTION_ADD_POINT,
                ToolType.POSE_BONE,
                ToolType.SELECT_BONE,
                ToolType.IK_POSE,
            ):
                if self._hit_test_motion_path(self._hover_stage_pt) is not None:
                    self.setCursor(Qt.CursorShape.OpenHandCursor)
                    return
            if self._space_held or self._state.active_tool not in (ToolType.TRANSFORM, ToolType.SELECT):
                if self._hover_layer_rect is not None or self._hover_layer_id is not None:
                    self._hover_layer_rect = None
                    self._hover_layer_name = ""
                    self._hover_layer_id = None
            if not self._space_held:
                handler = self._tool_registry.get(self._state.active_tool)
                if handler is not None and handler.on_hover(event, self._hover_stage_pt, self._state.active_tool):
                    return
            self._apply_tool_cursor()
            return

        if self._gizmo_3d_drag is not None:
            self._update_3d_axis_drag(self._screen_to_stage(event.position()))
            return

        if self._active_motion_edit is not None:
            self._apply_motion_path_drag(self._screen_to_stage(event.position()))
            self._scene_rev += 1
            self.update()
            return

        if self._marquee_selecting_motion_x:
            self._drag_curr_stage = self._screen_to_stage(event.position())
            p0, p1 = self._drag_start_stage, self._drag_curr_stage
            rect = QRectF(min(p0.x, p1.x), min(p0.y, p1.y), abs(p1.x - p0.x), abs(p1.y - p0.y))
            new_sel = set(self._marquee_base_motion_x)
            for mk_kind, _sf0, _sf1, f_x, xpt in self._motion_x_pts:
                if rect.contains(xpt):
                    new_sel.add((mk_kind, f_x))
            self._selected_motion_x_frames = new_sel
            self.update()
            return

        stage_pt = self._screen_to_stage(event.position())
        delta_stage = stage_pt - self._drag_curr_stage
        self._drag_curr_stage = stage_pt
        tool = self._state.active_tool

        if self._live_corner_drag is not None:
            self._update_live_corner_drag(stage_pt, event.modifiers(), event.position())
            return

        handler = self._tool_registry.get(tool)
        if handler is not None and handler.on_move(event, stage_pt, delta_stage, tool):
            return

        self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._orbiting_3d:
            self._end_3d_orbit()
            return
        if self._gizmo_3d_drag is not None:
            self._gizmo_3d_drag = None
            self._active_3d_snap_lines.clear()
            self._set_dragging(False)
            self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()
            self._state.selection_changed.emit()
            self._apply_tool_cursor()
            self.update()
            return
        self._pen_dragging_handles = False
        if self._dragging_guide is not None and event.button() == Qt.MouseButton.LeftButton:
            kind, idx = self._dragging_guide
            pos = event.position()
            if kind == "h" and pos.y() < 20.0 and 0 <= idx < len(self._guides_h):
                self._guides_h.pop(idx)
            elif kind == "v" and pos.x() < 20.0 and 0 <= idx < len(self._guides_v):
                self._guides_v.pop(idx)
            self._dragging_guide = None
            self.update()
            return
        if event.button() == Qt.MouseButton.MiddleButton or (event.button() == Qt.MouseButton.LeftButton and self._panning):
            self._end_pan()
            return
        if event.button() != Qt.MouseButton.LeftButton or not self._dragging:
            self._state.is_interacting = False
            return

        self._set_dragging(False)
        self._drag_bone_tip = False
        self._bone_drag_handle = None
        self._bone_drag_start_pos = None
        self._ik_drag_tip_offset = None
        self._bone_rot_angle_offset = 0.0
        ik_test_snap = getattr(self, "_ik_test_mode_snapshot", None)
        if ik_test_snap is not None:
            self._ik_test_mode_snapshot = None
            t_layer, bones_snap, tracks_snap = ik_test_snap
            for bn in t_layer.bones:
                if bn.id in bones_snap:
                    bx, by, ba = bones_snap[bn.id]
                    bn.position = Vec2(bx, by)
                    bn.angle = ba
            t_layer.bone_tracks = tracks_snap
            self._state._undo_tx = None
            self._scene_rev += 1
        self._active_motion_edit = None
        self._active_vector_handle = None
        self._active_scale_handle = None
        self._active_crop_handle = None
        self._smart_bone_drag = False
        self._path_drag_orig = None
        self._state.scene_dirty.emit()
        self._scale_start_bounds = None
        self._active_snap_x = None
        self._active_snap_y = None
        self._active_spacing_guides = []
        self._active_3d_snap_lines.clear()
        self._drag_layer_start_xy = None
        self._drag_layer_start_bounds = None
        self._multi_tf_start = None
        self._marquee_selecting_layers = False
        self._hud_text = ""
        self._radius_start_rect = None
        if self._live_corner_drag is not None:
            drag = self._live_corner_drag
            if not drag.get("moved", False):
                target = (drag["layer_id"], int(drag["path_idx"]))
                c_idx = int(drag["corner_idx"])
                shift_held = bool(
                    drag.get("modifiers_at_press", Qt.KeyboardModifier.NoModifier)
                    & Qt.KeyboardModifier.ShiftModifier
                )
                if self._active_live_corner_target != target:
                    self._active_live_corners = {c_idx}
                    self._active_live_corner_target = target
                elif shift_held:
                    if c_idx in self._active_live_corners:
                        self._active_live_corners.remove(c_idx)
                    else:
                        self._active_live_corners.add(c_idx)
                    if not self._active_live_corners:
                        self._active_live_corner_target = None
                else:
                    if self._active_live_corners == {c_idx}:
                        self._active_live_corners.clear()
                        self._active_live_corner_target = None
                    else:
                        self._active_live_corners = {c_idx}
                        self._active_live_corner_target = target
            self._live_corner_drag = None
            self._set_dragging(False)
            self._state.commit_undo_transaction()
            self._state.selection_changed.emit()
            self._apply_tool_cursor()
            self.update()
            return

        stage_pt = self._screen_to_stage(event.position())
        tool = self._state.active_tool
        handler = self._tool_registry.get(tool)
        if handler is not None and handler.on_release(event, stage_pt, tool):
            return

        self._noise_orig_pts.clear()
        self._prev_zoom_pos = event.position()
        self._prev_rot_screen = event.position()

        was_marquee_pts = self._marquee_selecting_points
        self._marquee_selecting_points = False
        self._marquee_selecting_motion_x = False
        self._marquee_base_motion_x.clear()
        self._active_lasso_drag = False
        self._lasso_points.clear()
        self._marquee_base_points.clear()
        self._marquee_world_pts_cache.clear()
        self._marquee_selecting_bones = False
        self._marquee_base_bones.clear()
        self._point_drag_orig_pos.clear()
        if self._point_drag_dirty:
            self._point_drag_dirty = False
            self._state.scene_dirty.emit()
        if was_marquee_pts:
            self._state.selection_changed.emit()
        self._active_vector_point = None
        self._pt_box_handle = None
        self._pt_box_start_bounds = None
        self._pt_box_snapshot.clear()
        self._pt_box_rot_deg = 0.0
        self._warp_orig_pts = None
        self._warp_bounds = None
        self._state.commit_undo_transaction()
        self.update()

    def _default_cursor_for_tool(self) -> QCursor:
        from src.ui.icons import make_tool_cursor
        return make_tool_cursor(self._state.active_tool)

    def _apply_tool_cursor(self) -> None:
        if self._space_held:
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        else:
            self.setCursor(self._default_cursor_for_tool())

    def _rotated_resize_cursor(self, angle_deg: float) -> QCursor:
        """Return a cached sleek double-headed resize cursor rotated to *angle_deg* (degrees CW from +X)."""
        key = int(round(angle_deg / 5.0) * 5) % 180
        dpr = max(1.0, float(self.devicePixelRatioF()))
        cache_key = (key, round(dpr, 2))
        cache = getattr(self, "_resize_cursor_cache", None)
        if cache is None:
            cache = {}
            self._resize_cursor_cache = cache
        if cache_key in cache:
            return cache[cache_key]

        logical = 20
        phys = max(1, int(round(logical * dpr)))
        pm = QPixmap(phys, phys)
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.translate(logical * 0.5, logical * 0.5)
        p.rotate(float(key))

        # Sleek standard-size double-headed arrow (~14 px long, slim shaft & arrowheads)
        arrow = QPolygonF([
            QPointF(-6.8, 0.0),
            QPointF(-3.4, -2.9),
            QPointF(-3.4, -0.85),
            QPointF(3.4, -0.85),
            QPointF(3.4, -2.9),
            QPointF(6.8, 0.0),
            QPointF(3.4, 2.9),
            QPointF(3.4, 0.85),
            QPointF(-3.4, 0.85),
            QPointF(-3.4, 2.9),
        ])
        p.setPen(QPen(QColor("#FFFFFF"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QColor("#FFFFFF"))
        p.drawPolygon(arrow)
        p.setPen(QPen(QColor("#111827"), 0.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QColor("#111827"))
        p.drawPolygon(arrow)
        p.end()

        cur = QCursor(pm, logical // 2, logical // 2)
        cache[cache_key] = cur
        return cur

    def _apply_hover_cursor(self, handle: str | None, box_rot_deg: float = 0.0) -> None:
        base_angles = {
            "L": 0.0,
            "R": 0.0,
            "TL": 45.0,
            "BR": 45.0,
            "T": 90.0,
            "B": 90.0,
            "TR": 135.0,
            "BL": 135.0,
        }
        if handle in base_angles:
            total_deg = (base_angles[handle] + float(box_rot_deg)) % 180.0
            self.setCursor(self._rotated_resize_cursor(total_deg))
        elif handle == "RADIUS":
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        elif handle in ("PIVOT", "MOVE"):
            from src.ui.icons import make_move_cursor
            self.setCursor(make_move_cursor(self.devicePixelRatioF()))
        elif handle == "ROT":
            from src.ui.icons import make_rotate_cursor
            self.setCursor(make_rotate_cursor(self.devicePixelRatioF()))
        else:
            self.setCursor(self._default_cursor_for_tool())

    def _draw_live_corner_widgets(self, painter: QPainter) -> None:
        """Draw Adobe Illustrator / Photoshop style 4 live corner-radius ⊙ handles on box shapes."""
        self._vector_overlay.draw_live_corner_widgets(painter)

    def _layer_3d_world_center(self, layer: Layer, frame: float) -> tuple[float, float, float]:
        """Return (wx, wy, wz) 3D center of `layer` in stage space for 3D Figma snap guides."""
        return self._snap_engine.layer_3d_world_center(layer, frame)

    def _snap_3d_layer_move(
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
        return self._snap_engine.snap_3d_layer_move(
            layer, nx, ny, nz, snap_x=snap_x, snap_y=snap_y, snap_z=snap_z, disabled=disabled
        )

    def _draw_3d_snap_guides(self, painter: QPainter) -> None:
        """Draw Figma-style magenta 3D alignment guidelines when moving layers in 3D."""
        self._gizmo_3d_overlay.draw_3d_snap_guides(painter)

    def _draw_3d_axis_gizmo(self, painter: QPainter) -> None:
        """Draw R/G/B interactive 3D Axis Gizmo (X/Y/Z arrows) on the selected layer in 3D view."""
        self._gizmo_3d_overlay.draw_3d_axis_gizmo(painter)

    def _collect_draw_snap_rects(self, exclude_path_indices: set[int] | None = None) -> list[QRectF]:
        """Collect bounding rects of existing shapes on the active VectorLayer + sibling layers for Figma snap."""
        return self._snap_engine.collect_draw_snap_rects(exclude_path_indices=exclude_path_indices)

    def _snap_draw_shape_points(
        self, p0: Vec2, p1: Vec2, modifiers: Qt.KeyboardModifier, update_guides: bool = False
    ) -> tuple[Vec2, Vec2]:
        return self._snap_engine.snap_draw_shape_points(p0, p1, modifiers, update_guides=update_guides)

    def _snap_resize_scales(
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
        return self._snap_engine.snap_resize_scales(
            box,
            ax,
            ay,
            sx,
            sy,
            has_x,
            has_y,
            handle,
            exclude_path_indices=exclude_path_indices,
            disabled=disabled,
            keep_aspect=keep_aspect,
        )
