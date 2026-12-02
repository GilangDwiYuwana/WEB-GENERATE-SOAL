"""Renderer kartu soal rebus gaya merah di latar krem, kotak 2x2 (PNG 980x780).

Spesifikasi visual exact:
- Kanvas: 980x780 px, latar satu warna #FDE5C9.
- Grid 2x2 sama besar (490x390 per sel). Bila 3 sel: 2 di atas, 1 di tengah bawah.
- Tanpa tanda '+' dan tanpa label rumus.
- Palet ikon 4 warna: putih #FFFFFF (L > 0.93), merah #D93A3C (L > 0.42),
  merah tua #9C1F26 (<= 0.42), garis tepi #6B2226 (stroke-width 0.32 pada 36 unit ~ 2.5 px).
- Ukuran ikon: 270 px, dipusatkan di sel.
- Balon coretan (pojok kiri atas ikon): elips putih berekor menunjuk ke ikon,
  tepi #8A8A8A 3 px, Poppins Bold 44 px #8A8A8A, coretan diagonal merah #D93A3C 6 px ujung membulat.
- Sel huruf: Poppins Bold 200 px (1-2 huruf) atau 140 px (3 huruf). Gaya bergantian per sel huruf:
  Gaya 1: isi #FFFFFF tepi #8A8A8A 5 px; Gaya 2: isi #D93A3C tepi #9C1F26 3 px.
"""

from __future__ import annotations

import io
import logging
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import requests
from PIL import Image, ImageDraw, ImageFont

from backend.core.rebus_rules import verify_rebus_cells

logger = logging.getLogger(__name__)

CANVAS_WIDTH = 980
CANVAS_HEIGHT = 780
BG_COLOR_CREAM = "#FDE5C9"
DEFAULT_PASTEL_COLORS = [BG_COLOR_CREAM]

COLOR_WHITE = "#FFFFFF"
COLOR_RED = "#D93A3C"
COLOR_DARK_RED = "#9C1F26"
COLOR_OUTLINE = "#6B2226"
COLOR_GREY = "#8A8A8A"

ICON_RENDER_SIZE = 270
SVG_STROKE_WIDTH_36 = "0.32"
SVG_NATURAL_STROKE_WIDTH_36 = "0.26"

ICON_COLOR_MODE_NATURAL = "natural"
ICON_COLOR_MODE_RED = "red_monochrome"
DEFAULT_ICON_COLOR_MODE = ICON_COLOR_MODE_NATURAL

TWEMOJI_SVG_BASE = (
    "https://raw.githubusercontent.com/twitter/twemoji/master/assets/svg"
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FONT_PATH = PROJECT_ROOT / "assets" / "fonts" / "Poppins-Bold.ttf"
DEFAULT_CACHE_DIR = PROJECT_ROOT / "assets" / "twemoji_cache"

_HEX_COLOR_RE = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_STYLE_FILL_RE = re.compile(r"(fill\s*:\s*)(#[0-9a-fA-F]{3,6})", re.IGNORECASE)
_STYLE_STROKE_RE = re.compile(r"(stroke\s*:\s*)(#[0-9a-fA-F]{3,6})", re.IGNORECASE)

_CAIROSVG_MODULE: Any = None
_CAIROSVG_CHECKED: bool = False


class ImageRenderError(RuntimeError):
    """Galat saat merender gambar kartu soal."""


@dataclass
class BoxInfo:
    x0: int
    y0: int
    x1: int
    y1: int
    text: str = ""
    font_size: int = 0
    cell_index: int = 0
    cell_type: str = ""


@dataclass
class RenderResult:
    output_path: Path
    width: int
    height: int
    bg_color: str
    renderer: str
    cell_count: int
    icon_count: int
    cell_boxes: list[BoxInfo] = field(default_factory=list)
    bubble_boxes: list[BoxInfo] = field(default_factory=list)
    letter_boxes: list[BoxInfo] = field(default_factory=list)


def get_twemoji_svg(
    kode_hex: str,
    cache_dir: Path | str = DEFAULT_CACHE_DIR,
    timeout: int = 20,
) -> bytes:
    """Ambil SVG Twemoji dari cache lokal atau unduh dari GitHub lalu simpan ke cache."""
    code = (kode_hex or "").strip().lower()
    if not code:
        raise ImageRenderError("Kode hex Twemoji kosong.")

    cache_path = Path(cache_dir)
    cache_path.mkdir(parents=True, exist_ok=True)
    svg_file = cache_path / f"{code}.svg"

    if svg_file.exists() and svg_file.stat().st_size > 20:
        logger.debug("Twemoji cache hit: %s", svg_file.name)
        return svg_file.read_bytes()

    url = f"{TWEMOJI_SVG_BASE}/{code}.svg"
    logger.info("Mengunduh SVG Twemoji: %s", url)
    try:
        resp = requests.get(url, timeout=timeout)
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise ImageRenderError(
            f"Gagal mengunduh ikon Twemoji '{code}' dari {url}: {exc}"
        ) from exc

    svg_file.write_bytes(resp.content)
    return resp.content


def map_hex_color_to_red_palette(hex_color: str) -> str:
    """Petakan warna hex RGB ke palet 3 warna berdasarkan luminansi (0.299R + 0.587G + 0.114B).

    - L > 0.93 -> #FFFFFF (putih)
    - L > 0.42 -> #D93A3C (merah)
    - selain itu -> #9C1F26 (merah tua)
    """
    m = _HEX_COLOR_RE.match((hex_color or "").strip())
    if not m:
        return hex_color
    raw = m.group(1)
    if len(raw) == 3:
        raw = "".join(ch * 2 for ch in raw)
    r = int(raw[0:2], 16) / 255.0
    g = int(raw[2:4], 16) / 255.0
    b = int(raw[4:6], 16) / 255.0
    luminance = 0.299 * r + 0.587 * g + 0.114 * b

    if luminance > 0.93:
        return COLOR_WHITE
    if luminance > 0.42:
        return COLOR_RED
    return COLOR_DARK_RED


def recolor_twemoji_svg(svg_bytes: bytes) -> bytes:
    """Warnai ulang SVG Twemoji ke palet merah 4 warna + garis tepi #6B2226 (stroke-width 0.32)."""
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    root = ET.fromstring(svg_bytes)

    # Pastikan padding viewBox sedikit lega agar garis tepi 0.32 di tepi 0..36 tidak terpotong
    if root.get("viewBox") == "0 0 36 36":
        root.set("viewBox", "-0.6 -0.6 37.2 37.2")

    for elem in root.iter():
        fill = elem.get("fill")
        if fill and fill.strip().lower() not in ("none", "transparent", "currentcolor"):
            if _HEX_COLOR_RE.match(fill.strip()):
                elem.set("fill", map_hex_color_to_red_palette(fill))

        stroke = elem.get("stroke")
        if stroke and stroke.strip().lower() not in ("none", "transparent"):
            elem.set("stroke", COLOR_OUTLINE)

        style = elem.get("style")
        if style:
            new_style = _STYLE_FILL_RE.sub(
                lambda m: f"{m.group(1)}{map_hex_color_to_red_palette(m.group(2))}",
                style,
            )
            new_style = _STYLE_STROKE_RE.sub(
                lambda m: f"{m.group(1)}{COLOR_OUTLINE}",
                new_style,
            )
            elem.set("style", new_style)

    # Bungkus seluruh anak langsung <svg> ke dalam <g> bergaris tepi #6B2226 (stroke-width 0.32)
    ns_prefix = ""
    if root.tag.startswith("{"):
        ns_prefix = root.tag[: root.tag.index("}") + 1]

    children = list(root)
    for ch in children:
        root.remove(ch)

    wrapper = ET.Element(
        f"{ns_prefix}g",
        {
            "stroke": COLOR_OUTLINE,
            "stroke-width": SVG_STROKE_WIDTH_36,
            "stroke-linejoin": "round",
            "stroke-linecap": "round",
        },
    )
    for ch in children:
        wrapper.append(ch)
    root.append(wrapper)

    return ET.tostring(root, encoding="utf-8", xml_declaration=False)


def outline_twemoji_svg_natural(svg_bytes: bytes) -> bytes:
    """Pertahankan warna asli objek Twemoji + tambahkan garis tepi tipis #6B2226 untuk ikon 36x36.

    Untuk SVG kartun animasi 2D (viewBox 512x512) yang sudah memiliki outline kartun tegas,
    pertahankan SVG aslinya tanpa menimpa stroke-width.
    """
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    root = ET.fromstring(svg_bytes)

    vb = (root.get("viewBox") or "").strip()
    if vb and vb != "0 0 36 36":
        return ET.tostring(root, encoding="utf-8", xml_declaration=False)

    if vb == "0 0 36 36":
        root.set("viewBox", "-0.6 -0.6 37.2 37.2")

    ns_prefix = ""
    if root.tag.startswith("{"):
        ns_prefix = root.tag[: root.tag.index("}") + 1]

    children = list(root)
    for ch in children:
        root.remove(ch)

    wrapper = ET.Element(
        f"{ns_prefix}g",
        {
            "stroke": COLOR_OUTLINE,
            "stroke-width": SVG_NATURAL_STROKE_WIDTH_36,
            "stroke-linejoin": "round",
            "stroke-linecap": "round",
        },
    )
    for ch in children:
        wrapper.append(ch)
    root.append(wrapper)

    return ET.tostring(root, encoding="utf-8", xml_declaration=False)


def rasterize_svg_to_image(svg_bytes: bytes, size: int) -> tuple[Image.Image, str]:
    """Rasterisasi SVG menjadi PIL Image RGBA ukuran (size x size).

    Prioritas utama: cairosvg (native di Linux/Railway). Fallback otomatis: resvg-py (Windows lokal).
    """
    global _CAIROSVG_MODULE, _CAIROSVG_CHECKED

    if not _CAIROSVG_CHECKED:
        _CAIROSVG_CHECKED = True
        try:
            import cairosvg  # type: ignore

            _CAIROSVG_MODULE = cairosvg
        except (ImportError, OSError) as exc:
            logger.debug(
                "cairosvg tidak tersedia (%s), menggunakan fallback resvg-py.", exc
            )
            _CAIROSVG_MODULE = None

    if _CAIROSVG_MODULE is not None:
        png_bytes = _CAIROSVG_MODULE.svg2png(
            bytestring=svg_bytes,
            output_width=size,
            output_height=size,
        )
        img = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
        return img, "cairosvg"

    try:
        import resvg_py  # type: ignore

        png_bytes = resvg_py.svg_to_bytes(
            svg_string=svg_bytes.decode("utf-8"),
            width=size,
            height=size,
        )
        img = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
        return img, "resvg"
    except Exception as exc:
        raise ImageRenderError(
            f"Gagal merasterisasi SVG dengan cairosvg maupun resvg-py: {exc}"
        ) from exc


def _load_poppins_font(
    font_size: int, font_path: Path | str = DEFAULT_FONT_PATH
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    fp = Path(font_path)
    if fp.exists():
        return ImageFont.truetype(str(fp), size=font_size)
    logger.warning(
        "Font Poppins-Bold.ttf tidak ditemukan di %s; memakai font default.", fp
    )
    return ImageFont.load_default()


def _cell_centers(cell_count: int) -> list[tuple[int, int, int, int, int, int]]:
    """Kembalikan daftar (cx, cy, cell_x0, cell_y0, cell_x1, cell_y1) untuk 3 atau 4 sel pada 980x780."""
    half_w = CANVAS_WIDTH // 2   # 490
    half_h = CANVAS_HEIGHT // 2  # 390

    if cell_count == 3:
        return [
            (half_w // 2, half_h // 2, 0, 0, half_w, half_h),
            (half_w + half_w // 2, half_h // 2, half_w, 0, CANVAS_WIDTH, half_h),
            (
                CANVAS_WIDTH // 2,
                half_h + half_h // 2,
                CANVAS_WIDTH // 4,
                half_h,
                CANVAS_WIDTH - CANVAS_WIDTH // 4,
                CANVAS_HEIGHT,
            ),
        ]

    # 4 sel (2x2 sama besar)
    return [
        (half_w // 2, half_h // 2, 0, 0, half_w, half_h),
        (half_w + half_w // 2, half_h // 2, half_w, 0, CANVAS_WIDTH, half_h),
        (half_w // 2, half_h + half_h // 2, 0, half_h, half_w, CANVAS_HEIGHT),
        (
            half_w + half_w // 2,
            half_h + half_h // 2,
            half_w,
            half_h,
            CANVAS_WIDTH,
            CANVAS_HEIGHT,
        ),
    ]


def _draw_rounded_diagonal_strike(
    draw: ImageDraw.ImageDraw,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    color: str = COLOR_RED,
    width: int = 6,
) -> None:
    """Gambar garis coretan diagonal merah tebal 6 px dengan ujung membulat."""
    draw.line([(x0, y0), (x1, y1)], fill=color, width=width)
    r = width / 2.0
    draw.ellipse([x0 - r, y0 - r, x0 + r, y0 + r], fill=color)
    draw.ellipse([x1 - r, y1 - r, x1 + r, y1 + r], fill=color)


def _draw_crossed_speech_bubble(
    draw: ImageDraw.ImageDraw,
    text: str,
    icon_x0: int,
    icon_y0: int,
    cell_x0: int,
    cell_y0: int,
    font_path: Path | str,
) -> BoxInfo:
    """Gambar balon ucapan putih berekor di pojok kiri atas ikon berisi huruf dicoret merah."""
    font = _load_poppins_font(44, font_path)
    tb = draw.textbbox((0, 0), text, font=font)
    tw = tb[2] - tb[0]
    th = tb[3] - tb[1]

    pad_x = 28
    pad_y = 18
    bw = max(96, tw + pad_x * 2)
    bh = max(72, th + pad_y * 2)

    # Posisi pojok kiri atas ikon, pastikan tetap di dalam batas sel & kanvas
    bx0 = max(cell_x0 + 14, icon_x0 - int(bw * 0.48))
    by0 = max(cell_y0 + 14, icon_y0 - int(bh * 0.35))
    bx1 = bx0 + bw
    by1 = by0 + bh

    # Gambar ekor balon menunjuk ke arah ikon (kanan bawah balon)
    tail_base_1 = (bx0 + int(bw * 0.62), by1 - 12)
    tail_base_2 = (bx0 + int(bw * 0.80), by1 - 24)
    tail_tip = (bx1 + 10, by1 + 20)

    # 1. Elips utama dengan tepi abu 3 px
    draw.ellipse([bx0, by0, bx1, by1], fill=COLOR_WHITE, outline=COLOR_GREY, width=3)
    # 2. Ekor putih + 2 sisi garis tepi abu 3 px (menutup garis sambungan di dalam balon)
    draw.polygon([tail_base_1, tail_base_2, tail_tip], fill=COLOR_WHITE)
    draw.line([tail_base_1, tail_tip], fill=COLOR_GREY, width=3)
    draw.line([tail_base_2, tail_tip], fill=COLOR_GREY, width=3)
    # Isi ulang bagian dalam elips sedikit di dalam outline agar sambungan ekor bersih
    draw.ellipse([bx0 + 3, by0 + 3, bx1 - 3, by1 - 3], fill=COLOR_WHITE)

    # 3. Teks Poppins Bold 44 px abu #8A8A8A terpusat di balon
    bcx = (bx0 + bx1) / 2.0
    bcy = (by0 + by1) / 2.0
    tx = int(round(bcx - tw / 2.0 - tb[0]))
    ty = int(round(bcy - th / 2.0 - tb[1]))
    draw.text((tx, ty), text, fill=COLOR_GREY, font=font)

    actual_tb = draw.textbbox((tx, ty), text, font=font)
    # 4. Coretan diagonal merah #D93A3C 6 px dengan ujung membulat
    _draw_rounded_diagonal_strike(
        draw,
        actual_tb[0] - 8,
        actual_tb[3] + 4,
        actual_tb[2] + 8,
        actual_tb[1] - 4,
        color=COLOR_RED,
        width=6,
    )

    return BoxInfo(
        x0=int(bx0),
        y0=int(by0),
        x1=int(bx1),
        y1=int(by1),
        text=text,
        font_size=44,
        cell_type="balon",
    )


def render_rebus_card(
    rebus: list[dict[str, Any]],
    icons_by_id: dict[Any, dict[str, Any]] | None,
    output_path: Path | str,
    *,
    jawaban_utama: str | None = None,
    bg_color: str = BG_COLOR_CREAM,
    cache_dir: Path | str = DEFAULT_CACHE_DIR,
    font_path: Path | str = DEFAULT_FONT_PATH,
    icons_by_hex: dict[str, dict[str, Any]] | None = None,
    icon_color_mode: str = DEFAULT_ICON_COLOR_MODE,
    layout_style: str | None = None,
) -> RenderResult:
    """Render kartu soal rebus 980x780 PNG (kotak 2x2 atau 1 gambar penuh).

    Bila `jawaban_utama` diberikan, kode memverifikasi bahwa gabungan hasil semua sel
    cocok dengan jawaban. Bila tidak cocok, gambar TIDAK dibuat (raise ImageRenderError).
    """
    is_single_full = layout_style == "satu_gambar" or (
        layout_style is None and bool(rebus) and len(rebus) == 1
    )
    if is_single_full:
        if not rebus or len(rebus) != 1:
            raise ImageRenderError(
                f"Mode 'Satu Full Gambar' membutuhkan tepat 1 sel ikon (diterima {len(rebus or [])})."
            )
    elif not rebus or not (3 <= len(rebus) <= 4):
        raise ImageRenderError(
            f"Render otomatis membutuhkan 3 atau 4 sel (diterima {len(rebus or [])})."
        )

    if jawaban_utama is not None:
        ok, errs = verify_rebus_cells(
            rebus,
            jawaban_utama,
            icons_by_hex=icons_by_hex,
            icons_by_id=icons_by_id,
            enforce_quality_rules=False,
            layout_style="satu_gambar" if is_single_full else "grid_2x2",
        )
        if not ok:
            raise ImageRenderError(
                f"Gambar tidak dibuat karena verifikasi sel gagal: {' '.join(errs)}"
            )

    chosen_bg = bg_color or BG_COLOR_CREAM
    canvas = Image.new("RGBA", (CANVAS_WIDTH, CANVAS_HEIGHT), chosen_bg)
    draw = ImageDraw.Draw(canvas)

    if is_single_full:
        centers = [(CANVAS_WIDTH // 2, CANVAS_HEIGHT // 2, 0, 0, CANVAS_WIDTH, CANVAS_HEIGHT)]
        target_icon_size = 520
    else:
        centers = _cell_centers(len(rebus))
        target_icon_size = ICON_RENDER_SIZE
    renderer_used = "cairosvg"
    icon_count = 0
    letter_cell_counter = 0

    cell_boxes: list[BoxInfo] = []
    bubble_boxes: list[BoxInfo] = []
    letter_boxes: list[BoxInfo] = []

    id_map = icons_by_id or {}

    for idx, cell in enumerate(rebus):
        cx, cy, cell_x0, cell_y0, cell_x1, cell_y1 = centers[idx]
        tipe = str(cell.get("tipe", "")).strip().lower()

        if tipe == "ikon":
            icon_count += 1
            kode_hex = str(cell.get("kode_hex", "")).strip().lower()
            if not kode_hex and cell.get("ikon_id") is not None:
                meta = id_map.get(cell["ikon_id"]) or {}
                kode_hex = str(meta.get("kode_hex", "")).strip().lower()
            if not kode_hex:
                raise ImageRenderError(
                    f"Sel ikon ke-{idx + 1} ({cell.get('kata')}) tidak memiliki kode_hex Twemoji."
                )

            raw_svg = get_twemoji_svg(kode_hex, cache_dir=cache_dir)
            if (icon_color_mode or DEFAULT_ICON_COLOR_MODE).strip().lower() == ICON_COLOR_MODE_RED:
                styled_svg = recolor_twemoji_svg(raw_svg)
            else:
                styled_svg = outline_twemoji_svg_natural(raw_svg)
            icon_img, renderer_used = rasterize_svg_to_image(
                styled_svg, size=target_icon_size
            )
            icon_img.thumbnail(
                (target_icon_size, target_icon_size), Image.Resampling.LANCZOS
            )

            ix = int(round(cx - icon_img.width / 2.0))
            iy = int(round(cy - icon_img.height / 2.0))
            canvas.paste(icon_img, (ix, iy), icon_img)

            cell_boxes.append(
                BoxInfo(
                    x0=ix,
                    y0=iy,
                    x1=ix + icon_img.width,
                    y1=iy + icon_img.height,
                    text=str(cell.get("kata", "")),
                    cell_index=idx,
                    cell_type="ikon",
                )
            )

            coret_raw = cell.get("coret")
            coret = str(coret_raw).strip().upper() if coret_raw is not None else ""
            if coret:
                b_box = _draw_crossed_speech_bubble(
                    draw,
                    coret,
                    icon_x0=ix,
                    icon_y0=iy,
                    cell_x0=cell_x0,
                    cell_y0=cell_y0,
                    font_path=font_path,
                )
                b_box.cell_index = idx
                bubble_boxes.append(b_box)

        elif tipe == "huruf":
            teks = str(cell.get("teks", "")).strip().upper()
            if not teks:
                raise ImageRenderError(f"Sel huruf ke-{idx + 1} kosong.")

            # Poppins Bold: 200 px untuk 1-2 huruf, 140 px untuk 3 huruf
            target_font_size = 200 if len(teks) <= 2 else 140
            max_cell_w = (cell_x1 - cell_x0) - 36
            chosen_size = target_font_size
            font = _load_poppins_font(chosen_size, font_path)
            tb = draw.textbbox((0, 0), teks, font=font, stroke_width=5)
            while (tb[2] - tb[0]) > max_cell_w and chosen_size > 80:
                chosen_size -= 8
                font = _load_poppins_font(chosen_size, font_path)
                tb = draw.textbbox((0, 0), teks, font=font, stroke_width=5)

            # Gaya bergantian per sel huruf:
            # Gaya 1 (genap: ke-1, ke-3): isi putih #FFFFFF, tepi abu #8A8A8A 5 px
            # Gaya 2 (ganjil: ke-2, ke-4): isi merah #D93A3C, tepi merah tua #9C1F26 3 px
            if letter_cell_counter % 2 == 0:
                fill_col, stroke_col, stroke_w = COLOR_WHITE, COLOR_GREY, 5
            else:
                fill_col, stroke_col, stroke_w = COLOR_RED, COLOR_DARK_RED, 3
            letter_cell_counter += 1

            tb = draw.textbbox((0, 0), teks, font=font, stroke_width=stroke_w)
            tw = tb[2] - tb[0]
            th = tb[3] - tb[1]
            tx = int(round(cx - tw / 2.0 - tb[0]))
            ty = int(round(cy - th / 2.0 - tb[1]))

            draw.text(
                (tx, ty),
                teks,
                fill=fill_col,
                font=font,
                stroke_width=stroke_w,
                stroke_fill=stroke_col,
            )

            actual_tb = draw.textbbox(
                (tx, ty), teks, font=font, stroke_width=stroke_w
            )
            box = BoxInfo(
                x0=int(actual_tb[0]),
                y0=int(actual_tb[1]),
                x1=int(actual_tb[2]),
                y1=int(actual_tb[3]),
                text=teks,
                font_size=chosen_size,
                cell_index=idx,
                cell_type="huruf",
            )
            cell_boxes.append(box)
            letter_boxes.append(box)
        else:
            raise ImageRenderError(f"Tipe sel ke-{idx + 1} tidak dikenali: '{tipe}'.")

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out, format="PNG", optimize=True)

    logger.info(
        "Kartu soal 2x2 dirender: %s (%dx%d, %d sel, %d ikon, renderer=%s)",
        out.name,
        CANVAS_WIDTH,
        CANVAS_HEIGHT,
        len(rebus),
        icon_count,
        renderer_used,
    )

    return RenderResult(
        output_path=out,
        width=CANVAS_WIDTH,
        height=CANVAS_HEIGHT,
        bg_color=chosen_bg,
        renderer=renderer_used,
        cell_count=len(rebus),
        icon_count=icon_count,
        cell_boxes=cell_boxes,
        bubble_boxes=bubble_boxes,
        letter_boxes=letter_boxes,
    )
