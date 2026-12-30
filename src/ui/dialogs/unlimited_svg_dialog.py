"""Interactive Image-to-Vector dialog powered by local offline `VTracer`."""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from src.core.model.layers import ImageLayer, VectorLayer
from src.engine.unlimited_svg import (
    is_vtracer_available,
    vectorize_with_vtracer,
)

if TYPE_CHECKING:
    from src.state.studio_state import StudioState


class _VectorizeWorker(QThread):
    progress = Signal(str, int)
    succeeded = Signal(str, bool)  # (svg_text, unpad_2048)
    failed = Signal(str)

    def __init__(self, mode: str, image_path: str, params: dict, parent=None) -> None:
        super().__init__(parent)
        self._mode = mode
        self._image_path = image_path
        self._params = params
        self._cancelled = False

    def request_cancel(self) -> None:
        self._cancelled = True

    def _is_cancelled(self) -> bool:
        return self._cancelled

    def run(self) -> None:
        try:
            cb = lambda msg, pct: self.progress.emit(str(msg), int(pct))
            if self._mode == "vtracer":
                svg, unpad = vectorize_with_vtracer(
                    self._image_path,
                    preset=str(self._params.get("preset", "character")),
                    color_precision=int(self._params.get("color_precision", 6)),
                    filter_speckle=int(self._params.get("filter_speckle", 4)),
                    on_progress=cb,
                )
            else:
                raise ValueError(f"Unknown vectorizer engine: {self._mode}")
            if self._cancelled:
                self.failed.emit("Cancelled.")
                return
            self.succeeded.emit(svg, unpad)
        except Exception as exc:
            self.failed.emit(str(exc))


class UnlimitedSvgDialog(QDialog):
    """Convert any selected `ImageLayer` or disk image into an editable `VectorLayer`."""

    def __init__(self, state: StudioState, parent: QWidget | None = None, image_layer: ImageLayer | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._worker: _VectorizeWorker | None = None
        self._last_svg_text: str = ""
        self._created_layer: VectorLayer | None = None

        sel = image_layer or state.get_selected_layer()
        self._source_layer: ImageLayer | None = sel if isinstance(sel, ImageLayer) else None
        if self._source_layer is None:
            # Auto-find first visible ImageLayer if user opened dialog while another layer was selected
            self._source_layer = next(
                (l for l in self._iter_all_layers(state.doc.layers) if isinstance(l, ImageLayer) and l.visible),
                None,
            )

        self.setWindowTitle("✨ Image to Vector — Bezier Vectorizer (VTracer)")
        self.setMinimumWidth(540)
        self._build_ui()
        self._sync_engine_panels()

    @staticmethod
    def _iter_all_layers(items):
        for it in items:
            yield it
            for ch in getattr(it, "children", None) or ():
                yield from UnlimitedSvgDialog._iter_all_layers([ch])

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(10)

        from src.ui.theme import is_light_mode
        _muted = "#475569" if is_light_mode() else "#94A3B8"
        hdr = QLabel(
            "<b>Convert Raster Image (PNG / JPG / WebP) → Editable Vector Shapes</b><br>"
            f"<span style='color:{_muted}; font-size:11px;'>"
            "Instant offline <b>VTracer</b> Bezier spline vectorization (0 VRAM)."
            "</span>"
        )
        hdr.setWordWrap(True)
        root.addWidget(hdr)

        # Source Image Group
        src_grp = QGroupBox("1. Source Image")
        src_form = QFormLayout(src_grp)

        self._layer_combo = QComboBox()
        self._layer_combo.addItem("📁 Load Image File from Disk...", "")
        for lyr in self._iter_all_layers(self._state.doc.layers):
            if isinstance(lyr, ImageLayer):
                self._layer_combo.addItem(f"🖼 Layer: {lyr.name}", lyr.id)
        if self._source_layer is not None:
            idx = self._layer_combo.findData(self._source_layer.id)
            if idx >= 0:
                self._layer_combo.setCurrentIndex(idx)
        self._layer_combo.currentIndexChanged.connect(self._on_source_layer_changed)
        src_form.addRow("Target:", self._layer_combo)

        file_row = QHBoxLayout()
        init_path = self._source_layer.image_path if self._source_layer is not None else ""
        self._path_edit = QLineEdit(init_path)
        self._path_edit.setPlaceholderText("Select an ImageLayer or browse a PNG/JPG/WebP file...")
        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self._browse_image)
        file_row.addWidget(self._path_edit, 1)
        file_row.addWidget(browse_btn)
        src_form.addRow("Image File:", file_row)
        root.addWidget(src_grp)

        # Engine Selection Group
        eng_grp = QGroupBox("2. Vectorization Engine")
        eng_layout = QVBoxLayout(eng_grp)
        self._engine_combo = QComboBox()
        if is_vtracer_available():
            self._engine_combo.addItem(
                "⚡ Local Fast Bezier Splines (VTracer — Offline, <0.2s, 0 GB VRAM)",
                "vtracer",
            )
        else:
            self._engine_combo.addItem("VTracer (not installed)", "vtracer")
        self._engine_combo.currentIndexChanged.connect(lambda _i: self._sync_engine_panels())
        eng_layout.addWidget(self._engine_combo)

        self._engine_hint = QLabel("")
        self._engine_hint.setWordWrap(True)
        self._engine_hint.setStyleSheet(f"color: {_muted}; font-size: 11px; padding: 2px 4px;")
        eng_layout.addWidget(self._engine_hint)

        # VTracer settings widget
        self._vt_panel = QWidget()
        vt_form = QFormLayout(self._vt_panel)
        vt_form.setContentsMargins(0, 4, 0, 0)
        self._vt_preset = QComboBox()
        self._vt_preset.addItem("🎨 Character / Cartoon Illustration (Recommended)", "character")
        self._vt_preset.addItem("🔍 High-Detail Artwork (More Shapes & Colors)", "detailed")
        self._vt_preset.addItem("🏷 Clean Flat Logo / Icon (Fewer Points)", "flat_logo")
        self._vt_preset.addItem("✒️ Black & White Ink / Line Art", "line_art")
        vt_form.addRow("Style Preset:", self._vt_preset)

        self._vt_color_prec = QSpinBox()
        self._vt_color_prec.setRange(2, 8)
        self._vt_color_prec.setValue(6)
        vt_form.addRow("Color Precision (2..8):", self._vt_color_prec)

        self._vt_speckle = QSpinBox()
        self._vt_speckle.setRange(0, 32)
        self._vt_speckle.setValue(4)
        self._vt_speckle.setSuffix(" px")
        vt_form.addRow("Ignore Tiny Speckles:", self._vt_speckle)
        eng_layout.addWidget(self._vt_panel)
        root.addWidget(eng_grp)

        # Layer output options
        out_grp = QGroupBox("3. Output Vector Layer Options")
        out_layout = QVBoxLayout(out_grp)
        self._hide_src_chk = QCheckBox("Hide original Image Layer after creating Vector Layer")
        self._hide_src_chk.setChecked(True)
        self._auto_bind_chk = QCheckBox("Auto-Bind Vector Points to Bone Rig (if inside a Bone Layer)")
        self._auto_bind_chk.setChecked(True)
        out_layout.addWidget(self._hide_src_chk)
        out_layout.addWidget(self._auto_bind_chk)
        root.addWidget(out_grp)

        # Progress bar & status
        self._progress = QProgressBar()
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        self._status_lbl = QLabel("Ready.")
        self._status_lbl.setWordWrap(True)
        root.addWidget(self._progress)
        root.addWidget(self._status_lbl)

        # Action Buttons
        from PySide6.QtCore import QSize
        from src.ui.modern_icons import make_studio_icon
        btn_row = QHBoxLayout()
        self._save_svg_btn = QPushButton("Export .SVG...")
        self._save_svg_btn.setIcon(make_studio_icon("save", size=14))
        self._save_svg_btn.setIconSize(QSize(14, 14))
        self._save_svg_btn.setEnabled(False)
        self._save_svg_btn.clicked.connect(self._export_svg_file)
        btn_row.addWidget(self._save_svg_btn)
        btn_row.addStretch(1)

        self._cancel_btn = QPushButton("Cancel")
        self._cancel_btn.clicked.connect(self._on_cancel_clicked)
        self._run_btn = QPushButton("Convert to Vector Layer")
        self._run_btn.setIcon(make_studio_icon("fx_sparkles", color="#FFFFFF", size=14))
        self._run_btn.setIconSize(QSize(14, 14))
        self._run_btn.setDefault(True)
        from src.ui.theme import is_light_mode
        _dis_bg = "#E2E8F0" if is_light_mode() else "#475569"
        _dis_fg = "#64748B" if is_light_mode() else "#94A3B8"
        self._run_btn.setStyleSheet(
            "QPushButton { background-color: #2563EB; color: white; font-weight: bold; padding: 6px 16px; border-radius: 0px; }"
            "QPushButton:hover { background-color: #1D4ED8; }"
            f"QPushButton:disabled {{ background-color: {_dis_bg}; color: {_dis_fg}; }}"
        )
        self._run_btn.clicked.connect(self._start_conversion)
        btn_row.addWidget(self._cancel_btn)
        btn_row.addWidget(self._run_btn)
        root.addLayout(btn_row)

    def _on_source_layer_changed(self, _idx: int) -> None:
        lid = str(self._layer_combo.currentData() or "")
        lyr = self._state.doc.find_layer(lid) if lid else None
        self._source_layer = lyr if isinstance(lyr, ImageLayer) else None
        if self._source_layer is not None:
            self._path_edit.setText(self._source_layer.image_path)
            self._hide_src_chk.setEnabled(True)
        else:
            self._hide_src_chk.setEnabled(False)

    def _browse_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Raster Image to Vectorize",
            "",
            "Images (*.png *.jpg *.jpeg *.webp *.bmp);;All Files (*.*)",
        )
        if path:
            self._layer_combo.setCurrentIndex(0)
            self._path_edit.setText(path)

    def _sync_engine_panels(self) -> None:
        self._vt_panel.setVisible(True)
        self._engine_hint.setText(
            "⚡ Converts any character/logo/artwork into smooth editable Bezier VectorPaths offline in <0.2 seconds with 0 VRAM."
        )

    def _start_conversion(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        img_path = self._path_edit.text().strip()
        if not img_path or not os.path.isfile(img_path):
            QMessageBox.warning(self, "Image Not Found", "Please select a valid Image Layer or browse an image file on disk.")
            return
        mode = str(self._engine_combo.currentData() or "vtracer")
        params = {
            "preset": str(self._vt_preset.currentData() or "character"),
            "color_precision": self._vt_color_prec.value(),
            "filter_speckle": self._vt_speckle.value(),
        }
        self._set_busy(True, "Starting vectorization...")
        self._worker = _VectorizeWorker(mode, img_path, params, self)
        self._worker.progress.connect(self._on_worker_progress)
        self._worker.succeeded.connect(self._on_conversion_succeeded)
        self._worker.failed.connect(self._on_worker_failed)
        self._worker.start()

    def _on_worker_progress(self, msg: str, pct: int) -> None:
        self._status_lbl.setText(msg)
        self._progress.setValue(max(0, min(100, pct)))

    def _on_conversion_succeeded(self, svg_text: str, unpad_2048: bool) -> None:
        self._last_svg_text = svg_text
        self._save_svg_btn.setEnabled(bool(svg_text))
        img_path = self._path_edit.text().strip()
        lid = self._source_layer.id if self._source_layer is not None else None
        vlayer = self._state.convert_image_layer_to_vector(
            layer_id=lid,
            svg_text=svg_text,
            image_path_fallback=img_path,
            unpad_2048=unpad_2048,
            hide_source=self._hide_src_chk.isChecked(),
            auto_bind=self._auto_bind_chk.isChecked(),
        )
        if vlayer is None or not vlayer.paths:
            self._set_busy(False, "⚠️ SVG contained no vector shapes.")
            QMessageBox.warning(self, "No Shapes Parsed", "The generated SVG did not contain any drawable vector paths.")
            return
        self._created_layer = vlayer
        self._set_busy(False, f"✅ Created Vector Layer '{vlayer.name}' with {len(vlayer.paths)} editable shapes!")
        self._progress.setValue(100)
        self.accept()

    def _on_worker_failed(self, err: str) -> None:
        self._set_busy(False, f"❌ Error: {err}")
        if err != "Cancelled.":
            QMessageBox.warning(self, "Vectorization Failed", f"Could not convert image to vector:\n\n{err}")

    def _set_busy(self, busy: bool, msg: str) -> None:
        self._run_btn.setEnabled(not busy)
        self._engine_combo.setEnabled(not busy)
        self._layer_combo.setEnabled(not busy)
        self._status_lbl.setText(msg)
        if busy:
            self._progress.setValue(5)

    def _export_svg_file(self) -> None:
        if not self._last_svg_text:
            return
        default_name = Path(self._path_edit.text().strip() or "vectorized").stem + ".svg"
        out_path, _ = QFileDialog.getSaveFileName(self, "Save Vector SVG", default_name, "SVG Files (*.svg)")
        if out_path:
            Path(out_path).write_text(self._last_svg_text, encoding="utf-8")
            self._status_lbl.setText(f"Saved SVG to {out_path}")

    def _on_cancel_clicked(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.request_cancel()
            self._status_lbl.setText("Cancelling...")
            return
        self.reject()

    def closeEvent(self, event) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.request_cancel()
            self._worker.wait(1000)
        super().closeEvent(event)
