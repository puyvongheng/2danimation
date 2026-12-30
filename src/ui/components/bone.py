"""Reusable Bone UI components: BoneBadge, BoneQuickActionsBar, BoneSummaryCard."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from src.core.model.layers import BoneLayer
from src.state.studio_state import StudioState


class BoneBadge(QLabel):
    """Compact pill showing active bone name & parent/angle info."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("No Bone", parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.apply_theme_styles()

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode
        light = is_light_mode()
        bg = "#EFF6FF" if light else "#1e293b"
        fg = "#1D4ED8" if light else "#93c5fd"
        bdr = "#93C5FD" if light else "#334155"
        self.setStyleSheet(
            f"background:{bg}; color:{fg}; border:1px solid {bdr}; "
            "border-radius:0px; padding:2px 8px; font-size:10px; font-weight:600;"
        )

    def set_bone(self, name: str | None, angle: float = 0.0, is_pin: bool = False) -> None:
        if not name:
            self.setText("No Bone")
            return
        kind = "Pin" if is_pin else f"{angle:.1f}°"
        self.setText(f"{name} ({kind})")


class BoneQuickActionsBar(QWidget):
    """Compact bar of common Bone rigging actions (Auto-Bind, Bind 100%, Reset Pose)."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        for label, tip, fn in [
            ("Auto-Bind", "Auto Flexi-Bind selected layer to bones", state.auto_bind_selected_layer),
            ("Bind 100%", "Bind selected layer 100% to selected bone", state.bind_selected_layer_to_bone),
            ("Reset Bone", "Reset selected bone pose", state.reset_selected_bone),
        ]:
            btn = QPushButton(label)
            btn.setToolTip(tip)
            btn.clicked.connect(fn)
            row.addWidget(btn)


class BoneSummaryCard(QWidget):
    """Read-only summary card for the currently selected bone."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 4, 6, 4)
        lay.setSpacing(2)
        self._badge = BoneBadge(self)
        self._info = QLabel("")
        self._info.setStyleSheet("color:#94a3b8; font-size:10px;")
        lay.addWidget(self._badge)
        lay.addWidget(self._info)
        state.selection_changed.connect(self.refresh)
        state.scene_dirty.connect(self.refresh)
        self.refresh()

    def refresh(self) -> None:
        lyr = self._state.get_selected_layer()
        bid = self._state.selected_bone_id
        if not isinstance(lyr, BoneLayer) or not bid:
            self._badge.set_bone(None)
            self._info.setText("Select a bone on stage")
            return
        bone = lyr.get_bone(bid)
        if bone is None:
            self._badge.set_bone(None)
            self._info.setText("")
            return
        self._badge.set_bone(bone.name, bone.angle, bone.is_pin)
        parent = lyr.get_bone(bone.parent_id) if bone.parent_id else None
        p_txt = parent.name if parent else "Root"
        self._info.setText(f"Parent: {p_txt} | Strength: {bone.strength:.0f}")
