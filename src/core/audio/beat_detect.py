"""Pure Python + NumPy beat/onset detector for Timeline Beat Markers."""
from __future__ import annotations

import wave
from pathlib import Path

import numpy as np


def pcm_bytes_to_float32(raw: bytes, sampwidth: int) -> np.ndarray:
    """Decode unsigned 8-bit or signed 16/24/32-bit little-endian PCM bytes to float32 in [-1, 1]."""
    if not raw:
        return np.zeros(0, dtype=np.float32)
    if sampwidth == 1:
        return (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    if sampwidth == 2:
        n = (len(raw) // 2) * 2
        return np.frombuffer(raw[:n], dtype=np.int16).astype(np.float32) / 32768.0 if n else np.zeros(0, dtype=np.float32)
    if sampwidth == 3:
        n = (len(raw) // 3) * 3
        if n == 0:
            return np.zeros(0, dtype=np.float32)
        b = np.frombuffer(raw[:n], dtype=np.uint8).reshape(-1, 3)
        vals = b[:, 0].astype(np.int32) | (b[:, 1].astype(np.int32) << 8) | (b[:, 2].astype(np.int32) << 16)
        vals = np.where(vals & 0x800000, vals - 0x1000000, vals)
        return vals.astype(np.float32) / 8388608.0
    if sampwidth == 4:
        n = (len(raw) // 4) * 4
        return np.frombuffer(raw[:n], dtype=np.int32).astype(np.float32) / 2147483648.0 if n else np.zeros(0, dtype=np.float32)
    return np.zeros(0, dtype=np.float32)


def _peaks_from_envelope(env: np.ndarray, fps: int, start_frame: int, total_frames: int) -> list[int]:
    if env.size < 4:
        return []
    # Positive onset flux (sudden energy jumps = kicks/snares/beats)
    flux = np.maximum(0.0, np.diff(env, prepend=env[0]))
    win = max(5, min(int(fps * 1.5), flux.size))
    kernel = np.ones(win, dtype=np.float64) / float(win)
    local_mean = np.convolve(flux, kernel, mode="same")
    local_std = np.sqrt(np.maximum(1e-12, np.convolve((flux - local_mean) ** 2, kernel, mode="same")))
    thresh = local_mean + 0.55 * local_std
    floor_th = float(np.percentile(flux, 65))
    min_gap = max(4, int(round(fps * 0.28)))

    beats: list[int] = []
    last_i = -min_gap
    for i in range(1, flux.size - 1):
        v = float(flux[i])
        if v >= float(thresh[i]) and v > floor_th and v >= float(flux[i - 1]) and v >= float(flux[i + 1]):
            if i - last_i >= min_gap:
                f_idx = start_frame + i
                if 0 <= f_idx < total_frames:
                    beats.append(int(f_idx))
                    last_i = i
    return beats


def detect_beat_frames(
    file_path: str | Path | None,
    fps: int = 24,
    total_frames: int = 1440,
    start_frame: int = 0,
    waveform_peaks: list[float] | None = None,
) -> list[int]:
    """Return sorted timeline frame indices aligned to musical beats/onsets."""
    fps = max(1, int(fps))
    env: np.ndarray | None = None

    if file_path:
        p = Path(file_path)
        if p.exists() and p.suffix.lower() == ".wav":
            try:
                with wave.open(str(p), "rb") as wf:
                    sr = max(1, wf.getframerate())
                    ch = max(1, wf.getnchannels())
                    sw = wf.getsampwidth()
                    raw = wf.readframes(wf.getnframes())
                samples = pcm_bytes_to_float32(raw, sw).astype(np.float64)
                if samples.size > 0:
                    if ch > 1:
                        n_ch = (samples.size // ch) * ch
                        samples = samples[:n_ch].reshape(-1, ch).mean(axis=1) if n_ch else np.zeros(0, dtype=np.float64)
                    spf = max(1, int(round(sr / float(fps))))
                    n_frames = min(total_frames, samples.size // spf)
                    if n_frames >= 4:
                        clipped = samples[: n_frames * spf].reshape(n_frames, spf)
                        env = np.sqrt(np.mean(clipped * clipped, axis=1))
            except Exception:
                env = None

    if env is None and waveform_peaks:
        env = np.asarray(waveform_peaks, dtype=np.float64)

    if env is None or env.size < 4:
        return []
    return _peaks_from_envelope(env, fps, int(start_frame), int(total_frames))
