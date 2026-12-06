#!/usr/bin/env python3
"""One-time: log into Facebook in a headed browser and save session for fanpage import.

Usage:
  python3 deploy/fb_save_storage_state.py
  FB_STORAGE_STATE=deploy/fb_storage_state.json python3 deploy/import_baseline_fb_fanpage.py --bags-only --pages studio

Requires: pip install playwright && playwright install chromium
"""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent / "fb_storage_state.json"


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(viewport={"width": 1280, "height": 900}, locale="vi-VN")
        page = context.new_page()
        page.goto("https://www.facebook.com/", wait_until="domcontentloaded")
        print("Log in on Facebook in the browser window, scroll the Studio page if you like,")
        print("then press Enter here to save the session...")
        input()
        context.storage_state(path=str(OUT))
        browser.close()
    print(f"Saved {OUT}")


if __name__ == "__main__":
    main()