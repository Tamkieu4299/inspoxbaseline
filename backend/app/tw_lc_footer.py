"""Strip Tennis Warehouse site chrome and trailing references from LC imports."""

from __future__ import annotations

import re
from typing import Any

_REF_MARKERS = (
    "reference: tennis warehouse",
    "tham khảo:",
    "baseline club adapted",
    "câu lạc bộ baseline đã điều chỉnh",
    "bản gốc:",
    "liên hệ baseline club",
    "contact baseline club",
    "hotline: 0834",
    "địa chỉ: 21 võ trường toản",
)

_JUNK_PATTERNS = (
    r"18008836647",
    r"883\.6647",
    r"info@tennis-warehouse\.com",
    r"tennis-warehouse\.com/(?!learning_center)",
    r"live\s+chat",
    r"trò chuyện trực tuyến",
    r"email us\b",
    r"gửi email cho chúng tôi",
    r"^1\.800\.",
    r"who\.int/",
    r"kho quần vợt",
    r"tennis\s+warehouse.*mọi quyền",
    r"mọi quyền được bảo lưu",
    r"all rights reserved",
    r"clinuvel",
    r"\brei\b.*pharma",
)


def is_tw_site_junk(text: str) -> bool:
    s = (text or "").strip()
    if not s:
        return True
    low = s.lower()
    for pat in _JUNK_PATTERNS:
        if re.search(pat, low, re.I):
            return True
    if low in ("email us", "live chat online", "online"):
        return True
    if "tennis warehouse" in low and len(s) < 80 and "learning center" not in low:
        if any(x in low for x in ("email", "chat", "call", "phone", "1.800")):
            return True
    if re.search(r"©\s*\d{4}", s) and ("warehouse" in low or "quần vợt" in low):
        return True
    if "learning_center/" in low and any(m in low for m in ("tham khảo", "bản gốc", "reference:")):
        return True
    return False


def _is_reference_paragraph(paragraph: str) -> bool:
    p = (paragraph or "").strip()
    if not p:
        return True
    if is_tw_site_junk(p):
        return True
    low = p.lower()
    if len(p) < 500 and "www.tennis-warehouse.com/learning_center" in low:
        return True
    if low.startswith("liên hệ baseline") or low.startswith("contact baseline"):
        return True
    if low.startswith("hotline:") and "0834" in low:
        return True
    if low.startswith("địa chỉ:") and "võ trường" in low:
        return True
    if low.startswith("tham khảo") or "tham khảo:" in low:
        return True
    if low.startswith("giờ mở cửa:") or low.startswith("thời gian mở cửa"):
        return True
    return False


def _clean_text_field(raw: str) -> str:
    paras = re.split(r"\n\s*\n", (raw or "").strip())
    kept_paras: list[str] = []
    for para in paras:
        lines = [ln.strip() for ln in para.splitlines() if ln.strip()]
        lines = [ln for ln in lines if not _is_reference_paragraph(ln)]
        if not lines:
            continue
        chunk = "\n".join(lines)
        if _is_reference_paragraph(chunk):
            continue
        kept_paras.append(chunk)
    return "\n\n".join(kept_paras)


def _clean_text_fields(data: dict[str, Any]) -> dict[str, Any]:
    out = dict(data)
    for key in ("body", "body_vi"):
        cleaned = _clean_text_field((out.get(key) or "").strip())
        if cleaned:
            out[key] = cleaned
        else:
            out.pop(key, None)
    return out


def _is_old_attribution_block(block: dict[str, Any]) -> bool:
    if block.get("type") != "text":
        return False
    body = ((block.get("data") or {}).get("body") or "").lower()
    body_vi = ((block.get("data") or {}).get("body_vi") or "").lower()
    combined = f"{body} {body_vi}"
    if any(m in combined for m in _REF_MARKERS):
        return True
    if "learning_center/" in combined and ("bản gốc" in combined or "original:" in combined):
        return True
    if "liên hệ baseline club" in combined and "hotline" in combined:
        return True
    return False


def scrub_blocks(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for block in blocks:
        if _is_old_attribution_block(block):
            continue
        typ = block.get("type") or "text"
        data = dict(block.get("data") or {})
        if typ == "list":
            items = [i for i in (data.get("items") or []) if not is_tw_site_junk(str(i))]
            items_vi = [
                i
                for i in (data.get("items_vi") or [])
                if not is_tw_site_junk(str(i))
            ]
            if not items and not items_vi:
                continue
            data["items"] = items
            if items_vi:
                data["items_vi"] = items_vi
        elif typ == "text":
            data = _clean_text_fields(data)
            if not (data.get("body") or data.get("body_vi")):
                continue
        elif typ == "heading":
            text = (data.get("text") or "").strip()
            text_vi = (data.get("text_vi") or "").strip()
            if is_tw_site_junk(text) and (not text_vi or is_tw_site_junk(text_vi)):
                continue
        out.append({"type": typ, "data": data})
    return out


def finalize_lc_blocks(
    blocks: list[dict[str, Any]],
    source_url: str,
    contact_raw: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    del source_url, contact_raw  # kept for call-site stability
    return scrub_blocks(blocks)