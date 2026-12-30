from __future__ import annotations

import asyncio
import subprocess
import tempfile
import wave
from pathlib import Path

import edge_tts
import numpy as np
from gtts import gTTS

from src.core.audio.beat_detect import pcm_bytes_to_float32
from src.engine.audio import _ffmpeg_exe

TTS_VOICES: dict[str, str] = {
    "Khmer Male (Piseth)": "km-KH-PisethNeural",
    "Khmer Female (Sreymom)": "km-KH-SreymomNeural",
    "English Male (Guy)": "en-US-GuyNeural",
    "English Female (Jenny)": "en-US-JennyNeural",
}


async def _run_edge_tts(text: str, voice: str, rate: str, mp3_path: Path) -> None:
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await communicate.save(str(mp3_path))


def synthesize_tts_to_wav(
    text: str,
    voice: str,
    output_wav: str | Path,
    rate: str = "+0%",
) -> Path:
    """Synthesize speech using edge-tts (with gTTS fallback) and convert to 24kHz mono WAV."""
    out_path = Path(output_wav)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp_dir:
        mp3_path = Path(tmp_dir) / "tts.mp3"
        used_fallback = False
        try:
            asyncio.run(_run_edge_tts(text, voice, rate, mp3_path))
        except Exception:
            used_fallback = True
            lang = "km" if voice.startswith("km") else "en"
            gTTS(text=text, lang=lang).save(str(mp3_path))

        cmd = [_ffmpeg_exe(), "-y", "-i", str(mp3_path)]
        # Subtle pitch shift for Male vs Female when using gTTS fallback
        if used_fallback and ("Piseth" in voice or "Guy" in voice):
            cmd.extend(["-af", "asetrate=24000*0.88,aresample=24000,atempo=1.13"])
        elif used_fallback and ("Sreymom" in voice or "Jenny" in voice):
            cmd.extend(["-af", "asetrate=24000*1.08,aresample=24000,atempo=0.93"])

        cmd.extend(["-ac", "1", "-ar", "24000", "-sample_fmt", "s16", str(out_path)])
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg WAV conversion failed: {res.stderr}")

    return out_path


def get_wav_duration_seconds(wav_path: str | Path) -> float:
    with wave.open(str(wav_path), "rb") as wf:
        return wf.getnframes() / float(wf.getframerate() or 24000)


def merge_dialogue_wavs(
    clips: list[tuple[Path, float]],
    output_wav: str | Path,
    sample_rate: int = 24000,
) -> Path:
    """Mix multiple (wav_path, start_seconds) clips into a single mono 16-bit WAV file."""
    out_path = Path(output_wav)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    loaded: list[tuple[np.ndarray, int]] = []
    max_len = 1
    for clip_path, start_sec in clips:
        with wave.open(str(clip_path), "rb") as wf:
            ch = max(1, wf.getnchannels())
            sw = wf.getsampwidth()
            raw = wf.readframes(wf.getnframes())
        f32 = pcm_bytes_to_float32(raw, sw)
        if ch > 1 and f32.size > 0:
            n_ch = (f32.size // ch) * ch
            f32 = f32[:n_ch].reshape(-1, ch).mean(axis=1) if n_ch else np.zeros(0, dtype=np.float32)
        samples = f32 * 32767.0
        start_idx = max(0, int(start_sec * sample_rate))
        loaded.append((samples, start_idx))
        max_len = max(max_len, start_idx + len(samples))

    mix = np.zeros(max_len, dtype=np.float32)
    for samples, start_idx in loaded:
        end_idx = start_idx + len(samples)
        mix[start_idx:end_idx] += samples

    mix = np.clip(mix, -32767.0, 32767.0).astype(np.int16)
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(mix.tobytes())

    return out_path
