"""Utilitas normalisasi teks jawaban, penghitungan huruf dan kata."""

from __future__ import annotations

import re

_DASH_VARIANTS = re.compile(r"[\u2010\u2011\u2012\u2013\u2014\u2015\u2212]")
_MULTI_SPACE = re.compile(r"\s+")
_SPACE_AROUND_HYPHEN = re.compile(r"\s*-\s*")
_WORD_SPLIT = re.compile(r"[\s\-]+")
_NON_ALNUM_SLUG = re.compile(r"[^a-z0-9]+")


def normalize_answer_display(text: str) -> str:
    """Normalisasi jawaban untuk tampilan dan penyimpanan: HURUF BESAR, spasi & tanda hubung rapi."""
    if not text:
        return ""
    cleaned = _DASH_VARIANTS.sub("-", text.strip())
    cleaned = _SPACE_AROUND_HYPHEN.sub("-", cleaned)
    cleaned = _MULTI_SPACE.sub(" ", cleaned)
    return cleaned.upper()


def normalize_for_comparison(text: str) -> str:
    """Normalisasi ketat untuk cek duplikat & perbandingan: HURUF BESAR tanpa spasi/tanda hubung."""
    if not text:
        return ""
    cleaned = _DASH_VARIANTS.sub("-", text.strip()).upper()
    return _WORD_SPLIT.sub("", cleaned)


def split_words(text: str) -> list[str]:
    """Pecah teks menjadi daftar kata. Perbedaan spasi atau tanda hubung dihitung sama."""
    if not text:
        return []
    cleaned = _DASH_VARIANTS.sub("-", text.strip())
    return [w for w in _WORD_SPLIT.split(cleaned) if w]


def count_letters(text: str) -> int:
    """Hitung jumlah huruf tanpa spasi dan tanda hubung."""
    return len(normalize_for_comparison(text))


def count_words(text: str) -> int:
    """Hitung jumlah kata (spasi dan tanda hubung sama-sama memisah kata)."""
    return len(split_words(text))


def word_lengths(text: str) -> list[int]:
    """Daftar panjang tiap kata dalam teks."""
    return [len(w) for w in split_words(text)]


def slugify_filename(answer: str, extension: str = ".png") -> str:
    """Ubah jawaban menjadi nama file aman, misal 'PAGAR MAKAN TANAMAN' -> 'pagar_makan_tanaman.png'."""
    slug = _NON_ALNUM_SLUG.sub("_", (answer or "soal").lower()).strip("_")
    slug = slug or "soal"
    return f"{slug}{extension}"


def strip_em_dash(text: str) -> str:
    """Hilangkan tanda pisah panjang (em-dash/en-dash) menjadi tanda koma/hubung sederhana."""
    if not text:
        return ""
    return text.replace("\u2014", ", ").replace("\u2013", "-")
