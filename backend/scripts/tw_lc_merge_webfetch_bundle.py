#!/usr/bin/env python3
"""Merge Cursor WebFetch outputs + optional HTML dumps into one import bundle."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from urllib.parse import urlparse

# Run from repo root: PYTHONPATH=backend python backend/scripts/tw_lc_merge_webfetch_bundle.py ...
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.import_tennis_warehouse_learning_center import (  # noqa: E402
    parse_tw_lc_html,
    parse_webfetch_markdown,
)


def _url_from_webfetch(text: str) -> str:
    m = re.search(r"# Content from (https://\S+)", text)
    return m.group(1).strip() if m else ""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--urls-file", default=str(ROOT / "backend/data/tw_lc_urls.txt"))
    ap.add_argument(
        "--webfetch-dir",
        required=True,
        help="Directory of WebFetch .txt outputs (one file per fetch)",
    )
    ap.add_argument("--html-dir", default=None, help="Optional Playwright HTML cache directory")
    ap.add_argument("--out", default=str(ROOT / "backend/data/tw_learning_center_bundle_full.json"))
    args = ap.parse_args()

    articles: list[dict] = []
    seen: set[str] = set()

    if args.html_dir:
        for hp in sorted(Path(args.html_dir).glob("*.html")):
            html = hp.read_text(encoding="utf-8", errors="replace")
            canon = re.search(r'rel="canonical" href="([^"]+)"', html, re.I)
            url = canon.group(1) if canon else ""
            parsed = parse_tw_lc_html(html, url) if url else None
            if not parsed:
                continue
            key = url.lower()
            if key in seen:
                continue
            seen.add(key)
            articles.append(
                {
                    "url": parsed.url,
                    "title": parsed.title,
                    "excerpt": parsed.excerpt,
                    "blocks": parsed.blocks,
                    "path": urlparse(parsed.url).path,
                }
            )

    wf_dir = Path(args.webfetch_dir)
    for fp in sorted(wf_dir.glob("*.txt")):
        text = fp.read_text(encoding="utf-8", errors="replace")
        url = _url_from_webfetch(text)
        if not url:
            continue
        if url.lower() in seen:
            continue
        parsed = parse_webfetch_markdown(text, url)
        if not parsed:
            continue
        seen.add(url.lower())
        articles.append(
            {
                "url": url,
                "markdown": text,
                "path": urlparse(url).path,
            }
        )

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"version": 1, "articles": articles}, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"wrote {out} articles={len(articles)}", flush=True)


if __name__ == "__main__":
    main()