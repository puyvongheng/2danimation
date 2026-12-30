from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from src.core.model.bones import Bone
from src.core.model.layers import BoneLayer, Layer, VectorLayer
from src.core.model.types import ToolType
from src.state.studio_state import StudioState

if TYPE_CHECKING:
    from src.ui.viewport import ViewportWidget


class BoneBindPanel(QWidget):
    """Guided panel for easily binding bones to whole layers or selected vector points,
    and inspecting/editing which layers or points are currently bound to each bone."""

    def __init__(
        self,
        state: StudioState,
        viewport: ViewportWidget,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.state = state
        self.viewport = viewport
        self._last_snapshot: tuple | None = None
        self._updating_combo = False
        self._remembered_bone: tuple[str, str] | None = None

        self._setup_ui()
        self.apply_theme_styles()

        self.state.document_changed.connect(self._force_refresh)
        self.state.selection_changed.connect(self._force_refresh)
        self.state.scene_dirty.connect(self._force_refresh)
        self.state.tool_changed.connect(self._force_refresh)

        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(250)
        self._poll_timer.timeout.connect(self._poll_selection_changes)
        self._poll_timer.start()

        self._force_refresh()

    # ------------------------------------------------------------------
    # UI Setup
    # ------------------------------------------------------------------
    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        header = QLabel("Bone Bind Assistant (ជំនួយការភ្ជាប់ឆ្អឹង)")
        header.setObjectName("BindHeader")
        root.addWidget(header)

        subtitle = QLabel("១. រើសឆ្អឹង ➔ ២. រើស Object ឬ Points ➔ ៣. ចុច Apply Bind")
        subtitle.setObjectName("BindSub")
        subtitle.setWordWrap(True)
        root.addWidget(subtitle)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        root.addWidget(scroll, 1)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 4, 0)
        layout.setSpacing(8)
        scroll.setWidget(content)

        # --- Step 1: Pick Bone ---
        self._step1_card = self._make_card()
        s1_layout = QVBoxLayout(self._step1_card)
        s1_layout.setContentsMargins(8, 8, 8, 8)
        s1_layout.setSpacing(6)

        s1_title = QLabel("១. ជ្រើសឆ្អឹង (Pick Bone)")
        s1_title.setObjectName("BindTitle")
        s1_layout.addWidget(s1_title)

        self.bone_status_lbl = QLabel("ចុចលើឆ្អឹងនៅលើ Canvas ឬរើសខាងក្រោម")
        self.bone_status_lbl.setWordWrap(True)
        s1_layout.addWidget(self.bone_status_lbl)

        bone_pick_row = QHBoxLayout()
        bone_pick_row.setSpacing(4)
        self.bone_combo = QComboBox()
        self.bone_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.bone_combo.setMinimumContentsLength(10)
        self.bone_combo.currentIndexChanged.connect(self._on_bone_combo_changed)
        bone_pick_row.addWidget(self.bone_combo, 1)

        from PySide6.QtCore import QSize
        from src.ui.modern_icons import make_studio_icon

        self.pick_bone_btn = QPushButton("Pick (B)")
        self.pick_bone_btn.setIcon(make_studio_icon("target", size=14))
        self.pick_bone_btn.setIconSize(QSize(14, 14))
        self.pick_bone_btn.setToolTip("ប្តូរទៅ Select Bone (B) ដើម្បីចុចរើសឆ្អឹងលើ Canvas")
        self.pick_bone_btn.clicked.connect(self._activate_pick_bone)
        bone_pick_row.addWidget(self.pick_bone_btn)
        s1_layout.addLayout(bone_pick_row)
        layout.addWidget(self._step1_card)

        # --- Step 2: Pick Object or Points ---
        self._step2_card = self._make_card()
        s2_layout = QVBoxLayout(self._step2_card)
        s2_layout.setContentsMargins(8, 8, 8, 8)
        s2_layout.setSpacing(6)

        s2_title = QLabel("២. ជ្រើស Object ឬ Points")
        s2_title.setObjectName("BindTitle")
        s2_layout.addWidget(s2_title)

        self.target_status_lbl = QLabel("ចុចលើ Layer/Object ឬអូសរើស Points (G)")
        self.target_status_lbl.setWordWrap(True)
        s2_layout.addWidget(self.target_status_lbl)

        target_btn_row = QHBoxLayout()
        target_btn_row.setSpacing(4)
        self.pick_object_btn = QPushButton("Object")
        self.pick_object_btn.setIcon(make_studio_icon("box", size=14))
        self.pick_object_btn.setIconSize(QSize(14, 14))
        self.pick_object_btn.setToolTip("ចុចរើស Object/Layer លើ Canvas ឬក្នុង Layers Panel")
        self.pick_object_btn.clicked.connect(self._activate_pick_object)
        target_btn_row.addWidget(self.pick_object_btn, 1)

        self.pick_points_btn = QPushButton("Points (G)")
        self.pick_points_btn.setIcon(make_studio_icon("pin_point", size=14))
        self.pick_points_btn.setIconSize(QSize(14, 14))
        self.pick_points_btn.setToolTip("ប្តូរទៅ Select Points (G) ដើម្បីអូសរើស Points លើ Vector")
        self.pick_points_btn.clicked.connect(self._activate_pick_points)
        target_btn_row.addWidget(self.pick_points_btn, 1)
        s2_layout.addLayout(target_btn_row)
        layout.addWidget(self._step2_card)

        # --- Step 3: Apply Actions ---
        action_card = self._make_card()
        act_layout = QVBoxLayout(action_card)
        act_layout.setContentsMargins(8, 8, 8, 8)
        act_layout.setSpacing(6)

        self.apply_btn = QPushButton("Apply Bind (ភ្ជាប់ឆ្អឹង)")
        self.apply_btn.setIcon(make_studio_icon("check", color="#FFFFFF", size=14))
        self.apply_btn.setIconSize(QSize(14, 14))
        self.apply_btn.setMinimumHeight(32)
        self.apply_btn.setStyleSheet(
            "QPushButton { background-color: #2563eb; color: white; font-weight: bold; border-radius: 0px; }"
            "QPushButton:hover { background-color: #1d4ed8; }"
            "QPushButton:disabled { background-color: #334155; color: #64748b; }"
        )
        self.apply_btn.clicked.connect(self._on_apply_bind)
        act_layout.addWidget(self.apply_btn)

        sec_row = QHBoxLayout()
        sec_row.setSpacing(4)
        self.auto_flexi_btn = QPushButton("Auto Flexi-Bind")
        self.auto_flexi_btn.setIcon(make_studio_icon("fx_sparkles", size=14))
        self.auto_flexi_btn.setIconSize(QSize(14, 14))
        self.auto_flexi_btn.setToolTip("ភ្ជាប់ Layer ដែលបានរើសដោយស្វ័យប្រវត្តិទៅតាមចម្ងាយឆ្អឹង")
        self.auto_flexi_btn.clicked.connect(self._on_auto_flexi_bind)
        sec_row.addWidget(self.auto_flexi_btn, 1)

        self.unbind_target_btn = QPushButton("Unbind")
        self.unbind_target_btn.setIcon(make_studio_icon("close", size=13))
        self.unbind_target_btn.setIconSize(QSize(13, 13))
        self.unbind_target_btn.setToolTip("ដកការភ្ជាប់ពី Points ឬ Layer ដែលកំពុងរើស")
        self.unbind_target_btn.clicked.connect(self._on_unbind_selected_target)
        sec_row.addWidget(self.unbind_target_btn)
        act_layout.addLayout(sec_row)

        self.feedback_lbl = QLabel("")
        self.feedback_lbl.setWordWrap(True)
        self.feedback_lbl.setStyleSheet("font-size: 11px; color: #34d399;")
        self.feedback_lbl.hide()
        act_layout.addWidget(self.feedback_lbl)
        layout.addWidget(action_card)

        # --- Step 4: Bound Items Inspector ---
        inspector_card = self._make_card()
        insp_layout = QVBoxLayout(inspector_card)
        insp_layout.setContentsMargins(8, 8, 8, 8)
        insp_layout.setSpacing(6)

        insp_hdr = QHBoxLayout()
        insp_title = QLabel("៣. កំពុងភ្ជាប់នឹងឆ្អឹងនេះ (Bound Items)")
        insp_title.setObjectName("BindTitle")
        insp_hdr.addWidget(insp_title, 1)

        refresh_btn = QPushButton()
        self._refresh_btn = refresh_btn
        refresh_btn.setIcon(make_studio_icon("refresh", size=13))
        refresh_btn.setIconSize(QSize(13, 13))
        refresh_btn.setFixedWidth(26)
        refresh_btn.setToolTip("Refresh list")
        refresh_btn.clicked.connect(self._force_refresh)
        insp_hdr.addWidget(refresh_btn)
        insp_layout.addLayout(insp_hdr)

        self.bound_list_layout = QVBoxLayout()
        self.bound_list_layout.setSpacing(4)
        insp_layout.addLayout(self.bound_list_layout)
        layout.addWidget(inspector_card)

        from src.ui.panels.rigging.quadruped_tools_card import QuadrupedToolsCard
        self.quadruped_card = QuadrupedToolsCard(self.state, self.viewport, content)
        layout.addWidget(self.quadruped_card)

        layout.addStretch(1)

    def _make_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("BindCard")
        card.setFrameShape(QFrame.Shape.StyledPanel)
        return card

    # ------------------------------------------------------------------
    # Data Resolution Helpers
    # ------------------------------------------------------------------
    def _iter_layers_recursive(self, layers: list[Layer]):
        for lyr in layers:
            yield lyr
            children = getattr(lyr, "children", None)
            if children:
                yield from self._iter_layers_recursive(children)

    def _all_bones(self) -> list[tuple[BoneLayer, Bone]]:
        result: list[tuple[BoneLayer, Bone]] = []
        for lyr in self._iter_layers_recursive(self.state.doc.layers):
            if isinstance(lyr, BoneLayer):
                for b in lyr.bones:
                    result.append((lyr, b))
        return result

    def _get_selected_bone(self) -> tuple[BoneLayer, Bone] | None:
        bid = self.state.selected_bone_id
        if bid:
            for b_lyr, b in self._all_bones():
                if b.id == bid:
                    self._remembered_bone = (b_lyr.id, b.id)
                    return (b_lyr, b)
        if self._remembered_bone:
            rem_blid, rem_bid = self._remembered_bone
            for b_lyr, b in self._all_bones():
                if b_lyr.id == rem_blid and b.id == rem_bid:
                    return (b_lyr, b)
            self._remembered_bone = None
        return None

    def _get_selected_points_target(self) -> tuple[VectorLayer, set[tuple[int, int]]] | None:
        pts = set(getattr(self.viewport, "_selected_vector_points", set()) or set())
        if not pts:
            return None
        edit_id = getattr(self.viewport, "_editing_vector_layer_id", None)
        lyr = self.state.doc.find_layer(edit_id) if edit_id else self.state.get_selected_layer()
        if isinstance(lyr, VectorLayer):
            return (lyr, pts)
        return None

    def _get_selected_object_layer(self) -> Layer | None:
        lyr = self.state.get_selected_layer()
        if lyr is None or isinstance(lyr, BoneLayer):
            return None
        return lyr

    # ------------------------------------------------------------------
    # Refresh & Sync
    # ------------------------------------------------------------------
    def _current_snapshot(self) -> tuple:
        pts = getattr(self.viewport, "_selected_vector_points", set()) or set()
        edit_id = getattr(self.viewport, "_editing_vector_layer_id", None)
        return (
            self.state.selected_bone_id,
            self.state.selected_layer_id,
            len(pts),
            tuple(sorted(pts)) if len(pts) <= 32 else len(pts),
            edit_id,
            self.state.active_tool,
            len(self._all_bones()),
            int(self.state.current_frame),
        )

    def _poll_selection_changes(self) -> None:
        if not self.isVisible():
            return
        snap = self._current_snapshot()
        if snap != self._last_snapshot:
            self._refresh()

    def _force_refresh(self, *args) -> None:
        self._last_snapshot = None
        self._refresh()

    def _refresh(self) -> None:
        self._last_snapshot = self._current_snapshot()
        all_bones = self._all_bones()
        sel_bone = self._get_selected_bone()

        # Sync Bone combo without re-triggering selection
        self._updating_combo = True
        try:
            self.bone_combo.clear()
            self.bone_combo.addItem("— រើសឆ្អឹង (Select Bone) —", None)
            selected_idx = 0
            for idx, (b_lyr, b) in enumerate(all_bones, start=1):
                self.bone_combo.addItem(f"{b.name} ({b_lyr.name})", (b_lyr.id, b.id))
                if sel_bone and sel_bone[1].id == b.id:
                    selected_idx = idx
            self.bone_combo.setCurrentIndex(selected_idx)
        finally:
            self._updating_combo = False

        from src.ui.theme import is_light_mode
        light = is_light_mode()
        ok_css = (
            "padding: 5px 7px; border-radius: 0px; background: #ECFDF5; border: 1px solid #10B981; color: #065F46; font-size: 11px;"
            if light else
            "padding: 5px 7px; border-radius: 0px; background: #0f291e; border: 1px solid #10b981; color: #a7f3d0; font-size: 11px;"
        )
        warn_css = (
            "padding: 5px 7px; border-radius: 0px; background: #FFFBEB; border: 1px solid #F59E0B; color: #92400E; font-size: 11px;"
            if light else
            "padding: 5px 7px; border-radius: 0px; background: #1e293b; border: 1px solid #f59e0b; color: #fde68a; font-size: 11px;"
        )
        info_css = (
            "padding: 5px 7px; border-radius: 0px; background: #EFF6FF; border: 1px solid #3B82F6; color: #1E3A8A; font-size: 11px;"
            if light else
            "padding: 5px 7px; border-radius: 0px; background: #1e293b; border: 1px solid #38bdf8; color: #bae6fd; font-size: 11px;"
        )

        # Update Step 1 UI
        if sel_bone:
            b_lyr, bone = sel_bone
            self.bone_status_lbl.setText(f"✅ ឆ្អឹង: <b>{bone.name}</b>  <span style='color:#64748b'>({b_lyr.name})</span>")
            self.bone_status_lbl.setStyleSheet(ok_css)
        else:
            self.bone_status_lbl.setText("ចុចលើឆ្អឹងនៅលើ Canvas ឬរើសក្នុងបញ្ជីខាងក្រោម")
            self.bone_status_lbl.setStyleSheet(warn_css)

        # Update Step 2 UI
        pts_target = self._get_selected_points_target()
        obj_layers = self.state.get_selected_object_layers()
        obj_layer = obj_layers[0] if obj_layers else None

        if pts_target:
            v_lyr, pts = pts_target
            self.target_status_lbl.setText(
                f"✅ Points: <b>{len(pts)} point(s)</b> ក្នុង <b>{v_lyr.name}</b>"
            )
            self.target_status_lbl.setStyleSheet(ok_css)
        elif len(obj_layers) > 1:
            names_preview = ", ".join(o.name for o in obj_layers[:3]) + ("..." if len(obj_layers) > 3 else "")
            self.target_status_lbl.setText(
                f"✅ Objects: <b>{len(obj_layers)} layers</b> <span style='color:#64748b'>({names_preview})</span>"
            )
            self.target_status_lbl.setStyleSheet(ok_css)
        elif obj_layer:
            from src.core.rigging.solver import get_layer_bound_bone_at_frame
            cur_f_num = float(self.state.current_frame)
            eff_bid = get_layer_bound_bone_at_frame(obj_layer, cur_f_num)
            kind = type(obj_layer).__name__.replace("Layer", "")
            bound_note = ""
            if eff_bid:
                bound_note = f" (Attached @F{int(cur_f_num)})" if int(cur_f_num) > 0 else " (Bound)"
            self.target_status_lbl.setText(
                f"✅ Object: <b>{obj_layer.name}</b> <span style='color:#64748b'>({kind}{bound_note})</span>"
            )
            self.target_status_lbl.setStyleSheet(ok_css)
        else:
            self.target_status_lbl.setText("ចុចលើ Object/Layer ឬអូសរើស Points (G) លើ Canvas")
            self.target_status_lbl.setStyleSheet(info_css)

        # Update Step 3 buttons
        from src.core.rigging.solver import get_layer_bound_bone_at_frame
        cur_f_num = float(self.state.current_frame)
        cur_f_int = int(cur_f_num)
        has_target = (pts_target is not None) or bool(obj_layers)
        already_bound = False
        if sel_bone and pts_target:
            v_lyr, pts = pts_target
            bid = sel_bone[1].id
            pt_objs = [
                v_lyr.paths[s_i].points[p_i]
                for s_i, p_i in pts
                if 0 <= s_i < len(v_lyr.paths) and 0 <= p_i < len(v_lyr.paths[s_i].points)
            ]
            already_bound = bool(pt_objs) and all(p.bone_weights.get(bid, 0.0) > 0.0 for p in pt_objs)
        elif sel_bone and obj_layers:
            already_bound = all(get_layer_bound_bone_at_frame(o, cur_f_num) == sel_bone[1].id for o in obj_layers)

        self.apply_btn.setEnabled(bool(sel_bone and has_target and not already_bound))
        if pts_target:
            if already_bound and sel_bone:
                self.apply_btn.setText(f"✓ Bound ({len(pts_target[1])} Points ➔ {sel_bone[1].name})")
            else:
                self.apply_btn.setText(f"✓ Apply Bind ({len(pts_target[1])} Points ➔ {sel_bone[1].name})" if sel_bone else "✓ Apply Bind (Points)")
        elif len(obj_layers) > 1:
            verb = f"Attach @F{cur_f_int}" if cur_f_int > 0 else "Apply Bind"
            if already_bound and sel_bone:
                self.apply_btn.setText(f"✓ Attached ({len(obj_layers)} Layers ➔ {sel_bone[1].name})")
            else:
                self.apply_btn.setText(f"✓ {verb} ({len(obj_layers)} Layers ➔ {sel_bone[1].name})" if sel_bone else f"✓ {verb} ({len(obj_layers)} Layers)")
        elif obj_layer:
            verb = f"Attach @F{cur_f_int}" if cur_f_int > 0 else "Apply Bind"
            if already_bound and sel_bone:
                self.apply_btn.setText(f"✓ Attached ({obj_layer.name} ➔ {sel_bone[1].name})")
            else:
                self.apply_btn.setText(f"✓ {verb} ({obj_layer.name} ➔ {sel_bone[1].name})" if sel_bone else "✓ Apply Bind (Object)")
        else:
            self.apply_btn.setText("✓ Apply Bind / Attach (ភ្ជាប់ឆ្អឹង)")

        self.auto_flexi_btn.setEnabled(obj_layer is not None)
        self.unbind_target_btn.setEnabled(has_target)

        # Update Step 4 Inspector
        self._rebuild_bound_inspector(sel_bone)

    def _rebuild_bound_inspector(self, sel_bone: tuple[BoneLayer, Bone] | None) -> None:
        while self.bound_list_layout.count():
            item = self.bound_list_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        if not sel_bone:
            empty = QLabel("រើសឆ្អឹង ១ សិន ដើម្បីមើលថាវាកំពុងភ្ជាប់ជាមួយ Object ឬ Points ណាខ្លះ។")
            empty.setWordWrap(True)
            empty.setStyleSheet("color: #64748b; font-size: 11px;")
            self.bound_list_layout.addWidget(empty)
            return

        bone_layer, bone = sel_bone
        found_any = False

        from src.core.rigging.solver import get_layer_bound_bone_at_frame
        cur_f_num = float(self.state.current_frame)
        for lyr in self._iter_layers_recursive(self.state.doc.layers):
            if isinstance(lyr, BoneLayer):
                continue

            # 1) Whole-layer binding (rest or animated attach at current frame)
            if get_layer_bound_bone_at_frame(lyr, cur_f_num) == bone.id:
                found_any = True
                self._add_bound_layer_row(lyr, bone_layer)

            # 2) Per-point weights inside VectorLayer
            if isinstance(lyr, VectorLayer):
                bound_pts: set[tuple[int, int]] = set()
                for s_idx, path in enumerate(lyr.paths):
                    for p_idx, pt in enumerate(path.points):
                        if pt.bone_weights.get(bone.id, 0.0) > 0.0:
                            bound_pts.add((s_idx, p_idx))
                if bound_pts:
                    found_any = True
                    self._add_bound_points_row(lyr, bone_layer, bone, bound_pts)

        if not found_any:
            from src.ui.theme import is_light_mode
            none_lbl = QLabel(f"ឆ្អឹង \"{bone.name}\" មិនទាន់បានភ្ជាប់ជាមួយ Object ឬ Points ណាទេ។")
            none_lbl.setWordWrap(True)
            none_lbl.setStyleSheet(f"color: {'#64748B' if is_light_mode() else '#94a3b8'}; font-size: 11px;")
            self.bound_list_layout.addWidget(none_lbl)

    def _add_bound_layer_row(self, lyr: Layer, bone_layer: BoneLayer) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        row_bg = "#F1F5F9" if light else "#1e293b"
        row_bd = "#CBD5E1" if light else "#334155"
        row_fg = "#0F172A" if light else "#e2e8f0"
        row_w = QFrame()
        row_w.setStyleSheet(f"background: {row_bg}; border: 1px solid {row_bd}; border-radius: 0px;")
        row = QHBoxLayout(row_w)
        row.setContentsMargins(6, 4, 6, 4)
        row.setSpacing(4)

        lbl = QLabel(f"📦 {lyr.name} (Whole Layer)")
        lbl.setStyleSheet(f"font-size: 11px; color: {row_fg}; background: transparent; border: none;")
        row.addWidget(lbl, 1)

        sel_btn = QPushButton("Select")
        sel_btn.setToolTip("ជ្រើស Layer នេះ")
        sel_btn.clicked.connect(lambda _=False, lid=lyr.id: self._select_bound_layer(lid))
        row.addWidget(sel_btn)

        unbind_btn = QPushButton("Unbind")
        unbind_btn.setToolTip("ដកការភ្ជាប់ Layer នេះពីឆ្អឹង")
        unbind_btn.clicked.connect(
            lambda _=False, lid=lyr.id, blid=bone_layer.id: self._unbind_layer(lid, blid)
        )
        row.addWidget(unbind_btn)
        self.bound_list_layout.addWidget(row_w)

    def _add_bound_points_row(
        self,
        lyr: VectorLayer,
        bone_layer: BoneLayer,
        bone: Bone,
        bound_pts: set[tuple[int, int]],
    ) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        row_bg = "#F1F5F9" if light else "#1e293b"
        row_bd = "#CBD5E1" if light else "#334155"
        row_fg = "#0F172A" if light else "#e2e8f0"
        row_w = QFrame()
        row_w.setStyleSheet(f"background: {row_bg}; border: 1px solid {row_bd}; border-radius: 0px;")
        row = QHBoxLayout(row_w)
        row.setContentsMargins(6, 4, 6, 4)
        row.setSpacing(4)

        lbl = QLabel(f"📍 {lyr.name} — {len(bound_pts)} point(s)")
        lbl.setStyleSheet(f"font-size: 11px; color: {row_fg}; background: transparent; border: none;")
        row.addWidget(lbl, 1)

        pts_btn = QPushButton("Select Points")
        pts_btn.setToolTip("បង្ហាញ និងរើស Points ទាំងនេះលើ Canvas ដើម្បីកែសម្រួល")
        pts_btn.clicked.connect(
            lambda _=False, lid=lyr.id, pts=set(bound_pts): self._highlight_bound_points(lid, pts)
        )
        row.addWidget(pts_btn)

        unbind_btn = QPushButton("Unbind")
        unbind_btn.setToolTip("ដកការភ្ជាប់ Points ទាំងនេះពីឆ្អឹង")
        unbind_btn.clicked.connect(
            lambda _=False, lid=lyr.id, pts=set(bound_pts), blid=bone_layer.id: self._unbind_points(
                lid, pts, blid
            )
        )
        row.addWidget(unbind_btn)
        self.bound_list_layout.addWidget(row_w)

    # ------------------------------------------------------------------
    # Actions & Handlers
    # ------------------------------------------------------------------
    def _set_feedback(self, msg: str, ok: bool = True) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        color = ("#047857" if light else "#34d399") if ok else ("#B91C1C" if light else "#f87171")
        self.feedback_lbl.setStyleSheet(f"font-size: 11px; color: {color};")
        self.feedback_lbl.setText(msg)
        self.feedback_lbl.show()

    def _on_bone_combo_changed(self, index: int) -> None:
        if self._updating_combo:
            return
        data = self.bone_combo.itemData(index)
        if not data:
            self._remembered_bone = None
            self.state.select_bone(None)
            self._force_refresh()
            return
        bone_layer_id, bone_id = data
        self._remembered_bone = (bone_layer_id, bone_id)
        self.state.select_layer(bone_layer_id)
        self.state.select_bone(bone_id)

    def _activate_pick_bone(self) -> None:
        # If there's a BoneLayer and current layer isn't a BoneLayer, select the first BoneLayer for convenience
        if not isinstance(self.state.get_selected_layer(), BoneLayer):
            bones = self._all_bones()
            if bones:
                self.state.select_layer(bones[0][0].id)
        self.state.set_tool(ToolType.SELECT_BONE)
        self.viewport.setFocus()

    def _activate_pick_object(self) -> None:
        self.state.set_tool(ToolType.TRANSFORM)
        self.viewport.setFocus()

    def _activate_pick_points(self) -> None:
        self.state.set_tool(ToolType.SELECT)
        self.viewport.setFocus()

    def _on_apply_bind(self) -> None:
        sel_bone = self._get_selected_bone()
        if not sel_bone:
            self._set_feedback("សូមជ្រើសឆ្អឹងជាមុនសិន!", ok=False)
            return
        bone_layer, bone = sel_bone

        pts_target = self._get_selected_points_target()
        if pts_target:
            v_lyr, pts = pts_target
            count = self.state.bind_point_subset_to_bone(v_lyr.id, pts, bone_layer.id, bone.id)
            self._set_feedback(f"✅ បានភ្ជាប់ {count} point(s) ពី \"{v_lyr.name}\" ទៅ \"{bone.name}\"")
            self._force_refresh()
            return

        obj_layers = self.state.get_selected_object_layers()
        if obj_layers:
            bound_count = 0
            for obj_layer in obj_layers:
                if isinstance(obj_layer, VectorLayer) and getattr(obj_layer, "mesh_enabled", False):
                    all_pts = {
                        (s_i, p_i)
                        for s_i, vp in enumerate(obj_layer.paths)
                        for p_i in range(len(vp.points))
                    }
                    if all_pts and self.state.bind_point_subset_to_bone(obj_layer.id, all_pts, bone_layer.id, bone.id) > 0:
                        bound_count += 1
                elif self.state.bind_layer_to_specific_bone(obj_layer.id, bone_layer.id, bone.id):
                    bound_count += 1
            if bound_count > 0:
                if len(obj_layers) == 1:
                    self._set_feedback(f"✅ បានភ្ជាប់ \"{obj_layers[0].name}\" ទៅ \"{bone.name}\"")
                else:
                    self._set_feedback(f"✅ បានភ្ជាប់ {bound_count} Layers ទៅ \"{bone.name}\"")
            else:
                self._set_feedback("មិនអាចភ្ជាប់ Layer នេះបានទេ។", ok=False)
            self._force_refresh()
            return

        self._set_feedback("សូមជ្រើស Object ឬ Points ជាមុនសិន!", ok=False)

    def _on_auto_flexi_bind(self) -> None:
        ok = self.state.auto_bind_selected_layer()
        if ok:
            self._set_feedback("✅ បានធ្វើ Auto Flexi-Bind រួចរាល់")
        else:
            self._set_feedback("ត្រូវការ BoneLayer និង Object Layer ដើម្បី Auto Flexi-Bind", ok=False)
        self._force_refresh()

    def _on_unbind_selected_target(self) -> None:
        bone_layers = [lyr for lyr in self._iter_layers_recursive(self.state.doc.layers) if isinstance(lyr, BoneLayer)]
        if not bone_layers:
            return
        sel_bone = self._get_selected_bone()

        def _owner_bl_id_for_bones(bids: set[str]) -> str:
            for bl in bone_layers:
                if any(b.id in bids for b in bl.bones):
                    return bl.id
            return sel_bone[0].id if sel_bone else bone_layers[0].id

        pts_target = self._get_selected_points_target()
        if pts_target:
            v_lyr, pts = pts_target
            used_bids: set[str] = set()
            for s_i, p_i in pts:
                if 0 <= s_i < len(v_lyr.paths) and 0 <= p_i < len(v_lyr.paths[s_i].points):
                    used_bids.update(v_lyr.paths[s_i].points[p_i].bone_weights.keys())
            bone_layer_id = _owner_bl_id_for_bones(used_bids) if not sel_bone else sel_bone[0].id
            count = self.state.bind_point_subset_to_bone(v_lyr.id, pts, bone_layer_id, None)
            self._set_feedback(f"✕ បានដកការភ្ជាប់ {count} point(s) ពី \"{v_lyr.name}\"")
            self._force_refresh()
            return

        obj_layers = self.state.get_selected_object_layers()
        if obj_layers:
            from src.core.rigging.solver import get_layer_bound_bone_at_frame
            cur_f_num = float(self.state.current_frame)
            own_tx = self.state.begin_undo_transaction(f"Unbind {len(obj_layers)} Layer(s)")
            for obj_layer in obj_layers:
                eff_bid = get_layer_bound_bone_at_frame(obj_layer, cur_f_num)
                bids = {b for b in (obj_layer.bound_bone_id, eff_bid) if b}
                bone_layer_id = _owner_bl_id_for_bones(bids)
                self.state.bind_layer_to_specific_bone(obj_layer.id, bone_layer_id, None)
            if own_tx:
                self.state.commit_undo_transaction()
            if len(obj_layers) == 1:
                self._set_feedback(f"✕ បានដកការភ្ជាប់ \"{obj_layers[0].name}\"")
            else:
                self._set_feedback(f"✕ បានដកការភ្ជាប់ {len(obj_layers)} Layers")
            self._force_refresh()

    def _select_bound_layer(self, layer_id: str) -> None:
        self.state.select_layer(layer_id)
        self.state.set_tool(ToolType.TRANSFORM)
        self.viewport.update()

    def _highlight_bound_points(self, layer_id: str, point_keys: set[tuple[int, int]]) -> None:
        self.state.select_layer(layer_id)
        self.state.set_tool(ToolType.SELECT)
        self.viewport._editing_vector_layer_id = layer_id
        self.viewport._selected_vector_points = set(point_keys)
        self.viewport._active_vector_point = next(iter(point_keys), None)
        self.viewport.update()
        self.viewport.setFocus()
        self._set_feedback(f"📍 កំពុងបង្ហាញ {len(point_keys)} point(s) — អាចបន្ថែម ឬដកចេញបាន!")
        self._force_refresh()

    def _unbind_layer(self, layer_id: str, bone_layer_id: str) -> None:
        self.state.bind_layer_to_specific_bone(layer_id, bone_layer_id, None)
        self._set_feedback("✕ បានដកការភ្ជាប់ Layer រួចរាល់")
        self._force_refresh()

    def _unbind_points(self, layer_id: str, point_keys: set[tuple[int, int]], bone_layer_id: str) -> None:
        count = self.state.bind_point_subset_to_bone(layer_id, point_keys, bone_layer_id, None)
        if getattr(self.viewport, "_editing_vector_layer_id", None) == layer_id:
            self.viewport._selected_vector_points -= point_keys
            self.viewport.update()
        self._set_feedback(f"✕ បានដកការភ្ជាប់ {count} point(s) រួចរាល់")
        self._force_refresh()

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        card_bg = "#FFFFFF" if light else "#161b22"
        card_bdr = "#CBD5E1" if light else "#30363d"
        fg = "#0F172A" if light else "#e2e8f0"
        sub = "#475569" if light else "#94a3b8"
        self.setStyleSheet(
            f"QLabel#BindHeader {{ font-weight: bold; font-size: 13px; color: {fg}; background: transparent; border: none; }}"
            f"QLabel#BindSub {{ font-size: 11px; color: {sub}; background: transparent; border: none; }}"
            f"QLabel#BindTitle {{ font-weight: bold; font-size: 12px; color: {fg}; background: transparent; border: none; }}"
            f"QFrame#BindCard {{ background-color: {card_bg}; border: 1px solid {card_bdr}; border-radius: 0px; }}"
            f"QFrame#BindCard QLabel {{ border: none; background: transparent; color: {fg}; }}"
            "QFrame#BindCard QPushButton { padding: 2px 5px; font-size: 11px; }"
        )
        dis_bg = "#E2E8F0" if light else "#334155"
        dis_fg = "#64748B" if light else "#64748b"
        if hasattr(self, "apply_btn"):
            self.apply_btn.setStyleSheet(
                "QPushButton { background-color: #2563eb; color: white; font-weight: bold; border-radius: 0px; }"
                "QPushButton:hover { background-color: #1d4ed8; }"
                f"QPushButton:disabled {{ background-color: {dis_bg}; color: {dis_fg}; border: 1px solid {card_bdr}; }}"
            )
        if hasattr(self, "feedback_lbl"):
            self.feedback_lbl.setStyleSheet(f"font-size: 11px; color: {'#047857' if light else '#34d399'};")
        if hasattr(self, "quadruped_card") and hasattr(self.quadruped_card, "apply_theme_styles"):
            self.quadruped_card.apply_theme_styles()
        # Re-tint status pills cleanly for active theme
        if hasattr(self, "bone_status_lbl"):
            self._last_snapshot = None
            self._force_refresh()

    def refresh_icons(self) -> None:
        from src.ui.modern_icons import make_studio_icon
        for attr, nm, sz, col in (
            ("pick_bone_btn", "target", 14, None),
            ("pick_object_btn", "box", 14, None),
            ("pick_points_btn", "pin_point", 14, None),
            ("apply_btn", "check", 14, "#FFFFFF"),
            ("auto_flexi_btn", "fx_sparkles", 14, None),
            ("unbind_target_btn", "close", 13, None),
            ("_refresh_btn", "refresh", 13, None),
        ):
            w = getattr(self, attr, None)
            if w is not None:
                w.setIcon(make_studio_icon(nm, color=col, size=sz))
        if hasattr(self, "quadruped_card") and hasattr(self.quadruped_card, "refresh_icons"):
            self.quadruped_card.refresh_icons()
