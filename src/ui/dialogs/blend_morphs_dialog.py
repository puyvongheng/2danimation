"""Blend Morphs dialog for mixing Smart Bone Action poses onto rigged layers."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from src.core.interpolation.evaluator import evaluate_track
from src.core.model.bones import SmartBoneAction
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import BoneLayer, SwitchLayer, VectorLayer
from src.core.model.types import InterpolationType
from src.state.studio_state import StudioState
from src.ui.components.spinner import MathSpinBox as QSpinBox
from src.ui.modern_icons import make_studio_icon


class BlendMorphsDialog(QDialog):
    """Moho-style Blend Morphs dialog (Absolute / Relative to current)."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self.setWindowTitle("Blend Morphs")
        self.resize(460, 260)

        root = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel("Blend:"))
        self._abs_rb = QRadioButton("Absolute")
        self._rel_rb = QRadioButton("Relative to current")
        self._rel_rb.setChecked(True)
        top.addWidget(self._abs_rb)
        top.addWidget(self._rel_rb)
        top.addStretch()
        root.addLayout(top)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        fl = QFormLayout(inner)
        self._morph_rows: list[tuple[SmartBoneAction, QSlider, QSpinBox]] = []

        lyr = self._state.get_selected_layer()
        self._bone_layer: BoneLayer | None = lyr if isinstance(lyr, BoneLayer) else None
        actions = list(self._bone_layer.smart_actions) if self._bone_layer is not None else []

        if not actions:
            msg = (
                "Select a Bone Layer with Smart Actions to blend morph poses."
                if self._bone_layer is None
                else f"'{self._bone_layer.name}' has no Smart Actions yet."
            )
            empty_lbl = QLabel(msg)
            empty_lbl.setWordWrap(True)
            fl.addRow(empty_lbl)
        else:
            for sa in actions:
                row_w = QWidget()
                hl = QHBoxLayout(row_w)
                hl.setContentsMargins(0, 0, 0, 0)
                sl = QSlider(Qt.Orientation.Horizontal)
                sl.setRange(-100, 100)
                sl.setValue(0)
                sp = QSpinBox()
                sp.setRange(-100, 100)
                sp.setSuffix(" %")
                sl.valueChanged.connect(sp.setValue)
                sp.valueChanged.connect(sl.setValue)
                hl.addWidget(sl, 1)
                hl.addWidget(sp)
                fl.addRow(sa.name, row_w)
                self._morph_rows.append((sa, sl, sp))

        scroll.setWidget(inner)
        root.addWidget(scroll, 1)

        btns = QHBoxLayout()
        btns.addStretch()
        self._apply_btn = QPushButton("Apply")
        self._apply_btn.setIcon(make_studio_icon("check", size=14))
        self._apply_btn.setIconSize(QSize(14, 14))
        self._apply_btn.setEnabled(bool(self._morph_rows))
        self._apply_btn.clicked.connect(self._apply_blend)
        reset_btn = QPushButton("Reset")
        reset_btn.setIcon(make_studio_icon("reset", size=14))
        reset_btn.setIconSize(QSize(14, 14))
        reset_btn.clicked.connect(lambda: [sl.setValue(0) for _, sl, _ in self._morph_rows])
        btns.addWidget(self._apply_btn)
        btns.addWidget(reset_btn)
        root.addLayout(btns)

    def apply_morph_weights(self, weights: dict[str, float], *, absolute: bool = False) -> bool:
        """Apply weighted SmartBoneAction deltas onto the target BoneLayer in one undo step."""
        bl = self._bone_layer
        if bl is None:
            return False
        active = [(sa, float(weights.get(sa.id, 0.0))) for sa in bl.smart_actions if abs(float(weights.get(sa.id, 0.0))) > 1e-4]
        if not active:
            return False

        frame = int(self._state.current_frame)
        own_tx = self._state.begin_undo_transaction("Blend Morphs")
        bone_by_id = {b.id: b for b in bl.bones}
        bone_acc: dict[str, float] = {}
        point_acc: dict[tuple[str, str], list[float]] = {}
        prop_acc: dict[tuple[str, str], float] = {}
        switch_pick: dict[str, tuple[float, str]] = {}

        for sa, w in active:
            for bid, d_ang in getattr(sa, "bone_angle_deltas", {}).items():
                if bid in bone_by_id and abs(float(d_ang)) > 1e-5:
                    bone_acc[bid] = bone_acc.get(bid, 0.0) + float(d_ang) * w
            for lid, pmap in getattr(sa, "point_deltas", {}).items():
                for pkey, dxy in pmap.items():
                    if len(dxy) >= 2 and (abs(float(dxy[0])) > 1e-5 or abs(float(dxy[1])) > 1e-5):
                        acc = point_acc.setdefault((lid, pkey), [0.0, 0.0])
                        acc[0] += float(dxy[0]) * w
                        acc[1] += float(dxy[1]) * w
            for lid, lmap in getattr(sa, "layer_prop_deltas", {}).items():
                for pname, dval in lmap.items():
                    if abs(float(dval)) > 1e-5:
                        prop_acc[(lid, pname)] = prop_acc.get((lid, pname), 0.0) + float(dval) * w
            if w >= 0.5:
                for sw_id, ch_id in getattr(sa, "switch_deltas", {}).items():
                    prev = switch_pick.get(sw_id)
                    if prev is None or w >= prev[0]:
                        switch_pick[sw_id] = (w, ch_id)

        for bid, delta in bone_acc.items():
            bone = bone_by_id[bid]
            key = f"{bid}:angle"
            trk = bl.bone_tracks.get(key)
            if trk is None:
                trk = KeyframeTrack(key, float(bone.angle))
                bl.bone_tracks[key] = trk
            base = float(bone.angle) if absolute else float(evaluate_track(trk, float(frame)))
            if frame > 0 and not trk.keyframes:
                trk.set_keyframe(0, float(bone.angle))
            trk.set_keyframe(frame, base + delta)

        for (lid, pkey), (dx, dy) in point_acc.items():
            tgt = self._state.doc.find_layer(lid)
            if not isinstance(tgt, VectorLayer) or ":" not in pkey:
                continue
            pid_str, idx_str = pkey.rsplit(":", 1)
            try:
                pt_idx = int(idx_str)
            except ValueError:
                continue
            vp = next((p for p in tgt.paths if p.id == pid_str), None)
            if vp is None or not (0 <= pt_idx < len(vp.points)):
                continue
            pt = vp.points[pt_idx]
            kx, ky = f"{vp.id}:{pt_idx}:x", f"{vp.id}:{pt_idx}:y"
            tx = tgt.point_tracks.setdefault(kx, KeyframeTrack(kx, float(pt.pos.x)))
            ty = tgt.point_tracks.setdefault(ky, KeyframeTrack(ky, float(pt.pos.y)))
            bx = float(pt.pos.x) if absolute else float(evaluate_track(tx, float(frame)))
            by = float(pt.pos.y) if absolute else float(evaluate_track(ty, float(frame)))
            if frame == 0 and not tx.keyframes and not ty.keyframes:
                pt.pos.x = bx + dx
                pt.pos.y = by + dy
                tx.default_value = float(pt.pos.x)
                ty.default_value = float(pt.pos.y)
            else:
                if frame > 0 and not tx.keyframes:
                    tx.set_keyframe(0, float(pt.pos.x))
                if frame > 0 and not ty.keyframes:
                    ty.set_keyframe(0, float(pt.pos.y))
                tx.set_keyframe(frame, bx + dx)
                ty.set_keyframe(frame, by + dy)

        for (lid, pname), delta in prop_acc.items():
            tgt = self._state.doc.find_layer(lid)
            if tgt is None:
                continue
            trk = tgt.tracks.get(pname)
            if trk is None:
                base_attr = float(getattr(tgt, pname, 0.0))
                trk = KeyframeTrack(pname, base_attr)
                tgt.tracks[pname] = trk
            base = float(trk.default_value) if absolute else float(evaluate_track(trk, float(frame)))
            if frame > 0 and not trk.keyframes:
                trk.set_keyframe(0, float(trk.default_value))
            trk.set_keyframe(frame, base + delta)

        for sw_id, (_w, ch_id) in switch_pick.items():
            sw = self._state.doc.find_layer(sw_id)
            if isinstance(sw, SwitchLayer):
                if frame > 0 and not sw.active_child_track.keyframes and sw.active_child_track.default_value:
                    sw.active_child_track.set_keyframe(0, sw.active_child_track.default_value, InterpolationType.STEP)
                sw.active_child_track.set_keyframe(frame, ch_id, InterpolationType.STEP)
                if frame == 0:
                    sw.active_child_track.default_value = ch_id

        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()
        return True

    def _apply_blend(self) -> None:
        weights = {sa.id: sl.value() / 100.0 for sa, sl, _sp in self._morph_rows}
        self.apply_morph_weights(weights, absolute=self._abs_rb.isChecked())
        self.accept()
