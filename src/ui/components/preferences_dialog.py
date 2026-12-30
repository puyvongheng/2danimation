from __future__ import annotations

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QSlider,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.state.studio_state import StudioState


DEFAULT_PREFS: dict[str, object] = {
    # General
    "run_as_debut": False,
    "auto_check_updates": False,
    "use_large_fonts": False,
    "include_factory_content": False,
    "confirm_recycle_bin": False,
    "enable_touch": False,
    "allow_analytics": True,
    "startup_file": "Default Startup File",
    "max_render_cache": 100,
    "overwrite_preview_renders": True,
    "max_render_threads": 4,
    "custom_content_folder": "",
    "language": "English",
    # Documents
    "auto_save_crash": True,
    "open_after_gather": True,
    "warn_ref_change": True,
    "warn_format_convert": True,
    "save_onion_in_doc": True,
    "save_viewport_in_doc": False,
    "save_pasted_images_to": "Project Folder",
    "auto_name_pasted_images": True,
    "general_tags": "",
    "thumbnail_size": "512x512 max",
    # Layers/Objects
    "auto_center_new_layers": True,
    "show_paths_new_layers": True,
    "nearest_neighbor_images": True,
    "auto_assist_bone_lock": True,
    "auto_name_shapes": True,
    "auto_scale_vectors": True,
    "scale_comp_new_layers": True,
    "enable_note_scaling": True,
    "default_stroke_width": 4,
    "default_fill": "#FFFFFF",
    "default_stroke": "#000000",
    "bone_display_width": "Narrow",
    "comps_include_switch_children": True,
    "lw_auto_size_name": True,
    "lw_inline_naming": True,
    "lw_filter_show_parents": True,
    "lw_col_timeline_vis": True,
    "lw_col_label": True,
    "lw_col_visibility": True,
    "lw_col_kind": True,
    "lw_col_quick": True,
    "lw_col_tags": True,
    "lw_col_comments": True,
    "lw_name_tooltips": True,
    "lw_tooltip_mode": "comments",
    "lw_tags_tooltips": True,
    "lw_comments_tooltips": True,
    # Timeline
    "consolidate_channels": False,
    "highlight_frame_0": True,
    "use_smpte": False,
    "show_angles_degrees": False,
    "frame_interval_display": 2,
    "frame_interval_mode": "Start at first frame",
    "max_selected_layers": 10,
    # Tools
    "status_bar_top": True,
    "zoom_drag_box": False,
    "drawing_only_frame_0": True,
    "classic_point_shortcuts": True,
    "allow_custom_cursors": True,
    "enable_audio_feedback": True,
    # Editor Colors
    "color_background": "#F5F5EB",
    "color_output_only": "#000000",
    "color_object": "#14B8A6",
    "color_selection": "#EF4444",
    "color_inactive": "#C49A9E",
    "color_handles": "#475569",
    "color_action_tl": "#C49A9E",
    "color_smart_tl": "#93A8D1",
    "color_morph_tl": "#A3C49A",
    "color_sel_kf": "#EF4444",
    # Appearance
    "ui_theme": "Moho Dark",
    "ui_brightness": 100,
}


class PreferencesDialog(QDialog):
    """Moho Pro 8-tab Preferences dialog (General, Documents, Layers/Objects, Timeline, Tools, Tool Layout, Editor Colors, Appearance)."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._settings = QSettings("2DAnimationStudio", "Preferences")
        self._prefs: dict[str, object] = dict(DEFAULT_PREFS)
        for k, v in DEFAULT_PREFS.items():
            if self._settings.contains(k):
                val = self._settings.value(k)
                if isinstance(v, bool):
                    self._prefs[k] = str(val).lower() in ("true", "1", "yes") if isinstance(val, str) else bool(val)
                elif isinstance(v, int):
                    self._prefs[k] = int(val)
                else:
                    self._prefs[k] = str(val)
        self._prefs["consolidate_channels"] = bool(getattr(state, "timeline_consolidate", False))

        self._getters: list = []
        self.setWindowTitle("Preferences")
        self.setMinimumSize(700, 520)

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        tabs = QTabWidget()
        tabs.addTab(self._build_general_tab(), "General")
        tabs.addTab(self._build_documents_tab(), "Documents")
        tabs.addTab(self._build_layers_tab(), "Layers/Objects")
        tabs.addTab(self._build_timeline_tab(), "Timeline")
        tabs.addTab(self._build_tools_tab(), "Tools")
        tabs.addTab(self._build_tool_layout_tab(), "Tool Layout")
        tabs.addTab(self._build_colors_tab(), "Editor Colors")
        tabs.addTab(self._build_appearance_tab(), "Appearance")
        root.addWidget(tabs, stretch=1)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self._on_accept)
        btns.rejected.connect(self.reject)
        root.addWidget(btns)

    def _chk(self, key: str, label: str) -> QCheckBox:
        c = QCheckBox(label)
        c.setChecked(bool(self._prefs.get(key, False)))
        self._getters.append((key, c.isChecked))
        return c

    def _combo(self, key: str, items: list[str]) -> QComboBox:
        cb = QComboBox()
        cb.addItems(items)
        cb.setCurrentText(str(self._prefs.get(key, items[0])))
        self._getters.append((key, cb.currentText))
        return cb

    def _spin(self, key: str, lo: int, hi: int, suffix: str = "") -> QSpinBox:
        sp = QSpinBox()
        sp.setRange(lo, hi)
        sp.setValue(int(self._prefs.get(key, lo)))
        if suffix:
            sp.setSuffix(suffix)
        sp.setFixedWidth(74)
        self._getters.append((key, sp.value))
        return sp

    def _swatch(self, key: str) -> QPushButton:
        col = QColor(str(self._prefs.get(key, "#FFFFFF")))
        btn = QPushButton()
        btn.setFixedSize(26, 22)
        btn._col = col  # type: ignore[attr-defined]
        btn.setStyleSheet(f"background-color: {col.name()}; border: 1px solid #555;")
        def _pick():
            c = QColorDialog.getColor(btn._col, self)  # type: ignore[attr-defined]
            if c.isValid():
                btn._col = c  # type: ignore[attr-defined]
                btn.setStyleSheet(f"background-color: {c.name()}; border: 1px solid #555;")
        btn.clicked.connect(_pick)
        self._getters.append((key, lambda b=btn: b._col.name()))  # type: ignore[attr-defined]
        return btn

    def _build_general_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(6)
        for k, txt in [
            ("run_as_debut", "Run as Moho Debut (requires relaunch)"),
            ("auto_check_updates", "Automatically check for updates"),
            ("use_large_fonts", "Use large fonts (restart required)"),
            ("include_factory_content", "Include factory content in the Library"),
            ("confirm_recycle_bin", "Confirm before moving Library items to the Recycle Bin"),
            ("enable_touch", "Enable touch support"),
            ("allow_analytics", "Allow sending analytics information"),
        ]:
            lay.addWidget(self._chk(k, txt))

        gpu = QCheckBox("Enable GPU Acceleration (OpenGL / Hardware Render)")
        gpu.setChecked(bool(self._state.gpu_acceleration))
        self._gpu_chk = gpu
        lay.addWidget(gpu)

        grid = QGridLayout()
        grid.addWidget(QLabel("Startup file:"), 0, 0)
        grid.addWidget(self._combo("startup_file", ["Default Startup File", "Empty Document", "Last Opened"]), 0, 1)
        grid.addWidget(QLabel("Max render cache size:"), 1, 0)
        rc_row = QHBoxLayout()
        rc_row.addWidget(self._spin("max_render_cache", 10, 4096))
        rc_row.addWidget(self._chk("overwrite_preview_renders", "Overwrite Preview Animation renders"))
        grid.addLayout(rc_row, 1, 1)
        grid.addWidget(QLabel("Max render threads:"), 2, 0)
        th_row = QHBoxLayout()
        th_row.addWidget(self._spin("max_render_threads", 1, 8))
        th_row.addWidget(QLabel("Range: 1-8"))
        th_row.addStretch()
        grid.addLayout(th_row, 2, 1)

        cf_btn = QPushButton("Custom Content Folder:")
        cf_lbl = QLineEdit(str(self._prefs.get("custom_content_folder", "")))
        cf_lbl.setReadOnly(True)
        cf_btn.clicked.connect(lambda: cf_lbl.setText(QFileDialog.getExistingDirectory(self, "Select Content Folder") or cf_lbl.text()))
        self._getters.append(("custom_content_folder", cf_lbl.text))
        grid.addWidget(cf_btn, 3, 0)
        grid.addWidget(cf_lbl, 3, 1)

        grid.addWidget(QLabel("Language (restart required):"), 4, 0)
        grid.addWidget(self._combo("language", ["English", "ខ្មែរ (Khmer)"]), 4, 1)
        lay.addLayout(grid)
        lay.addStretch()
        return w

    def _build_documents_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        cols = QHBoxLayout()
        left = QVBoxLayout()
        for k, txt in [
            ("auto_save_crash", "Auto save for crash recovery"),
            ("open_after_gather", "Open and switch to new file after Gather"),
            ("warn_ref_change", "Warn when file references change on document open"),
            ("warn_format_convert", "Warn when a document is converted to the new file format"),
            ("save_onion_in_doc", "Save onion skin settings in document"),
            ("save_viewport_in_doc", "Save and restore viewport settings in document"),
        ]:
            left.addWidget(self._chk(k, txt))
        left.addStretch()

        right = QVBoxLayout()
        r1 = QHBoxLayout()
        r1.addWidget(QLabel("Save pasted images to:"))
        r1.addWidget(self._combo("save_pasted_images_to", ["Project Folder", "Embed in Document"]))
        right.addLayout(r1)
        right.addWidget(self._chk("auto_name_pasted_images", "Automatically name pasted images"))
        right.addWidget(QLabel("General Tags:"))
        tags = QPlainTextEdit(str(self._prefs.get("general_tags", "")))
        tags.setFixedHeight(84)
        self._getters.append(("general_tags", tags.toPlainText))
        right.addWidget(tags)
        right.addStretch()

        cols.addLayout(left)
        cols.addLayout(right)
        lay.addLayout(cols)

        bot = QHBoxLayout()
        bot.addStretch()
        bot.addWidget(QLabel("Document preview thumbnail size:"))
        bot.addWidget(self._combo("thumbnail_size", ["512x512 max", "256x256 max", "128x128 max"]))
        bot.addStretch()
        lay.addLayout(bot)
        lay.addStretch()
        return w

    def _build_layers_tab(self) -> QWidget:
        w = QWidget()
        cols = QHBoxLayout(w)
        left = QVBoxLayout()
        for k, txt in [
            ("auto_center_new_layers", "Auto center new layers"),
            ("show_paths_new_layers", "Show paths for new layers"),
            ("nearest_neighbor_images", "Nearest neighbor sampling for new image layers"),
            ("auto_assist_bone_lock", "Auto-assist with bone locking keyframes"),
            ("auto_name_shapes", "Auto-name new shapes"),
            ("auto_scale_vectors", "Auto-scale imported vectors"),
            ("scale_comp_new_layers", "Scale compensation for new layers"),
            ("enable_note_scaling", "Enable note layer scaling"),
        ]:
            left.addWidget(self._chk(k, txt))

        sw_row = QHBoxLayout()
        sw_row.addWidget(QLabel("Default stroke width:"))
        sw_row.addWidget(self._spin("default_stroke_width", 0, 50, " px"))
        sw_row.addStretch()
        left.addLayout(sw_row)

        col_row = QHBoxLayout()
        col_row.addWidget(QLabel("Default fill"))
        col_row.addWidget(self._swatch("default_fill"))
        col_row.addWidget(QLabel("Default stroke"))
        col_row.addWidget(self._swatch("default_stroke"))
        col_row.addStretch()
        left.addLayout(col_row)

        bw_row = QHBoxLayout()
        bw_row.addWidget(QLabel("Bone display width:"))
        bw_row.addWidget(self._combo("bone_display_width", ["Narrow", "Normal", "Wide"]))
        bw_row.addStretch()
        left.addLayout(bw_row)
        left.addWidget(self._chk("comps_include_switch_children", "New layer comps automatically include children of comp Switch layers"))
        left.addStretch()

        right = QVBoxLayout()
        right.addWidget(QLabel("Layers Window:"))
        for k, txt in [
            ("lw_auto_size_name", "Auto-size Name column"),
            ("lw_inline_naming", "Enable inline layer naming"),
            ("lw_filter_show_parents", "Search filter always shows parent layers of matching items"),
            ("lw_col_timeline_vis", "Show Timeline Visibility column"),
            ("lw_col_label", "Show Label column"),
            ("lw_col_visibility", "Show Visibility column"),
            ("lw_col_kind", "Show Kind column"),
            ("lw_col_quick", "Show Quick Settings column"),
            ("lw_col_tags", "Show Tags column"),
            ("lw_col_comments", "Show Comments column"),
            ("lw_name_tooltips", "Enable Name column tooltips for layers"),
        ]:
            right.addWidget(self._chk(k, txt))

        r_row = QHBoxLayout()
        rb_tags = QRadioButton("Show layer tags")
        rb_comm = QRadioButton("Show layer comments")
        is_tags = str(self._prefs.get("lw_tooltip_mode", "comments")) == "tags"
        rb_tags.setChecked(is_tags)
        rb_comm.setChecked(not is_tags)
        self._getters.append(("lw_tooltip_mode", lambda: "tags" if rb_tags.isChecked() else "comments"))
        r_row.addWidget(rb_tags)
        r_row.addWidget(rb_comm)
        right.addLayout(r_row)
        right.addWidget(self._chk("lw_tags_tooltips", "Enable Tags column tooltips"))
        right.addWidget(self._chk("lw_comments_tooltips", "Enable Comments column tooltips"))
        right.addStretch()

        cols.addLayout(left)
        cols.addLayout(right)
        return w

    def _build_timeline_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        for k, txt in [
            ("consolidate_channels", "Consolidate timeline channels"),
            ("highlight_frame_0", "Highlight frame 0"),
            ("use_smpte", "Use SMPTE timecode"),
            ("show_angles_degrees", "Show angles in degrees in timeline"),
        ]:
            lay.addWidget(self._chk(k, txt))
        r1 = QHBoxLayout()
        r1.addWidget(QLabel("Frame interval display:"))
        r1.addWidget(self._spin("frame_interval_display", 1, 24))
        r1.addWidget(self._combo("frame_interval_mode", ["Start at first frame", "Start at frame 0"]))
        lay.addLayout(r1)
        r2 = QHBoxLayout()
        r2.addWidget(QLabel("Max selected layers:"))
        r2.addWidget(self._spin("max_selected_layers", 1, 100))
        r2.addStretch()
        lay.addLayout(r2)
        return w

    def _build_tools_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        for k, txt in [
            ("status_bar_top", "Status bar at top of window"),
            ("zoom_drag_box", "Zoom with drag box"),
            ("drawing_only_frame_0", "Enable drawing tools only on frame 0"),
            ("classic_point_shortcuts", "Classic point editing keyboard shortcuts"),
            ("allow_custom_cursors", "Allow custom tool cursors"),
            ("enable_audio_feedback", "Enable audio feedback"),
        ]:
            lay.addWidget(self._chk(k, txt))
        return w

    def _build_tool_layout_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(QLabel("Installed Tools"))
        row = QHBoxLayout()
        lst = QListWidget()
        for grp in ("Draw", "Fill", "Bone", "Special", "Layer", "Camera", "Workspace"):
            lst.addItem(f"[{grp}]")
        row.addWidget(lst, stretch=1)
        btns = QVBoxLayout()
        for btxt in ("Add Group", "Rename", "Add Spacer", "Remove", "Move Up", "Move Down"):
            b = QPushButton(btxt)
            b.setEnabled(False)
            btns.addWidget(b)
        btns.addStretch()
        row.addLayout(btns)
        lay.addLayout(row, stretch=1)
        lay.addWidget(QPushButton("Restore Factory Defaults"))
        return w

    def _build_colors_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        grid = QGridLayout()
        items = [
            ("color_background", "Background", 0, 0),
            ("color_output_only", "View output only", 1, 0),
            ("color_object", "Object", 0, 1),
            ("color_selection", "Selection", 1, 1),
            ("color_inactive", "Inactive", 2, 1),
            ("color_handles", "Handles", 3, 1),
            ("color_action_tl", "Action timeline", 0, 2),
            ("color_smart_tl", "Smart bone timeline", 1, 2),
            ("color_morph_tl", "Morph timeline", 2, 2),
            ("color_sel_kf", "Selected keyframes", 3, 2),
        ]
        swatches: list[tuple[str, QPushButton]] = []
        for key, label, r, c in items:
            box = QVBoxLayout()
            box.addWidget(QLabel(label))
            sw = self._swatch(key)
            swatches.append((key, sw))
            box.addWidget(sw)
            grid.addLayout(box, r, c)
        lay.addLayout(grid)
        reset_btn = QPushButton("Reset")
        def _reset_colors():
            for key, sw in swatches:
                col = QColor(str(DEFAULT_PREFS[key]))
                sw._col = col  # type: ignore[attr-defined]
                sw.setStyleSheet(f"background-color: {col.name()}; border: 1px solid #555;")
        reset_btn.clicked.connect(_reset_colors)
        lay.addWidget(reset_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        lay.addStretch()
        return w

    def _build_appearance_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        r1 = QHBoxLayout()
        r1.addWidget(QLabel("Theme:"))
        r1.addWidget(self._combo("ui_theme", ["Moho Dark", "Charcoal", "Light"]))
        r1.addStretch()
        lay.addLayout(r1)
        r2 = QHBoxLayout()
        r2.addWidget(QLabel("UI Brightness:"))
        sl = QSlider(Qt.Orientation.Horizontal)
        sl.setRange(60, 120)
        sl.setValue(int(self._prefs.get("ui_brightness", 100)))
        self._getters.append(("ui_brightness", sl.value))
        r2.addWidget(sl)
        lay.addLayout(r2)
        lay.addStretch()
        return w

    def _on_accept(self) -> None:
        for key, getter in self._getters:
            val = getter()
            self._prefs[key] = val
            self._settings.setValue(key, val)
        self._state.set_gpu_acceleration(self._gpu_chk.isChecked())
        self._state.timeline_consolidate = bool(self._prefs.get("consolidate_channels", False))
        self._state.active_fill_color = str(self._prefs.get("default_fill", "#FFFFFF"))
        self._state.active_stroke_color = str(self._prefs.get("default_stroke", "#000000"))
        self._state.active_stroke_width = float(self._prefs.get("default_stroke_width", 4))
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()
        self.accept()
