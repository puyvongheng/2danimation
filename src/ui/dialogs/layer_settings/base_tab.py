"""Base class for Layer Settings dialog tabs."""
from __future__ import annotations

from PySide6.QtWidgets import QWidget

from src.core.model.layers import Layer


class BaseLayerSettingsTab(QWidget):
    """Base OOP widget for a single Layer Settings tab."""

    def apply_to_layer(self, layer: Layer) -> None:
        """Write this tab's control values onto ``layer``."""
        raise NotImplementedError
