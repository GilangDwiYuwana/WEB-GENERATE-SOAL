"""MockLLMProvider: bank jawaban lengkap (ID 24 soal, EN 20 soal, MIN 20 soal) untuk uji 1 Volume (20 soal) tanpa API key."""

from __future__ import annotations

import json
from typing import Any

from backend.core.normalizer import normalize_for_comparison
from backend.services.llm.base import LLMProvider

# 24 jawaban Bahasa Indonesia (<= 17 huruf, 2-4 kata, petunjuk bebas bocor)
_MOCK_ID_BANK: list[dict[str, str]] = [
    {"jawaban_utama": "BUNGA KAMBOJA", "petunjuk": "Tanaman hias harum berkelopak putih kekuningan yang sering tumbuh di taman.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "NASI BUBUR", "petunjuk": "Hidangan sarapan berbahan beras yang dimasak hingga lembut sekali.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "KUCING BURUK", "petunjuk": "Hewan peliharaan berbulu yang tampak lusuh dan kurang terawat.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "PAGAR MAKAN TANAMAN", "petunjuk": "Orang yang diberi amanah menjaga sesuatu malah merusaknya sendiri.", "usulan_kesulitan": "Sulit"},
    {"jawaban_utama": "KUCING DALAM KARUNG", "petunjuk": "Membeli suatu barang tanpa memeriksa wujud dan isinya terlebih dahulu.", "usulan_kesulitan": "Sulit"},
    {"jawaban_utama": "NASI JADI BUBUR", "petunjuk": "Suatu kekeliruan sudah terlanjur berlangsung dan tidak dapat diubah lagi.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "BERSATU KITA TEGUH", "petunjuk": "Kebersamaan membuat kelompok menjadi kokoh dan sulit dikalahkan.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "BUAH TANGAN", "petunjuk": "Oleh-oleh yang dibawa pulang sesudah bepergian jauh.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "KAKI TANGAN", "petunjuk": "Orang suruhan yang membantu menjalankan rencana pihak tertentu.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "MATA HATI", "petunjuk": "Perasaan batin terdalam saat menilai baik dan buruk.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "BATU LONCATAN", "petunjuk": "Sarana sementara untuk meraih kedudukan atau jenjang lebih tinggi.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "BUNGA TIDUR", "petunjuk": "Pengalaman khayalan yang muncul di benak saat terlelap malam.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "PANJANG TANGAN", "petunjuk": "Kebiasaan buruk mengambil barang milik orang lain diam-diam.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "RENDAH HATI", "petunjuk": "Sikap sopan yang tidak sombong meski punya banyak kelebihan.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "KAMBING HITAM", "petunjuk": "Pihak yang dipersalahkan atas kesalahan yang dilakukan orang lain.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "ANAK BUAH", "petunjuk": "Bawahan atau pengikut yang bekerja di bawah arahan pemimpin.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "BULAN MADU", "petunjuk": "Perjalanan liburan romantis bagi pasangan yang baru menikah.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "TULANG PUNGGUNG", "petunjuk": "Sosok utama yang menanggung nafkah seluruh keluarga.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "ANGIN LALU", "petunjuk": "Ucapan atau kabar yang diabaikan begitu saja tanpa dipikirkan.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "BESAR KEPALA", "petunjuk": "Sifat angkuh atau merasa diri jauh lebih hebat dari sesama.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "RINGAN TANGAN", "petunjuk": "Suka menolong orang lain dengan cekatan tanpa diminta dulu.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "BUAH BIBIR", "petunjuk": "Topik hangat yang ramai dibicarakan banyak orang di sekitar.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "MEJA HIJAU", "petunjuk": "Sebutan kiasan untuk ruang sidang pengadilan perkara hukum.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "DARAH DAGING", "petunjuk": "Keturunan kandung yang memiliki ikatan keluarga sangat erat.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "KUTU BUKU", "petunjuk": "Julukan akrab bagi seseorang yang sangat gemar membaca bacaan.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "TANGAN KANAN", "petunjuk": "Orang kepercayaan utama yang diandalkan oleh seorang pemimpin.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "NAIK DAUN", "petunjuk": "Sedang berada di puncak ketenaran atau meraih kesuksesan pesat.", "usulan_kesulitan": "Mudah"},
]

# 20 jawaban English Beginner (<= 20 huruf, solvable otomatis dengan ikon katalog nama_en)
_MOCK_EN_BANK: list[dict[str, str]] = [
    {"jawaban_utama": "FISH BOWL", "petunjuk": "A clear round glass tank for keeping small aquatic pets.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "BOOK WORM", "petunjuk": "Someone who loves reading novels and stories all day.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "MOON LIGHT", "petunjuk": "Soft silver glow shining down across the quiet night sky.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "KEY BOARD", "petunjuk": "A panel of typed buttons used for entering text on computers.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "GOLD FISH", "petunjuk": "A bright orange little swimmer commonly kept in home aquariums.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "RAIN COAT", "petunjuk": "A waterproof outer jacket worn during wet stormy weather.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "BIRD CAGE", "petunjuk": "A wire enclosure built to house a small singing pet.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "HOT DOG", "petunjuk": "A grilled sausage tucked inside a warm sliced bun with mustard.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "SNOW BALL", "petunjuk": "A packed sphere of winter frost tossed playfully outdoors.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "BED ROOM", "petunjuk": "A private space inside a home used for sleeping at night.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "ROSE BUD", "petunjuk": "A young unopened garden petal cluster just starting to bloom.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "APPLE PIE", "petunjuk": "A sweet baked orchard pastry with flaky golden crust.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "SUN FLOWER", "petunjuk": "A tall summer plant with bright yellow petals facing the sky.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "CAT WALK", "petunjuk": "A narrow raised stage where fashion models stroll gracefully.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "CAR WASH", "petunjuk": "A soapy drive-through station that cleans dusty vehicles.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "FIRE FLY", "petunjuk": "A tiny nocturnal insect glowing gently in summer meadows.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "BEAR HUG", "petunjuk": "A tight, warm, affectionate embrace wrapping both arms around.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "LION KING", "petunjuk": "A majestic royal ruler roaming proudly over the savanna.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "MILK SHAKE", "petunjuk": "A thick chilled dairy treat blended with ice cream and syrup.", "usulan_kesulitan": "Sulit"},
    {"jawaban_utama": "MOUSE PAD", "petunjuk": "A smooth desk mat placed beneath a computer pointing device.", "usulan_kesulitan": "Sulit"},
]

# 20 jawaban Bahasa Minangkabau (kata & ungkapan sehari-hari)
_MOCK_MIN_BANK: list[dict[str, str]] = [
    {"jawaban_utama": "RUMAH GADANG", "petunjuk": "Hunian adat tradisional beratap melengkung runcing khas ranah Minang.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "BUNDO KANDUANG", "petunjuk": "Sebutan terhormat bagi sosok ibu bijaksana penjaga adat kaum.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "LAMAK BANA", "petunjuk": "Ungkapan pujian saat mencicipi hidangan yang terasa sangat lezat.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "PULANG KAMPUANG", "petunjuk": "Tradisi kembali ke tanah kelahiran menjelang hari raya besar.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "ANAK DARAH", "petunjuk": "Sebutan pengantin perempuan dalam upacara pernikahan tradisional.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "RANDANG DAGIANG", "petunjuk": "Masakan khas bersantan rempah dimasak lama hingga kering kecokelatan.", "usulan_kesulitan": "Sulit"},
    {"jawaban_utama": "SATE PADANG", "petunjuk": "Tusukan potongan kuah kental kekuningan yang disajikan bersama ketupat.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "KATO NAN AMPEK", "petunjuk": "Empat aturan kesantunan berbicara kepada tua, muda, sebaya, dan sejajar.", "usulan_kesulitan": "Sulit"},
    {"jawaban_utama": "URANG AWAK", "petunjuk": "Sapaan akrab sesama perantau asal Sumatra Barat saat berjumpa.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "MAKAN BAJAMBA", "petunjuk": "Tradisi bersantap bersama dalam satu nampan besar penuh kebersamaan.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "TARI PIRIANG", "petunjuk": "Pertunjukan gerak lincah memegang wadah makan di kedua telapak.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "AYAM POP", "petunjuk": "Olahan unggas gurih berwarna pucat yang disantap dengan sambal merah.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "KACANG PADI", "petunjuk": "Sebutan khas sehari-hari untuk biji kecil hijau bahan bubur manis.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "KAIN SONGKET", "petunjuk": "Tenunan mewah berbenang emas yang dikenakan pada acara adat.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "BAREH SOLOK", "petunjuk": "Hasil panen sawah terkenal pulen dari wilayah dataran tinggi Sumatra Barat.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "KULIK MANIH", "petunjuk": "Rempah wangi dari batang pohon kering untuk penyedap masakan dan minuman.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "KOPO KOPI", "petunjuk": "Minuman seduhan hangat yang biasa dinikmati di lapau pagi hari.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "LAPAU KOPI", "petunjuk": "Warung sederhana tempat warga berkumpul berbincang santai sambil minum.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "PANTUN MINANG", "petunjuk": "Karya sastra lisan bersajak yang sering dilantunkan dalam pasambahan.", "usulan_kesulitan": "Sulit"},
    {"jawaban_utama": "DANAU MANINJAU", "petunjuk": "Perairan kaldera luas dikelilingi perbukitan hijau dan kelok jalan.", "usulan_kesulitan": "Sulit"},
]

_HINT_MAP = {
    normalize_for_comparison(item["jawaban_utama"]): item["petunjuk"]
    for item in (_MOCK_ID_BANK + _MOCK_EN_BANK + _MOCK_MIN_BANK)
}


class MockLLMProvider(LLMProvider):
    """Provider tiruan deterministik untuk pengujian otomatis dan demo lokal tanpa API key."""

    provider_name = "mock"
    model_name = "mock-deterministic-v1"

    def __init__(self) -> None:
        super().__init__()

    def _build_text_entry(
        self,
        jawaban: str,
        bahasa: str,
        deskripsi_bahan: str,
        penjelasan_bahan: str,
    ) -> dict[str, str]:
        norm = normalize_for_comparison(jawaban)
        petunjuk = _HINT_MAP.get(norm)
        if not petunjuk:
            if bahasa == "en":
                petunjuk = "A well-known phrase represented visually by the puzzle."
            else:
                petunjuk = "Ungkapan populer yang maknanya berkaitan dengan situasi sehari-hari."

        penjelasan = penjelasan_bahan or (
            f"Visual arrangement representing the phrase {jawaban}."
            if bahasa == "en"
            else f"Susunan teka-teki yang membentuk ungkapan {jawaban}."
        )
        deskripsi = deskripsi_bahan or (
            "Text puzzle layout requiring manual visual design."
            if bahasa == "en"
            else "Susunan visual belum tersedia dan perlu diatur manual."
        )
        return {
            "petunjuk": petunjuk,
            "penjelasan": penjelasan,
            "deskripsi_visual": deskripsi,
        }

    def _complete_json(
        self, system_prompt: str, user_prompt: str, context: dict[str, Any]
    ) -> str:
        est_in = max(1, len((system_prompt + user_prompt).split()))
        task = context.get("task")

        if task == "propose_answers":
            jumlah = int(context.get("jumlah", 10))
            bahasa = str(context.get("bahasa", "id")).lower()
            avoid = {
                normalize_for_comparison(a)
                for a in (context.get("avoid_answers") or [])
            }
            if bahasa == "en":
                bank = _MOCK_EN_BANK
            elif bahasa == "min":
                bank = _MOCK_MIN_BANK
            else:
                bank = _MOCK_ID_BANK

            target_comp = context.get("target_composition") or {}
            sulit_only = (
                int(target_comp.get("Sulit", 0) or 0) > 0
                and int(target_comp.get("Mudah", 0) or 0) == 0
                and int(target_comp.get("Sedang", 0) or 0) == 0
            )
            ordered_bank = (
                sorted(
                    bank,
                    key=lambda x: (0 if x.get("usulan_kesulitan") == "Sulit" else 1),
                )
                if sulit_only
                else bank
            )

            selected = []
            for item in ordered_bank:
                norm = normalize_for_comparison(item["jawaban_utama"])
                if norm in avoid:
                    continue
                selected.append(
                    {
                        "jawaban_utama": item["jawaban_utama"],
                        "usulan_kesulitan": item["usulan_kesulitan"],
                    }
                )
                if len(selected) >= jumlah:
                    break

            if not selected:
                selected.append(
                    {
                        "jawaban_utama": bank[0]["jawaban_utama"],
                        "usulan_kesulitan": bank[0]["usulan_kesulitan"],
                    }
                )

            out = json.dumps({"soal": selected}, ensure_ascii=False)
            self._record_usage(est_in, max(1, len(out.split())))
            return out

        if task == "write_question_texts":
            jawaban = str(context.get("jawaban_utama", ""))
            bahasa = str(context.get("bahasa", "id")).lower()
            entry = self._build_text_entry(
                jawaban,
                bahasa,
                str(context.get("deskripsi_bahan", "")),
                str(context.get("penjelasan_bahan", "")),
            )
            out = json.dumps(entry, ensure_ascii=False)
            self._record_usage(est_in, max(1, len(out.split())))
            return out

        if task == "write_question_texts_batch":
            bahasa = str(context.get("bahasa", "id")).lower()
            items = context.get("items") or []
            out_items = []
            for it in items:
                entry = self._build_text_entry(
                    str(it.get("jawaban_utama", "")),
                    bahasa,
                    str(it.get("deskripsi_bahan", "")),
                    str(it.get("penjelasan_bahan", "")),
                )
                out_items.append({"urutan": int(it["urutan"]), **entry})
            out = json.dumps({"items": out_items}, ensure_ascii=False)
            self._record_usage(est_in, max(1, len(out.split())))
            return out

        if task == "repair_leaked_hints":
            bahasa = str(context.get("bahasa", "id")).lower()
            items = context.get("items") or []
            repaired = []
            for it in items:
                safe_hint = (
                    "A familiar phrase depicted through visual clues."
                    if bahasa == "en"
                    else "Istilah akrab dalam keseharian yang maknanya mudah dikenali."
                )
                repaired.append({"urutan": int(it["urutan"]), "petunjuk": safe_hint})
            out = json.dumps({"items": repaired}, ensure_ascii=False)
            self._record_usage(est_in, max(1, len(out.split())))
            return out

        if task == "suggest_icon_metadata":
            q = str(context.get("query", "benda")).strip().lower()
            presets = {
                "pizza": ("1f355", "pizza", "pizza", "potongan segitiga keemasan berlapis lelehan kuning dan bulatan merah", "a golden triangular wedge topped with melted yellow layer and red circles", ["makanan"]),
                "penguin": ("1f427", "penguin", "penguin", "hewan berbulu hitam putih berparuh oranye kecil", "a black and white flightless creature with a small orange beak", ["hewan"]),
                "bola": ("26bd", "bola", "soccer", "bulatan putih bermotif segi lima hitam simetris", "a white sphere patterned with black pentagons", ["olahraga"]),
                "kaktus": ("1f335", "kaktus", "cactus", "tanaman hijau tegak berlengan lengkung di kiri dan kanan", "a tall green desert plant with curved arms on each side", ["alam"]),
                "stroberi": ("1f353", "stroberi", "strawberry", "bentuk merah mengerucut berbintik kecil dengan mahkota daun hijau", "a red tapered berry dotted with tiny seeds and a green leafy crown", ["buah"]),
            }
            if q in presets:
                hx, nid, nen, d_id, d_en, tags = presets[q]
            else:
                clean = "".join(ch for ch in q if ch.isalpha()) or "objek"
                hx, nid, nen = "1f355", clean, clean
                d_id = "bentuk ilustrasi berwarna cerah dengan garis tepi rapi"
                d_en = "a brightly colored illustrated object with crisp outlines"
                tags = ["umum"]
            out = json.dumps(
                {
                    "kode_hex": hx,
                    "nama_id": nid,
                    "kata_utama": nid,
                    "nama_en": nen,
                    "ambigu": False,
                    "sinonim": [],
                    "deskripsi_netral": d_id,
                    "deskripsi_netral_en": d_en,
                    "tag": tags,
                },
                ensure_ascii=False,
            )
            self._record_usage(est_in, max(1, len(out.split())))
            return out

        if task == "generate_ai_icon_asset":
            q = str(context.get("query", "objek")).strip().lower()
            first_word = "".join(ch for ch in (q.split()[0] if q.split() else "objek") if ch.isalnum()) or "objek"
            clean_slug = "".join(ch for ch in q.replace(" ", "_") if ch.isalnum() or ch == "_").strip("_")[:24] or first_word
            if "ketupat" in q:
                svg = (
                    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 36">'
                    '<path fill="#5C913B" d="M18 3L31 16 18 29 5 16z"/>'
                    '<path fill="#77B255" d="M18 5L29 16 18 27 7 16z"/>'
                    '<path fill="#FFCC4D" d="M13 11l10 10-2 2-10-10zm10 0L13 21l-2-2 10-10z"/>'
                    '<path fill="#C6E5B3" opacity="0.45" d="M18 5l5.5 5.5-5.5 5.5-5.5-5.5z"/>'
                    '<path fill="#5C913B" d="M16 28h1.5v6H16zm2.5 0H20v6h-1.5z"/>'
                    "</svg>"
                )
            else:
                svg = (
                    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 36">'
                    '<circle cx="18" cy="18" r="14" fill="#E1E8ED"/>'
                    '<circle cx="18" cy="18" r="12" fill="#F4900C"/>'
                    '<ellipse cx="18" cy="19" rx="9.5" ry="8.5" fill="#FFAC33"/>'
                    '<ellipse cx="15" cy="14" rx="4" ry="2.5" fill="#FFD983" opacity="0.55"/>'
                    '<path d="M18 8l2.5 5.2 5.7.8-4.1 4 1 5.7-5.1-2.7-5.1 2.7 1-5.7-4.1-4 5.7-.8z" fill="#DD2E44"/>'
                    '<path d="M18 10.5l1.6 3.3 3.6.5-2.6 2.5.6 3.6-3.2-1.7-3.2 1.7.6-3.6-2.6-2.5 3.6-.5z" fill="#FFE8B6"/>'
                    "</svg>"
                )
            out = json.dumps(
                {
                    "kode_hex": f"ai_{clean_slug}",
                    "nama_id": first_word,
                    "kata_utama": first_word,
                    "nama_en": first_word,
                    "ambigu": False,
                    "sinonim": [],
                    "deskripsi_netral": "ilustrasi objek berlapis warna cerah harmonis dengan detail bayangan dan kilau rapi",
                    "deskripsi_netral_en": "a layered brightly colored vector illustration with clean shading and highlights",
                    "tag": ["ai-asset", "custom"],
                    "svg_content": svg,
                },
                ensure_ascii=False,
            )
            self._record_usage(est_in, max(1, len(out.split())))
            return out

        if task in ("suggest_icon_batch", "generate_ai_icon_asset_batch"):
            q = str(context.get("query", "")).strip()
            count = max(1, min(15, int(context.get("count", 5) or 5)))
            avoid_names = {str(n).strip().lower() for n in (context.get("avoid_names") or [])}
            avoid_hexes = {str(h).strip().lower() for h in (context.get("avoid_hexes") or [])}
            tokens = [t.strip().lower() for t in q.split(",") if t.strip()]
            is_svg_batch = task == "generate_ai_icon_asset_batch"

            random_pool = [
                ("1f34d", "nanas", "pineapple", "buah lonjong kuning bermotif belah ketupat dengan mahkota daun hijau", "yellow diamond-patterned fruit with green leafy crown", ["buah"]),
                ("1f951", "alpukat", "avocado", "buah hijau berbentuk pir terbelah dengan biji bulat cokelat di tengah", "halved green pear-shaped fruit with round brown pit", ["buah"]),
                ("1f95d", "kiwi", "kiwi", "potongan oval hijau terang berbiji hitam kecil melingkar", "bright green oval slice dotted with tiny black seeds", ["buah"]),
                ("1f965", "kelapa", "coconut", "bulatan cokelat berserat terbelah memperlihatkan daging putih", "brown fibrous sphere split open showing white flesh", ["buah"]),
                ("1f346", "terong", "eggplant", "benda lonjong ungu mengilap dengan kelopak hijau di ujung atas", "glossy purple oblong shape with green cap", ["sayur"]),
                ("1f955", "wortel", "carrot", "kerucut oranye berujung daun hijau rimbun di bagian atas", "orange tapered root topped with leafy green stems", ["sayur"]),
                ("1f33d", "jagung", "corn", "tongkol kuning berbiji rapat dibalut kelobot hijau terbuka", "yellow cob of kernels wrapped in parted green husks", ["sayur"]),
                ("1f966", "brokoli", "broccoli", "tangkai hijau tebal bermahkota kuntum hijau lebat di atasnya", "thick green stalk topped with dense green florets", ["sayur"]),
                ("1f9c5", "bawang", "onion", "umbi bulat berlapis cokelat keemasan dengan ujung runcing", "round golden-brown layered bulb with pointed tip", ["dapur"]),
                ("1f95e", "panekuk", "pancake", "tumpukan kue pipih kecokelatan disiram lelehan kuning dan mentega", "stack of golden flat cakes topped with syrup", ["makanan"]),
                ("1f96f", "bagel", "bagel", "roti cincin keemasan berlubang di tengah dengan taburan wijen", "golden ring-shaped bread sprinkled with seeds", ["makanan"]),
                ("1f968", "pretzel", "pretzel", "kue simpul kecokelatan berkilau dengan taburan butiran putih", "twisted golden baked knot dotted with white grains", ["makanan"]),
                ("1f950", "kroisan", "croissant", "kue bulan sabit keemasan berlapis lipatan renyah", "golden crescent pastry with flaky layers", ["makanan"]),
                ("1f370", "kue", "cake", "potongan segitiga berlapis krim putih dan buah merah di atas", "triangular layered slice with white cream and red topping", ["makanan"]),
                ("1f369", "donat", "donut", "kue cincin berlapis glasir merah muda bertabur meses warna-warni", "ring pastry coated in pink glaze with colorful sprinkles", ["makanan"]),
                ("1f36a", "biskuit", "cookie", "keping bulat cokelat keemasan bertabur bintik cokelat gelap", "round golden baked disc studded with dark chips", ["makanan"]),
                ("1f36b", "cokelat", "chocolate", "batang persegi cokelat tua terbagi petak rapi sebagian terbungkus", "dark brown segmented bar partially wrapped", ["makanan"]),
                ("1f36f", "madu", "honey", "guci kaca bening berisi cairan keemasan kental dan sendok kayu", "clear pot filled with thick golden liquid", ["makanan"]),
                ("1f9c0", "keju", "cheese", "potongan baji kuning berlubang bulat berbagai ukuran", "yellow wedge dotted with round holes", ["makanan"]),
                ("1f99c", "beo", "parrot", "burung berwarna merah cerah bersayap biru kuning dengan paruh lengkung", "bright red bird with blue-yellow wings and curved beak", ["hewan"]),
                ("1f989", "hantu", "owl", "burung malam cokelat bermata bulat besar dan paruh kecil", "brown nocturnal bird with large round eyes", ["hewan"]),
                ("1f9a9", "flamingo", "flamingo", "burung berkaki jenjang ramping berwarna merah muda cerah", "tall slender pink wading bird with curved neck", ["hewan"]),
                ("1f9a2", "angsa", "swan", "unggas putih berleher lengkung anggun dengan paruh oranye", "graceful white waterbird with curved neck", ["hewan"]),
                ("1f994", "landak", "hedgehog", "hewan kecil cokelat berduri rapat di punggung dan moncong mungil", "small brown creature covered in back spines", ["hewan"]),
                ("1f998", "kanguru", "kangaroo", "hewan cokelat bertelinga panjang berkaki belakang kuat dan kantung", "brown mammal with strong hind legs and pouch", ["hewan"]),
                ("1f98f", "badak", "rhino", "hewan besar abu-abu berkulit tebal dengan cula melengkung di hidung", "large grey thick-skinned animal with curved horn", ["hewan"]),
                ("1f992", "jerapah", "giraffe", "hewan tinggi kuning bercorak cokelat dengan leher sangat panjang", "tall yellow spotted creature with very long neck", ["hewan"]),
                ("1f993", "zebra", "zebra", "hewan berkaki empat bermotif garis hitam putih di seluruh tubuh", "four-legged animal striped black and white", ["hewan"]),
                ("1f42c", "lumba", "dolphin", "mamalia laut biru melengkung ramping dengan sirip punggung", "sleek curved blue sea mammal with dorsal fin", ["hewan"]),
                ("1f422", "penyu", "turtle", "hewan berkaki empat bercangkang hijau kubah bermotif segi enam", "four-legged creature with domed green patterned shell", ["hewan"]),
                ("1f980", "kepiting", "crab", "hewan laut merah pipih bercapit dua besar di kiri kanan", "flat red sea creature with two large pincers", ["hewan"]),
                ("1f99e", "lobster", "lobster", "hewan laut merah memanjang berantena panjang dan dua capit", "elongated red crustacean with antennae and claws", ["hewan"]),
                ("1f419", "gurita", "octopus", "hewan laut bulat merah muda berkaki delapan melengkung", "round pink sea creature with eight curling arms", ["hewan"]),
                ("1f98b", "kupu", "butterfly", "serangga bersayap lebar simetris biru oranye cerah", "symmetrical insect with broad blue-orange wings", ["hewan"]),
                ("1f41d", "lebah", "bee", "serangga kecil bergaris kuning hitam dengan sepasang sayap bening", "small yellow-black striped insect with translucent wings", ["hewan"]),
                ("1f41e", "kumbang", "ladybug", "serangga bulat merah berbintik hitam dengan kepala hitam kecil", "round red insect with black spots", ["hewan"]),
                ("1f3bb", "biola", "violin", "alat musik gesek kayu cokelat melengkung dengan empat senar", "curved brown wooden stringed instrument", ["musik"]),
                ("1f3ba", "terompet", "trumpet", "alat musik tiup logam kuning keemasan bercorong lebar", "shiny golden brass wind instrument with flared bell", ["musik"]),
                ("1f941", "drum", "drum", "tabung merah berlapis selaput putih atas dengan dua pemukul kayu", "red cylindrical percussion instrument with wooden sticks", ["musik"]),
                ("1f3b7", "saksofon", "saxophone", "alat musik tiup melengkung berwarna emas dengan tombol katup", "curved golden wind instrument with key valves", ["musik"]),
                ("1f3b8", "gitar", "guitar", "alat musik petik merah berbentuk angka delapan berleher panjang", "red figure-eight stringed instrument with long neck", ["musik"]),
                ("1f3b9", "piano", "piano", "jajaran tuts hitam putih berselang-seling rapi dalam kotak", "row of alternating black and white musical keys", ["musik"]),
                ("1f681", "helikopter", "helicopter", "kendaraan udara merah berkabin kaca dan baling-baling atas", "red aircraft with glass cockpit and overhead rotor", ["kendaraan"]),
                ("1f6f6", "kano", "canoe", "perahu ramping cokelat runcing di kedua ujung dengan dayung", "slender brown pointed boat with paddle", ["kendaraan"]),
                ("1f6f5", "skuter", "scooter", "kendaraan roda dua ramping berwarna merah dengan setang tegak", "red two-wheeled vehicle with upright handlebar", ["kendaraan"]),
                ("1f69c", "traktor", "tractor", "kendaraan hijau beroda belakang raksasa dan cerobong kecil", "green vehicle with huge rear wheels", ["kendaraan"]),
                ("1f691", "ambulans", "ambulance", "mobil putih berpalang merah dengan lampu sirene biru di atap", "white van with red emblem and blue roof light", ["kendaraan"]),
                ("1f682", "lokomotif", "locomotive", "kereta uap hitam merah berroda besi dan cerobong asap depan", "black and red steam engine with front smokestack", ["kendaraan"]),
                ("1f3d5", "kemah", "tent", "tenda segitiga oranye terang dengan pintu terbuka di padang", "bright orange triangular shelter pitched outdoors", ["alam"]),
                ("1f30b", "merapi", "volcano", "gunung kerucut gelap menyemburkan pijar oranye merah di puncak", "dark conical mountain erupting orange glow at peak", ["alam"]),
                ("1f3dd", "pulau", "island", "gundukan pasir kuning dikelilingi air biru dengan satu pohon palem", "sandy mound surrounded by blue water with palm tree", ["alam"]),
                ("1f308", "pelangi", "rainbow", "lengkungan tujuh pita warna cerah sejajar di udara", "arc of parallel bright colored bands", ["alam"]),
                ("1f9ed", "kompas", "compass", "cakram logam bulat berjarum penunjuk arah merah putih", "round metal dial with red and white pointer needle", ["alat"]),
                ("1f52d", "teleskop", "telescope", "tabung optik panjang di atas kaki tiga menghadap ke atas", "long optical tube mounted on tripod", ["alat"]),
                ("1f52c", "mikroskop", "microscope", "alat laboratorium berlengan lengkung, lensa, dan meja kaca", "curved laboratory optical instrument with stage", ["alat"]),
                ("1f9f2", "magnet", "magnet", "batang logam merah berbentuk huruf U dengan kedua ujung perak", "red U-shaped metal bar with silver tips", ["alat"]),
                ("1f511", "kunci", "key", "batang logam emas berkepala lingkaran dan gerigi di ujung", "golden metal shaft with round bow and notched bit", ["alat"]),
                ("1f512", "gembok", "lock", "kotak logam kuning dengan lengkungan besi tertutup di atasnya", "yellow metal block with closed steel shackle", ["alat"]),
                ("1f4a1", "lampu", "bulb", "kubah kaca kuning berpijar dengan pangkal ulir perak", "glowing yellow glass dome with silver screw base", ["alat"]),
                ("2693", "jangkar", "anchor", "besi biru berat berbentuk kait ganda dengan cincin di atas", "heavy blue iron double-hook with top ring", ["alat"]),
                ("ai_ketupat", "ketupat", "ketupat", "anyaman belah ketupat hijau kuning berjuntai pita di bawah", "green yellow woven diamond pouch with ribbons", ["budaya"]),
                ("ai_angklung", "angklung", "angklung", "rangkaian tabung bambu cokelat bertingkat dalam bingkai", "tiered brown bamboo tubes in wooden frame", ["musik"]),
                ("ai_wayang", "wayang", "puppet", "siluet tokoh tradisional berhias ukiran keemasan dengan tangkai", "ornate golden traditional silhouette figure on rod", ["budaya"]),
                ("ai_keris", "keris", "dagger", "bilah logam berkelok dengan gagang ukir kayu cokelat", "wavy metal blade with carved brown wooden hilt", ["budaya"]),
                ("ai_becak", "becak", "trishaw", "kendaraan kayuh beroda tiga dengan tudung kanopi lipat", "three-wheeled pedal carriage with folding canopy", ["kendaraan"]),
                ("ai_tumpeng", "tumpeng", "ricecone", "kerucut kuning di atas nampan bulat dikelilingi lauk warna-warni", "yellow cone on round platter surrounded by garnishes", ["makanan"]),
                ("ai_klepon", "klepon", "riceball", "bola hijau mungil bertabur parutan putih di atas daun hijau", "small green spheres coated with white flakes on leaf", ["makanan"]),
                ("ai_gamelan", "gamelan", "gamelan", "deretan bilah perunggu keemasan di atas kotak kayu berukir", "row of golden bronze bars on carved wooden box", ["musik"]),
                ("ai_kendang", "kendang", "handdrum", "tabung kayu cembung di tengah berikat tali kulit rapi", "tapered wooden drum laced with leather cords", ["musik"]),
                ("ai_suling", "suling", "flute", "pipa bambu ramping keemasan berderet lubang tiup sejajar", "slender golden bamboo pipe with aligned finger holes", ["musik"]),
                ("ai_sasando", "sasando", "sasando", "wadah daun lontar melengkung berjajar dawai halus di tengah", "curved palm leaf resonator with fine strings", ["musik"]),
                ("ai_caping", "caping", "conicalhat", "penutup kepala kerucut lebar dari anyaman bambu cokelat muda", "wide conical woven light brown hat", ["budaya"]),
                ("ai_bakul", "bakul", "basket", "wadah anyaman bundar bermulut lebar dengan bingkai kokoh", "round woven container with wide rim", ["alat"]),
                ("ai_cobek", "cobek", "mortar", "piringan batu kelabu cekung bersama penumbuk melengkung", "concave grey stone dish paired with curved pestle", ["dapur"]),
                ("ai_kendi", "kendi", "pitcher", "guci tanah liat cokelat kemerahan berleher ramping dan cerat", "reddish-brown clay jug with slender neck and spout", ["alat"]),
                ("ai_teratai", "teratai", "lotus", "kelopak merah muda berlapis mekar di atas lembaran daun bulat hijau", "layered pink petals blooming over round green pad", ["alam"]),
                ("ai_melati", "melati", "jasmine", "kuntum putih mungil berkelopak lima di antara daun hijau segar", "tiny white five-petal blooms among green leaves", ["alam"]),
                ("ai_anggrek", "anggrek", "orchid", "bunga ungu bercorak bintik di pusat kelopak simetris indah", "purple flower with speckled center and symmetric petals", ["alam"]),
                ("ai_komodo", "komodo", "komodo", "reptil besar cokelat keabu-abuan berekor panjang dan cakar kuat", "large greyish-brown reptile with long tail", ["hewan"]),
                ("ai_bekantan", "bekantan", "proboscis", "primata cokelat kemerahan berhidung panjang dan ekor panjang", "reddish-brown primate with distinctive long nose", ["hewan"]),
                ("ai_cendrawasih", "cendrawasih", "paradisebird", "burung hias berbulu kuning jingga panjang menjuntai anggun", "ornate bird with long flowing yellow-orange plumes", ["hewan"]),
                ("ai_jalak", "jalak", "starling", "burung putih bersih bermata biru cerah dan jambul tegak", "clean white bird with bright blue eye patch and crest", ["hewan"]),
                ("ai_serabi", "serabi", "pancakeid", "kue bundar tebal putih kecokelatan disiram kuah manis di mangkuk", "thick round white-brown cake served with sweet sauce", ["makanan"]),
                ("ai_lemper", "lemper", "ricewrap", "gulungan daun hijau memanjang terikat rapi di kedua ujung", "elongated green leaf roll pinned cleanly at both ends", ["makanan"]),
                ("ai_cendol", "cendol", "icedessert", "gelas tinggi berisi butiran hijau, santan putih, dan sirup cokelat", "tall glass of green droplets, white milk, and brown syrup", ["minuman"]),
                ("ai_martabak", "martabak", "martabak", "potongan kue tebal kecokelatan berisi cokelat keju di atas piring", "thick golden stuffed pastry wedges on plate", ["makanan"]),
                ("ai_bambu", "bambu", "bamboo", "batang hijau beruas-ruas tegak dengan beberapa helai daun runcing", "segmented upright green stalks with pointed leaves", ["alam"]),
                ("ai_rotan", "rotan", "rattan", "gulungan batang lentur keemasan tersusun melingkar rapi", "coiled flexible golden stems arranged neatly", ["alam"]),
                ("ai_pandan", "pandan", "pandan", "rumpun helai daun panjang hijau pekat berbentuk pita runcing", "cluster of long deep-green ribbon-like pointed leaves", ["alam"]),
                ("ai_lontar", "lontar", "palmscroll", "kumpulan bilah tipis keemasan terikat benang di tengah", "bundle of thin golden strips bound together at center", ["budaya"]),
                ("ai_rebana", "rebana", "tambourine", "bingkai bundar kayu cokelat berkeping logam kecil di sekeliling tepi", "round brown wooden frame ringed with small metal jingles", ["musik"]),
            ]

            def _make_svg(nid: str, idx: int) -> str:
                palettes = [
                    ("#5C913B", "#77B255", "#C6E5B3"),
                    ("#DD2E44", "#EA596E", "#FFCC4D"),
                    ("#3B88C3", "#55ACEE", "#BBDDF5"),
                    ("#F4900C", "#FFAC33", "#FFE8B6"),
                ]
                c1, c2, c3 = palettes[idx % len(palettes)]
                return (
                    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 36">'
                    f'<rect x="5" y="5" width="26" height="26" rx="8" fill="{c1}"/>'
                    f'<circle cx="18" cy="18" r="9.5" fill="{c2}"/>'
                    f'<ellipse cx="15.5" cy="14.5" rx="4" ry="2.5" fill="{c3}" opacity="0.7"/>'
                    f'<path d="M18 11l2.2 4.5 4.8.6-3.5 3.4.9 4.8-4.4-2.3-4.4 2.3.9-4.8-3.5-3.4 4.8-.6z" fill="#FFFFFF"/>'
                    "</svg>"
                )

            items = []
            if len(tokens) > 1:
                for idx, tok in enumerate(tokens):
                    clean = "".join(ch for ch in tok if ch.isalnum()) or f"objek{idx+1}"
                    if clean in avoid_names:
                        continue
                    pool_item = random_pool[idx % len(random_pool)]
                    hx = f"ai_{clean}" if is_svg_batch else pool_item[0]
                    if hx in avoid_hexes:
                        hx = f"ai_{clean}_{idx+1}"
                    entry: dict[str, Any] = {
                        "kode_hex": hx,
                        "nama_id": clean,
                        "kata_utama": clean,
                        "nama_en": clean,
                        "ambigu": False,
                        "sinonim": [],
                        "deskripsi_netral": "ilustrasi objek berwarna cerah harmonis dengan bentuk jelas dan rapi",
                        "deskripsi_netral_en": "brightly colored object illustration with clean balanced shape",
                        "tag": ["batch"],
                    }
                    if is_svg_batch:
                        entry["svg_content"] = _make_svg(clean, idx)
                    items.append(entry)
                    avoid_names.add(clean)
                    avoid_hexes.add(hx)
                    if len(items) >= count:
                        break
            else:
                for idx, (hx, nid, nen, d_id, d_en, tags) in enumerate(random_pool):
                    if nid in avoid_names or nen in avoid_names:
                        continue
                    chosen_hx = f"ai_{nid}" if is_svg_batch else hx
                    if chosen_hx in avoid_hexes:
                        continue
                    entry = {
                        "kode_hex": chosen_hx,
                        "nama_id": nid,
                        "kata_utama": nid,
                        "nama_en": nen,
                        "ambigu": False,
                        "sinonim": [],
                        "deskripsi_netral": d_id,
                        "deskripsi_netral_en": d_en,
                        "tag": tags,
                    }
                    if is_svg_batch:
                        entry["svg_content"] = _make_svg(nid, idx)
                    items.append(entry)
                    avoid_names.add(nid)
                    avoid_hexes.add(chosen_hx)
                    if len(items) >= count:
                        break
            out = json.dumps({"icons": items}, ensure_ascii=False)
            self._record_usage(est_in, max(1, len(out.split())))
            return out

        self._record_usage(est_in, 1)
        return "{}"
