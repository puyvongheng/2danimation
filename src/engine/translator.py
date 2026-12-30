"""Direct Movie/Subtitle Translation Engine (ported from tool tleslet souns movie).

Supports Google Translate multi-client endpoints with MyMemory fallback.
Zero PySide6 imports so it works headlessly and in background threads.
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request

TRANSLATE_LANGUAGES: dict[str, str] = {
    "Auto Detect": "auto",
    "Khmer (ខ្មែរ)": "km",
    "English": "en",
    "Chinese (中文)": "zh-CN",
    "Thai (ไทย)": "th",
    "Vietnamese": "vi",
    "Japanese": "ja",
    "Korean": "ko",
    "French": "fr",
}


def translate_text(text: str, source_lang: str = "auto", target_lang: str = "km") -> str:
    """Translate *text* from *source_lang* to *target_lang* via Google GTX / MyMemory."""
    clean = (text or "").strip()
    if not clean or source_lang == target_lang:
        return text

    ua = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    )

    # 1. Primary: clients5.google.com dict-chrome-ex
    try:
        qs = urllib.parse.urlencode(
            {"client": "dict-chrome-ex", "sl": source_lang, "tl": target_lang, "q": clean}
        )
        req = urllib.request.Request(
            f"https://clients5.google.com/translate_a/t?{qs}",
            headers={"User-Agent": ua},
        )
        with urllib.request.urlopen(req, timeout=7) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        if isinstance(data, list) and data:
            first = data[0]
            out = first[0] if (isinstance(first, list) and first) else first
            if isinstance(out, str) and out.strip():
                return out.strip()
    except Exception:
        pass

    # 2. Secondary: translate.googleapis.com
    for client in ("dict-chrome-ex", "gtx"):
        try:
            qs = urllib.parse.urlencode(
                {"client": client, "sl": source_lang, "tl": target_lang, "dt": "t", "q": clean}
            )
            req = urllib.request.Request(
                f"https://translate.googleapis.com/translate_a/single?{qs}",
                headers={"User-Agent": ua},
            )
            with urllib.request.urlopen(req, timeout=6) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            if isinstance(data, list) and data and isinstance(data[0], list):
                parts = [
                    seg[0]
                    for seg in data[0]
                    if isinstance(seg, list) and seg and isinstance(seg[0], str) and seg[0]
                ]
                out = "".join(parts).strip()
                if out:
                    return out
        except Exception:
            continue

    # 3. Tertiary: MyMemory free API
    try:
        src_norm = "en" if source_lang == "auto" else source_lang
        qs = urllib.parse.urlencode({"q": clean, "langpair": f"{src_norm}|{target_lang}"})
        req = urllib.request.Request(
            f"https://api.mymemory.translated.net/get?{qs}",
            headers={"User-Agent": ua},
        )
        with urllib.request.urlopen(req, timeout=7) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        if isinstance(data, dict):
            try:
                status = int(data.get("responseStatus", 200))
            except (TypeError, ValueError):
                status = 0
            resp_data = data.get("responseData")
            out = str(resp_data.get("translatedText", "")).strip() if isinstance(resp_data, dict) else ""
            out_up = out.upper()
            is_warning = (
                "MYMEMORY WARNING" in out_up
                or "INVALID LANGUAGE PAIR" in out_up
                or "QUERY LENGTH LIMIT EXCEEDED" in out_up
            )
            if status == 200 and out and not is_warning:
                return out
    except Exception:
        pass

    return text
