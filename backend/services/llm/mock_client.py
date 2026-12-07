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
    {"jawaban_utama": "MANGGA MUDA", "petunjuk": "Buah tropis rasa asam segar yang sering diolah menjadi rujak.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "MADU ASLI", "petunjuk": "Pemanis alami kental keemasan yang dihasilkan koloni lebah.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "TOPI MERAH", "petunjuk": "Penutup kepala berwarna menyala yang melindungi wajah dari terik.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "LAMPU TAMAN", "petunjuk": "Sumber cahaya luar ruang yang menerangi jalan setapak malam hari.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "KURSI KAYU", "petunjuk": "Tempat duduk klasik yang dirangkai oleh perajin mebel.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "GAJAH DUDUK", "petunjuk": "Hewan darat raksasa berbelalai yang beristirahat tenang di tanah.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "IKAN BAKAR", "petunjuk": "Hidangan laut berbumbu kecap yang dipanggang di atas bara.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "KATAK LOMPAT", "petunjuk": "Amfibi hijau yang melenting cepat dari satu daun ke tepi kolam.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "KELAPA MUDA", "petunjuk": "Buah tropis berair jernih menyegarkan dengan daging lembut.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "GITAR KLASIK", "petunjuk": "Alat musik petik berdawai nilon bersuara hangat dan lembut.", "usulan_kesulitan": "Sulit"},
    {"jawaban_utama": "CINCIN EMAS", "petunjuk": "Perhiasan melingkar berkilau yang disematkan di jari manis.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "ISTANA PASIR", "petunjuk": "Bangunan tiruan megah yang dibentuk anak-anak di tepi pantai.", "usulan_kesulitan": "Sulit"},
    {"jawaban_utama": "BINTANG TIMUR", "petunjuk": "Cahaya terang yang tampak menjelang fajar di ufuk sebelah sana.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "MAWAR MERAH", "petunjuk": "Kuntum harum berduri yang sering melambangkan kasih sayang.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "POHON RINDANG", "petunjuk": "Tumbuhan besar berdaun lebat yang memberi keteduhan di siang hari.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "SEPEDA MINI", "petunjuk": "Kendaraan kayuh roda dua berukuran ringkas untuk anak.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "ROKET KERTAS", "petunjuk": "Mainan lipatan anak yang diluncurkan melesat melintasi halaman.", "usulan_kesulitan": "Sulit"},
    {"jawaban_utama": "GEMBOK EMAS", "petunjuk": "Pengunci besi berkilau kuning yang menjaga kotak berharga.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "TENDA KEMAH", "petunjuk": "Hunian kain sementara yang didirikan di alam terbuka saat berlibur.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "PIALA DUNIA", "petunjuk": "Trofi kejuaraan akbar antarnegara yang diperebutkan empat tahun sekali.", "usulan_kesulitan": "Sulit"},
    {"jawaban_utama": "NANAS MADU", "petunjuk": "Buah bersisik berjambul hijau dengan rasa manis menyegarkan.", "usulan_kesulitan": "Mudah"},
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
    {"jawaban_utama": "HONEY BEE", "petunjuk": "A striped flying pollinator gathering sweet nectar in meadows.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "STAR LIGHT", "petunjuk": "Tiny distant beams twinkling softly across a clear night sky.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "SHELL FISH", "petunjuk": "An ocean creature protected by a hard outer casing on the seabed.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "CHAIN SAW", "petunjuk": "A motorized cutting tool with linked teeth for trimming timber.", "usulan_kesulitan": "Sulit"},
    {"jawaban_utama": "TREE HOUSE", "petunjuk": "A cozy wooden hideout built high among sturdy garden branches.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "ROCK STAR", "petunjuk": "A famous stage musician cheered wildly by huge concert crowds.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "CASTLE GATE", "petunjuk": "A heavy arched entrance guarding a stone medieval fortress.", "usulan_kesulitan": "Sulit"},
    {"jawaban_utama": "BOAT HOUSE", "petunjuk": "A lakeside shed built over water to shelter small wooden vessels.", "usulan_kesulitan": "Sedang"},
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

    def _complete_text(
        self, system_prompt: str, user_prompt: str, context: dict[str, Any]
    ) -> str:
        return self._complete_json(system_prompt, user_prompt, context)

    def _complete_json(
        self, system_prompt: str, user_prompt: str, context: dict[str, Any]
    ) -> str:
        est_in = max(1, len((system_prompt + user_prompt).split()))
        task = context.get("task")
        self._tokens_na = True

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
            if "ketupat" in q:
                svg = (
                    '<svg viewBox="0 0 512 512" xmlns="http://www.w3.org/2000/svg">'
                    "<defs>"
                    '<linearGradient id="kpGrad1" x1="0%" y1="0%" x2="100%" y2="100%">'
                    '<stop offset="0%" stop-color="#8CE05A"/><stop offset="100%" stop-color="#489828"/>'
                    "</linearGradient>"
                    '<linearGradient id="kpGrad2" x1="0%" y1="0%" x2="0%" y2="100%">'
                    '<stop offset="0%" stop-color="#FFE46B"/><stop offset="100%" stop-color="#F29F1D"/>'
                    "</linearGradient>"
                    '<linearGradient id="kpShade" x1="0%" y1="0%" x2="100%" y2="100%">'
                    '<stop offset="0%" stop-color="#6AC43E"/><stop offset="100%" stop-color="#387D1D"/>'
                    "</linearGradient>"
                    "</defs>"
                    '<ellipse cx="256" cy="456" rx="118" ry="20" fill="#1F3B15" opacity="0.18"/>'
                    '<path d="M236 58 C236 32 276 32 276 58" fill="none" stroke="#2D5A1B" stroke-width="4" stroke-linecap="round"/>'
                    '<path d="M228 386 Q216 430 198 446" fill="none" stroke="#2D5A1B" stroke-width="4" stroke-linecap="round"/>'
                    '<path d="M284 386 Q296 430 314 446" fill="none" stroke="#2D5A1B" stroke-width="4" stroke-linecap="round"/>'
                    '<path d="M256 64 L416 224 Q428 236 416 248 L256 408 Q244 420 232 408 L96 248 Q84 236 96 224 L256 64 Z" fill="url(#kpGrad1)" stroke="#234D14" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"/>'
                    '<polygon points="256,88 320,152 256,216 192,152" fill="url(#kpGrad2)" stroke="#234D14" stroke-width="4" stroke-linejoin="round"/>'
                    '<polygon points="192,152 256,216 192,280 128,216" fill="url(#kpShade)" stroke="#234D14" stroke-width="4" stroke-linejoin="round"/>'
                    '<polygon points="320,152 384,216 320,280 256,216" fill="url(#kpShade)" stroke="#234D14" stroke-width="4" stroke-linejoin="round"/>'
                    '<polygon points="256,216 320,280 256,344 192,280" fill="url(#kpGrad2)" stroke="#234D14" stroke-width="4" stroke-linejoin="round"/>'
                    '<polygon points="256,112 292,148 256,184 220,148" fill="#FFF3A8" opacity="0.45"/>'
                    '<ellipse cx="222" cy="144" rx="22" ry="11" transform="rotate(-35 222 144)" fill="#FFFFFF" opacity="0.45"/>'
                    '<circle cx="228" cy="236" r="10" fill="#234D14"/>'
                    '<circle cx="284" cy="236" r="10" fill="#234D14"/>'
                    '<circle cx="225" cy="233" r="3.5" fill="#FFFFFF"/>'
                    '<circle cx="281" cy="233" r="3.5" fill="#FFFFFF"/>'
                    '<path d="M240 256 Q256 272 272 256" fill="none" stroke="#234D14" stroke-width="4" stroke-linecap="round"/>'
                    '<ellipse cx="212" cy="252" rx="12" ry="7" fill="#FF7B89" opacity="0.6"/>'
                    '<ellipse cx="300" cy="252" rx="12" ry="7" fill="#FF7B89" opacity="0.6"/>'
                    "</svg>"
                )
            else:
                svg = (
                    '<svg viewBox="0 0 512 512" xmlns="http://www.w3.org/2000/svg">'
                    "<defs>"
                    '<linearGradient id="objBody" x1="0%" y1="0%" x2="100%" y2="100%">'
                    '<stop offset="0%" stop-color="#FFD452"/><stop offset="100%" stop-color="#F27D16"/>'
                    "</linearGradient>"
                    '<linearGradient id="objAccent" x1="0%" y1="0%" x2="0%" y2="100%">'
                    '<stop offset="0%" stop-color="#FF6B7F"/><stop offset="100%" stop-color="#D92B4B"/>'
                    "</linearGradient>"
                    "</defs>"
                    '<ellipse cx="256" cy="452" rx="130" ry="22" fill="#2B1B12" opacity="0.16"/>'
                    '<rect x="96" y="96" width="320" height="320" rx="88" fill="url(#objBody)" stroke="#7A3408" stroke-width="4" stroke-linejoin="round"/>'
                    '<circle cx="256" cy="256" r="118" fill="#FFF3C4" stroke="#7A3408" stroke-width="4"/>'
                    '<circle cx="256" cy="256" r="92" fill="url(#objAccent)" stroke="#7A3408" stroke-width="4"/>'
                    '<path d="M256 176 L280 226 L334 234 L295 272 L304 326 L256 300 L208 326 L217 272 L178 234 L232 226 Z" fill="#FFE873" stroke="#7A3408" stroke-width="4" stroke-linejoin="round"/>'
                    '<ellipse cx="176" cy="148" rx="44" ry="20" transform="rotate(-25 176 148)" fill="#FFFFFF" opacity="0.45"/>'
                    '<ellipse cx="212" cy="204" rx="22" ry="10" transform="rotate(-30 212 204)" fill="#FFFFFF" opacity="0.35"/>'
                    '<circle cx="152" cy="164" r="10" fill="#FFFFFF" opacity="0.5"/>'
                    '<circle cx="364" cy="348" r="14" fill="#FFFFFF" opacity="0.25"/>'
                    '<circle cx="232" cy="254" r="8" fill="#542206"/>'
                    '<circle cx="280" cy="254" r="8" fill="#542206"/>'
                    '<circle cx="230" cy="251" r="3" fill="#FFFFFF"/>'
                    '<circle cx="278" cy="251" r="3" fill="#FFFFFF"/>'
                    '<path d="M242 272 Q256 286 270 272" fill="none" stroke="#542206" stroke-width="4" stroke-linecap="round"/>'
                    '<path d="M132 372 Q256 410 380 372" fill="none" stroke="#C9590C" stroke-width="4" stroke-linecap="round" opacity="0.55"/>'
                    "</svg>"
                )
            self._record_usage(est_in, max(1, len(svg.split())), duration_ms=12, tokens_na=True)
            return svg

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
