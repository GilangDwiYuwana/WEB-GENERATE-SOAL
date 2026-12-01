"""Antarmuka dasar LLMProvider dengan validasi skema JSON dan retry maksimal 2 kali."""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from abc import ABC, abstractmethod
from typing import Any

import jsonschema

from backend.core.normalizer import strip_em_dash

ANSWERS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["soal"],
    "additionalProperties": False,
    "properties": {
        "soal": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": ["jawaban_utama"],
                "properties": {
                    "jawaban_utama": {"type": "string", "minLength": 2},
                    "usulan_kesulitan": {"type": "string"},
                },
                "additionalProperties": True,
            },
        }
    },
}

TEXTS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["petunjuk", "penjelasan", "deskripsi_visual"],
    "properties": {
        "petunjuk": {"type": "string", "minLength": 3},
        "penjelasan": {"type": "string", "minLength": 3},
        "deskripsi_visual": {"type": "string"},
    },
    "additionalProperties": True,
}

BATCH_TEXTS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["items"],
    "properties": {
        "items": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": ["urutan", "petunjuk", "penjelasan", "deskripsi_visual"],
                "properties": {
                    "urutan": {"type": "integer"},
                    "petunjuk": {"type": "string", "minLength": 3},
                    "penjelasan": {"type": "string", "minLength": 3},
                    "deskripsi_visual": {"type": "string"},
                },
                "additionalProperties": True,
            },
        }
    },
}

REPAIR_HINTS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["items"],
    "properties": {
        "items": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": ["urutan", "petunjuk"],
                "properties": {
                    "urutan": {"type": "integer"},
                    "petunjuk": {"type": "string", "minLength": 5},
                },
                "additionalProperties": True,
            },
        }
    },
}

ICON_SUGGESTION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["kode_hex", "nama_id", "kata_utama", "nama_en", "deskripsi_netral"],
    "properties": {
        "kode_hex": {"type": "string", "minLength": 2},
        "nama_id": {"type": "string", "minLength": 2},
        "kata_utama": {"type": "string", "minLength": 2},
        "nama_en": {"type": "string", "minLength": 2},
        "ambigu": {"type": "boolean"},
        "sinonim": {"type": "array", "items": {"type": "string"}},
        "deskripsi_netral": {"type": "string", "minLength": 5},
        "deskripsi_netral_en": {"type": "string"},
        "tag": {"type": "array", "items": {"type": "string"}},
    },
    "additionalProperties": True,
}

ICON_ASSET_SVG_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["kode_hex", "nama_id", "kata_utama", "nama_en", "deskripsi_netral", "svg_content"],
    "properties": {
        "kode_hex": {"type": "string", "minLength": 2},
        "nama_id": {"type": "string", "minLength": 2},
        "kata_utama": {"type": "string", "minLength": 2},
        "nama_en": {"type": "string", "minLength": 2},
        "ambigu": {"type": "boolean"},
        "sinonim": {"type": "array", "items": {"type": "string"}},
        "deskripsi_netral": {"type": "string", "minLength": 5},
        "deskripsi_netral_en": {"type": "string"},
        "tag": {"type": "array", "items": {"type": "string"}},
        "svg_content": {"type": "string", "minLength": 20},
    },
    "additionalProperties": True,
}

ICON_BATCH_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["icons"],
    "properties": {
        "icons": {
            "type": "array",
            "minItems": 1,
            "items": ICON_SUGGESTION_SCHEMA,
        }
    },
    "additionalProperties": True,
}

ICON_ASSET_BATCH_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["icons"],
    "properties": {
        "icons": {
            "type": "array",
            "minItems": 1,
            "items": ICON_ASSET_SVG_SCHEMA,
        }
    },
    "additionalProperties": True,
}

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)

_SVG_ALLOWED_TAGS = {
    "svg",
    "g",
    "path",
    "circle",
    "ellipse",
    "rect",
    "polygon",
    "polyline",
    "line",
    "defs",
    "lineargradient",
    "radialgradient",
    "stop",
}


def _sanitize_svg_vector(raw_svg: str) -> str:
    """Bersihkan dan normalkan kode SVG agar valid, aman, dan ber-viewBox 36x36."""
    text = (raw_svg or "").strip()
    start = text.lower().find("<svg")
    end = text.lower().rfind("</svg>")
    if start == -1 or end == -1:
        return ""
    snippet = text[start : end + 6]
    try:
        ET.register_namespace("", "http://www.w3.org/2000/svg")
        root = ET.fromstring(snippet)
    except ET.ParseError:
        return snippet

    def _local(tag: str) -> str:
        return tag.split("}", 1)[-1].lower()

    def _clean_elem(parent: ET.Element) -> None:
        for ch in list(parent):
            t = _local(ch.tag)
            if t not in _SVG_ALLOWED_TAGS:
                parent.remove(ch)
                continue
            for attr in list(ch.attrib.keys()):
                if attr.lower().startswith("on") or attr.lower() in ("href", "xlink:href"):
                    if not str(ch.attrib[attr]).startswith("#"):
                        del ch.attrib[attr]
            _clean_elem(ch)

    _clean_elem(root)
    if not root.get("viewBox"):
        root.set("viewBox", "0 0 36 36")
    return ET.tostring(root, encoding="unicode", xml_declaration=False)


class LLMError(RuntimeError):
    """Galat umum pemanggilan LLM."""


class LLMValidationError(LLMError):
    """Output LLM gagal lolos validasi skema JSON setelah percobaan ulang."""


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    """Ekstrak dan parse JSON object dari respons teks LLM."""
    text = (raw_text or "").strip()
    if not text:
        raise ValueError("Respons LLM kosong.")

    m = _JSON_FENCE_RE.search(text)
    if m:
        text = m.group(1).strip()

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        # Coba ambil dari kurung kurawal pertama sampai terakhir
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            parsed = json.loads(text[start : end + 1])
        else:
            raise

    if not isinstance(parsed, dict):
        raise ValueError("Root JSON harus berupa objek (dict).")
    return parsed


class LLMProvider(ABC):
    """Antarmuka provider LLM yang dapat diganti (Anthropic, Gemini, Mock)."""

    provider_name: str = "unknown"
    model_name: str = ""
    max_retries: int = 2

    def __init__(self) -> None:
        self._usage_records: list[dict[str, int]] = []

    def reset_usage(self) -> None:
        self._usage_records = []

    def _record_usage(self, input_tokens: int = 0, output_tokens: int = 0) -> None:
        self._usage_records.append(
            {
                "input_tokens": max(0, int(input_tokens)),
                "output_tokens": max(0, int(output_tokens)),
            }
        )

    def get_usage_summary(self) -> dict[str, Any]:
        """Ringkasan pemakaian token dan estimasi biaya USD seluruh pemanggilan sejak reset."""
        calls = len(self._usage_records)
        input_tokens = sum(r["input_tokens"] for r in self._usage_records)
        output_tokens = sum(r["output_tokens"] for r in self._usage_records)
        total_tokens = input_tokens + output_tokens

        # Estimasi tarif publik per 1 juta token (USD); mock = $0
        input_rate_per_m = 0.0
        output_rate_per_m = 0.0
        if self.provider_name == "anthropic":
            model_lower = (self.model_name or "").lower()
            if "haiku" in model_lower:
                input_rate_per_m, output_rate_per_m = 0.80, 4.00
            elif "opus" in model_lower:
                input_rate_per_m, output_rate_per_m = 15.00, 75.00
            else:
                input_rate_per_m, output_rate_per_m = 3.00, 15.00
        elif self.provider_name == "gemini":
            input_rate_per_m, output_rate_per_m = 0.30, 2.50

        cost_usd = round(
            (input_tokens / 1_000_000) * input_rate_per_m
            + (output_tokens / 1_000_000) * output_rate_per_m,
            6,
        )
        return {
            "provider": self.provider_name,
            "model": self.model_name or self.provider_name,
            "calls": calls,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": total_tokens,
            "estimasi_biaya_usd": cost_usd,
        }

    @abstractmethod
    def _complete_json(
        self, system_prompt: str, user_prompt: str, context: dict[str, Any]
    ) -> str:
        """Kirim prompt ke model dan kembalikan string respons mentah (diharapkan JSON)."""

    def _call_with_schema(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Panggil LLM, validasi terhadap skema JSON, dan ulangi maks 2 kali bila gagal."""
        current_prompt = user_prompt
        last_error: str = ""

        for attempt in range(self.max_retries + 1):
            before_count = len(getattr(self, "_usage_records", []))
            raw = self._complete_json(system_prompt, current_prompt, context)
            # Pastikan setiap panggilan tercatat walau subclass sederhana tidak memanggil _record_usage
            if not hasattr(self, "_usage_records"):
                self._usage_records = []
            if len(self._usage_records) == before_count:
                self._record_usage(0, 0)
            try:
                data = _extract_json_object(raw)
                jsonschema.validate(instance=data, schema=schema)
                return data
            except (json.JSONDecodeError, ValueError, jsonschema.ValidationError) as exc:
                last_error = str(exc)
                if attempt < self.max_retries:
                    current_prompt = (
                        f"{user_prompt}\n\n"
                        f"PERBAIKAN WAJIB (percobaan ulang {attempt + 1}): "
                        f"Output JSON sebelumnya gagal validasi dengan galat: {last_error}. "
                        f"Keluarkan HANYA objek JSON valid sesuai skema yang diminta tanpa teks tambahan."
                    )

        raise LLMValidationError(
            f"Output LLM gagal validasi skema JSON setelah {self.max_retries + 1} percobaan: {last_error}"
        )

    def propose_answers(
        self,
        *,
        tema: str,
        jumlah: int,
        batas_huruf: int,
        kata_min: int,
        kata_maks: int,
        bahasa: str = "id",
        avoid_answers: list[str] | None = None,
        catatan: str = "",
        icon_words: list[str] | None = None,
        program_game: str = "universal",
        gaya_komposisi: str = "campuran",
        target_composition: dict[str, int] | None = None,
    ) -> list[dict[str, Any]]:
        """Minta AI mengusulkan daftar jawaban sesuai ketentuan paket.

        AI hanya mengusulkan kandidat jawaban dan usulan kesulitan (bukan keputusan akhir).
        Penghitungan huruf, validasi, dan skor kesulitan dilakukan oleh kode.
        """
        avoid_list = avoid_answers or []
        lang_code = (bahasa or "id").strip().lower()
        if lang_code == "en":
            lang_label = "Bahasa Inggris (English Rebus)"
        elif lang_code == "min":
            lang_label = "Bahasa Minangkabau (kosakata & ungkapan Minangkabau sehari-hari)"
        elif lang_code == "mix":
            lang_label = "Bahasa Indonesia (mode Rebus Campuran: ikon Bahasa Inggris + ikon Bahasa Indonesia -> jawaban akhir Bahasa Indonesia)"
        else:
            lang_label = "Bahasa Indonesia"

        ideal_max = max(8, min(batas_huruf - 2, 14))
        icon_hint = ""
        if icon_words:
            sample_icons = ", ".join(icon_words[:140])
            if lang_code == "en":
                icon_hint = (
                    "\n- IMPORTANT FOR AUTOMATIC 2x2 REBUS IMAGE GENERATION (3-4 cells):\n"
                    "  Every answer MUST be a natural, popular English phrase (2-3 short words) "
                    "whose spelling uses or closely resembles (differing by 1-3 letters) the English icon words "
                    f"from our catalog: {sample_icons}.\n"
                    "  Good examples: 'APPLE PIE' (APPLE + PIG - G + E), 'STAR FISH', "
                    "'SUN FLOWER', 'CAT WALK' (CAT + WHALE - HALE + WALK), 'BOOK SHOP', 'MOON LIGHT', 'FISH BOWL'.\n"
                )
            elif lang_code == "mix":
                icon_hint = (
                    "\n- PENTING UNTUK MODE REBUS CAMPURAN (IKON INGGRIS + IKON INDONESIA -> JAWABAN BAHASA INDONESIA):\n"
                    "  Jawaban akhir HARUS frasa/ungkapan Bahasa Indonesia alami (2-3 kata pendek), "
                    "yang suku katanya bisa dirangkai dari gabungan minimal 1 kata ikon Bahasa Inggris "
                    "(mis. CAP, CAT, CAR, HAND, BULB, RING, MOON, SUN, KEY, STAR, BOOK) DAN minimal 1 kata ikon Bahasa Indonesia "
                    f"dari katalog gabungan berikut: {sample_icons}.\n"
                    "  Contoh bagus: 'MATA HARI' (MATA [ID] + HAND-ND [EN] + RI), "
                    "'CATAT BUKU' (CAP-P [EN] + TAT + BUKU [ID]), 'BUAH TANGAN' (BULB-LB [EN] + AH + TANGAN [ID]), "
                    "'BULAN MADU' (BULB-LB [EN] + LAN + MADU [ID]).\n"
                )
            else:
                icon_hint = (
                    "\n- PENTING AGAR GAMBAR REBUS BISA DISUSUN OTOMATIS (3-4 sel):\n"
                    "  Setiap jawaban HARUS tersusun dari gabungan 2 kata (atau maksimal 3 kata pendek) "
                    "yang ejaannya cocok atau sangat mirip (beda 1-3 huruf saja) dengan kata-kata benda "
                    f"di katalog ikon berikut: {sample_icons}.\n"
                    "  Contoh bagus: 'BUNGA KAMBOJA' (BUNGA + KAMBING - ING + OJA), "
                    "'KUCING BURUK' (KUCING + BURUNG - NG + K), 'MATA HARI', 'BUAH TANGAN', 'KAKI TANGAN', 'NASI BUBUR'.\n"
                )

        program_hints = {
            "game_solo": "Game Solo (Petualangan level): susun jawaban dengan kurva kesulitan bertahap dan rasa pencapaian per level.",
            "bermain_bersama": "Bermain Bersama (Duel / party cepat): utamakan frasa yang populer, seru, dan bisa ditebak cepat bersama teman.",
            "daily_challenge": "Daily Challenge (Tantangan harian): utamakan jawaban yang unik, segar, dan berkesan untuk tantangan harian.",
            "universal": "Universal (Semua program): cocok untuk mode solo, bermain bersama, maupun tantangan harian.",
        }
        style_hints = {
            "simbol_visual": "Simbol & Elemen Visual: prioritaskan frasa yang kuat secara simbol/ikon visual (posisi, kontras/lawan makna, atau gabungan objek nyata).",
            "teks_warna": "Susunan Teks & Warna: prioritaskan frasa yang cocok dipadukan dengan permainan huruf/teks tipografi dan coretan suku kata.",
            "campuran": "Campuran Simbol & Teks: kombinasi dinamis antara simbol ikon dan potongan huruf/tipografi.",
            "satu_gambar": "Satu Full Gambar: setiap jawaban WAJIB memuat minimal 1 kata benda/ikon utama yang ada di katalog ikon agar dapat ditampilkan sebagai 1 gambar penuh besar di tengah kartu.",
        }
        program_line = program_hints.get(
            (program_game or "universal").strip().lower(), program_hints["universal"]
        )
        style_line = style_hints.get(
            (gaya_komposisi or "campuran").strip().lower(), style_hints["campuran"]
        )

        comp_hint = ""
        if target_composition:
            comp_str = ", ".join(f"{k}={v}" for k, v in target_composition.items() if v)
            sulit_count = int(target_composition.get("Sulit", 0) or 0)
            sulit_rule = ""
            if sulit_count > 0:
                sulit_rule = (
                    "\n- ATURAN LEVEL SULIT (WAJIB DIPATUHI): Untuk soal berlabel 'Sulit', "
                    "pilih frasa/peribahasa/idiom NYATA yang menantang, tidak langsung ketebak sekilas, "
                    "dan sebaiknya 3-4 kata atau bermakna kiasan mendalam. "
                    "DILARANG keras mengarang gabungan kata aneh/acak/tidak bermakna!"
                )
            comp_hint = f"\n- Target komposisi tingkat kesulitan: {comp_str}.{sulit_rule}"

        system_prompt = (
            "Kamu adalah asisten penyusun ide soal untuk game tebak gambar (rebus) 'Main Yuk!'. "
            "Keluarkan HANYA JSON valid dengan format: "
            '{"soal": [{"jawaban_utama": "CONTOH JAWABAN", "usulan_kesulitan": "Mudah"}]}. '
            "Jangan menyertakan teks di luar JSON."
        )
        user_prompt = (
            f"Usulkan {jumlah} jawaban soal kuis tebak gambar yang UNIK.\n"
            f"- Tema: {tema}\n"
            f"- Program Game: {program_line}\n"
            f"- Gaya Komposisi: {style_line}\n"
            f"- Bahasa: {lang_label}\n"
            f"- ATURAN PANJANG KETAT: WAJIB {kata_min} sampai {kata_maks} kata, dan "
            f"TOTAL HURUF (tanpa menghitung spasi) WAJIB <= {batas_huruf} huruf "
            f"(utamakan 7 sampai {ideal_max} huruf agar ringkas dan tidak pernah melebihi {batas_huruf} huruf).\n"
            f"- Gunakan HANYA HURUF BESAR A-Z dan spasi (tanpa angka/tanda baca).\n"
            f"- VARIASI OBJEK WAJIB: setiap soal HARUS menggunakan kata benda/objek yang BERBEDA-BEDA "
            f"(JANGAN mengulang benda/hewan/makanan yang sama di beberapa soal dalam satu volume)."
            f"{comp_hint}\n"
            f"{icon_hint}"
            f"- Hindari semua jawaban berikut: {json.dumps(avoid_list[:120], ensure_ascii=False)}\n"
            f"- Catatan tambahan editor: {catatan or '-'}\n"
            "Kembalikan JSON valid sesuai skema."
        )

        ctx = {
            "task": "propose_answers",
            "tema": tema,
            "jumlah": jumlah,
            "batas_huruf": batas_huruf,
            "kata_min": kata_min,
            "kata_maks": kata_maks,
            "bahasa": bahasa,
            "avoid_answers": avoid_list,
            "catatan": catatan,
            "program_game": program_game,
            "gaya_komposisi": gaya_komposisi,
            "target_composition": target_composition,
        }
        result = self._call_with_schema(system_prompt, user_prompt, ANSWERS_SCHEMA, ctx)
        return result["soal"]

    def write_question_texts(
        self,
        *,
        jawaban_utama: str,
        rebus: list[dict[str, Any]],
        deskripsi_bahan: str,
        penjelasan_bahan: str,
        bahasa: str = "id",
        neutral_mode: bool = True,
        catatan: str = "",
    ) -> dict[str, str]:
        """Minta AI menulis petunjuk, penjelasan, dan merapikan deskripsi visual dari bahan terverifikasi kode."""
        lang_code = (bahasa or "id").lower()
        if lang_code == "en":
            lang_instruction = (
                "Tulis semua teks (petunjuk, penjelasan, deskripsi_visual) dalam Bahasa Inggris."
            )
        elif lang_code == "min":
            lang_instruction = (
                "Jawaban berbahasa Minangkabau. Tulis petunjuk dan penjelasan dengan jelas dalam "
                "Bahasa Indonesia (boleh menyertakan konteks Minangkabau), dan pertahankan deskripsi visual netral."
            )
        else:
            lang_instruction = (
                "Tulis semua teks (petunjuk, penjelasan, deskripsi_visual) dalam Bahasa Indonesia."
            )
        neutral_instruction = (
            "Mode netral AKTIF: deskripsi_visual TIDAK BOLEH menyebut nama benda ikon atau jawaban, "
            "pertahankan deskripsi bentuk/warna/posisi dari bahan yang diberikan."
            if neutral_mode
            else "Deskripsi visual menjelaskan elemen gambar tanpa membocorkan jawaban."
        )

        system_prompt = (
            "Kamu adalah penulis teks soal untuk game 'Main Yuk! Kuis Tebak Gambar'. "
            "Keluarkan HANYA JSON valid dengan format: "
            '{"petunjuk": "...", "penjelasan": "...", "deskripsi_visual": "..."}. '
            "Jangan memakai tanda pisah panjang (em-dash). Gunakan kalimat sederhana."
        )
        user_prompt = (
            f"{lang_instruction}\n"
            f"- Jawaban: {jawaban_utama}\n"
            f"- Susunan rebus terverifikasi kode (JANGAN ubah aturan huruf): {json.dumps(rebus, ensure_ascii=False)}\n"
            f"- Bahan deskripsi visual: {deskripsi_bahan}\n"
            f"- Bahan penjelasan langkah: {penjelasan_bahan}\n"
            f"- Aturan petunjuk: jelaskan arti atau gambaran jawaban secara singkat. "
            f"DILARANG memuat kata apa pun dari jawaban (terutama kata 4 huruf atau lebih).\n"
            f"- {neutral_instruction}\n"
            f"- Catatan editor: {catatan or '-'}\n"
            "Kembalikan JSON valid."
        )

        ctx = {
            "task": "write_question_texts",
            "jawaban_utama": jawaban_utama,
            "rebus": rebus,
            "deskripsi_bahan": deskripsi_bahan,
            "penjelasan_bahan": penjelasan_bahan,
            "bahasa": bahasa,
            "neutral_mode": neutral_mode,
            "catatan": catatan,
        }
        data = self._call_with_schema(system_prompt, user_prompt, TEXTS_SCHEMA, ctx)
        return {
            "petunjuk": strip_em_dash(str(data["petunjuk"]).strip()),
            "penjelasan": strip_em_dash(str(data["penjelasan"]).strip()),
            "deskripsi_visual": strip_em_dash(str(data["deskripsi_visual"]).strip()),
        }

    def write_question_texts_batch(
        self,
        *,
        items: list[dict[str, Any]],
        bahasa: str = "id",
        neutral_mode: bool = True,
        catatan: str = "",
    ) -> dict[int, dict[str, str]]:
        """Tulis petunjuk, penjelasan, dan deskripsi visual untuk sekumpulan soal dalam 1 panggilan LLM.

        Menghemat kuota RPM Free Tier Gemini dan mempercepat generate 20 soal (2 bab).
        Mengembalikan mapping `{urutan: {petunjuk, penjelasan, deskripsi_visual}}`.
        """
        if not items:
            return {}

        lang_code = (bahasa or "id").lower()
        if lang_code == "en":
            lang_instruction = "Write all fields (petunjuk, penjelasan, deskripsi_visual) in English."
        elif lang_code == "min":
            lang_instruction = (
                "Jawaban berbahasa Minangkabau. Tulis petunjuk dan penjelasan dalam Bahasa Indonesia "
                "yang menjelaskan makna kata Minangkabau tersebut tanpa membocorkan jawabannya."
            )
        else:
            lang_instruction = "Tulis semua teks (petunjuk, penjelasan, deskripsi_visual) dalam Bahasa Indonesia."

        neutral_instruction = (
            "Mode netral AKTIF: deskripsi_visual TIDAK BOLEH menyebut nama benda ikon atau jawaban; "
            "pertahankan bahan deskripsi netral yang diberikan."
            if neutral_mode
            else "Deskripsi visual menjelaskan gambar tanpa membocorkan jawaban."
        )

        system_prompt = (
            "Kamu adalah penulis teks soal untuk game 'Main Yuk! Kuis Tebak Gambar'. "
            "Keluarkan HANYA JSON valid dengan format: "
            '{"items": [{"urutan": 1, "petunjuk": "...", "penjelasan": "...", "deskripsi_visual": "..."}]}. '
            "Jangan memakai tanda pisah panjang (em-dash). Gunakan kalimat sederhana."
        )
        compact_items = [
            {
                "urutan": it["urutan"],
                "jawaban_utama": it["jawaban_utama"],
                "rebus": it.get("rebus") or [],
                "deskripsi_bahan": it.get("deskripsi_bahan") or "",
                "penjelasan_bahan": it.get("penjelasan_bahan") or "",
            }
            for it in items
        ]
        user_prompt = (
            f"{lang_instruction}\n"
            f"- {neutral_instruction}\n"
            f"- Aturan petunjuk: jelaskan arti atau gambaran jawaban secara singkat. "
            f"DILARANG keras memuat potongan kata berhuruf 4 atau lebih dari jawaban_utama!\n"
            f"- Jangan mengubah aturan huruf rebus pada penjelasan_bahan.\n"
            f"- Catatan editor: {catatan or '-'}\n"
            f"- Daftar soal ({len(compact_items)} item):\n"
            f"{json.dumps(compact_items, ensure_ascii=False)}\n"
            "Kembalikan JSON valid dengan jumlah item yang sama."
        )

        ctx = {
            "task": "write_question_texts_batch",
            "items": compact_items,
            "bahasa": bahasa,
            "neutral_mode": neutral_mode,
            "catatan": catatan,
        }
        data = self._call_with_schema(system_prompt, user_prompt, BATCH_TEXTS_SCHEMA, ctx)
        out: dict[int, dict[str, str]] = {}
        for entry in data.get("items") or []:
            urutan = int(entry["urutan"])
            out[urutan] = {
                "petunjuk": strip_em_dash(str(entry["petunjuk"]).strip()),
                "penjelasan": strip_em_dash(str(entry["penjelasan"]).strip()),
                "deskripsi_visual": strip_em_dash(str(entry["deskripsi_visual"]).strip()),
            }
        return out

    def repair_leaked_hints(
        self,
        *,
        leaked_items: list[dict[str, Any]],
        bahasa: str = "id",
    ) -> dict[int, str]:
        """Tulis ulang petunjuk untuk draf yang terdeteksi membocorkan kata jawaban."""
        if not leaked_items:
            return {}

        lang_code = (bahasa or "id").lower()
        lang_instruction = (
            "Write each rewritten hint in English."
            if lang_code == "en"
            else "Tulis setiap petunjuk baru dalam Bahasa Indonesia yang singkat dan alami."
        )

        system_prompt = (
            "Kamu memperbaiki petunjuk soal kuis tebak gambar yang membocorkan jawaban. "
            "Keluarkan HANYA JSON valid: "
            '{"items": [{"urutan": 1, "petunjuk": "..."}]}. '
            "ATURAN KERAS: petunjuk baru TIDAK BOLEH mengandung satupun potongan kata dari `kata_terlarang` "
            "(termasuk sebagai bagian dari kata berimbuhan, misalnya jika LOMPAT dilarang maka 'melompat' juga DILARANG). "
            "Gunakan sinonim, deskripsi sifat, atau perumpamaan. Jangan memakai tanda pisah panjang."
        )
        user_prompt = (
            f"{lang_instruction}\n"
            f"Perbaiki daftar petunjuk berikut agar 100% bebas dari kata_terlarang:\n"
            f"{json.dumps(leaked_items, ensure_ascii=False)}\n"
            "Kembalikan JSON valid."
        )
        ctx = {
            "task": "repair_leaked_hints",
            "items": leaked_items,
            "bahasa": bahasa,
        }
        data = self._call_with_schema(
            system_prompt, user_prompt, REPAIR_HINTS_SCHEMA, ctx
        )
        return {
            int(entry["urutan"]): strip_em_dash(str(entry["petunjuk"]).strip())
            for entry in (data.get("items") or [])
        }

    def suggest_icon_metadata(self, query: str) -> dict[str, Any]:
        """Minta AI mengusulkan kode hex Twemoji dan metadata katalog ikon netral dari nama benda."""
        clean_q = (query or "").strip()
        system_prompt = (
            "Kamu adalah kurator katalog ikon Twemoji untuk game tebak gambar 'Main Yuk!'. "
            "Keluarkan HANYA JSON valid dengan format: "
            '{"kode_hex": "1f355", "nama_id": "pizza", "kata_utama": "pizza", "nama_en": "pizza", '
            '"ambigu": false, "sinonim": [], "deskripsi_netral": "...", "deskripsi_netral_en": "...", "tag": ["makanan"]}. '
            "kode_hex HARUS kode hex Twemoji huruf kecil yang valid tanpa awalan U+ (contoh: 1f355, 1f427, 26bd). "
            "deskripsi_netral dan deskripsi_netral_en WAJIB mendeskripsikan bentuk dan warna visual TANPA menyebut nama bendanya."
        )
        user_prompt = (
            f"Buatkan metadata ikon Twemoji untuk benda/kata berikut: '{clean_q}'.\n"
            "- kata_utama & nama_id: 1 kata benda Bahasa Indonesia huruf kecil (tanpa spasi).\n"
            "- nama_en: 1 kata benda Bahasa Inggris huruf kecil (tanpa spasi).\n"
            "- deskripsi_netral: kalimat netral bentuk & warna dalam Bahasa Indonesia tanpa menyebut kata_utama/nama_id/sinonim.\n"
            "- deskripsi_netral_en: kalimat netral bentuk & warna dalam Bahasa Inggris tanpa menyebut nama_en.\n"
            "- ambigu: true hanya bila ikon sangat mudah dibaca lebih dari 1 kata berbeda.\n"
            "Kembalikan JSON valid sesuai skema."
        )
        ctx = {"task": "suggest_icon_metadata", "query": clean_q}
        data = self._call_with_schema(
            system_prompt, user_prompt, ICON_SUGGESTION_SCHEMA, ctx
        )
        raw_hex = (
            str(data.get("kode_hex", ""))
            .strip()
            .lower()
            .replace("u+", "")
            .replace("0x", "")
        )
        nama_id = str(data.get("nama_id", clean_q)).strip().lower()
        kata_utama = str(data.get("kata_utama") or nama_id).strip().lower()
        return {
            "kode_hex": raw_hex,
            "nama_id": nama_id,
            "kata_utama": kata_utama,
            "nama_en": str(data.get("nama_en", nama_id)).strip().lower(),
            "ambigu": bool(data.get("ambigu", False)),
            "sinonim": [
                str(s).strip().lower()
                for s in (data.get("sinonim") or [])
                if str(s).strip()
            ],
            "deskripsi_netral": strip_em_dash(
                str(data.get("deskripsi_netral", "")).strip()
            ),
            "deskripsi_netral_en": strip_em_dash(
                str(data.get("deskripsi_netral_en", "")).strip()
            ),
            "tag": [
                str(t).strip().lower()
                for t in (data.get("tag") or [])
                if str(t).strip()
            ],
        }

    def generate_ai_icon_asset(self, query: str) -> dict[str, Any]:
        """Generate aset SVG vektor custom berkualitas tinggi (<svg viewBox='0 0 36 36'>) beserta metadata."""
        clean_q = (query or "").strip()
        system_prompt = (
            "Kamu adalah ilustrator vektor senior spesialis ikon flat bergaya Twemoji untuk game 'Main Yuk!'. "
            "Keluarkan HANYA JSON valid sesuai skema, berisi metadata ikon DAN `svg_content` berupa ilustrasi "
            "SVG yang sangat rapi, detail, proporsional, dan menarik secara visual."
        )
        user_prompt = (
            f"Buat aset SVG vektor custom + metadata sesuai permintaan pengguna berikut:\n"
            f"PERMINTAAN CUSTOM: '{clean_q}'\n\n"
            "STANDAR KUALITAS VISUAL SVG (WAJIB DIPENUHI AGAR HASIL BAGUS):\n"
            "1. Format akar WAJIB `<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 36 36\">...</svg>`.\n"
            "2. Gambar harus berada rapi di tengah area aman `x: 3..33, y: 3..33` (tidak terpotong di pinggir).\n"
            "3. Minimal terdiri dari 6 sampai 14 elemen vektor berlapis (`<path>`, `<circle>`, `<ellipse>`, `<rect>`, `<polygon>`) "
            "yang membentuk siluet jelas, detail utama, bayangan (warna lebih gelap), dan kilau/highlight (warna lebih terang).\n"
            "4. Gunakan palet warna cerah dan harmonis bergaya Twemoji (misal hijau `#5C913B`/`#77B255`, kuning `#FFCC4D`/`#F4900C`, "
            "merah `#DD2E44`/`#EA596E`, biru `#55ACEE`/`#3B88C3`, cokelat `#C1694F`/`#662113`, krem `#FFE8B6`).\n"
            "5. DILARANG memakai elemen `<text>` atau menuliskan huruf/angka di dalam SVG.\n"
            "6. Contoh kualitas yang diharapkan (misal lampion): "
            "`<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 36 36\">"
            "<path fill=\"#FFAC33\" d=\"M17 2h2v4h-2zm0 26h2v6h-2z\"/>"
            "<ellipse fill=\"#DD2E44\" cx=\"18\" cy=\"17\" rx=\"10\" ry=\"11\"/>"
            "<ellipse fill=\"#EA596E\" cx=\"18\" cy=\"17\" rx=\"6\" ry=\"11\"/>"
            "<path fill=\"#F4900C\" d=\"M13 6h10v2H13zm0 20h10v2H13z\"/>"
            "<ellipse fill=\"#FFD983\" opacity=\"0.55\" cx=\"14.5\" cy=\"13\" rx=\"2\" ry=\"4\"/></svg>`.\n\n"
            "METADATA:\n"
            "- kode_hex: slug huruf kecil unik berawalan `ai_` (contoh: `ai_ketupat`, `ai_kompor_biru`).\n"
            "- nama_id & kata_utama: 1 kata benda utama Bahasa Indonesia huruf kecil tanpa spasi yang mewakili gambar ini.\n"
            "- nama_en: 1 kata benda Bahasa Inggris huruf kecil tanpa spasi.\n"
            "- deskripsi_netral & deskripsi_netral_en: jelaskan bentuk & warna tanpa menyebut nama bendanya.\n"
            "Kembalikan JSON valid sesuai skema."
        )
        ctx = {"task": "generate_ai_icon_asset", "query": clean_q}
        data = self._call_with_schema(
            system_prompt, user_prompt, ICON_ASSET_SVG_SCHEMA, ctx
        )
        return self._normalize_ai_svg_item(data, fallback_name=clean_q)

    def _normalize_ai_svg_item(
        self, data: dict[str, Any], fallback_name: str = "objek"
    ) -> dict[str, Any]:
        nama_id_raw = str(data.get("nama_id") or fallback_name).strip().lower()
        nama_id = re.sub(r"[^a-z0-9]+", "", nama_id_raw.split()[0] if nama_id_raw.split() else "objek") or "objek"
        kata_utama_raw = str(data.get("kata_utama") or nama_id).strip().lower()
        kata_utama = re.sub(r"[^a-z0-9]+", "", kata_utama_raw.split()[0] if kata_utama_raw.split() else nama_id) or nama_id
        raw_slug = re.sub(
            r"[^a-z0-9_-]+", "_", str(data.get("kode_hex", "")).strip().lower()
        ).strip("_")
        if not raw_slug or len(raw_slug) < 2:
            raw_slug = f"ai_{kata_utama}"
        if not raw_slug.startswith("ai_") and not raw_slug.startswith("custom_"):
            raw_slug = f"ai_{raw_slug}"
        sanitized_svg = _sanitize_svg_vector(str(data.get("svg_content", "")))
        return {
            "kode_hex": raw_slug[:64],
            "nama_id": nama_id,
            "kata_utama": kata_utama,
            "nama_en": str(data.get("nama_en", nama_id)).strip().lower(),
            "ambigu": bool(data.get("ambigu", False)),
            "sinonim": [
                str(s).strip().lower()
                for s in (data.get("sinonim") or [])
                if str(s).strip()
            ],
            "deskripsi_netral": strip_em_dash(
                str(data.get("deskripsi_netral", "")).strip()
            ),
            "deskripsi_netral_en": strip_em_dash(
                str(data.get("deskripsi_netral_en", "")).strip()
            ),
            "tag": [
                str(t).strip().lower()
                for t in (data.get("tag") or [])
                if str(t).strip()
            ],
            "svg_content": sanitized_svg or str(data.get("svg_content", "")).strip(),
        }

    def suggest_icon_batch(
        self,
        query: str,
        count: int = 10,
        avoid_names: list[str] | None = None,
        avoid_hexes: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Generate daftar saran ikon unik dari tema/daftar kata atau random, sambil menghindari ikon eksisting."""
        clean_q = (query or "").strip()
        safe_count = max(1, min(15, int(count or 10)))
        avoid_n = [n.strip().lower() for n in (avoid_names or []) if n and n.strip()]
        avoid_h = [h.strip().lower() for h in (avoid_hexes or []) if h and h.strip()]

        topic_line = (
            f"Masukan / tema pengguna: '{clean_q}'."
            if clean_q
            else "Mode RANDOM BARU: pilihkan objek benda nyata yang beragam (makanan, hewan, alam, alat rumah tangga, profesi, olahraga, kendaraan, musik)."
        )
        system_prompt = (
            "Kamu adalah kurator katalog ikon Twemoji untuk game tebak gambar 'Main Yuk!'. "
            "Keluarkan HANYA JSON valid dengan format: {\"icons\": [ ... ]} berisi daftar metadata ikon UNIK."
        )
        user_prompt = (
            f"Buatkan tepat {safe_count} metadata ikon Twemoji yang BENAR-BENAR BARU dan BERBEDA.\n"
            f"- {topic_line}\n"
            "- ATURAN WAJIB ANTI-DUPLIKAT: DILARANG keras mengusulkan benda/kata atau kode_hex yang sudah ada "
            f"di katalog berikut:\n"
            f"  * Kata sudah ada ({len(avoid_n)}): {json.dumps(avoid_n[:180], ensure_ascii=False)}\n"
            f"  * kode_hex sudah ada: {json.dumps(avoid_h[:180], ensure_ascii=False)}\n"
            "- Gunakan HANYA kode_hex Twemoji resmi yang pasti ada (misal 1f34d, 1f99c, 1f3bb, dll).\n"
            "- Setiap item wajib memiliki kode_hex, nama_id (1 kata benda tanpa spasi), kata_utama, nama_en (1 kata), "
            "deskripsi_netral (tanpa menyebut nama benda), deskripsi_netral_en, ambigu, sinonim, tag.\n"
            "Kembalikan JSON valid sesuai skema."
        )
        ctx = {
            "task": "suggest_icon_batch",
            "query": clean_q,
            "count": safe_count,
            "avoid_names": avoid_n,
            "avoid_hexes": avoid_h,
        }
        data = self._call_with_schema(
            system_prompt, user_prompt, ICON_BATCH_SCHEMA, ctx
        )
        results: list[dict[str, Any]] = []
        for item in data.get("icons") or []:
            raw_hex = (
                str(item.get("kode_hex", ""))
                .strip()
                .lower()
                .replace("u+", "")
                .replace("0x", "")
            )
            nama_id = str(item.get("nama_id", "")).strip().lower()
            if not raw_hex or not nama_id:
                continue
            results.append(
                {
                    "kode_hex": raw_hex,
                    "nama_id": nama_id,
                    "kata_utama": str(item.get("kata_utama") or nama_id).strip().lower(),
                    "nama_en": str(item.get("nama_en", nama_id)).strip().lower(),
                    "ambigu": bool(item.get("ambigu", False)),
                    "sinonim": [
                        str(s).strip().lower()
                        for s in (item.get("sinonim") or [])
                        if str(s).strip()
                    ],
                    "deskripsi_netral": strip_em_dash(
                        str(item.get("deskripsi_netral", "")).strip()
                    ),
                    "deskripsi_netral_en": strip_em_dash(
                        str(item.get("deskripsi_netral_en", "")).strip()
                    ),
                    "tag": [
                        str(t).strip().lower()
                        for t in (item.get("tag") or [])
                        if str(t).strip()
                    ],
                }
            )
        return results

    def generate_ai_icon_asset_batch(
        self,
        query: str,
        count: int = 6,
        avoid_names: list[str] | None = None,
        avoid_hexes: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Generate batch aset SVG vektor custom oleh AI (6-8 item per panggilan) tanpa duplikat."""
        clean_q = (query or "").strip()
        safe_count = max(1, min(10, int(count or 6)))
        avoid_n = [n.strip().lower() for n in (avoid_names or []) if n and n.strip()]
        avoid_h = [h.strip().lower() for h in (avoid_hexes or []) if h and h.strip()]

        topic_line = (
            f"Masukan / tema pengguna: '{clean_q}'."
            if clean_q
            else "Mode RANDOM BARU: pilihkan objek benda nyata yang menarik & beragam (kuliner Nusantara, alat musik, flora, fauna, benda sehari-hari, landmark, olahraga)."
        )
        system_prompt = (
            "Kamu adalah ilustrator vektor senior bergaya Twemoji untuk game 'Main Yuk!'. "
            "Keluarkan HANYA JSON valid {\"icons\": [...]} berisi daftar aset SVG vektor flat berkualitas tinggi dan UNIK."
        )
        user_prompt = (
            f"Buatkan tepat {safe_count} aset SVG vektor custom + metadata yang BENAR-BENAR BARU.\n"
            f"- {topic_line}\n"
            "- ATURAN WAJIB ANTI-DUPLIKAT: DILARANG membuat objek/kata yang sudah ada di katalog:\n"
            f"  * Kata sudah ada: {json.dumps(avoid_n[:180], ensure_ascii=False)}\n"
            f"  * kode_hex sudah ada: {json.dumps(avoid_h[:180], ensure_ascii=False)}\n"
            "- Setiap svg_content WAJIB `<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 36 36\">...</svg>` "
            "berisi 5-12 elemen vektor berlapis (bentuk dasar, bayangan, highlight), berwarna cerah harmonis, "
            "proporsional di tengah area `3..33`, dan TANPA elemen `<text>`.\n"
            "- kode_hex memakai prefix `ai_` (misal `ai_angklung`, `ai_komodo`).\n"
            "Kembalikan JSON valid sesuai skema."
        )
        ctx = {
            "task": "generate_ai_icon_asset_batch",
            "query": clean_q,
            "count": safe_count,
            "avoid_names": avoid_n,
            "avoid_hexes": avoid_h,
        }
        data = self._call_with_schema(
            system_prompt, user_prompt, ICON_ASSET_BATCH_SCHEMA, ctx
        )
        return [
            self._normalize_ai_svg_item(item, fallback_name=f"objek{idx+1}")
            for idx, item in enumerate(data.get("icons") or [])
        ]
