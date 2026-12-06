"""Fanpage import caption helpers (no network)."""

import importlib.util
import sys
from pathlib import Path

import pytest

if importlib.util.find_spec("playwright") is None:
    pytest.skip("playwright not installed", allow_module_level=True)

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "deploy"))

import import_baseline_fb_fanpage as fb  # noqa: E402

BAG_POST = """
· HEAD TOUR BAG L – PICK YOUR COLOR!
Một chiếc túi tennis vừa rộng rãi, vừa nổi bật với 3 lựa chọn màu sắc:
 Blue – Năng động
 Purple – Cá tính
 Orange – Rực rỡ
"""

RACKET_POST = (
    "6 ngày · BLACK FRIDAY – HEAD SQUARED | 4.321.000₫ "
    "Một thiết kế đặc biệt từ HEAD… Thích"
)


def test_parse_bag_headline():
    flat = fb._caption_flat(BAG_POST)
    title = fb.parse_product_name_from_caption(flat)
    assert title is not None
    assert "HEAD TOUR BAG" in title.upper()
    assert "Một chiếc" not in title


def test_parse_racket_headline_and_price():
    title = fb.parse_product_name_from_caption(RACKET_POST)
    assert "HEAD SQUARED" in title.upper()
    assert fb.parse_price_vnd(RACKET_POST) == 4_321_000


def test_is_bag_post_detection():
    assert fb.is_bag_post("HEAD TOUR BAG L", BAG_POST)
    assert not fb.is_bag_post("HEAD SQUARED", RACKET_POST)