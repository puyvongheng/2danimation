"""Procedural Character Wizard dialog for multi-view Moho-style BoneLayer rigs."""
from __future__ import annotations

import random

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSlider, QTabWidget, QVBoxLayout, QWidget
)

from src.core.math.vec2 import Vec2
from src.core.model.bones import Bone
from src.core.model.layers import BoneLayer, VectorLayer
from src.core.model.shapes import VectorPath, VectorPoint
from src.core.model.types import ShapeStyle
from src.state.studio_state import StudioState
from src.ui.modern_icons import make_studio_icon


class _WizardPreviewWidget(QWidget):
    """Live procedural character preview for Character Wizard."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(220, 320)
        self.height_val = 75
        self.torso_val = 45
        self.leg_val = 55
        self.head_val = 35
        self.belly_val = 40
        self.arm_val = 50
        self.angle_idx = 1  # 0=Front, 1=Front 3/4, 2=Side, 3=Back 3/4, 4=Back
        self.shirt_color = QColor("#F97316")
        self.pants_color = QColor("#475569")
        self.skin_color = QColor("#FDE0B6")
        self.hair_color = QColor("#7C4A2D")

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.fillRect(self.rect(), QColor("#FFFFFF"))
        cx = self.width() * 0.5
        scale = 0.75 + (self.height_val / 100.0) * 0.45
        head_r = 16.0 + (self.head_val / 100.0) * 14.0
        torso_h = (36.0 + (self.torso_val / 100.0) * 28.0) * scale
        torso_w = 24.0 + (self.belly_val / 100.0) * 20.0
        leg_h = (45.0 + (self.leg_val / 100.0) * 35.0) * scale
        arm_len = (34.0 + (self.arm_val / 100.0) * 28.0) * scale
        yaw = (self.angle_idx - 2) * 4.0

        top_y = self.height() * 0.16
        head_cy = top_y + head_r
        neck_y = head_cy + head_r * 0.95
        hip_y = neck_y + torso_h
        foot_y = hip_y + leg_h

        pen = QPen(QColor("#111827"), 1.6)
        p.setPen(pen)

        # Legs
        p.setBrush(self.pants_color)
        p.drawRoundedRect(QRectF(cx - torso_w * 0.42, hip_y - 4, torso_w * 0.36, leg_h), 4, 4)
        p.drawRoundedRect(QRectF(cx + torso_w * 0.06, hip_y - 4, torso_w * 0.36, leg_h), 4, 4)
        # Shoes
        p.setBrush(QColor("#991B1B"))
        p.drawRoundedRect(QRectF(cx - torso_w * 0.48, foot_y - 6, torso_w * 0.46, 10), 4, 4)
        p.drawRoundedRect(QRectF(cx + torso_w * 0.04, foot_y - 6, torso_w * 0.46, 10), 4, 4)

        # Torso
        p.setBrush(self.shirt_color)
        p.drawRoundedRect(QRectF(cx - torso_w * 0.5, neck_y, torso_w, torso_h), 7, 7)

        # Arms
        p.setBrush(self.skin_color)
        p.drawRoundedRect(QRectF(cx - torso_w * 0.5 - 9, neck_y + 4, 9, arm_len), 4, 4)
        p.drawRoundedRect(QRectF(cx + torso_w * 0.5, neck_y + 4, 9, arm_len), 4, 4)

        # Head + hair
        p.setBrush(self.skin_color)
        p.drawEllipse(QRectF(cx - head_r, top_y, head_r * 2.0, head_r * 2.1))
        p.setBrush(self.hair_color)
        p.drawChord(QRectF(cx - head_r * 1.04, top_y - head_r * 0.25, head_r * 2.08, head_r * 1.25), 0, 180 * 16)
        if self.angle_idx != 4:
            p.setBrush(QColor("#1E293B"))
            p.drawEllipse(QRectF(cx - 6 + yaw * 0.5, head_cy - 3, 4, 5))
            p.drawEllipse(QRectF(cx + 3 + yaw * 0.5, head_cy - 3, 4, 5))
        p.end()


class CharacterWizardDialog(QDialog):
    """Moho-style procedural Character Wizard (Body, Face, Movement, Clothing, Style)."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self.setWindowTitle("Character Wizard")
        self.resize(780, 520)

        root = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addStretch()
        top.addWidget(QLabel("Presets:"))
        self._preset_combo = QComboBox()
        self._preset_combo.addItems(["Boy Spiky", "Girl Casual", "Hero Rig", "Chibi Kid"])
        self._preset_combo.currentTextChanged.connect(self._apply_preset)
        top.addWidget(self._preset_combo)
        top.addWidget(QPushButton("+"))
        top.addWidget(QPushButton("-"))
        top.addStretch()
        root.addLayout(top)

        mid = QHBoxLayout()
        self._tabs = QTabWidget()
        body_tab = QWidget()
        bl_grid = QVBoxLayout(body_tab)
        top_groups = QHBoxLayout()

        self._sliders: dict[str, QSlider] = {}

        def _make_group(title: str, items: list[tuple[str, str, int]]) -> QGroupBox:
            gb = QGroupBox(title)
            fl = QFormLayout(gb)
            for key, lbl, default in items:
                s = QSlider(Qt.Orientation.Horizontal)
                s.setRange(10, 100)
                s.setValue(default)
                s.valueChanged.connect(self._sync_preview)
                self._sliders[key] = s
                fl.addRow(lbl, s)
            return gb

        top_groups.addWidget(_make_group("Proportions", [
            ("height", "Height", 75),
            ("torso", "Torso height", 45),
            ("leg", "Leg length", 55),
            ("head", "Head height", 35),
            ("belly", "Belly width", 40),
        ]))
        legs_gb = _make_group("Legs", [
            ("hip", "Hip width", 50),
            ("leg_w", "Leg width", 45),
            ("leg_m", "Leg muscles", 50),
            ("foot", "Foot length", 60),
        ])
        feet_cb = QComboBox()
        feet_cb.addItems(["Sneakers", "Boots", "Sandals", "Barefoot"])
        legs_gb.layout().addRow("Feet", feet_cb)
        top_groups.addWidget(legs_gb)
        bl_grid.addLayout(top_groups)

        arms_gb = _make_group("Arms", [
            ("arm", "Arm length", 50),
            ("shoulder", "Shoulder width", 45),
            ("arm_w", "Arm width", 40),
            ("arm_m", "Arm muscles", 55),
            ("hand", "Hand length", 55),
        ])
        hands_cb = QComboBox()
        hands_cb.addItems(["Cartoon Simple", "Realistic", "Mittens"])
        arms_gb.layout().addRow("Hands", hands_cb)
        bl_grid.addWidget(arms_gb)

        self._tabs.addTab(body_tab, "Body")
        for tname in ("Face", "Movement", "Clothing", "Style"):
            w = QWidget()
            wl = QFormLayout(w)
            wl.addRow(f"{tname} Preset:", QComboBox())
            wl.addRow("Detail Level:", QSlider(Qt.Orientation.Horizontal))
            self._tabs.addTab(w, tname)
        mid.addWidget(self._tabs, 3)

        right = QVBoxLayout()
        self._preview = _WizardPreviewWidget()
        right.addWidget(self._preview, 1)

        self._angle_slider = QSlider(Qt.Orientation.Horizontal)
        self._angle_slider.setRange(0, 4)
        self._angle_slider.setValue(1)
        self._angle_slider.valueChanged.connect(self._sync_preview)
        right.addWidget(self._angle_slider)

        ang_row = QHBoxLayout()
        self._export_all_chk = QCheckBox("Export all views")
        self._export_all_chk.setChecked(True)
        ang_row.addWidget(self._export_all_chk)
        self._angle_lbl = QLabel("Front 3/4")
        ang_row.addStretch()
        ang_row.addWidget(self._angle_lbl)
        right.addLayout(ang_row)
        mid.addLayout(right, 2)
        root.addLayout(mid, 1)

        btns = QHBoxLayout()
        btns.addStretch()
        ok_btn = QPushButton("OK")
        ok_btn.setIcon(make_studio_icon("check", size=13))
        ok_btn.setIconSize(QSize(13, 13))
        ok_btn.clicked.connect(self._create_character)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setIcon(make_studio_icon("close", size=13))
        cancel_btn.setIconSize(QSize(13, 13))
        cancel_btn.clicked.connect(self.reject)
        rand_btn = QPushButton("Randomize")
        rand_btn.setIcon(make_studio_icon("fx_sparkles", size=13))
        rand_btn.setIconSize(QSize(13, 13))
        rand_btn.clicked.connect(self._randomize)
        btns.addWidget(ok_btn)
        btns.addWidget(cancel_btn)
        btns.addWidget(rand_btn)
        root.addLayout(btns)

    def _apply_preset(self, name: str) -> None:
        presets = {
            "Boy Spiky": (75, 45, 55, 35, 40, "#F97316"),
            "Girl Casual": (70, 42, 58, 38, 34, "#EC4899"),
            "Hero Rig": (88, 52, 62, 32, 48, "#2563EB"),
            "Chibi Kid": (45, 35, 32, 65, 42, "#10B981"),
        }
        h, t, l, hd, b, col = presets.get(name, (75, 45, 55, 35, 40, "#F97316"))
        for k, v in [("height", h), ("torso", t), ("leg", l), ("head", hd), ("belly", b)]:
            self._sliders[k].setValue(v)
        self._preview.shirt_color = QColor(col)
        self._sync_preview()

    def _randomize(self) -> None:
        for s in self._sliders.values():
            s.setValue(random.randint(25, 90))
        self._preview.shirt_color = QColor(random.choice(["#F97316", "#3B82F6", "#10B981", "#EC4899", "#8B5CF6"]))
        self._sync_preview()

    def _sync_preview(self) -> None:
        self._preview.height_val = self._sliders["height"].value()
        self._preview.torso_val = self._sliders["torso"].value()
        self._preview.leg_val = self._sliders["leg"].value()
        self._preview.head_val = self._sliders["head"].value()
        self._preview.belly_val = self._sliders["belly"].value()
        self._preview.arm_val = self._sliders["arm"].value()
        self._preview.angle_idx = self._angle_slider.value()
        names = ["Front", "Front 3/4", "Side", "Back 3/4", "Back"]
        self._angle_lbl.setText(names[self._preview.angle_idx])
        self._preview.update()

    def _create_character(self) -> None:
        own_tx = self._state.begin_undo_transaction("Create Character Wizard Rig")
        name = self._preset_combo.currentText()
        bl = BoneLayer(name=name)
        cx = self._state.doc.width * 0.5
        cy = self._state.doc.height * 0.55
        torso_bone = Bone(name="Torso", position=Vec2(cx, cy), angle=-90.0, length=80.0, strength=90.0)
        head_bone = Bone(name="Head", parent_id=torso_bone.id, position=Vec2(85.0, 0.0), angle=0.0, length=55.0, strength=70.0)
        bl.bones.extend([torso_bone, head_bone])
        vl = VectorLayer(name=f"{name} Body")
        st = ShapeStyle(fill_color=self._preview.shirt_color.name(), stroke_color="#111827", stroke_width=2.5)
        vl.paths.append(VectorPath(
            name="Torso",
            points=[
                VectorPoint(Vec2(cx - 24, cy - 75)),
                VectorPoint(Vec2(cx + 24, cy - 75)),
                VectorPoint(Vec2(cx + 24, cy)),
                VectorPoint(Vec2(cx - 24, cy)),
            ],
            closed=True,
            style=st,
        ))
        bl.children.append(vl)
        self._state.doc.layers.append(bl)
        self._state.select_layer(bl.id)
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()
        self.accept()
