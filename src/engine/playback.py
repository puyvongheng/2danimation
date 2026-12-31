from __future__ import annotations

import time

from PySide6.QtCore import QObject, QTimer, Signal


class PlaybackController(QObject):
    """Drives real-time timeline playback at the document's target FPS using wall-clock sync."""

    frame_changed = Signal(int)
    playback_state_changed = Signal(bool)

    def __init__(self, fps: int = 24, total_frames: int = 120, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._fps = max(1, fps)
        self._total_frames = max(1, total_frames)
        self._current_frame = 0
        self._playing = False
        self._loop = True
        self._speed = 1.0
        self._play_start_wall = 0.0
        self._play_start_frame = 0

        self._timer = QTimer(self)
        self._timer.setInterval(12)
        self._timer.timeout.connect(self._on_tick)

    @property
    def is_playing(self) -> bool:
        return self._playing

    @property
    def current_frame(self) -> int:
        return self._current_frame

    @property
    def speed(self) -> float:
        return self._speed

    def set_speed(self, speed: float) -> None:
        new_spd = max(0.1, min(4.0, float(speed)))
        self._speed = new_spd
        if self._playing:
            self._play_start_wall = time.perf_counter()
            self._play_start_frame = self._current_frame

    def stop(self) -> None:
        self.pause()
        self.set_frame(0)

    def configure(self, fps: int, total_frames: int) -> None:
        self._fps = max(1, fps)
        self._total_frames = max(1, total_frames)
        if self._current_frame >= self._total_frames:
            self._current_frame = self._total_frames - 1
            self.frame_changed.emit(self._current_frame)
        if self._playing:
            self._play_start_wall = time.perf_counter()
            self._play_start_frame = self._current_frame

    def set_loop(self, enabled: bool) -> None:
        self._loop = bool(enabled)

    def set_frame(self, frame: int) -> None:
        clamped = max(0, min(self._total_frames - 1, frame))
        if clamped != self._current_frame:
            self._current_frame = clamped
            if self._playing:
                self._play_start_wall = time.perf_counter()
                self._play_start_frame = clamped
            self.frame_changed.emit(self._current_frame)

    def play(self) -> None:
        if self._playing:
            return
        self._playing = True
        self._play_start_wall = time.perf_counter()
        self._play_start_frame = self._current_frame
        self._timer.start(12)
        self.playback_state_changed.emit(True)

    def pause(self) -> None:
        if not self._playing:
            return
        self._playing = False
        self._timer.stop()
        self.playback_state_changed.emit(False)

    def toggle(self) -> None:
        if self._playing:
            self.pause()
        else:
            self.play()

    def _on_tick(self) -> None:
        if self._total_frames <= 1:
            if not self._loop:
                self.pause()
            return
        elapsed = max(0.0, time.perf_counter() - self._play_start_wall)
        next_frame = self._play_start_frame + int(elapsed * self._fps * self._speed)
        if next_frame == self._current_frame:
            return
        if next_frame >= self._total_frames:
            if self._loop:
                next_frame = 0
                self._play_start_wall = time.perf_counter()
                self._play_start_frame = 0
            else:
                self._current_frame = self._total_frames - 1
                self.frame_changed.emit(self._current_frame)
                self.pause()
                return
        self._current_frame = next_frame
        self.frame_changed.emit(self._current_frame)
