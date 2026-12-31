from __future__ import annotations

import copy
import uuid

from PySide6.QtCore import QPoint, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QCursor, QIcon, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QColorDialog,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QSlider,
    QSpinBox,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.core.model.layers import BoneLayer, GroupLayer, ImageLayer, Layer, SwitchLayer, VectorLayer
from src.core.rigging.solver import solve_bone_layer_poses
from src.engine.renderer import _render_layer
from src.state.studio_state import StudioState
from src.ui.components.layer_tree import (
    LayerTreeWidget as _LayerTreeWidget,
    make_layer_eye_icon as _make_ill_eye_icon,
    make_layer_lock_icon as _make_ill_lock_icon,
    make_layer_target_icon as _make_ill_target_icon,
    render_layer_thumbnail as _render_layer_thumbnail,
    render_path_thumbnail as _render_path_thumbnail,
)
from src.ui.dialogs.layer_settings.widgets import make_layer_fx_icon
from src.ui.icons import make_action_icon, make_layer_type_icon, make_tool_icon
from src.core.model.types import ToolType


MOHO_LABEL_COLORS: list[tuple[str, str]] = [
    ("Plain", ""),
    ("Blue", "#3B82F6"),
    ("Cadet Blue", "#5F9EA0"),
    ("Coral", "#F97316"),
    ("Green", "#4CAF50"),
    ("Orange", "#FB923C"),
    ("Pink", "#EC4899"),
    ("Purple", "#A855F7"),
    ("Red", "#EF4444"),
    ("Tan", "#D2B48C"),
    ("Turquoise", "#14B8A6"),
    ("Yellow", "#EAB308"),
]


def _make_moho_color_header_icon() -> QIcon:
    from src.ui.modern_icons import make_studio_icon
    return make_studio_icon("color_tag", size=14)


_COLOR_DOT_CACHE: dict[str, QIcon] = {}


def _make_moho_color_dot_icon(color_hex: str) -> QIcon:
    key = color_hex or "#475569"
    cached = _COLOR_DOT_CACHE.get(key)
    if cached is not None:
        return cached
    pm = QPixmap(14, 14)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    fill = QColor(key)
    p.setPen(QPen(QColor("#0F172A"), 1.0))
    p.setBrush(fill)
    p.drawRoundedRect(QRectF(2.5, 2.5, 9.0, 9.0), 2.0, 2.0)
    p.end()
    ic = QIcon(pm)
    _COLOR_DOT_CACHE[key] = ic
    return ic


class LayerPanel(QWidget):
    """Hierarchical layer tree with live thumbnails, grouping, reordering, and lock/vis controls."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._collapsed_ids: set[str] = set()
        self._all_collapsed = False
        self._show_shapes_in_tree = False
        self._type_filter = "all"
        self._thumb_mode = "small"  # "none", "small", "medium", "large"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Panel-local modern studio QSS (adapts cleanly to both Dark and Light theme)
        self.setObjectName("ModernLayerPanel")
        self.apply_theme_styles()

        _LAYER_PRIMARY_BTN_STYLE = (
            "QPushButton { background: #2563EB; border: 1px solid #3B82F6; padding: 0px 12px 0px 6px; margin: 0px; color: #FFFFFF; font-weight: 600; }"
            "QPushButton:hover { background: #1D4ED8; border: 1px solid #60A5FA; }"
            "QPushButton::menu-indicator { subcontrol-origin: padding; subcontrol-position: right center; right: 3px; width: 8px; }"
        )

        # --- Top Studio Header: Blend + Opacity ---
        top_bar = QWidget()
        top_bar.setObjectName("LayerBar")
        top_bar_lay = QVBoxLayout(top_bar)
        top_bar_lay.setContentsMargins(6, 5, 6, 5)
        top_bar_lay.setSpacing(5)

        op_row = QHBoxLayout()
        op_row.setContentsMargins(0, 0, 0, 0)
        op_row.setSpacing(6)
        self._blend_combo = QComboBox()
        self._blend_combo.setObjectName("LayerCombo")
        for bval, blbl in [
            ("normal", "Normal"),
            ("multiply", "Multiply"),
            ("screen", "Screen"),
            ("overlay", "Overlay"),
            ("darken", "Darken"),
            ("lighten", "Lighten"),
            ("add", "Add"),
        ]:
            self._blend_combo.addItem(blbl, bval)
        self._blend_combo.setFixedHeight(23)
        self._blend_combo.setMinimumWidth(86)
        self._blend_combo.setToolTip("Layer Blend Mode")
        self._blend_combo.currentIndexChanged.connect(self._on_blend_changed)
        op_row.addWidget(self._blend_combo)

        self._op_icon_lbl = QLabel()
        self._op_icon_lbl.setFixedSize(14, 14)
        self._op_icon_lbl.setPixmap(make_action_icon("opacity").pixmap(14, 14))
        self._op_icon_lbl.setToolTip("Layer Opacity (0% - 100%)")
        op_row.addWidget(self._op_icon_lbl)

        self._opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self._opacity_slider.setObjectName("LayerOpacitySlider")
        self._opacity_slider.setRange(0, 100)
        self._opacity_slider.setValue(100)
        self._opacity_slider.setToolTip("Layer Opacity (0% - 100%)")
        self._opacity_tx_open = False
        self._opacity_slider.sliderPressed.connect(self._on_opacity_drag_start)
        self._opacity_slider.sliderReleased.connect(self._on_opacity_drag_end)
        self._opacity_slider.valueChanged.connect(self._on_opacity_changed)
        op_row.addWidget(self._opacity_slider, stretch=1)

        self._opacity_spin = QSpinBox()
        self._opacity_spin.setRange(0, 100)
        self._opacity_spin.setSuffix("%")
        self._opacity_spin.setFixedWidth(64)
        self._opacity_spin.setFixedHeight(23)
        self._opacity_spin.setValue(100)
        self._opacity_spin.valueChanged.connect(self._on_opacity_changed)
        op_row.addWidget(self._opacity_spin)
        top_bar_lay.addLayout(op_row)

        # --- Smart Search + Mode + Preview Size ---
        filter_row = QHBoxLayout()
        filter_row.setContentsMargins(0, 0, 0, 0)
        filter_row.setSpacing(4)

        self._search_edit = QLineEdit()
        self._search_edit.setObjectName("LayerSearch")
        self._search_edit.setFixedHeight(23)
        self._search_edit.setPlaceholderText("Search layers...")
        self._search_edit.setClearButtonEnabled(True)
        self._search_edit.textChanged.connect(lambda _t: self.refresh())
        filter_row.addWidget(self._search_edit, 1)

        self._filter_mode_cb = QComboBox()
        self._filter_mode_cb.setObjectName("LayerCombo")
        self._filter_mode_cb.setFixedHeight(23)
        self._filter_mode_cb.setFixedWidth(62)
        self._filter_mode_cb.setToolTip("Search by Name, Tag, or Layer Kind")
        self._filter_mode_cb.addItem("Name", "name")
        self._filter_mode_cb.addItem("Tag", "tag")
        self._filter_mode_cb.addItem("Kind", "kind")
        self._filter_mode_cb.currentIndexChanged.connect(lambda _i: self.refresh())
        filter_row.addWidget(self._filter_mode_cb)

        from src.ui.components.dropdown import DropdownButton

        self._type_filter_btn = DropdownButton(
            "All",
            [
                (tf_lbl, lambda _v=tf_val, _l=tf_lbl: self._set_type_filter(_v, _l))
                for tf_val, tf_lbl in [
                    ("all", "All"),
                    ("bone", "Bones"),
                    ("vector", "Vectors"),
                    ("image", "Images"),
                    ("group", "Groups"),
                    ("filter", "Adjustments"),
                    ("solo", "★ Solo"),
                ]
            ],
        )
        self._type_filter_btn.setToolTip("Filter Layers by Type (ច្រោះតាមប្រភេទ Layer)")
        self._type_filter_btn.setVisible(False)

        self._thumb_btn = DropdownButton(
            "Small",
            [
                (tm_lbl, lambda _m=tm_val, _l=tm_short: self._set_thumb_mode(_m, _l))
                for tm_val, tm_short, tm_lbl in [
                    ("none", "Icons", "Hide Thumbnails (Icons Only)"),
                    ("small", "Small", "Small Preview"),
                    ("medium", "Medium", "Medium Preview"),
                    ("large", "Large", "Large Preview"),
                ]
            ],
        )
        self._thumb_btn.setFixedHeight(23)
        self._thumb_btn.setToolTip("Thumbnail Preview Size (ទំហំរូបភាពតំណាង Layer)")
        filter_row.addWidget(self._thumb_btn)
        top_bar_lay.addLayout(filter_row)

        # --- Quick 1-Click Type Filter Chips ---
        chip_row = QHBoxLayout()
        chip_row.setContentsMargins(0, 0, 0, 0)
        chip_row.setSpacing(2)
        self._type_chips: dict[str, QPushButton] = {}
        for cval, clbl, ctip in [
            ("all", "All", "Show all layers"),
            ("bone", "Bone", "Show Bone rigs"),
            ("vector", "Vec", "Show Vector layers"),
            ("image", "Img", "Show Image layers"),
            ("group", "Grp", "Show Groups"),
            ("solo", "", "Show Solo layers"),
        ]:
            cb = QPushButton(clbl)
            if cval == "solo":
                from src.ui.modern_icons import make_studio_icon
                cb.setIcon(make_studio_icon("star", color="#FBBF24", size=11))
                cb.setIconSize(QSize(11, 11))
                cb.setFixedWidth(22)
            cb.setObjectName("LayerFilterChip")
            cb.setCheckable(True)
            cb.setChecked(cval == "all")
            cb.setFixedHeight(20)
            cb.setToolTip(ctip)
            cb.clicked.connect(lambda _c=False, v=cval, l=clbl: self._set_type_filter(v, l))
            self._type_chips[cval] = cb
            chip_row.addWidget(cb)
        chip_row.addStretch(1)
        self._layer_count_lbl = QLabel("0")
        self._layer_count_lbl.setToolTip("0 layers")
        self._layer_count_lbl.setObjectName("LayerCountBadge")
        chip_row.addWidget(self._layer_count_lbl)
        top_bar_lay.addLayout(chip_row)
        layout.addWidget(top_bar)

        # --- Layer Tree ---
        self._tree = _LayerTreeWidget(self._state)
        self._tree.setObjectName("ModernLayerTree")
        self._tree.setAlternatingRowColors(True)
        self._tree.setIndentation(14)
        self._tree.setHeaderLabels(["", "", "Layer", ""])
        hdr = self._tree.header()
        hdr.setMinimumHeight(25)
        hdr_item = self._tree.headerItem()
        hdr_item.setIcon(0, _make_ill_eye_icon(True))
        hdr_item.setToolTip(0, "Visible")
        hdr_item.setIcon(1, _make_ill_lock_icon(True))
        hdr_item.setToolTip(1, "Locked")
        hdr_item.setIcon(3, _make_moho_color_header_icon())
        hdr_item.setToolTip(3, "Layer Highlight Color")
        self._tree.setIconSize(QSize(32, 24))
        hdr.setStretchLastSection(False)
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self._tree.setColumnWidth(0, 28)
        self._tree.setColumnWidth(1, 26)
        self._tree.setColumnWidth(3, 28)
        self._tree.setTreePosition(2)
        self._tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setMinimumWidth(220)
        self._tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._tree.customContextMenuRequested.connect(self._open_context_menu)
        self._tree.itemSelectionChanged.connect(self._on_selection_changed)
        self._tree.itemClicked.connect(self._on_item_clicked)
        self._tree.itemChanged.connect(self._on_item_changed)
        self._tree.rowDoubleClicked.connect(self._on_row_double_clicked)
        self._tree.inlineEditFinished.connect(self._on_inline_edit_finished)
        self._tree.itemExpanded.connect(self._on_item_expanded)
        self._tree.itemCollapsed.connect(self._on_item_collapsed)
        layout.addWidget(self._tree, 1)

        # --- Sticky Bottom Studio Action Bar ---
        footer = QWidget()
        footer.setObjectName("LayerFooter")
        btn_row = QHBoxLayout(footer)
        btn_row.setContentsMargins(6, 4, 6, 4)
        btn_row.setSpacing(3)

        self._new_layer_btn = QPushButton("")
        self._new_layer_btn.setIcon(make_action_icon("layer_add"))
        self._new_layer_btn.setIconSize(QSize(15, 15))
        self._new_layer_btn.setFixedSize(36, 25)
        self._new_layer_btn.setToolTip("New Layer (Vector, Image, Group, Bone, Switch, Particle, Text...)")
        self._new_layer_btn.setStyleSheet(_LAYER_PRIMARY_BTN_STYLE)
        new_menu = QMenu(self._new_layer_btn)
        new_menu.addAction(make_action_icon("layer_vector"), "Vector", lambda: self._state.add_layer("vector"))
        from src.ui.modern_icons import make_studio_icon
        new_menu.addAction(make_studio_icon("image_file", size=14), "Image", self._add_image_layer_dialog)
        new_menu.addAction(make_action_icon("layer_group"), "Group", lambda: self._state.add_layer("group"))
        new_menu.addAction(make_action_icon("wrap_group"), "Group With Selection (Ctrl+G)", self._wrap_in_group)
        new_menu.addAction(make_action_icon("layer_bone"), "Bone", lambda: self._state.add_layer("bone"))
        new_menu.addAction(make_action_icon("layer_bone"), "Character Rig Template (Hero)...", self._add_character_rig_template)
        new_menu.addAction(make_action_icon("layer_switch"), "Switch", lambda: self._state.add_layer("switch"))
        new_menu.addAction(make_action_icon("layer_switch"), "Frame By Frame", self._add_fbf_layer)
        new_menu.addAction(make_layer_type_icon("particle", expanded=True), "Particle", self._add_particle_layer)
        new_menu.addAction(make_action_icon("dup"), "Note", lambda: self._state.add_layer("vector"))
        new_menu.addAction(make_action_icon("layer_audio"), "Audio", lambda: self.window()._import_audio() if hasattr(self.window(), "_import_audio") else None)
        new_menu.addAction(make_tool_icon(ToolType.AUDIO_VISUALIZER), "Audio Spectrum / Visualizer...", self._add_audio_visualizer_layer)
        new_menu.addAction(make_layer_type_icon("patch"), "Patch", self._create_patch_layer)
        new_menu.addAction(make_tool_icon(ToolType.TEXT), "Text", self._add_text_layer)
        new_menu.addAction(make_layer_type_icon("subtitle"), "Subtitles / CC", lambda: self._state.select_layer(self._state.ensure_subtitle_layer().id))
        new_menu.addAction(make_layer_type_icon("wind"), "Wind Layer (ខ្យល់)", lambda: self._state.add_wind_layer())
        new_menu.addAction(make_action_icon("layer_group"), "2.5D Parallax Background (Depth Layers)", lambda: self._state.add_25d_parallax_background())
        adj_sub = new_menu.addMenu("🎨 Adjustment Layer (Photoshop)")
        for pid, plbl in [
            ("warm_cinema", "Warm Cinema LUT"),
            ("cool_moody", "Cool Moody"),
            ("bw_noir", "B&W High Contrast Noir"),
            ("high_contrast", "Vivid Contrast Pop"),
            ("soft_blur", "Dream Glow & Soft Blur"),
            ("vignette", "Focus Vignette"),
        ]:
            adj_sub.addAction(plbl, lambda p=pid: self._state.add_adjustment_layer(p))
        self._new_layer_btn.setMenu(new_menu)
        btn_row.addWidget(self._new_layer_btn)

        self._footer_icon_btns: list[tuple[QPushButton, str]] = []
        for icon_key, tip, slot in [
            ("wrap_group", "Group With Selection (Ctrl+G)", self._wrap_in_group),
            ("dup", "Duplicate Layer", self._duplicate_selected),
            ("up", "Move Layer Up (Ctrl+])", lambda: self._move_selected(1)),
            ("down", "Move Layer Down (Ctrl+[)", lambda: self._move_selected(-1)),
            ("layer_motion", "Layer Animation Motion Presets (In / Out / Loop)", self._open_layer_motion_dialog),
        ]:
            btn = QPushButton()
            btn.setObjectName("LayerFooterBtn")
            btn.setIcon(make_action_icon(icon_key))
            btn.setIconSize(QSize(15, 15))
            btn.setFixedSize(25, 25)
            btn.setToolTip(tip)
            btn.clicked.connect(slot)
            btn_row.addWidget(btn)
            self._footer_icon_btns.append((btn, icon_key))

        self._shapes_vis_btn = QPushButton()
        self._shapes_vis_btn.setObjectName("LayerFooterBtn")
        self._shapes_vis_btn.setIcon(make_action_icon("layer_shapes"))
        self._shapes_vis_btn.setIconSize(QSize(14, 14))
        self._shapes_vis_btn.setFixedSize(25, 25)
        self._shapes_vis_btn.setCheckable(True)
        self._shapes_vis_btn.setChecked(False)
        self._shapes_vis_btn.setToolTip("Show/Hide Vector <Shapes> in Tree (បង្ហាញ/លាក់ <Shape>)")
        self._shapes_vis_btn.toggled.connect(self._on_toggle_shapes_in_tree)
        btn_row.addWidget(self._shapes_vis_btn)
        self._footer_icon_btns.append((self._shapes_vis_btn, "layer_shapes"))

        more_btn = QPushButton("")
        more_btn.setObjectName("LayerFooterMenuBtn")
        more_btn.setIcon(make_action_icon("layer_more"))
        more_btn.setIconSize(QSize(15, 15))
        more_btn.setFixedSize(30, 25)
        self._more_layer_btn = more_btn
        self._footer_icon_btns.append((more_btn, "layer_more"))
        more_btn.setToolTip("Layer Actions (Color, Solo, Mask, Curver, Physics)")
        more_menu = QMenu(more_btn)
        from src.ui.modern_icons import make_studio_icon
        more_menu.addAction(make_action_icon("fill"), "Set Layer Color...", self._set_layer_color)
        more_menu.addAction(make_studio_icon("star", color="#FBBF24", size=14), "Toggle Solo Layer (S)", lambda: self._state.toggle_layer_solo())
        more_menu.addAction(make_studio_icon("eye", size=14), "Clear All Solo Layers", self.clear_all_solo)
        more_menu.addAction(make_studio_icon("fx_sparkles", size=14), "Auto Remove Image BG (1-Click)", lambda: self._state.remove_image_background())
        more_menu.addSeparator()
        more_menu.addAction(make_studio_icon("arrow_down", size=13), "Expand All Groups", self.expand_all_layers)
        more_menu.addAction(make_studio_icon("arrow_up", size=13), "Collapse All Groups", self.collapse_all_layers)
        more_menu.addSeparator()
        more_menu.addAction(make_action_icon("layer_group"), "Create Clipping Mask (Ctrl+Alt+G)", self._create_clipping_mask)
        more_menu.addAction(make_action_icon("layer_group"), "Set as Mask (Clip Group)", self._set_as_mask)
        more_menu.addAction(make_studio_icon("smooth_curve", size=14), "Create Curver for Layer", self._create_curver_for_layer)
        more_menu.addAction(make_tool_icon(ToolType.TRANSFORM), "Create Grid Mesh (ក្រឡាសំណាញ់)...", self._create_grid_mesh_for_layer)
        more_menu.addAction(make_action_icon("bind"), "Enable Physics Group", self._enable_physics_group)
        more_menu.addSeparator()
        self._hide_thumbs_act = more_menu.addAction("Hide Thumbnails (Icons Only)", self._toggle_hide_thumbnails)
        self._hide_thumbs_act.setCheckable(True)
        self._hide_thumbs_act.setChecked(self._thumb_mode == "none")
        more_btn.setMenu(more_menu)
        btn_row.addWidget(more_btn)

        del_btn = QPushButton()
        del_btn.setIcon(make_action_icon("trash"))
        del_btn.setIconSize(QSize(15, 15))
        del_btn.setFixedSize(25, 25)
        del_btn.setStyleSheet(
            "QPushButton { background: transparent; border: 1px solid transparent; padding: 0px; }"
            "QPushButton:hover { background: rgba(239, 68, 68, 0.22); border: 1px solid rgba(239, 68, 68, 0.55); }"
        )
        del_btn.setToolTip("Delete Layer (Del)")
        del_btn.clicked.connect(self._delete_selected)
        btn_row.addStretch(1)
        btn_row.addWidget(del_btn)
        self._footer_icon_btns.append((del_btn, "trash"))
        layout.addWidget(footer)

        self._state.document_changed.connect(self.refresh)
        self._state.selection_changed.connect(self._sync_selection)
        self._state.selection_changed.connect(self._sync_opacity_controls)
        self._state.frame_changed.connect(lambda _f: self._sync_opacity_controls())
        self._state.frame_changed.connect(self._on_frame_layer_order_sync)
        self._last_layer_order_sig: tuple = ()
        from PySide6.QtCore import QTimer
        self._refresh_timer = QTimer(self)
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.setInterval(220)
        self._refresh_timer.timeout.connect(self.refresh)
        self._state.scene_dirty.connect(self._schedule_refresh)
        self._state.scene_dirty.connect(self._sync_opacity_controls)
        from PySide6.QtGui import QKeySequence, QShortcut
        grp_sc = QShortcut(QKeySequence("Ctrl+G"), self)
        grp_sc.setContext(Qt.ShortcutContext.WindowShortcut)
        grp_sc.activated.connect(self._wrap_in_group)
        up_sc = QShortcut(QKeySequence("Ctrl+]"), self)
        up_sc.setContext(Qt.ShortcutContext.WindowShortcut)
        up_sc.activated.connect(lambda: self._move_selected(1))
        dn_sc = QShortcut(QKeySequence("Ctrl+["), self)
        dn_sc.setContext(Qt.ShortcutContext.WindowShortcut)
        dn_sc.activated.connect(lambda: self._move_selected(-1))
        clip_sc = QShortcut(QKeySequence("Ctrl+Alt+G"), self)
        clip_sc.setContext(Qt.ShortcutContext.WindowShortcut)
        clip_sc.activated.connect(self._create_clipping_mask)
        del_sc = QShortcut(QKeySequence(Qt.Key.Key_Delete), self._tree)
        del_sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        del_sc.activated.connect(self._delete_selected)
        self._in_tree_sel = False
        self._renaming_layer_id: str | None = None
        self.refresh()

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        bg = "#F8FAFC" if light else "#14171D"
        bar = "#E8ECF1" if light else "#1C2029"
        alt = "#F1F5F9" if light else "#161A22"
        bdr = "#CBD5E1" if light else "#282E3A"
        row_bdr = "#E2E8F0" if light else "#1C212B"
        in_bg = "#FFFFFF" if light else "#11141A"
        in_bdr = "#CBD5E1" if light else "#2A313F"
        fg = "#0F172A" if light else "#E2E8F0"
        muted = "#475569" if light else "#94A3B8"
        chip_bg = "#FFFFFF" if light else "#151922"
        chip_hov = "#E2E8F0" if light else "#232A37"
        self.setStyleSheet(
            f"""
            QWidget#ModernLayerPanel {{ background-color: {bg}; }}
            QWidget#LayerBar {{ background-color: {bar}; border-bottom: 1px solid {bdr}; }}
            QWidget#LayerFooter {{ background-color: {bar}; border-top: 1px solid {bdr}; }}
            QLineEdit#LayerSearch {{ background-color: {in_bg}; border: 1px solid {in_bdr}; color: {fg}; padding: 2px 8px; font-size: 11px; }}
            QLineEdit#LayerSearch:focus {{ border: 1px solid #3B82F6; }}
            QComboBox#LayerCombo {{ background-color: {in_bg}; border: 1px solid {in_bdr}; color: {fg}; padding: 1px 6px; font-size: 11px; }}
            QComboBox#LayerCombo:hover {{ border-color: #3B82F6; }}
            QSlider#LayerOpacitySlider::groove:horizontal {{ height: 4px; background: {in_bdr}; }}
            QSlider#LayerOpacitySlider::sub-page:horizontal {{ background: #3B82F6; }}
            QSlider#LayerOpacitySlider::handle:horizontal {{ width: 10px; height: 12px; margin: -4px 0px; background: #F8FAFC; border: 1px solid #3B82F6; }}
            QPushButton#LayerFilterChip {{ background-color: {chip_bg}; border: 1px solid {bdr}; color: {muted}; padding: 1px 4px; font-size: 10px; font-weight: 600; }}
            QPushButton#LayerFilterChip:hover {{ background-color: {chip_hov}; color: {fg}; }}
            QPushButton#LayerFilterChip:checked {{ background-color: #2563EB; border: 1px solid #3B82F6; color: #FFFFFF; }}
            QPushButton#LayerFooterBtn {{ background: transparent; border: 1px solid transparent; padding: 0px; margin: 0px; color: {fg}; }}
            QPushButton#LayerFooterBtn:hover {{ background: {chip_hov}; border: 1px solid {bdr}; }}
            QPushButton#LayerFooterBtn:checked {{ background: #2563EB; border: 1px solid #60A5FA; color: #FFFFFF; }}
            QPushButton#LayerFooterMenuBtn {{ background: transparent; border: 1px solid transparent; padding: 0px 12px 0px 4px; margin: 0px; color: {fg}; }}
            QPushButton#LayerFooterMenuBtn:hover {{ background: {chip_hov}; border: 1px solid {bdr}; }}
            QPushButton#LayerFooterMenuBtn::menu-indicator {{ subcontrol-origin: padding; subcontrol-position: right center; right: 2px; width: 9px; }}
            QLabel#LayerCountBadge {{ color: {muted}; font-size: 10px; font-weight: 600; padding: 0px 3px; }}
            QTreeWidget#ModernLayerTree {{ background-color: {bg}; border: none; outline: none; alternate-background-color: {alt}; font-size: 11px; }}
            QTreeWidget#ModernLayerTree::item {{ min-height: 28px; padding: 2px 2px; border-bottom: 1px solid {row_bdr}; color: {fg}; }}
            QTreeWidget#ModernLayerTree::item:hover {{ background-color: rgba(148, 163, 184, 0.14); }}
            QTreeWidget#ModernLayerTree::item:selected, QTreeWidget#ModernLayerTree::item:selected:active, QTreeWidget#ModernLayerTree::item:selected:!active {{ background-color: #2563EB; color: #FFFFFF; border-left: none; border-bottom: 1px solid #3B82F6; }}
            QTreeWidget#ModernLayerTree QHeaderView::section {{ background-color: {bar}; color: {muted}; border: none; border-bottom: 1px solid {bdr}; padding: 3px 4px; font-size: 10px; font-weight: 600; }}
            """
        )

    def refresh_icons(self) -> None:
        from src.ui.modern_icons import make_studio_icon
        if hasattr(self, "_footer_icon_btns"):
            for btn, key in self._footer_icon_btns:
                btn.setIcon(make_action_icon(key))
        if hasattr(self, "_tree"):
            hi = self._tree.headerItem()
            hi.setIcon(0, _make_ill_eye_icon(True))
            hi.setIcon(1, _make_ill_lock_icon(True))
            hi.setIcon(3, make_studio_icon("color_tag", size=14))
        if hasattr(self, "_type_chips") and "solo" in self._type_chips:
            self._type_chips["solo"].setIcon(make_studio_icon("star", color="#F59E0B", size=11))
        if hasattr(self, "_new_layer_btn"):
            self._new_layer_btn.setIcon(make_action_icon("layer_add"))
        if hasattr(self, "_tree"):
            self.refresh()

    def _position_header_search(self) -> None:
        return

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)

    def _schedule_refresh(self) -> None:
        if getattr(self._state, "is_interacting", False):
            return
        if self._tree.state() == QAbstractItemView.State.EditingState:
            return
        # Skip expensive full tree rebuild on high-layer-count rigs unless path/layer structure changed
        if len(self._state.doc.layers) > 0 and self._tree.topLevelItemCount() == len(self._state.doc.layers):
            def _count_nodes(ls):
                return sum(1 + _count_nodes(l.children) for l in ls)
            if _count_nodes(self._state.doc.layers) > 25:
                return
        self._refresh_timer.start()

    def _sync_opacity_controls(self) -> None:
        if getattr(self._state, "is_interacting", False):
            return
        layer = self._state.get_selected_layer()
        enabled = layer is not None
        self._blend_combo.setEnabled(enabled)
        self._opacity_slider.setEnabled(enabled)
        self._opacity_spin.setEnabled(enabled)
        if layer is None:
            return
        from src.core.interpolation.evaluator import evaluate_track

        tr = layer.tracks.get("opacity")
        op_val = float(evaluate_track(tr, float(self._state.current_frame))) if tr is not None else 1.0
        pct = max(0, min(100, int(round(op_val * 100.0))))
        self._opacity_slider.blockSignals(True)
        self._opacity_spin.blockSignals(True)
        self._opacity_slider.setValue(pct)
        self._opacity_spin.setValue(pct)
        self._opacity_slider.blockSignals(False)
        self._opacity_spin.blockSignals(False)
        b_idx = self._blend_combo.findData(getattr(layer, "blend_mode", "normal"))
        if b_idx >= 0:
            self._blend_combo.blockSignals(True)
            self._blend_combo.setCurrentIndex(b_idx)
            self._blend_combo.blockSignals(False)

    def _on_opacity_drag_start(self) -> None:
        if not self._opacity_tx_open and self._state.get_selected_layer() is not None:
            self._opacity_tx_open = bool(self._state.begin_undo_transaction("Change Layer Opacity"))

    def _on_opacity_drag_end(self) -> None:
        if self._opacity_tx_open:
            self._opacity_tx_open = False
            self._state.commit_undo_transaction()

    def _on_blend_changed(self, idx: int) -> None:
        layer = self._state.get_selected_layer()
        if layer is None:
            return
        new_mode = str(self._blend_combo.itemData(idx) or "normal")
        if getattr(layer, "blend_mode", "normal") == new_mode:
            return
        own_tx = self._state.begin_undo_transaction("Change Layer Blend Mode")
        layer.blend_mode = new_mode
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()

    def _on_opacity_changed(self, pct: int) -> None:
        layer = self._state.get_selected_layer()
        if layer is None:
            return
        pct = max(0, min(100, int(pct)))
        self._opacity_slider.blockSignals(True)
        self._opacity_spin.blockSignals(True)
        self._opacity_slider.setValue(pct)
        self._opacity_spin.setValue(pct)
        self._opacity_slider.blockSignals(False)
        self._opacity_spin.blockSignals(False)
        val = pct / 100.0
        own_tx = False if self._opacity_tx_open else self._state.begin_undo_transaction("Change Layer Opacity")
        tr = layer.tracks.get("opacity")
        if tr is not None:
            f = self._state.current_frame
            if f > 0 or tr.keyframes:
                tr.set_keyframe(f, val)
            else:
                tr.default_value = val
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()

    def _ordered_layers(self, container: object, layers: list[Layer], frame: float) -> list[Layer]:
        track = getattr(container, "layer_order_track", None)
        if track is not None and track.keyframes:
            from src.core.interpolation.evaluator import evaluate_track
            order_str = str(evaluate_track(track, frame))
            if order_str:
                by_id = {c.id: c for c in layers}
                ordered = [by_id[cid] for cid in order_str.split(",") if cid in by_id]
                for c in layers:
                    if c not in ordered:
                        ordered.append(c)
                return ordered
        return layers

    def _layer_order_signature(self, frame: float) -> tuple:
        doc = self._state.doc
        has_any = bool(getattr(doc, "layer_order_track", None) and doc.layer_order_track.keyframes)
        sigs: list = []
        def _walk(items: list[Layer]) -> None:
            nonlocal has_any
            for it in items:
                trk = getattr(it, "layer_order_track", None)
                if trk is not None and trk.keyframes:
                    has_any = True
                    sigs.append((it.id, tuple(c.id for c in self._ordered_layers(it, it.children, frame))))
                if getattr(it, "children", None):
                    _walk(it.children)
        _walk(doc.layers)
        if not has_any:
            return ()
        root_sig = tuple(c.id for c in self._ordered_layers(doc, doc.layers, frame))
        return (root_sig, tuple(sigs))

    def _on_frame_layer_order_sync(self, f: int) -> None:
        sig = self._layer_order_signature(float(f))
        if sig != getattr(self, "_last_layer_order_sig", ()):
            self.refresh()

    def refresh(self) -> None:
        if getattr(self._state, "is_interacting", False):
            self._refresh_timer.start()
            return
        self._tree.blockSignals(True)
        self._tree.clear()
        doc = self._state.doc
        frame = float(self._state.current_frame)
        self._last_layer_order_sig = self._layer_order_signature(frame)

        def _add_items(
            layers: list[Layer],
            parent_item: QTreeWidgetItem | None,
            owner_bone_layer: BoneLayer | None = None,
            parent_locked: bool = False,
            active_switch_id: str | None = None,
        ) -> None:
            for layer in reversed(layers):
                display_name = layer.name
                tip_text = layer.name
                if owner_bone_layer is not None and layer.bound_bone_id:
                    owner_bones = {b.id: b for b in owner_bone_layer.bones}
                    bone = owner_bones.get(layer.bound_bone_id)
                    if bone is not None:
                        parent_bone = owner_bones.get(bone.parent_id) if bone.parent_id else None
                        if parent_bone is not None:
                            display_name = f"{layer.name}  [{bone.name} ← {parent_bone.name}]"
                            tip_text = f"{layer.name}\nBound to Bone: {bone.name} (from {parent_bone.name})"
                        else:
                            display_name = f"{layer.name}  [{bone.name}]"
                            tip_text = f"{layer.name}\nBound to Bone: {bone.name} (Root)"

                if layer.mask_mode in ("mask", "mask_invisible"):
                    display_name = f"{display_name} [Mask]"
                elif layer.mask_mode in ("hide_all", "reveal_all"):
                    display_name = f"{display_name} [Clip]"
                from src.engine.rendering import has_layer_style_fx
                if has_layer_style_fx(layer):
                    display_name = f"{display_name} [fx]"

                eff_locked = layer.locked or parent_locked
                is_exp = layer.id not in self._collapsed_ids
                is_solo = bool(getattr(layer, "solo", False))
                if is_solo:
                    display_name = f"★ [SOLO] {display_name}"
                item = QTreeWidgetItem(["", "", display_name, ""])
                item.setIcon(0, _make_ill_eye_icon(layer.visible))
                item.setToolTip(0, "Toggle Visibility")
                item.setIcon(1, _make_ill_lock_icon(eff_locked))
                item.setToolTip(1, "Toggle Lock" if not parent_locked else "Locked by Parent")
                from src.core.model.layers import AudioVisualizerLayer, FilterLayer, LightLayer, ParticleLayer, ReferenceLayer, WindLayer
                is_warp = isinstance(layer, VectorLayer) and (
                    bool(getattr(layer, "curver_enabled", False)) or bool(getattr(layer, "mesh_enabled", False))
                )
                use_fast_ico = (self._thumb_mode == "none") or is_warp or isinstance(
                    layer, (GroupLayer, BoneLayer, SwitchLayer, ParticleLayer, ReferenceLayer, AudioVisualizerLayer, FilterLayer, LightLayer, WindLayer)
                )
                thumb_dims = {"small": (32, 24), "medium": (48, 34), "large": (72, 50)}.get(self._thumb_mode, (32, 24))
                is_masked = getattr(layer, "mask_mode", "none") != "none"
                is_ref = isinstance(layer, ReferenceLayer)
                is_fbf = "fbf" in layer.name.lower() or "frame-by-frame" in layer.name.lower()
                ico_col2 = (
                    make_layer_type_icon(
                        "warp" if is_warp else layer.layer_type.value,
                        expanded=is_exp,
                        locked=eff_locked,
                        masked=is_masked,
                        is_ref=is_ref,
                        is_fbf=is_fbf,
                    )
                    if use_fast_ico
                    else _render_layer_thumbnail(layer, doc.width, doc.height, frame, tw=thumb_dims[0], th=thumb_dims[1])
                )
                is_inactive_sw = (active_switch_id is not None and layer.id != active_switch_id)
                if is_inactive_sw:
                    pm_dim = ico_col2.pixmap(24, 24)
                    faded = QPixmap(pm_dim.size())
                    faded.setDevicePixelRatio(pm_dim.devicePixelRatio())
                    faded.fill(Qt.GlobalColor.transparent)
                    fp = QPainter(faded)
                    fp.setOpacity(0.45)
                    fp.drawPixmap(0, 0, pm_dim)
                    fp.end()
                    ico_col2 = QIcon(faded)
                    item.setForeground(2, QColor(156, 163, 175, 128))
                item.setIcon(2, ico_col2)
                flags_info: list[str] = []
                if getattr(layer, "dont_render", False):
                    flags_info.append("NO-EXPORT")
                    f_it = item.font(2)
                    f_it.setItalic(True)
                    item.setFont(2, f_it)
                if getattr(layer, "hide_in_editing", False):
                    flags_info.append("EDIT-HIDDEN")
                if getattr(layer, "immune_to_camera", False):
                    flags_info.append("CAM-LOCK")
                if getattr(layer, "immune_to_dof", False):
                    flags_info.append("DOF-IMMUNE")
                if getattr(layer, "ignored_by_layer_selector", False):
                    flags_info.append("CLICK-THROUGH")
                if not getattr(layer, "show_layer_effects", True):
                    flags_info.append("FX-OFF")
                if getattr(layer, "sort_layers_by_depth", False):
                    flags_info.append("Z-SORT")
                if isinstance(layer, VectorLayer) and not getattr(layer, "antialiasing", True):
                    flags_info.append("NO-AA")
                if not getattr(layer, "show_masking", True):
                    flags_info.append("NO-MASK")
                if isinstance(layer, VectorLayer) and not getattr(layer, "show_brushes", True):
                    flags_info.append("NO-BRUSH")
                if isinstance(layer, VectorLayer) and not getattr(layer, "show_shape_effects", True):
                    flags_info.append("NO-SFX")
                if isinstance(layer, VectorLayer) and getattr(layer, "gap_filling", False):
                    flags_info.append("GAP-FILL")
                flag_txt = f" [{', '.join(flags_info)}]" if flags_info else ""
                item.setToolTip(2, f"{tip_text} ({layer.layer_type.value.title()}){flag_txt}")
                item.setIcon(3, _make_moho_color_dot_icon(layer.label_color))
                item.setToolTip(3, "Click to Highlight Layer Color")
                item.setData(0, Qt.ItemDataRole.UserRole, layer.id)
                item.setData(0, Qt.ItemDataRole.UserRole + 2, (layer.layer_type.value, eff_locked))
                item.setData(0, Qt.ItemDataRole.UserRole + 6, layer.label_color or "")
                if getattr(layer, "solo", False):
                    c_solo = QColor("#F59E0B")
                    c_solo.setAlpha(65)
                    for col_i in range(4):
                        item.setBackground(col_i, c_solo)
                elif layer.label_color:
                    c_bg = QColor(layer.label_color)
                    c_bg.setAlpha(75)
                    for col_i in range(4):
                        item.setBackground(col_i, c_bg)
                filt = self._search_edit.text().strip().lower() if hasattr(self, "_search_edit") else ""
                fmode = str(self._filter_mode_cb.currentData() or "name") if hasattr(self, "_filter_mode_cb") else "name"
                should_hide = False
                if filt:
                    if fmode == "tag":
                        tags_str = " ".join(getattr(layer, "tags", [])).lower()
                        if filt not in tags_str:
                            should_hide = True
                    elif fmode == "kind":
                        if filt not in layer.layer_type.value.lower():
                            should_hide = True
                    elif filt not in layer.name.lower():
                        should_hide = True
                if not should_hide and self._type_filter == "solo":
                    def _has_solo_desc(l_obj: Layer) -> bool:
                        for ch in getattr(l_obj, "children", []):
                            if getattr(ch, "solo", False) or _has_solo_desc(ch):
                                return True
                        return False
                    if not getattr(layer, "solo", False) and not _has_solo_desc(layer):
                        should_hide = True
                elif not should_hide and self._type_filter != "all" and layer.layer_type.value != self._type_filter:
                    def _has_matching_desc(l_obj: Layer) -> bool:
                        for ch in getattr(l_obj, "children", []):
                            if ch.layer_type.value == self._type_filter or _has_matching_desc(ch):
                                return True
                        return False
                    if not _has_matching_desc(layer):
                        should_hide = True
                if parent_item is None:
                    self._tree.addTopLevelItem(item)
                else:
                    parent_item.addChild(item)
                if should_hide:
                    item.setHidden(True)
                if isinstance(layer, VectorLayer) and layer.paths and self._show_shapes_in_tree and not use_fast_ico:
                    for p_idx in range(len(layer.paths) - 1, -1, -1):
                        vp = layer.paths[p_idx]
                        p_sel = (self._state.selected_layer_id == layer.id and self._state.selected_path_idx == p_idx)
                        p_item = QTreeWidgetItem(["", "", f"<{vp.name}>", ""])
                        p_item.setIcon(0, _make_ill_eye_icon(layer.visible))
                        p_item.setIcon(1, _make_ill_lock_icon(eff_locked))
                        p_item.setIcon(2, make_action_icon("layer_vector") if (self._thumb_mode == "none" or len(layer.paths) > 12) else _render_path_thumbnail(vp))
                        p_item.setIcon(3, _make_ill_target_icon(p_sel))
                        p_item.setData(0, Qt.ItemDataRole.UserRole + 3, (layer.id, p_idx))
                        p_item.setToolTip(2, f"Path: <{vp.name}>")
                        if filt and filt not in vp.name.lower() and filt not in layer.name.lower():
                            p_item.setHidden(True)
                        item.addChild(p_item)
                next_bone_owner = layer if isinstance(layer, BoneLayer) else owner_bone_layer
                sw_act: str | None = None
                if isinstance(layer, SwitchLayer):
                    from src.core.interpolation.evaluator import evaluate_track
                    sw_act = str(evaluate_track(layer.active_child_track, float(frame)) or "")
                    if not sw_act and layer.children:
                        sw_act = layer.children[0].id
                _add_items(self._ordered_layers(layer, layer.children, frame), item, next_bone_owner, parent_locked=eff_locked, active_switch_id=sw_act)
                item.setExpanded(is_exp)

        _add_items(self._ordered_layers(doc, doc.layers, frame), None)
        srt_indices: list[int] = []
        other_audio: list[tuple[int, object]] = []
        for a_idx, tr in enumerate(doc.audio_tracks):
            if str(getattr(tr, "id", "")).startswith("srt_"):
                srt_indices.append(a_idx)
            else:
                other_audio.append((a_idx, tr))
        if srt_indices:
            any_unmuted = any(float(getattr(doc.audio_tracks[i], "volume", 1.0)) > 0.0 for i in srt_indices)
            s_item = QTreeWidgetItem(["", "", f"SRT Voices ({len(srt_indices)} clips) [Audio: voice]", ""])
            s_item.setIcon(0, _make_ill_eye_icon(any_unmuted))
            s_item.setToolTip(0, "Mute / Unmute All SRT Voices")
            s_item.setIcon(1, _make_ill_lock_icon(False))
            s_item.setIcon(2, make_action_icon("volume"))
            s_item.setToolTip(2, f"{len(srt_indices)} SRT generated voice clips (grouped)")
            s_item.setData(0, Qt.ItemDataRole.UserRole + 5, "srt_group")
            self._tree.addTopLevelItem(s_item)
        for a_idx, tr in other_audio:
            cat = str(getattr(tr, "category", "voice") or "voice")
            unmuted = float(getattr(tr, "volume", 1.0)) > 0.0
            a_item = QTreeWidgetItem(["", "", f"{tr.name} [Audio: {cat}]", ""])
            a_item.setIcon(0, _make_ill_eye_icon(unmuted))
            a_item.setToolTip(0, "Mute / Unmute Audio")
            a_item.setIcon(1, _make_ill_lock_icon(False))
            a_item.setIcon(2, make_action_icon("volume"))
            a_item.setToolTip(2, f"Audio Layer ({cat}) • {tr.file_path} @ frame {tr.start_frame}")
            a_item.setData(0, Qt.ItemDataRole.UserRole + 4, a_idx)
            self._tree.addTopLevelItem(a_item)
        self._tree.blockSignals(False)
        self._sync_selection()
        if hasattr(self, "_layer_count_lbl"):
            def _cnt(items: list[Layer]) -> int:
                return sum(1 + _cnt(getattr(c, "children", [])) for c in items)
            n_tot = _cnt(doc.layers)
            self._layer_count_lbl.setText(f"{n_tot}")
            self._layer_count_lbl.setToolTip(f"{n_tot} layer{'s' if n_tot != 1 else ''}")
        self._tree.viewport().update()

    def _open_layer_motion_dialog(self) -> None:
        from src.ui.dialogs.text_styles_dialog import TextStylesDialog
        sel = self._state.get_selected_layer()
        init_tab = 0 if getattr(getattr(sel, "layer_type", None), "value", "") == "text" else 1
        TextStylesDialog(self._state, sel, self.window(), initial_tab=init_tab).exec()

    def _on_toggle_shapes_in_tree(self, checked: bool) -> None:
        self._show_shapes_in_tree = bool(checked)
        self.refresh()

    def _set_type_filter(self, val: str, lbl: str) -> None:
        self._type_filter = val
        self._type_filter_btn.set_label(lbl)
        if hasattr(self, "_type_chips"):
            for k, btn in self._type_chips.items():
                btn.setChecked(k == val)
        self.refresh()

    def _toggle_hide_thumbnails(self) -> None:
        if self._thumb_mode == "none":
            self._set_thumb_mode("small", "Small")
        else:
            self._set_thumb_mode("none", "Icons")

    def _set_thumb_mode(self, mode: str, short_lbl: str) -> None:
        self._thumb_mode = mode
        self._thumb_btn.set_label(short_lbl)
        if hasattr(self, "_hide_thumbs_act"):
            self._hide_thumbs_act.setChecked(mode == "none")
        sz_map = {
            "none": QSize(20, 20),
            "small": QSize(32, 24),
            "medium": QSize(48, 34),
            "large": QSize(72, 50),
        }
        self._tree.setIconSize(sz_map.get(mode, QSize(32, 24)))
        self.refresh()

    def _update_folder_icon(self, item: QTreeWidgetItem, expanded: bool) -> None:
        meta = item.data(0, Qt.ItemDataRole.UserRole + 2)
        if not isinstance(meta, tuple) or len(meta) != 2:
            return
        kind, eff_locked = meta
        if kind == "bones_folder":
            item.setIcon(2, make_layer_type_icon("bone", expanded=expanded, locked=eff_locked))

    def _on_item_expanded(self, item: QTreeWidgetItem) -> None:
        lid = item.data(0, Qt.ItemDataRole.UserRole)
        if lid:
            self._collapsed_ids.discard(lid)
        self._update_folder_icon(item, True)

    def _on_item_collapsed(self, item: QTreeWidgetItem) -> None:
        lid = item.data(0, Qt.ItemDataRole.UserRole)
        if lid:
            self._collapsed_ids.add(lid)
        self._update_folder_icon(item, False)

    def expand_all_layers(self) -> None:
        """Expand every group/bone/switch folder in the Layer Tree."""
        self._collapsed_ids.clear()
        self._all_collapsed = False
        self.refresh()

    def collapse_all_layers(self) -> None:
        """Collapse every folder that has child layers for quick scene overview."""
        def _collect(items: list[Layer]) -> None:
            for lyr in items:
                ch = getattr(lyr, "children", None)
                if ch:
                    self._collapsed_ids.add(lyr.id)
                    _collect(ch)

        self._collapsed_ids.clear()
        _collect(self._state.doc.layers)
        self._all_collapsed = True
        self.refresh()

    def clear_all_solo(self) -> int:
        """Turn off Solo flag on every layer in the active document."""
        cleared = 0
        own_tx = self._state.begin_undo_transaction("Clear All Solo")
        def _walk(items: list[Layer]) -> None:
            nonlocal cleared
            for lyr in items:
                if getattr(lyr, "solo", False):
                    lyr.solo = False
                    cleared += 1
                ch = getattr(lyr, "children", None)
                if ch:
                    _walk(ch)

        _walk(self._state.doc.layers)
        if own_tx:
            self._state.commit_undo_transaction()
        if cleared > 0:
            self._state.scene_dirty.emit()
        self.refresh()
        return cleared

    def _sync_selection(self) -> None:
        target_id = self._state.selected_layer_id
        target_bone_id = self._state.selected_bone_id
        self._pending_scroll_item = None
        self._tree.blockSignals(True)
        self._select_recursive(self._tree.invisibleRootItem(), target_id, target_bone_id)
        self._tree.blockSignals(False)
        scroll_tgt = getattr(self, "_pending_scroll_item", None)
        if scroll_tgt is not None:
            from PySide6.QtCore import QTimer
            self._tree.scrollToItem(scroll_tgt)
            QTimer.singleShot(0, self, lambda it=scroll_tgt: self._safe_scroll_to_item(it))

    def _safe_scroll_to_item(self, item: QTreeWidgetItem) -> None:
        from shiboken6 import isValid
        if not isValid(self) or not isValid(self._tree):
            return
        try:
            if item.treeWidget() is self._tree:
                self._tree.scrollToItem(item)
        except RuntimeError:
            pass

    def _select_recursive(
        self, parent: QTreeWidgetItem, target_id: str | None, target_bone_id: str | None = None
    ) -> None:
        from PySide6.QtCore import QItemSelectionModel

        target_path_idx = self._state.selected_path_idx
        raw_ids = list(self._state.selected_layer_ids or [])
        if target_id and target_id not in raw_ids:
            target_ids = {target_id}
        else:
            target_ids = set(raw_ids or ([target_id] if target_id else []))
        in_tree_sel = getattr(self, "_in_tree_sel", False)
        for i in range(parent.childCount()):
            child = parent.child(i)
            bone_pair = child.data(0, Qt.ItemDataRole.UserRole + 1)
            path_pair = child.data(0, Qt.ItemDataRole.UserRole + 3)
            layer_id = child.data(0, Qt.ItemDataRole.UserRole)
            if isinstance(path_pair, tuple) and len(path_pair) == 2:
                is_p_sel = (path_pair == (target_id, target_path_idx))
                child.setIcon(3, _make_ill_target_icon(is_p_sel))
                if not in_tree_sel:
                    if is_p_sel:
                        anc = child.parent()
                        while anc is not None:
                            anc_lid = anc.data(0, Qt.ItemDataRole.UserRole)
                            if anc_lid:
                                self._collapsed_ids.discard(anc_lid)
                            if not anc.isExpanded():
                                anc.setExpanded(True)
                            anc = anc.parent()
                        child.setSelected(True)
                        self._tree.setCurrentItem(child, 0, QItemSelectionModel.SelectionFlag.NoUpdate)
                        self._pending_scroll_item = child
            elif layer_id is not None:
                in_sel_layers = (layer_id in target_ids)
                is_active_layer = (layer_id == target_id)
                has_selected_shape_child = (
                    target_path_idx is not None
                    and is_active_layer
                    and any(
                        not child.child(ci).isHidden()
                        and child.child(ci).data(0, Qt.ItemDataRole.UserRole + 3) == (target_id, target_path_idx)
                        for ci in range(child.childCount())
                    )
                )
                is_l_sel = in_sel_layers and not has_selected_shape_child
                fnt = child.font(2)
                fnt.setBold(in_sel_layers)
                child.setFont(2, fnt)
                if not child.data(0, Qt.ItemDataRole.UserRole + 6):
                    child.setIcon(3, _make_ill_target_icon(in_sel_layers))
                if not in_tree_sel:
                    if is_active_layer:
                        anc = child.parent()
                        while anc is not None:
                            anc_lid = anc.data(0, Qt.ItemDataRole.UserRole)
                            if anc_lid:
                                self._collapsed_ids.discard(anc_lid)
                            if not anc.isExpanded():
                                anc.setExpanded(True)
                            anc = anc.parent()
                    child.setSelected(is_l_sel)
                    if is_active_layer and is_l_sel:
                        self._tree.setCurrentItem(child, 0, QItemSelectionModel.SelectionFlag.NoUpdate)
                        self._pending_scroll_item = child
            if target_bone_id and bone_pair == (target_id, target_bone_id) and not in_tree_sel:
                self._tree.setCurrentItem(child, 0, QItemSelectionModel.SelectionFlag.ClearAndSelect)
            self._select_recursive(child, target_id, target_bone_id)

    def _on_selection_changed(self) -> None:
        item = self._tree.currentItem()
        if item is None:
            return
        self._in_tree_sel = True
        try:
            bone_pair = item.data(0, Qt.ItemDataRole.UserRole + 1)
            if isinstance(bone_pair, tuple) and len(bone_pair) == 2:
                bl_id, bone_id = bone_pair
                self._state.select_layer(bl_id)
                self._state.select_bone(bone_id)
                return
            path_pair = item.data(0, Qt.ItemDataRole.UserRole + 3)
            if isinstance(path_pair, tuple) and len(path_pair) == 2:
                lid, p_idx = path_pair
                self._state.selected_path_idx = p_idx
                self._state.selected_path_indices = [p_idx]
                self._state._shape_tree_picked = (lid, p_idx)
                self._state.select_layer(lid)
                self._in_tree_sel = False
                self._sync_selection()
                return
            layer_id = item.data(0, Qt.ItemDataRole.UserRole)
            if layer_id is not None:
                self._state.selected_path_idx = None
                self._state.selected_path_indices = []
                multi_ids = self._selected_layer_ids()
                if len(multi_ids) > 1:
                    self._state.selected_layer_id = layer_id
                    self._state.selected_layer_ids = multi_ids
                    self._state.selection_changed.emit()
                else:
                    self._state.select_layer(layer_id)
        finally:
            self._in_tree_sel = False

    def _on_item_clicked(self, item: QTreeWidgetItem, column: int) -> None:
        if item.data(0, Qt.ItemDataRole.UserRole + 5) == "srt_group":
            if column == 0:
                srt_tracks = [tr for tr in self._state.doc.audio_tracks if str(getattr(tr, "id", "")).startswith("srt_")]
                if srt_tracks:
                    own_tx = self._state.begin_undo_transaction("Toggle SRT Voices Mute")
                    any_unmuted = any(float(getattr(tr, "volume", 1.0)) > 0.0 for tr in srt_tracks)
                    new_vol = 0.0 if any_unmuted else 1.0
                    for tr in srt_tracks:
                        tr.volume = new_vol
                    if own_tx:
                        self._state.commit_undo_transaction()
                    item.setIcon(0, _make_ill_eye_icon(new_vol > 0.0))
                    self._state.scene_dirty.emit()
            return
        a_idx = item.data(0, Qt.ItemDataRole.UserRole + 4)
        if isinstance(a_idx, int) and 0 <= a_idx < len(self._state.doc.audio_tracks):
            if column == 0:
                own_tx = self._state.begin_undo_transaction("Toggle Audio Mute")
                tr = self._state.doc.audio_tracks[a_idx]
                tr.volume = 0.0 if float(getattr(tr, "volume", 1.0)) > 0.0 else 1.0
                if own_tx:
                    self._state.commit_undo_transaction()
                item.setIcon(0, _make_ill_eye_icon(tr.volume > 0.0))
                self._state.scene_dirty.emit()
            return
        layer_id = item.data(0, Qt.ItemDataRole.UserRole)
        path_pair = item.data(0, Qt.ItemDataRole.UserRole + 3)
        if layer_id is None and isinstance(path_pair, tuple):
            layer_id = path_pair[0]
        if layer_id is None:
            return
        layer = self._state.doc.find_layer(layer_id)
        if layer is None:
            return
        if column == 0:
            if QApplication.keyboardModifiers() & Qt.KeyboardModifier.AltModifier:
                self._state.toggle_layer_solo(layer.id)
                return
            own_tx = self._state.begin_undo_transaction("Toggle Layer Visibility")
            layer.visible = not layer.visible
            if own_tx:
                self._state.commit_undo_transaction()
            ico = _make_ill_eye_icon(layer.visible)
            item.setIcon(0, ico)
            for i in range(item.childCount()):
                ch = item.child(i)
                if ch.data(0, Qt.ItemDataRole.UserRole + 3) is not None:
                    ch.setIcon(0, ico)
            self._state.scene_dirty.emit()
        elif column == 1:
            own_tx = self._state.begin_undo_transaction("Toggle Layer Lock")
            layer.locked = not layer.locked
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()
            self.refresh()
        elif column == 3:
            if isinstance(path_pair, tuple):
                self._state.selected_path_idx = path_pair[1]
                self._state.selected_path_indices = [path_pair[1]]
                self._state._shape_tree_picked = (layer_id, path_pair[1])
                self._state.select_layer(layer_id)
                self._sync_selection()
            else:
                self._open_label_color_menu(layer)

    def _open_label_color_menu(self, layer: Layer) -> None:
        menu = QMenu(self)
        cur = (layer.label_color or "").lower()
        for name, hex_col in MOHO_LABEL_COLORS:
            act = menu.addAction(name)
            act.setCheckable(True)
            act.setChecked(cur == hex_col.lower())
            if hex_col:
                act.setIcon(_make_moho_color_dot_icon(hex_col))
            act.triggered.connect(lambda _c=False, lyr=layer, hc=hex_col: self._set_layer_label_color(lyr, hc))
            if name == "Plain":
                menu.addSeparator()
        menu.addSeparator()
        menu.addAction("Custom Color...", lambda: self._pick_layer_color_for(layer))
        menu.exec(QCursor.pos())

    def _set_layer_label_color(self, layer: Layer, hex_col: str) -> None:
        own_tx = self._state.begin_undo_transaction("Set Layer Label Color")
        layer.label_color = hex_col
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()
        self.refresh()

    def _pick_layer_color_for(self, layer: Layer) -> None:
        col = QColorDialog.getColor(QColor(layer.label_color or "#29B6F6"), self, "Pick Layer Color")
        if col.isValid():
            self._set_layer_label_color(layer, col.name())

    def _on_item_changed(self, item: QTreeWidgetItem, column: int) -> None:
        layer_id = item.data(0, Qt.ItemDataRole.UserRole)
        layer = self._state.doc.find_layer(layer_id)
        if layer is None:
            return
        if column == 2 and self._renaming_layer_id == layer_id:
            self._renaming_layer_id = None
            new_name = item.text(2).strip()
            if new_name and new_name != layer.name:
                own_tx = self._state.begin_undo_transaction("Rename Layer")
                layer.name = new_name
                if own_tx:
                    self._state.commit_undo_transaction()
                self._state.document_changed.emit()
            else:
                self.refresh()

    def _find_parent_list(self, layer_id: str) -> tuple[list[Layer], int] | None:
        def _search(lst: list[Layer]) -> tuple[list[Layer], int] | None:
            for idx, lyr in enumerate(lst):
                if lyr.id == layer_id:
                    return (lst, idx)
                res = _search(lyr.children)
                if res is not None:
                    return res
            return None

        return _search(self._state.doc.layers)

    def _selected_layer_ids(self) -> list[str]:
        seen: set[str] = set()
        out: list[str] = []
        for it in self._tree.selectedItems():
            lid = it.data(0, Qt.ItemDataRole.UserRole)
            if lid and lid not in seen:
                seen.add(lid)
                out.append(lid)
        if not out and self._state.selected_layer_id:
            out.append(self._state.selected_layer_id)
        return out

    def _add_image_layer_dialog(self) -> None:
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(
            self, "Add Image Layer", "", "Images (*.png *.jpg *.jpeg *.webp *.bmp);;All Files (*.*)"
        )
        if path:
            self._state.import_media_file(path)

    def _move_selected(self, direction: int) -> None:
        ids = self._selected_layer_ids()
        if not ids:
            return
        if len(ids) > 1:
            found0 = self._find_parent_list(ids[0])
            if found0:
                lst, _ = found0
                id_set = set(ids)
                indices = [i for i, l in enumerate(lst) if l.id in id_set]
                if indices:
                    if direction > 0 and max(indices) + 1 < len(lst):
                        own_tx = self._state.begin_undo_transaction("Move Layers Up")
                        for i in reversed(indices):
                            lst[i], lst[i + 1] = lst[i + 1], lst[i]
                        if own_tx:
                            self._state.commit_undo_transaction()
                        self._state.document_changed.emit()
                        self._state.scene_dirty.emit()
                    elif direction < 0 and min(indices) - 1 >= 0:
                        own_tx = self._state.begin_undo_transaction("Move Layers Down")
                        for i in indices:
                            lst[i], lst[i - 1] = lst[i - 1], lst[i]
                        if own_tx:
                            self._state.commit_undo_transaction()
                        self._state.document_changed.emit()
                        self._state.scene_dirty.emit()
                    return
        if not self._state.selected_layer_id:
            return
        found = self._find_parent_list(self._state.selected_layer_id)
        if not found:
            return
        lst, idx = found
        new_idx = idx + direction
        if 0 <= new_idx < len(lst):
            own_tx = self._state.begin_undo_transaction("Move Layer Up" if direction > 0 else "Move Layer Down")
            prev_ids = [c.id for c in lst]
            lst[idx], lst[new_idx] = lst[new_idx], lst[idx]
            container = self._state.doc if lst is self._state.doc.layers else next(
                (top for top in self._state.doc.layers if getattr(top, "children", None) is lst), None
            )
            if container is not None:
                self._state.record_layer_order_change(container, prev_ids, lst)
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.document_changed.emit()
            self._state.scene_dirty.emit()

    def _add_character_rig_template(self) -> None:
        from PySide6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "Character Rig Template", "Character Name:", text="Hero")
        if ok and name.strip():
            self._state.create_character_rig_template(name.strip())

    def _wrap_in_group(self) -> None:
        ids = self._selected_layer_ids()
        if not ids:
            return
        if len(ids) > 1:
            found0 = self._find_parent_list(ids[0])
            if not found0:
                return
            lst0, idx0 = found0
            picked: list[Layer] = []
            id_set = set(ids)
            own_tx = self._state.begin_undo_transaction(f"Group {len(ids)} Layers")
            def _pop_selected(items: list[Layer]) -> None:
                i = len(items) - 1
                while i >= 0:
                    if items[i].id in id_set:
                        picked.insert(0, items.pop(i))
                    else:
                        if getattr(items[i], "children", None):
                            _pop_selected(items[i].children)
                    i -= 1
            _pop_selected(self._state.doc.layers)
            if not picked:
                if own_tx:
                    self._state.commit_undo_transaction()
                return
            grp = GroupLayer(name=f"Group ({len(picked)} layers)", children=picked)
            insert_at = min(idx0, len(lst0))
            lst0.insert(insert_at, grp)
            self._state.selected_layer_id = grp.id
            self._state.selected_layer_ids = [grp.id]
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.document_changed.emit()
            self._state.selection_changed.emit()
            self._state.scene_dirty.emit()
            return
        if not self._state.selected_layer_id:
            return
        found = self._find_parent_list(self._state.selected_layer_id)
        if not found:
            return
        own_tx = self._state.begin_undo_transaction("Group Layer")
        lst, idx = found
        target = lst[idx]
        grp = GroupLayer(name=f"Group ({target.name})", children=[target])
        lst[idx] = grp
        self._state.selected_layer_id = grp.id
        self._state.selected_layer_ids = [grp.id]
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.document_changed.emit()
        self._state.selection_changed.emit()
        self._state.scene_dirty.emit()

    def _duplicate_selected(self) -> None:
        ids = self._selected_layer_ids()
        if not ids:
            if self._state.selected_layer_id:
                ids = [self._state.selected_layer_id]
            else:
                return
        if len(ids) == 1:
            self._state.duplicate_layer(ids[0], select_new=True)
            return
        own_tx = self._state.begin_undo_transaction(f"Duplicate {len(ids)} Layers")
        new_ids: list[str] = []
        for lid in ids:
            dup = self._state.duplicate_layer(lid, select_new=False)
            if dup is not None:
                new_ids.append(dup.id)
        if new_ids:
            self._state.selected_layer_id = new_ids[-1]
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.document_changed.emit()
        self._state.selection_changed.emit()
        self._state.scene_dirty.emit()

    def _delete_selected(self) -> None:
        ids = self._selected_layer_ids()
        if len(ids) > 1:
            id_set = set(ids)
            own_tx = self._state.begin_undo_transaction(f"Delete {len(ids)} Layers")
            def _del_walk(items: list[Layer]) -> bool:
                changed = False
                i = len(items) - 1
                while i >= 0:
                    if items[i].id in id_set:
                        items.pop(i)
                        changed = True
                    elif getattr(items[i], "children", None):
                        if _del_walk(items[i].children):
                            changed = True
                    i -= 1
                return changed
            deleted = _del_walk(self._state.doc.layers)
            if own_tx:
                self._state.commit_undo_transaction()
            if deleted:
                fallback_id = self._state.doc.layers[-1].id if self._state.doc.layers else None
                self._state.selected_layer_id = fallback_id
                self._state.selected_layer_ids = [fallback_id] if fallback_id else []
                self._state.selected_bone_id = None
                self._state.selected_bone_ids = []
                self._state.selected_path_idx = None
                self._state.selected_path_indices = []
                self._state.document_changed.emit()
                self._state.selection_changed.emit()
                self._state.scene_dirty.emit()
            return
        self._state.delete_selected_object()

    def _create_clipping_mask(self) -> None:
        """Photoshop-style 1-click Clipping Mask: clip selected layer into the layer directly below it."""
        layer = self._state.get_selected_layer()
        if layer is None:
            return
        found = self._find_parent_list(layer.id)
        if not found:
            return
        lst, idx = found
        if idx <= 0:
            return
        below = lst[idx - 1]
        own_tx = self._state.begin_undo_transaction(f"Create Clipping Mask: {layer.name}")

        def _find_parent_container(items: list[Layer], target_id: str) -> Layer | None:
            for it in items:
                if any(c.id == target_id for c in it.children):
                    return it
                res = _find_parent_container(it.children, target_id)
                if res is not None:
                    return res
            return None

        parent = _find_parent_container(self._state.doc.layers, layer.id)
        if parent is not None and isinstance(parent, (GroupLayer, BoneLayer)) and idx == 1:
            if not isinstance(below, (GroupLayer, BoneLayer)):
                below.mask_mode = "mask"
            if not isinstance(layer, (GroupLayer, BoneLayer)):
                layer.mask_mode = "none"
            parent.mask_mode = "hide_all"
        else:
            if not isinstance(below, (GroupLayer, BoneLayer)):
                below.mask_mode = "mask"
            if not isinstance(layer, (GroupLayer, BoneLayer)):
                layer.mask_mode = "none"
            grp = GroupLayer(name=f"{below.name} (Clipped)", mask_mode="hide_all", children=[below, layer])
            del lst[idx - 1 : idx + 1]
            lst.insert(idx - 1, grp)
        self._state.selected_layer_id = layer.id
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.document_changed.emit()
        self._state.selection_changed.emit()
        self._state.scene_dirty.emit()

    def _set_as_mask(self) -> None:
        layer = self._state.get_selected_layer()
        if layer is None:
            return
        own_tx = self._state.begin_undo_transaction(f"Set as Mask: {layer.name}")
        if isinstance(layer, (GroupLayer, BoneLayer)):
            layer.mask_mode = "hide_all"
        else:
            layer.mask_mode = "mask"
            # Also enable Hide All on parent GroupLayer/BoneLayer if inside one
            def _find_parent(items: list[Layer], target_id: str) -> Layer | None:
                for it in items:
                    if any(c.id == target_id for c in it.children):
                        return it
                    res = _find_parent(it.children, target_id)
                    if res is not None:
                        return res
                return None
            parent = _find_parent(self._state.doc.layers, layer.id)
            if parent is not None:
                parent.mask_mode = "hide_all"
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()

    def _clear_mask(self) -> None:
        layer = self._state.get_selected_layer()
        if layer is None:
            return
        own_tx = self._state.begin_undo_transaction(f"Clear Mask: {layer.name}")
        layer.mask_mode = "none"
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()

    def _create_curver_for_layer(self) -> None:
        layer = self._state.get_selected_layer()
        if layer is None:
            return
        from src.core.interpolation.evaluator import evaluate_layer_transform
        from PySide6.QtCore import QPointF, QRectF
        from PySide6.QtGui import QTransform
        from src.core.math.vec2 import Vec2
        from src.core.model.shapes import VectorPath, VectorPoint
        from src.core.model.types import ShapeStyle
        from src.ui.components.layer_tree import estimate_layer_rect
        found = self._find_parent_list(layer.id)
        if not found:
            return
        lst, idx = found
        cf = float(self._state.current_frame)
        ltf = evaluate_layer_transform(layer, cf)
        lrect = estimate_layer_rect(layer, cf)
        if isinstance(layer, ImageLayer) and getattr(layer, "crop_rect", None) is not None and lrect is not None:
            u0, v0, u1, v1 = layer.crop_rect
            lrect = QRectF(u0 * lrect.width(), v0 * lrect.height(), max(4.0, (u1 - u0) * lrect.width()), max(4.0, (v1 - v0) * lrect.height()))
        if lrect is not None:
            qt = QTransform()
            qt.translate(float(ltf.x) + float(layer.origin_x), float(ltf.y) + float(layer.origin_y))
            qt.rotate(float(ltf.rotation))
            qt.scale(float(ltf.scale_x), float(ltf.scale_y))
            qt.translate(-float(layer.origin_x), -float(layer.origin_y))
            mapped_r = qt.mapRect(lrect)
            x0, x1 = float(mapped_r.left()), float(mapped_r.right())
            y0, y1 = float(mapped_r.top()), float(mapped_r.bottom())
        else:
            x0, x1 = float(ltf.x) - 120.0, float(ltf.x) + 120.0
            y0, y1 = float(ltf.y), float(ltf.y)
        bw, bh = abs(x1 - x0), abs(y1 - y0)
        cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
        if bh > bw:
            pts = [VectorPoint(Vec2(cx, y0 + (y1 - y0) * (k / 3.0))) for k in range(4)]
        else:
            pts = [VectorPoint(Vec2(x0 + (x1 - x0) * (k / 3.0), cy)) for k in range(4)]
        curver = VectorLayer(
            name=f"Curver ({layer.name})",
            curver_enabled=True,
            compressible_curver=True,
            curver_width=max(140.0, (bw if bh > bw else bh) * 1.15),
            bound_bone_id=getattr(layer, "bound_bone_id", None),
            paths=[
                VectorPath(
                    name="CurverSpline",
                    closed=False,
                    style=ShapeStyle(fill_enabled=False, stroke_color="#E040FB", stroke_width=3.0),
                    points=pts,
                )
            ],
        )
        layer.curver_layer_id = curver.id
        own_tx = self._state.begin_undo_transaction(f"Create Curver: {layer.name}")
        grp = GroupLayer(name=f"Curver Group ({layer.name})", children=[layer, curver])
        lst[idx] = grp
        self._state.selected_layer_id = curver.id
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()

    def _create_quad_mesh_for_layer(self) -> None:
        layer = self._state.get_selected_layer()
        if layer is None:
            return
        from src.core.rigging.mesh import create_auto_quad_mesh_for_layer
        found = self._find_parent_list(layer.id)
        if not found:
            return
        lst, idx = found
        own_tx = self._state.begin_undo_transaction(f"Create Quad Mesh: {layer.name}")
        mesh_layer = create_auto_quad_mesh_for_layer(layer)
        layer.mesh_layer_id = mesh_layer.id
        grp = GroupLayer(name=f"Mesh Group ({layer.name})", children=[layer, mesh_layer])
        lst[idx] = grp
        self._state.selected_layer_id = mesh_layer.id
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()

    def _create_grid_mesh_for_layer(self, cols: int | None = None, rows: int | None = None) -> None:
        layer = self._state.get_selected_layer()
        if layer is None or isinstance(layer, BoneLayer):
            return
        if cols is None or rows is None:
            txt, ok = QInputDialog.getText(
                self,
                "Smart Warp Grid Mesh (ក្រឡាសំណាញ់)",
                "Grid size (Columns x Rows, ឧ. 4x4 ឬ 6x6):",
                text="4x4",
            )
            if not ok:
                return
            try:
                parts = txt.strip().lower().split("x")
                cols = max(1, min(16, int(parts[0])))
                rows = max(1, min(16, int(parts[1])))
            except Exception:
                cols, rows = 4, 4
        from src.core.rigging.mesh import create_grid_mesh_for_layer
        found = self._find_parent_list(layer.id)
        if not found:
            return
        lst, idx = found
        own_tx = self._state.begin_undo_transaction(f"Create Grid Mesh: {layer.name}")
        mesh_layer = create_grid_mesh_for_layer(layer, cols=cols, rows=rows)
        layer.mesh_layer_id = mesh_layer.id
        grp = GroupLayer(
            name=f"Mesh Group ({layer.name})",
            children=[layer, mesh_layer],
            bound_bone_id=layer.bound_bone_id,
            origin_x=layer.origin_x,
            origin_y=layer.origin_y,
        )
        # Transfer layer's world placement onto the Mesh Group so Image & Mesh align 100% at (0,0)
        for k, dv in (("x", 0.0), ("y", 0.0), ("rotation", 0.0), ("scale_x", 1.0), ("scale_y", 1.0)):
            if k in layer.tracks and k in grp.tracks:
                grp.tracks[k].default_value = layer.tracks[k].default_value
                grp.tracks[k].keyframes = list(layer.tracks[k].keyframes)
                layer.tracks[k].default_value = dv
                layer.tracks[k].keyframes = []
        layer.bound_bone_id = None
        layer.origin_x = 0.0
        layer.origin_y = 0.0
        lst[idx] = grp
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.select_layer(mesh_layer.id)
        self._state.set_tool(ToolType.TRANSFORM_POINTS)
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()

    def _enable_physics_group(self) -> None:
        layer = self._state.get_selected_layer()
        if layer is None:
            return
        own_tx = self._state.begin_undo_transaction(f"Toggle Physics Group: {layer.name}")
        if isinstance(layer, GroupLayer):
            layer.physics_enabled = not layer.physics_enabled
        else:
            layer.physics_mode = "dynamic"
            found = self._find_parent_list(layer.id)
            if found:
                lst, idx = found
                grp = GroupLayer(name=f"Physics ({layer.name})", physics_enabled=True, children=[layer])
                lst[idx] = grp
                self._state.selected_layer_id = grp.id
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()

    def _add_audio_visualizer_layer(self) -> None:
        from src.core.model.layers import AudioVisualizerLayer
        from src.ui.dialogs.audio_visualizer_dialog import AudioVisualizerDialog
        lyr = self._state.add_layer("audio_visualizer")
        if isinstance(lyr, AudioVisualizerLayer):
            AudioVisualizerDialog(self._state, lyr, self).exec()

    def _add_particle_layer(self) -> None:
        from src.core.model.layers import ParticleLayer
        own_tx = self._state.begin_undo_transaction("Add Particle Layer")
        p = ParticleLayer(name="🌧️ Rain Particles", particle_preset="rain")
        self._state.doc.layers.append(p)
        self._state.selected_layer_id = p.id
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()

    def _set_layer_color(self) -> None:
        lyr = self._state.get_selected_layer()
        if lyr is None:
            return
        col = QColorDialog.getColor(QColor(lyr.label_color or "#29B6F6"), self, "Pick Layer Color")
        if col.isValid():
            self._set_layer_label_color(lyr, col.name())

    def _toggle_animated_layer_order(self) -> None:
        lyr = self._state.get_selected_layer()
        if lyr is None:
            return
        own_tx = self._state.begin_undo_transaction("Toggle Animated Layer Order")
        lyr.animated_layer_order = not lyr.animated_layer_order
        if lyr.animated_layer_order and lyr.children:
            from src.core.model.types import InterpolationType
            lyr.layer_order_track.set_keyframe(0, ",".join(c.id for c in lyr.children), InterpolationType.STEP)
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.document_changed.emit()

    def _create_patch_layer(self) -> None:
        from src.core.model.layers import PatchLayer
        src = self._state.get_selected_layer()
        if src is None or isinstance(src, PatchLayer):
            return
        own_tx = self._state.begin_undo_transaction(f"Create Patch Layer: {src.name}")
        patch = PatchLayer(
            name=f"🩹 Patch: {src.name}",
            target_layer_id=src.id,
            bound_bone_id=src.bound_bone_id,
        )
        self._state.doc.layers.append(patch)
        self._state.selected_layer_id = patch.id
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.document_changed.emit()

    def _create_reference_layer(self) -> None:
        self._state.convert_to_smart_object()

    def _add_fbf_layer(self) -> None:
        from src.core.model.layers import SwitchLayer, VectorLayer
        from src.core.model.types import InterpolationType, ToolType
        own_tx = self._state.begin_undo_transaction("Add Frame-by-Frame Layer")
        sw = SwitchLayer(name="🎞️ FBF Drawing")
        f0 = VectorLayer(name="Frame 0")
        sw.children.append(f0)
        sw.active_child_track.default_value = f0.id
        sw.active_child_track.set_keyframe(0, f0.id, InterpolationType.STEP)
        self._state.doc.layers.append(sw)
        self._state.selected_layer_id = sw.id
        self._state.onion_skin = True
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.set_tool(ToolType.BRUSH)
        self._state.document_changed.emit()

    def _add_text_layer(self) -> None:
        from src.core.model.layers import TextLayer
        own_tx = self._state.begin_undo_transaction("Add Text Layer")
        t = TextLayer(name="🔤 Khmer Text", text="សួស្តី! រីករាយថ្ងៃនេះ")
        t.tracks["x"].default_value = self._state.doc.width * 0.25
        t.tracks["y"].default_value = self._state.doc.height * 0.22
        t.typing_start_frame = self._state.current_frame
        self._state.doc.layers.append(t)
        self._state.selected_layer_id = t.id
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()

    def _open_switch_window(self) -> None:
        win = self.window()
        if win is not None and hasattr(win, "_open_switch_window"):
            win._open_switch_window()
        else:
            from src.ui.dialogs.switch_selection_dialog import SwitchSelectionDialog
            SwitchSelectionDialog(self._state, self).show()

    def _start_inline_rename(self, item: QTreeWidgetItem, layer: Layer) -> None:
        self._renaming_layer_id = layer.id
        self._tree.blockSignals(True)
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable)
        item.setText(2, layer.name)
        self._tree.blockSignals(False)
        self._tree.editItem(item, 2)

    def _on_inline_edit_finished(self) -> None:
        if self._renaming_layer_id is not None:
            self._renaming_layer_id = None
            self.refresh()

    def _on_row_double_clicked(self, item: QTreeWidgetItem, col: int, pos: QPoint) -> None:
        layer_id = item.data(0, Qt.ItemDataRole.UserRole)
        layer = self._state.doc.find_layer(layer_id)
        if layer is None:
            return
        if col in (2, 3):
            from src.ui.dialogs.layer_settings_dialog import LayerSettingsDialog
            LayerSettingsDialog(self._state, layer, self).exec()

    def _rename_layer_by_id(self, layer_id: str) -> None:
        layer = self._state.doc.find_layer(layer_id)
        if layer is None:
            return
        from PySide6.QtWidgets import QTreeWidgetItemIterator
        it = QTreeWidgetItemIterator(self._tree)
        while it.value():
            item = it.value()
            if item.data(0, Qt.ItemDataRole.UserRole) == layer_id:
                self._start_inline_rename(item, layer)
                return
            it += 1

    def _on_rename_item(self, item: QTreeWidgetItem, _col: int) -> None:
        layer_id = item.data(0, Qt.ItemDataRole.UserRole)
        layer = self._state.doc.find_layer(layer_id)
        if layer is None:
            return
        self._start_inline_rename(item, layer)

    def _open_unlimited_svg_dialog(self, layer: ImageLayer) -> None:
        from src.ui.dialogs.unlimited_svg_dialog import UnlimitedSvgDialog

        UnlimitedSvgDialog(self._state, self.window() or self, image_layer=layer).exec()

    def _open_quick_settings(self, layer: Layer) -> None:
        from src.ui.dialogs.layer_settings_dialog import LayerSettingsDialog
        LayerSettingsDialog(self._state, layer, self).exec()

    def _open_quick_settings_popup(self, layer: Layer) -> None:
        from src.ui.dialogs.layer_settings.quick_settings import QuickSettingsDialog
        QuickSettingsDialog(self._state, layer, self).exec()

    def _switch_layer_child(self, sw: SwitchLayer, child_id: str) -> None:
        from src.core.model.types import InterpolationType
        own_tx = self._state.begin_undo_transaction(f"Switch Pose: {sw.name}")
        if self._state.current_frame == 0:
            sw.active_child_track.default_value = child_id
        elif not sw.active_child_track.keyframes and sw.active_child_track.default_value:
            sw.active_child_track.set_keyframe(0, sw.active_child_track.default_value, InterpolationType.STEP)
        sw.active_child_track.set_keyframe(self._state.current_frame, child_id, InterpolationType.STEP)
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()
        self.refresh()

    def _rename_mouth_sublayers(self, sw: SwitchLayer) -> None:
        names = ["closed", "small", "open", "wide"]
        self._state.begin_undo_transaction("Rename Mouth Shapes")
        for idx, ch in enumerate(sw.children):
            ch.name = names[idx] if idx < len(names) else f"mouth_{idx + 1}"
        self._state.commit_undo_transaction()
        self._state.document_changed.emit()
        self.refresh()

    def _auto_lipsync_switch_layer(self, sw: SwitchLayer) -> None:
        from src.ui.dialogs.switch_selection_dialog import AutoLipSyncDialog
        AutoLipSyncDialog(self._state, sw, self).exec()

    def _select_child_layers(self, parent: Layer) -> None:
        if not parent.children:
            return
        ids = [c.id for c in parent.children]
        self._state.selected_layer_ids = ids
        self._state.selected_layer_id = ids[-1]
        self._state.selection_changed.emit()

    def _add_layer_tags(self, layer: Layer) -> None:
        txt, ok = QInputDialog.getText(self, "Add Tags", "Comma-separated tags:", text=", ".join(getattr(layer, "tags", [])))
        if ok:
            new_tags = [t.strip() for t in txt.split(",") if t.strip()]
            cur = list(getattr(layer, "tags", []))
            for t in new_tags:
                if t not in cur:
                    cur.append(t)
            own_tx = self._state.begin_undo_transaction("Add Layer Tags")
            layer.tags = cur
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.document_changed.emit()

    def _remove_layer_tags(self, layer: Layer) -> None:
        cur = list(getattr(layer, "tags", []))
        if not cur:
            return
        txt, ok = QInputDialog.getText(self, "Remove Tags", f"Existing: {', '.join(cur)}\nTags to remove (empty = clear all):")
        if ok:
            own_tx = self._state.begin_undo_transaction("Remove Layer Tags")
            if not txt.strip():
                layer.tags = []
            else:
                rem = {t.strip() for t in txt.split(",") if t.strip()}
                layer.tags = [t for t in cur if t not in rem]
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.document_changed.emit()

    def _open_context_menu(self, pos: QPoint) -> None:
        from src.core.interpolation.evaluator import evaluate_track
        from src.ui.modern_icons import make_studio_icon
        menu = QMenu(self)
        layer = self._state.get_selected_layer()
        if layer is not None:
            menu.addAction(make_layer_fx_icon("tab_general", 16), "Layer Settings...", lambda l=layer: self._open_quick_settings(l))
            menu.addAction(make_layer_fx_icon("tab_fx", 16), "Quick Settings...", lambda l=layer: self._open_quick_settings_popup(l))
            menu.addAction(make_tool_icon(ToolType.TEXT), "Rename Layer", lambda lid=layer.id: self._rename_layer_by_id(lid))
            if isinstance(layer, ImageLayer):
                menu.addAction(
                    make_action_icon("layer_vector"),
                    "✨ Convert Image to Vector (Unlimited-SVG)...",
                    lambda l=layer: self._open_unlimited_svg_dialog(l),
                )
            menu.addSeparator()

            if layer.children:
                sel_child_menu = menu.addMenu(make_action_icon("layer_group"), "Select Child Layers")
                sel_child_menu.addAction(make_action_icon("layer_group"), "Select All Children", lambda l=layer: self._select_child_layers(l))
                sel_child_menu.addSeparator()
                for ch in layer.children:
                    sel_child_menu.addAction(ch.name, lambda _c=False, cid=ch.id: self._state.select_layer(cid))

            if isinstance(layer, SwitchLayer) and layer.children:
                menu.addAction(
                    make_action_icon("auto_lip_sync"),
                    "🎤 Auto Lip-Sync from Audio (WAV/MP3)...",
                    lambda _c=False, sw=layer: self._auto_lipsync_switch_layer(sw),
                )
                menu.addAction(
                    make_tool_icon(ToolType.TEXT),
                    "🏷️ Rename Mouth Shapes (closed / small / open / wide)",
                    lambda _c=False, sw=layer: self._rename_mouth_sublayers(sw),
                )
                menu.addSeparator()
                active_id = str(evaluate_track(layer.active_child_track, float(self._state.current_frame)))
                for ch in layer.children:
                    act = menu.addAction(ch.name)
                    act.setCheckable(True)
                    act.setChecked(ch.id == active_id)
                    act.triggered.connect(lambda _c=False, sw=layer, cid=ch.id: self._switch_layer_child(sw, cid))

            menu.addSeparator()
            blend_menu = menu.addMenu(make_layer_fx_icon("tab_fx", 16), "Blend Mode")
            cur_blend = getattr(layer, "blend_mode", "normal")
            for bval, blbl in [("normal", "Normal"), ("multiply", "Multiply"), ("screen", "Screen"), ("overlay", "Overlay"), ("add", "Add")]:
                act = blend_menu.addAction(blbl)
                act.setCheckable(True)
                act.setChecked(cur_blend == bval)
                act.triggered.connect(lambda _c=False, l=layer, bv=bval: self._set_layer_blend_mode(l, bv))

            menu.addAction(make_action_icon("fill"), "Add Tags...", lambda l=layer: self._add_layer_tags(l))
            menu.addAction(make_action_icon("del"), "Remove Tags...", lambda l=layer: self._remove_layer_tags(l))
            menu.addSeparator()

        menu.addAction(make_action_icon("wrap_group"), "Group With Selection", self._wrap_in_group)
        if isinstance(layer, GroupLayer):
            menu.addAction(make_action_icon("layer_switch"), "Convert to Switch Layer (បម្លែងជា Switch / ដូរមាត់)", lambda lid=layer.id: self._state.convert_group_to_switch(lid))
        if layer is not None and not any(l.id == layer.id for l in self._state.doc.layers):
            menu.addAction(make_action_icon("up"), "Move Out of Folder (យកចេញពី Folder)", lambda lid=layer.id: self._state.move_layer_into(lid, None))
        menu.addAction(make_action_icon("dup"), "Duplicate Layer", self._duplicate_selected)
        if layer is not None:
            menu.addAction(make_layer_fx_icon("tab_fx", 16), "Save as Motion Template...", lambda l=layer: self._save_layer_as_template(l))
        tpl_menu = menu.addMenu(make_action_icon("layer_group"), "Insert Motion Template")
        from src.core.serialization.template_library import list_layer_templates
        tpls = list_layer_templates()
        if tpls:
            for tname, tpath in tpls:
                tpl_menu.addAction(tname, lambda _=False, tp=tpath: self._insert_layer_template(tp))
        else:
            empty_act = tpl_menu.addAction("(No saved templates yet)")
            empty_act.setEnabled(False)
        menu.addAction(make_layer_type_icon("reference"), "Convert to Smart Object (Linked)", self._create_reference_layer)
        from src.core.model.layers import ReferenceLayer
        if isinstance(self._state.get_selected_layer(), ReferenceLayer):
            menu.addAction(make_tool_icon(ToolType.FREEHAND), "Edit Smart Object Source", lambda: self._state.edit_smart_object_source())
        menu.addAction(make_action_icon("del"), "Delete Layer", self._delete_selected)

        more = menu.addMenu(make_layer_fx_icon("tab_fx", 16), "More Layer Actions")
        if isinstance(layer, BoneLayer):
            more.addAction("Edit Character Details & Bones...", lambda bl=layer: self._open_character_editor(bl))
        else:
            if isinstance(layer, GroupLayer):
                more.addAction(make_action_icon("layer_switch"), "Convert to Switch", lambda lid=layer.id: self._state.convert_group_to_switch(lid))
                more.addAction(make_action_icon("layer_bone"), "Convert to Bone", lambda lid=layer.id: self._state.convert_group_to_bone(lid))
            def _collect_bone_layers(items: list[Layer]) -> list[BoneLayer]:
                res: list[BoneLayer] = []
                for it in items:
                    if isinstance(it, BoneLayer):
                        res.append(it)
                    if it.children:
                        res.extend(_collect_bone_layers(it.children))
                return res

            bone_layers = _collect_bone_layers(self._state.doc.layers)
            if bone_layers and layer is not None:
                bind_menu = more.addMenu(make_action_icon("bind"), "Bind to Bone (ភ្ជាប់ទៅឆ្អឹង)")
                owner_bl = bone_layers[0]
                for bl in bone_layers:
                    for b in bl.bones:
                        if layer.bound_bone_id == b.id:
                            owner_bl = bl
                        act = bind_menu.addAction(f"{bl.name} → {b.name}")
                        act.setCheckable(True)
                        act.setChecked(layer.bound_bone_id == b.id)
                        act.triggered.connect(lambda _c=False, lid=layer.id, blid=bl.id, bid=b.id: self._state.bind_layer_to_specific_bone(lid, blid, bid))
                if layer.bound_bone_id:
                    bind_menu.addSeparator()
                    bind_menu.addAction("Unbind from Bone (ផ្តាច់ពីឆ្អឹង)", lambda lid=layer.id, blid=owner_bl.id: self._state.bind_layer_to_specific_bone(lid, blid, None))
                more.addAction(make_action_icon("bind"), "Auto Flexi-Bind to Bones", self._state.auto_bind_selected_layer)
        more.addSeparator()
        more.addAction(make_tool_icon(ToolType.TEXT), "Rename...", lambda: self._tree.currentItem() and self._on_rename_item(self._tree.currentItem(), 0))
        if layer is not None:
            more.addAction(make_studio_icon("reset", size=14), "Reset Layer Transform", self._state.reset_selected_layer_transform)
        more.addAction(make_action_icon("fill"), "Set Layer Color...", self._set_layer_color)
        more.addAction(make_action_icon("layer_switch"), "Switch Selection Window (Lip-Sync)...", self._open_switch_window)
        more.addSeparator()
        more.addAction(make_action_icon("layer_group"), "Create Clipping Mask (Ctrl+Alt+G)", self._create_clipping_mask)
        more.addAction(make_action_icon("layer_group"), "Set as Mask (Clip Group)", self._set_as_mask)
        more.addAction(make_action_icon("del"), "Clear Mask", self._clear_mask)
        more.addSeparator()
        more.addAction(make_studio_icon("smooth_curve", size=14), "Create Curver for Layer", self._create_curver_for_layer)
        more.addAction(make_tool_icon(ToolType.TRANSFORM), "Create Grid Mesh (ក្រឡាសំណាញ់)...", self._create_grid_mesh_for_layer)
        more.addAction(make_tool_icon(ToolType.TRANSFORM), "Create Quad Mesh (True Perspective)", self._create_quad_mesh_for_layer)
        more.addAction(make_action_icon("bind"), "Enable Physics Group", self._enable_physics_group)
        more.addAction(make_action_icon("up"), "Toggle Animated Layer Order", self._toggle_animated_layer_order)
        more.addSeparator()
        more.addAction(make_action_icon("up"), "Move Up (Ctrl+])", lambda: self._move_selected(1))
        more.addAction(make_action_icon("down"), "Move Down (Ctrl+[)", lambda: self._move_selected(-1))

        menu.exec(self._tree.viewport().mapToGlobal(pos))

    def _set_layer_blend_mode(self, layer: Layer, mode: str) -> None:
        if getattr(layer, "blend_mode", "normal") == mode:
            return
        own_tx = self._state.begin_undo_transaction("Change Layer Blend Mode")
        layer.blend_mode = mode
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()
        self._sync_opacity_controls()

    def _open_character_editor(self, bone_layer: BoneLayer) -> None:
        from src.ui.dialogs.character_editor_dialog import CharacterEditorDialog

        dlg = CharacterEditorDialog(bone_layer, self._state, self)
        dlg.exec()

    def _save_layer_as_template(self, layer: Layer) -> None:
        from src.core.serialization.template_library import save_layer_template

        name, ok = QInputDialog.getText(
            self,
            "Save Motion Template",
            "Template name (ឈ្មោះ Template សម្រាប់ទាញប្រើឡើងវិញ):",
            text=layer.name,
        )
        if not ok or not name.strip():
            return
        save_layer_template(layer, name.strip())

    def _insert_layer_template(self, template_path) -> None:
        from src.core.serialization.template_library import load_layer_template

        lyr = load_layer_template(template_path)
        self._state.begin_undo_transaction(f"Insert Template: {lyr.name}")
        self._state.doc.layers.append(lyr)
        self._state.commit_undo_transaction()
        self._state.select_layer(lyr.id)
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()
