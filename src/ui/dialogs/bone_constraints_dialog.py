from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.core.model.bones import Bone
from src.core.model.layers import BoneLayer
from src.state.studio_state import StudioState
from src.ui.components.spinner import MathDoubleSpinBox as QDoubleSpinBox
from src.ui.modern_icons import make_studio_icon

_CHECK_ICON_URL = (Path(__file__).resolve().parents[3] / "assets" / "icons" / "check_teal.svg").as_posix()

def _build_bone_constraints_qss(light: bool) -> str:
    if light:
        bg, bdr, fg, inp_bg, inp_bd = "#F8FAFC", "#CBD5E1", "#0F172A", "#FFFFFF", "#CBD5E1"
        acc, dis_bg, dis_bd, dis_fg = "#0369A1", "#E2E8F0", "#CBD5E1", "#64748B"
        btn_bg, btn_hov = "#FFFFFF", "#E2E8F0"
    else:
        bg, bdr, fg, inp_bg, inp_bd = "#2B2B2B", "#4A4A4A", "#E0E0E0", "#1C1C1C", "#3D3D3D"
        acc, dis_bg, dis_bd, dis_fg = "#5CC8D7", "#383838", "#454545", "#787878"
        btn_bg, btn_hov = "#242424", "#333333"
    return f"""
QDialog {{
    background-color: {bg};
    border: 1px solid {bdr};
    color: {fg};
}}
QLabel {{ color: {fg}; background: transparent; font-size: 11px; }}
QCheckBox {{ color: {fg}; background: transparent; spacing: 6px; font-size: 11px; }}
QCheckBox::indicator {{
    width: 13px; height: 13px;
    border: 1px solid {bdr}; border-radius: 0px; background: {inp_bg};
}}
QCheckBox::indicator:checked {{
    background: {inp_bg}; border: 1px solid {acc};
    image: url({_CHECK_ICON_URL});
}}
QComboBox {{
    background: {inp_bg}; border: 1px solid {inp_bd}; border-radius: 0px;
    color: {fg}; padding: 1px 6px; font-size: 11px; min-height: 20px;
}}
QDoubleSpinBox {{
    background: {inp_bg}; border: 1px solid {inp_bd}; border-radius: 0px;
    color: {acc}; padding: 1px 4px; font-size: 11px;
}}
QDoubleSpinBox:disabled {{
    background: {dis_bg}; border: 1px solid {dis_bd}; color: {dis_fg};
}}
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 0px; border: none; }}
QPushButton {{
    background: {btn_bg}; border: 1px solid {inp_bd}; border-radius: 0px;
    color: {fg}; padding: 3px 12px; font-size: 11px;
}}
QPushButton:hover {{ background: {btn_hov}; border-color: {acc}; }}
"""


def _divider() -> QFrame:
    from src.ui.theme import is_light_mode
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setObjectName("BoneConstraintDivider")
    line.setStyleSheet(f"background-color: {'#CBD5E1' if is_light_mode() else '#3D3D3D'}; max-height: 1px; border: none;")
    return line


class BoneConstraintsDialog(QDialog):
    """Moho Pro-exact Bone Constraints popup dialog."""

    def __init__(self, state: StudioState, bone_layer: BoneLayer, bone: Bone, parent=None) -> None:
        super().__init__(parent)
        self._state = state
        self._bone_layer = bone_layer
        self._bone = bone
        self.setWindowTitle(f"Bone Constraints — {bone.name}")
        # Use Tool/Dialog window (not Qt.Popup) so the trailing mouseRelease from a double-click cannot auto-close it
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.WindowMinimizeButtonHint
            | Qt.WindowType.WindowMaximizeButtonHint
            | Qt.WindowType.WindowCloseButtonHint
        )
        self._hdr_lbls: list[QLabel] = []
        self._hdr_icons: list[tuple[QLabel, str]] = []
        self._icon_btns: list[tuple[QPushButton, str]] = []
        self._preset_lbl: QLabel | None = None
        self.setMinimumWidth(460)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)

        # 1. Constraints
        root.addWidget(self._hdr("Constraints", "lock"))
        c_grid = QGridLayout()
        c_grid.setHorizontalSpacing(8)
        c_grid.setVerticalSpacing(5)
        from src.core.math.vec2 import normalize_angle_deg

        has_lim = bone.min_angle is not None or bone.max_angle is not None
        rest_a = round(normalize_angle_deg(bone.angle))
        def_min = max(-360.0, rest_a - 45.0)
        def_max = min(360.0, rest_a + 45.0)
        self._lim_chk = QCheckBox("Angle constraints")
        self._lim_chk.setChecked(has_lim)
        self._min_ang = self._spin(bone.min_angle if bone.min_angle is not None else def_min, -360.0, 360.0, "°", 0)
        self._max_ang = self._spin(bone.max_angle if bone.max_angle is not None else def_max, -360.0, 360.0, "°", 0)
        self._min_ang.setEnabled(has_lim)
        self._max_ang.setEnabled(has_lim)
        self._lim_chk.toggled.connect(self._apply_limits)
        self._min_ang.valueChanged.connect(lambda _v: self._apply_limits(self._lim_chk.isChecked()))
        self._max_ang.valueChanged.connect(lambda _v: self._apply_limits(self._lim_chk.isChecked()))
        c_grid.addWidget(self._lim_chk, 0, 0)
        c_grid.setColumnStretch(0, 1)
        c_grid.addWidget(self._min_ang, 0, 1)
        c_grid.addWidget(self._max_ang, 0, 2)

        self._ind_chk = QCheckBox("Independent angle")
        self._ind_chk.setChecked(bone.independent_angle)
        self._ind_chk.toggled.connect(lambda c: self._set_attr("independent_angle", c))
        c_grid.addWidget(self._ind_chk, 1, 0, 1, 3)

        self._sq_chk = QCheckBox("Squash and stretch scaling")
        self._sq_chk.setChecked(bone.squash_stretch)
        self._sq_spin = self._spin(100.0, 10.0, 400.0, "%", 0)
        self._sq_spin.setEnabled(bone.squash_stretch)
        self._sq_chk.toggled.connect(lambda c: (self._sq_spin.setEnabled(c), self._set_attr("squash_stretch", c)))
        c_grid.addWidget(self._sq_chk, 2, 0, 1, 2)
        c_grid.addWidget(self._sq_spin, 2, 2)
        root.addLayout(c_grid)
        root.addWidget(_divider())

        # 2. Inverse Kinematics
        root.addWidget(self._hdr("Inverse Kinematics", "bind"))
        ik_grid = QGridLayout()
        ik_grid.setHorizontalSpacing(8)
        ik_grid.setVerticalSpacing(5)
        ik_grid.addWidget(QLabel("Target"), 0, 0)
        self._ik_cb = self._bone_combo(bone.target_bone_id)
        self._ik_cb.setMinimumWidth(140)
        self._ik_cb.currentIndexChanged.connect(
            lambda i: self._set_attr("target_bone_id", str(self._ik_cb.itemData(i) or "") or None)
        )
        ik_grid.addWidget(self._ik_cb, 0, 1)
        ik_grid.setColumnStretch(2, 1)

        self._ign_ik = QCheckBox("Ignored by IK")
        self._ign_ik.setChecked(bool(getattr(bone, "ignored_by_ik", False)))
        self._ign_ik.toggled.connect(lambda c: self._set_attr("ignored_by_ik", c))
        self._arc_ik = QCheckBox("Arc IK solver")
        self._arc_ik.setChecked(bool(getattr(bone, "arc_ik", False)))
        self._arc_ik.toggled.connect(lambda c: self._set_attr("arc_ik", c))
        ik_grid.addWidget(self._ign_ik, 1, 0, 1, 2)
        ik_grid.addWidget(self._arc_ik, 2, 0, 1, 2)

        ik_grid.addWidget(QLabel("Maximum IK stretching"), 3, 0, 1, 2)
        self._ik_stretch = self._spin(float(getattr(bone, "max_ik_stretch", 1.0)) * 100.0, 50.0, 300.0, "%", 0)
        self._ik_stretch.valueChanged.connect(lambda v: self._set_attr("max_ik_stretch", v / 100.0))
        ik_grid.addWidget(self._ik_stretch, 3, 2)
        root.addLayout(ik_grid)
        root.addWidget(_divider())

        # 3. Control Bones
        ctrl_grid = QGridLayout()
        ctrl_grid.setHorizontalSpacing(6)
        ctrl_grid.setVerticalSpacing(5)
        ctrl_grid.addWidget(self._hdr("Control Bones", "sliders"), 0, 0, 1, 2)
        ctrl_grid.addWidget(QLabel("Delay"), 0, 4, Qt.AlignmentFlag.AlignCenter)

        ctrl_grid.addWidget(QLabel("Angle"), 1, 0)
        self._ctrl_cb = self._bone_combo(bone.angle_control_bone_id)
        self._ctrl_cb.currentIndexChanged.connect(
            lambda i: (self._set_attr("angle_control_bone_id", str(self._ctrl_cb.itemData(i) or "") or None), self._sync_ctrl_enabled())
        )
        ctrl_grid.addWidget(self._ctrl_cb, 1, 1)
        self._ctrl_scale = self._spin(bone.angle_control_scale * 100.0, -500.0, 500.0, "%", 0)
        self._ctrl_scale.valueChanged.connect(lambda v: self._set_attr("angle_control_scale", v / 100.0))
        ctrl_grid.addWidget(self._ctrl_scale, 1, 2)
        self._ctrl_delay = self._spin(bone.angle_control_delay, -120.0, 120.0, " fr", 0)
        self._ctrl_delay.valueChanged.connect(lambda v: self._set_attr("angle_control_delay", v))
        ctrl_grid.addWidget(self._ctrl_delay, 1, 4)

        ctrl_grid.addWidget(QLabel("Position"), 2, 0)
        self._pctrl_cb = self._bone_combo(bone.pos_control_bone_id)
        self._pctrl_cb.currentIndexChanged.connect(
            lambda i: (self._set_attr("pos_control_bone_id", str(self._pctrl_cb.itemData(i) or "") or None), self._sync_ctrl_enabled())
        )
        ctrl_grid.addWidget(self._pctrl_cb, 2, 1)
        self._pctrl_sx = self._spin(bone.pos_control_scale_x * 100.0, -500.0, 500.0, "%", 0)
        self._pctrl_sx.valueChanged.connect(lambda v: self._set_attr("pos_control_scale_x", v / 100.0))
        ctrl_grid.addWidget(self._pctrl_sx, 2, 2)
        self._pctrl_sy = self._spin(bone.pos_control_scale_y * 100.0, -500.0, 500.0, "%", 0)
        self._pctrl_sy.valueChanged.connect(lambda v: self._set_attr("pos_control_scale_y", v / 100.0))
        ctrl_grid.addWidget(self._pctrl_sy, 2, 3)
        self._pctrl_delay = self._spin(bone.pos_control_delay, -120.0, 120.0, " fr", 0)
        self._pctrl_delay.valueChanged.connect(lambda v: self._set_attr("pos_control_delay", v))
        ctrl_grid.addWidget(self._pctrl_delay, 2, 4)

        ctrl_grid.addWidget(QLabel("Scale"), 3, 0)
        self._sctrl_cb = self._bone_combo(bone.scale_control_bone_id)
        self._sctrl_cb.currentIndexChanged.connect(
            lambda i: (self._set_attr("scale_control_bone_id", str(self._sctrl_cb.itemData(i) or "") or None), self._sync_ctrl_enabled())
        )
        ctrl_grid.addWidget(self._sctrl_cb, 3, 1)
        self._sctrl_sc = self._spin(bone.scale_control_scale * 100.0, -500.0, 500.0, "%", 0)
        self._sctrl_sc.valueChanged.connect(lambda v: self._set_attr("scale_control_scale", v / 100.0))
        ctrl_grid.addWidget(self._sctrl_sc, 3, 2)
        self._sctrl_delay = self._spin(bone.scale_control_delay, -120.0, 120.0, " fr", 0)
        self._sctrl_delay.valueChanged.connect(lambda v: self._set_attr("scale_control_delay", v))
        ctrl_grid.addWidget(self._sctrl_delay, 3, 4)
        self._sync_ctrl_enabled()
        root.addLayout(ctrl_grid)
        root.addWidget(_divider())

        # 4. Bone dynamics
        dyn_hdr_row = QHBoxLayout()
        dyn_hdr_row.setContentsMargins(0, 0, 0, 0)
        dyn_hdr_row.setSpacing(5)
        dyn_ic = QLabel()
        dyn_ic.setFixedSize(13, 13)
        self._hdr_icons.append((dyn_ic, "fx_sparkles"))
        self._dyn_chk = QCheckBox("Bone dynamics")
        self._dyn_chk.setChecked(bone.dynamics_enabled)
        dyn_hdr_row.addWidget(dyn_ic)
        dyn_hdr_row.addWidget(self._dyn_chk)
        dyn_hdr_row.addStretch()
        root.addLayout(dyn_hdr_row)

        # 1-Click Physics Presets (Fluffy Tail, Soft Ear, Hair, Cape, Off)
        from src.core.rigging.rig_tools import PHYSICS_PRESETS, apply_physics_preset

        preset_row = QHBoxLayout()
        preset_row.setSpacing(3)
        preset_lbl = QLabel("Presets:")
        self._preset_lbl = preset_lbl
        preset_row.addWidget(preset_lbl)
        self._preset_chain_chk = QCheckBox("Chain")
        self._preset_chain_chk.setChecked(True)
        self._preset_chain_chk.setToolTip("Apply preset to selected bone and its child chain")
        for pid, short, ic_name in (
            ("fluffy_tail", "Tail", "paw"),
            ("soft_ear", "Ear", "bone"),
            ("hair", "Hair", "smooth_curve"),
            ("cape", "Cape", "fog_cloud"),
            ("off", "Off", "close"),
        ):
            pb = QPushButton(short)
            pb.setIconSize(QSize(12, 12))
            pb.setFixedHeight(22)
            pb.setToolTip(f"1-Click {PHYSICS_PRESETS[pid]['label']} Physics Preset")
            pb.clicked.connect(lambda _c=False, p=pid: self._apply_physics_preset(p))
            self._icon_btns.append((pb, ic_name))
            preset_row.addWidget(pb)
        preset_row.addWidget(self._preset_chain_chk)
        root.addLayout(preset_row)

        dyn_grid = QGridLayout()
        dyn_grid.setHorizontalSpacing(6)
        dyn_grid.setVerticalSpacing(5)
        for col, lbl in enumerate(("Torque", "Spring", "Damping", "Weight"), start=1):
            dyn_grid.addWidget(QLabel(lbl), 0, col)

        self._dyn_ang = QCheckBox("Angle")
        self._dyn_ang.setChecked(bool(getattr(bone, "dyn_angle_enabled", True)))
        self._dyn_pos = QCheckBox("Position")
        self._dyn_pos.setChecked(bool(getattr(bone, "dyn_pos_enabled", False)))
        self._dyn_scl = QCheckBox("Scale")
        self._dyn_scl.setChecked(bool(getattr(bone, "dyn_scale_enabled", False)))
        self._dyn_wnd = QCheckBox("Wind")
        self._dyn_wnd.setChecked(bone.wind_strength > 0.01)

        self._torque = self._spin(bone.torque_force, 0.0, 20.0, "", 2)
        self._spring = self._spin(bone.spring_force, 0.0, 20.0, "", 2)
        self._damping = self._spin(bone.damping_force, 0.0, 20.0, "", 2)
        self._weight = self._spin(bone.weight, 0.1, 20.0, "", 2)
        self._ang_spins = (self._torque, self._spring, self._damping, self._weight)
        for col, (spin, attr) in enumerate((
            (self._torque, "torque_force"),
            (self._spring, "spring_force"),
            (self._damping, "damping_force"),
            (self._weight, "weight"),
        ), start=1):
            spin.valueChanged.connect(lambda v, a=attr: self._set_attr(a, v))
            dyn_grid.addWidget(spin, 1, col)

        dyn_grid.addWidget(self._dyn_ang, 1, 0)
        dyn_grid.addWidget(self._dyn_pos, 2, 0)
        dyn_grid.addWidget(self._dyn_scl, 3, 0)
        dyn_grid.addWidget(self._dyn_wnd, 4, 0)
        self._dyn_wnd.toggled.connect(lambda c: self._set_attr("wind_strength", 2.0 if c else 0.0))

        self._pos_spins: list[QDoubleSpinBox] = []
        for c_i, (attr, lo, hi, val) in enumerate((
            ("pos_torque_force", 0.0, 20.0, float(getattr(bone, "pos_torque_force", 2.0))),
            ("pos_spring_force", 0.0, 20.0, float(getattr(bone, "pos_spring_force", 2.0))),
            ("pos_damping_force", 0.0, 20.0, float(getattr(bone, "pos_damping_force", 1.0))),
            ("pos_weight", 0.1, 20.0, float(getattr(bone, "pos_weight", 1.0))),
        ), start=1):
            sp = self._spin(val, lo, hi, "", 2)
            sp.valueChanged.connect(lambda v, a=attr: self._set_attr(a, v))
            self._pos_spins.append(sp)
            dyn_grid.addWidget(sp, 2, c_i)

        self._scl_spins: list[QDoubleSpinBox] = []
        for c_i, (attr, lo, hi, val) in enumerate((
            ("scale_torque_force", 0.0, 20.0, float(getattr(bone, "scale_torque_force", 2.0))),
            ("scale_spring_force", 0.0, 20.0, float(getattr(bone, "scale_spring_force", 2.0))),
            ("scale_damping_force", 0.0, 20.0, float(getattr(bone, "scale_damping_force", 1.0))),
            ("scale_weight", 0.1, 20.0, float(getattr(bone, "scale_weight", 1.0))),
        ), start=1):
            sp = self._spin(val, lo, hi, "", 2)
            sp.valueChanged.connect(lambda v, a=attr: self._set_attr(a, v))
            self._scl_spins.append(sp)
            dyn_grid.addWidget(sp, 3, c_i)

        self._dyn_ang.toggled.connect(lambda c: (self._set_attr("dyn_angle_enabled", bool(c)), self._sync_dyn_enabled()))
        self._dyn_pos.toggled.connect(lambda c: (self._set_attr("dyn_pos_enabled", bool(c)), self._sync_dyn_enabled()))
        self._dyn_scl.toggled.connect(lambda c: (self._set_attr("dyn_scale_enabled", bool(c)), self._sync_dyn_enabled()))
        self._dyn_chk.toggled.connect(self._toggle_dynamics)
        self._sync_dyn_enabled()
        root.addLayout(dyn_grid)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        close_btn = QPushButton("Close")
        close_btn.setIconSize(QSize(12, 12))
        close_btn.setFixedSize(84, 24)
        self._icon_btns.append((close_btn, "check"))
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)
        root.addLayout(btn_row)
        self.apply_theme_styles()

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        self.setStyleSheet(_build_bone_constraints_qss(light))
        hdr_col = "#0F172A" if light else "#EAEAEA"
        ic_acc = "#0369A1" if light else "#5CC8D7"
        btn_ic = "#334155" if light else "#CBD5E1"
        sub_col = "#475569" if light else "#9CA3AF"
        div_col = "#CBD5E1" if light else "#3D3D3D"
        for lbl in self._hdr_lbls:
            lbl.setStyleSheet(f"color: {hdr_col}; font-weight: 600; font-size: 11px;")
        for ic_lbl, ic_name in self._hdr_icons:
            ic_lbl.setPixmap(make_studio_icon(ic_name, color=ic_acc, size=13).pixmap(13, 13))
        for btn, ic_name in self._icon_btns:
            btn.setIcon(make_studio_icon(ic_name, color=btn_ic, size=12))
        if self._preset_lbl is not None:
            self._preset_lbl.setStyleSheet(f"color: {sub_col}; font-size: 10px;")
        for div in self.findChildren(QFrame, "BoneConstraintDivider"):
            div.setStyleSheet(f"background-color: {div_col}; max-height: 1px; border: none;")

    def _hdr(self, text: str, icon_name: str = "") -> QWidget:
        wrap = QWidget()
        row = QHBoxLayout(wrap)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(5)
        if icon_name:
            ic_lbl = QLabel()
            ic_lbl.setFixedSize(13, 13)
            self._hdr_icons.append((ic_lbl, icon_name))
            row.addWidget(ic_lbl)
        lbl = QLabel(text)
        self._hdr_lbls.append(lbl)
        row.addWidget(lbl)
        row.addStretch()
        return wrap

    def _spin(self, val: float, lo: float, hi: float, suffix: str, dec: int) -> QDoubleSpinBox:
        s = QDoubleSpinBox()
        s.setRange(lo, hi)
        s.setDecimals(dec)
        if suffix:
            s.setSuffix(suffix)
        s.setFixedSize(56, 22)
        s.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        s.setValue(val)
        return s

    def _bone_combo(self, current_id: str | None) -> QComboBox:
        cb = QComboBox()
        cb.setFixedHeight(22)
        cb.setMinimumWidth(100)
        cb.addItem("<None>", "")
        for b in self._bone_layer.bones:
            if b.id != self._bone.id:
                cb.addItem(b.name, b.id)
        if current_id:
            idx = cb.findData(current_id)
            if idx >= 0:
                cb.setCurrentIndex(idx)
        return cb

    def _sync_ctrl_enabled(self) -> None:
        a_on = bool(self._ctrl_cb.currentData())
        self._ctrl_scale.setEnabled(a_on)
        self._ctrl_delay.setEnabled(a_on)
        p_on = bool(self._pctrl_cb.currentData())
        self._pctrl_sx.setEnabled(p_on)
        self._pctrl_sy.setEnabled(p_on)
        self._pctrl_delay.setEnabled(p_on)
        s_on = bool(self._sctrl_cb.currentData())
        self._sctrl_sc.setEnabled(s_on)
        self._sctrl_delay.setEnabled(s_on)

    def _target_bones(self) -> list[Bone]:
        """Return all selected bones in the active BoneLayer (always including self._bone)."""
        sel_ids = list(getattr(self._state, "selected_bone_ids", []) or [])
        targets = [b for b in self._bone_layer.bones if b.id in sel_ids]
        if not targets or self._bone not in targets:
            targets = [self._bone] + [b for b in targets if b.id != self._bone.id]
        return targets

    def _set_attr(self, attr: str, value) -> None:
        own_tx = self._state.begin_undo_transaction(f"Bone Constraint: {attr}")
        for b in self._target_bones():
            setattr(b, attr, value)
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()

    def _apply_limits(self, enabled: bool) -> None:
        self._min_ang.setEnabled(enabled)
        self._max_ang.setEnabled(enabled)
        own_tx = self._state.begin_undo_transaction("Bone Angle Constraints")
        for b in self._target_bones():
            if enabled:
                b.min_angle = self._min_ang.value()
                b.max_angle = self._max_ang.value()
            else:
                b.min_angle = None
                b.max_angle = None
        if own_tx:
            self._state.commit_undo_transaction()
        self._state.scene_dirty.emit()

    def _sync_dyn_enabled(self) -> None:
        master = self._dyn_chk.isChecked()
        for chk in (self._dyn_ang, self._dyn_pos, self._dyn_scl, self._dyn_wnd):
            chk.setEnabled(master)
        for w in self._ang_spins:
            w.setEnabled(master and self._dyn_ang.isChecked())
        for w in self._pos_spins:
            w.setEnabled(master and self._dyn_pos.isChecked())
        for w in self._scl_spins:
            w.setEnabled(master and self._dyn_scl.isChecked())

    def _toggle_dynamics(self, enabled: bool) -> None:
        own_tx = self._state.begin_undo_transaction("Toggle Bone Dynamics")
        for b in self._target_bones():
            b.dynamics_enabled = enabled
        if own_tx:
            self._state.commit_undo_transaction()
        self._sync_dyn_enabled()
        self._state.scene_dirty.emit()

    def _apply_physics_preset(self, preset_id: str) -> None:
        from src.core.rigging.rig_tools import apply_physics_preset

        ids = [b.id for b in self._target_bones()]
        own_tx = self._state.begin_undo_transaction(f"Bone Physics Preset: {preset_id}")
        apply_physics_preset(
            self._bone_layer,
            ids,
            preset_id,
            include_children=self._preset_chain_chk.isChecked(),
        )
        if own_tx:
            self._state.commit_undo_transaction()
        b = self._bone
        for chk, val in (
            (self._dyn_chk, b.dynamics_enabled),
            (self._dyn_ang, bool(getattr(b, "dyn_angle_enabled", True))),
            (self._dyn_pos, bool(getattr(b, "dyn_pos_enabled", False))),
            (self._dyn_scl, bool(getattr(b, "dyn_scale_enabled", False))),
            (self._dyn_wnd, b.wind_strength > 0.01),
        ):
            chk.blockSignals(True)
            chk.setChecked(val)
            chk.blockSignals(False)
        for sp, val in (
            (self._torque, b.torque_force),
            (self._spring, b.spring_force),
            (self._damping, b.damping_force),
            (self._weight, b.weight),
        ):
            sp.blockSignals(True)
            sp.setValue(float(val))
            sp.blockSignals(False)
        self._sync_dyn_enabled()
        self._state.scene_dirty.emit()
