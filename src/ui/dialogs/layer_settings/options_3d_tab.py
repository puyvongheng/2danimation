"""3D Options tab for Layer Settings dialog."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QFormLayout, QVBoxLayout, QWidget

from src.core.model.layers import Layer, VectorLayer
from src.ui.dialogs.layer_settings.base_tab import BaseLayerSettingsTab


class Options3DTab(BaseLayerSettingsTab):
    """3D Options tab: 3D Conversion mode for Vector layers."""

    def __init__(self, layer: Layer, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        tl3 = QVBoxLayout(self)
        top3 = QFormLayout()
        self.v3d_cb = QComboBox()
        self.v3d_cb.addItems(["None", "Extrude", "Inflate", "Lathe"])
        cur_3d = str(getattr(layer, "vector_3d_mode", "none")).title()
        i3d = self.v3d_cb.findText(cur_3d)
        if i3d >= 0:
            self.v3d_cb.setCurrentIndex(i3d)
        top3.addRow("3D Conversion:", self.v3d_cb)
        tl3.addLayout(top3)
        tl3.addStretch()

    def apply_to_layer(self, layer: Layer) -> None:
        if isinstance(layer, VectorLayer):
            layer.vector_3d_mode = self.v3d_cb.currentText().lower()
