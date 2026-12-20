"""Lightweight EN→VI helper for TW Learning Center import (cached)."""

from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

CACHE_PATH = Path(__file__).resolve().parent.parent / "data" / "tw_lc_translate_cache.json"
_MAX_CHUNK = 4200
_USER_AGENT = "inspo-baseline-tw-import/1.0"


def _load_cache() -> dict[str, str]:
    if not CACHE_PATH.is_file():
        return {}
    try:
        data = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def _save_cache(cache: dict[str, str]) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=0)[:8_000_000], encoding="utf-8")


def _cache_key(text: str) -> str:
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()


def _gtx_translate(chunk: str, *, sleep_s: float) -> str:
    q = urllib.parse.quote(chunk)
    url = (
        "https://translate.googleapis.com/translate_a/single"
        f"?client=gtx&sl=en&tl=vi&dt=t&q={q}"
    )
    req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    with urllib.request.urlopen(req, timeout=45) as resp:
        raw = resp.read().decode("utf-8", "replace")
    data = json.loads(raw)
    parts = []
    for seg in data[0] if data else []:
        if seg and seg[0]:
            parts.append(seg[0])
    if sleep_s > 0:
        time.sleep(sleep_s)
    return "".join(parts).strip()


def translate_en_to_vi(
    text: str,
    *,
    cache: dict[str, str] | None = None,
    sleep_s: float = 0.35,
    enabled: bool = True,
) -> str:
    t = (text or "").strip()
    if not t or not enabled:
        return t
    key = _cache_key(t)
    if cache is not None and key in cache:
        return cache[key]
    out_parts: list[str] = []
    start = 0
    while start < len(t):
        end = min(len(t), start + _MAX_CHUNK)
        if end < len(t):
            split = t.rfind("\n\n", start, end)
            if split > start + 400:
                end = split
        piece = t[start:end].strip()
        if piece:
            try:
                out_parts.append(_gtx_translate(piece, sleep_s=sleep_s))
            except Exception:
                out_parts.append(piece)
        start = end
    out = "\n\n".join(out_parts).strip()
    if cache is not None and out:
        cache[key] = out
    return out or t


def translate_list(items: list[str], **kwargs) -> list[str]:
    return [translate_en_to_vi(x, **kwargs) for x in items]


_VI_HEADING_FIXES = (
    (re.compile(r"\bTennis Racquet\b", re.I), "vợt tennis"),
    (re.compile(r"\bRacquet\b", re.I), "vợt"),
    (re.compile(r"\bString Pattern\b", re.I), "mặt cước"),
    (re.compile(r"\bSwingweight\b", re.I), "swingweight"),
)


def polish_vi_heading(text: str) -> str:
    s = text
    for pat, repl in _VI_HEADING_FIXES:
        s = pat.sub(repl, s)
    return s