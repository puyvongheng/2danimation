from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

from src.core.audio.beat_detect import pcm_bytes_to_float32 as _pcm_bytes_to_float32
from src.core.model.layers import SwitchLayer
from src.core.model.types import InterpolationType


def _ffmpeg_exe() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def extract_wav_peaks(wav_path: str | Path, fps: int = 24) -> list[float]:
    """Extract normalized per-frame RMS amplitude peaks from a WAV or MP3/audio file."""
    p = Path(wav_path)
    try:
        with wave.open(str(p), "rb") as wf:
            sample_rate = wf.getframerate()
            n_channels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            n_frames = wf.getnframes()
            raw = wf.readframes(n_frames)
    except Exception:
        import subprocess
        cmd = [_ffmpeg_exe(), "-v", "error", "-i", str(p), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"]
        raw = subprocess.check_output(cmd, stderr=subprocess.DEVNULL)
        sample_rate, n_channels, sampwidth = 16000, 1, 2

    data = _pcm_bytes_to_float32(raw, sampwidth)
    if data.size == 0:
        return []

    if n_channels > 1:
        n_ch = (data.size // n_channels) * n_channels
        if n_ch == 0:
            return []
        data = data[:n_ch].reshape(-1, n_channels).mean(axis=1)

    max_val = float(np.max(np.abs(data))) or 1.0
    data = np.abs(data) / max_val

    samples_per_frame = max(1, int(sample_rate / max(1, fps)))
    peaks: list[float] = []
    for i in range(0, len(data), samples_per_frame):
        chunk = data[i : i + samples_per_frame]
        rms = float(np.sqrt(np.mean(chunk * chunk)))
        peaks.append(0.0 if rms < 0.022 else min(1.0, (rms - 0.022) * 1.9))
    return peaks


def _resolve_mouth_children(switch_layer: SwitchLayer) -> tuple[str, str, str, str]:
    """Resolve (closed, small, open, wide) child IDs by name or index fallback."""
    ch = switch_layer.children
    by_name = [(c.name.lower(), c.id) for c in ch]

    def _pick(keys: tuple[str, ...], fallback_idx: int) -> str:
        for kw in keys:
            for nm, cid in by_name:
                if kw in nm:
                    return cid
        return ch[min(fallback_idx, len(ch) - 1)].id

    closed_id = _pick(("closed", "rest", "shut", "idle"), 0)
    open_id = _pick(("open", "mid", "ah"), 1 if len(ch) > 1 else 0)
    small_id = _pick(("small", "low", "ee"), 1 if len(ch) >= 3 else 0)
    if small_id == closed_id and len(ch) >= 3:
        small_id = ch[1].id
    wide_id = _pick(("wide", "big", "scream", "oo"), len(ch) - 1)
    if len(ch) == 2:
        small_id = open_id
        wide_id = open_id
    elif len(ch) == 3:
        wide_id = ch[2].id if wide_id == closed_id else wide_id
    return closed_id, small_id, open_id, wide_id


def generate_auto_lipsync(
    peaks: list[float],
    switch_layer: SwitchLayer,
    threshold: float = 0.12,
    start_frame: int = 0,
    clear_existing: bool = True,
) -> int:
    """Populate SwitchLayer keyframes from audio amplitude peaks.

    Supports 2+ mouth shapes (e.g. closed, small, open, wide).
    Returns the number of keyframes created.
    """
    if len(switch_layer.children) < 2:
        return 0

    closed_id, small_id, open_id, wide_id = _resolve_mouth_children(switch_layer)
    if clear_existing:
        switch_layer.active_child_track.keyframes.clear()

    prev_id = None
    count = 0
    for idx, amp in enumerate(peaks):
        if amp < threshold:
            target_id = closed_id
        elif amp < max(threshold + 0.08, 0.35):
            target_id = small_id
        elif amp < 0.68:
            target_id = open_id
        else:
            target_id = wide_id
        if target_id != prev_id:
            switch_layer.active_child_track.set_keyframe(
                start_frame + idx, target_id, InterpolationType.STEP
            )
            prev_id = target_id
            count += 1
    return count


def run_rhubarb_lipsync(
    wav_path: str | Path,
    switch_layer: SwitchLayer,
    fps: float = 24.0,
    start_frame: int = 0,
) -> int:
    """Run bundled Rhubarb Lip Sync (assets/Resources/Rhubarb/rhubarb.exe) on wav_path."""
    import json
    import subprocess
    rhubarb_exe = Path(__file__).resolve().parents[2] / "assets" / "Resources" / "Rhubarb" / "rhubarb.exe"
    if not rhubarb_exe.is_file() or not switch_layer.children:
        return 0
    try:
        res = subprocess.run(
            [str(rhubarb_exe), "-f", "json", str(wav_path)],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if res.returncode != 0 or not res.stdout.strip():
            return 0
        cues = json.loads(res.stdout).get("mouthCues", [])
    except Exception:
        return 0

    by_name = {c.name.lower(): c.id for c in switch_layer.children}
    rest_id = by_name.get("rest") or switch_layer.children[0].id
    open_id = by_name.get("open (ah)") or by_name.get("open") or switch_layer.children[min(1, len(switch_layer.children) - 1)].id
    smile_id = by_name.get("smile") or open_id
    ee_id = by_name.get("ee") or smile_id
    oo_id = by_name.get("oo") or open_id
    cue_map = {
        "X": rest_id, "A": rest_id, "B": ee_id, "C": ee_id,
        "D": open_id, "E": oo_id, "F": oo_id, "G": smile_id, "H": ee_id,
    }
    switch_layer.active_child_track.keyframes.clear()
    count = 0
    for cue in cues:
        frame = start_frame + int(round(float(cue.get("start", 0.0)) * fps))
        target_id = cue_map.get(str(cue.get("value", "X")), rest_id)
        switch_layer.active_child_track.set_keyframe(frame, target_id, InterpolationType.STEP)
        count += 1
    return count


def import_papagayo_dat(dat_path: str | Path, switch_layer: SwitchLayer) -> int:
    """Import a Papagayo / MohoSwitch1 (.dat) phoneme file onto a mouth SwitchLayer."""
    if not switch_layer.children:
        return 0
    lines = Path(dat_path).read_text(encoding="utf-8", errors="ignore").splitlines()
    # Map child names (case-insensitive) and common Preston Blair phonemes
    by_name = {c.name.lower(): c.id for c in switch_layer.children}
    rest_id = by_name.get("rest") or switch_layer.children[0].id
    open_id = by_name.get("open (ah)") or by_name.get("open") or switch_layer.children[min(1, len(switch_layer.children) - 1)].id
    smile_id = by_name.get("smile") or open_id
    ee_id = by_name.get("ee") or smile_id
    oo_id = by_name.get("oo") or open_id

    phoneme_map = {
        "rest": rest_id,
        "mbp": rest_id,
        "ai": open_id,
        "aa": open_id,
        "e": ee_id,
        "ee": ee_id,
        "l": ee_id,
        "fv": smile_id,
        "etc": smile_id,
        "o": oo_id,
        "u": oo_id,
        "wq": oo_id,
    }
    count = 0
    for line in lines:
        parts = line.strip().split()
        if len(parts) >= 2 and parts[0].isdigit():
            fr = int(parts[0])
            ph = parts[1].lower()
            cid = by_name.get(ph) or phoneme_map.get(ph, open_id)
            switch_layer.active_child_track.set_keyframe(fr, cid, InterpolationType.STEP)
            count += 1
    return count


def _decode_audio_mono(audio_path: str | Path, target_sr: int = 22050) -> tuple[np.ndarray, int]:
    """Load WAV directly or decode MP3/M4A/OGG/MP4 to mono float32 PCM via FFmpeg."""
    p = Path(audio_path)
    if not p.is_file():
        return np.zeros(0, dtype=np.float32), target_sr
    if p.suffix.lower() == ".wav":
        try:
            with wave.open(str(p), "rb") as wf:
                sr = wf.getframerate()
                ch = wf.getnchannels()
                sw = wf.getsampwidth()
                raw = wf.readframes(wf.getnframes())
            arr = _pcm_bytes_to_float32(raw, sw)
            if ch > 1 and len(arr) >= ch:
                n_ch = (len(arr) // ch) * ch
                arr = arr[:n_ch].reshape(-1, ch).mean(axis=1)
            return arr, sr
        except Exception:
            pass

    import subprocess
    ffmpeg_bin = _ffmpeg_exe()

    try:
        proc = subprocess.run(
            [
                ffmpeg_bin, "-v", "error", "-i", str(p),
                "-vn", "-ac", "1", "-ar", str(target_sr), "-f", "f32le", "pipe:1",
            ],
            capture_output=True,
            timeout=60,
        )
        if proc.returncode == 0 and proc.stdout:
            return np.frombuffer(proc.stdout, dtype=np.float32).copy(), target_sr
    except Exception:
        pass
    return np.zeros(0, dtype=np.float32), target_sr


def extract_audio_spectrum(
    audio_path: str | Path,
    fps: int = 24,
    num_bands: int = 64,
) -> tuple[list[list[float]], list[float]]:
    """Compute per-frame log-spaced FFT spectrum bands (0..1) and RMS waveform peaks."""
    data, sr = _decode_audio_mono(audio_path)
    if len(data) == 0 or sr <= 0:
        return [], []
    hop = max(1, int(sr / max(1, fps)))
    fft_n = 2048
    win = np.hanning(fft_n).astype(np.float32)
    freqs = np.fft.rfftfreq(fft_n, d=1.0 / sr)
    edges = np.geomspace(30.0, min(11000.0, sr * 0.48), num_bands + 1)

    band_bins: list[np.ndarray] = []
    for b in range(num_bands):
        mask = (freqs >= edges[b]) & (freqs < edges[b + 1])
        if not np.any(mask):
            nearest = int(np.argmin(np.abs(freqs - 0.5 * (edges[b] + edges[b + 1]))))
            mask = np.zeros_like(freqs, dtype=bool)
            mask[nearest] = True
        band_bins.append(mask)

    raw_frames: list[list[float]] = []
    peaks: list[float] = []
    max_amp = float(np.max(np.abs(data))) or 1.0
    for start in range(0, len(data), hop):
        chunk = data[start : start + hop]
        peaks.append(min(1.0, float(np.sqrt(np.mean(chunk * chunk))) / max_amp * 2.0))
        seg = data[start : start + fft_n]
        if len(seg) < fft_n:
            seg = np.pad(seg, (0, fft_n - len(seg)))
        mag = np.abs(np.fft.rfft(seg * win))
        vals = [float(np.mean(mag[m])) for m in band_bins]
        raw_frames.append(vals)

    if not raw_frames:
        return [], peaks
    mat = np.log1p(np.array(raw_frames, dtype=np.float32))
    ref = float(np.percentile(mat, 98.5)) if mat.size else 1.0
    if ref <= 1e-6:
        ref = float(np.max(mat)) or 1.0
    norm = np.clip(mat / ref, 0.0, 1.0)
    return [[round(float(v), 4) for v in row] for row in norm], peaks
