"""Focused Quadruped & Pro Rigging Tools card embedded in BoneBindPanel.

Exposes 1-click UI for:
- Auto-Mirror Bone + Art (L <-> R / _Near <-> _Far) with auto-darken
- 1-Click Physics Presets (Fluffy Tail, Soft Ear, Hair, Cape, Off)
- Auto Seamless Joint / Patch Layer (single or all joints)
- Foot-Plant / No-Slide Lock across [From, To] frames
- Smart Bone Spine Dial (Coil <-> Extend)
- Quadruped Action Presets (Gallop, Leap Arc, Crouch, Tail Wave)
- Pose Library Cards (Save / Load / Delete with rendered thumbnail cards)
"""
from __future__ import annotations

import copy
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.core.model.document import Document
from src.core.model.layers import BoneLayer
from src.core.rigging.actions import apply_action_to_bone_layer
from src.core.rigging.pose_library import (
    apply_pose_to_bone_layer,
    delete_pose_file,
    ensure_default_quadruped_poses,
    extract_pose_from_bone_layer,
    list_saved_poses,
    save_pose_file,
)
from src.core.rigging.rig_tools import (
    PHYSICS_PRESETS,
    apply_physics_preset,
    auto_patch_all_joints,
    create_seamless_joint_patch,
    create_smart_spine_dial,
    lock_foot_plant,
    mirror_bone_and_art,
    weld_bone_chain_to_flexi_skin,
)
from src.ui.components.anchored_prompt import AnchoredTextPrompt
from src.ui.components.spinner import MathSpinBox as QSpinBox

if TYPE_CHECKING:
    from src.state.studio_state import StudioState
    from src.ui.viewport import ViewportWidget


def _render_pose_card_icon(bl: BoneLayer, pose_data: dict, size: int = 72) -> QIcon:
    """Render a crisp miniature pose preview card onto a theme-matched square tile."""
    from src.engine.renderer import render_document_frame
    from src.ui.theme import is_light_mode

    img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(QColor("#F1F5F9" if is_light_mode() else "#1E293B"))
    try:
        clone = copy.deepcopy(bl)
        clone.tracks["x"].keyframes.clear()
        clone.tracks["y"].keyframes.clear()
        clone.tracks["scale_x"].keyframes.clear()
        clone.tracks["scale_y"].keyframes.clear()
        clone.tracks["x"].default_value = size * 0.5
        clone.tracks["y"].default_value = size * 0.54
        clone.tracks["scale_x"].default_value = 0.22
        clone.tracks["scale_y"].default_value = 0.22
        clone.bone_tracks.clear()
        apply_pose_to_bone_layer(clone, pose_data, 0, include_root_dy=False)
        doc = Document(width=size, height=size)
        doc.layers = [clone]
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        render_document_frame(p, doc, 0, show_bones=False, draw_stage_bg=False, display_quality="full")
        p.end()
    except Exception:
        pass
    return QIcon(QPixmap.fromImage(img))


class QuadrupedToolsCard(QFrame):
    """Compact 1-click Quadruped & Pro Rigging Tools card."""

    def __init__(self, state: StudioState, viewport: ViewportWidget, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.state = state
        self.viewport = viewport
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self._build_ui()
        self.apply_theme_styles()
        ensure_default_quadruped_poses()
        self._refresh_poses()

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        bg = "#FFFFFF" if light else "#161b22"
        bdr = "#CBD5E1" if light else "#30363d"
        fg = "#0F172A" if light else "#f8fafc"
        sub = "#475569" if light else "#94a3b8"
        list_bg = "#F8FAFC" if light else "#0d1117"
        self.setStyleSheet(
            f"QFrame {{ background-color: {bg}; border: 1px solid {bdr}; border-radius: 0px; }}"
            f"QLabel {{ border: none; background: transparent; color: {fg}; }}"
            "QPushButton { padding: 2px 4px; font-size: 10px; }"
        )
        if hasattr(self, "_pose_lbl"):
            self._pose_lbl.setStyleSheet(f"font-size: 10px; color: {sub};")
        for attr in ("_phys_lbl", "_act_lbl"):
            if hasattr(self, attr):
                getattr(self, attr).setStyleSheet(f"font-size: 10px; color: {sub};")
        if hasattr(self, "_pose_list"):
            self._pose_list.setStyleSheet(
                f"QListWidget {{ background: {list_bg}; border: 1px solid {bdr}; border-radius: 0px; font-size: 10px; color: {fg}; }}"
            )
            self._refresh_poses()

    def refresh_icons(self) -> None:
        from src.ui.modern_icons import make_studio_icon
        for btn, nm, sz in getattr(self, "_ico_btns", []):
            btn.setIcon(make_studio_icon(nm, size=sz))

    def _build_ui(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(6)

        from src.ui.modern_icons import make_studio_icon

        title = QLabel("Quadruped & Pro Rig Tools (ឧបករណ៍សត្វ 4 ជើង)")
        title.setStyleSheet("font-weight: bold; font-size: 12px;")
        lay.addWidget(title)

        # --- Row 1: Mirror + Seamless Patch + Smart Spine Dial ---
        grid = QGridLayout()
        grid.setSpacing(4)

        self._ico_btns: list[tuple[QPushButton, str, int]] = []
        b_mirror = QPushButton("Mirror L↔R")
        b_mirror.setMinimumWidth(0)
        b_mirror.setIcon(make_studio_icon("mirror", size=14))
        b_mirror.setIconSize(QSize(14, 14))
        b_mirror.setToolTip("Clone selected bone subtree & art to opposite side (_Near↔_Far), auto-darken & put behind")
        b_mirror.clicked.connect(self._on_mirror)
        grid.addWidget(b_mirror, 0, 0)
        self._ico_btns.append((b_mirror, "mirror", 14))

        b_dial = QPushButton("Spine Dial")
        b_dial.setMinimumWidth(0)
        b_dial.setIcon(make_studio_icon("bolt", size=14))
        b_dial.setIconSize(QSize(14, 14))
        b_dial.setToolTip("Create Smart Bone Spine Dial (Arch/Coil ↔ Extend spine + tail + head together)")
        b_dial.clicked.connect(self._on_spine_dial)
        grid.addWidget(b_dial, 0, 1)
        self._ico_btns.append((b_dial, "bolt", 14))

        b_patch = QPushButton("Patch Joint")
        b_patch.setMinimumWidth(0)
        b_patch.setIcon(make_studio_icon("bandage", size=14))
        b_patch.setIconSize(QSize(14, 14))
        b_patch.setToolTip("Create stroke-free color-matched patch over selected joint to hide creases")
        b_patch.clicked.connect(self._on_patch_joint)
        grid.addWidget(b_patch, 1, 0)
        self._ico_btns.append((b_patch, "bandage", 14))

        b_patch_all = QPushButton("Patch All")
        b_patch_all.setMinimumWidth(0)
        b_patch_all.setIcon(make_studio_icon("bandage", size=14))
        b_patch_all.setIconSize(QSize(14, 14))
        b_patch_all.setToolTip("Auto-create seamless joint patch layers on all limbs/tail")
        b_patch_all.clicked.connect(self._on_patch_all)
        grid.addWidget(b_patch_all, 1, 1)
        self._ico_btns.append((b_patch_all, "bandage", 14))

        b_skin = QPushButton("Seamless Skin (Flexi-Bind)")
        b_skin.setIcon(make_studio_icon("mesh_skin", size=14))
        b_skin.setIconSize(QSize(14, 14))
        self._ico_btns.append((b_skin, "mesh_skin", 14))
        b_skin.setToolTip("Merge selected bone chain's rigid parts into ONE continuous smooth-bending skinned mesh (no sausage rings!)")
        b_skin.clicked.connect(self._on_weld_skin)
        grid.addWidget(b_skin, 2, 0, 1, 2)

        lay.addLayout(grid)

        # --- Row 2: 1-Click Physics Presets ---
        lbl_phys = QLabel("Physics Presets (ចុច 1 ដងដាក់លើឆ្អឹង+កន្ទុយ):")
        self._phys_lbl = lbl_phys
        lbl_phys.setStyleSheet("font-size: 10px; color: #94a3b8;")
        lay.addWidget(lbl_phys)

        phys_row = QHBoxLayout()
        phys_row.setSpacing(3)
        for pid, short in [
            ("fluffy_tail", "Tail"),
            ("soft_ear", "Ear"),
            ("hair", "Hair"),
            ("cape", "Cape"),
            ("off", "Off"),
        ]:
            btn = QPushButton(short)
            btn.setToolTip(f"Apply {PHYSICS_PRESETS[pid]['label']} bone dynamics preset to selected bone chain")
            btn.clicked.connect(lambda _=False, p=pid: self._on_physics_preset(p))
            phys_row.addWidget(btn)
        lay.addLayout(phys_row)

        # --- Row 3: Foot-Plant / No-Slide Lock ---
        fp_row = QHBoxLayout()
        fp_row.setSpacing(3)
        fp_row.addWidget(QLabel("Plant F:"))
        self._fp_from = QSpinBox()
        self._fp_from.setRange(0, 5000)
        self._fp_from.setValue(0)
        self._fp_from.setFixedWidth(54)
        fp_row.addWidget(self._fp_from)
        fp_row.addWidget(QLabel("→"))
        self._fp_to = QSpinBox()
        self._fp_to.setRange(0, 5000)
        self._fp_to.setValue(12)
        self._fp_to.setFixedWidth(54)
        fp_row.addWidget(self._fp_to)
        b_plant = QPushButton("Lock Foot")
        b_plant.setIcon(make_studio_icon("paw", size=14))
        b_plant.setIconSize(QSize(14, 14))
        self._ico_btns.append((b_plant, "paw", 14))
        b_plant.setToolTip("Lock selected foot/shin IK target in world X/Y so paw never slides on ground")
        b_plant.clicked.connect(self._on_lock_foot)
        fp_row.addWidget(b_plant, 1)
        lay.addLayout(fp_row)

        # --- Row 4: Quadruped Action Presets ---
        lbl_act = QLabel("Quadruped Actions (ដាក់ចលនាសត្វ 4 ជើង):")
        self._act_lbl = lbl_act
        lbl_act.setStyleSheet("font-size: 10px; color: #94a3b8;")
        lay.addWidget(lbl_act)

        act_grid = QGridLayout()
        act_grid.setSpacing(3)
        for i, (aid, label, span) in enumerate([
            ("gallop", "Gallop", 40),
            ("leap_arc", "Leap Arc", None),
            ("crouch", "Crouch", None),
            ("tail_wind_wave", "Tail Wave", 48),
        ]):
            btn = QPushButton(label)
            btn.setToolTip(f"Apply '{aid}' preset keyframes starting at current frame")
            btn.clicked.connect(lambda _=False, a=aid, sp=span: self._on_apply_action(a, sp))
            act_grid.addWidget(btn, i // 2, i % 2)
        lay.addLayout(act_grid)

        # --- Row 5: Pose Library Cards ---
        pose_hdr = QHBoxLayout()
        pose_lbl = QLabel("Pose Library Cards (រក្សាទុក Pose):")
        self._pose_lbl = pose_lbl
        pose_lbl.setStyleSheet("font-size: 10px; color: #94a3b8;")
        pose_hdr.addWidget(pose_lbl, 1)
        self._pose_root_chk = QCheckBox("+Y")
        self._pose_root_chk.setChecked(True)
        self._pose_root_chk.setToolTip("Include vertical body height offset (e.g. Leap Apex jump height)")
        pose_hdr.addWidget(self._pose_root_chk)
        lay.addLayout(pose_hdr)

        self._pose_list = QListWidget()
        self._pose_list.setViewMode(QListWidget.ViewMode.IconMode)
        self._pose_list.setIconSize(QSize(56, 56))
        self._pose_list.setGridSize(QSize(72, 78))
        self._pose_list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self._pose_list.setMinimumHeight(110)
        self._pose_list.setMaximumHeight(185)
        self._pose_list.setStyleSheet(
            "QListWidget { background: #0d1117; border: 1px solid #30363d; border-radius: 0px; font-size: 10px; }"
        )
        self._pose_list.itemDoubleClicked.connect(lambda _it: self._on_apply_pose())
        lay.addWidget(self._pose_list)

        pose_btns = QHBoxLayout()
        pose_btns.setSpacing(3)
        b_save_pose = QPushButton("Save Pose")
        b_save_pose.setIcon(make_studio_icon("save", size=13))
        b_save_pose.setIconSize(QSize(13, 13))
        b_save_pose.clicked.connect(self._on_save_pose)
        self._ico_btns.append((b_save_pose, "save", 13))
        b_apply_pose = QPushButton("Apply @ F")
        b_apply_pose.setIcon(make_studio_icon("play_outline", size=13))
        b_apply_pose.setIconSize(QSize(13, 13))
        b_apply_pose.clicked.connect(self._on_apply_pose)
        self._ico_btns.append((b_apply_pose, "play_outline", 13))
        b_del_pose = QPushButton()
        b_del_pose.setIcon(make_studio_icon("trash", size=13))
        b_del_pose.setIconSize(QSize(13, 13))
        self._ico_btns.append((b_del_pose, "trash", 13))
        b_del_pose.setToolTip("Delete Pose Card")
        b_del_pose.setFixedWidth(30)
        b_del_pose.clicked.connect(self._on_delete_pose)
        pose_btns.addWidget(b_save_pose)
        pose_btns.addWidget(b_apply_pose)
        pose_btns.addWidget(b_del_pose)
        lay.addLayout(pose_btns)

        self._status = QLabel("")
        self._status.setWordWrap(True)
        self._status.setStyleSheet("font-size: 10px; color: #34d399;")
        self._status.hide()
        lay.addWidget(self._status)

    def _msg(self, text: str, ok: bool = True) -> None:
        from src.ui.theme import is_light_mode
        col = ("#047857" if ok else "#DC2626") if is_light_mode() else ("#34d399" if ok else "#f87171")
        self._status.setStyleSheet(f"font-size: 10px; color: {col};")
        self._status.setText(text)
        self._status.show()

    def _active_bone_layer(self) -> BoneLayer | None:
        lyr = self.state.get_selected_layer()
        if isinstance(lyr, BoneLayer):
            return lyr
        if lyr is not None:
            enc = self.state._find_enclosing_bone_layer(lyr.id)
            if isinstance(enc, BoneLayer):
                return enc
        for root in self.state.doc.layers:
            if isinstance(root, BoneLayer):
                return root
        return None

    def _on_mirror(self) -> None:
        bl = self._active_bone_layer()
        bid = self.state.selected_bone_id
        if bl is None or not bid:
            self._msg("សូមជ្រើសឆ្អឹង (_Near/_R) ជាមុនសិន!", ok=False)
            return
        own_tx = self.state.begin_undo_transaction("Mirror Bone & Art")
        nbones, nlayers = mirror_bone_and_art(bl, bid)
        if not nbones:
            if own_tx:
                self.state._undo_tx = None
            self._msg("រកមិនឃើញឆ្អឹងសម្រាប់ Mirror ទេ។", ok=False)
            return
        if own_tx:
            self.state.commit_undo_transaction()
        self.state.select_bone(nbones[0].id)
        self.state.document_changed.emit()
        self.state.scene_dirty.emit()
        self._msg(f"🪞 Mirror រួច: {len(nbones)} bone(s), {len(nlayers)} art layer(s)")

    def _on_physics_preset(self, preset_id: str) -> None:
        bl = self._active_bone_layer()
        ids = list(self.state.selected_bone_ids or ())
        if not ids and self.state.selected_bone_id:
            ids = [self.state.selected_bone_id]
        if bl is None or not ids:
            self._msg("សូមជ្រើសឆ្អឹង (ដូចជា Tail_1 ឬ Ear) មុនសិន!", ok=False)
            return
        own_tx = self.state.begin_undo_transaction(f"Physics Preset: {preset_id}")
        cnt = apply_physics_preset(bl, ids, preset_id, include_children=True)
        if own_tx:
            self.state.commit_undo_transaction()
        self.state.scene_dirty.emit()
        self._msg(f"💨 Applied '{PHYSICS_PRESETS[preset_id]['label']}' on {cnt} bone(s)")

    def _on_patch_joint(self) -> None:
        bl = self._active_bone_layer()
        bid = self.state.selected_bone_id
        if bl is None or not bid:
            self._msg("សូមជ្រើសឆ្អឹងសន្លាក់ (Shin/Thigh/Tail) មុនសិន!", ok=False)
            return
        own_tx = self.state.begin_undo_transaction("Patch Joint")
        patch = create_seamless_joint_patch(bl, bid)
        if patch is None:
            if own_tx:
                self.state._undo_tx = None
            self._msg("មិនអាចបង្កើត Patch បានទេ។", ok=False)
            return
        if own_tx:
            self.state.commit_undo_transaction()
        self.state.document_changed.emit()
        self.state.scene_dirty.emit()
        self._msg(f"🩹 បង្កើត Patch: {patch.name}")

    def _on_patch_all(self) -> None:
        bl = self._active_bone_layer()
        if bl is None:
            self._msg("ត្រូវការ BoneLayer ជាមុនសិន!", ok=False)
            return
        own_tx = self.state.begin_undo_transaction("Patch All Joints")
        cnt = auto_patch_all_joints(bl)
        if own_tx:
            self.state.commit_undo_transaction()
        self.state.document_changed.emit()
        self.state.scene_dirty.emit()
        self._msg(f"🩹 បង្កើត Seamless Joint Patches: {cnt} សន្លាក់")

    def _on_weld_skin(self) -> None:
        bl = self._active_bone_layer()
        ids = list(self.state.selected_bone_ids or ())
        if not ids and self.state.selected_bone_id:
            ids = [self.state.selected_bone_id]
        if bl is None or not ids:
            self._msg("សូមជ្រើសឆ្អឹង chain (ដូចជា Tail_1 ឬ Thigh_F_Near) ជាមុនសិន!", ok=False)
            return
        own_tx = self.state.begin_undo_transaction("Weld Flexi-Skin")
        skin = weld_bone_chain_to_flexi_skin(bl, ids, use_liquid_blend=True)
        if skin is None:
            if own_tx:
                self.state._undo_tx = None
            self._msg("រកមិនឃើញ Vector parts ដែលភ្ជាប់នឹងឆ្អឹងនេះទេ។", ok=False)
            return
        if own_tx:
            self.state.commit_undo_transaction()
        self.state.document_changed.emit()
        self.state.scene_dirty.emit()
        self._msg(f"🧬 Merged & Flexi-Skinned: {skin.name} ({len(skin.paths)} path(s), ZERO seams!)")

    def _on_lock_foot(self) -> None:
        bl = self._active_bone_layer()
        bid = self.state.selected_bone_id
        if bl is None or not bid:
            self._msg("សូមជ្រើសឆ្អឹងជើង (Shin / Paw) មុនសិន!", ok=False)
            return
        s_f = self._fp_from.value()
        e_f = max(s_f, self._fp_to.value())
        own_tx = self.state.begin_undo_transaction("Lock Foot Plant")
        cnt = lock_foot_plant(bl, bid, s_f, e_f)
        if own_tx:
            self.state.commit_undo_transaction()
        self.state.document_changed.emit()
        self.state.scene_dirty.emit()
        self._msg(f"🐾 Locked Foot F{s_f}→F{e_f} ({cnt} keys, no-slide!)")

    def _on_spine_dial(self) -> None:
        bl = self._active_bone_layer()
        if bl is None:
            self._msg("ត្រូវការ BoneLayer ជាមុនសិន!", ok=False)
            return
        own_tx = self.state.begin_undo_transaction("Create Smart Spine Dial")
        res = create_smart_spine_dial(bl)
        if res is None:
            if own_tx:
                self.state._undo_tx = None
            self._msg("រកមិនឃើញឆ្អឹង Spine/Tail/Head ក្នុង Rig នេះទេ។", ok=False)
            return
        dial, _sas = res
        if own_tx:
            self.state.commit_undo_transaction()
        self.state.select_layer(bl.id)
        self.state.select_bone(dial.id)
        self.state.document_changed.emit()
        self.state.scene_dirty.emit()
        self._msg(f"⚡ Created Smart Dial: {dial.name} (Coil ↔ Extend)")

    def _on_apply_action(self, action_id: str, span: int | None) -> None:
        bl = self._active_bone_layer()
        if bl is None:
            self._msg("ត្រូវការ BoneLayer (Red Fox / Dog / Cat)!", ok=False)
            return
        f0 = int(self.state.current_frame)
        end_f = (f0 + span) if span is not None else None
        own_tx = self.state.begin_undo_transaction(f"Apply Action: {action_id}")
        cnt = apply_action_to_bone_layer(bl, action_id, start_frame=f0, end_frame=end_f)
        if own_tx:
            self.state.commit_undo_transaction()
        self.state.select_layer(bl.id)
        self.state.document_changed.emit()
        self.state.scene_dirty.emit()
        self._msg(f"▶ Applied '{action_id}' @ F{f0} ({cnt} keys)")

    def _refresh_poses(self) -> None:
        self._pose_list.clear()
        bl = self._active_bone_layer()
        cache = getattr(self, "_pose_ico_cache", None)
        if cache is None:
            cache = {}
            self._pose_ico_cache = cache
        for name, path, data in list_saved_poses():
            label = str(data.get("label") or name)
            png_path = path.with_suffix(".png")
            if png_path.exists():
                ico = QIcon(str(png_path))
            elif bl is not None:
                ck = (bl.name, len(bl.bones), str(path))
                ico = cache.get(ck)
                if ico is None:
                    ico = _render_pose_card_icon(bl, data, size=64)
                    cache[ck] = ico
            else:
                ico = QIcon()
            it = QListWidgetItem(ico, label)
            it.setData(Qt.ItemDataRole.UserRole, (str(path), data))
            self._pose_list.addItem(it)

    def _on_save_pose(self) -> None:
        bl = self._active_bone_layer()
        if bl is None:
            self._msg("ត្រូវការ BoneLayer ដើម្បីរក្សាទុក Pose!", ok=False)
            return
        name = AnchoredTextPrompt.ask(
            self,
            "Pose Card Name:",
            placeholder="e.g. Coil, Leap_Apex",
            anchor_widget=self._pose_list,
        )
        if not name:
            return
        data = extract_pose_from_bone_layer(bl, name, int(self.state.current_frame))
        out_path = save_pose_file(data)
        ico = _render_pose_card_icon(bl, data, size=96)
        ico.pixmap(96, 96).save(str(out_path.with_suffix(".png")))
        self._refresh_poses()
        self._msg(f"💾 Saved pose card: {name}")

    def _on_apply_pose(self) -> None:
        it = self._pose_list.currentItem()
        bl = self._active_bone_layer()
        if it is None or bl is None:
            self._msg("សូមជ្រើស Pose Card និង BoneLayer!", ok=False)
            return
        _pstr, data = it.data(Qt.ItemDataRole.UserRole)
        f0 = int(self.state.current_frame)
        own_tx = self.state.begin_undo_transaction(f"Apply Pose: {data.get('name', 'Pose')}")
        cnt = apply_pose_to_bone_layer(bl, data, f0, include_root_dy=self._pose_root_chk.isChecked())
        if own_tx:
            self.state.commit_undo_transaction()
        self.state.document_changed.emit()
        self.state.scene_dirty.emit()
        self._msg(f"✅ Applied pose '{data.get('label') or data.get('name')}' @ F{f0} ({cnt} keys)")

    def _on_delete_pose(self) -> None:
        it = self._pose_list.currentItem()
        if it is None:
            return
        pstr, _data = it.data(Qt.ItemDataRole.UserRole)
        p = Path(pstr)
        delete_pose_file(p)
        p.with_suffix(".png").unlink(missing_ok=True)
        self._refresh_poses()
