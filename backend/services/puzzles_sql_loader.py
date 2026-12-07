"""Loader & cache in-memory untuk mengekstrak daftar jawaban eksisting dari puzzles.sql."""

from __future__ import annotations

import json
import logging
import re
import threading
from pathlib import Path

from flask import has_app_context, current_app

from backend.config import PROJECT_ROOT
from backend.core.normalizer import normalize_answer_display, normalize_for_comparison

logger = logging.getLogger(__name__)

_INSERT_HEADER_RE = re.compile(
    r"INSERT\s+INTO\s+`?puzzles`?\s*(?:\(([^)]+)\))?\s*VALUES",
    re.IGNORECASE,
)

_CACHE_LOCK = threading.Lock()
# Cache key: (resolved_path_str, mtime_ns, size) -> (display_answers, norm_set)
_CACHE_STATE: dict[str, tuple[tuple[str, int, int], list[str], set[str]]] = {}

_UNESCAPE_MAP = {
    "0": "\x00",
    "b": "\b",
    "n": "\n",
    "r": "\r",
    "t": "\t",
    "Z": "\x1a",
}


def resolve_puzzles_sql_path(explicit_path: str | Path | None = None) -> Path:
    """Tentukan lokasi file puzzles.sql dari parameter, config Flask, atau root proyek."""
    if explicit_path is not None:
        return Path(explicit_path)
    if has_app_context():
        configured = current_app.config.get("PUZZLES_SQL_PATH")
        if configured:
            return Path(str(configured))
    return PROJECT_ROOT / "puzzles.sql"


def _iter_insert_rows(sql_text: str):
    """Parse seluruh tuple VALUES dari statement INSERT INTO puzzles pada dump MySQL/MariaDB."""
    n = len(sql_text)
    pos = 0
    while pos < n:
        match = _INSERT_HEADER_RE.search(sql_text, pos)
        if not match:
            break

        raw_cols = match.group(1) or ""
        cols = [
            c.strip().strip("`").strip('"').strip("'").lower()
            for c in raw_cols.split(",")
            if c.strip()
        ]
        i = match.end()

        while i < n:
            while i < n and sql_text[i] in " \t\r\n,":
                i += 1
            if i >= n or sql_text[i] == ";":
                i += 1
                break
            if sql_text[i] != "(":
                i += 1
                continue

            i += 1
            fields: list[str | None] = []
            while i < n:
                while i < n and sql_text[i] in " \t\r\n":
                    i += 1
                if i >= n:
                    break

                ch = sql_text[i]
                if ch == "'":
                    i += 1
                    buf: list[str] = []
                    while i < n:
                        cur = sql_text[i]
                        if cur == "\\" and i + 1 < n:
                            nxt = sql_text[i + 1]
                            buf.append(_UNESCAPE_MAP.get(nxt, nxt))
                            i += 2
                        elif cur == "'" and i + 1 < n and sql_text[i + 1] == "'":
                            buf.append("'")
                            i += 2
                        elif cur == "'":
                            i += 1
                            break
                        else:
                            buf.append(cur)
                            i += 1
                    fields.append("".join(buf))
                else:
                    start = i
                    while i < n and sql_text[i] not in ",)":
                        i += 1
                    tok = sql_text[start:i].strip()
                    fields.append(None if tok.upper() == "NULL" else tok)

                while i < n and sql_text[i] in " \t\r\n":
                    i += 1
                if i < n and sql_text[i] == ",":
                    i += 1
                    continue
                if i < n and sql_text[i] == ")":
                    i += 1
                    break
            yield cols, fields
        pos = i


def parse_puzzles_sql_text(sql_text: str) -> tuple[list[str], set[str]]:
    """Ekstrak seluruh primary_answer & accepted_answers unik dari teks dump puzzles.sql."""
    answers_by_norm: dict[str, str] = {}

    for cols, fields in _iter_insert_rows(sql_text):
        primary_idx = cols.index("primary_answer") if "primary_answer" in cols else 8
        accepted_idx = cols.index("accepted_answers") if "accepted_answers" in cols else 9

        candidates: list[str] = []
        if primary_idx < len(fields) and fields[primary_idx]:
            candidates.append(str(fields[primary_idx]))

        if accepted_idx < len(fields) and fields[accepted_idx]:
            raw_acc = str(fields[accepted_idx]).strip()
            if raw_acc.startswith("["):
                try:
                    parsed = json.loads(raw_acc)
                    if isinstance(parsed, list):
                        for entry in parsed:
                            if entry:
                                candidates.append(str(entry))
                except json.JSONDecodeError:
                    pass
            elif raw_acc:
                candidates.append(raw_acc)

        for cand in candidates:
            disp = normalize_answer_display(cand)
            norm = normalize_for_comparison(disp)
            if norm and norm not in answers_by_norm:
                answers_by_norm[norm] = disp

    return list(answers_by_norm.values()), set(answers_by_norm.keys())


def load_puzzles_sql_entries(
    sql_path: str | Path | None = None,
) -> tuple[list[str], set[str]]:
    """Muat dan cache daftar jawaban (display + norm) dari file puzzles.sql jika tersedia."""
    path = resolve_puzzles_sql_path(sql_path)
    try:
        resolved = path.resolve()
        stat = resolved.stat()
    except OSError:
        return [], set()

    if not resolved.is_file():
        return [], set()

    cache_key = str(resolved)
    signature = (cache_key, int(stat.st_mtime_ns), int(stat.st_size))

    with _CACHE_LOCK:
        cached = _CACHE_STATE.get(cache_key)
        if cached and cached[0] == signature:
            return list(cached[1]), set(cached[2])

    try:
        sql_text = resolved.read_text(encoding="utf-8")
    except OSError as exc:
        logger.warning("Gagal membaca puzzles.sql (%s): %s", resolved, exc)
        return [], set()

    answers, norms = parse_puzzles_sql_text(sql_text)
    with _CACHE_LOCK:
        _CACHE_STATE[cache_key] = (signature, answers, norms)

    logger.debug(
        "Dimuat %d jawaban unik dari puzzles.sql (%s).",
        len(norms),
        resolved,
    )
    return list(answers), set(norms)


def get_puzzles_sql_answers(sql_path: str | Path | None = None) -> list[str]:
    """Kembalikan daftar jawaban ternormalisasi tampilan dari puzzles.sql."""
    answers, _ = load_puzzles_sql_entries(sql_path)
    return answers


def get_puzzles_sql_norms(sql_path: str | Path | None = None) -> set[str]:
    """Kembalikan himpunan jawaban ternormalisasi perbandingan dari puzzles.sql."""
    _, norms = load_puzzles_sql_entries(sql_path)
    return norms


def clear_puzzles_sql_cache() -> None:
    """Bersihkan cache puzzles.sql (untuk kebutuhan pengujian)."""
    with _CACHE_LOCK:
        _CACHE_STATE.clear()
