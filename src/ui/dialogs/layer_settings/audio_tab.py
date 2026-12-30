"""Audio tab (Audio Settings, Spoken Text, and Character -> Mouth Lip-Sync) for Layer Settings."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from src.core.model.layers import Layer, SwitchLayer
from src.state.studio_state import StudioState
from src.ui.components.spinner import MathSpinBox as QSpinBox
from src.ui.dialogs.layer_settings.base_tab import BaseLayerSettingsTab


class AudioTab(BaseLayerSettingsTab):
    """Moho Pro style Audio tab: source audio, level, spatial positioning, spoken text, and Character->Mouth sync."""

    def __init__(self, state: StudioState, layer: Layer, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._layer = layer

        root = QVBoxLayout(self)
        root.setSpacing(8)

        gb = QGroupBox("Audio Settings")
        gl = QVBoxLayout(gb)
        gl.setSpacing(6)

        src_btn = QPushButton("Set Source Audio...")
        src_btn.clicked.connect(self._pick_audio)
        rev_btn = QPushButton("Reveal Source Audio...")
        rev_btn.clicked.connect(self._reveal_audio)
        gl.addWidget(src_btn)
        gl.addWidget(rev_btn)

        lvl_row = QHBoxLayout()
        lvl_row.addWidget(QLabel("Audio level"))
        self.level_sp = QSpinBox()
        self.level_sp.setRange(0, 200)
        self.level_sp.setSuffix("%")
        self.level_sp.setValue(int(round(float(getattr(layer, "audio_level", 1.0)) * 100.0)))
        lvl_row.addWidget(self.level_sp)
        lvl_row.addStretch()
        gl.addLayout(lvl_row)

        self.spatial_chk = QCheckBox("Spatial positioning")
        self.spatial_chk.setChecked(bool(getattr(layer, "spatial_positioning", True)))
        gl.addWidget(self.spatial_chk)
        root.addWidget(gb)

        root.addWidget(QLabel("For more accurate lip-syncing, enter the spoken text below:"))
        self.spoken_edit = QTextEdit(str(getattr(layer, "spoken_text", "")))
        self.spoken_edit.setMaximumHeight(90)
        root.addWidget(self.spoken_edit)

        sync_gb = QGroupBox("Character & Mouth Switch (Auto Lip-Sync)")
        sl = QVBoxLayout(sync_gb)
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("Character:"))
        self.char_cb = QComboBox()
        self.char_cb.addItem("All Characters / Layers", "")
        for lyr in state.doc.layers:
            if getattr(lyr, "children", None) and self._switches_under(lyr.children):
                self.char_cb.addItem(lyr.name, lyr.id)
        row1.addWidget(self.char_cb, 1)
        sl.addLayout(row1)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("Mouth Switch:"))
        self.switch_cb = QComboBox()
        row2.addWidget(self.switch_cb, 1)
        sl.addLayout(row2)

        self.char_cb.currentIndexChanged.connect(lambda _i: self._refresh_switches())
        self._refresh_switches()

        from PySide6.QtCore import QSize
        from src.ui.modern_icons import make_studio_icon
        sync_btn = QPushButton("Auto Lip-Sync to Mouth Switch")
        sync_btn.setIcon(make_studio_icon("mic", size=14))
        sync_btn.setIconSize(QSize(14, 14))
        sync_btn.clicked.connect(self._run_sync)
        sl.addWidget(sync_btn)
        root.addWidget(sync_gb)
        root.addStretch()

    def _switches_under(self, items: list[Layer]) -> list[SwitchLayer]:
        out: list[SwitchLayer] = []
        for it in items:
            if isinstance(it, SwitchLayer):
                out.append(it)
            if getattr(it, "children", None):
                out.extend(self._switches_under(it.children))
        return out

    def _refresh_switches(self) -> None:
        cid = str(self.char_cb.currentData() or "")
        root_lyr = self._state.doc.find_layer(cid) if cid else None
        sw_list = self._switches_under(root_lyr.children if root_lyr is not None else self._state.doc.layers)
        self.switch_cb.clear()
        for sw in sw_list:
            self.switch_cb.addItem(sw.name, sw.id)

    def _pick_audio(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Set Source Audio", "", "Audio (*.wav *.mp3 *.m4a *.ogg)")
        if path and hasattr(self._layer, "audio_path"):
            self._layer.audio_path = path
            self._state.scene_dirty.emit()

    def _reveal_audio(self) -> None:
        ap = str(getattr(self._layer, "audio_path", "") or "")
        p = Path(ap) if ap else None
        if p is not None and p.exists() and os.name == "nt":
            subprocess.Popen(["explorer", "/select,", str(p)])

    def _run_sync(self) -> None:
        from src.engine.audio import extract_wav_peaks, generate_auto_lipsync
        sid = str(self.switch_cb.currentData() or "")
        sw = self._state.doc.find_layer(sid) if sid else None
        if not isinstance(sw, SwitchLayer):
            return
        ap = str(getattr(self._layer, "audio_path", "") or "")
        if not ap and self._state.doc.audio_tracks:
            ap = self._state.doc.audio_tracks[0].file_path
        if not ap:
            return
        peaks = extract_wav_peaks(ap, fps=max(1, self._state.doc.fps))
        if peaks:
            own_tx = self._state.begin_undo_transaction("Auto Lip-Sync")
            generate_auto_lipsync(peaks, sw, threshold=0.12, start_frame=int(getattr(self._layer, "start_frame", 0)), clear_existing=True)
            if own_tx:
                self._state.commit_undo_transaction()
            self._state.scene_dirty.emit()
            self._state.document_changed.emit()

    def apply_to_layer(self, layer: Layer) -> None:
        setattr(layer, "audio_level", float(self.level_sp.value()) / 100.0)
        setattr(layer, "spatial_positioning", self.spatial_chk.isChecked())
        setattr(layer, "spoken_text", self.spoken_edit.toPlainText())
