"""Image tab (Image Settings + Toon Settings) for Layer Settings matching Moho Pro."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from PySide6.QtCore import QSize
from PySide6.QtGui import QImage
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.core.model.layers import ImageLayer, Layer
from src.core.model.types import LayerType
from src.state.studio_state import StudioState
from src.ui.components.spinner import MathSpinBox as QSpinBox
from src.ui.dialogs.layer_settings.base_tab import BaseLayerSettingsTab
from src.ui.modern_icons import make_studio_icon


class ImageTab(BaseLayerSettingsTab):
    """Image tab: source image, sampling/quality, warp layer, and Toon Shading."""

    def __init__(self, state: StudioState, layer: ImageLayer, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._layer = layer

        root = QHBoxLayout(self)
        root.setSpacing(12)

        # Left column: Image Settings
        img_gb = QGroupBox("Image Settings")
        il = QVBoxLayout(img_gb)
        il.setSpacing(6)

        src_btn = QPushButton("Set Source Image...")
        src_btn.setIcon(make_studio_icon("image_file", size=14))
        src_btn.setIconSize(QSize(14, 14))
        src_btn.clicked.connect(self._pick_source_image)
        rev_btn = QPushButton("Reveal Source Image...")
        rev_btn.setIcon(make_studio_icon("folder_plus", size=14))
        rev_btn.setIconSize(QSize(14, 14))
        rev_btn.clicked.connect(self._reveal_source_image)
        il.addWidget(src_btn)
        il.addWidget(rev_btn)

        self.loop_movie = QCheckBox("Loop movie indefinitely")
        self.loop_movie.setChecked(bool(getattr(layer, "loop_movie", False)))
        self.play_back = QCheckBox("Play backwards")
        self.play_back.setChecked(bool(getattr(layer, "play_backwards", False)))
        self.persist_first = QCheckBox("Persist first frame")
        self.persist_first.setChecked(bool(getattr(layer, "persist_first_frame", False)))
        self.persist_last = QCheckBox("Persist last frame")
        self.persist_last.setChecked(bool(getattr(layer, "persist_last_frame", False)))
        self.premult_alpha = QCheckBox("Premultiplied alpha")
        self.premult_alpha.setChecked(bool(getattr(layer, "premultiplied_alpha", False)))
        for cb in (self.loop_movie, self.play_back, self.persist_first, self.persist_last, self.premult_alpha):
            il.addWidget(cb)

        fps_row = QHBoxLayout()
        fps_row.addWidget(QLabel("Movie FPS"))
        self.movie_fps = QSpinBox()
        self.movie_fps.setRange(0, 240)
        self.movie_fps.setSuffix(" fps")
        self.movie_fps.setValue(int(getattr(layer, "movie_fps", 0)))
        fps_row.addWidget(self.movie_fps, 1)
        il.addLayout(fps_row)

        self.warp_bones = QCheckBox("Warp using bones")
        self.warp_bones.setChecked(bool(getattr(layer, "warp_using_bones", True)))
        self.nearest_neighbor = QCheckBox("Nearest neighbor sampling")
        self.nearest_neighbor.setChecked(bool(getattr(layer, "nearest_neighbor", False)))
        self.higher_quality = QCheckBox("Higher quality rendering")
        self.higher_quality.setChecked(bool(getattr(layer, "higher_quality_rendering", False)))
        self.unwrapped = QCheckBox("Unwrapped")
        self.unwrapped.setChecked(bool(getattr(layer, "unwrapped", False)))
        for cb in (self.warp_bones, self.nearest_neighbor, self.higher_quality, self.unwrapped):
            il.addWidget(cb)

        il.addWidget(QLabel("Select warp layer:"))
        self.warp_cb = QComboBox()
        self.warp_cb.addItem("None", "")

        def _collect_warps(items) -> None:
            for lyr in items:
                if lyr.id != layer.id and getattr(lyr, "layer_type", None) in (LayerType.MESH3D, LayerType.VECTOR):
                    self.warp_cb.addItem(lyr.name, lyr.id)
                if getattr(lyr, "children", None):
                    _collect_warps(lyr.children)

        _collect_warps(state.doc.layers)
        cur_warp = getattr(layer, "curver_layer_id", None) or getattr(layer, "mesh_layer_id", None) or ""
        widx = self.warp_cb.findData(cur_warp)
        if widx >= 0:
            self.warp_cb.setCurrentIndex(widx)
        il.addWidget(self.warp_cb)
        il.addStretch()

        # Right column: Toon Settings
        toon_gb = QGroupBox("Toon Settings")
        tl = QVBoxLayout(toon_gb)
        tl.setSpacing(6)

        self.toon_effect = QCheckBox("Toon effect")
        self.toon_effect.setChecked(bool(getattr(layer, "toon_effect", False)))
        tl.addWidget(self.toon_effect)

        tf = QFormLayout()
        self.edge_level = QSpinBox()
        self.edge_level.setRange(0, 255)
        self.edge_level.setValue(int(getattr(layer, "toon_edge_level", 216)))
        self.gray_level = QSpinBox()
        self.gray_level.setRange(0, 255)
        self.gray_level.setValue(int(getattr(layer, "toon_gray_level", 96)))
        self.black_level = QSpinBox()
        self.black_level.setRange(0, 255)
        self.black_level.setValue(int(getattr(layer, "toon_black_level", 32)))
        self.saturation = QSpinBox()
        self.saturation.setRange(0, 200)
        self.saturation.setValue(int(getattr(layer, "toon_saturation", 60)))
        self.lightness = QSpinBox()
        self.lightness.setRange(-100, 100)
        self.lightness.setValue(int(getattr(layer, "toon_lightness", 0)))
        self.quantization = QSpinBox()
        self.quantization.setRange(2, 32)
        self.quantization.setValue(int(getattr(layer, "toon_quantization", 6)))

        tf.addRow("Edge level", self.edge_level)
        tf.addRow("Gray level", self.gray_level)
        tf.addRow("Black level", self.black_level)
        tf.addRow("Saturation", self.saturation)
        tf.addRow("Lightness", self.lightness)
        tf.addRow("Quantization", self.quantization)
        tl.addLayout(tf)
        tl.addStretch()

        toon_spins = (
            self.edge_level,
            self.gray_level,
            self.black_level,
            self.saturation,
            self.lightness,
            self.quantization,
        )

        def _sync_toon_enabled(on: bool) -> None:
            for sp in toon_spins:
                sp.setEnabled(on)

        self.toon_effect.toggled.connect(_sync_toon_enabled)
        _sync_toon_enabled(self.toon_effect.isChecked())

        root.addWidget(img_gb, 1)
        root.addWidget(toon_gb, 1)

    def _pick_source_image(self) -> None:
        start_dir = str(Path(self._layer.image_path).parent) if self._layer.image_path else ""
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Set Source Image",
            start_dir,
            "Images (*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff)",
        )
        if not path:
            return
        self._layer.image_path = path
        qimg = QImage(path)
        if not qimg.isNull():
            self._layer.width = float(qimg.width())
            self._layer.height = float(qimg.height())
        self._state.scene_dirty.emit()

    def _reveal_source_image(self) -> None:
        p = Path(self._layer.image_path) if self._layer.image_path else None
        if p is not None and p.exists():
            if os.name == "nt":
                subprocess.Popen(["explorer", "/select,", str(p)])

    def apply_to_layer(self, layer: Layer) -> None:
        if not isinstance(layer, ImageLayer):
            return
        layer.loop_movie = self.loop_movie.isChecked()
        layer.play_backwards = self.play_back.isChecked()
        layer.persist_first_frame = self.persist_first.isChecked()
        layer.persist_last_frame = self.persist_last.isChecked()
        layer.premultiplied_alpha = self.premult_alpha.isChecked()
        layer.movie_fps = int(self.movie_fps.value())
        layer.warp_using_bones = self.warp_bones.isChecked()
        layer.nearest_neighbor = self.nearest_neighbor.isChecked()
        layer.higher_quality_rendering = self.higher_quality.isChecked()
        layer.unwrapped = self.unwrapped.isChecked()
        layer.toon_effect = self.toon_effect.isChecked()
        layer.toon_edge_level = int(self.edge_level.value())
        layer.toon_gray_level = int(self.gray_level.value())
        layer.toon_black_level = int(self.black_level.value())
        layer.toon_saturation = int(self.saturation.value())
        layer.toon_lightness = int(self.lightness.value())
        layer.toon_quantization = int(self.quantization.value())

        wid = str(self.warp_cb.currentData() or "")
        w_lyr = self._state.doc.find_layer(wid) if wid else None
        if w_lyr is not None and getattr(w_lyr, "curver_enabled", False):
            layer.curver_layer_id = wid
            layer.mesh_layer_id = None
        else:
            layer.mesh_layer_id = wid or None
            if not wid:
                layer.curver_layer_id = None
