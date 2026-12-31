from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QAction, QImage, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QDockWidget,
    QFileDialog,
    QInputDialog,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QStackedWidget,
    QTextEdit,
    QToolBar,
)

_KEY_PRESS_EVENT = QEvent.Type.KeyPress
_TEXT_INPUT_WIDGETS = (QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox)
from src.ui.components.spinner import MathDoubleSpinBox as QDoubleSpinBox, MathSpinBox as QSpinBox

from src.core.model.document import Document, create_controlled_bones_demo_document, create_demo_rig_document
from src.core.presets.khmer_comedy_story import attach_khmer_comedy_tts, create_khmer_comedy_story
from src.core.presets.khmer_modular_rig import create_khmer_modular_demo_document
from src.core.presets.pramik_rig import DEFAULT_PRAMIK_DIR, create_pramik_demo_document
from src.core.presets.template_rig import create_template_rig_document
from src.core.presets.khm_ghost_project import create_scene_document
from src.core.model.layers import ImageLayer, SwitchLayer, VectorLayer
from src.core.model.types import AudioTrack, ToolType
from src.core.serialization.project_io import (
    ensure_project_workspace,
    get_default_project_file,
    get_projects_root,
    import_ai_as_group,
    import_ai_paths,
    import_eps_paths,
    import_svg_paths,
    list_project_folders,
    load_project,
    load_srt_subtitles,
    save_project,
    save_project_to_title_folder,
)
from src.engine.audio import extract_wav_peaks, generate_auto_lipsync
from src.state.studio_state import StudioState
from src.ui.panels.assets import DesignPresetsPanel, LibraryPanel
from src.ui.panels.audio import SRTPanel
from src.ui.panels.console import ConsolePanel, log_event
from src.ui.panels.layers import LayerPanel
from src.ui.panels.properties import PropertiesPanel
from src.ui.panels.rigging import ActionsPanel, BoneBindPanel
from src.ui.panels.style import (
    BrushesPanel,
    GradientPanel,
    MohoStylePanel,
    PathfinderPanel,
    SwatchesPanel,
)
from src.ui.panels.timeline import TimelinePanel, VideoTimelinePanel
from src.ui.dialogs.export_dialog import ExportDialog
from src.ui.home_dashboard import HomeDashboardWidget
from src.ui.toolbar import ToolbarPanel
from src.ui.dialogs.tts_dialog import TTSDialog
from src.ui.viewport import StageContainerWidget, ViewportWidget


class MainWindow(QMainWindow):
    """Main dockable workspace for the 2D Cartoon Animation Studio."""

    def __init__(self) -> None:
        super().__init__()
        from src.ui.modern_icons import make_studio_icon
        self.setWindowTitle("2D Cartoon Animation Studio")
        self.setWindowIcon(make_studio_icon("app_logo", size=32))
        self.resize(1380, 860)
        self.setMinimumSize(640, 420)

        self.state = StudioState(self)
        self._stage_fullscreen = False
        self.setDockNestingEnabled(True)
        self.setDockOptions(
            QMainWindow.DockOption.AllowTabbedDocks
            | QMainWindow.DockOption.AllowNestedDocks
            | QMainWindow.DockOption.AnimatedDocks
            | QMainWindow.DockOption.GroupedDragging
        )
        self.setAcceptDrops(True)
        self.stage_container = StageContainerWidget(self.state, self)
        self.stage_container.setMinimumSize(180, 120)
        self.viewport = self.stage_container.viewport
        if hasattr(self.stage_container, "full_btn"):
            self.stage_container.full_btn.clicked.connect(self._toggle_stage_fullscreen)
        self.stage_container.home_btn.clicked.connect(self.show_home_dashboard)
        self.stage_container.home_btn.setVisible(False)

        self.home_dashboard = HomeDashboardWidget(self.state, self)
        self.home_dashboard.open_stage_requested.connect(self.show_stage_editor)
        self.home_dashboard.new_project_requested.connect(self._dashboard_new_project)
        self.home_dashboard.browse_files_requested.connect(self._dashboard_browse_files)
        self.home_dashboard.demo_project_requested.connect(self._dashboard_demo_project)
        self.home_dashboard.open_saved_project_requested.connect(self._dashboard_open_project)

        self._central_stack = QStackedWidget(self)
        self._central_stack.addWidget(self.home_dashboard)
        self._central_stack.addWidget(self.stage_container)
        self._central_stack.setCurrentWidget(self.stage_container)
        self.setCentralWidget(self._central_stack)

        self._setup_docks()
        self._top_nav_toolbar = QToolBar("Navigation & Tool Options", self)
        self._top_nav_toolbar.setObjectName("TopNavToolbar")
        self._top_nav_toolbar.setMovable(False)
        self._top_nav_toolbar.setFloatable(False)
        self._top_nav_toolbar.setContextMenuPolicy(Qt.ContextMenuPolicy.PreventContextMenu)
        self._top_nav_toolbar.setStyleSheet("QToolBar { border: 0px; padding: 0px; margin: 0px; spacing: 0px; }")
        self._top_nav_toolbar.addWidget(self.stage_container.top_nav_widget)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self._top_nav_toolbar)
        self._setup_menus()
        self.apply_language_texts()
        from src.ui.components.tooltip_helper import install_tooltip_helper
        install_tooltip_helper()
        from src.ui.dialogs.shortcut_editor_dialog import apply_saved_shortcuts
        apply_saved_shortcuts(self)
        self._saved_dock_visibility: dict[QDockWidget, bool] = {}
        self._restore_app_workspace()
        self._set_editor_docks_visible(True)
        self._psd_watch_timer = QTimer(self)
        self._psd_watch_timer.timeout.connect(self._poll_psd_live_links)
        self._psd_watch_timer.start(1500)

        self._autosave_timer = QTimer(self)
        self._autosave_timer.timeout.connect(self._run_autosave)
        self._autosave_timer.start(60_000)

        self._cmd_palette_sc = QShortcut(QKeySequence("Ctrl+K"), self)
        self._cmd_palette_sc.setContext(Qt.ShortcutContext.WindowShortcut)
        self._cmd_palette_sc.activated.connect(self._open_command_palette)

        import shutil
        from PySide6.QtWidgets import QLabel, QProgressBar, QPushButton

        sb = self.statusBar()
        self._tool_hint_lbl = QLabel()
        self._tool_hint_lbl.setStyleSheet("padding-left: 6px; font-size: 11px;")
        sb.addWidget(self._tool_hint_lbl, 1)

        self._proc_log_lbl = QLabel("Ready")
        self._proc_log_lbl.setStyleSheet("padding: 0 8px; font-size: 11px; color: #94A3B8;")
        sb.addPermanentWidget(self._proc_log_lbl)

        from PySide6.QtCore import QSize as _QSize
        from src.ui.modern_icons import make_studio_icon
        self._stop_proc_btn = QPushButton("Stop")
        self._stop_proc_btn.setIcon(make_studio_icon("stop_square", color="#FFFFFF", size=10))
        self._stop_proc_btn.setIconSize(_QSize(10, 10))
        self._stop_proc_btn.setFixedHeight(20)
        self._stop_proc_btn.setStyleSheet(
            "QPushButton { background: #DC2626; color: #FFFFFF; border: 1px solid #EF4444; border-radius: 0px; "
            "padding: 0 10px; font-weight: 700; font-size: 10px; }"
            "QPushButton:hover { background: #B91C1C; }"
            "QPushButton:disabled { background: #1E2430; border-color: #282E3A; color: #525C6E; }"
        )
        self._stop_proc_btn.setEnabled(False)
        self._stop_proc_btn.clicked.connect(self.state.request_stop_process)
        sb.addPermanentWidget(self._stop_proc_btn)

        self._proc_progress = QProgressBar()
        self._proc_progress.setRange(0, 100)
        self._proc_progress.setValue(0)
        self._proc_progress.setTextVisible(False)
        self._proc_progress.setFixedSize(110, 10)
        self._proc_progress.setStyleSheet(
            "QProgressBar { background: #11141A; border-radius: 0px; border: 1px solid #282E3A; }"
            "QProgressBar::chunk { background: #3B82F6; border-radius: 0px; }"
        )
        sb.addPermanentWidget(self._proc_progress)

        self._ram_btn = QPushButton("RAM —")
        self._ram_btn.setIcon(make_studio_icon("ram", color="#38BDF8", size=12))
        self._ram_btn.setIconSize(_QSize(12, 12))
        self._ram_btn.setFixedHeight(20)
        self._ram_btn.setToolTip("Click to free render caches & reduce RAM usage (ចុចដើម្បីសម្អាត RAM)")
        self._ram_btn.setStyleSheet(
            "QPushButton { background: #142236; color: #38BDF8; border: 1px solid #2A3F5F; "
            "border-radius: 0px; padding: 0 8px; font-size: 10px; font-weight: 700; }"
            "QPushButton:hover { border-color: #38BDF8; background: #1E3A5F; color: #FFFFFF; }"
        )
        self._ram_btn.clicked.connect(self._on_free_ram_clicked)
        sb.addPermanentWidget(self._ram_btn)

        self._proc_pct_lbl = QLabel("0%")
        self._proc_pct_lbl.setStyleSheet("padding: 0 6px; font-size: 11px; font-weight: bold;")
        sb.addPermanentWidget(self._proc_pct_lbl)

        hw_on = bool(getattr(self.state, "gpu_acceleration", False))
        self._hw_lbl = QLabel(f"GPU: {'ON' if hw_on else 'OFF'}")
        self._hw_lbl.setStyleSheet(f"padding: 0 6px; font-size: 11px; color: {'#4ADE80' if hw_on else '#94A3B8'};")
        sb.addPermanentWidget(self._hw_lbl)

        ff_ok = shutil.which("ffmpeg") is not None
        self._ff_lbl = QLabel("FFmpeg: OK" if ff_ok else "FFmpeg: Missing")
        self._ff_lbl.setStyleSheet(f"padding: 0 6px; font-size: 11px; color: {'#38BDF8' if ff_ok else '#F87171'};")
        sb.addPermanentWidget(self._ff_lbl)

        self._ram_lbl = QLabel("RAM: --MB")
        self._ram_lbl.setVisible(False)
        sb.addPermanentWidget(self._ram_lbl)

        self._ver_lbl = QLabel("v2.5 Studio")
        self._ver_lbl.setStyleSheet("padding: 0 8px; font-size: 11px; color: #64748B;")
        sb.addPermanentWidget(self._ver_lbl)

        self.state.tool_changed.connect(self._update_status_tool_hint)
        self.state.process_status_changed.connect(self._on_process_status)
        self._update_status_tool_hint(self.state.active_tool)

        self._ram_timer = QTimer(self)
        self._ram_timer.timeout.connect(self._refresh_ram_status)
        self._ram_timer.timeout.connect(self._update_ram_label)
        self._ram_timer.start(4000)
        self._refresh_ram_status()
        self._update_ram_label()
        self.apply_theme_styles()

    def _on_process_status(self, message: str, percent: int, running: bool) -> None:
        self._proc_log_lbl.setText(message)
        self._proc_progress.setValue(percent)
        self._proc_pct_lbl.setText(f"{percent}%")
        self._stop_proc_btn.setEnabled(running)

    def _update_ram_label(self) -> None:
        mb = 0
        try:
            import ctypes
            from ctypes import wintypes

            class _PMC(ctypes.Structure):
                _fields_ = [
                    ("cb", wintypes.DWORD),
                    ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            pmc = _PMC()
            pmc.cb = ctypes.sizeof(_PMC)
            h = ctypes.windll.kernel32.GetCurrentProcess()
            if ctypes.windll.psapi.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb):
                mb = int(pmc.WorkingSetSize // (1024 * 1024))
        except Exception:
            pass
        self._ram_lbl.setText(f"RAM: {mb}MB" if mb > 0 else "RAM: --")

    def _update_status_tool_hint(self, tool: ToolType) -> None:
        guides: dict[ToolType, str] = {
            ToolType.SELECT: "Select Points (G): ចុច ឬអូសប្រអប់រើស Points (ចំណុចក្រហម) • Shift+Click បន្ថែម • អូសផ្លាស់ទី",
            ToolType.TRANSFORM: "Transform (T): អូសជ្រុងពង្រីក/បង្រួម • អូសចំណុចបៃតងបង្វិល • អូស + ប្តូរ Pivot",
            ToolType.TRANSFORM_POINTS: "Transform Points: អូសចំណុច Vector ប្តូរទម្រង់ • Shift+Click រើសច្រើនចំណុច",
            ToolType.PEN: "Add Point / Pen (P): ចុចបង្កើតចំណុច • អូសធ្វើខ្សែកោង • Double-Click ឬ Enter បញ្ចប់",
            ToolType.BRUSH: "Freehand Brush (B): អូសគូរខ្សែសេរី (Auto-Weld & Taper)",
            ToolType.BLOB_BRUSH: "Blob Brush: អូសគូរផ្ទៃរាងពេញដោយផ្ទាល់",
            ToolType.DRAW_SHAPE: "Draw Shape (M): អូសលើ Stage គូរ Rectangle / Ellipse / Star / Triangle / Arrow",
            ToolType.RECTANGLE: "Rectangle: អូសលើ Stage គូរប្រអប់ (កាន់ Shift ដើម្បីស្មើជ្រុង)",
            ToolType.ELLIPSE: "Ellipse: អូសលើ Stage គូររង្វង់ ឬអេលីប",
            ToolType.CURVATURE: "Curvature: អូសលើចំណុច Vector ប្តូរពីជ្រុងស្រួច (Peak) ទៅកោងរលូន (Smooth)",
            ToolType.ERASER: "Eraser: អូសលុបចំណុច ឬខ្សែ Vector",
            ToolType.POINT_REDUCTION: "Point Reduction: អូសកាត់បន្ថយចំណុចលើសឱ្យរលូន",
            ToolType.DELETE_EDGE: "Delete Edge: ចុចលើបន្ទាត់/ជ្រុងដើម្បីកាត់ផ្តាច់",
            ToolType.MAGNET: "Magnet: អូសរុញចំណុច Vector ជិតៗតាមមាត្រដ្ឋាន",
            ToolType.PERSPECTIVE_POINTS: "Perspective Points: អូសជ្រុងដើម្បីពត់ទម្រង់ 3D Perspective",
            ToolType.SHEAR_POINTS: "Shear Points: អូសដើម្បីផ្អៀងទម្រង់",
            ToolType.BEND_POINTS: "Bend Points: អូសដើម្បីកោងទម្រង់",
            ToolType.NOISE: "Noise: អូសបន្ថែមរំញ័រ/រលកលើបន្ទាត់ Vector",
            ToolType.TEXT: "Text Tool: ចុចលើ Stage ដើម្បីសរសេរអក្សរខ្មែរ / English",
            ToolType.SELECT_SHAPE: "Select Shape (Q): ចុចរើសផ្ទៃ Shape ប្តូរពណ៌ Fill / Stroke / Effect",
            ToolType.PAINT_BUCKET: "Paint Bucket (G): ចុចចាក់ពណ៌ចូលក្នុងតំបន់បិទជិត",
            ToolType.CREATE_SHAPE: "Create Shape (U): រើសចំណុចរួចចុចបង្កើតផ្ទៃ Shape ថ្មី",
            ToolType.EYEDROPPER: "Eyedropper (I): ចុចជក់យកពណ៌ពីលើ Stage",
            ToolType.LINE_WIDTH: "Line Width (W): អូសលើចំណុចដើម្បីកែបន្ទាត់ក្រាស់/ស្តើង",
            ToolType.HIDE_EDGE: "Hide Edge (H): ចុចលាក់ ឬបង្ហាញបន្ទាត់ស៊ុមខាងក្រៅ",
            ToolType.COLOR_POINTS: "Color Points: ចុចដាក់ពណ៌ Gradient តាមចំណុច Vector",
            ToolType.ADD_BONE: "Add Bone (A): អូសលើ Canvas បង្កើតឆ្អឹងថ្មី • ចុចម្តងបង្កើត Pin Bone",
            ToolType.SKETCH_BONES: "Sketch Bones: គូរខ្សែតែមួយដងដើម្បីបង្កើតខ្សែសង្វាក់ឆ្អឹងច្រើនតំណ",
            ToolType.SELECT_BONE: "Select Bone (B): ចុចរើសឆ្អឹង • Double-Click បើក Bone Constraints",
            ToolType.REPARENT_BONE: "Reparent Bone: អូសពីឆ្អឹងកូនទៅឆ្អឹងមេដើម្បីតភ្ជាប់",
            ToolType.BONE_STRENGTH: "Bone Strength (S): អូសឆ្វេង/ស្តាំលើឆ្អឹងដើម្បីពង្រីក/បង្រួមឥទ្ធិពល",
            ToolType.OFFSET_BONE: "Offset Bone: អូសផ្លាស់ទីឆ្អឹងនៅ Frame 0 ដោយមិនប៉ះពាល់រូបភាព",
            ToolType.POSE_BONE: "Transform Bone (T): អូសបង្វិលឆ្អឹង • អូសចំណុចខៀវចុងឆ្អឹងដើម្បីទាញប្រវែង",
            ToolType.IK_POSE: "Manipulate Bones (Z): អូសចុងដៃ/ជើងដើម្បីទាញបត់បែន IK ទាំងអស់",
            ToolType.SET_ORIGIN: "Set Origin (O): ចុចលើ Stage កំណត់ចំណុចកណ្តាល (+) Pivot របស់ Layer",
            ToolType.ROTATE_LAYER_XY: "Rotate Layer XY: អូសលើ Stage ដើម្បីបង្វិល Layer ជា 3D ជុំវិញអ័ក្ស X និង Y",
            ToolType.SHEAR_LAYER: "Shear Layer: អូសលើ Stage ដើម្បីផ្អៀង Layer តាមអ័ក្ស X / Y (កាន់ Shift ដើម្បីចាក់សោអ័ក្ស)",
            ToolType.CAMERA: "Camera: អូសផ្លាស់ទីកាមេរ៉ា • Shift+Drag Orbit • Ctrl+Drag Roll • Alt+Drag Zoom",
            ToolType.HAND: "Hand / Pan (Space): អូសរំកិលផ្ទៃ Stage • Wheel ដើម្បី Zoom",
        }
        msg = guides.get(tool, f"Tool: {tool.value.replace('_', ' ').title()}")
        self._tool_hint_lbl.setText(msg)

    def _setup_docks(self) -> None:
        self.toolbar_panel = ToolbarPanel(self.state, self)
        self.tool_dock = QDockWidget("Tools", self)
        self.tool_dock.setWidget(self.toolbar_panel)
        self.tool_dock.setMinimumWidth(46)
        self.tool_dock.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.tool_dock)

        self.layer_panel = LayerPanel(self.state, self)
        self.layer_dock = QDockWidget("Layers", self)
        self.layer_dock.setWidget(self.layer_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.layer_dock)

        self.properties_panel = PropertiesPanel(self.state, self)
        self.prop_dock = QDockWidget("Properties", self)
        self.prop_dock.setWidget(self.properties_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.prop_dock)

        self.library_panel = LibraryPanel(self.state, self)
        self.library_dock = QDockWidget("Library — Live Animated Assets", self)
        self.library_dock.setWidget(self.library_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.library_dock)
        self.tabifyDockWidget(self.prop_dock, self.library_dock)

        self.actions_panel = ActionsPanel(self.state, self)
        self.actions_dock = QDockWidget("Actions & Animation Preview", self)
        self.actions_dock.setWidget(self.actions_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.actions_dock)
        self.tabifyDockWidget(self.library_dock, self.actions_dock)

        self.srt_panel = SRTPanel(self.state, self)
        self.srt_dock = QDockWidget("SRT / CC & Voice Studio", self)
        self.srt_dock.setWidget(self.srt_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.srt_dock)
        self.tabifyDockWidget(self.actions_dock, self.srt_dock)

        self.brushes_panel = BrushesPanel(self.state, self)
        self.brushes_dock = QDockWidget("Brushes", self)
        self.brushes_dock.setWidget(self.brushes_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.brushes_dock)
        self.tabifyDockWidget(self.srt_dock, self.brushes_dock)

        self.swatches_panel = SwatchesPanel(self.state, self)
        self.swatches_dock = QDockWidget("Swatches", self)
        self.swatches_dock.setWidget(self.swatches_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.swatches_dock)
        self.tabifyDockWidget(self.brushes_dock, self.swatches_dock)

        self.pathfinder_panel = PathfinderPanel(self.state, self)
        self.pathfinder_dock = QDockWidget("Pathfinder", self)
        self.pathfinder_dock.setWidget(self.pathfinder_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.pathfinder_dock)
        self.tabifyDockWidget(self.swatches_dock, self.pathfinder_dock)

        self.gradient_panel = GradientPanel(self.state, self)
        self.gradient_dock = QDockWidget("Gradient", self)
        self.gradient_dock.setWidget(self.gradient_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.gradient_dock)
        self.tabifyDockWidget(self.pathfinder_dock, self.gradient_dock)

        self.style_panel = MohoStylePanel(self.state, self)
        self.style_dock = QDockWidget("Style", self)
        self.style_dock.setWidget(self.style_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.style_dock)
        self.tabifyDockWidget(self.gradient_dock, self.style_dock)
        self._apply_dock_corners()

        self.bone_bind_panel = BoneBindPanel(self.state, self.viewport, self)
        self.bone_bind_dock = QDockWidget("Bone Bind", self)
        self.bone_bind_dock.setObjectName("BoneBindDock")
        self.bone_bind_dock.setWidget(self.bone_bind_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.bone_bind_dock)
        self.tabifyDockWidget(self.style_dock, self.bone_bind_dock)

        self.design_presets_panel = DesignPresetsPanel(self.state, self)
        self.design_presets_dock = QDockWidget("Design & Presets", self)
        self.design_presets_dock.setObjectName("DesignPresetsDock")
        self.design_presets_dock.setWidget(self.design_presets_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.design_presets_dock)
        self.tabifyDockWidget(self.bone_bind_dock, self.design_presets_dock)

        self.timeline_panel = TimelinePanel(self.state, self)
        self.stage_container.attach_playback(self.timeline_panel._playback)
        self.timeline_panel.setMinimumSize(200, 110)
        self.time_dock = QDockWidget("Timeline", self)
        self.time_dock.setWidget(self.timeline_panel)
        self.time_dock.setMinimumHeight(110)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.time_dock)

        self.console_panel = ConsolePanel(self)
        self.console_panel.attach_state(self.state)
        self.console_dock = QDockWidget("Console & Process", self)
        self.console_dock.setWidget(self.console_panel)
        self.console_dock.setMinimumHeight(100)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.console_dock)
        self.tabifyDockWidget(self.time_dock, self.console_dock)

        self.video_panel = VideoTimelinePanel(self.state, self.timeline_panel._playback, self)
        self.video_dock = QDockWidget("Video Editor (CapCut)", self)
        self.video_dock.setWidget(self.video_panel)
        self.video_dock.setMinimumHeight(110)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.video_dock)
        self.tabifyDockWidget(self.console_dock, self.video_dock)
        self.time_dock.raise_()
        self._apply_dock_corners()

        for d in (
            self.layer_dock, self.prop_dock, self.library_dock, self.actions_dock, self.srt_dock,
            self.brushes_dock, self.swatches_dock, self.pathfinder_dock, self.gradient_dock,
            self.style_dock, self.bone_bind_dock, self.design_presets_dock,
        ):
            d.setMinimumSize(160, 90)

        for name, dock in [
            ("tool_dock", self.tool_dock),
            ("layer_dock", self.layer_dock),
            ("prop_dock", self.prop_dock),
            ("library_dock", self.library_dock),
            ("actions_dock", self.actions_dock),
            ("srt_dock", self.srt_dock),
            ("brushes_dock", self.brushes_dock),
            ("swatches_dock", self.swatches_dock),
            ("pathfinder_dock", self.pathfinder_dock),
            ("gradient_dock", self.gradient_dock),
            ("style_dock", self.style_dock),
            ("time_dock", self.time_dock),
            ("console_dock", self.console_dock),
            ("video_dock", self.video_dock),
        ]:
            dock.setObjectName(name)
            dock.setFeatures(
                QDockWidget.DockWidgetFeature.DockWidgetMovable
                | QDockWidget.DockWidgetFeature.DockWidgetFloatable
                | QDockWidget.DockWidgetFeature.DockWidgetClosable
            )
            dock.topLevelChanged.connect(lambda floating, d=dock: self._on_dock_floating_changed(d, floating))

        self.resizeDocks([self.tool_dock, self.layer_dock], [72, 300], Qt.Orientation.Horizontal)
        self.resizeDocks([self.time_dock], [190], Qt.Orientation.Vertical)

    def _setup_menus(self) -> None:
        menubar = self.menuBar()

        self._file_menu = menubar.addMenu("&File")
        file_menu = self._file_menu
        self._add_action(file_menu, "New Blank Project (New Tab)", self._new_blank, "Ctrl+N")
        self._add_action(file_menu, "Load Demo Cartoon Rig", self._load_demo)
        self._add_action(file_menu, "Load Controlled Bones Demo (Moho Part 29)", self._load_controlled_bones_demo)
        self._add_action(file_menu, "Load Khmer Modular HD Character (តួអង្គខ្មែរ HD)", self._load_khmer_modular)
        self._add_action(file_menu, "Load ប្រមិក (Pramik Character)", self._load_pramik)
        self._add_action(file_menu, "Load Standard Template Rig (តួអង្គគំរូស្តង់ដារ)", self._load_template_rig)
        self._add_action(file_menu, "Load Khmer Comedy Story (រឿងកំប្លែង)", self._load_khmer_comedy)
        ghost_menu = file_menu.addMenu("Load «ខ្មោចខ្លាចមនុស្ស» (Scenes 01-09)")
        for i in range(9):
            self._add_action(ghost_menu, f"Scene 0{i + 1}", lambda _c=False, idx=i: self.stage_container.open_document_in_tab(create_scene_document(idx)))
        file_menu.addSeparator()
        self._projects_menu = file_menu.addMenu("Projects Folder (projects/)")
        self._projects_menu.aboutToShow.connect(self._populate_projects_menu)
        self._add_action(file_menu, "Open Project (.anim)...", self._open_project, "Ctrl+O")
        self._add_action(file_menu, "Save Project (.anim)", self._save_project, "Ctrl+S")
        self._add_action(file_menu, "Save Project As (.anim)...", self._save_project_as, "Ctrl+Shift+S")
        self._add_action(file_menu, "Save Incremental (+1 Version)", self._save_incremental, "Ctrl+Alt+S")
        self._add_action(file_menu, "Quick Save to Project Folder (projects/<Title>)", self._quick_save_project_folder)
        file_menu.addSeparator()
        self._add_action(file_menu, "Import PNG/Image Layer...", self._import_image)
        self._add_action(file_menu, "Import 3D Object (.obj)...", self._import_obj)
        self._add_action(file_menu, "Import Vector (SVG / EPS / AI)...", self._import_svg)
        self._add_action(file_menu, "Import WAV / MP3 Audio...", self._import_audio)
        self._add_action(file_menu, "Import Media / Video (MP4 / PNG / MP3 / SVG)...", self._import_any_media)
        self._add_action(file_menu, "Import Subtitles (.srt)...", self._import_srt)
        self._add_action(file_menu, "Add TTS Voice (Khmer / English)...", self._open_tts, "Ctrl+T")
        self._add_action(file_menu, "Record Voice (Microphone)...", self._open_audio_recorder)
        self._add_action(file_menu, "Auto Lip-Sync (Audio -> Switch)", self._auto_lipsync)
        file_menu.addSeparator()
        self._add_action(file_menu, "Export Video / PNG...", self._open_export, "Ctrl+E")
        self._add_action(file_menu, "Print / Print Preview (PDF / PNG)...", self._open_print_preview, "Ctrl+P")
        self._add_action(file_menu, "Preview Animation (Media Player)...", self._preview_animation, "Ctrl+Shift+R")
        self._add_action(file_menu, "Export Current Frame SVG...", self._export_current_frame_svg)
        self._add_action(file_menu, "Export SVG Sequence (Web Vector)...", self._export_svg_sequence)
        self._add_action(file_menu, "Batch Export (.anim -> Videos)...", self._batch_export_projects)
        file_menu.addSeparator()
        self._add_action(file_menu, "Project Settings (Resolution / FPS)...", self._open_project_settings)

        self._edit_menu = menubar.addMenu("&Edit")
        edit_menu = self._edit_menu
        undo_act = self.state.undo_stack.createUndoAction(self, "Undo")
        undo_act.setShortcut(QKeySequence("Ctrl+Z"))
        undo_act.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        redo_act = self.state.undo_stack.createRedoAction(self, "Redo")
        redo_act.setShortcuts([QKeySequence("Ctrl+Y"), QKeySequence("Ctrl+Shift+Z")])
        redo_act.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        edit_menu.addAction(undo_act)
        edit_menu.addAction(redo_act)
        edit_menu.addSeparator()
        self._add_action(edit_menu, "Copy", self.state.copy_selected, "Ctrl+C")
        self._add_action(edit_menu, "Paste", self.state.paste_selected, "Ctrl+V")
        self._add_action(edit_menu, "Step and Repeat (Clone + Transform)", self.state.step_and_repeat, "Ctrl+Shift+Alt+T")
        self._add_action(edit_menu, "Flip Layer Horizontally", lambda: self.state.flip_selected_layer(True))
        self._add_action(edit_menu, "Flip Layer Vertically", lambda: self.state.flip_selected_layer(False))
        edit_menu.addSeparator()
        self._add_action(edit_menu, "Copy Keyframe(s)", self.state.copy_keyframes_at_frame, "Ctrl+Shift+C")
        self._add_action(edit_menu, "Paste Keyframe(s)", self.state.paste_keyframes, "Ctrl+Shift+V")
        self._add_action(edit_menu, "Delete Keyframe(s) at Frame", self.state.delete_keyframes_at_frame)
        edit_menu.addSeparator()
        self._add_action(edit_menu, "Raise Shape Order", lambda: self.state.reorder_selected_shape(1))
        self._add_action(edit_menu, "Lower Shape Order", lambda: self.state.reorder_selected_shape(-1))
        self._add_action(edit_menu, "Weld Crossings (កាត់ភ្ជាប់បន្ទាត់ខ្វែង)", self.state.weld_crossings_on_selected_layer)
        self._add_action(edit_menu, "Join / Unite Shapes (ផ្សារភ្ជាប់រូបរាង)", lambda: self.state.boolean_merge_selected_layer("unite"))
        self._add_action(edit_menu, "Subtract Front Shape (កាត់រូបរាង)", lambda: self.state.boolean_merge_selected_layer("subtract"))
        self._add_action(edit_menu, "Intersect Shapes (យកចំណុចប្រសព្វ)", lambda: self.state.boolean_merge_selected_layer("intersect"))
        self._add_action(edit_menu, "Split Curve (បន្ថែមចំណុចស្មើៗគ្នា)", self.state.split_curve_on_selected_layer)
        self._add_action(edit_menu, "Copy Style", self.state.copy_selected_style)
        self._add_action(edit_menu, "Paste Style", self.state.paste_style_to_selected)
        self._add_action(edit_menu, "Insert Text / Speech Bubble...", self._open_insert_text, "Ctrl+Shift+T")
        edit_menu.addSeparator()
        self._add_action(edit_menu, "Copy Layer (Duplicate)", self.layer_panel._duplicate_selected, "Ctrl+J")
        self._add_action(edit_menu, "Select All", lambda: self.viewport.select_all_points() or self.state.set_tool(ToolType.SELECT), "Ctrl+A")
        self._add_action(edit_menu, "Select None", lambda: (self.viewport.clear_point_selection(), setattr(self.state, "selected_bone_id", None), setattr(self.state, "selected_path_idx", None), self.state.selection_changed.emit()))
        edit_menu.addSeparator()
        self._add_action(edit_menu, "Edit Keyboard Shortcuts...", self._open_shortcut_editor)
        self._add_action(edit_menu, "Preferences...", self._open_app_settings)
        edit_menu.addSeparator()
        self._add_action(edit_menu, "Clear / Delete Selected", self.state.delete_selected_object, "Delete")

        self._draw_menu = menubar.addMenu("&Draw")
        draw_menu = self._draw_menu
        self._add_action(draw_menu, "Insert Text...", self._open_insert_text)
        self._snap_grid_act = QAction("Snap To Grid", self, checkable=True)
        self._snap_grid_act.setChecked(getattr(self.viewport, "_snap_to_grid", False))
        self._snap_grid_act.toggled.connect(lambda c: (setattr(self.viewport, "_snap_to_grid", c), self.viewport.update(), self._save_view_settings()))
        draw_menu.addAction(self._snap_grid_act)
        grid_menu = draw_menu.addMenu("Grid Size")
        self._grid_size_acts: dict[int, QAction] = {}
        from PySide6.QtGui import QActionGroup
        gs_grp = QActionGroup(self)
        gs_grp.setExclusive(True)
        for g_px in (10, 20, 25, 40, 50, 100):
            ga = QAction(f"{g_px} px", self, checkable=True)
            ga.setChecked(int(round(getattr(self.viewport, "_grid_size", 20.0))) == g_px)
            ga.triggered.connect(lambda _c=False, sz=g_px: self._set_grid_size(sz))
            gs_grp.addAction(ga)
            grid_menu.addAction(ga)
            self._grid_size_acts[g_px] = ga
        draw_menu.addSeparator()
        self._add_action(draw_menu, "Peak", lambda: self._apply_draw_curvature(0.0), "Ctrl+Shift+P")
        self._add_action(draw_menu, "Smooth", lambda: self._apply_draw_curvature(1.0), "Ctrl+M")
        draw_menu.addSeparator()
        self._add_action(draw_menu, "Raise Shape", lambda: self.state.reorder_selected_shape(1), "Ctrl+Up")
        self._add_action(draw_menu, "Lower Shape", lambda: self.state.reorder_selected_shape(-1), "Ctrl+Down")
        rep_menu = draw_menu.addMenu("Repeat (Radial / Grid / Mirror)")
        self._add_action(rep_menu, "Radial (វិលជុំវិញជារង្វង់)", lambda: self.state.set_repeat_mode("radial"))
        self._add_action(rep_menu, "Grid (តម្រៀបជាក្រឡាការ៉ូ)", lambda: self.state.set_repeat_mode("grid"))
        self._add_action(rep_menu, "Mirror (ឆ្លុះឆ្វេង-ស្ដាំ)", lambda: self.state.set_repeat_mode("mirror"))
        self._add_action(rep_menu, "Off (បិទ Repeat)", lambda: self.state.set_repeat_mode("none"))
        self._add_action(draw_menu, "📦 Convert to Smart Object (Linked)", self.state.convert_to_smart_object)
        self._add_action(draw_menu, "✏️ Edit Smart Object Source", self.state.edit_smart_object_source)
        self._add_action(draw_menu, "✨ Convert Image to Vector (Unlimited-SVG)...", self._open_unlimited_svg_dialog, "Ctrl+Shift+U")
        self._add_action(draw_menu, "Offset Path (Sticker Outline)...", self._open_offset_path)
        self._add_action(draw_menu, "Vanishing Point (3D Perspective)", lambda: self.state.set_tool(ToolType.ROTATE_LAYER_XY), "Alt+Ctrl+V")
        draw_menu.addSeparator()
        self._add_action(draw_menu, "Create Mesh Layer", self.state.create_warp_mesh_layer)
        self._add_action(draw_menu, "Triangulate 2D Mesh", self.state.triangulate_2d_mesh)
        self._add_action(draw_menu, "Create Curver Layer", self.layer_panel._create_curver_for_layer)
        self._add_action(draw_menu, "Split Curve", self.state.split_curve_on_selected_layer)
        self._add_action(draw_menu, "Weld Crossings", self.state.weld_crossings_on_selected_layer)
        self._add_action(draw_menu, "Unite Shapes", lambda: self.state.boolean_merge_selected_layer("unite"))
        self._add_action(draw_menu, "Subtract Front Shape", lambda: self.state.boolean_merge_selected_layer("subtract"))
        self._add_action(draw_menu, "Intersect Shapes", lambda: self.state.boolean_merge_selected_layer("intersect"))

        self._view_menu = menubar.addMenu("&View")
        view_menu = self._view_menu
        self._add_action(view_menu, "Zoom In", self.viewport.zoom_in, "Ctrl+=")
        self._add_action(view_menu, "Zoom Out", self.viewport.zoom_out, "Ctrl+-")
        self._add_action(view_menu, "Reset Camera View", self.viewport.reset_view, "Ctrl+0")
        view_menu.addSeparator()
        self._bones_act = QAction("Show Bones", self, checkable=True)
        self._bones_act.setChecked(self.state.show_bones)
        self._bones_act.toggled.connect(lambda c: (self._toggle_bones(c), self._save_view_settings()))
        view_menu.addAction(self._bones_act)
        self._onion_act = QAction("Onion Skinning", self, checkable=True)
        self._onion_act.setChecked(self.state.onion_skin)
        self._onion_act.toggled.connect(lambda c: (self._toggle_onion(c), self._save_view_settings()))
        view_menu.addAction(self._onion_act)
        self.state.scene_dirty.connect(self._sync_view_actions)
        pat_act = QAction("Pattern Preview (ផ្ទាំងក្បាច់ពេញអេក្រង់)", self, checkable=True)
        pat_act.setChecked(bool(getattr(self.state, "pattern_preview", False)))
        pat_act.toggled.connect(lambda c: (setattr(self.state, "pattern_preview", bool(c)), self.state.scene_dirty.emit()))
        view_menu.addAction(pat_act)
        self._cam_act = QAction("Show Camera Frame (ប្លង់កាម៉េរ៉ា)", self, checkable=True)
        self._cam_act.setChecked(True)
        self._cam_act.toggled.connect(lambda c: (self._toggle_camera_guides(c), self._save_view_settings()))
        view_menu.addAction(self._cam_act)
        self._rulers_act = QAction("Show Rulers (បន្ទាត់ខ្នាត)", self, checkable=True)
        self._rulers_act.setChecked(True)
        self._rulers_act.toggled.connect(lambda c: (setattr(self.viewport, "_show_rulers", c), self.viewport.update(), self._save_view_settings()))
        view_menu.addAction(self._rulers_act)
        self._guides_act = QAction("Show Guides (បន្ទាត់ Guide)", self, checkable=True)
        self._guides_act.setChecked(True)
        self._guides_act.toggled.connect(lambda c: (setattr(self.viewport, "_show_guides", c), self.viewport.update(), self._save_view_settings()))
        view_menu.addAction(self._guides_act)
        self._safe_margins_act = QAction("Action/Title Safe Margins (90%/80%)", self, checkable=True)
        self._safe_margins_act.setChecked(False)
        self._safe_margins_act.toggled.connect(lambda c: (setattr(self.viewport, "_show_safe_margins", c), self.viewport.update(), self._save_view_settings()))
        view_menu.addAction(self._safe_margins_act)
        self._rule_of_thirds_act = QAction("Rule of Thirds (3×3 Grid)", self, checkable=True)
        self._rule_of_thirds_act.setChecked(False)
        self._rule_of_thirds_act.toggled.connect(lambda c: (setattr(self.viewport, "_show_rule_of_thirds", c), self.viewport.update(), self._save_view_settings()))
        view_menu.addAction(self._rule_of_thirds_act)
        self._center_crosshair_act = QAction("Center Crosshair (+)", self, checkable=True)
        self._center_crosshair_act.setChecked(False)
        self._center_crosshair_act.toggled.connect(lambda c: (setattr(self.viewport, "_show_center_crosshair", c), self.viewport.update(), self._save_view_settings()))
        view_menu.addAction(self._center_crosshair_act)
        self._add_action(view_menu, "Clear Guidelines", lambda: (self.viewport.clear_guidelines(), self._save_view_settings()))
        view_menu.addSeparator()
        self._add_action(view_menu, "Select Tracing Image (គំរូគូរតាម)...", self._select_tracing_image)
        self._add_action(view_menu, "Clear Tracing Image", lambda: self.viewport.set_tracing_image(None))
        view_menu.addSeparator()
        self._theme_act = QAction("Light Mode (ផ្ទាំងពណ៌ភ្លឺ)", self, checkable=True)
        from src.ui.theme import get_saved_theme
        self._theme_act.setChecked(get_saved_theme() == "light")
        self._theme_act.toggled.connect(self._toggle_theme)
        view_menu.addAction(self._theme_act)
        self._add_action(view_menu, "Preview Frame (Full Effects)", self._preview_current_frame, "Ctrl+R")

        self._anim_menu = menubar.addMenu("&Animation")
        anim_menu = self._anim_menu
        self._add_action(anim_menu, "Play / Pause", self.timeline_panel._playback.toggle, "Space")
        self._add_action(anim_menu, "Previous Frame (← / <)", lambda: self._step_frame(-1))
        self._add_action(anim_menu, "Next Frame (→ / >)", lambda: self._step_frame(1))
        self._add_action(anim_menu, "Insert Keyframe", self.state.keyframe_current_layer, "K")
        self._add_action(anim_menu, "Freeze Pose / Points (ចាក់សោ Frame)", self.state.freeze_pose, "Ctrl+F")
        self._add_action(anim_menu, "Delete Keyframe", self.state.delete_keyframes_at_current_frame, "Shift+K")
        anim_menu.addSeparator()
        self._add_action(anim_menu, "Clear Animation from Layer", self.state.clear_animation_from_layer)
        self._add_action(anim_menu, "Clear Animation from Document", self.state.clear_animation_from_document)
        anim_menu.addSeparator()
        self._add_action(anim_menu, "Auto-Bind Points to Bones", self.state.auto_bind_selected_layer)
        self._add_action(anim_menu, "Add TTS Voice...", self._open_tts)
        self._add_action(anim_menu, "Record Voice (Microphone)...", self._open_audio_recorder)
        self._add_action(anim_menu, "Auto Lip-Sync", self._auto_lipsync)
        self._add_action(anim_menu, "Import Papagayo (.dat) Lip-Sync...", self._import_papagayo_lipsync)
        self._add_action(anim_menu, "Switch Selection Window (Lip-Sync / Poses)...", self._open_switch_window, "Ctrl+L")

        self._bone_menu = menubar.addMenu("&Bone")
        bone_menu = self._bone_menu
        self._add_action(
            bone_menu,
            "Use Selected Bones for Flexi-Binding (ដៃ/ជើង/ដងខ្លួន)",
            self.state.use_selected_bones_for_flexi_binding,
            "Ctrl+Shift+F",
        )
        self._add_action(
            bone_menu,
            "Bind Layer 100% to Selected Bone (ក្បាល/ភ្នែក/វត្ថុ)",
            self.state.bind_selected_layer_to_bone,
        )
        self._add_action(
            bone_menu,
            "Bind Points to Selected Bone (ចំណុច Vector ជាក់លាក់)",
            self.state.bind_selected_points_to_bone,
        )
        bone_menu.addSeparator()
        self._add_action(bone_menu, "Release Layer", self._release_selected_layer)
        self._add_action(bone_menu, "Flexi-Bind (All Bones)", self.state.auto_bind_selected_layer)
        self._add_action(bone_menu, "Reset All Bone Rigging", self.state.reset_all_rigging)
        bone_menu.addSeparator()
        self._add_action(bone_menu, "Show All Bones", lambda: (setattr(self.state, "show_bones", True), self.state.scene_dirty.emit()))
        self._add_action(bone_menu, "Make Smart Bone Dial...", self.state.make_smart_bone_dial)
        bone_menu.addSeparator()
        self._add_action(bone_menu, "Freeze Pose", self.state.freeze_pose)
        self._add_action(bone_menu, "Reset Bone", self.state.reset_selected_bone)
        self._add_action(bone_menu, "Triangulate 2D Mesh (សំណាញ់ត្រីកោណ)", self.state.triangulate_2d_mesh)
        self._add_action(bone_menu, "Create Smooth Joint for Bone Pair", self.state.create_smooth_joint)
        self._add_action(bone_menu, "Make Smart Bone Dial (ប៊ូតុងបញ្ជា Smart Bone)", self.state.make_smart_bone_dial)
        self._add_action(bone_menu, "Reset Bone (ត្រឡប់ឆ្អឹងដើម)", self.state.reset_selected_bone)
        self._add_action(bone_menu, "Reset All Rigging (ត្រឡប់តួអង្គទាំងមូល)", self.state.reset_all_rigging)
        self._add_action(bone_menu, "Release Layer & Points", self.state.release_layer_and_points)

        self._scripts_menu = menubar.addMenu("&Scripts")
        self._scripts_menu.aboutToShow.connect(self._populate_scripts_menu)
        self._populate_scripts_menu()

        self._win_menu = menubar.addMenu("&Window")
        win_menu = self._win_menu
        win_menu.addAction(self.tool_dock.toggleViewAction())
        win_menu.addAction(self.layer_dock.toggleViewAction())
        win_menu.addAction(self.prop_dock.toggleViewAction())
        win_menu.addAction(self.library_dock.toggleViewAction())
        win_menu.addAction(self.actions_dock.toggleViewAction())
        win_menu.addAction(self.srt_dock.toggleViewAction())
        win_menu.addAction(self.brushes_dock.toggleViewAction())
        win_menu.addAction(self.swatches_dock.toggleViewAction())
        win_menu.addAction(self.pathfinder_dock.toggleViewAction())
        win_menu.addAction(self.gradient_dock.toggleViewAction())
        win_menu.addAction(self.style_dock.toggleViewAction())
        win_menu.addAction(self.time_dock.toggleViewAction())
        win_menu.addAction(self.video_dock.toggleViewAction())
        win_menu.addAction(self.console_dock.toggleViewAction())
        win_menu.addSeparator()
        ws_menu = win_menu.addMenu("Workspace (ប្លង់ផ្ទៃការងារ)")
        self._add_action(ws_menu, "Save Workspace Layout", self._save_workspace)
        self._add_action(ws_menu, "Load Workspace Layout", self._load_workspace)
        pop_menu = win_menu.addMenu("Separate Panel Window (បំបែកផ្ទាំងជា Window)")
        for d in self._all_editor_docks():
            pop_menu.addAction(d.windowTitle(), lambda _=False, dock=d: self._toggle_dock_window(dock))
        self._add_action(win_menu, "Fullscreen Stage (F11)", self._toggle_stage_fullscreen, "F11")
        self._add_action(win_menu, "Reset Workspace Layout", self._reset_layout)
        win_menu.addSeparator()
        self._add_action(win_menu, "Character Wizard...", self._open_character_wizard)
        self._add_action(win_menu, "Audio Recording...", self._open_audio_recording)
        self._add_action(win_menu, "Blend Morphs...", self._open_blend_morphs)
        self._add_action(win_menu, "Layer Settings...", self._open_layer_settings)

        from PySide6.QtWidgets import QApplication
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

        self._help_menu = menubar.addMenu("&Help")
        help_menu = self._help_menu
        self._add_action(help_menu, "Shortcuts & Quick Guide", self._show_help)
        self._add_action(help_menu, "About", self._show_about)

    def _add_action(self, menu, text: str, slot, shortcut: str | None = None) -> QAction:
        act = QAction(text, self)
        if shortcut:
            act.setShortcut(QKeySequence(shortcut))
        act.triggered.connect(slot)
        menu.addAction(act)
        return act

    def eventFilter(self, obj, event) -> bool:
        if event.type() == _KEY_PRESS_EVENT:
            fw = self.focusWidget()
            if not isinstance(fw, _TEXT_INPUT_WIDGETS):
                k = event.key()
                txt = event.text()
                sc = event.nativeScanCode()
                if k == Qt.Key.Key_BracketLeft or txt in ("[", "{", "«", "ឥ") or sc == 26:
                    self._adjust_brush_size(-1)
                    return True
                if k == Qt.Key.Key_BracketRight or txt in ("]", "}", "»", "ឱ") or sc == 27:
                    self._adjust_brush_size(1)
                    return True
        return super().eventFilter(obj, event)

    def _adjust_brush_size(self, direction: float) -> None:
        from src.core.model.types import ToolType
        sign = -1.0 if direction < 0 else 1.0
        if self.state.active_tool == ToolType.MAGNET:
            cur = float(getattr(self.state, "magnet_radius", 60.0))
            step = 10.0 if cur >= 100.0 else (5.0 if cur >= 20.0 else 2.0)
            self.state.magnet_radius = max(5.0, min(400.0, round(cur + sign * step, 1)))
        else:
            cur = float(self.state.brush_size)
            step = 15.0 if cur >= 150.0 else (10.0 if cur >= 60.0 else (5.0 if cur >= 20.0 else (2.0 if cur >= 8.0 else 1.0)))
            self.state.brush_size = max(1.0, min(300.0, round(cur + sign * step, 1)))
        if getattr(self.viewport, "_hover_stage_pt", None) is None:
            self.viewport._hover_stage_pt = self.viewport._screen_to_stage(self.viewport.rect().center())
        self.state.tool_changed.emit(self.state.active_tool)
        self.viewport.update()

    def _open_unlimited_svg_dialog(self, image_layer=None) -> None:
        from src.ui.dialogs.unlimited_svg_dialog import UnlimitedSvgDialog

        UnlimitedSvgDialog(self.state, self, image_layer=image_layer if isinstance(image_layer, ImageLayer) else None).exec()

    def _open_character_wizard(self) -> None:
        from src.ui.dialogs.character_wizard_dialog import CharacterWizardDialog
        CharacterWizardDialog(self.state, self).exec()

    def _open_audio_recording(self) -> None:
        from src.ui.dialogs.audio_recording_dialog import AudioRecordingDialog
        AudioRecordingDialog(self.state, self).exec()

    def _open_blend_morphs(self) -> None:
        from src.ui.dialogs.blend_morphs_dialog import BlendMorphsDialog
        BlendMorphsDialog(self.state, self).exec()

    def _open_layer_settings(self) -> None:
        lyr = self.state.get_selected_layer()
        if lyr is None:
            return
        from src.ui.dialogs.layer_settings_dialog import LayerSettingsDialog
        LayerSettingsDialog(self.state, lyr, self).exec()

    def _apply_draw_curvature(self, smooth: float) -> None:
        from src.core.math.vector_ops import set_point_curvature
        from src.core.model.layers import VectorLayer
        lyr = self.state.get_selected_layer()
        if not isinstance(lyr, VectorLayer) or not lyr.paths:
            return
        self.state.begin_undo_transaction("Curvature")
        for vp in lyr.paths:
            for i in range(len(vp.points)):
                set_point_curvature(vp, i, smooth)
        self.state.commit_undo_transaction()
        self.state.scene_dirty.emit()

    def _release_selected_layer(self) -> None:
        lyr = self.state.get_selected_layer()
        if lyr is not None and lyr.bound_bone_id:
            own_tx = self.state.begin_undo_transaction("Release Layer from Bone")
            lyr.bound_bone_id = None
            if own_tx:
                self.state.commit_undo_transaction()
            self.state.scene_dirty.emit()

    def _new_blank(self) -> None:
        self._create_named_project_interactive(show_stage=False)

    def _prompt_project_name_near_tab(self, default_name: str) -> str | None:
        """Small popup anchored under the '+' tab button (not a modal dialog in the screen center)."""
        from src.ui.components.anchored_prompt import AnchoredTextPrompt

        btn = getattr(self.stage_container, "new_tab_btn", None)
        return AnchoredTextPrompt.ask(
            self,
            "New project name (Enter = create, Esc = cancel)",
            default_text=default_name,
            anchor_widget=btn,
            object_name="newTabNamePopup",
        )

    def _create_named_project_interactive(self, show_stage: bool = True) -> None:
        default_name = self.state.suggest_new_project_name(len(self.stage_container._open_docs) + 1)
        title = self._prompt_project_name_near_tab(default_name)
        if title is None:
            return
        self.stage_container.open_new_blank_tab(title.strip() or default_name)
        if not hasattr(self, "_doc_paths"):
            self._doc_paths = {}
        self.statusBar().showMessage(f"New project: {self.state.doc.name} (press Ctrl+S to save)", 5000)
        self._populate_projects_menu()
        if show_stage:
            self.show_stage_editor()

    def _load_demo(self) -> None:
        self.stage_container.open_document_in_tab(create_demo_rig_document())

    def _load_controlled_bones_demo(self) -> None:
        self.stage_container.open_document_in_tab(create_controlled_bones_demo_document())
        self.show_stage_editor()

    def _load_khmer_modular(self) -> None:
        char_dir = Path(__file__).resolve().parent.parent.parent / "assets" / "characters" / "Khmer_Moho_Modular_HD"
        if not char_dir.exists():
            char_dir = Path(r"D:\Khmer_Moho_Modular_HD")
        if not char_dir.exists():
            QMessageBox.warning(self, "Character Not Found", "Could not find Khmer_Moho_Modular_HD folder.")
            return
        self.stage_container.open_document_in_tab(create_khmer_modular_demo_document(char_dir))

    def _load_pramik(self) -> None:
        if not DEFAULT_PRAMIK_DIR.exists():
            QMessageBox.warning(self, "Character Not Found", "Could not find Pramik_EPS character folder.")
            return
        self.stage_container.open_document_in_tab(create_pramik_demo_document(DEFAULT_PRAMIK_DIR))

    def _load_template_rig(self) -> None:
        self.stage_container.open_document_in_tab(create_template_rig_document())

    def _load_khmer_comedy(self) -> None:
        doc = create_khmer_comedy_story()
        assets_dir = Path(__file__).resolve().parent.parent.parent / "assets"
        try:
            attach_khmer_comedy_tts(doc, assets_dir)
        except Exception as exc:
            QMessageBox.warning(self, "TTS Audio", f"Loaded story without TTS audio:\n{exc}")
        self.stage_container.open_document_in_tab(doc)

    def _open_tts(self) -> None:
        dlg = TTSDialog(self.state, self)
        dlg.exec()

    def _open_audio_recorder(self) -> None:
        from src.ui.dialogs.audio_record_dialog import AudioRecordingDialog
        pb = getattr(self.timeline, "_playback", None)
        def _sync(playing: bool) -> None:
            if pb is None:
                return
            if playing:
                pb.play()
            else:
                pb.pause()
        dlg = AudioRecordingDialog(self.state, self, on_sync_play=_sync)
        dlg.show()
        self._audio_record_dlg = dlg

    def _populate_projects_menu(self) -> None:
        self._projects_menu.clear()
        folders = list_project_folders()
        if not folders:
            empty_act = self._projects_menu.addAction("(No project folders in projects/)")
            empty_act.setEnabled(False)
            return

        for folder in folders:
            top_anims = sorted(folder.glob("*.anim"))
            if len(top_anims) == 1:
                anim_path = top_anims[0]
                self._add_action(
                    self._projects_menu,
                    f"📁 {folder.name}",
                    lambda _c=False, p=anim_path, fname=folder.name: self._open_project_from_folder(p, fname),
                )
            else:
                all_anims = sorted(folder.rglob("*.anim"))
                if not all_anims:
                    act = self._projects_menu.addAction(f"📁 {folder.name} (empty)")
                    act.setEnabled(False)
                else:
                    sub = self._projects_menu.addMenu(f"📁 {folder.name} ({len(all_anims)})")
                    for anim_path in all_anims:
                        rel = anim_path.relative_to(folder).as_posix()
                        self._add_action(
                            sub,
                            rel,
                            lambda _c=False, p=anim_path, fname=None: self._open_project_from_folder(p, fname),
                        )

    def _open_project_from_folder(self, path: Path, folder_title: str | None = None) -> None:
        doc = load_project(path)
        if folder_title:
            doc.name = folder_title
        if not hasattr(self, "_doc_paths"):
            self._doc_paths: dict[str, Path] = {}
        self._doc_paths[doc.id] = Path(path)
        self.state.doc_file_paths[doc.id] = Path(path)
        self.state.current_file_path = Path(path)
        ensure_project_workspace(doc.name, folder=Path(path).parent)
        self.stage_container.open_document_in_tab(doc)

    def open_file_path(self, path: str | Path) -> bool:
        """Open a .anim / .moho / .json project file directly in a stage tab."""
        p = Path(path)
        if not p.exists() or not p.is_file():
            return False
        if p.suffix.lower() in (".moho", ".mohoproj"):
            from src.core.serialization.moho_io import load_moho_project
            doc = load_moho_project(p)
        else:
            doc = load_project(p)
            if not hasattr(self, "_doc_paths"):
                self._doc_paths = {}
            self._doc_paths[doc.id] = p
            self.state.doc_file_paths[doc.id] = p
            self.state.current_file_path = p
            ensure_project_workspace(doc.name, folder=p.parent)
        self.stage_container.open_document_in_tab(doc)
        self.show_stage_editor()
        return True

    def _open_project(self) -> None:
        start_dir = str(get_projects_root())
        path, _ = QFileDialog.getOpenFileName(
            self, "Open Animation", start_dir, "Animation (*.anim *.moho *.mohoproj *.json)"
        )
        if path:
            self.open_file_path(path)

    def _render_preview_bytes(self) -> bytes:
        from PySide6.QtCore import QBuffer, QIODevice
        from src.engine.renderer import render_to_qimage
        img = render_to_qimage(self.state.doc, 0.0, show_bones=False, out_width=320, out_height=180)
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        img.save(buf, "JPG", 88)
        return bytes(buf.data())

    def _finish_save_to_path(self, path: Path) -> None:
        if not hasattr(self, "_doc_paths"):
            self._doc_paths = {}
        self.state.doc.name = path.stem
        ensure_project_workspace(self.state.doc.name, folder=path.parent)
        save_project(self.state.doc, path, preview_bytes=self._render_preview_bytes())
        self._doc_paths[self.state.doc.id] = path
        self.state.doc_file_paths[self.state.doc.id] = path
        self.state.current_file_path = path
        self.state.document_changed.emit()
        self._populate_projects_menu()
        self.statusBar().showMessage(f"Saved: {path}", 4000)

    def _save_project(self) -> None:
        if not hasattr(self, "_doc_paths"):
            self._doc_paths = {}
        existing = self._doc_paths.get(self.state.doc.id)
        if existing is not None:
            existing.parent.mkdir(parents=True, exist_ok=True)
            self._finish_save_to_path(existing)
            return
        self._save_project_as()

    def _save_project_as(self) -> None:
        if not hasattr(self, "_doc_paths"):
            self._doc_paths = {}
        existing = self._doc_paths.get(self.state.doc.id)
        default_file = existing if existing is not None else get_default_project_file(self.state.doc.name)
        default_file.parent.mkdir(parents=True, exist_ok=True)
        path, _ = QFileDialog.getSaveFileName(self, "Save Animation", str(default_file), "Animation (*.anim)")
        if path:
            self._finish_save_to_path(Path(path))

    def _quick_save_project_folder(self) -> None:
        saved = save_project_to_title_folder(self.state.doc)
        if not hasattr(self, "_doc_paths"):
            self._doc_paths = {}
        self._doc_paths[self.state.doc.id] = saved
        self.state.doc_file_paths[self.state.doc.id] = saved
        self.state.current_file_path = saved
        self._populate_projects_menu()
        self.statusBar().showMessage(f"Saved to {saved}", 4000)

    def _import_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import Image", "", "Images (*.png *.jpg *.jpeg *.webp)")
        if not path:
            return
        img = QImage(path)
        layer = ImageLayer(
            name=Path(path).stem,
            image_path=path,
            width=float(img.width()),
            height=float(img.height()),
        )
        own_tx = self.state.begin_undo_transaction("Import Image")
        self.state._insert_layer_at_active(layer, allow_into_container=False)
        if own_tx:
            self.state.commit_undo_transaction()
        self.state.select_layer(layer.id)
        self.state.document_changed.emit()
        self.state.scene_dirty.emit()

    def _import_psd(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import Photoshop PSD", "", "Photoshop (*.psd)")
        if not path:
            return
        from src.engine.psd_importer import parse_psd_to_group
        try:
            grp = parse_psd_to_group(path)
        except Exception as exc:
            QMessageBox.warning(self, "PSD Import Error", f"Could not import PSD:\n{exc}")
            return
        own_tx = self.state.begin_undo_transaction("Import PSD")
        self.state.doc.layers.append(grp)
        if own_tx:
            self.state.commit_undo_transaction()
        self.state.select_layer(grp.id)
        self.state.document_changed.emit()
        self.state.scene_dirty.emit()
        self.statusBar().showMessage(f"Imported PSD (Live Link active): {Path(path).name}", 4000)

    def _poll_psd_live_links(self) -> None:
        from src.engine.psd_importer import parse_psd_to_group
        from src.engine.renderer import invalidate_image_cache

        def _sync_layer(lyr) -> bool:
            changed = False
            src_path = getattr(lyr, "_psd_source_path", None)
            if src_path:
                p = Path(src_path)
                if p.exists():
                    mtime = p.stat().st_mtime
                    if mtime > getattr(lyr, "_psd_mtime", 0.0):
                        fresh = parse_psd_to_group(p)
                        old_by_name = {c.name: c for c in lyr.children}
                        for nc in fresh.children:
                            if nc.name in old_by_name:
                                oc = old_by_name[nc.name]
                                nc.bound_bone_id = oc.bound_bone_id
                                nc.tracks = oc.tracks
                        lyr.children = fresh.children
                        setattr(lyr, "_psd_mtime", mtime)
                        invalidate_image_cache(p.stem)
                        changed = True
            for c in getattr(lyr, "children", []):
                if _sync_layer(c):
                    changed = True
            return changed

        if any(_sync_layer(l) for l in self.state.doc.layers):
            self.state.document_changed.emit()
            self.state.scene_dirty.emit()
            self.statusBar().showMessage("🔄 PSD Live-Synced from disk!", 3000)

    def _import_svg(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Import Vector (SVG / EPS / Adobe Illustrator)", "", "Vector Files (*.svg *.eps *.ai);;Adobe Illustrator (*.ai);;SVG (*.svg);;EPS (*.eps)"
        )
        if not path:
            return
        low = path.lower()
        if low.endswith(".ai"):
            grp = import_ai_as_group(path)
            if grp.children:
                own_tx = self.state.begin_undo_transaction("Import Vector")
                self.state._insert_layer_at_active(grp, allow_into_container=False)
                if own_tx:
                    self.state.commit_undo_transaction()
                self.state.select_layer(grp.id)
                self.state.document_changed.emit()
                self.state.scene_dirty.emit()
            return
        if low.endswith(".eps"):
            paths = import_eps_paths(path)
        else:
            paths = import_svg_paths(path)
        if paths:
            vl = VectorLayer(name=Path(path).stem, paths=paths)
            own_tx = self.state.begin_undo_transaction("Import Vector")
            self.state._insert_layer_at_active(vl, allow_into_container=False)
            if own_tx:
                self.state.commit_undo_transaction()
            self.state.select_layer(vl.id)
            self.state.document_changed.emit()
            self.state.scene_dirty.emit()

    def _import_obj(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import 3D Object (.obj / .glb / .gltf)",
            "",
            "3D Models (*.obj *.glb *.gltf);;Wavefront OBJ (*.obj);;glTF Binary (*.glb *.gltf)",
        )
        if not path:
            return
        from src.core.rigging.obj_loader import load_mesh3d_file
        try:
            mesh_layer = load_mesh3d_file(path)
        except Exception as exc:
            QMessageBox.warning(self, "3D Import Error", f"Could not import 3D model:\n{exc}")
            return
        own_tx = self.state.begin_undo_transaction("Import 3D Model")
        self.state.doc.layers.append(mesh_layer)
        if own_tx:
            self.state.commit_undo_transaction()
        self.state.select_layer(mesh_layer.id)
        self.state.document_changed.emit()
        self.state.scene_dirty.emit()

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dropEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            msgs = [self.state.import_media_file(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()]
            if msgs:
                if self._central_stack.currentWidget() is self.home_dashboard:
                    self.show_stage_editor()
                self.statusBar().showMessage(" | ".join(msgs), 4000)
            event.acceptProposedAction()
        else:
            super().dropEvent(event)

    def _import_any_media(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Import Media (Image / Audio / Video / Vector / Moho)",
            "",
            "All Media (*.png *.jpg *.jpeg *.webp *.gif *.svg *.eps *.ai *.moho *.mohoproj *.obj *.wav *.mp3 *.ogg *.m4a *.mp4 *.mov *.avi *.mkv *.webm *.m4v *.srt *.anim *.animproj);;All Files (*.*)",
        )
        for p in paths:
            msg = self.state.import_media_file(p)
            self.statusBar().showMessage(msg, 4000)

    def _import_audio(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Import Audio", "", "Audio (*.wav *.mp3 *.ogg *.m4a *.aac *.flac)"
        )
        if not path:
            return
        msg = self.state.import_media_file(path)
        self.statusBar().showMessage(msg, 4000)

    def _import_srt(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import Subtitles", "", "Subtitles (*.srt)")
        if not path:
            return
        before = self.state.snapshot_subtitles()
        self.state.doc.subtitles = load_srt_subtitles(path, self.state.doc.fps)
        self.state.push_subtitles_undo(before, "Import Subtitles")
        self.state.show_subtitles = True
        self.srt_panel.refresh()
        self.state.scene_dirty.emit()

    def _auto_lipsync(self) -> None:
        if not self.state.doc.audio_tracks:
            QMessageBox.warning(self, "Auto Lip-Sync", "Import a WAV audio track first.")
            return
        layer = self.state.get_selected_layer()
        if not isinstance(layer, SwitchLayer):
            QMessageBox.warning(self, "Auto Lip-Sync", "Select a SwitchLayer (e.g. Mouth Switch) first.")
            return
        own_tx = self.state.begin_undo_transaction("Auto Lip-Sync")
        count = generate_auto_lipsync(self.state.doc.audio_tracks[0].waveform_peaks, layer)
        if own_tx:
            self.state.commit_undo_transaction()
        self.state.scene_dirty.emit()
        QMessageBox.information(self, "Auto Lip-Sync", f"Generated {count} mouth keyframes.")

    def _import_papagayo_lipsync(self) -> None:
        from src.engine.audio import import_papagayo_dat
        layer = self.state.get_selected_layer()
        if not isinstance(layer, SwitchLayer):
            QMessageBox.warning(self, "Papagayo Lip-Sync", "Select a SwitchLayer (e.g. Mouth Switch) first.")
            return
        path, _ = QFileDialog.getOpenFileName(self, "Import Papagayo (.dat)", "", "Papagayo Switch (*.dat)")
        if not path:
            return
        own_tx = self.state.begin_undo_transaction("Import Papagayo Lip-Sync")
        count = import_papagayo_dat(path, layer)
        if own_tx:
            self.state.commit_undo_transaction()
        self.state.scene_dirty.emit()
        QMessageBox.information(self, "Papagayo Lip-Sync", f"Imported {count} phoneme keyframes.")

    def _populate_scripts_menu(self) -> None:
        from src.ui.dialogs.script_editor_dialog import ensure_default_scripts, get_scripts_root
        ensure_default_scripts()
        self._scripts_menu.clear()
        self._add_action(self._scripts_menu, "Script Editor & Custom Tools...", self._open_script_editor, "F9")
        self._scripts_menu.addSeparator()
        for p in sorted(get_scripts_root().glob("*.py"), key=lambda x: x.name.lower()):
            self._scripts_menu.addAction(f"▶ {p.stem}", lambda _c=False, sp=p: self._run_saved_script(sp))

    def _open_script_editor(self) -> None:
        from src.ui.dialogs.script_editor_dialog import ScriptEditorDialog
        ScriptEditorDialog(self.state, self).exec()

    def _run_saved_script(self, script_path: Path) -> None:
        from src.ui.dialogs.script_editor_dialog import run_studio_script
        try:
            out = run_studio_script(script_path.read_text(encoding="utf-8"), self.state)
            self.statusBar().showMessage(f"Script '{script_path.name}': {out}", 5000)
        except Exception as exc:
            QMessageBox.warning(self, "Script Error", f"{script_path.name}:\n{exc}")

    def _batch_export_projects(self) -> None:
        from src.engine.exporter import export_video_ffmpeg
        files, _ = QFileDialog.getOpenFileNames(self, "Select .anim Projects for Batch Export", "", "Animation Projects (*.anim)")
        if not files:
            return
        out_dir = QFileDialog.getExistingDirectory(self, "Select Output Folder for Batch Videos")
        if not out_dir:
            return
        done = 0
        for fp in files:
            p = Path(fp)
            doc = load_project(p)
            out_mp4 = str(Path(out_dir) / f"{p.stem}.mp4")
            export_video_ffmpeg(doc, out_mp4, "mp4", 0, max(0, doc.total_frames - 1), None, None, doc.width, doc.height, doc.fps, "medium", bool(doc.subtitles))
            done += 1
        QMessageBox.information(self, "Batch Export Complete", f"Exported {done} video(s) to:\n{out_dir}")

    def _run_autosave(self) -> None:
        try:
            import tempfile
            from src.core.serialization.project_io import sanitize_project_folder_name

            saved_path = getattr(self, "_doc_paths", {}).get(self.state.doc.id) or self.state.current_file_path
            if saved_path is not None:
                autosave_dir = get_projects_root() / ".autosave"
                stem = Path(saved_path).stem
            else:
                autosave_dir = Path(tempfile.gettempdir()) / "2danimation_autosave"
                stem = sanitize_project_folder_name(self.state.doc.name)
            autosave_dir.mkdir(parents=True, exist_ok=True)
            target = autosave_dir / f"{stem}_autosave.anim"
            save_project(self.state.doc, target)
        except Exception:
            pass

    def _save_incremental(self) -> None:
        base = get_default_project_file(self.state.doc.name)
        folder = base.parent
        folder.mkdir(parents=True, exist_ok=True)
        ver = 1
        while (folder / f"{base.stem}_v{ver:03d}.anim").exists():
            ver += 1
        target = folder / f"{base.stem}_v{ver:03d}.anim"
        save_project(self.state.doc, target)
        self.statusBar().showMessage(f"Saved incremental version: {target.name}", 5000)

    def _save_workspace(self) -> None:
        ws_path = get_projects_root() / "workspace_layout.bin"
        ws_path.write_bytes(bytes(self.saveState()))
        self.statusBar().showMessage("Saved custom Workspace layout!", 4000)

    def _apply_dock_corners(self) -> None:
        self.setCorner(Qt.Corner.TopLeftCorner, Qt.DockWidgetArea.LeftDockWidgetArea)
        self.setCorner(Qt.Corner.BottomLeftCorner, Qt.DockWidgetArea.BottomDockWidgetArea)
        self.setCorner(Qt.Corner.TopRightCorner, Qt.DockWidgetArea.RightDockWidgetArea)
        self.setCorner(Qt.Corner.BottomRightCorner, Qt.DockWidgetArea.RightDockWidgetArea)

    def _load_workspace(self) -> None:
        ws_path = get_projects_root() / "workspace_layout.bin"
        if ws_path.exists():
            self.restoreState(ws_path.read_bytes())
            self._apply_dock_corners()
            self.statusBar().showMessage("Loaded custom Workspace layout!", 4000)

    def _open_switch_window(self) -> None:
        from src.ui.dialogs.switch_selection_dialog import SwitchSelectionDialog
        if not hasattr(self, "_switch_dlg") or self._switch_dlg is None:
            self._switch_dlg = SwitchSelectionDialog(self.state, self)
        self._switch_dlg.refresh_switches()
        self._switch_dlg.show()
        self._switch_dlg.raise_()

    def _open_shortcut_editor(self) -> None:
        from src.ui.dialogs.shortcut_editor_dialog import ShortcutEditorDialog
        ShortcutEditorDialog(self, self).exec()

    def _open_offset_path(self) -> None:
        from PySide6.QtWidgets import QInputDialog
        px, ok = QInputDialog.getDouble(self, "Offset Path (Sticker Outline)", "Offset (px, + expand / - shrink):", 14.0, -200.0, 200.0, 1)
        if ok:
            self.state.offset_selected_path(px, sticker_outline=(px > 0))

    def _open_print_preview(self) -> None:
        from src.ui.dialogs.print_dialog import PrintPreviewDialog
        dlg = PrintPreviewDialog(self.state.doc, self.state.current_frame, self.state.show_subtitles, self)
        dlg.exec()

    def _open_export(self) -> None:
        if not hasattr(self, "_active_export_dialogs"):
            self._active_export_dialogs: list[ExportDialog] = []
        dlg = ExportDialog(self.state.doc, self, all_scenes=self.stage_container._open_docs)
        dlg.setModal(False)
        dlg.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        dlg.destroyed.connect(lambda _o=None, d=dlg: self._active_export_dialogs.remove(d) if d in self._active_export_dialogs else None)
        self._active_export_dialogs.append(dlg)
        dlg.show()
        dlg.raise_()

    def _open_project_settings(self) -> None:
        from PySide6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QSpinBox
        dlg = QDialog(self)
        dlg.setWindowTitle("Project Settings — Resolution & FPS")
        form = QFormLayout(dlg)
        preset = QComboBox()
        presets = [
            ("Custom", None, None),
            ("1920 × 1080 (Full HD 16:9 - YouTube)", 1920, 1080),
            ("3840 × 2160 (4K UHD 16:9)", 3840, 2160),
            ("1080 × 1920 (Vertical 9:16 - TikTok / Reels)", 1080, 1920),
            ("1280 × 720 (HD 720p)", 1280, 720),
        ]
        for lbl, _, _ in presets:
            preset.addItem(lbl)
        w_spin = QSpinBox(); w_spin.setRange(128, 7680); w_spin.setValue(self.state.doc.width)
        h_spin = QSpinBox(); h_spin.setRange(128, 7680); h_spin.setValue(self.state.doc.height)
        fps_spin = QSpinBox(); fps_spin.setRange(1, 120); fps_spin.setValue(self.state.doc.fps)
        frames_spin = QSpinBox(); frames_spin.setRange(12, 1000000); frames_spin.setValue(self.state.doc.total_frames)
        def _on_preset(idx: int) -> None:
            _, pw, ph = presets[idx]
            if pw and ph:
                w_spin.setValue(pw); h_spin.setValue(ph)
        preset.currentIndexChanged.connect(_on_preset)
        form.addRow("Preset:", preset)
        form.addRow("Width:", w_spin)
        form.addRow("Height:", h_spin)
        form.addRow("FPS:", fps_spin)
        form.addRow("Total Frames:", frames_spin)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(dlg.accept); btns.rejected.connect(dlg.reject)
        form.addRow(btns)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.state.doc.width = w_spin.value()
            self.state.doc.height = h_spin.value()
            self.state.doc.fps = fps_spin.value()
            self.state.doc.total_frames = frames_spin.value()
            self.state.document_changed.emit()
            self.state.scene_dirty.emit()

    def _open_insert_text(self) -> None:
        from src.ui.components.insert_text_dialog import InsertTextDialog
        dlg = InsertTextDialog(self.state, parent=self)
        dlg.exec()

    def _preview_animation(self) -> None:
        import tempfile
        import time
        from PySide6.QtCore import Qt, QUrl
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtWidgets import QApplication, QProgressDialog
        from src.engine.exporter import export_video_ffmpeg

        doc = self.state.doc
        start_f = max(0, int(getattr(doc, "playback_start", 0) or 0))
        end_f_cfg = getattr(doc, "playback_end", None)
        end_f = min(doc.total_frames - 1, int(end_f_cfg)) if end_f_cfg is not None else (doc.total_frames - 1)
        if end_f < start_f:
            start_f, end_f = 0, max(0, doc.total_frames - 1)
        total_f = max(1, end_f - start_f + 1)

        out = Path(tempfile.gettempdir()) / "2d_studio_preview.mp4"
        if out.exists():
            try:
                out.unlink()
            except OSError:
                out = Path(tempfile.gettempdir()) / f"2d_studio_preview_{int(time.time())}.mp4"

        prog = QProgressDialog("Rendering Preview Animation...", "Cancel", 0, total_f, self)
        prog.setWindowTitle("Preview Animation")
        prog.setWindowModality(Qt.WindowModality.WindowModal)
        prog.setMinimumDuration(150)
        prog.setAutoReset(False)
        prog.setAutoClose(False)

        def _on_prog(cur: int, tot: int) -> None:
            prog.setMaximum(max(1, tot))
            prog.setValue(cur)
            QApplication.processEvents()

        try:
            export_video_ffmpeg(
                doc,
                out,
                fmt="mp4",
                start_frame=start_f,
                end_frame=end_f,
                progress_cb=_on_prog,
                cancel_check=prog.wasCanceled,
                quality="fast",
            )
            was_canceled = prog.wasCanceled()
            prog.close()
            if not was_canceled and out.exists():
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(out)))
        except Exception as exc:
            prog.close()
            QMessageBox.warning(self, "Preview Animation", f"Preview failed:\n{exc}")

    def _export_current_frame_svg(self) -> None:
        default_name = f"{self.state.doc.name}_f{int(self.state.current_frame):04d}.svg"
        path, _ = QFileDialog.getSaveFileName(self, "Export Current Frame SVG", default_name, "SVG Files (*.svg)")
        if not path:
            return
        from src.engine.exporter import export_single_svg
        export_single_svg(self.state.doc, path, float(self.state.current_frame))
        self.statusBar().showMessage(f"Exported SVG frame to {path}", 4000)

    def _export_svg_sequence(self) -> None:
        doc = self.state.doc
        max_f = max(0, int(doc.total_frames) - 1)
        end_f = max_f
        if max_f > 240:
            from PySide6.QtWidgets import QInputDialog
            val, ok = QInputDialog.getInt(
                self,
                "SVG Sequence End Frame",
                f"Scene has {max_f + 1} frames. Export from Frame 0 through Frame:",
                min(120, max_f),
                0,
                max_f,
            )
            if not ok:
                return
            end_f = int(val)
        folder = QFileDialog.getExistingDirectory(self, "Select Output Folder for SVG Sequence")
        if not folder:
            return
        from src.engine.exporter import export_svg_sequence
        n = export_svg_sequence(doc, folder, 0, end_f)
        self.statusBar().showMessage(f"Exported {n} SVG frames to {folder}", 4000)

    def _open_preferences_dialog(self) -> None:
        from src.ui.components.preferences_dialog import PreferencesDialog
        dlg = PreferencesDialog(self.state, self)
        dlg.exec()

    def _sync_view_actions(self) -> None:
        if hasattr(self, "_bones_act"):
            self._bones_act.blockSignals(True)
            self._bones_act.setChecked(bool(self.state.show_bones))
            self._bones_act.blockSignals(False)
        if hasattr(self, "_onion_act"):
            self._onion_act.blockSignals(True)
            self._onion_act.setChecked(bool(self.state.onion_skin))
            self._onion_act.blockSignals(False)

    def _toggle_bones(self, checked: bool) -> None:
        self.state.show_bones = checked
        self.state.scene_dirty.emit()

    def _toggle_onion(self, checked: bool) -> None:
        self.state.onion_skin = checked
        self.state.scene_dirty.emit()

    def _toggle_camera_guides(self, checked: bool) -> None:
        self.viewport._show_camera_guides = checked
        self.viewport.update()

    def _select_tracing_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select Tracing Image", "", "Images (*.png *.jpg *.jpeg *.bmp)")
        if path:
            self.viewport.set_tracing_image(path)

    def _preview_current_frame(self) -> None:
        from PySide6.QtGui import QImage, QPainter, QPixmap
        from PySide6.QtWidgets import QDialog, QLabel, QVBoxLayout
        from src.engine.renderer import render_document_frame

        doc = self.state.doc
        img = QImage(doc.width, doc.height, QImage.Format.Format_ARGB32)
        p = QPainter(img)
        render_document_frame(p, doc, float(self.state.current_frame), show_bones=False)
        p.end()

        dlg = QDialog(self)
        dlg.setWindowTitle(f"Preview Frame {self.state.current_frame} ({doc.width}x{doc.height})")
        lay = QVBoxLayout(dlg)
        lbl = QLabel()
        pix = QPixmap.fromImage(img).scaled(960, 540, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        lbl.setPixmap(pix)
        lay.addWidget(lbl)
        dlg.exec()

    def _toggle_stage_fullscreen(self) -> None:
        self._stage_fullscreen = not self._stage_fullscreen
        docks = [self.tool_dock, self.layer_dock, self.prop_dock, self.library_dock, self.actions_dock, self.srt_dock, self.time_dock]
        for d in docks:
            d.setVisible(not self._stage_fullscreen)
        if hasattr(self.stage_container, "full_btn"):
            self.stage_container.full_btn.setText("Exit Full" if self._stage_fullscreen else "Full")
        self.viewport.fit_to_view()

    def _reset_layout(self) -> None:
        self._stage_fullscreen = False
        if hasattr(self.stage_container, "full_btn"):
            self.stage_container.full_btn.setText("Full")
        for dock, area in [
            (self.tool_dock, Qt.DockWidgetArea.LeftDockWidgetArea),
            (self.layer_dock, Qt.DockWidgetArea.RightDockWidgetArea),
            (self.prop_dock, Qt.DockWidgetArea.RightDockWidgetArea),
            (self.library_dock, Qt.DockWidgetArea.RightDockWidgetArea),
            (self.actions_dock, Qt.DockWidgetArea.RightDockWidgetArea),
            (self.srt_dock, Qt.DockWidgetArea.RightDockWidgetArea),
            (self.time_dock, Qt.DockWidgetArea.BottomDockWidgetArea),
        ]:
            dock.setFloating(False)
            dock.show()
            self.addDockWidget(area, dock)
        self.tabifyDockWidget(self.prop_dock, self.library_dock)
        self.tabifyDockWidget(self.library_dock, self.actions_dock)
        self.tabifyDockWidget(self.actions_dock, self.srt_dock)
        self.tabifyDockWidget(self.srt_dock, self.brushes_dock)
        self.tabifyDockWidget(self.brushes_dock, self.swatches_dock)
        self.tabifyDockWidget(self.swatches_dock, self.pathfinder_dock)
        self.tabifyDockWidget(self.pathfinder_dock, self.gradient_dock)
        self.tabifyDockWidget(self.gradient_dock, self.style_dock)
        self._apply_dock_corners()
        from PySide6.QtCore import QSettings
        QSettings("2DCartoonStudio", "Workspace").remove("windowState")

    def apply_language_texts(self, lang: str | None = None) -> None:
        from src.ui.i18n import install_global_i18n, localize_widget_tree, tr

        install_global_i18n()

        # Run tree localization first while original source texts are preserved in _i18n_src,
        # then apply authoritative top-level menu/dock/window titles via tr().
        localize_widget_tree(self, lang)

        self.setWindowTitle(tr("app_title", lang))
        self.stage_container.home_btn.setText(tr("home", lang))
        menu_map = [
            ("_file_menu", "menu_file"),
            ("_edit_menu", "menu_edit"),
            ("_draw_menu", "menu_draw"),
            ("_view_menu", "menu_view"),
            ("_anim_menu", "menu_anim"),
            ("_bone_menu", "menu_bone"),
            ("_scripts_menu", "menu_scripts"),
            ("_win_menu", "menu_window"),
            ("_help_menu", "menu_help"),
        ]
        for attr, key in menu_map:
            m = getattr(self, attr, None)
            if m is not None:
                m.setTitle(tr(key, lang))
        dock_map = [
            (self.tool_dock, "dock_tools"),
            (self.layer_dock, "dock_layers"),
            (self.prop_dock, "dock_props"),
            (self.library_dock, "dock_library"),
            (self.actions_dock, "dock_actions"),
            (self.srt_dock, "dock_srt"),
            (self.brushes_dock, "dock_brushes"),
            (self.swatches_dock, "dock_swatches"),
            (self.pathfinder_dock, "dock_pathfinder"),
            (self.gradient_dock, "dock_gradient"),
            (self.style_dock, "dock_style"),
            (self.bone_bind_dock, "dock_bone_bind"),
            (self.time_dock, "dock_timeline"),
            (self.console_dock, "dock_console"),
            (self.video_dock, "dock_video"),
        ]
        for dock, key in dock_map:
            dock.setWindowTitle(tr(key, lang))

    def _open_app_settings(self) -> None:
        from src.ui.dialogs.settings_dialog import AppSettingsDialog
        AppSettingsDialog(self, self).exec()

    def _open_command_palette(self) -> None:
        from src.ui.dialogs.command_palette import CommandPaletteDialog
        CommandPaletteDialog(self, self).exec()

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        dis_bg = "#E2E8F0" if light else "#1E2430"
        dis_bdr = "#CBD5E1" if light else "#282E3A"
        dis_fg = "#94A3B8" if light else "#525C6E"
        if hasattr(self, "_stop_proc_btn"):
            self._stop_proc_btn.setStyleSheet(
                "QPushButton { background: #DC2626; color: #FFFFFF; border: 1px solid #EF4444; border-radius: 0px; "
                "padding: 0 10px; font-weight: 700; font-size: 10px; }"
                "QPushButton:hover { background: #B91C1C; }"
                f"QPushButton:disabled {{ background: {dis_bg}; border-color: {dis_bdr}; color: {dis_fg}; }}"
            )
        if hasattr(self, "_proc_progress"):
            p_bg = "#FFFFFF" if light else "#11141A"
            self._proc_progress.setStyleSheet(
                f"QProgressBar {{ background: {p_bg}; border-radius: 0px; border: 1px solid {dis_bdr}; }}"
                "QProgressBar::chunk { background: #3B82F6; border-radius: 0px; }"
            )
        if hasattr(self, "_ram_btn"):
            r_bg = "#EFF6FF" if light else "#142236"
            r_fg = "#1D4ED8" if light else "#38BDF8"
            r_bdr = "#93C5FD" if light else "#2A3F5F"
            self._ram_btn.setStyleSheet(
                f"QPushButton {{ background: {r_bg}; color: {r_fg}; border: 1px solid {r_bdr}; "
                "border-radius: 0px; padding: 0 8px; font-size: 10px; font-weight: 700; }"
                "QPushButton:hover { border-color: #38BDF8; background: #1E3A5F; color: #FFFFFF; }"
            )
        if hasattr(self, "_proc_log_lbl"):
            log_col = "#475569" if light else "#94A3B8"
            self._proc_log_lbl.setStyleSheet(f"padding: 0 8px; font-size: 11px; color: {log_col};")
        if hasattr(self, "_hw_lbl"):
            hw_on = bool(getattr(self.state, "gpu_acceleration", False))
            hw_col = ("#15803D" if light else "#4ADE80") if hw_on else ("#475569" if light else "#94A3B8")
            self._hw_lbl.setStyleSheet(f"padding: 0 6px; font-size: 11px; color: {hw_col};")
        if hasattr(self, "_ff_lbl"):
            _ff_ok = "OK" in self._ff_lbl.text()
            _ff_col = ("#0369A1" if light else "#38BDF8") if _ff_ok else ("#DC2626" if light else "#F87171")
            self._ff_lbl.setStyleSheet(f"padding: 0 6px; font-size: 11px; color: {_ff_col};")
        if hasattr(self, "_ver_lbl"):
            ver_col = "#475569" if light else "#64748B"
            self._ver_lbl.setStyleSheet(f"padding: 0 8px; font-size: 11px; color: {ver_col};")
        for attr in ("actions_panel", "library_panel"):
            pnl = getattr(self, attr, None)
            if pnl is not None and hasattr(pnl, "apply_theme_styles"):
                pnl.apply_theme_styles()

    def _toggle_theme(self, light_checked: bool) -> None:
        from PySide6.QtWidgets import QApplication
        from src.ui.theme import apply_theme
        app = QApplication.instance()
        if isinstance(app, QApplication):
            apply_theme(app, "light" if light_checked else "dark")
        if hasattr(self, "layer_panel") and hasattr(self.layer_panel, "refresh"):
            self.layer_panel.refresh()

    def _show_help(self) -> None:
        QMessageBox.information(
            self,
            "Shortcuts & Quick Guide",
            "Ctrl+K: Studio Command Palette (search tools, layers, rigs, retiming & audit)\n"
            "Space / Home: Play-Pause / Jump to Frame 0\n"
            "K / Shift+K / Ctrl+F: Add Keyframe / Delete Keyframe / Freeze Pose\n"
            "Ctrl+Z / Ctrl+Y (Ctrl+Shift+Z): Undo / Redo\n"
            "Ctrl+S / Ctrl+E / Ctrl+R: Save / Export / Preview Frame\n"
            "Ctrl+G / Ctrl+T: New Group Layer / Khmer-English TTS Voice\n"
            "Tools: G Select · T Transform · A Pen · F Brush · E Shape · B Bone · M Layer\n"
            "Camera / View: 4 Track · 5 Zoom · 6 Roll · 7 Pan/Tilt · 8 Orbit · H Pan · Wheel Zoom\n"
            "Timeline → Clip → Retime: Reverse, Speed 2x/0.5x, Ping-Pong, 2s/3s, Stagger\n"
            "View / Timeline → Display: Action/Title Safe, Rule of Thirds (3×3), Crosshair (+)\n"
            "Console → Audit: Check missing media, orphan bones, duplicate IDs & heavy paths",
        )

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)

    def _save_app_workspace(self) -> None:
        from PySide6.QtCore import QSettings
        if self._central_stack.currentWidget() is self.home_dashboard:
            vis_list = [d.objectName() for d in self._all_editor_docks() if self._saved_dock_visibility.get(d, True)]
            self._set_editor_docks_visible(True)
        else:
            vis_list = [d.objectName() for d in self._all_editor_docks() if not d.isHidden()]
        settings = QSettings("2DCartoonStudio", "Workspace")
        settings.setValue("geometry", self.saveGeometry())
        settings.setValue("windowState", self.saveState())
        settings.setValue("layoutVersion", 3)
        settings.setValue("visibleDocks", vis_list)
        self._save_view_settings(settings)

    def _set_grid_size(self, px: int) -> None:
        self.viewport._grid_size = float(max(4, px))
        if hasattr(self, "_grid_size_acts") and px in self._grid_size_acts:
            self._grid_size_acts[px].setChecked(True)
        self.viewport.update()
        self._save_view_settings()

    def _save_view_settings(self, settings=None) -> None:
        import json
        from PySide6.QtCore import QSettings
        s = settings or QSettings("2DCartoonStudio", "Workspace")
        s.setValue("view/showBones", bool(self.state.show_bones))
        s.setValue("view/onionSkin", bool(self.state.onion_skin))
        s.setValue("view/showCameraFrame", bool(self.viewport._show_camera_guides))
        s.setValue("view/showCameraPath", bool(getattr(self.viewport, "_show_camera_path", False)))
        s.setValue("view/snapToGrid", bool(getattr(self.viewport, "_snap_to_grid", False)))
        s.setValue("view/gridSize", float(getattr(self.viewport, "_grid_size", 20.0)))
        s.setValue("view/showRulers", bool(self.viewport._show_rulers))
        s.setValue("view/showGuides", bool(self.viewport._show_guides))
        s.setValue("view/showSafeMargins", bool(getattr(self.viewport, "_show_safe_margins", False)))
        s.setValue("view/showRuleOfThirds", bool(getattr(self.viewport, "_show_rule_of_thirds", False)))
        s.setValue("view/showCenterCrosshair", bool(getattr(self.viewport, "_show_center_crosshair", False)))
        s.setValue("view/guidesH", json.dumps([float(v) for v in self.viewport._guides_h]))
        s.setValue("view/guidesV", json.dumps([float(v) for v in self.viewport._guides_v]))
        s.sync()

    def _restore_view_settings(self, settings) -> None:
        import json
        def _as_bool(key: str, default: bool) -> bool:
            val = settings.value(key, default)
            if isinstance(val, bool):
                return val
            return str(val).strip().lower() in ("1", "true", "yes")

        show_bones = _as_bool("view/showBones", self.state.show_bones)
        onion_skin = _as_bool("view/onionSkin", self.state.onion_skin)
        show_cam = _as_bool("view/showCameraFrame", True)
        show_cam_path = _as_bool("view/showCameraPath", False)
        snap_grid = _as_bool("view/snapToGrid", False)
        try:
            grid_sz = max(4.0, min(200.0, float(settings.value("view/gridSize", 20.0))))
        except (TypeError, ValueError):
            grid_sz = 20.0
        show_rulers = _as_bool("view/showRulers", True)
        show_guides = _as_bool("view/showGuides", True)
        show_safe = _as_bool("view/showSafeMargins", False)
        show_thirds = _as_bool("view/showRuleOfThirds", False)
        show_cross = _as_bool("view/showCenterCrosshair", False)

        def _as_float_list(key: str) -> list[float]:
            val = settings.value(key)
            if val is None or val == "":
                return []
            if isinstance(val, str):
                try:
                    parsed = json.loads(val)
                    if isinstance(parsed, list):
                        return [float(v) for v in parsed]
                except Exception:
                    return []
            if isinstance(val, (list, tuple)):
                return [float(v) for v in val]
            return [float(val)]

        # Restore guidelines BEFORE setChecked() so toggled->save doesn't overwrite them with []
        self.viewport._guides_h = _as_float_list("view/guidesH")
        self.viewport._guides_v = _as_float_list("view/guidesV")

        if hasattr(self, "_bones_act"):
            self._bones_act.setChecked(show_bones)
        if hasattr(self, "_onion_act"):
            self._onion_act.setChecked(onion_skin)
        if hasattr(self, "_cam_act"):
            self._cam_act.setChecked(show_cam)
        self.viewport._show_camera_path = show_cam_path
        self.viewport._grid_size = grid_sz
        if hasattr(self, "_grid_size_acts"):
            gi = int(round(grid_sz))
            if gi in self._grid_size_acts:
                self._grid_size_acts[gi].setChecked(True)
        if hasattr(self, "_snap_grid_act"):
            self._snap_grid_act.setChecked(snap_grid)
        if hasattr(self, "_rulers_act"):
            self._rulers_act.setChecked(show_rulers)
        if hasattr(self, "_guides_act"):
            self._guides_act.setChecked(show_guides)
        if hasattr(self, "_safe_margins_act"):
            self._safe_margins_act.setChecked(show_safe)
        if hasattr(self, "_rule_of_thirds_act"):
            self._rule_of_thirds_act.setChecked(show_thirds)
        if hasattr(self, "_center_crosshair_act"):
            self._center_crosshair_act.setChecked(show_cross)
        self.viewport.update()

    def _restore_app_workspace(self) -> None:
        from PySide6.QtCore import QSettings
        settings = QSettings("2DCartoonStudio", "Workspace")
        self._restore_view_settings(settings)
        geom = settings.value("geometry")
        if geom is not None:
            self.restoreGeometry(geom)
        docks = self._all_editor_docks()
        default_vis = {d: not d.isHidden() for d in docks}
        wstate = settings.value("windowState") if int(settings.value("layoutVersion", 0) or 0) >= 3 else None
        if int(settings.value("layoutVersion", 0) or 0) < 3:
            settings.setValue("layoutVersion", 3)
        if wstate is not None:
            self.restoreState(wstate)
            self._apply_dock_corners()
            self._saved_dock_visibility = {d: not d.isHidden() for d in docks}
            vis_list = settings.value("visibleDocks")
            if isinstance(vis_list, (list, tuple)):
                vis_set = set(str(x) for x in vis_list)
                self._saved_dock_visibility = {d: (d.objectName() in vis_set) for d in docks}
                for d in docks:
                    d.setVisible(d.objectName() in vis_set)
            # Recover if a previous Home Dashboard session saved all docks as hidden
            if not any(self._saved_dock_visibility.values()):
                self._saved_dock_visibility = dict(default_vis)
                for d in docks:
                    d.setVisible(default_vis.get(d, True))
            for d in docks:
                if d.isFloating() and self._saved_dock_visibility.get(d, True):
                    self._on_dock_floating_changed(d, True)

    def _step_frame(self, delta: int) -> None:
        total = max(1, int(self.state.doc.total_frames))
        target = max(0, min(total - 1, int(self.state.current_frame) + delta))
        self.state.set_frame(target)

    def keyPressEvent(self, event) -> None:
        from PySide6.QtWidgets import QAbstractSpinBox, QApplication, QLineEdit, QPlainTextEdit, QTextEdit
        fw = QApplication.focusWidget()
        if not isinstance(fw, (QLineEdit, QAbstractSpinBox, QTextEdit, QPlainTextEdit)):
            k = event.key()
            mods = event.modifiers()
            if k in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
                ds = getattr(self.timeline_panel, "_dope_sheet", None)
                if ds is not None and getattr(ds, "_selected_kfs", None):
                    if ds.delete_selected_keyframes() > 0:
                        event.accept()
                        return
            if k in (Qt.Key.Key_Left, Qt.Key.Key_Less, Qt.Key.Key_Comma) and not (mods & Qt.KeyboardModifier.ControlModifier):
                step = -5 if (mods & Qt.KeyboardModifier.ShiftModifier) and k == Qt.Key.Key_Left else -1
                self._step_frame(step)
                event.accept()
                return
            if k in (Qt.Key.Key_Right, Qt.Key.Key_Greater, Qt.Key.Key_Period) and not (mods & Qt.KeyboardModifier.ControlModifier):
                step = 5 if (mods & Qt.KeyboardModifier.ShiftModifier) and k == Qt.Key.Key_Right else 1
                self._step_frame(step)
                event.accept()
                return
        super().keyPressEvent(event)

    def closeEvent(self, event) -> None:
        self._save_app_workspace()
        super().closeEvent(event)

    def _apply_win32_appwindow_style(self, dock: QDockWidget) -> None:
        """Ensure floating dock windows appear as separate thumbnails in the Windows taskbar."""
        import sys
        if sys.platform != "win32":
            return
        from PySide6.QtWidgets import QApplication
        if QApplication.platformName() == "offscreen":
            return
        try:
            import ctypes
            from ctypes import wintypes
            hwnd = wintypes.HWND(int(dock.winId()))
            user32 = ctypes.windll.user32
            user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
            user32.GetWindowLongW.restype = ctypes.c_long
            user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
            user32.SetWindowLongW.restype = ctypes.c_long
            user32.SetWindowPos.argtypes = [
                wintypes.HWND, wintypes.HWND,
                ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint,
            ]
            GWL_EXSTYLE = -20
            GWLP_HWNDPARENT = -8
            WS_EX_APPWINDOW = 0x00040000
            WS_EX_TOOLWINDOW = 0x00000080
            set_ptr = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)
            set_ptr.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
            set_ptr.restype = ctypes.c_void_p
            # Detach Win32 owner so minimizing goes to the Windows taskbar instead of bottom-left
            set_ptr(hwnd, GWLP_HWNDPARENT, None)
            ex_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            new_style = (ex_style | WS_EX_APPWINDOW) & ~WS_EX_TOOLWINDOW
            if new_style != ex_style:
                user32.SetWindowLongW(hwnd, GWL_EXSTYLE, new_style)
            # SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED
            user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020)
        except Exception:
            pass

    def _on_dock_floating_changed(self, dock: QDockWidget, floating: bool) -> None:
        if floating:
            dock.setWindowFlags(
                Qt.WindowType.Window
                | Qt.WindowType.WindowMinimizeButtonHint
                | Qt.WindowType.WindowMaximizeButtonHint
                | Qt.WindowType.WindowCloseButtonHint
            )
            if dock.isMinimized():
                dock.showNormal()
            else:
                dock.show()
            self._apply_win32_appwindow_style(dock)
            dock.raise_()

    def _toggle_dock_window(self, dock: QDockWidget) -> None:
        dock.show()
        dock.setFloating(not dock.isFloating())
        if dock.isFloating():
            dock.resize(max(320, dock.width()), max(360, dock.height()))
            dock.raise_()

    def _all_editor_docks(self) -> list[QDockWidget]:
        return [
            self.tool_dock,
            self.layer_dock,
            self.prop_dock,
            self.library_dock,
            self.actions_dock,
            self.srt_dock,
            self.brushes_dock,
            self.swatches_dock,
            self.pathfinder_dock,
            self.gradient_dock,
            self.style_dock,
            self.bone_bind_dock,
            self.time_dock,
            self.video_dock,
            self.console_dock,
        ]

    def _set_editor_docks_visible(self, visible: bool) -> None:
        if hasattr(self, "_top_nav_toolbar"):
            self._top_nav_toolbar.setVisible(visible)
        docks = self._all_editor_docks()
        if not visible:
            if not self._saved_dock_visibility:
                self._saved_dock_visibility = {d: not d.isHidden() for d in docks}
            else:
                # Only update saved state if at least one dock is currently shown
                if any(not d.isHidden() for d in docks):
                    self._saved_dock_visibility = {d: not d.isHidden() for d in docks}
            for d in docks:
                d.hide()
        else:
            for d in docks:
                d.setVisible(self._saved_dock_visibility.get(d, True))

    def show_home_dashboard(self) -> None:
        self.home_dashboard.refresh_projects()
        self._set_editor_docks_visible(False)
        self._central_stack.setCurrentWidget(self.home_dashboard)

    def show_stage_editor(self) -> None:
        self._central_stack.setCurrentWidget(self.stage_container)
        self._set_editor_docks_visible(True)

    def _dashboard_new_project(self) -> None:
        self._create_named_project_interactive(show_stage=True)

    def _dashboard_browse_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Import Media / Vector / Audio / Subtitle",
            "",
            "Supported Media (*.png *.jpg *.jpeg *.webp *.svg *.eps *.psd *.wav *.mp3 *.srt *.mp4 *.mov);;All Files (*)",
        )
        if paths:
            for p in paths:
                self.state.import_media_file(p)
            self.show_stage_editor()

    def _dashboard_demo_project(self) -> None:
        self.state.set_document(create_demo_rig_document())
        self.show_stage_editor()

    def _dashboard_open_project(self, path: str) -> None:
        if path and Path(path).exists():
            doc = load_project(Path(path))
            if not hasattr(self, "_doc_paths"):
                self._doc_paths = {}
            self._doc_paths[doc.id] = Path(path)
            self.state.doc_file_paths[doc.id] = Path(path)
            self.state.set_document(doc)
            self.state.current_file_path = Path(path)
            ensure_project_workspace(doc.name, folder=Path(path).parent)
            self.show_stage_editor()

    def _refresh_ram_status(self) -> None:
        btn = getattr(self, "_ram_btn", None)
        if btn is None:
            return
        try:
            import psutil
            mb = psutil.Process().memory_info().rss / (1024 * 1024)
            low_tag = " · LR" if getattr(self.state, "low_ram_mode", False) else ""
            btn.setText(f"RAM {mb:.0f}MB{low_tag}")
        except Exception:
            btn.setText("Free RAM")

    def _on_free_ram_clicked(self) -> None:
        freed = 0
        if hasattr(self.state, "free_memory"):
            freed = self.state.free_memory()
        if hasattr(self.viewport, "_clear_frame_lru_cache"):
            self.viewport._clear_frame_lru_cache()
        self._refresh_ram_status()
        freed_mb = freed / (1024 * 1024)
        self.statusBar().showMessage(
            f"Cleared render caches (freed ~{freed_mb:.1f} MB)" if freed_mb >= 0.5 else "Cleared render & thumbnail caches",
            3500,
        )

    def _show_about(self) -> None:
        QMessageBox.information(
            self,
            "About 2D Cartoon Animation Studio",
            "2D Cartoon Animation Studio v0.1.0\n"
            "Moho-inspired 2D skeletal, vector, TTS & lip-sync animation tool.",
        )
