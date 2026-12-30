"""Central reactive StudioState combining document, 3D/project, vector, rigging & timeline mixins."""
from __future__ import annotations

from PySide6.QtCore import QObject, QSettings, Signal
from PySide6.QtGui import QUndoStack

from src.core.model.bones import Bone
from src.core.model.document import Document, create_demo_rig_document
from src.core.model.layers import Layer
from src.core.model.shapes import VectorPath
from src.core.model.types import ToolType
from src.state.studio_state.document_ops import DocumentLayerMixin
from src.state.studio_state.rigging_ops import RiggingOpsMixin
from src.state.studio_state.scene3d_project_ops import Scene3DProjectOpsMixin
from src.state.studio_state.timeline_media_ops import TimelineMediaOpsMixin
from src.state.studio_state.vector_ops import VectorOpsMixin


class StudioState(
    DocumentLayerMixin,
    Scene3DProjectOpsMixin,
    VectorOpsMixin,
    RiggingOpsMixin,
    TimelineMediaOpsMixin,
    QObject,
):
    """Central reactive state for the 2D animation editor."""

    document_changed = Signal()
    frame_changed = Signal(int)
    selection_changed = Signal()
    tool_changed = Signal(object)
    scene_dirty = Signal()
    live_transform_changed = Signal()
    process_status_changed = Signal(str, int, bool)  # (message, percent, running)
    cancel_process_requested = Signal()

    SCENE3D_TOOLS = frozenset({
        ToolType.SCENE3D_SELECT,
        ToolType.SCENE3D_ADD_MESH,
        ToolType.SCENE3D_EXTRUDE,
        ToolType.SCENE3D_ROTATE,
        ToolType.SCENE3D_ORBIT,
    })

    FRAME0_ONLY_BONE_TOOLS = frozenset({
        ToolType.ADD_BONE,
        ToolType.REPARENT_BONE,
        ToolType.BONE_STRENGTH,
        ToolType.OFFSET_BONE,
        ToolType.SKETCH_BONES,
    })
    FRAME0_ONLY_DRAW_TOOLS = frozenset({
        ToolType.PEN,
        ToolType.DRAW_SHAPE,
        ToolType.RECTANGLE,
        ToolType.ELLIPSE,
        ToolType.BRUSH,
        ToolType.BLOB_BRUSH,
        ToolType.ERASER,
        ToolType.DELETE_EDGE,
        ToolType.POINT_REDUCTION,
    })
    FRAME0_ONLY_TOOLS = FRAME0_ONLY_BONE_TOOLS

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._process_cancelled: bool = False
        self.doc: Document = create_demo_rig_document()
        self.current_frame: int = 0
        self.is_playing: bool = False
        self.selected_layer_id: str | None = self.doc.layers[-1].id if self.doc.layers else None
        self.selected_layer_ids: list[str] = [self.selected_layer_id] if self.selected_layer_id else []
        self.selected_bone_id: str | None = None
        self.selected_bone_ids: list[str] = []
        self.active_tool: ToolType = ToolType.SELECT
        self._sync_tool_for_selected_layer()
        _os = QSettings("2DCartoonStudio", "App")
        self.onion_skin: bool = bool(_os.value("onion_skin", False, type=bool))
        self.onion_before: int = int(_os.value("onion_before", 2, type=int))
        self.onion_after: int = int(_os.value("onion_after", 1, type=int))
        self.onion_step: int = int(_os.value("onion_step", 1, type=int))
        self.onion_opacity: float = float(_os.value("onion_opacity", 0.28, type=float))
        self.onion_outlines_only: bool = bool(_os.value("onion_outlines_only", False, type=bool))
        self.onion_colored_fills: bool = bool(_os.value("onion_colored_fills", True, type=bool))
        self.onion_relative_frames: bool = bool(_os.value("onion_relative_frames", True, type=bool))
        self.onion_selected_layer_only: bool = bool(_os.value("onion_selected_layer_only", False, type=bool))
        self.onion_draw_behind: bool = bool(_os.value("onion_draw_behind", True, type=bool))
        self.onion_before_color: str = str(_os.value("onion_before_color", "#D9383A") or "#D9383A")
        self.onion_after_color: str = str(_os.value("onion_after_color", "#4ADE80") or "#4ADE80")
        self.show_bones: bool = True
        self.show_bone_labels: bool = False
        self.bone_lasso_mode: bool = False
        self.show_subtitles: bool = True
        self.show_motion_path: bool = True
        self.rot_handle_pos: str = "top"  # "top", "bottom", "center", "left", "right"
        self.display_quality: str = "full"  # "full", "fast", "outline"
        self.show_fills: bool = True
        self.show_strokes: bool = True
        self.show_images: bool = True
        self.show_labels: bool = False
        self.fade_unselected_layers: bool = False
        self.gpu_caching: bool = True
        self.checker_selection: bool = True
        self.active_timeline_row_kind: str = "transform"
        self.view_3d_enabled: bool = False
        self.view_3d_progress: float = 0.0
        self.view_3d_pitch: float = 35.0
        self.view_3d_yaw: float = -25.0
        self.view_3d_explode: float = 0.0
        self.view_3d_show_grid: bool = True
        self.view_3d_show_planes: bool = False
        self.camera_orbit_axis: str = "free"  # "free", "y", "x", "pan", "roll"
        self.mesh3d_active_kind: str = "house"
        self.pattern_preview: bool = False
        self.symmetry_mode: str = "off"
        self.last_transform_delta: tuple[float, float, float, float, float] = (40.0, 0.0, 0.0, 1.0, 1.0)
        self.auto_bind_on_add_bone: bool = True
        self.gpu_acceleration: bool = bool(
            QSettings("2DCartoonStudio", "App").value("gpu_acceleration", False, type=bool)
        )
        self.active_fill_color: str = "#4FC3F7"
        self.active_stroke_color: str = "#1A1A2E"
        self.active_stroke_width: float = 3.0
        self.active_fill_mode: str = "solid"
        self.active_stroke_mode: str = "solid"
        self.active_gradient_color2: str = "#1E88E5"
        self.active_fill_brush_preset: str = "none"
        self.draw_auto_fill: bool = True
        self.draw_auto_stroke: bool = True
        self.magnet_radius: float = 60.0
        self.magnet_selected_only: bool = False
        self.scale_strokes_with_points: bool = False
        self.pen_ctrl_to_curve: bool = False
        self.pen_sharp_corners: bool = False
        self.brush_use_pressure: bool = True
        self.wand_contiguous: bool = False
        self.wand_target_hex: str = "#FFFFFF"
        self.repeat_mode: str = "none"
        self.timeline_consolidate: bool = False
        self.selected_path_idx: int | None = None
        self.selected_path_indices: list[int] = []
        self.draw_shape_kind: str = "rectangle"  # rectangle, ellipse, polygon, triangle, star, arrow, line
        self.draw_polygon_sides: int = 6
        self.draw_star_points: int = 5
        self.draw_star_inner_ratio: float = 0.45
        self.isolated_group_id: str | None = None
        self.wand_tolerance: float = 0.18
        self.wand_feather: float = 1.5
        # Moho 14.3 ("Mantis Shrimp") Brush settings
        self.brush_preset: str = "ink"
        self.brush_size: float = 8.0
        self.brush_opacity: float = 0.92
        self.brush_opacity_mode: str = "pressure"  # "pressure", "random", "fixed"
        self.brush_color_drift: float = 0.55
        self.brush_drift_color: str = "#FF7043"
        self.brush_drift_mode: str = "pressure"    # "pressure", "random", "fixed"
        self.brush_auto_weld: bool = True
        self.brush_taper: bool = True
        self.brush_smoothing: float = 40.0
        self.line_width_magnet: bool = False
        self.line_width_magnet_radius: float = 2.20
        self.curvature_show_handles: bool = True
        self.sketch_bone_length: float = 0.10
        self.sketch_scale_bones: bool = False
        self.scatter_source: str = "clipboard"
        self.scatter_spacing: float = 42.0
        self.scatter_angle_jitter: float = 25.0
        self.scatter_scale_jitter: float = 0.35
        self._copied_bones: list[Bone] = []
        self._copied_shapes: list[VectorPath] = []
        self._copied_shapes_source_layer_id: str | None = None
        self._copied_layers: list[Layer] = []
        self._just_pasted_paths: tuple[str, list[int]] | None = None
        self._copied_style = None
        self.editing_smart_action_id: str | None = None
        self.editing_action_name: str | None = None
        self._mainline_bone_tracks_backup: dict[str, dict] = {}
        self._mainline_layer_tracks_backup: dict[str, dict] = {}
        self._mainline_action_clips_backup: dict[str, list] = {}
        self._mainline_frame_backup: int = 0
        self._smart_edit_layer_id: str | None = None
        self._smart_rest_pts: dict[str, dict[str, tuple[float, float]]] = {}
        # {track_name: [(frame_offset, Keyframe), ...]} – relative to anchor_frame
        self._copied_keyframes: dict[str, list[tuple[int, object]]] = {}
        self._copied_kf_anchor: int = 0  # frame the copy was taken from
        self.undo_stack = QUndoStack(self)
        s_mem = QSettings("2DCartoonStudio", "App")
        self.low_ram_mode: bool = bool(s_mem.value("low_ram_mode", False, type=bool))
        default_undo = 20 if self.low_ram_mode else 40
        self.undo_limit: int = max(10, min(200, int(s_mem.value("undo_limit", default_undo, type=int))))
        self.undo_stack.setUndoLimit(self.undo_limit)
        self._undo_tx: tuple[str, int, tuple] | None = None
        self.is_interacting: bool = False
        self.current_file_path = None
        self.doc_file_paths: dict = {}

    def apply_memory_settings(self, low_ram: bool, undo_limit: int | None = None) -> None:
        """Persist and apply Low-RAM cache limits and Undo stack cap across the app."""
        from PySide6.QtGui import QPixmapCache
        from src.engine.rendering.media_cache import configure_cache_limits

        self.low_ram_mode = bool(low_ram)
        if undo_limit is None:
            self.undo_limit = 20 if self.low_ram_mode else 40
        else:
            self.undo_limit = max(10, min(200, int(undo_limit)))
        s = QSettings("2DCartoonStudio", "App")
        s.setValue("low_ram_mode", self.low_ram_mode)
        s.setValue("undo_limit", self.undo_limit)
        self.undo_stack.setUndoLimit(self.undo_limit)
        QPixmapCache.setCacheLimit((10 if self.low_ram_mode else 24) * 1024)
        configure_cache_limits(self.low_ram_mode)
        try:
            from src.ui.components.layer_tree import configure_thumb_cache_limit
            configure_thumb_cache_limit(self.low_ram_mode)
        except Exception:
            pass

    def free_memory(self) -> int:
        """Flush all rendering/thumbnail caches and run garbage collection; return bytes freed."""
        import gc
        from src.engine.rendering.media_cache import clear_all_render_caches

        before_rss = 0
        try:
            import psutil
            before_rss = int(psutil.Process().memory_info().rss)
        except Exception:
            pass
        clear_all_render_caches(include_video_caps=True, include_puppet=True)
        try:
            from src.ui.components.layer_tree import clear_layer_thumb_cache
            clear_layer_thumb_cache()
        except Exception:
            pass
        gc.collect()
        after_rss = before_rss
        try:
            import psutil
            after_rss = int(psutil.Process().memory_info().rss)
        except Exception:
            pass
        return max(0, before_rss - after_rss)

    def save_onion_skin_settings(self) -> None:
        s = QSettings("2DCartoonStudio", "App")
        s.setValue("onion_skin", bool(self.onion_skin))
        s.setValue("onion_before", int(self.onion_before))
        s.setValue("onion_after", int(self.onion_after))
        s.setValue("onion_step", int(self.onion_step))
        s.setValue("onion_opacity", float(self.onion_opacity))
        s.setValue("onion_outlines_only", bool(self.onion_outlines_only))
        s.setValue("onion_colored_fills", bool(self.onion_colored_fills))
        s.setValue("onion_relative_frames", bool(self.onion_relative_frames))
        s.setValue("onion_selected_layer_only", bool(self.onion_selected_layer_only))
        s.setValue("onion_draw_behind", bool(self.onion_draw_behind))
        s.setValue("onion_before_color", str(self.onion_before_color))
        s.setValue("onion_after_color", str(self.onion_after_color))
