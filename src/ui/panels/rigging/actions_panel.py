from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QVBoxLayout,
    QWidget,
)
from src.ui.components.spinner import MathSpinBox as QSpinBox
from src.ui.theme import CollapsibleSection

from src.core.math.vec2 import Vec2
from src.core.model.bones import Bone, SmartBoneAction
from src.core.model.layers import BoneLayer, SwitchLayer
from src.core.rigging.actions import (
    ACTION_LIBRARY,
    apply_action_to_bone_layer,
    delete_saved_action,
    ensure_default_template_actions,
    extract_action_from_bone_layer,
    insert_saved_action_to_bone_layer,
    list_saved_actions,
    save_action_file,
)
from src.core.presets.demo_actions import DEMO_ACTION_MAP, DEMO_ACTION_SPECS
from src.core.rigging.expressions import EXPRESSION_LIBRARY, apply_expression_to_bone_layer
from src.core.rigging.turnaround import TURNAROUND_VIEWS, apply_turnaround_view
from src.state.studio_state import StudioState
from src.ui.panels.rigging.action_preview_pane import ActionPreviewPane
from src.ui.panels.rigging.action_row_delegate import ActionRowDelegate


class ActionsPanel(QWidget):
    """Actions & Animation Preview studio window (Left library + Center live preview + Right inspector)."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._preview_action_id: str = "walk"

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self._splitter = QSplitter(Qt.Orientation.Horizontal, self)
        self._splitter.setHandleWidth(2)
        outer.addWidget(self._splitter)

        self._left_pane = QFrame()
        self._left_pane.setObjectName("ActionsLeftPane")
        self._left_pane.setMinimumWidth(250)
        self._left_pane.setMaximumWidth(400)
        layout = QVBoxLayout(self._left_pane)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(5)

        from src.ui.icons import make_action_icon, make_tool_icon
        from src.ui.modern_icons import make_studio_icon
        from src.core.model.types import ToolType

        # Moho Pro Actions Browser (Mainline, Regular, Morphs, Smart Bones)
        self._active_moho_action: tuple[str, str] | None = None
        moho_bar = QHBoxLayout()
        moho_bar.setContentsMargins(0, 0, 0, 0)
        moho_bar.setSpacing(2)
        self._moho_action_btns: list[tuple[QPushButton, str]] = []
        for ic, tip, slot in [
            ("moho_action_new", "New Action", self._new_moho_action),
            ("moho_action_ref", "Insert Reference", self._insert_moho_action_ref),
            ("moho_action_copy", "Insert Copy", self._insert_moho_action_copy),
            ("moho_action_del", "Delete Action", self._delete_moho_action),
            ("moho_action_import", "Import Action", self._import_moho_action),
            ("moho_action_export", "Export Action", self._export_moho_action),
        ]:
            tb = QPushButton()
            tb.setIcon(make_action_icon(ic))
            tb.setIconSize(QSize(14, 14))
            tb.setFixedSize(24, 24)
            tb.setToolTip(tip)
            tb.clicked.connect(slot)
            moho_bar.addWidget(tb)
            self._moho_action_btns.append((tb, ic))
        self._moho_sort_chk = QCheckBox("Sort")
        self._moho_sort_chk.toggled.connect(lambda _c: self._refresh_moho_actions())
        moho_bar.addWidget(self._moho_sort_chk)
        moho_bar.addStretch()
        layout.addLayout(moho_bar)

        filter_row = QHBoxLayout()
        filter_row.setContentsMargins(0, 0, 0, 0)
        filter_row.setSpacing(4)
        filter_row.addWidget(QLabel("Filter:"))
        self._moho_filter_edit = QLineEdit()
        self._moho_filter_edit.setPlaceholderText("Filter actions...")
        self._moho_filter_edit.textChanged.connect(lambda _t: self._refresh_moho_actions())
        filter_row.addWidget(self._moho_filter_edit)
        layout.addLayout(filter_row)

        self._moho_cat_tab = "All"
        self._moho_cat_btns: dict[str, QPushButton] = {}
        cat_row = QHBoxLayout()
        cat_row.setContentsMargins(0, 0, 0, 0)
        cat_row.setSpacing(2)
        for cname in ("All", "Regular", "Morphs", "Smart Bones", "Demo Anim"):
            cb = QPushButton(cname)
            cb.setCheckable(True)
            cb.setChecked(cname == "All")
            cb.setMinimumWidth(0)
            cb.clicked.connect(lambda _c=False, k=cname: self._set_moho_cat_tab(k))
            self._moho_cat_btns[cname] = cb
            cat_row.addWidget(cb)
        layout.addLayout(cat_row)

        self._moho_actions_list = QListWidget()
        self._moho_actions_list.setObjectName("ActionsLibraryList")
        self._moho_actions_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._moho_actions_list.setMouseTracking(True)
        self._moho_actions_list.setItemDelegate(ActionRowDelegate(self._moho_actions_list))
        self._moho_actions_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._moho_actions_list.customContextMenuRequested.connect(self._show_moho_context_menu)
        self._moho_actions_list.itemClicked.connect(self._on_moho_action_clicked)
        self._moho_actions_list.itemDoubleClicked.connect(self._on_moho_action_activated)
        layout.addWidget(self._moho_actions_list, stretch=1)

        sec_actions = CollapsibleSection("Actions (Double-click to apply)", expanded=False)
        al = QVBoxLayout(sec_actions.content)
        al.setContentsMargins(2, 2, 2, 2)
        al.setSpacing(3)
        self._list = QListWidget()
        self._list.setIconSize(QSize(12, 12))
        self._list.setMinimumHeight(105)
        self._list.setMaximumHeight(150)
        for action_id, label in ACTION_LIBRARY:
            item = QListWidgetItem(make_studio_icon("play_outline", size=12), label)
            item.setData(Qt.ItemDataRole.UserRole, action_id)
            self._list.addItem(item)
        self._list.itemDoubleClicked.connect(lambda _it: self._apply_selected())
        al.addWidget(self._list)

        range_row = QHBoxLayout()
        self._use_end_chk = QCheckBox("ត្រឹម Frame:")
        self._use_end_chk.setChecked(True)
        self._use_end_chk.setToolTip("Repeat action preset until this End Frame")
        range_row.addWidget(self._use_end_chk)
        self._end_frame_spin = QSpinBox()
        self._end_frame_spin.setRange(1, 5000)
        self._end_frame_spin.setValue(48)
        range_row.addWidget(self._end_frame_spin)
        al.addLayout(range_row)

        apply_btn = QPushButton("Apply Action (Current -> End Frame)")
        apply_btn.setIcon(make_studio_icon("play_outline", size=14))
        apply_btn.setIconSize(QSize(14, 14))
        apply_btn.clicked.connect(self._apply_selected)
        al.addWidget(apply_btn)
        layout.addWidget(sec_actions)

        sec_saved = CollapsibleSection("Saved Actions (រក្សាទុកចលនា)", expanded=False)
        sl = QVBoxLayout(sec_saved.content)
        sl.setContentsMargins(2, 2, 2, 2)
        sl.setSpacing(3)
        self._copied_action: dict | None = None
        self._saved_list = QListWidget()
        self._saved_list.setMaximumHeight(95)
        self._saved_list.itemDoubleClicked.connect(lambda _it: self._insert_saved_action())
        sl.addWidget(self._saved_list)

        saved_range = QHBoxLayout()
        saved_range.addWidget(QLabel("ពី:"))
        self._save_from_spin = QSpinBox()
        self._save_from_spin.setRange(0, 5000)
        self._save_from_spin.setValue(0)
        saved_range.addWidget(self._save_from_spin)
        saved_range.addWidget(QLabel("ដល់:"))
        self._save_to_spin = QSpinBox()
        self._save_to_spin.setRange(0, 5000)
        self._save_to_spin.setValue(48)
        saved_range.addWidget(self._save_to_spin)
        sl.addLayout(saved_range)

        saved_btns = QHBoxLayout()
        save_act_btn = QPushButton("Save")
        save_act_btn.setIcon(make_studio_icon("save", size=14))
        save_act_btn.setIconSize(QSize(14, 14))
        save_act_btn.setToolTip("Save current character's bone keyframes (by Bone Name) as reusable Action")
        save_act_btn.clicked.connect(self._save_current_action)
        saved_btns.addWidget(save_act_btn)

        ins_act_btn = QPushButton("Insert")
        ins_act_btn.setIcon(make_studio_icon("play_outline", size=14))
        ins_act_btn.setIconSize(QSize(14, 14))
        ins_act_btn.setToolTip("Insert selected Saved Action at Current Frame (matches Bone Names)")
        ins_act_btn.clicked.connect(self._insert_saved_action)
        saved_btns.addWidget(ins_act_btn)

        copy_act_btn = QPushButton("Copy")
        copy_act_btn.setIcon(make_studio_icon("copy", size=14))
        copy_act_btn.setIconSize(QSize(14, 14))
        copy_act_btn.setToolTip("Copy keyframes from current character by Bone Name")
        copy_act_btn.clicked.connect(self._copy_character_action)
        saved_btns.addWidget(copy_act_btn)

        paste_act_btn = QPushButton("Paste")
        paste_act_btn.setIcon(make_studio_icon("paste", size=14))
        paste_act_btn.setIconSize(QSize(14, 14))
        paste_act_btn.setToolTip("Paste copied keyframes onto selected character at Current Frame")
        paste_act_btn.clicked.connect(self._paste_character_action)
        saved_btns.addWidget(paste_act_btn)

        del_act_btn = QPushButton()
        del_act_btn.setIcon(make_studio_icon("trash", size=14))
        del_act_btn.setIconSize(QSize(14, 14))
        del_act_btn.setFixedWidth(30)
        del_act_btn.setToolTip("Delete selected Saved Action")
        del_act_btn.clicked.connect(self._delete_saved_action)
        saved_btns.addWidget(del_act_btn)
        sl.addLayout(saved_btns)
        layout.addWidget(sec_saved)
        ensure_default_template_actions()
        self._refresh_saved_actions()

        sec_expr = CollapsibleSection("Facial Expressions & Effects (ទឹកមុខ)", expanded=False)
        el = QVBoxLayout(sec_expr.content)
        el.setContentsMargins(2, 2, 2, 2)
        el.setSpacing(3)
        self._expr_list = QListWidget()
        self._expr_list.setIconSize(QSize(12, 12))
        self._expr_list.setMaximumHeight(110)
        for expr_id, label in EXPRESSION_LIBRARY:
            item = QListWidgetItem(make_action_icon("auto_lip_sync"), label)
            item.setData(Qt.ItemDataRole.UserRole, expr_id)
            self._expr_list.addItem(item)
        self._expr_list.itemDoubleClicked.connect(lambda _it: self._apply_expression())
        el.addWidget(self._expr_list)

        expr_btn = QPushButton("Apply Expression at Current Frame")
        expr_btn.setIcon(make_action_icon("auto_lip_sync"))
        expr_btn.setIconSize(QSize(16, 16))
        expr_btn.clicked.connect(self._apply_expression)
        el.addWidget(expr_btn)
        layout.addWidget(sec_expr)

        sec_turn = CollapsibleSection("Character Turnaround (0°/45°/90°/180°)", expanded=False)
        tl = QVBoxLayout(sec_turn.content)
        tl.setContentsMargins(2, 2, 2, 2)
        turn_row = QHBoxLayout()
        for view_id, view_lbl in TURNAROUND_VIEWS:
            vbtn = QPushButton(view_lbl)
            vbtn.setIcon(make_action_icon("flip_layer"))
            vbtn.setIconSize(QSize(14, 14))
            vbtn.clicked.connect(lambda _c, vid=view_id: self._apply_turnaround(vid))
            turn_row.addWidget(vbtn)
        tl.addLayout(turn_row)
        layout.addWidget(sec_turn)

        sec_loop = CollapsibleSection("Create Animation Loop (ចលនាវិលជុំ)", expanded=False)
        ll = QVBoxLayout(sec_loop.content)
        ll.setContentsMargins(2, 2, 2, 2)
        loop_row = QHBoxLayout()
        for label, kind in [
            ("Cloud Drift", "cloud"),
            ("Wind Sway", "sway"),
            ("Float Bob", "bob"),
            ("Spin", "spin"),
        ]:
            lbtn = QPushButton(label)
            lbtn.setIcon(make_action_icon("loop"))
            lbtn.setIconSize(QSize(14, 14))
            lbtn.clicked.connect(lambda _c, k=kind: self._apply_loop_preset(k))
            loop_row.addWidget(lbtn)
        ll.addLayout(loop_row)
        layout.addWidget(sec_loop)

        sec_sb = CollapsibleSection("Smart Bones (ឆ្អឹងឆ្លាត)", expanded=False)
        sbl = QVBoxLayout(sec_sb.content)
        sbl.setContentsMargins(2, 2, 2, 2)
        sbl.setSpacing(3)
        sb_row = QHBoxLayout()
        sb_turn_btn = QPushButton("+ Head Turn")
        sb_turn_btn.setIcon(make_tool_icon(ToolType.ADD_BONE))
        sb_turn_btn.setIconSize(QSize(14, 14))
        sb_turn_btn.setToolTip("Create a Smart Bone dial that rotates Head Turnaround (1/4 -> 3/4 -> Side -> Back)")
        sb_turn_btn.clicked.connect(self._create_smart_head_turn_dial)
        sb_row.addWidget(sb_turn_btn)

        sb_expr_btn = QPushButton("+ Expr Dial")
        sb_expr_btn.setIcon(make_action_icon("layer_switch"))
        sb_expr_btn.setIconSize(QSize(14, 14))
        sb_expr_btn.setToolTip("Create a Smart Bone dial that cycles Facial Expressions")
        sb_expr_btn.clicked.connect(self._create_smart_expression_dial)
        sb_row.addWidget(sb_expr_btn)

        from src.ui.modern_icons import make_studio_icon
        sb_delay_btn = QPushButton("Delayed")
        sb_delay_btn.setIcon(make_studio_icon("activity", size=14))
        sb_delay_btn.setIconSize(QSize(14, 14))
        sb_delay_btn.setToolTip("Apply Delayed Constraints (Moho 14) from selected bone down its child chain")
        sb_delay_btn.clicked.connect(self._apply_delayed_constraints_chain)
        sb_row.addWidget(sb_delay_btn)

        sb_del_btn = QPushButton("Remove")
        sb_del_btn.setIcon(make_action_icon("del"))
        sb_del_btn.setIconSize(QSize(14, 14))
        sb_del_btn.clicked.connect(self._remove_smart_bone_action)
        sb_row.addWidget(sb_del_btn)
        sbl.addLayout(sb_row)

        sb_edit_row = QHBoxLayout()
        sb_new_act_btn = QPushButton("+ New Smart Action")
        sb_new_act_btn.setIcon(make_action_icon("layer_vector"))
        sb_new_act_btn.setIconSize(QSize(14, 14))
        sb_new_act_btn.setToolTip("Enter Smart Bone Action Timeline (Sky-Blue) to morph Vector Points by Bone angle")
        sb_new_act_btn.clicked.connect(self._enter_smart_bone_action)
        sb_edit_row.addWidget(sb_new_act_btn)

        sb_mainline_btn = QPushButton("Mainline (Finish)")
        sb_mainline_btn.setIcon(make_studio_icon("check", size=14))
        sb_mainline_btn.setIconSize(QSize(14, 14))
        sb_mainline_btn.setToolTip("Save Vector Point Morphs & Return to Mainline")
        sb_mainline_btn.clicked.connect(self._exit_smart_bone_action)
        sb_edit_row.addWidget(sb_mainline_btn)
        sbl.addLayout(sb_edit_row)

        self._smart_list = QListWidget()
        self._smart_list.setMaximumHeight(85)
        sbl.addWidget(self._smart_list)
        layout.addWidget(sec_sb)
        for extra_sec in (sec_actions, sec_saved, sec_expr, sec_turn, sec_loop, sec_sb):
            extra_sec.setVisible(False)

        self._preview_pane = ActionPreviewPane(self)
        self._preview_pane.apply_requested.connect(self._apply_demo_action_to_rig)

        self._splitter.addWidget(self._left_pane)
        self._splitter.addWidget(self._preview_pane)
        self._splitter.setStretchFactor(0, 0)
        self._splitter.setStretchFactor(1, 1)
        self._splitter.setSizes([310, 810])

        self._state.selection_changed.connect(self._refresh_smart_bones)
        self._state.document_changed.connect(self._refresh_smart_bones)
        self._state.selection_changed.connect(self._refresh_moho_actions)
        self._state.document_changed.connect(self._refresh_moho_actions)
        self.apply_theme_styles()
        self._refresh_smart_bones()
        self._refresh_moho_actions()

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        panel_bg = "#F8FAFC" if light else "#181D26"
        list_bg = "#FFFFFF" if light else "#151A23"
        inp_bg = "#FFFFFF" if light else "#222936"
        border = "#CBD5E1" if light else "#2A3240"
        fg = "#0F172A" if light else "#E2E8F0"
        chk_bg = "#2563EB"
        chk_fg = "#FFFFFF"
        if hasattr(self, "_left_pane"):
            self._left_pane.setStyleSheet(
                f"#ActionsLeftPane {{ background-color: {panel_bg}; border-right: 1px solid {border}; }}"
                f"QLabel {{ color: {fg}; font-family: 'Inter', 'Kantumruy Pro', sans-serif; font-size: 11px; }}"
                f"QCheckBox {{ color: {fg}; font-size: 11px; }}"
                f"QLineEdit {{ background-color: {inp_bg}; color: {fg}; border: 1px solid {border}; border-radius: 4px; padding: 3px 6px; font-size: 11px; }}"
                f"QListWidget#ActionsLibraryList {{ background-color: {list_bg}; color: {fg}; border: 1px solid {border}; border-radius: 4px; outline: none; }}"
                f"QPushButton {{ background-color: {inp_bg}; color: {fg}; border: 1px solid {border}; border-radius: 4px; padding: 2px 5px; font-size: 11px; }}"
                f"QPushButton:hover {{ border-color: #3B82F6; }}"
            )
        tab_css = (
            f"QPushButton {{ background-color: transparent; color: {'#475569' if light else '#94A3B8'}; padding: 3px 4px; font-size: 10px; border: 1px solid transparent; border-bottom: 2px solid transparent; border-radius: 4px; }}"
            f"QPushButton:hover {{ color: {fg}; background-color: {'#E2E8F0' if light else '#222936'}; }}"
            f"QPushButton:checked {{ background-color: {chk_bg}; color: {chk_fg}; border-color: #3B82F6; font-weight: 600; }}"
        )
        for btn in getattr(self, "_moho_cat_btns", {}).values():
            btn.setStyleSheet(tab_css)
        if hasattr(self, "_preview_pane"):
            self._preview_pane.apply_theme_styles()

    def refresh_icons(self) -> None:
        from src.ui.icons import make_action_icon
        for tb, ic in getattr(self, "_moho_action_btns", []):
            tb.setIcon(make_action_icon(ic))
        self._refresh_moho_actions()

    def _set_moho_cat_tab(self, cat: str) -> None:
        self._moho_cat_tab = cat
        for k, btn in self._moho_cat_btns.items():
            btn.setChecked(k == cat)
        self._refresh_moho_actions()

    def _refresh_moho_actions(self) -> None:
        from PySide6.QtGui import QColor, QFont
        self._moho_actions_list.clear()
        active_sa = getattr(self._state, "editing_smart_action_id", None)
        active_act = self._active_moho_action
        is_mainline = not bool(active_sa) and active_act is None
        main_item = QListWidgetItem(("▸ " if is_mainline else "   ") + "--- Mainline ---")
        f = QFont()
        f.setBold(True)
        main_item.setFont(f)
        main_item.setData(Qt.ItemDataRole.UserRole, ("mainline", "mainline"))
        main_item.setData(Qt.ItemDataRole.UserRole + 1, False)
        main_item.setData(Qt.ItemDataRole.UserRole + 2, False)
        self._moho_actions_list.addItem(main_item)

        entries: list[tuple[str, str, str]] = []
        sa_bone_map: dict[str, str] = {}
        bl = self._find_target_bone_layer()
        if bl is not None:
            for sa in bl.smart_actions:
                entries.append(("Smart Bones", sa.name, sa.id))
                sa_bone_map[sa.id] = sa.bone_id
            for action_id, label in ACTION_LIBRARY:
                entries.append(("Regular", label, action_id))
            for expr_id, expr_lbl in EXPRESSION_LIBRARY:
                entries.append(("Morphs", expr_lbl, expr_id))
        else:
            # Always keep the 12 core demo actions browsable even before adding a rig.
            for spec in DEMO_ACTION_SPECS:
                entries.append(("Demo Anim", spec.label, spec.id))

        if bl is not None:
            for spec in DEMO_ACTION_SPECS:
                entries.append(("Demo Anim", spec.label, spec.id))

        for name, _path, _data in list_saved_actions():
            if not name.startswith("Template_"):
                entries.append(("Regular", name, name))

        sel_bids = set(self._state.selected_bone_ids or ())
        if self._state.selected_bone_id:
            sel_bids.add(self._state.selected_bone_id)

        flt = self._moho_filter_edit.text().strip().lower()
        cat = self._moho_cat_tab
        # On "All" tab keep Demo Anim rows crisp without duplicating identical Regular demo ids
        demo_seen: set[str] = set()
        filtered: list[tuple[str, str, str]] = []
        for ecat, label, eid in entries:
            if cat == "All":
                if ecat == "Demo Anim":
                    continue
                if ecat == "Regular" and eid in DEMO_ACTION_MAP:
                    demo_seen.add(eid)
            elif ecat != cat:
                continue
            if flt and (flt not in label.lower() and flt not in eid.lower()):
                continue
            filtered.append((ecat, label, eid))

        if self._moho_sort_chk.isChecked():
            filtered.sort(key=lambda e: e[1].lower())

        first_bone_match: QListWidgetItem | None = None
        for ecat, label, eid in filtered:
            is_preview_active = (eid in DEMO_ACTION_MAP) and (eid == self._preview_action_id) and (active_sa is None)
            is_act = (ecat == "Smart Bones" and active_sa == eid) or (active_act == (ecat, eid)) or is_preview_active
            is_bone_match = ecat == "Smart Bones" and sa_bone_map.get(eid) in sel_bids
            it = QListWidgetItem(label)
            it.setData(Qt.ItemDataRole.UserRole, (ecat, eid))
            it.setData(Qt.ItemDataRole.UserRole + 1, bool(is_act))
            it.setData(Qt.ItemDataRole.UserRole + 2, bool(is_bone_match))
            if is_act:
                it.setBackground(QColor("#2563EB"))
                it.setForeground(QColor("#FFFFFF"))
            elif is_bone_match:
                if first_bone_match is None:
                    first_bone_match = it
            self._moho_actions_list.addItem(it)
            if is_act:
                self._moho_actions_list.setCurrentItem(it)
        if first_bone_match is not None:
            self._moho_actions_list.scrollToItem(first_bone_match)

    def _on_moho_action_clicked(self, item: QListWidgetItem) -> None:
        """Single-click updates the live preview stage, header title, and blue active highlight."""
        data = item.data(Qt.ItemDataRole.UserRole)
        if not data:
            return
        cat, eid = data
        if cat == "mainline":
            return
        label = str(item.data(Qt.ItemDataRole.DisplayRole) or "").lstrip("▸ ").strip()
        if eid in DEMO_ACTION_MAP:
            self._preview_action_id = eid
            self._preview_pane.set_action(eid, label_override=label, reset_and_play=True)
            # Repaint active highlight badges without rebuilding the whole list
            for i in range(self._moho_actions_list.count()):
                it = self._moho_actions_list.item(i)
                it_data = it.data(Qt.ItemDataRole.UserRole) or ("", "")
                it.setData(Qt.ItemDataRole.UserRole + 1, it_data[1] == eid and it_data[0] != "mainline")
            self._moho_actions_list.viewport().update()

    def _apply_demo_action_to_rig(self, action_id: str) -> None:
        bl = self._find_target_bone_layer()
        if bl is None:
            QMessageBox.information(self, "Actions", "No Bone Character found in the scene yet.")
            return
        end_f = self._end_frame_spin.value() if self._use_end_chk.isChecked() else None
        own_tx = self._state.begin_undo_transaction(f"Apply Action: {action_id}")
        apply_action_to_bone_layer(bl, action_id, self._state.current_frame, end_frame=end_f)
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.select_layer(bl.id)
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()

    def _on_moho_action_activated(self, item: QListWidgetItem) -> None:
        """Double-click or Make Active: enter/inspect the Action (never inserts into Mainline)."""
        data = item.data(Qt.ItemDataRole.UserRole)
        if not data:
            return
        cat, eid = data
        if cat == "mainline":
            self._active_moho_action = None
            if getattr(self._state, "editing_action_name", None):
                self._state.exit_regular_action()
            if getattr(self._state, "editing_smart_action_id", None):
                self._exit_smart_bone_action()
            self._refresh_moho_actions()
        elif cat == "Smart Bones":
            self._active_moho_action = None
            if getattr(self._state, "editing_action_name", None):
                self._state.exit_regular_action()
            bl = self._find_target_bone_layer()
            if bl is not None:
                sa = next((s for s in bl.smart_actions if s.id == eid), None)
                if sa is not None:
                    if self._state.editing_smart_action_id and self._state.editing_smart_action_id != sa.id:
                        self._state.exit_smart_bone_action()
                    self._state.select_layer(bl.id)
                    self._state.select_bone(sa.bone_id)
                    self._state.set_frame(0)
                    self._state.enter_smart_bone_action(sa.name)
                    self._refresh_moho_actions()
        elif cat in ("Regular", "Morphs"):
            bl = self._find_target_bone_layer()
            self._active_moho_action = (cat, eid)
            if bl is not None:
                is_lib = (cat == "Regular") and any(aid == eid for aid, _ in ACTION_LIBRARY)
                saved = next(((n, p, d) for n, p, d in list_saved_actions() if n == eid), None) if cat == "Regular" and not is_lib else None
                self._state.enter_regular_action(
                    bl.id,
                    eid,
                    action_data=saved[2] if saved is not None else None,
                    is_library=is_lib,
                )
            self._refresh_moho_actions()

    def _new_moho_action(self) -> None:
        bl = self._find_target_bone_layer()
        if bl is not None and self._state.selected_bone_ids:
            self._enter_smart_bone_action()
            return
        from src.ui.components.anchored_prompt import AnchoredTextPrompt
        clean = AnchoredTextPrompt.ask(
            self,
            "New Action Name (Enter = create, Esc = cancel):",
            placeholder="e.g. Walk, Blink",
            anchor_widget=self._moho_actions_list,
        )
        if not clean:
            return
        data = extract_action_from_bone_layer(bl, clean, 1, 24) if bl is not None else {"name": clean, "duration": 24, "bones": {}, "layer_tracks": {}, "switches": {}}
        data["name"] = clean
        save_action_file(data)
        self._active_moho_action = ("Regular", clean)
        if bl is not None:
            self._state.enter_regular_action(bl.id, clean, action_data=data, is_library=False)
        self._refresh_saved_actions()
        self._refresh_moho_actions()

    def _insert_action_to_mainline(self, item: QListWidgetItem, as_reference: bool) -> None:
        data = item.data(Qt.ItemDataRole.UserRole)
        if not data:
            return
        cat, eid = data
        if cat == "mainline":
            return
        if self._active_moho_action is not None or getattr(self._state, "editing_action_name", None) or getattr(self._state, "editing_smart_action_id", None):
            self._active_moho_action = None
            if getattr(self._state, "editing_action_name", None):
                self._state.exit_regular_action()
            if getattr(self._state, "editing_smart_action_id", None):
                self._state.exit_smart_bone_action()
            self._refresh_moho_actions()

        if cat == "Regular":
            bl = self._find_target_bone_layer()
            if bl is None:
                QMessageBox.warning(self, "Actions", "No Bone Character found in the scene.")
                return
            if any(aid == eid for aid, _ in ACTION_LIBRARY):
                end_f = self._end_frame_spin.value() if self._use_end_chk.isChecked() else None
                default_len = 48 if eid == "walk" else (32 if eid == "run" else 24)
                eff_end = end_f if end_f is not None else (
                    (self._state.current_frame + default_len) if (as_reference and eid in ("walk", "run", "idle")) else None
                )
                own_tx = self._state.begin_undo_transaction("Insert Library Action")
                apply_action_to_bone_layer(bl, eid, self._state.current_frame, end_frame=eff_end)
                if as_reference:
                    self._record_action_clip(
                        bl,
                        eid.replace("_", " ").title(),
                        self._state.current_frame,
                        eff_end or (self._state.current_frame + default_len),
                    )
                if own_tx:
                    self._state.commit_undo_transaction()
                self._state.select_layer(bl.id)
                self._state.document_changed.emit()
                self._state.scene_dirty.emit()
            else:
                saved = next(((n, p, d) for n, p, d in list_saved_actions() if n == eid), None)
                if saved is not None:
                    _name, _path, sdata = saved
                    own_tx = self._state.begin_undo_transaction(f"Insert Action: {_name}")
                    insert_saved_action_to_bone_layer(bl, sdata, self._state.current_frame)
                    dur = int(sdata.get("duration", 24)) if isinstance(sdata, dict) else 24
                    if as_reference:
                        self._record_action_clip(bl, _name, self._state.current_frame, self._state.current_frame + max(1, dur))
                    if own_tx:
                        self._state.commit_undo_transaction()
                    self._state.select_layer(bl.id)
                    self._state.document_changed.emit()
                    self._state.scene_dirty.emit()
        elif cat == "Morphs":
            for i in range(self._expr_list.count()):
                if self._expr_list.item(i).data(Qt.ItemDataRole.UserRole) == eid:
                    self._expr_list.setCurrentRow(i)
                    self._apply_expression()
                    break

    @staticmethod
    def _record_action_clip(bl: BoneLayer, title: str, start_f: int, end_f: int) -> None:
        clips = getattr(bl, "action_clips", None)
        if clips is None:
            bl.action_clips = []
            clips = bl.action_clips
        s_f = max(0, int(start_f))
        e_f = max(s_f + 1, int(end_f))
        clips[:] = [c for c in clips if not (c.get("name") == title and int(c.get("start", -1)) == s_f)]
        clips.append({"name": title, "start": s_f, "end": e_f})

    def _insert_moho_action_ref(self) -> None:
        it = self._moho_actions_list.currentItem()
        if it is not None:
            self._insert_action_to_mainline(it, as_reference=True)

    def _insert_moho_action_copy(self) -> None:
        it = self._moho_actions_list.currentItem()
        if it is not None:
            self._insert_action_to_mainline(it, as_reference=False)

    def _delete_moho_action(self) -> None:
        it = self._moho_actions_list.currentItem()
        if it is None:
            return
        data = it.data(Qt.ItemDataRole.UserRole)
        if not data:
            return
        cat, eid = data
        bl = self._find_target_bone_layer()
        if cat == "Smart Bones":
            if bl is not None:
                if getattr(self._state, "editing_smart_action_id", None) == eid:
                    self._state.exit_smart_bone_action()
                own_tx = self._state.begin_undo_transaction("Delete Smart Bone Action")
                bl.smart_actions = [s for s in bl.smart_actions if s.id != eid]
                if own_tx:
                    self._state.commit_undo_transaction()
                self._state.scene_dirty.emit()
                self._refresh_smart_bones()
                self._refresh_moho_actions()
        elif cat == "Regular":
            saved = next(((n, p, d) for n, p, d in list_saved_actions() if n == eid), None)
            if saved is not None:
                delete_saved_action(saved[1])
                self._refresh_saved_actions()
                self._refresh_moho_actions()
            if bl is not None and getattr(bl, "action_clips", None):
                title = eid.replace("_", " ").title() if any(aid == eid for aid, _ in ACTION_LIBRARY) else eid
                bl.action_clips = [c for c in bl.action_clips if c.get("name") != title]
                self._state.document_changed.emit()

    def _show_moho_context_menu(self, pos) -> None:
        item = self._moho_actions_list.itemAt(pos)
        if item is not None:
            self._moho_actions_list.setCurrentItem(item)
        data = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        cat, eid = data if data else (None, None)
        is_builtin = cat == "Regular" and any(aid == eid for aid, _ in ACTION_LIBRARY)
        is_saved = cat == "Regular" and not is_builtin and eid is not None
        is_smart = cat == "Smart Bones"
        is_action_item = item is not None and cat != "mainline"

        menu = QMenu(self)
        act_mainline = menu.addAction("--- Mainline ---")
        act_mainline.setEnabled(bool(self._state.editing_smart_action_id) or cat != "mainline")
        act_mainline.triggered.connect(lambda: (self._exit_smart_bone_action(), self._refresh_moho_actions()))
        menu.addSeparator()

        act_active = menu.addAction("Make Active")
        act_active.setEnabled(is_action_item)
        act_active.triggered.connect(lambda: item and self._on_moho_action_activated(item))

        act_ref = menu.addAction("Insert Reference")
        act_ref.setEnabled(is_action_item)
        act_ref.triggered.connect(self._insert_moho_action_ref)

        act_copy = menu.addAction("Insert Copy")
        act_copy.setEnabled(is_action_item)
        act_copy.triggered.connect(self._insert_moho_action_copy)

        act_rename = menu.addAction("Rename...")
        act_rename.setEnabled(is_smart or is_saved)
        act_rename.triggered.connect(self._rename_moho_action)

        act_rel = menu.addAction("Convert to Relative")
        act_rel.setEnabled(is_saved)
        act_rel.triggered.connect(self._convert_moho_action_relative)

        act_export = menu.addAction("Export...")
        act_export.setEnabled(is_smart or is_saved or is_builtin)
        act_export.triggered.connect(self._export_moho_action)

        act_rm_ext = menu.addAction("Remove External Connection")
        act_rm_ext.setEnabled(False)

        act_import = menu.addAction("Import...")
        act_import.triggered.connect(self._import_moho_action)

        act_delete = menu.addAction("Delete")
        act_delete.setEnabled(is_smart or is_saved)
        act_delete.triggered.connect(self._delete_moho_action)

        menu.exec(self._moho_actions_list.viewport().mapToGlobal(pos))

    def _rename_moho_action(self) -> None:
        it = self._moho_actions_list.currentItem()
        if it is None or not it.data(Qt.ItemDataRole.UserRole):
            return
        cat, eid = it.data(Qt.ItemDataRole.UserRole)
        if cat == "Smart Bones":
            bl = self._find_target_bone_layer()
            sa = next((s for s in bl.smart_actions if s.id == eid), None) if bl else None
            if sa is None:
                return
            from src.ui.components.anchored_prompt import AnchoredTextPrompt
            new_name = AnchoredTextPrompt.ask(
                self,
                "Rename Action:",
                default_text=sa.name,
                anchor_widget=self._moho_actions_list,
            )
            if new_name:
                own_tx = self._state.begin_undo_transaction("Rename Smart Bone Action")
                sa.name = new_name
                if own_tx:
                    self._state.commit_undo_transaction()
                self._state.scene_dirty.emit()
                self._refresh_smart_bones()
                self._refresh_moho_actions()
        elif cat == "Regular":
            saved = next(((n, p, d) for n, p, d in list_saved_actions() if n == eid), None)
            if saved is None:
                return
            old_name, old_path, sdata = saved
            from src.ui.components.anchored_prompt import AnchoredTextPrompt
            new_name = AnchoredTextPrompt.ask(
                self,
                "Rename Action:",
                default_text=old_name,
                anchor_widget=self._moho_actions_list,
            )
            if new_name and new_name != old_name:
                sdata = dict(sdata)
                sdata["name"] = new_name
                delete_saved_action(old_path)
                save_action_file(sdata)
                self._refresh_saved_actions()
                self._refresh_moho_actions()

    def _convert_moho_action_relative(self) -> None:
        it = self._moho_actions_list.currentItem()
        if it is None or not it.data(Qt.ItemDataRole.UserRole):
            return
        cat, eid = it.data(Qt.ItemDataRole.UserRole)
        if cat == "Regular":
            saved = next(((n, p, d) for n, p, d in list_saved_actions() if n == eid), None)
            if saved is not None:
                sdata = dict(saved[2])
                sdata["relative"] = not bool(sdata.get("relative", False))
                save_action_file(sdata)
                self._refresh_moho_actions()

    def _export_moho_action(self) -> None:
        it = self._moho_actions_list.currentItem()
        if it is None or not it.data(Qt.ItemDataRole.UserRole):
            return
        cat, eid = it.data(Qt.ItemDataRole.UserRole)
        sdata = None
        if cat == "Regular":
            saved = next(((n, p, d) for n, p, d in list_saved_actions() if n == eid), None)
            if saved is not None:
                sdata = saved[2]
        if sdata is None:
            bl = self._find_target_bone_layer()
            if bl is None:
                return
            sdata = extract_action_from_bone_layer(bl, str(eid), self._save_from_spin.value(), self._save_to_spin.value())
        path, _ = QFileDialog.getSaveFileName(self, "Export Action", f"{eid}.json", "Action Files (*.json)")
        if path:
            import json
            Path(path).write_text(json.dumps(sdata, indent=2), encoding="utf-8")

    def _import_moho_action(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import Action", "", "Action Files (*.json)")
        if not path:
            return
        import json
        try:
            sdata = json.loads(Path(path).read_text(encoding="utf-8"))
        except Exception as exc:
            QMessageBox.warning(self, "Import Action", f"Failed to load action file:\n{exc}")
            return
        if isinstance(sdata, dict):
            sdata.setdefault("name", Path(path).stem)
            save_action_file(sdata)
            self._refresh_saved_actions()
            self._refresh_moho_actions()

    def _find_target_bone_layer(self) -> BoneLayer | None:
        layer = self._state.get_selected_layer()
        if isinstance(layer, BoneLayer):
            return layer
        if layer is not None:
            enc = self._state._find_enclosing_bone_layer(layer.id)
            if enc is not None:
                return enc
        return next((l for l in self._state.doc.layers if isinstance(l, BoneLayer)), None)

    def _apply_selected(self) -> None:
        item = self._list.currentItem()
        if item is None:
            return
        bone_layer = self._find_target_bone_layer()
        if bone_layer is None:
            QMessageBox.warning(self, "Actions", "No Bone Character found in the scene.")
            return
        action_id = item.data(Qt.ItemDataRole.UserRole)
        end_f = self._end_frame_spin.value() if self._use_end_chk.isChecked() else None
        own_tx = self._state.begin_undo_transaction(f"Apply Action: {action_id}")
        count = apply_action_to_bone_layer(bone_layer, action_id, self._state.current_frame, end_frame=end_f)
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.select_layer(bone_layer.id)
        self._state.scene_dirty.emit()
        if count == 0:
            QMessageBox.information(self, "Actions", "No matching bones found for this action.")

    def _apply_expression(self) -> None:
        item = self._expr_list.currentItem()
        if item is None:
            return
        bone_layer = self._find_target_bone_layer()
        if bone_layer is None:
            QMessageBox.warning(self, "Expressions", "No Bone Character found in the scene.")
            return
        expr_id = item.data(Qt.ItemDataRole.UserRole)
        own_tx = self._state.begin_undo_transaction(f"Apply Expression: {expr_id}")
        ok = apply_expression_to_bone_layer(bone_layer, expr_id, self._state.current_frame)
        if own_tx:
            self._state.commit_undo_transaction()
        if ok:
            self._state.select_layer(bone_layer.id)
            self._state.document_changed.emit()
            self._state.scene_dirty.emit()

    def _apply_turnaround(self, view_id: str) -> None:
        bone_layer = self._find_target_bone_layer()
        if bone_layer is None:
            QMessageBox.warning(self, "Turnaround", "No Bone Character found in the scene.")
            return
        own_tx = self._state.begin_undo_transaction(f"Apply Turnaround: {view_id}")
        ok = apply_turnaround_view(bone_layer, view_id, self._state.current_frame)
        if own_tx:
            self._state.commit_undo_transaction()
        if ok:
            self._state.select_layer(bone_layer.id)
            self._state.document_changed.emit()
            self._state.scene_dirty.emit()

    def _apply_loop_preset(self, kind: str) -> None:
        from src.core.model.types import InterpolationType
        layer = self._state.get_selected_layer()
        if layer is None:
            QMessageBox.warning(self, "Animation Loop", "Select any Layer or Object first.")
            return
        f = self._state.current_frame
        bx = float(layer.tracks["x"].default_value)
        by = float(layer.tracks["y"].default_value)
        own_tx = self._state.begin_undo_transaction(f"Apply Loop Preset: {kind}")
        if kind == "cloud":
            layer.tracks["x"].set_keyframe(f, bx, InterpolationType.LINEAR)
            layer.tracks["x"].set_keyframe(f + 120, bx + 320.0, InterpolationType.LINEAR)
            layer.tracks["x"].loop_mode = "cycle"
        elif kind == "sway":
            layer.tracks["rotation"].set_keyframe(f, -3.0, InterpolationType.SMOOTH)
            layer.tracks["rotation"].set_keyframe(f + 36, 3.0, InterpolationType.SMOOTH)
            layer.tracks["rotation"].loop_mode = "pingpong"
        elif kind == "bob":
            layer.tracks["y"].set_keyframe(f, by, InterpolationType.SMOOTH)
            layer.tracks["y"].set_keyframe(f + 24, by - 25.0, InterpolationType.SMOOTH)
            layer.tracks["y"].loop_mode = "pingpong"
        elif kind == "spin":
            layer.tracks["rotation"].set_keyframe(f, 0.0, InterpolationType.LINEAR)
            layer.tracks["rotation"].set_keyframe(f + 48, 360.0, InterpolationType.LINEAR)
            layer.tracks["rotation"].loop_mode = "cycle"
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()

    def _refresh_smart_bones(self) -> None:
        self._smart_list.clear()
        bl = self._find_target_bone_layer()
        if bl is None:
            return
        for sa in bl.smart_actions:
            drv = bl.get_bone(sa.bone_id)
            bname = drv.name if drv else sa.bone_id
            it = QListWidgetItem(f"⚡ {sa.name} [{bname}: {sa.min_angle:.0f}°..{sa.max_angle:.0f}°]")
            it.setData(Qt.ItemDataRole.UserRole, sa.id)
            self._smart_list.addItem(it)

    def _ensure_dial_bone(self, bl: BoneLayer, label: str, offset_y: float) -> Bone:
        sel_id = self._state.selected_bone_id
        if sel_id:
            existing = bl.get_bone(sel_id)
            if existing is not None:
                return existing
        dial = Bone(
            name=label,
            parent_id=None,
            position=Vec2(95.0, offset_y),
            angle=-90.0,
            length=45.0,
            min_angle=-180.0,
            max_angle=180.0,
            color="#00E5FF",
        )
        bl.bones.append(dial)
        return dial

    def _enter_smart_bone_action(self) -> None:
        self._state.set_frame(0)
        sa = self._state.enter_smart_bone_action(create_new=True)
        if sa is None:
            QMessageBox.information(self, "Smart Bone Action", "Select a Bone first (using Select Bone B).")
            return
        self._refresh_smart_bones()
        self._refresh_moho_actions()

    def _create_bend_pair(self) -> None:
        if self._state.current_frame == 0:
            self._state.set_frame(min(24, max(1, self._state.doc.total_frames - 1)))
        pair = self._state.create_smart_bone_pair()
        if pair is None:
            QMessageBox.information(self, "Smart Bone L/R", "Select a Bone first (using Select Bone B).")
            return
        self._refresh_smart_bones()
        self._refresh_moho_actions()

    def _exit_smart_bone_action(self) -> None:
        n = self._state.exit_smart_bone_action()
        self._refresh_smart_bones()
        if n:
            QMessageBox.information(self, "Mainline", f"Saved {n} morphed vector point(s) to Smart Bone Action!")

    def _create_smart_head_turn_dial(self) -> None:
        bl = self._find_target_bone_layer()
        if bl is None:
            QMessageBox.warning(self, "Smart Bones", "No Bone Character found.")
            return
        own_tx = self._state.begin_undo_transaction("Create Smart Head Turn Dial")
        apply_turnaround_view(bl, "Front_0", self._state.current_frame)
        sw = next((c for c in bl.children if isinstance(c, SwitchLayer) and "Head View" in c.name), None)
        if sw is None or not sw.children:
            if own_tx:
                self._state.commit_undo_transaction()
            return
        dial = self._ensure_dial_bone(bl, "Smart_HeadTurn", -190.0)
        bl.smart_actions.append(
            SmartBoneAction(
                name="Head Turn",
                bone_id=dial.id,
                min_angle=-90.0,
                max_angle=90.0,
                target_type="switch",
                target_id=sw.id,
                switch_ids=[c.id for c in sw.children],
            )
        )
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.select_layer(bl.id)
        self._state.select_bone(dial.id)
        self._refresh_smart_bones()
        self._refresh_moho_actions()
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()

    def _create_smart_expression_dial(self) -> None:
        bl = self._find_target_bone_layer()
        if bl is None:
            QMessageBox.warning(self, "Smart Bones", "No Bone Character found.")
            return
        own_tx = self._state.begin_undo_transaction("Create Smart Expression Dial")
        apply_expression_to_bone_layer(bl, "Normal", self._state.current_frame)
        sw = next((c for c in bl.children if isinstance(c, SwitchLayer) and "Expression" in c.name), None)
        if sw is None or not sw.children:
            if own_tx:
                self._state.commit_undo_transaction()
            return
        dial = self._ensure_dial_bone(bl, "Smart_Expression", -130.0)
        bl.smart_actions.append(
            SmartBoneAction(
                name="Expressions",
                bone_id=dial.id,
                min_angle=-90.0,
                max_angle=90.0,
                target_type="switch",
                target_id=sw.id,
                switch_ids=[c.id for c in sw.children],
            )
        )
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.select_layer(bl.id)
        self._state.select_bone(dial.id)
        self._refresh_smart_bones()
        self._refresh_moho_actions()
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()

    def _remove_smart_bone_action(self) -> None:
        item = self._smart_list.currentItem()
        bl = self._find_target_bone_layer()
        if item is None or bl is None:
            return
        sid = item.data(Qt.ItemDataRole.UserRole)
        if getattr(self._state, "editing_smart_action_id", None) == sid:
            self._state.exit_smart_bone_action()
        own_tx = self._state.begin_undo_transaction("Remove Smart Bone Action")
        bl.smart_actions = [s for s in bl.smart_actions if s.id != sid]
        if own_tx:
            self._state.commit_undo_transaction()
        self._refresh_smart_bones()
        self._refresh_moho_actions()
        self._state.scene_dirty.emit()

    def _apply_delayed_constraints_chain(self) -> None:
        bl = self._find_target_bone_layer()
        if bl is None or not self._state.selected_bone_id:
            QMessageBox.information(self, "Delayed Constraints", "Select a master bone first.")
            return
        master_id = self._state.selected_bone_id
        own_tx = self._state.begin_undo_transaction("Apply Delayed Constraints Chain")
        # Walk descendants in BFS order and assign progressive frame delays (+2f per step)
        queue = [(master_id, 0)]
        count = 0
        while queue:
            pid, depth = queue.pop(0)
            for b in bl.bones:
                if b.parent_id == pid and b.id != master_id:
                    b.angle_control_bone_id = master_id
                    b.angle_control_scale = 0.85
                    b.angle_control_delay = float((depth + 1) * 2)
                    count += 1
                    queue.append((b.id, depth + 1))
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()
        QMessageBox.information(self, "Delayed Constraints", f"Linked {count} child bone(s) with delayed follow-through.")

    def _refresh_saved_actions(self) -> None:
        from src.ui.icons import make_action_icon
        self._saved_list.clear()
        for name, path, data in list_saved_actions():
            nb = len(data.get("bones", {}))
            dur = int(data.get("duration", 0))
            it = QListWidgetItem(make_action_icon("layer_bone"), f"{name} ({nb} bones, {dur}f)")
            it.setData(Qt.ItemDataRole.UserRole, (str(path), data))
            self._saved_list.addItem(it)

    def _save_current_action(self) -> None:
        bl = self._find_target_bone_layer()
        if bl is None:
            QMessageBox.warning(self, "Save Action", "Select a Bone Character first.")
            return
        from src.ui.components.anchored_prompt import AnchoredTextPrompt
        name = AnchoredTextPrompt.ask(
            self,
            "Save Action Name (Enter = save):",
            placeholder="e.g. Walk_Cycle, Blink, Talk",
            anchor_widget=self._saved_list,
        )
        if not name:
            return
        data = extract_action_from_bone_layer(
            bl,
            name,
            self._save_from_spin.value(),
            self._save_to_spin.value(),
        )
        if not data["bones"] and not data["layer_tracks"] and not data["switches"]:
            QMessageBox.information(self, "Save Action", "No keyframes found in that frame range.")
            return
        save_action_file(data)
        self._refresh_saved_actions()

    def _insert_saved_action(self) -> None:
        item = self._saved_list.currentItem()
        bl = self._find_target_bone_layer()
        if item is None or bl is None:
            return
        _path_str, data = item.data(Qt.ItemDataRole.UserRole)
        own_tx = self._state.begin_undo_transaction("Insert Saved Action")
        count, missing = insert_saved_action_to_bone_layer(bl, data, self._state.current_frame)
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.select_layer(bl.id)
        self._state.scene_dirty.emit()
        if missing:
            QMessageBox.information(
                self,
                "Insert Action",
                f"Inserted {count} keyframes.\nUnmatched bone names (not in target rig): {', '.join(missing[:8])}",
            )

    def _copy_character_action(self) -> None:
        bl = self._find_target_bone_layer()
        if bl is None:
            QMessageBox.warning(self, "Copy Action", "Select a Bone Character first.")
            return
        self._copied_action = extract_action_from_bone_layer(
            bl,
            f"Copy_{bl.name}",
            self._save_from_spin.value(),
            self._save_to_spin.value(),
        )
        QMessageBox.information(
            self,
            "Copied Action",
            f"Copied {len(self._copied_action['bones'])} animated bones from '{bl.name}'.\nSelect another character and click Paste.",
        )

    def _paste_character_action(self) -> None:
        bl = self._find_target_bone_layer()
        if bl is None or self._copied_action is None:
            QMessageBox.warning(self, "Paste Action", "Copy an action from a character first, then select the target character.")
            return
        own_tx = self._state.begin_undo_transaction("Paste Character Action")
        count, missing = insert_saved_action_to_bone_layer(bl, self._copied_action, self._state.current_frame)
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.select_layer(bl.id)
        self._state.scene_dirty.emit()
        if missing:
            QMessageBox.information(
                self,
                "Paste Action",
                f"Pasted {count} keyframes.\nUnmatched bone names: {', '.join(missing[:8])}",
            )

    def _delete_saved_action(self) -> None:
        item = self._saved_list.currentItem()
        if item is None:
            return
        path_str, _data = item.data(Qt.ItemDataRole.UserRole)
        delete_saved_action(Path(path_str))
        self._refresh_saved_actions()
