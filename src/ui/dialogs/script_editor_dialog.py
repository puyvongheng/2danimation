from __future__ import annotations

import contextlib
import io
import re
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.core.math.vec2 import Vec2
from src.core.model.bones import Bone
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import BoneLayer, GroupLayer, ParticleLayer, SwitchLayer, TextLayer, VectorLayer
from src.core.model.shapes import VectorPath, VectorPoint, make_ellipse_path, make_rectangle_path
from src.core.model.types import InterpolationType, ShapeStyle
from src.state.studio_state import StudioState
from src.ui.components.python_code_editor import _IdeCodeEditor
from src.ui.modern_icons import make_studio_icon


def get_scripts_root() -> Path:
    root = Path(__file__).resolve().parent.parent.parent / "scripts"
    root.mkdir(parents=True, exist_ok=True)
    return root


def ensure_default_scripts() -> None:
    root = get_scripts_root()
    if any(root.glob("*.py")):
        return
    samples = {
        "auto_hair_dynamics.py": (
            "# Auto-enable Bone Dynamics on Hair / Tail / Child bones\n"
            "if isinstance(selected_layer, BoneLayer):\n"
            "    cnt = 0\n"
            "    for b in selected_layer.bones:\n"
            "        if selected_bone is None or b.parent_id == selected_bone.id or 'hair' in b.name.lower() or 'tail' in b.name.lower():\n"
            "            b.dynamics_enabled = True\n"
            "            b.spring_force = 2.5\n"
            "            b.damping_force = 1.2\n"
            "            b.gravity = 1.1\n"
            "            cnt += 1\n"
            "    print(f'Enabled dynamics on {cnt} bone(s)!')\n"
            "else:\n"
            "    print('Select a BoneLayer first.')\n"
        ),
        "sort_layers_order.py": (
            "# Sort layers: Backgrounds bottom -> Characters middle -> Text/FX top\n"
            "def _rank(lyr):\n"
            "    n = lyr.name.lower()\n"
            "    if any(k in n for k in ('bg', 'sky', 'ground', 'floor')):\n"
            "        return 0\n"
            "    if isinstance(lyr, (ParticleLayer, TextLayer)):\n"
            "        return 2\n"
            "    return 1\n"
            "doc.layers.sort(key=_rank)\n"
            "print(f'Sorted {len(doc.layers)} layers!')\n"
        ),
        "mirror_left_to_right_bones.py": (
            "# Mirror L_ bone angles to R_ bones at current frame\n"
            "if isinstance(selected_layer, BoneLayer):\n"
            "    by_name = {b.name: b for b in selected_layer.bones}\n"
            "    cnt = 0\n"
            "    for b in selected_layer.bones:\n"
            "        if b.name.startswith('L_') and ('R_' + b.name[2:]) in by_name:\n"
            "            rb = by_name['R_' + b.name[2:]]\n"
            "            tr_l = selected_layer.bone_tracks.get(f'{b.id}:angle')\n"
            "            val = tr_l.keyframes[-1].value if (tr_l and tr_l.keyframes) else b.angle\n"
            "            state.set_bone_angle(selected_layer, rb.id, -val)\n"
            "            cnt += 1\n"
            "    print(f'Mirrored {cnt} L_->R_ bone(s) at frame {frame}.')\n"
            "else:\n"
            "    print('Select a BoneLayer first.')\n"
        ),
    }
    for fname, code in samples.items():
        (root / fname).write_text(code, encoding="utf-8")


def run_studio_script(code: str, state: StudioState) -> str:
    """Execute a user Python automation script against the active StudioState."""
    buf = io.StringIO()
    layer = state.get_selected_layer()
    bone = layer.get_bone(state.selected_bone_id) if (isinstance(layer, BoneLayer) and state.selected_bone_id) else None
    env = {
        "state": state,
        "doc": state.doc,
        "frame": state.current_frame,
        "selected_layer": layer,
        "selected_bone": bone,
        "Vec2": Vec2,
        "Bone": Bone,
        "BoneLayer": BoneLayer,
        "VectorLayer": VectorLayer,
        "GroupLayer": GroupLayer,
        "SwitchLayer": SwitchLayer,
        "ParticleLayer": ParticleLayer,
        "TextLayer": TextLayer,
        "VectorPath": VectorPath,
        "VectorPoint": VectorPoint,
        "KeyframeTrack": KeyframeTrack,
        "ShapeStyle": ShapeStyle,
        "InterpolationType": InterpolationType,
        "make_ellipse_path": make_ellipse_path,
        "make_rectangle_path": make_rectangle_path,
    }
    own_tx = state.begin_undo_transaction("Run Studio Script")
    try:
        with contextlib.redirect_stdout(buf):
            exec(code, env)
    except Exception:
        if own_tx:
            state._undo_tx = None
        raise
    if own_tx:
        state.commit_undo_transaction()
    state.document_changed.emit()
    state.scene_dirty.emit()
    return buf.getvalue().strip() or "Script executed."


_API_CATALOG: list[tuple[str, list[tuple[str, str, str]]]] = [
    ("Frames & Timeline", [
        ("state.set_frame(frame)", "state.set_frame(0)", "Jump playhead to frame"),
        ("doc.total_frames", "doc.total_frames", "Total frame count in document"),
        ("doc.fps", "doc.fps", "Document frames per second"),
        ("state.insert_keyframe_current()", "state.insert_keyframe_current()", "Insert keyframe at current frame"),
        ("state.delete_keyframes_at_frame(f)", "state.delete_keyframes_at_frame(frame)", "Delete keyframes at frame"),
        ("state.smooth_motion_path()", "state.smooth_motion_path()", "Smooth selected layer motion path"),
    ]),
    ("Camera", [
        ("set_camera_property_keyframe", 'state.set_camera_property_keyframe("yaw_y", 15.0)', "Keyframe camera x/y/zoom/yaw_y/pitch_x"),
        ("reset_camera()", "state.reset_camera()", "Reset camera to default"),
    ]),
    ("Layers", [
        ("state.add_layer(kind)", 'lyr = state.add_layer("vector")', "Add vector/bone/group/switch/image layer"),
        ("state.select_layer(id)", "state.select_layer(selected_layer.id)", "Select layer by ID"),
        ("state.duplicate_layer(id)", "state.duplicate_layer(selected_layer.id)", "Duplicate layer"),
        ("set_layer_property_keyframe", 'state.set_layer_property_keyframe(selected_layer, "x", 100.0)', "Keyframe layer x/y/rotation/scale_x/scale_y/opacity"),
        ("state.flip_selected_layer(h)", "state.flip_selected_layer(True)", "Flip layer horizontally (True) or vertically (False)"),
        ("doc.layers", "doc.layers", "List of top-level layers"),
    ]),
    ("Bones & Rigging", [
        ("state.select_bone(id)", "state.select_bone(bone_id)", "Select bone by ID"),
        ("state.set_bone_angle(...)", "state.set_bone_angle(selected_layer, selected_bone.id, 45.0)", "Keyframe bone rotation angle"),
        ("state.set_bone_position(...)", "state.set_bone_position(selected_layer, selected_bone.id, 0.0, 0.0)", "Keyframe bone position"),
        ("state.apply_ik_pose(...)", "state.apply_ik_pose(selected_layer, selected_bone.id, Vec2(100.0, 200.0))", "Solve IK pose toward target Vec2"),
        ("layer.get_bone(id)", "layer.get_bone(bone_id)", "Find Bone object on BoneLayer"),
    ]),
    ("Shapes & Paths", [
        ("make_ellipse_path(...)", "vp = make_ellipse_path(960, 540, 80, 80)", "Create ellipse VectorPath"),
        ("make_rectangle_path(...)", "vp = make_rectangle_path(860, 440, 200, 200)", "Create rectangle VectorPath"),
        ("ShapeStyle(...)", 'st = ShapeStyle(fill_color="#38BDF8", stroke_color="#0F172A", stroke_width=3.0)', "Create shape fill/stroke style"),
        ("VectorPath(...)", "vp = VectorPath(points=[VectorPoint(Vec2(0, 0)), VectorPoint(Vec2(100, 0))], closed=True)", "Create custom VectorPath"),
    ]),
    ("Quick Snippets", [
        ("Loop All Frames", "for f in range(0, doc.total_frames, 4):\n    state.set_frame(f)\n    # your code here\n", "Iterate frames across timeline"),
        ("Loop All Layers", "for lyr in doc.layers:\n    print(lyr.name, type(lyr).__name__)\n", "Iterate all layers in document"),
        ("Loop All Bones", "if isinstance(selected_layer, BoneLayer):\n    for b in selected_layer.bones:\n        print(b.name, b.angle)\n", "Iterate all bones on selected BoneLayer"),
        ("Add Circle Layer", 'lyr = state.add_layer("vector")\nlyr.name = "Circle"\nvp = make_ellipse_path(960, 540, 90, 90)\nvp.style = ShapeStyle(fill_color="#38BDF8", stroke_color="#0F172A", stroke_width=3.0)\nlyr.paths.append(vp)\n', "Create a new vector layer with a circle"),
    ]),
]


class ScriptEditorDialog(QDialog):
    """Python Scripting & Custom Automation Tools IDE."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        ensure_default_scripts()
        self.setWindowTitle("Scripts & Custom Tools (Python Automation IDE)")
        self.resize(1060, 640)

        root_lay = QHBoxLayout(self)
        splitter = QSplitter(Qt.Orientation.Horizontal, self)
        root_lay.addWidget(splitter)

        # Left: Saved Scripts
        left_w = QWidget()
        left = QVBoxLayout(left_w)
        left.setContentsMargins(0, 0, 0, 0)
        left.addWidget(QLabel("Saved Scripts (scripts/):"))
        self._list = QListWidget()
        self._list.currentItemChanged.connect(self._on_select)
        left.addWidget(self._list)

        new_btn = QPushButton("New Script")
        new_btn.setIcon(make_studio_icon("file_new", size=14))
        new_btn.setIconSize(QSize(14, 14))
        new_btn.clicked.connect(self._new_script)
        left.addWidget(new_btn)
        splitter.addWidget(left_w)

        # Center: IDE Editor + Run/Save + Console
        center_w = QWidget()
        center = QVBoxLayout(center_w)
        center.setContentsMargins(0, 0, 0, 0)
        self._hdr_lbl = QLabel("IDE: Ctrl+Space Autocomplete  |  Dot (.) Member Suggest  |  F5 Run  |  Ctrl+S Save")
        from src.ui.theme import is_light_mode
        self._hdr_lbl.setStyleSheet(f"color: {'#475569' if is_light_mode() else '#9DA5B4'}; font-size: 11px;")
        center.addWidget(self._hdr_lbl)

        self._editor = _IdeCodeEditor(self._build_env_objects(), self)
        center.addWidget(self._editor, 4)

        btn_row = QHBoxLayout()
        save_btn = QPushButton("Save Script (Ctrl+S)")
        save_btn.setIcon(make_studio_icon("save", size=14))
        save_btn.setIconSize(QSize(14, 14))
        save_btn.clicked.connect(self._save_current)
        run_btn = QPushButton("Run Script (F5)")
        run_btn.setIcon(make_studio_icon("play", color="#FFFFFF", size=14))
        run_btn.setIconSize(QSize(14, 14))
        run_btn.setStyleSheet("background-color: #2563EB; border-color: #3B82F6; color: #FFFFFF; font-weight: 600;")
        run_btn.clicked.connect(self._run_current)
        clear_out_btn = QPushButton("Clear Output")
        clear_out_btn.setIcon(make_studio_icon("trash", size=14))
        clear_out_btn.setIconSize(QSize(14, 14))
        clear_out_btn.clicked.connect(lambda: self._output.clear())
        btn_row.addWidget(save_btn)
        btn_row.addWidget(run_btn)
        btn_row.addWidget(clear_out_btn)
        center.addLayout(btn_row)

        self._output = QPlainTextEdit()
        self._output.setReadOnly(True)
        self._output.setFont(QFont("Consolas", 9))
        self._output.setMaximumHeight(125)
        self._output_kind = "ok"
        self._set_output_style("ok")
        self._output.setPlaceholderText("Script output...")
        center.addWidget(self._output, 1)
        splitter.addWidget(center_w)

        # Right: Easy-call API & Snippets
        right_w = QWidget()
        right = QVBoxLayout(right_w)
        right.setContentsMargins(0, 0, 0, 0)
        right.addWidget(QLabel("Quick API & Snippets (Double-click to insert):"))
        self._api_search = QLineEdit()
        self._api_search.setPlaceholderText("Search functions, camera, bone, layer...")
        self._api_search.textChanged.connect(self._filter_api_tree)
        right.addWidget(self._api_search)

        self._api_tree = QTreeWidget()
        self._api_tree.setHeaderHidden(True)
        self._api_tree.itemDoubleClicked.connect(self._on_api_double_click)
        right.addWidget(self._api_tree, 1)

        insert_btn = QPushButton("Insert Selected Call")
        insert_btn.setIcon(make_studio_icon("plus", size=14))
        insert_btn.setIconSize(QSize(14, 14))
        insert_btn.clicked.connect(self._insert_selected_api)
        right.addWidget(insert_btn)
        splitter.addWidget(right_w)

        splitter.setSizes([190, 580, 270])

        QShortcut(QKeySequence(Qt.Key.Key_F5), self).activated.connect(self._run_current)
        QShortcut(QKeySequence("Ctrl+S"), self).activated.connect(self._save_current)

        self._populate_api_tree()
        self._refresh_list()

    def _build_env_objects(self) -> dict:
        layer = self._state.get_selected_layer()
        bone = layer.get_bone(self._state.selected_bone_id) if (isinstance(layer, BoneLayer) and self._state.selected_bone_id) else None
        return {
            "state": self._state,
            "doc": self._state.doc,
            "selected_layer": layer,
            "selected_bone": bone,
            "Vec2": Vec2,
            "Bone": Bone,
            "BoneLayer": BoneLayer,
            "VectorLayer": VectorLayer,
            "GroupLayer": GroupLayer,
            "SwitchLayer": SwitchLayer,
            "ParticleLayer": ParticleLayer,
            "TextLayer": TextLayer,
            "VectorPath": VectorPath,
            "VectorPoint": VectorPoint,
            "KeyframeTrack": KeyframeTrack,
            "ShapeStyle": ShapeStyle,
            "InterpolationType": InterpolationType,
        }

    def _populate_api_tree(self) -> None:
        self._api_tree.clear()
        for cat, items in _API_CATALOG:
            cat_item = QTreeWidgetItem([cat])
            cat_item.setFlags(cat_item.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            for label, code, tip in items:
                child = QTreeWidgetItem([label])
                child.setToolTip(0, f"{tip}\n\n{code}")
                child.setData(0, Qt.ItemDataRole.UserRole, code)
                cat_item.addChild(child)
            self._api_tree.addTopLevelItem(cat_item)
            cat_item.setExpanded(True)

    def _filter_api_tree(self, text: str) -> None:
        q = text.strip().lower()
        for i in range(self._api_tree.topLevelItemCount()):
            cat = self._api_tree.topLevelItem(i)
            any_vis = False
            for j in range(cat.childCount()):
                ch = cat.child(j)
                code = str(ch.data(0, Qt.ItemDataRole.UserRole) or "").lower()
                tip = ch.toolTip(0).lower()
                vis = (not q) or (q in ch.text(0).lower()) or (q in code) or (q in tip)
                ch.setHidden(not vis)
                if vis:
                    any_vis = True
            cat.setHidden(not any_vis)
            if q and any_vis:
                cat.setExpanded(True)

    def _on_api_double_click(self, item: QTreeWidgetItem, _col: int) -> None:
        code = item.data(0, Qt.ItemDataRole.UserRole)
        if code:
            self._editor.insertPlainText(str(code))
            self._editor.setFocus()

    def _insert_selected_api(self) -> None:
        cur = self._api_tree.currentItem()
        if cur is not None:
            self._on_api_double_click(cur, 0)

    def _refresh_list(self) -> None:
        self._list.clear()
        for p in sorted(get_scripts_root().glob("*.py"), key=lambda x: x.name.lower()):
            it = QListWidgetItem(p.name)
            it.setData(256, str(p))
            self._list.addItem(it)
        if self._list.count() > 0:
            self._list.setCurrentRow(0)

    def _on_select(self, cur: QListWidgetItem | None, _prev) -> None:
        if cur is None:
            return
        p = Path(cur.data(256))
        if p.exists():
            self._editor.setPlainText(p.read_text(encoding="utf-8"))

    def _new_script(self) -> None:
        name, ok = QInputDialog.getText(self, "New Script", "Script filename (e.g. wave_arm.py):")
        if not ok or not name.strip():
            return
        safe = re.sub(r'[<>:"/\\|?*]+', "_", name.strip())
        if not safe.endswith(".py"):
            safe += ".py"
        p = get_scripts_root() / safe
        if not p.exists():
            p.write_text("# Custom Studio Automation Script\nprint('Hello from custom tool!')\n", encoding="utf-8")
        self._refresh_list()
        for i in range(self._list.count()):
            if self._list.item(i).text() == p.name:
                self._list.setCurrentRow(i)
                break

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode
        if hasattr(self, "_hdr_lbl"):
            self._hdr_lbl.setStyleSheet(f"color: {'#475569' if is_light_mode() else '#9DA5B4'}; font-size: 11px;")
        self._set_output_style(getattr(self, "_output_kind", "ok"))

    def _set_output_style(self, kind: str) -> None:
        from src.ui.theme import is_light_mode
        self._output_kind = kind
        light = is_light_mode()
        bg = "#F8FAFC" if light else "#12151B"
        bdr = "#CBD5E1" if light else "#2E3440"
        palette = {
            "ok": ("#15803D" if light else "#98C379"),
            "info": ("#1D4ED8" if light else "#61AFEF"),
            "err": ("#B91C1C" if light else "#E06C75"),
        }
        fg = palette.get(kind, palette["ok"])
        self._output.setStyleSheet(f"background-color: {bg}; color: {fg}; border: 1px solid {bdr};")

    def _save_current(self) -> None:
        cur = self._list.currentItem()
        if cur is None:
            return
        p = Path(cur.data(256))
        p.write_text(self._editor.toPlainText(), encoding="utf-8")
        self._set_output_style("info")
        self._output.setPlainText(f"Saved: {p.name}")

    def _run_current(self) -> None:
        self._editor.set_env_objects(self._build_env_objects())
        try:
            out = run_studio_script(self._editor.toPlainText(), self._state)
            self._set_output_style("ok")
            self._output.setPlainText(out)
        except Exception as exc:
            self._set_output_style("err")
            self._output.setPlainText(f"Error: {exc}")
