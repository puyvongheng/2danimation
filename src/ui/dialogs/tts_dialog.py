from __future__ import annotations

import uuid
from pathlib import Path

from PySide6.QtCore import QSize
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from src.core.model.layers import SwitchLayer
from src.core.model.types import AudioTrack
from src.engine.audio import extract_wav_peaks, generate_auto_lipsync
from src.engine.tts import TTS_VOICES, synthesize_tts_to_wav
from src.state.studio_state import StudioState
from src.ui.modern_icons import make_studio_icon


class TTSDialog(QDialog):
    """Dialog to generate Khmer or English TTS voiceover and attach it to the timeline."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self.setWindowTitle("Add TTS Voice (Khmer / English)")
        self.resize(440, 280)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self._voice_combo = QComboBox()
        for label, voice_id in TTS_VOICES.items():
            self._voice_combo.addItem(label, voice_id)
        form.addRow("Voice:", self._voice_combo)

        self._rate_combo = QComboBox()
        for rate in ["-20%", "-10%", "+0%", "+10%", "+20%"]:
            self._rate_combo.addItem(rate, rate)
        self._rate_combo.setCurrentText("+0%")
        form.addRow("Speed:", self._rate_combo)

        self._text_edit = QTextEdit()
        self._text_edit.setPlaceholderText("វាយអក្សរខ្មែរ ឬ English នៅទីនេះ... (ឧ. សួស្តីអ្នកទាំងអស់គ្នា!)")
        self._text_edit.setText("សួស្តីអ្នកទាំងអស់គ្នា! ថ្ងៃនេះសប្បាយណាស់!")
        form.addRow("Dialogue:", self._text_edit)

        self._lipsync_chk = QCheckBox("Auto Lip-Sync to selected SwitchLayer")
        self._lipsync_chk.setChecked(True)
        form.addRow(self._lipsync_chk)

        layout.addLayout(form)

        btns = QHBoxLayout()
        gen_btn = QPushButton("Generate & Add Voice")
        gen_btn.setIcon(make_studio_icon("mic", size=14))
        gen_btn.setIconSize(QSize(14, 14))
        gen_btn.clicked.connect(self._on_generate)
        close_btn = QPushButton("Cancel")
        close_btn.setIcon(make_studio_icon("close", size=14))
        close_btn.setIconSize(QSize(14, 14))
        close_btn.clicked.connect(self.reject)
        btns.addWidget(gen_btn)
        btns.addWidget(close_btn)
        layout.addLayout(btns)

    def _on_generate(self) -> None:
        text = self._text_edit.toPlainText().strip()
        if not text:
            QMessageBox.warning(self, "TTS", "Please enter dialogue text.")
            return

        voice = self._voice_combo.currentData()
        rate = self._rate_combo.currentData()
        out_dir = self._state.get_project_asset_dir("voice")
        out_wav = out_dir / f"tts_{uuid.uuid4().hex[:8]}.wav"

        try:
            synthesize_tts_to_wav(text, voice, out_wav, rate=rate)
            peaks = extract_wav_peaks(out_wav, self._state.doc.fps)
            sf = max(0, int(self._state.current_frame))
            track = AudioTrack(
                id=f"tts_{uuid.uuid4().hex[:6]}",
                name=text[:18],
                file_path=str(out_wav),
                start_frame=sf,
                waveform_peaks=peaks,
            )
            before_audio = self._state.snapshot_audio_tracks()
            self._state.doc.audio_tracks.append(track)
            self._state.push_audio_tracks_undo(before_audio, "Add TTS Voice")
            if sf + len(peaks) > self._state.doc.total_frames:
                self._state.doc.total_frames = sf + len(peaks) + 24

            if self._lipsync_chk.isChecked():
                layer = self._state.get_selected_layer()
                if isinstance(layer, SwitchLayer):
                    own_tx = self._state.begin_undo_transaction("TTS Auto Lip-Sync")
                    generate_auto_lipsync(peaks, layer, start_frame=sf)
                    if own_tx:
                        self._state.commit_undo_transaction()

            self._state.document_changed.emit()
            self._state.scene_dirty.emit()
            QMessageBox.information(self, "TTS Ready", f"Generated voiceover:\n{out_wav.name}")
            self.accept()
        except Exception as exc:
            QMessageBox.critical(self, "TTS Error", str(exc))
