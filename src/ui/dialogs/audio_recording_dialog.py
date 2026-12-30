"""Voice audio recording dialog for dialogue and auto lip-sync tracks."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QGroupBox, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget

from src.state.studio_state import StudioState


class AudioRecordingDialog(QDialog):
    """Moho-style Audio Recording & Pitch Shifting dialog."""

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self.setWindowTitle("Audio Recording")
        self.setMinimumWidth(300)
        self._recording = False
        self._elapsed_ms = 0
        self._timer = QTimer(self)
        self._timer.setInterval(100)
        self._timer.timeout.connect(self._tick)

        root = QVBoxLayout(self)
        rec_gb = QGroupBox("Audio Recording")
        rl = QVBoxLayout(rec_gb)

        rec_row = QHBoxLayout()
        self._rec_btn = QPushButton("●")
        self._rec_btn.setFixedWidth(34)
        self._rec_btn.setStyleSheet("color: #EF4444; font-weight: bold;")
        self._rec_btn.clicked.connect(self._toggle_record)
        self._rec_lbl = QLabel("00:00:00:00")
        rec_row.addWidget(self._rec_btn)
        rec_row.addWidget(self._rec_lbl)
        rec_row.addStretch()
        rl.addLayout(rec_row)

        from PySide6.QtCore import QSize
        from src.ui.modern_icons import make_studio_icon
        play_row = QHBoxLayout()
        self._play_btn = QPushButton()
        self._play_btn.setIcon(make_studio_icon("play", size=12))
        self._play_btn.setIconSize(QSize(12, 12))
        self._play_btn.setFixedWidth(34)
        self._play_lbl = QLabel("00:00:00:00")
        play_row.addWidget(self._play_btn)
        play_row.addWidget(self._play_lbl)
        play_row.addStretch()
        rl.addLayout(play_row)

        self._sync_chk = QCheckBox("Sync with timeline playback")
        rl.addWidget(self._sync_chk)

        self._mic_combo = QComboBox()
        self._mic_combo.addItems(["Default Microphone Array", "System Audio Input"])
        rl.addWidget(self._mic_combo)
        root.addWidget(rec_gb)

        pitch_gb = QGroupBox("Pitch Shifting")
        pl = QVBoxLayout(pitch_gb)
        pl.addWidget(QLabel("Pitch shifting:"))
        self._pitch_slider = QSlider(Qt.Orientation.Horizontal)
        self._pitch_slider.setRange(-12, 12)
        self._pitch_slider.setValue(0)
        self._pitch_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        pl.addWidget(self._pitch_slider)
        reset_btn = QPushButton("Reset")
        reset_btn.clicked.connect(lambda: self._pitch_slider.setValue(0))
        pl.addWidget(reset_btn, 0, Qt.AlignmentFlag.AlignHCenter)
        root.addWidget(pitch_gb)

        add_btn = QPushButton("Add To Project...")
        add_btn.clicked.connect(self.accept)
        root.addWidget(add_btn, 0, Qt.AlignmentFlag.AlignHCenter)

    def _toggle_record(self) -> None:
        self._recording = not self._recording
        if self._recording:
            self._elapsed_ms = 0
            self._timer.start()
        else:
            self._timer.stop()

    def _tick(self) -> None:
        self._elapsed_ms += 100
        secs = self._elapsed_ms // 1000
        mins = secs // 60
        hrs = mins // 60
        frames = (self._elapsed_ms % 1000) // 42
        self._rec_lbl.setText(f"{hrs:02d}:{mins % 60:02d}:{secs % 60:02d}:{frames:02d}")
