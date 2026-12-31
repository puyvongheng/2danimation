"""Moho Pro style Quick Settings popup for rapid layer visibility & viewport Details."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.core.model.layers import Layer
from src.engine.rendering.artistic_fx import ART_STYLE_CATALOG
from src.state.studio_state import StudioState
from src.ui.dialogs.layer_settings.widgets import build_layer_settings_qss
from src.ui.modern_icons import make_studio_icon


class QuickSettingsDialog(QDialog):
    """Compact Moho Pro Quick Settings popup for layer flags and viewport Details."""

    def apply_theme_styles(self) -> None:
        self.setStyleSheet(build_layer_settings_qss())

    def __init__(self, state: StudioState, layer: Layer, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._layer = layer
        self.setWindowTitle("Quick Settings")
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.Tool)
        self.setMinimumWidth(290)
        self.apply_theme_styles()

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(6)

        root.addWidget(QLabel("Name:"))
        self.name_edit = QLineEdit(layer.name)
        self.name_edit.selectAll()
        root.addWidget(self.name_edit)

        self.vis_chk = QCheckBox("Visible")
        self.vis_chk.setChecked(bool(layer.visible))
        self.hide_edit_chk = QCheckBox("Hidden in editing view")
        self.hide_edit_chk.setChecked(bool(getattr(layer, "hide_in_editing", False)))
        self.dont_render_chk = QCheckBox("Don't render this layer")
        self.dont_render_chk.setChecked(bool(getattr(layer, "dont_render", False)))
        self.ignore_sel_chk = QCheckBox("Ignored by layer selector")
        self.ignore_sel_chk.setChecked(bool(getattr(layer, "ignored_by_layer_selector", False)))
        for cb in (self.vis_chk, self.hide_edit_chk, self.dont_render_chk, self.ignore_sel_chk):
            root.addWidget(cb)

        col_row = QHBoxLayout()
        col_row.addWidget(QLabel("Layer color"))
        self.lcol_combo = QComboBox()
        self.lcol_combo.addItems(["Plain", "Red", "Orange", "Yellow", "Green", "Blue", "Purple"])
        idx = self.lcol_combo.findText(str(getattr(layer, "layer_color", "Plain")))
        if idx >= 0:
            self.lcol_combo.setCurrentIndex(idx)
        col_row.addWidget(self.lcol_combo)
        col_row.addStretch()
        root.addLayout(col_row)

        art_row = QHBoxLayout()
        art_row.addWidget(QLabel("Art Style"))
        self.art_style_cb = QComboBox()
        self.art_style_cb.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.art_style_cb.setMinimumContentsLength(14)
        for sid, lbl_en, lbl_km, _ds, _dsc in ART_STYLE_CATALOG:
            self.art_style_cb.addItem(f"{lbl_en} ({lbl_km})" if sid != "none" else "None (គ្មាន)", sid)
        a_idx = self.art_style_cb.findData(str(getattr(layer, "art_style", "none") or "none").lower().strip())
        self.art_style_cb.setCurrentIndex(a_idx if a_idx >= 0 else 0)
        self.art_style_cb.setToolTip("ប្តូរស្តាយផ្ទៃតួអង្គភ្លាមៗ (Paper Grit, Sketch, Watercolor, Halftone...)")
        art_row.addWidget(self.art_style_cb, 1)
        root.addLayout(art_row)

        det_gb = QGroupBox("Details:")
        dg = QGridLayout(det_gb)
        dg.setHorizontalSpacing(14)
        dg.setVerticalSpacing(4)
        self.paths_chk = QCheckBox("Paths")
        self.paths_chk.setChecked(bool(getattr(layer, "show_paths", True)))
        self.fills_chk = QCheckBox("Fills")
        self.fills_chk.setChecked(bool(getattr(layer, "show_fills", True)))
        self.strokes_chk = QCheckBox("Strokes")
        self.strokes_chk.setChecked(bool(getattr(layer, "show_strokes", True)))
        self.shape_fx_chk = QCheckBox("Shape effects")
        self.shape_fx_chk.setChecked(bool(getattr(layer, "show_shape_effects", True)))
        self.images_chk = QCheckBox("Images")
        self.images_chk.setChecked(bool(getattr(layer, "show_images", True)))
        self.masking_chk = QCheckBox("Masking")
        self.masking_chk.setChecked(bool(getattr(layer, "show_masking", True)))
        self.layer_fx_chk = QCheckBox("Layer effects")
        self.layer_fx_chk.setChecked(bool(getattr(layer, "show_layer_effects", True)))
        self.brushes_chk = QCheckBox("Brushes")
        self.brushes_chk.setChecked(bool(getattr(layer, "show_brushes", True)))
        self.labels_chk = QCheckBox("Labels")
        self.labels_chk.setChecked(bool(getattr(layer, "show_labels", True)))

        dg.addWidget(self.paths_chk, 0, 0)
        dg.addWidget(self.fills_chk, 1, 0)
        dg.addWidget(self.strokes_chk, 2, 0)
        dg.addWidget(self.shape_fx_chk, 3, 0)
        dg.addWidget(self.images_chk, 4, 0)
        dg.addWidget(self.masking_chk, 0, 1)
        dg.addWidget(self.layer_fx_chk, 1, 1)
        dg.addWidget(self.brushes_chk, 2, 1)
        dg.addWidget(self.labels_chk, 3, 1)
        root.addWidget(det_gb)

        bot_row = QHBoxLayout()
        bot_row.addWidget(QLabel("Apply changes to all selected layers:"))
        self.apply_btn = QPushButton("Apply")
        self.apply_btn.setIcon(make_studio_icon("check", size=13))
        self.apply_btn.setIconSize(QSize(13, 13))
        self.apply_btn.clicked.connect(self._apply_and_close)
        bot_row.addWidget(self.apply_btn)
        root.addLayout(bot_row)

        for cb in (
            self.vis_chk, self.hide_edit_chk, self.dont_render_chk, self.ignore_sel_chk,
            self.paths_chk, self.fills_chk, self.strokes_chk, self.shape_fx_chk,
            self.images_chk, self.masking_chk, self.layer_fx_chk, self.brushes_chk, self.labels_chk,
        ):
            cb.toggled.connect(lambda *_a: self._apply_to_targets(single_only=True))
        self.art_style_cb.currentIndexChanged.connect(lambda *_a: self._apply_to_targets(single_only=True))

    def _apply_to_targets(self, single_only: bool = False) -> None:
        targets = [self._layer]
        if not single_only and len(self._state.selected_layer_ids) > 1:
            found = [self._state.doc.find_layer(lid) for lid in self._state.selected_layer_ids]
            targets = [t for t in found if t is not None] or [self._layer]
        new_name = self.name_edit.text().strip()
        art_val = str(self.art_style_cb.currentData() or "none")
        for t in targets:
            if len(targets) == 1 and new_name:
                t.name = new_name
            t.visible = self.vis_chk.isChecked()
            t.hide_in_editing = self.hide_edit_chk.isChecked()
            t.dont_render = self.dont_render_chk.isChecked()
            t.ignored_by_layer_selector = self.ignore_sel_chk.isChecked()
            t.layer_color = self.lcol_combo.currentText()
            t.art_style = art_val
            t.show_paths = self.paths_chk.isChecked()
            t.show_fills = self.fills_chk.isChecked()
            t.show_strokes = self.strokes_chk.isChecked()
            t.show_shape_effects = self.shape_fx_chk.isChecked()
            t.show_images = self.images_chk.isChecked()
            t.show_masking = self.masking_chk.isChecked()
            t.show_layer_effects = self.layer_fx_chk.isChecked()
            t.show_brushes = self.brushes_chk.isChecked()
            t.show_labels = self.labels_chk.isChecked()
        self._state.scene_dirty.emit()
        self._state.document_changed.emit()

    def _apply_and_close(self) -> None:
        own_tx = self._state.begin_undo_transaction("Quick Settings")
        self._apply_to_targets(single_only=False)
        if own_tx:
            self._state.commit_undo_transaction()
        self.accept()
