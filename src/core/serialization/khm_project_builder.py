from __future__ import annotations

import json
import wave
import zipfile
from pathlib import Path

import numpy as np

from src.core.model.document import Document
from src.core.presets.khm_ghost_project import (
    SCENE_SPECS,
    build_background,
    build_char_01_ajruk,
    build_char_02_athat,
    build_char_03_ghost,
    create_scene_document,
)
from src.core.serialization.project_io import save_project

_SRT_ENTRIES: list[tuple[str, str, str]] = [
    ("00:00:08,000", "00:00:13,000", "អាជ្រូក៖ ហែងដឹងអត់? ក្នុងភូមិយើងនេះ គ្មានអ្នកណាក្លាហានជាងអញទេ!"),
    ("00:00:13,500", "00:00:18,000", "អាធាត់៖ ចុះម្សិលមិញ អ្នកណារត់ចោលខោពេលឃើញកង្កែប?"),
    ("00:00:18,500", "00:00:24,000", "អាជ្រូក៖ អាហ្នឹងអញហាត់រត់កីឡា!"),
    ("00:00:24,500", "00:00:31,000", "អាធាត់៖ ហាត់រត់ទាំងស្រែកហៅម៉ែ?"),
    ("00:00:32,000", "00:00:45,000", "អាជ្រូក៖ យប់នេះទៅផ្ទះខ្មោចជាមួយអញ ហ៊ានអត់? អញទិញមាន់អាំងឱ្យមួយ!"),
    ("00:00:46,000", "00:00:59,000", "អាធាត់៖ តោះ! ខ្មោចដប់ក៏អញទៅ!"),
    ("00:01:12,000", "00:01:24,000", "អាជ្រូក៖ អញខ្លាចហែងភ័យ ក៏មកឱបលើកទឹកចិត្ត!"),
    ("00:01:26,000", "00:01:39,000", "អាធាត់៖ យប់នេះក្តៅសឹងងាប់! ចុះហេតុអីជើងហែងញ័រ?"),
    ("00:01:41,000", "00:01:59,000", "អាជ្រូក៖ ម៉ែអើយ! ខ្មោចចាប់ក្បាលអញ!"),
    ("00:02:15,000", "00:02:29,000", "អាជ្រូក៖ អ្នកក្លាហានពិតប្រាកដ ត្រូវចេះផ្តល់ឱកាសឱ្យមិត្ត!"),
    ("00:02:32,000", "00:02:44,000", "អាធាត់៖ អ៊ំម្ចាស់ផ្ទះ! មានបាយសល់អត់?"),
    ("00:03:02,000", "00:03:14,000", "ខ្មោច៖ អ្នកណាហ៊ានចូលផ្ទះយើង?"),
    ("00:03:16,000", "00:03:24,000", "អាជ្រូក៖ ខ្មោច!"),
    ("00:03:26,000", "00:03:44,000", "អាធាត់៖ បងស្រី! មិនក្តៅទេអី សក់វែងម្ល៉ឹង?"),
    ("00:03:46,000", "00:04:14,000", "អាធាត់៖ ខ្លាចដែរ តែបងមានបាយសែនអត់?"),
    ("00:04:16,000", "00:04:44,000", "អាធាត់៖ អរគុណបង! សុំបាយមួយចានផង!"),
    ("00:05:00,000", "00:05:14,000", "អាធាត់៖ ជួយអាំងមាន់ឱ្យខ្ញុំផង!"),
    ("00:05:16,000", "00:05:29,000", "ខ្មោច៖ អញចង់បន្លាចមនុស្ស មិនមែនបើកហាងបាយទេ!"),
    ("00:05:45,000", "00:06:14,000", "អាជ្រូក៖ ហ៊ូ... អញជាខ្មោចធំ!"),
    ("00:06:16,000", "00:06:29,000", "ខ្មោច៖ ខ្មោចក៏ចេះខ្លាចខ្មោចដែរ!"),
    ("00:06:46,000", "00:07:14,000", "ខ្មោច៖ អញបន្លាចមនុស្ស ព្រោះអញអផ្សុកពេក។"),
    ("00:07:16,000", "00:07:59,000", "អាធាត់៖ បើកហាងបាយទៅ! តោះធ្វើហាងបាយ!"),
    ("00:08:16,000", "00:09:14,000", "អាធាត់៖ មួយទៀតបាត់ខ្លួនដោយអាថ៌កំបាំង!"),
    ("00:09:25,000", "00:09:44,000", "អាធាត់៖ ពីររយហាសិបដុល្លារ?!"),
    ("00:09:45,000", "00:09:59,000", "អាជ្រូក៖ ខ្មោចបន្លាចហែងមិនកើត តែវិក្កយបត្របន្លាចហែងកើត!"),
]


def _write_tone_wav(path: Path, duration_s: float, freqs: list[float], amp: float = 0.25, sr: int = 24000) -> None:
    t = np.linspace(0, duration_s, int(sr * duration_s), endpoint=False)
    sig = np.zeros_like(t)
    for f in freqs:
        sig += np.sin(2.0 * np.pi * f * t)
    sig = (sig / max(1, len(freqs))) * amp
    env = np.minimum(1.0, np.minimum(t * 20.0, (duration_s - t) * 20.0))
    pcm = np.clip(sig * env * 32767.0, -32767.0, 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def build_full_khmer_ghost_project(root_dir: Path) -> Path:
    """Create the complete 12-folder 'ខ្មោចខ្លាចមនុស្ស' project tree + ZIP archive."""
    folders = [
        "០១_តួអង្គ/អាជ្រូក",
        "០១_តួអង្គ/អាធាត់",
        "០១_តួអង្គ/ខ្មោចនាងសក់វែង",
        "០២_ផ្ទៃខាងក្រោយ",
        "០៣_សម្ភារៈ",
        "០៤_ចលនា",
        "០៥_សំឡេងតួអង្គ",
        "០៦_សំឡេងបរិយាកាស",
        "០៧_សំឡេងបែបផែន",
        "០៨_តន្ត្រី",
        "០៩_ប្លង់កាមេរ៉ា",
        "១០_ឈុតឆាក",
        "១១_អក្សររត់",
        "១២_វីដេអូចុងក្រោយ",
    ]
    for f in folders:
        (root_dir / f).mkdir(parents=True, exist_ok=True)

    # 01 Characters
    for char_name, builder in [
        ("អាជ្រូក", build_char_01_ajruk),
        ("អាធាត់", build_char_02_athat),
        ("ខ្មោចនាងសក់វែង", build_char_03_ghost),
    ]:
        cdoc = Document(name=char_name, width=1920, height=1080, fps=24, total_frames=120)
        cdoc.layers.append(builder(960.0, 700.0))
        save_project(cdoc, root_dir / "០១_តួអង្គ" / char_name / f"{char_name}.anim")

    # 02 Backgrounds
    for bg_id in ("BG_01", "BG_02", "BG_03", "BG_04", "BG_05"):
        bdoc = Document(name=bg_id, width=1920, height=1080, fps=24, total_frames=120)
        bdoc.layers.append(build_background(bg_id))
        save_project(bdoc, root_dir / "០២_ផ្ទៃខាងក្រោយ" / f"{bg_id}.anim")

    # 03 Props & 04 Reusable Actions & 09 Camera
    (root_dir / "០៣_សម្ភារៈ" / "props.json").write_text(
        json.dumps(["wooden_chair", "banana", "flashlight", "roast_chicken", "plates", "bill_250", "white_sheet", "idea_bulb"], indent=2),
        encoding="utf-8",
    )
    (root_dir / "០៤_ចលនា" / "reusable_actions.json").write_text(
        json.dumps(["Idle", "Talking", "Walking", "Running", "Jumping", "Sitting", "Eating", "Laughing", "Crying", "Falling", "Sleeping", "Waving", "Thinking", "Scared", "GhostFloating", "AngryStomp"], indent=2),
        encoding="utf-8",
    )
    (root_dir / "០៩_ប្លង់កាមេរ៉ា" / "camera_shots.json").write_text(
        json.dumps(["Establishing", "Wide", "Medium", "CloseUp", "ExtremeCloseUp", "TwoShot", "LowAngle", "TiltUp", "Shake"], indent=2),
        encoding="utf-8",
    )

    # 06 Ambient, 07 SFX, 08 Music (procedural WAVs)
    _write_tone_wav(root_dir / "០៦_សំឡេងបរិយាកាស" / "ambient_evening_village.wav", 2.0, [220.0, 330.0], 0.08)
    _write_tone_wav(root_dir / "០៦_សំឡេងបរិយាកាស" / "ambient_night_forest.wav", 2.0, [146.8, 196.0], 0.08)
    _write_tone_wav(root_dir / "០៧_សំឡេងបែបផែន" / "sfx_thud_prous.wav", 0.35, [90.0, 65.0], 0.5)
    _write_tone_wav(root_dir / "០៧_សំឡេងបែបផែន" / "sfx_comedy_boing.wav", 0.45, [320.0, 480.0], 0.35)
    _write_tone_wav(root_dir / "០៨_តន្ត្រី" / "bgm_comedy_theme.wav", 3.0, [261.6, 329.6, 392.0], 0.12)

    # 10 Scenes (SCENE_01..SCENE_09)
    for idx, (sid, _title, _bg, _s, _e) in enumerate(SCENE_SPECS):
        sdoc = create_scene_document(idx)
        save_project(sdoc, root_dir / "១០_ឈុតឆាក" / f"{sid}.anim")

    # 11 Khmer SRT Subtitles
    srt_lines = []
    for i, (start_t, end_t, text) in enumerate(_SRT_ENTRIES, start=1):
        srt_lines.append(f"{i}\n{start_t} --> {end_t}\n{text}\n")
    (root_dir / "១១_អក្សររត់" / "ខ្មោចខ្លាចមនុស្ស.srt").write_text("\n".join(srt_lines), encoding="utf-8")

    # 12 Storyboard & ZIP Archive
    sb_lines = ["# Storyboard — ខ្មោចខ្លាចមនុស្ស (10 Minutes / 14,400 Frames @ 24fps)\n"]
    for sid, title, bg_id, sf, ef in SCENE_SPECS:
        sb_lines.append(f"- **{sid}**: {title} | Background: `{bg_id}` | Frames: `{sf}–{ef}`")
    (root_dir / "១២_វីដេអូចុងក្រោយ" / "Storyboard.md").write_text("\n".join(sb_lines), encoding="utf-8")

    zip_path = root_dir / "១២_វីដេអូចុងក្រោយ" / "ខ្មោចខ្លាចមនុស្ស_project.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in root_dir.rglob("*"):
            if file_path.is_file() and file_path != zip_path:
                zf.write(file_path, file_path.relative_to(root_dir))

    return root_dir
