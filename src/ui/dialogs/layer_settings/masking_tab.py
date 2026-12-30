"""Masking & Track Matte tab for Layer Settings dialog (Moho Pro style)."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QFormLayout, QGroupBox, QRadioButton, QVBoxLayout, QWidget,
)

from src.core.model.layers import BoneLayer, GroupLayer, Layer, SwitchLayer
from src.state.studio_state import StudioState
from src.ui.dialogs.layer_settings.base_tab import BaseLayerSettingsTab


class MaskingTab(BaseLayerSettingsTab):
    """Masking tab: Moho Pro Group Mask, Layer Masking, Expand mask, and Track Matte."""

    def __init__(self, state: StudioState, layer: Layer, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        ml = QVBoxLayout(self)
        ml.setSpacing(8)
        cur_mm = str(getattr(layer, "mask_mode", "none"))
        is_container = isinstance(layer, (GroupLayer, BoneLayer, SwitchLayer)) or bool(getattr(layer, "children", None))

        # 1. Group Mask (Moho Pro style)
        self.group_mask_group = QButtonGroup(self)
        gb_grp = QGroupBox("Group Mask")
        gf = QVBoxLayout(gb_grp)
        gf.setSpacing(4)
        for m_id, m_lbl in [
            ("none", "No masking in this group"),
            ("reveal_all", "Reveal all"),
            ("hide_all", "Hide all"),
        ]:
            rb = QRadioButton(m_lbl)
            rb.setProperty("mask_val", m_id)
            rb.setChecked((cur_mm == m_id) if is_container else (m_id == "none"))
            rb.setEnabled(is_container)
            self.group_mask_group.addButton(rb)
            gf.addWidget(rb)
        ml.addWidget(gb_grp)

        # 2. Layer Masking (Moho Pro style)
        self.layer_mask_group = QButtonGroup(self)
        gb_lyr = QGroupBox("Layer Masking")
        lf = QVBoxLayout(gb_lyr)
        lf.setSpacing(4)
        for m_id, m_lbl in [
            ("none", "Mask this layer"),
            ("do_not_mask", "Don't mask this layer"),
            ("mask", "+ Add to mask"),
            ("mask_invisible", "+ Add to mask, but keep invisible"),
            ("subtract_invisible", "- Subtract from mask (this layer will be invisible)"),
            ("clear_add", "+ Clear the mask, then add this layer to it"),
            ("clear_add_invisible", "+ Clear the mask, then add this layer invisibly to it"),
        ]:
            rb = QRadioButton(m_lbl)
            rb.setProperty("mask_val", m_id)
            rb.setChecked((cur_mm == m_id) if not is_container else (m_id == "none"))
            rb.setEnabled(not is_container)
            self.layer_mask_group.addButton(rb)
            lf.addWidget(rb)
        ml.addWidget(gb_lyr)

        # Keep alias for existing callers/tests
        self.mask_radio_group = self.group_mask_group if is_container else self.layer_mask_group
        self._is_container = is_container

        self.expand_mask_chk = QCheckBox("Expand mask by a pixel")
        self.expand_mask_chk.setChecked(bool(getattr(layer, "expand_mask_pixel", False)))
        ml.addWidget(self.expand_mask_chk)

        if is_container:
            self.clip_children_chk: QCheckBox | None = QCheckBox("Clip Children to First Layer (Frame Clip)")
            self.clip_children_chk.setChecked(bool(getattr(layer, "clip_children", False)))
            ml.addWidget(self.clip_children_chk)
        else:
            self.clip_children_chk = None

        gb_tm = QGroupBox("Track Matte (Use Another Layer as Matte)")
        tmf = QFormLayout(gb_tm)
        self.matte_mode_cb = QComboBox()
        for mm_id, mm_lbl in [("none", "None"), ("alpha", "Alpha Matte (Show inside)"), ("inverted", "Inverted Alpha Matte (Cutout)")]:
            self.matte_mode_cb.addItem(mm_lbl, mm_id)
        cur_mmd = str(getattr(layer, "matte_mode", "none"))
        idx_mmd = self.matte_mode_cb.findData(cur_mmd)
        if idx_mmd >= 0:
            self.matte_mode_cb.setCurrentIndex(idx_mmd)
        self.matte_layer_cb = QComboBox()
        self.matte_layer_cb.addItem("None", "")

        def _walk_layers(items):
            for cand in items:
                yield cand
                if getattr(cand, "children", None):
                    yield from _walk_layers(cand.children)

        for cand in _walk_layers(state.doc.layers):
            if cand.id != layer.id:
                self.matte_layer_cb.addItem(cand.name, cand.id)
        cur_mid = getattr(layer, "matte_layer_id", None) or ""
        idx_mid = self.matte_layer_cb.findData(cur_mid)
        if idx_mid >= 0:
            self.matte_layer_cb.setCurrentIndex(idx_mid)
        tmf.addRow("Matte Mode:", self.matte_mode_cb)
        tmf.addRow("Matte Layer:", self.matte_layer_cb)
        ml.addWidget(gb_tm)
        ml.addStretch()

    def apply_to_layer(self, layer: Layer) -> None:
        grp = self.group_mask_group if self._is_container else self.layer_mask_group
        chk_btn = grp.checkedButton()
        if chk_btn is not None:
            layer.mask_mode = str(chk_btn.property("mask_val") or "none")
        layer.expand_mask_pixel = bool(self.expand_mask_chk.isChecked())
        if self.clip_children_chk is not None:
            layer.clip_children = bool(self.clip_children_chk.isChecked())
        layer.matte_mode = str(self.matte_mode_cb.currentData() or "none")
        mid_val = str(self.matte_layer_cb.currentData() or "")
        layer.matte_layer_id = mid_val if mid_val else None
