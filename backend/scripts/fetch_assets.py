"""Skrip utilitas untuk mengunduh font Poppins-Bold.ttf dan pre-cache SVG Twemoji."""

from __future__ import annotations

from pathlib import Path

import requests

from backend.seeds.icons_seed import SEED_ICONS

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FONTS_DIR = PROJECT_ROOT / "assets" / "fonts"
TWEMOJI_CACHE_DIR = PROJECT_ROOT / "assets" / "twemoji_cache"

POPPINS_BOLD_URL = (
    "https://raw.githubusercontent.com/google/fonts/main/ofl/poppins/Poppins-Bold.ttf"
)
TWEMOJI_SVG_BASE = (
    "https://raw.githubusercontent.com/twitter/twemoji/master/assets/svg"
)

PREFETCH_HEX_CODES = [ic["kode_hex"] for ic in SEED_ICONS]


def fetch_poppins_bold() -> Path:
    FONTS_DIR.mkdir(parents=True, exist_ok=True)
    target = FONTS_DIR / "Poppins-Bold.ttf"
    if target.exists() and target.stat().st_size > 10_000:
        print(f"Font sudah ada: {target}")
        return target
    resp = requests.get(POPPINS_BOLD_URL, timeout=30)
    resp.raise_for_status()
    target.write_bytes(resp.content)
    print(f"Font diunduh ({len(resp.content)} bytes): {target}")
    return target


def prefetch_twemoji_svgs(hex_codes: list[str] | None = None) -> int:
    TWEMOJI_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    codes = hex_codes or PREFETCH_HEX_CODES
    downloaded = 0
    for code in codes:
        c = code.strip().lower()
        target = TWEMOJI_CACHE_DIR / f"{c}.svg"
        if target.exists() and target.stat().st_size > 50:
            continue
        url = f"{TWEMOJI_SVG_BASE}/{c}.svg"
        resp = requests.get(url, timeout=20)
        resp.raise_for_status()
        target.write_bytes(resp.content)
        downloaded += 1
    print(f"Twemoji SVG di-cache: {downloaded} baru, total {len(list(TWEMOJI_CACHE_DIR.glob('*.svg')))} berkas.")
    return downloaded


if __name__ == "__main__":
    fetch_poppins_bold()
    prefetch_twemoji_svgs()
