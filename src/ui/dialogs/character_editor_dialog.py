from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)
from src.ui.components.spinner import MathDoubleSpinBox as QDoubleSpinBox, MathSpinBox as QSpinBox
from src.ui.modern_icons import make_studio_icon

from src.core.math.vec2 import Vec2
from src.core.model.bones import Bone
from src.core.model.document import Document
from src.core.model.layers import BoneLayer, VectorLayer
from src.core.rigging.solver import auto_bind_vector_layer_to_bones, solve_bone_layer_poses
from src.core.serialization.project_io import (
    get_character_library_dir,
    sanitize_project_folder_name,
    save_project,
)
from src.engine.renderer import _render_layer
from src.state.studio_state import StudioState


class _CharacterPreviewWidget(QWidget):
    """Live visual preview of the character rig & highlighted selected bone."""

    def __init__(self, rig: BoneLayer, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._rig = rig
        self.selected_bone_id: str | None = None
        self.setMinimumSize(240, 320)

    def paintEvent(self, _event) -> None:
        from src.ui.theme import is_light_mode

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.fillRect(self.rect(), QColor("#E8ECF1") if is_light_mode() else QColor("#1E222A"))

        poses = solve_bone_layer_poses(self._rig, 0.0, use_rest_pose=False)
        if poses:
            xs = [bp.origin.x for bp in poses.values()] + [bp.tip.x for bp in poses.values()]
            ys = [bp.origin.y for bp in poses.values()] + [bp.tip.y for bp in poses.values()]
            bw = max(120.0, max(xs) - min(xs) + 140.0)
            bh = max(160.0, max(ys) - min(ys) + 160.0)
            cx = (min(xs) + max(xs)) / 2.0
            cy = (min(ys) + max(ys)) / 2.0
            scale = min((self.width() - 24) / bw, (self.height() - 24) / bh)
        else:
            cx, cy, scale = 0.0, 0.0, 0.7

        p.translate(self.width() / 2.0, self.height() / 2.0)
        p.scale(scale, scale)

        saved_x, saved_y = self._rig.tracks["x"].default_value, self._rig.tracks["y"].default_value
        saved_kx, saved_ky = self._rig.tracks["x"].keyframes, self._rig.tracks["y"].keyframes
        self._rig.tracks["x"].default_value = -cx
        self._rig.tracks["y"].default_value = -cy
        self._rig.tracks["x"].keyframes = []
        self._rig.tracks["y"].keyframes = []
        try:
            _render_layer(p, self._rig, 0.0, show_bones=True, selected_bone_id=self.selected_bone_id)
        finally:
            self._rig.tracks["x"].default_value = saved_x
            self._rig.tracks["y"].default_value = saved_y
            self._rig.tracks["x"].keyframes = saved_kx
            self._rig.tracks["y"].keyframes = saved_ky
        p.end()


class CharacterEditorDialog(QDialog):
    """Popup Character & Bone Rig Editor to edit bones, part bindings, and save character."""

    def __init__(self, bone_layer: BoneLayer, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._rig = bone_layer
        self._state = state
        self._updating = False
        self.setWindowTitle(f"Character Rig Editor — {bone_layer.name}")
        self.resize(980, 540)

        root = QVBoxLayout(self)

        # Top character name bar
        top_row = QHBoxLayout()
        top_row.addWidget(QLabel("Character Name:"))
        self._char_name_edit = QLineEdit(bone_layer.name)
        self._char_name_edit.editingFinished.connect(self._on_char_name_changed)
        top_row.addWidget(self._char_name_edit)
        root.addLayout(top_row)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left: Bones list + Bone Inspector
        left_box = QGroupBox("Bones Hierarchy & Properties")
        left_layout = QVBoxLayout(left_box)
        self._bone_list = QListWidget()
        self._bone_list.currentRowChanged.connect(self._on_bone_selected)
        left_layout.addWidget(self._bone_list)

        bone_btns = QHBoxLayout()
        add_b = QPushButton("+ Add Bone")
        add_b.setIcon(make_studio_icon("plus", size=13))
        add_b.setIconSize(QSize(13, 13))
        add_b.clicked.connect(self._add_bone)
        del_b = QPushButton("- Delete Bone")
        del_b.setIcon(make_studio_icon("close", size=13))
        del_b.setIconSize(QSize(13, 13))
        del_b.clicked.connect(self._delete_bone)
        bone_btns.addWidget(add_b)
        bone_btns.addWidget(del_b)
        left_layout.addLayout(bone_btns)

        bform = QFormLayout()
        self._b_name = QLineEdit()
        self._b_name.editingFinished.connect(self._apply_bone_edits)
        self._b_parent = QComboBox()
        self._b_parent.currentIndexChanged.connect(self._apply_bone_edits)
        self._b_angle = self._spin(-3600, 3600, 2.0)
        self._b_length = self._spin(5, 1000, 5.0)
        self._b_strength = self._spin(10, 1000, 10.0)
        bform.addRow("Bone Name:", self._b_name)
        bform.addRow("Parent Bone:", self._b_parent)
        bform.addRow("Rest Angle:", self._b_angle)
        bform.addRow("Length:", self._b_length)
        bform.addRow("Strength:", self._b_strength)
        left_layout.addLayout(bform)
        splitter.addWidget(left_box)

        # Right: Body Parts & Bone Binding
        right_box = QGroupBox("Body Parts & Bone Binding")
        right_layout = QVBoxLayout(right_box)
        self._parts_tree = QTreeWidget()
        self._parts_tree.setHeaderLabels(["Body Part", "Type", "Bound To Bone"])
        self._parts_tree.setColumnWidth(0, 160)
        self._parts_tree.setColumnWidth(1, 70)
        right_layout.addWidget(self._parts_tree)

        bind_btn = QPushButton("Auto-Bind All Vector Parts to Bones")
        bind_btn.setIcon(make_studio_icon("bind", size=13))
        bind_btn.setIconSize(QSize(13, 13))
        bind_btn.clicked.connect(self._auto_bind_all)
        right_layout.addWidget(bind_btn)
        splitter.addWidget(right_box)

        # Live Character Preview
        preview_box = QGroupBox("Character Preview")
        preview_layout = QVBoxLayout(preview_box)
        self._preview = _CharacterPreviewWidget(bone_layer, self)
        preview_layout.addWidget(self._preview)
        splitter.addWidget(preview_box)

        root.addWidget(splitter, stretch=1)

        # Bottom action buttons
        bottom = QHBoxLayout()
        save_btn = QPushButton("Save Character (.anim)...")
        save_btn.setIcon(make_studio_icon("save", size=13))
        save_btn.setIconSize(QSize(13, 13))
        save_btn.clicked.connect(self._save_character)
        close_btn = QPushButton("Apply & Close")
        close_btn.setIcon(make_studio_icon("check", size=13))
        close_btn.setIconSize(QSize(13, 13))
        close_btn.clicked.connect(self._apply_and_close)
        bottom.addWidget(save_btn)
        bottom.addStretch()
        bottom.addWidget(close_btn)
        root.addLayout(bottom)

        self._refresh_bones()
        self._refresh_parts()

    def _spin(self, lo: float, hi: float, step: float) -> QDoubleSpinBox:
        s = QDoubleSpinBox()
        s.setRange(lo, hi)
        s.setSingleStep(step)
        s.valueChanged.connect(self._apply_bone_edits)
        return s

    def _refresh_bones(self) -> None:
        self._updating = True
        curr_row = self._bone_list.currentRow()
        self._bone_list.clear()
        for b in self._rig.bones:
            item = QListWidgetItem(f"{b.name}  (len={b.length:.0f}, ang={b.angle:.0f}°)")
            item.setData(Qt.ItemDataRole.UserRole, b.id)
            self._bone_list.addItem(item)
        if self._rig.bones:
            self._bone_list.setCurrentRow(max(0, min(curr_row, len(self._rig.bones) - 1)))
        self._updating = False
        self._on_bone_selected(self._bone_list.currentRow())

    def _on_bone_selected(self, row: int) -> None:
        if row < 0 or row >= len(self._rig.bones):
            return
        self._updating = True
        bone = self._rig.bones[row]
        self._b_name.setText(bone.name)
        self._b_parent.clear()
        self._b_parent.addItem("(None / Root)", None)
        sel_idx = 0
        for b in self._rig.bones:
            if b.id == bone.id:
                continue
            self._b_parent.addItem(b.name, b.id)
            if b.id == bone.parent_id:
                sel_idx = self._b_parent.count() - 1
        self._b_parent.setCurrentIndex(sel_idx)
        self._b_angle.setValue(bone.angle)
        self._b_length.setValue(bone.length)
        self._b_strength.setValue(bone.strength)
        self._preview.selected_bone_id = bone.id
        self._preview.update()
        self._updating = False

    def _apply_bone_edits(self, *_args) -> None:
        if self._updating:
            return
        row = self._bone_list.currentRow()
        if row < 0 or row >= len(self._rig.bones):
            return
        bone = self._rig.bones[row]
        own_tx = self._state.begin_undo_transaction("Edit Character Bone")
        bone.name = self._b_name.text().strip() or bone.name
        bone.parent_id = self._b_parent.currentData()
        bone.angle = self._b_angle.value()
        bone.length = self._b_length.value()
        bone.rest_length = bone.length
        bone.strength = self._b_strength.value()
        if own_tx:
            self._state.commit_undo_transaction()
        self._bone_list.item(row).setText(f"{bone.name}  (len={bone.length:.0f}, ang={bone.angle:.0f}°)")
        self._preview.update()
        self._state.scene_dirty.emit()

    def _add_bone(self) -> None:
        row = self._bone_list.currentRow()
        parent_id = self._rig.bones[row].id if 0 <= row < len(self._rig.bones) else None
        own_tx = self._state.begin_undo_transaction("Add Character Bone")
        b = Bone(name=f"Bone_{len(self._rig.bones) + 1}", parent_id=parent_id, position=Vec2(0, 0), angle=0.0, length=60.0)
        self._rig.bones.append(b)
        if own_tx:
            self._state.commit_undo_transaction()
        self._refresh_bones()
        self._refresh_parts()
        self._state.scene_dirty.emit()

    def _delete_bone(self) -> None:
        row = self._bone_list.currentRow()
        if 0 <= row < len(self._rig.bones):
            own_tx = self._state.begin_undo_transaction("Delete Character Bone")
            removed = self._rig.bones.pop(row)
            for b in self._rig.bones:
                if b.parent_id == removed.id:
                    b.parent_id = None
            if own_tx:
                self._state.commit_undo_transaction()
            self._refresh_bones()
            self._refresh_parts()
            self._state.scene_dirty.emit()

    def _refresh_parts(self) -> None:
        self._parts_tree.clear()
        for child in self._rig.children:
            item = QTreeWidgetItem([child.name, child.layer_type.value.title(), ""])
            self._parts_tree.addTopLevelItem(item)
            combo = QComboBox()
            combo.addItem("(Unbound)", None)
            sel_idx = 0
            for b in self._rig.bones:
                combo.addItem(b.name, b.id)
                if b.id == child.bound_bone_id:
                    sel_idx = combo.count() - 1
            combo.setCurrentIndex(sel_idx)
            combo.currentIndexChanged.connect(
                lambda _i, c=child, cb=combo: self._on_bind_changed(c, cb.currentData())
            )
            self._parts_tree.setItemWidget(item, 2, combo)

    def _on_bind_changed(self, child, bone_id: str | None) -> None:
        own_tx = self._state.begin_undo_transaction("Bind Character Part")
        child.bound_bone_id = bone_id
        if own_tx:
            self._state.commit_undo_transaction()
        self._preview.update()
        self._state.scene_dirty.emit()

    def _auto_bind_all(self) -> None:
        own_tx = self._state.begin_undo_transaction("Auto-Bind Character Rig")
        total = 0
        for child in self._rig.children:
            if isinstance(child, VectorLayer):
                child.bound_bone_id = None
                total += auto_bind_vector_layer_to_bones(child, self._rig)
        if own_tx:
            self._state.commit_undo_transaction()
        self._refresh_parts()
        self._state.scene_dirty.emit()
        QMessageBox.information(self, "Auto-Bind", f"Flexi-bound {total} vector points to bones.")

    def _on_char_name_changed(self) -> None:
        new_name = self._char_name_edit.text().strip()
        if new_name and new_name != self._rig.name:
            own_tx = self._state.begin_undo_transaction("Rename Character Rig")
            self._rig.name = new_name
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.document_changed.emit()

    def _save_character(self) -> None:
        lib_dir = get_character_library_dir()
        default_path = lib_dir / f"{sanitize_project_folder_name(self._rig.name)}.anim"
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Character Rig", str(default_path), "Animation (*.anim)"
        )
        if not path:
            return
        cdoc = Document(name=self._rig.name, width=self._state.doc.width, height=self._state.doc.height, fps=self._state.doc.fps)
        cdoc.layers.append(self._rig)
        save_project(cdoc, path)
        win = self.parent()
        while win is not None and not hasattr(win, "library_panel"):
            win = win.parent()
        if win is not None and hasattr(win, "library_panel"):
            win.library_panel.refresh_library()
        QMessageBox.information(self, "Saved", f"Saved character rig to:\n{path}")

    def _apply_and_close(self) -> None:
        self._on_char_name_changed()
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()
        self.accept()
