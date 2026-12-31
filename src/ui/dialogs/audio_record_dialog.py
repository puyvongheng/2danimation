from __future__ import annotations

import uuid
import wave
from pathlib import Path

import numpy as np
from PySide6.QtCore import QIODevice, QTimer, Qt, QUrl
from PySide6.QtMultimedia import (
    QAudioFormat,
    QAudioOutput,
    QAudioSource,
    QMediaDevices,
    QMediaPlayer,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from src.core.model.types import AudioTrack
from src.engine.audio import extract_wav_peaks
from src.state.studio_state import StudioState


def _format_timecode(seconds: float, fps: int = 24) -> str:
    total_ms = max(0, int(round(seconds * 1000.0)))
    hrs = total_ms // 3_600_000
    mins = (total_ms % 3_600_000) // 60_000
    secs = (total_ms % 60_000) // 1000
    frames = int(((total_ms % 1000) / 1000.0) * max(1, fps))
    return f"{hrs:02d}:{mins:02d}:{secs:02d}:{frames:02d}"


def _apply_pitch_shift_pcm16(samples: np.ndarray, sample_rate: int, semitones: int) -> tuple[np.ndarray, int]:
    """Shift pitch by resampling PCM int16 mono audio (preserving file sample_rate)."""
    if semitones == 0 or len(samples) < 4:
        return samples, sample_rate
    factor = 2.0 ** (float(semitones) / 12.0)
    n_out = max(4, int(round(len(samples) / factor)))
    x_old = np.linspace(0.0, float(len(samples) - 1), num=len(samples))
    x_new = np.linspace(0.0, float(len(samples) - 1), num=n_out)
    shifted = np.interp(x_new, x_old, samples.astype(np.float32))
    return np.clip(np.round(shifted), -32768, 32767).astype(np.int16), sample_rate


class AudioRecordingDialog(QDialog):
    """Moho-style Audio Recording panel with live level meter, Pitch Shifting, and Add To Project."""

    def __init__(self, state: StudioState, parent: QWidget | None = None, on_sync_play=None) -> None:
        super().__init__(parent)
        self._state = state
        self._on_sync_play = on_sync_play
        self.setWindowTitle("Audio Recording")
        self.setMinimumWidth(260)

        self._sample_rate = 44100
        self._pcm_buffer = bytearray()
        self._audio_source: QAudioSource | None = None
        self._io_dev: QIODevice | None = None
        self._recording = False
        self._temp_wav: Path | None = None

        self._player = QMediaPlayer(self)
        self._audio_out = QAudioOutput(self)
        self._player.setAudioOutput(self._audio_out)
        self._player.positionChanged.connect(self._on_play_pos)
        self._player.playbackStateChanged.connect(self._on_play_state)

        self._rec_timer = QTimer(self)
        self._rec_timer.setInterval(60)
        self._rec_timer.timeout.connect(self._on_rec_tick)

        root = QVBoxLayout(self)
        root.setSpacing(10)

        # Audio Recording Group
        rec_grp = QGroupBox("Audio Recording")
        rec_lay = QVBoxLayout(rec_grp)
        rec_lay.setSpacing(8)

        rec_row = QHBoxLayout()
        rec_row.addStretch(1)
        from PySide6.QtCore import QSize
        from src.ui.modern_icons import make_studio_icon
        self._rec_btn = QPushButton()
        self._rec_btn.setIcon(make_studio_icon("record_dot", color="#EF4444", size=14))
        self._rec_btn.setIconSize(QSize(14, 14))
        self._rec_btn.setFixedSize(34, 26)
        self._rec_btn.setToolTip("Record / Stop Microphone")
        self._rec_btn.clicked.connect(self._toggle_record)
        self._rec_tc = QLabel("00:00:00:00")
        self._rec_tc.setStyleSheet("font-family: Consolas; font-size: 12px;")
        rec_row.addWidget(self._rec_btn)
        rec_row.addWidget(self._rec_tc)
        rec_row.addStretch(1)
        rec_lay.addLayout(rec_row)

        play_row = QHBoxLayout()
        play_row.addStretch(1)
        self._play_btn = QPushButton()
        self._play_btn.setIcon(make_studio_icon("play", size=13))
        self._play_btn.setIconSize(QSize(13, 13))
        self._play_btn.setFixedSize(34, 26)
        self._play_btn.setToolTip("Play / Stop Recorded Audio")
        self._play_btn.setEnabled(False)
        self._play_btn.clicked.connect(self._toggle_play)
        self._play_tc = QLabel("00:00:00:00")
        self._play_tc.setStyleSheet("font-family: Consolas; font-size: 12px;")
        play_row.addWidget(self._play_btn)
        play_row.addWidget(self._play_tc)
        play_row.addStretch(1)
        rec_lay.addLayout(play_row)

        self._sync_chk = QCheckBox("Sync with timeline playback")
        rec_lay.addWidget(self._sync_chk)

        self._level_bar = QProgressBar()
        self._level_bar.setRange(0, 100)
        self._level_bar.setValue(0)
        self._level_bar.setTextVisible(False)
        self._level_bar.setFixedHeight(16)
        from src.ui.theme import is_light_mode
        _light = is_light_mode()
        self._level_bar.setStyleSheet(
            f"QProgressBar {{ background: {'#E2E8F0' if _light else '#14171D'}; border: 1px solid {'#CBD5E1' if _light else '#2E3440'}; }}"
            "QProgressBar::chunk { background: #22C55E; }"
        )
        rec_lay.addWidget(self._level_bar)

        self._mic_combo = QComboBox()
        for dev in QMediaDevices.audioInputs():
            self._mic_combo.addItem(dev.description(), dev)
        if self._mic_combo.count() == 0:
            self._mic_combo.addItem("(No Microphone Found)", None)
        rec_lay.addWidget(self._mic_combo)
        root.addWidget(rec_grp)

        # Pitch Shifting Group
        pitch_grp = QGroupBox("Pitch Shifting")
        pitch_lay = QVBoxLayout(pitch_grp)
        pitch_lay.setSpacing(6)
        p_hdr = QHBoxLayout()
        p_hdr.addWidget(QLabel("Pitch shifting:"))
        self._pitch_val_lbl = QLabel("0 st")
        p_hdr.addStretch(1)
        p_hdr.addWidget(self._pitch_val_lbl)
        pitch_lay.addLayout(p_hdr)

        self._pitch_slider = QSlider(Qt.Orientation.Horizontal)
        self._pitch_slider.setRange(-12, 12)
        self._pitch_slider.setValue(0)
        self._pitch_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self._pitch_slider.setTickInterval(2)
        self._pitch_slider.valueChanged.connect(self._on_pitch_changed)
        pitch_lay.addWidget(self._pitch_slider)

        reset_row = QHBoxLayout()
        reset_row.addStretch(1)
        reset_btn = QPushButton("Reset")
        reset_btn.clicked.connect(lambda: self._pitch_slider.setValue(0))
        reset_row.addWidget(reset_btn)
        reset_row.addStretch(1)
        pitch_lay.addLayout(reset_row)
        root.addWidget(pitch_grp)

        add_row = QHBoxLayout()
        add_row.addStretch(1)
        self._add_btn = QPushButton("Add To Project...")
        self._add_btn.setEnabled(False)
        self._add_btn.clicked.connect(self._add_to_project)
        add_row.addWidget(self._add_btn)
        add_row.addStretch(1)
        root.addLayout(add_row)

    def _on_pitch_changed(self, val: int) -> None:
        self._pitch_val_lbl.setText(f"{val:+d} st" if val != 0 else "0 st")
        if self._temp_wav is not None and not self._recording:
            self._write_temp_wav()

    def _toggle_record(self) -> None:
        if self._recording:
            self._stop_recording()
        else:
            self._start_recording()

    def _start_recording(self) -> None:
        dev = self._mic_combo.currentData()
        if dev is None:
            QMessageBox.warning(self, "Audio Recording", "No microphone input device detected.")
            return
        fmt = QAudioFormat()
        fmt.setSampleRate(self._sample_rate)
        fmt.setChannelCount(1)
        fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        if not dev.isFormatSupported(fmt):
            fmt = dev.preferredFormat()
            self._sample_rate = max(8000, int(fmt.sampleRate()))

        self._pcm_buffer.clear()
        self._audio_source = QAudioSource(dev, fmt, self)
        self._io_dev = self._audio_source.start()
        if self._io_dev is None:
            QMessageBox.warning(self, "Audio Recording", "Could not start microphone stream.")
            return
        from src.ui.modern_icons import make_studio_icon
        self._recording = True
        self._rec_btn.setIcon(make_studio_icon("stop_square", color="#EF4444", size=14))
        self._play_btn.setEnabled(False)
        self._add_btn.setEnabled(False)
        self._rec_timer.start()
        if self._sync_chk.isChecked() and self._on_sync_play is not None:
            self._on_sync_play(True)

    def _stop_recording(self) -> None:
        self._rec_timer.stop()
        if self._io_dev is not None:
            data = self._io_dev.readAll()
            if data:
                self._pcm_buffer.extend(bytes(data))
        if self._audio_source is not None:
            self._audio_source.stop()
            self._audio_source.deleteLater()
            self._audio_source = None
        self._io_dev = None
        from src.ui.modern_icons import make_studio_icon
        self._recording = False
        self._rec_btn.setIcon(make_studio_icon("record_dot", color="#EF4444", size=14))
        self._level_bar.setValue(0)
        if self._sync_chk.isChecked() and self._on_sync_play is not None:
            self._on_sync_play(False)
        if len(self._pcm_buffer) >= 4:
            self._write_temp_wav()
            self._play_btn.setEnabled(True)
            self._add_btn.setEnabled(True)

    def _on_rec_tick(self) -> None:
        if self._io_dev is None:
            return
        chunk = bytes(self._io_dev.readAll())
        if chunk:
            self._pcm_buffer.extend(chunk)
            usable = len(chunk) - (len(chunk) % 2)
            if usable >= 2:
                arr = np.frombuffer(chunk[:usable], dtype=np.int16).astype(np.float32)
                rms = float(np.sqrt(np.mean(arr * arr))) / 32768.0
                self._level_bar.setValue(min(100, int(rms * 280.0)))
        secs = (len(self._pcm_buffer) / 2.0) / max(1, self._sample_rate)
        self._rec_tc.setText(_format_timecode(secs, self._state.doc.fps))

    def _write_temp_wav(self) -> Path:
        out_dir = self._state.get_project_asset_dir("voice")
        out_dir.mkdir(parents=True, exist_ok=True)
        if self._temp_wav is None:
            self._temp_wav = out_dir / f"rec_preview_{uuid.uuid4().hex[:8]}.wav"
        usable = len(self._pcm_buffer) - (len(self._pcm_buffer) % 2)
        arr = np.frombuffer(bytes(self._pcm_buffer[:usable]), dtype=np.int16)
        shifted, sr = _apply_pitch_shift_pcm16(arr, self._sample_rate, self._pitch_slider.value())
        with wave.open(str(self._temp_wav), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(shifted.tobytes())
        return self._temp_wav

    def _toggle_play(self) -> None:
        if self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self._player.stop()
            if self._sync_chk.isChecked() and self._on_sync_play is not None:
                self._on_sync_play(False)
            return
        if self._temp_wav is None or not self._temp_wav.exists():
            return
        self._player.setSource(QUrl.fromLocalFile(str(self._temp_wav)))
        self._player.play()
        if self._sync_chk.isChecked() and self._on_sync_play is not None:
            self._on_sync_play(True)

    def _on_play_pos(self, pos_ms: int) -> None:
        self._play_tc.setText(_format_timecode(pos_ms / 1000.0, self._state.doc.fps))

    def _on_play_state(self, st: QMediaPlayer.PlaybackState) -> None:
        from src.ui.modern_icons import make_studio_icon
        is_play = st == QMediaPlayer.PlaybackState.PlayingState
        self._play_btn.setIcon(make_studio_icon("stop_square" if is_play else "play", size=12))

    def _add_to_project(self) -> None:
        if len(self._pcm_buffer) < 4:
            return
        name, ok = QInputDialog.getText(self, "Add Recording To Project", "Audio Clip Name:", text="Voice_Record")
        if not ok or not name.strip():
            return
        safe = "".join(c if (c.isalnum() or c in "-_") else "_" for c in name.strip())
        out_dir = self._state.get_project_asset_dir("voice")
        out_dir.mkdir(parents=True, exist_ok=True)
        dest = out_dir / f"{safe}_{uuid.uuid4().hex[:6]}.wav"
        usable = len(self._pcm_buffer) - (len(self._pcm_buffer) % 2)
        arr = np.frombuffer(bytes(self._pcm_buffer[:usable]), dtype=np.int16)
        shifted, sr = _apply_pitch_shift_pcm16(arr, self._sample_rate, self._pitch_slider.value())
        with wave.open(str(dest), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(shifted.tobytes())

        peaks = extract_wav_peaks(dest, self._state.doc.fps)
        before_audio = self._state.snapshot_audio_tracks()
        self._state.doc.audio_tracks.append(
            AudioTrack(
                id=f"rec_{uuid.uuid4().hex[:6]}",
                name=dest.name,
                file_path=str(dest),
                start_frame=int(self._state.current_frame),
                waveform_peaks=peaks,
            )
        )
        self._state.push_audio_tracks_undo(before_audio, "Add Recorded Voice")
        self._state.document_changed.emit()
        self._state.scene_dirty.emit()
        self.accept()

    def closeEvent(self, event) -> None:
        if self._recording:
            self._stop_recording()
        self._player.stop()
        super().closeEvent(event)
