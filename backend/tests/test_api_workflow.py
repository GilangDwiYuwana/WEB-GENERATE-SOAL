"""Tes end-to-end REST API (auth, packages, generate, edit, approve, reject, regenerate, export, import)."""

from __future__ import annotations

import csv
import io
import json


def test_protected_endpoints_require_jwt(client):
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/packages").status_code == 401
    assert client.post("/api/generate", json={}).status_code == 401


def test_seed_package_and_icons_via_api(client, auth_headers):
    resp = client.get("/api/packages", headers=auth_headers)
    assert resp.status_code == 200
    packages = resp.get_json()["packages"]
    assert len(packages) >= 1

    pkg = packages[0]
    assert pkg["nama"] == "Tebak Peribahasa Populer"
    assert pkg["jumlah_soal"] == 10
    assert pkg["komposisi"] == {"Mudah": 4, "Sedang": 4, "Sulit": 2}
    assert pkg["batas_huruf"] == 17
    assert pkg["kata_min"] == 2
    assert pkg["kata_maks"] == 4
    assert pkg["bahasa_konten"] == "id"

    resp_detail = client.get(f"/api/packages/{pkg['id']}", headers=auth_headers)
    assert resp_detail.status_code == 200
    assert resp_detail.get_json()["nama"] == "Tebak Peribahasa Populer"

    resp_icons = client.get("/api/icons", headers=auth_headers)
    assert resp_icons.status_code == 200
    assert resp_icons.get_json()["total"] >= 110


def test_full_generate_review_approve_export_and_send_workflow(client, auth_headers):
    pkg_id = client.get("/api/packages", headers=auth_headers).get_json()["packages"][0]["id"]

    # 1. Impor soal eksisting lewat CSV terlebih dahulu
    csv_payload = "jawaban,paket_id,sumber\nANGIN LALU,1,admin\n"
    imp_resp = client.post(
        "/api/existing-questions/import",
        headers=auth_headers,
        data={"file": (io.BytesIO(csv_payload.encode("utf-8")), "existing.csv")},
        content_type="multipart/form-data",
    )
    assert imp_resp.status_code == 200
    assert imp_resp.get_json()["diimpor"] == 1

    # 2. Generate 10 soal (memakai MockLLMProvider)
    gen_resp = client.post(
        "/api/generate",
        headers=auth_headers,
        json={
            "paket_id": pkg_id,
            "tema": "Peribahasa Nusantara",
            "jumlah": 10,
            "catatan": "Hindari istilah sulit",
            "bahasa": "id",
        },
    )
    assert gen_resp.status_code == 201
    gen_data = gen_resp.get_json()
    job = gen_data["job"]
    drafts = job["drafts"]
    assert len(drafts) == 10
    assert gen_data["ringkasan"]["target_komposisi"] == {"Mudah": 4, "Sedang": 4, "Sulit": 2}
    assert gen_data["ringkasan"]["komposisi_draf"]["terpenuhi"] is True

    # Pastikan jawaban eksisting "ANGIN LALU" tidak muncul
    assert all(d["jawaban_utama"] != "ANGIN LALU" for d in drafts)

    # 3. Cek GET /api/jobs/{id} dan GET /api/drafts?job_id=...
    assert client.get(f"/api/jobs/{job['id']}", headers=auth_headers).status_code == 200
    list_drafts_resp = client.get(f"/api/drafts?job_id={job['id']}", headers=auth_headers)
    assert list_drafts_resp.status_code == 200
    assert len(list_drafts_resp.get_json()["drafts"]) == 10

    # 4. Uji blokir persetujuan bila soal gagal validasi (buat petunjuk bocor lewat PATCH)
    first_valid = next(d for d in drafts if d["validasi"].get("bisa_disetujui"))
    leaked_word = first_valid["jawaban_utama"].split()[0]
    patch_fail = client.patch(
        f"/api/drafts/{first_valid['id']}",
        headers=auth_headers,
        json={"petunjuk": f"Ini petunjuk yang menyebut {leaked_word} secara langsung."},
    )
    assert patch_fail.status_code == 200
    assert patch_fail.get_json()["draft"]["validasi"]["bocor"] is True
    assert patch_fail.get_json()["draft"]["validasi"]["bisa_disetujui"] is False

    approve_blocked = client.post(
        f"/api/drafts/{first_valid['id']}/approve", headers=auth_headers
    )
    assert approve_blocked.status_code == 400

    # 5. Perbaiki petunjuk dan tambahkan varian yang valid -> setujui berhasil
    patch_fix = client.patch(
        f"/api/drafts/{first_valid['id']}",
        headers=auth_headers,
        json={
            "petunjuk": "Ungkapan kiasan populer tentang sikap manusia dalam kehidupan.",
            "varian_jawaban": [first_valid["jawaban_utama"].replace(" ", "-")],
        },
    )
    assert patch_fix.status_code == 200
    assert patch_fix.get_json()["draft"]["validasi"]["status"] == "lolos"

    approve_ok = client.post(
        f"/api/drafts/{first_valid['id']}/approve", headers=auth_headers
    )
    assert approve_ok.status_code == 200
    assert approve_ok.get_json()["draft"]["status"] == "disetujui"

    # 6. Uji reject dan regenerate pada draf lain
    second_draft = next(d for d in drafts if d["id"] != first_valid["id"])
    rej_resp = client.post(f"/api/drafts/{second_draft['id']}/reject", headers=auth_headers)
    assert rej_resp.status_code == 200
    assert rej_resp.get_json()["draft"]["status"] == "ditolak"

    regen_resp = client.post(
        f"/api/drafts/{second_draft['id']}/regenerate",
        headers=auth_headers,
        json={"catatan": "Ganti ide baru"},
    )
    assert regen_resp.status_code == 200
    assert regen_resp.get_json()["draft"]["status"] == "draf"

    # 7. Ekspor JSON & CSV (hanya yang disetujui = 1 soal)
    exp_json_resp = client.get(
        f"/api/jobs/{job['id']}/export?format=json", headers=auth_headers
    )
    assert exp_json_resp.status_code == 200
    exported_json = json.loads(exp_json_resp.data.decode("utf-8"))
    assert len(exported_json) == 1
    item = exported_json[0]
    assert set(item.keys()) == {
        "jawaban_utama",
        "deskripsi_visual",
        "kesulitan",
        "varian_jawaban",
        "petunjuk",
        "penjelasan",
        "gambar",
        "rebus",
        "validasi",
    }
    assert set(item["validasi"].keys()) == {"huruf", "kata", "duplikat", "bocor"}

    exp_csv_resp = client.get(
        f"/api/jobs/{job['id']}/export?format=csv", headers=auth_headers
    )
    assert exp_csv_resp.status_code == 200
    csv_rows = list(csv.DictReader(io.StringIO(exp_csv_resp.data.decode("utf-8"))))
    assert len(csv_rows) == 1
    assert csv_rows[0]["jawaban_utama"] == first_valid["jawaban_utama"]

    # 8. Kirim ke web admin (FileAdminClient)
    send_resp = client.post(
        f"/api/jobs/{job['id']}/send-to-admin", headers=auth_headers
    )
    assert send_resp.status_code == 200
    send_data = send_resp.get_json()
    assert send_data["status"] == "berhasil"
    assert send_data["hasil_admin"]["terkirim"] == 1
    assert send_data["ditambahkan_ke_existing"] == 1


def test_icons_and_settings_crud(client, auth_headers):
    # Tambah ikon baru
    create_resp = client.post(
        "/api/icons",
        headers=auth_headers,
        json={
            "kode_hex": "1f9e9",
            "nama_id": "teka",
            "sinonim": ["keping"],
            "nama_en": "puzzle",
            "deskripsi_netral": "kepingan hijau saling berkait dengan lekukan bulat",
            "deskripsi_netral_en": "an interlocking green curved piece",
            "tag": ["benda"],
        },
    )
    assert create_resp.status_code == 201
    assert create_resp.get_json()["kode_hex"] == "1f9e9"

    # Baca & ubah pengaturan
    get_s = client.get("/api/settings", headers=auth_headers)
    assert get_s.status_code == 200
    assert get_s.get_json()["settings"]["mode_netral"] is True

    patch_s = client.patch(
        "/api/settings",
        headers=auth_headers,
        json={"mode_netral": False},
    )
    assert patch_s.status_code == 200
    assert patch_s.get_json()["settings"]["mode_netral"] is False


def test_english_rebus_marks_manual_image_and_manual_rebus_edit(client, auth_headers):
    # Buat paket English Rebus
    pkg_resp = client.post(
        "/api/packages",
        headers=auth_headers,
        json={
            "nama": "English Rebus Populer",
            "jumlah_soal": 4,
            "komposisi": {"Mudah": 4, "Sedang": 4, "Sulit": 2},
            "batas_huruf": 20,
            "kata_min": 2,
            "kata_maks": 5,
            "bahasa_konten": "en",
        },
    )
    assert pkg_resp.status_code == 201
    en_pkg_id = pkg_resp.get_json()["id"]

    gen_resp = client.post(
        "/api/generate",
        headers=auth_headers,
        json={
            "paket_id": en_pkg_id,
            "tema": "Common Idioms",
            "jumlah": 4,
            "bahasa": "en",
        },
    )
    assert gen_resp.status_code == 201
    data = gen_resp.get_json()
    assert data["ringkasan"]["target_komposisi"] == {"Mudah": 4, "Sedang": 0, "Sulit": 0}
    for d in data["job"]["drafts"]:
        assert d["gambar_status"] == "otomatis"
        assert 3 <= len(d["rebus"]) <= 4
        assert d["gambar_path"]
        assert d["validasi"]["bisa_disetujui"] is True
        img_resp = client.get(f"/api/drafts/{d['id']}/image", headers=auth_headers)
        assert img_resp.status_code == 200
        assert img_resp.mimetype == "image/png"

    # Uji penyusunan rebus manual + auto_build_texts lewat PATCH
    id_pkg = client.get("/api/packages", headers=auth_headers).get_json()["packages"][0]["id"]
    gen_id = client.post(
        "/api/generate",
        headers=auth_headers,
        json={"paket_id": id_pkg, "tema": "Peribahasa", "jumlah": 2, "bahasa": "id"},
    )
    assert gen_id.status_code == 201
    drafts_id = gen_id.get_json()["job"]["drafts"]
    draft_id = next(
        (d["id"] for d in drafts_id if d["jawaban_utama"] == "BUNGA KAMBOJA"),
        drafts_id[0]["id"],
    )

    icons = client.get("/api/icons", headers=auth_headers).get_json()["icons"]
    by_hex = {ic["kode_hex"]: ic["id"] for ic in icons}

    patch_manual = client.patch(
        f"/api/drafts/{draft_id}",
        headers=auth_headers,
        json={
            "jawaban_utama": "BUNGA KAMBOJA",
            "petunjuk": "Tanaman hias harum berkelopak putih kekuningan di taman.",
            "rebus": [
                {"tipe": "ikon", "kode_hex": "1f338", "kata": "BUNGA", "coret": None},
                {"tipe": "ikon", "kode_hex": "1f410", "kata": "KAMBING", "coret": "ING"},
                {"tipe": "huruf", "teks": "OJA"},
            ],
            "auto_build_texts": True,
        },
    )
    assert patch_manual.status_code == 200
    updated = patch_manual.get_json()["draft"]
    assert updated["validasi"]["status"] == "lolos"
    assert "Digabung: BUNGA KAMBOJA." in updated["penjelasan"]
    assert "balon ucapan berisi huruf ING yang dicoret" in updated["deskripsi_visual"]


def test_12_seed_packages_and_volume_20_questions_2_chapters(client, auth_headers):
    packages = client.get("/api/packages", headers=auth_headers).get_json()["packages"]
    assert len(packages) == 12
    langs = {p["bahasa_konten"] for p in packages}
    assert langs == {"id", "en", "min"}

    # Uji generate 1 Volume = 20 soal (2 bab x 10 soal)
    id_pkg = next(p for p in packages if p["nama"] == "Tebak Peribahasa Populer")
    gen_resp = client.post(
        "/api/generate",
        headers=auth_headers,
        json={
            "paket_id": id_pkg["id"],
            "tema": "Peribahasa Nusantara",
            "nama_volume": "Vol. 5",
            "jumlah": 20,
            "jumlah_bab": 2,
            "bahasa": "id",
        },
    )
    assert gen_resp.status_code == 201
    data = gen_resp.get_json()
    job = data["job"]
    assert job["nama_volume"] == "Vol. 5"
    assert job["jumlah_bab"] == 2
    assert len(job["drafts"]) == 20

    bab1 = [d for d in job["drafts"] if d["bab"] == 1]
    bab2 = [d for d in job["drafts"] if d["bab"] == 2]
    assert len(bab1) == 10
    assert len(bab2) == 10

    # Setiap bab terpetakan tepat 4 Mudah / 4 Sedang / 2 Sulit
    for bab_drafts in (bab1, bab2):
        counts = {"Mudah": 0, "Sedang": 0, "Sulit": 0}
        for d in bab_drafts:
            counts[d["kesulitan"]] += 1
        assert counts == {"Mudah": 4, "Sedang": 4, "Sulit": 2}

    # Mode batch hanya membutuhkan 3 panggilan LLM (1 propose + 2 batch teks) untuk 20 soal
    assert job["llm_usage"]["calls"] == 3

    # Uji bahasa Minangkabau
    min_pkg = next(p for p in packages if p["bahasa_konten"] == "min")
    min_resp = client.post(
        "/api/generate",
        headers=auth_headers,
        json={
            "paket_id": min_pkg["id"],
            "tema": "Kata Sehari-hari",
            "jumlah": 4,
            "jumlah_bab": 1,
            "bahasa": "min",
        },
    )
    assert min_resp.status_code == 201
    assert len(min_resp.get_json()["job"]["drafts"]) == 4


def test_generator_filters_overlength_and_unsolvable_llm_candidates(app):
    import json
    from backend.models import Package
    from backend.services.generator_service import generate_job_with_drafts
    from backend.services.llm.base import LLMProvider

    class NoisyLLM(LLMProvider):
        provider_name = "gemini"
        model_name = "fake-gemini"

        def _complete_json(self, system_prompt, user_prompt, context):
            task = context.get("task")
            if task == "propose_answers":
                return json.dumps(
                    {
                        "soal": [
                            # 22 huruf (> 17) — harus ditolak otomatis
                            {"jawaban_utama": "MENGADU DOMBA KAWAN SENDIRI", "usulan_kesulitan": "Sulit"},
                            # 1 kata (< kata_min=2) — harus ditolak otomatis
                            {"jawaban_utama": "BUNGA", "usulan_kesulitan": "Mudah"},
                            # Tidak bisa disusun rebus dari katalog ikon — harus ditolak otomatis
                            {"jawaban_utama": "QZXW VBNM", "usulan_kesulitan": "Sedang"},
                            # Valid & solvable
                            {"jawaban_utama": "BUNGA KAMBOJA", "usulan_kesulitan": "Sedang"},
                            {"jawaban_utama": "KUCING BURUK", "usulan_kesulitan": "Mudah"},
                        ]
                    }
                )
            if task == "write_question_texts_batch":
                items = context.get("items") or []
                return json.dumps(
                    {
                        "items": [
                            {
                                "urutan": it["urutan"],
                                "petunjuk": "Petunjuk singkat tanpa membocorkan jawaban utama.",
                                "penjelasan": it.get("penjelasan_bahan") or "Penjelasan.",
                                "deskripsi_visual": it.get("deskripsi_bahan") or "Deskripsi.",
                            }
                            for it in items
                        ]
                    }
                )
            return json.dumps(
                {
                    "petunjuk": "Petunjuk singkat tanpa membocorkan jawaban utama.",
                    "penjelasan": context.get("penjelasan_bahan") or "Penjelasan.",
                    "deskripsi_visual": context.get("deskripsi_bahan") or "Deskripsi.",
                }
            )

    with app.app_context():
        pkg = Package.query.filter_by(bahasa_konten="id").first()
        job, _summary = generate_job_with_drafts(
            package=pkg,
            tema="Uji Penyaringan",
            jumlah=2,
            catatan="",
            bahasa="id",
            komposisi_override=None,
            llm=NoisyLLM(),
            jumlah_bab=1,
            nama_volume="Vol. Filter",
        )
        answers = [d.jawaban_utama for d in job.drafts]
        assert set(answers) == {"BUNGA KAMBOJA", "KUCING BURUK"}
        # Urutan terurut dari skor terendah ke tertinggi (#1 = KUCING BURUK, #2 = BUNGA KAMBOJA)
        assert [d.urutan for d in sorted(job.drafts, key=lambda x: x.urutan)] == [1, 2]
        for d in job.drafts:
            assert d.gambar_status == "otomatis"
            assert 3 <= len(d.rebus) <= 4
            assert d.validasi["bisa_disetujui"] is True


def test_vania_features_auto_volume_level_order_move_mix_and_icon_gen(client, auth_headers):
    # 1. Auto-lanjut nomor Volume dari seri eksisting
    pkgs = client.get("/api/packages", headers=auth_headers).get_json()["packages"]
    en_pkg = next(p for p in pkgs if p["nama"] == "English - Beginner")
    assert en_pkg["latest_volume"] == 37
    assert en_pkg["next_volume"] == "Vol. 38"

    id_pkg = next(p for p in pkgs if p["nama"] == "Tebak Peribahasa Populer")
    assert id_pkg["next_volume"] == "Vol. 5"

    # 2. Tema opsional + urutan level Mudah -> Sedang -> Sulit dengan tanda #1..#10 per Bab
    gen_resp = client.post(
        "/api/generate",
        headers=auth_headers,
        json={
            "paket_id": id_pkg["id"],
            "tema": "",
            "nama_volume": "Vol. 5",
            "jumlah": 20,
            "jumlah_bab": 2,
            "bahasa": "mix",
            "gaya_warna_ikon": "natural",
        },
    )
    assert gen_resp.status_code == 201
    job = gen_resp.get_json()["job"]
    assert job["tema"] == id_pkg["nama"]

    # Setelah Vol. 5 dibuat, paket otomatis melanjutkan ke Vol. 6
    pkg_after = client.get(f"/api/packages/{id_pkg['id']}", headers=auth_headers).get_json()
    assert pkg_after["next_volume"] == "Vol. 6"

    # Cek penomoran #1..#10 per bab & urutan level Mudah -> Sedang -> Sulit
    rank = {"Mudah": 0, "Sedang": 1, "Sulit": 2}
    for bab_num in (1, 2):
        bab_drafts = sorted(
            [d for d in job["drafts"] if d["bab"] == bab_num],
            key=lambda x: x["urutan"],
        )
        assert [d["urutan"] for d in bab_drafts] == list(range(1, 11))
        levels = [rank[d["kesulitan"]] for d in bab_drafts]
        assert levels == sorted(levels)
        # Cek mode campuran: minimal 1 ikon EN & 1 ikon ID dalam 1 gambar soal
        first_langs = {
            c.get("bahasa_ikon")
            for c in bab_drafts[0]["rebus"]
            if c.get("tipe") == "ikon"
        }
        assert first_langs == {"id", "en"}

    # 3. Fitur pindah soal (naik/turun & pindah bab)
    bab1 = sorted(
        [d for d in job["drafts"] if d["bab"] == 1], key=lambda x: x["urutan"]
    )
    first_id, second_id = bab1[0]["id"], bab1[1]["id"]
    move_down = client.post(
        f"/api/drafts/{first_id}/move",
        headers=auth_headers,
        json={"direction": "down"},
    )
    assert move_down.status_code == 200
    assert move_down.get_json()["draft"]["urutan"] == 2

    move_bab = client.post(
        f"/api/drafts/{second_id}/move",
        headers=auth_headers,
        json={"target_bab": 2},
    )
    assert move_bab.status_code == 200
    assert move_bab.get_json()["draft"]["bab"] == 2

    # 4. Generate Ikon otomatis + unggah SVG custom
    gen_icon = client.post(
        "/api/icons/generate",
        headers=auth_headers,
        json={"query": "pizza"},
    )
    assert gen_icon.status_code == 200
    sugg = gen_icon.get_json()["suggestion"]
    assert sugg["kode_hex"] == "1f355"
    assert sugg["nama_id"] == "pizza"

    custom_create = client.post(
        "/api/icons",
        headers=auth_headers,
        json={
            "kode_hex": "custom_bintang_uji",
            "nama_id": "bintang_uji",
            "kata_utama": "bintang",
            "nama_en": "star",
            "deskripsi_netral": "bentuk bersudut lima berwarna kuning cerah",
            "svg_content": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 36"><circle cx="18" cy="18" r="14" fill="#FFD43B"/></svg>',
        },
    )
    assert custom_create.status_code == 201
    svg_resp = client.get("/api/icons/custom_bintang_uji/svg", headers=auth_headers)
    assert svg_resp.status_code == 200
    assert b"#FFD43B" in svg_resp.data
    # Bersihkan berkas SVG uji agar tidak mengotori cache proyek
    from pathlib import Path
    test_svg = Path(client.application.config["TWEMOJI_CACHE_DIR"]) / "custom_bintang_uji.svg"
    if test_svg.exists():
        test_svg.unlink()


def test_unique_icons_across_volume_no_repetition(app):
    import json
    from backend.models import Package
    from backend.services.generator_service import generate_job_with_drafts
    from backend.services.llm.base import LLMProvider

    # 20 frasa Indonesia beragam agar setiap soal dapat disusun tanpa pengulangan kode_hex
    diverse_phrases = [
        "BUNGA KAMBOJA",
        "KUCING BURUK",
        "NASI BUBUR",
        "MATA HARI",
        "BUAH TANGAN",
        "KAKI SERIBU",
        "BATU KARANG",
        "BULAN MADU",
        "DAUN SIRIH",
        "ROTI BAKAR",
        "API UNGGUN",
        "IKAN MAS",
        "KUDA NIL",
        "ULAR NAGA",
        "RUMAH SAKIT",
        "BUKU TULIS",
        "PINTU MASUK",
        "KAPAL SELAM",
        "KUNCI PINTU",
        "TOPI MIRING",
        "BAJU BARU",
        "SEPATU RODA",
        "PISANG GORENG",
        "MANGGA MUDA",
        "AYAM GORENG",
        "SAPI PERAH",
        "BEBEK BAKAR",
        "SINGA LAUT",
        "GAJAH MADA",
        "KATAK HIJAU",
        "POHON BERINGIN",
        "AWAN MENDUNG",
        "BINTANG JATUH",
        "GUNUNG MERAPI",
        "PALU HAKIM",
        "PISAU DAPUR",
        "LILIN MALAM",
        "CINCIN EMAS",
        "KURSI TAMU",
        "TANGGA NADA",
    ]

    class DiverseLLM(LLMProvider):
        provider_name = "gemini"
        model_name = "fake-gemini-diverse"

        def _complete_json(self, system_prompt, user_prompt, context):
            task = context.get("task")
            if task == "propose_answers":
                return json.dumps(
                    {
                        "soal": [
                            {"jawaban_utama": p, "usulan_kesulitan": "Mudah"}
                            for p in diverse_phrases
                        ]
                    }
                )
            if task == "write_question_texts_batch":
                items = context.get("items") or []
                return json.dumps(
                    {
                        "items": [
                            {
                                "urutan": it["urutan"],
                                "petunjuk": "Petunjuk singkat tanpa membocorkan jawaban utama.",
                                "penjelasan": it.get("penjelasan_bahan") or "Penjelasan.",
                                "deskripsi_visual": it.get("deskripsi_bahan") or "Deskripsi.",
                            }
                            for it in items
                        ]
                    }
                )
            return json.dumps(
                {
                    "petunjuk": "Petunjuk singkat tanpa membocorkan jawaban utama.",
                    "penjelasan": context.get("penjelasan_bahan") or "Penjelasan.",
                    "deskripsi_visual": context.get("deskripsi_bahan") or "Deskripsi.",
                }
            )

    with app.app_context():
        pkg = Package.query.filter_by(bahasa_konten="id").first()
        job, _ = generate_job_with_drafts(
            package=pkg,
            tema="Uji Unik 20 Soal",
            jumlah=20,
            catatan="",
            bahasa="id",
            komposisi_override=None,
            llm=DiverseLLM(),
            jumlah_bab=2,
            nama_volume="Vol. 99",
        )
        assert len(job.drafts) == 20
        all_hexes: list[str] = []
        for d in job.drafts:
            assert 3 <= len(d.rebus) <= 4
            for c in d.rebus:
                if c.get("tipe") == "ikon":
                    all_hexes.append(c["kode_hex"])
        # Tidak boleh ada satupun ikon (kode_hex) yang terulang di seluruh 20 soal
        assert len(all_hexes) == len(set(all_hexes)), (
            f"Ditemukan ikon berulang: total={len(all_hexes)}, unik={len(set(all_hexes))}"
        )


def test_generate_persists_program_game_and_gaya_komposisi(client, auth_headers):
    pkg_id = client.get("/api/packages", headers=auth_headers).get_json()["packages"][0]["id"]

    bad_program = client.post(
        "/api/generate",
        headers=auth_headers,
        json={"paket_id": pkg_id, "jumlah": 3, "program_game": "tidak_valid"},
    )
    assert bad_program.status_code == 400

    bad_style = client.post(
        "/api/generate",
        headers=auth_headers,
        json={"paket_id": pkg_id, "jumlah": 3, "gaya_komposisi": "tidak_valid"},
    )
    assert bad_style.status_code == 400

    resp = client.post(
        "/api/generate",
        headers=auth_headers,
        json={
            "paket_id": pkg_id,
            "tema": "Tantangan Harian",
            "jumlah": 3,
            "bahasa": "id",
            "program_game": "daily_challenge",
            "gaya_komposisi": "simbol_visual",
        },
    )
    assert resp.status_code == 201
    job = resp.get_json()["job"]
    assert job["program_game"] == "daily_challenge"
    assert job["gaya_komposisi"] == "simbol_visual"

    detail = client.get(f"/api/jobs/{job['id']}", headers=auth_headers).get_json()["job"]
    assert detail["program_game"] == "daily_challenge"
    assert detail["gaya_komposisi"] == "simbol_visual"


def test_satu_full_gambar_settings_limit_and_ai_svg_icons(client, auth_headers):
    pkg_id = client.get("/api/packages", headers=auth_headers).get_json()["packages"][0]["id"]

    # 1. Pengaturan model Gemini & toggle tanpa limit
    patch_set = client.patch(
        "/api/settings",
        headers=auth_headers,
        json={"rate_limit_enabled": False, "gemini_model": "gemini-2.5-flash"},
    )
    assert patch_set.status_code == 200
    settings_data = patch_set.get_json()["settings"]
    assert settings_data["rate_limit_enabled"] is False
    assert settings_data["gemini_model"] == "gemini-2.5-flash"

    # 2. Generate soal gaya 'satu_gambar' + custom komposisi Semua Sulit
    gen_resp = client.post(
        "/api/generate",
        headers=auth_headers,
        json={
            "paket_id": pkg_id,
            "tema": "Satu Gambar Penuh",
            "jumlah": 3,
            "jumlah_bab": 1,
            "bahasa": "id",
            "gaya_komposisi": "satu_gambar",
            "komposisi": {"Mudah": 0, "Sedang": 0, "Sulit": 3},
        },
    )
    assert gen_resp.status_code == 201
    job = gen_resp.get_json()["job"]
    assert job["gaya_komposisi"] == "satu_gambar"
    assert len(job["drafts"]) == 3
    for d in job["drafts"]:
        assert d["kesulitan"] == "Sulit"
        if d["rebus"]:
            assert len(d["rebus"]) == 1
            assert d["rebus"][0]["tipe"] == "ikon"

    # 3. Generate aset SVG AI & batch ikon
    svg_resp = client.post(
        "/api/icons/generate",
        headers=auth_headers,
        json={"query": "ketupat", "mode": "ai_svg"},
    )
    assert svg_resp.status_code == 200
    svg_data = svg_resp.get_json()
    assert svg_data["svg_cached"] is True
    assert "<svg" in svg_data["suggestion"]["svg_content"].lower()

    batch_resp = client.post(
        "/api/icons/generate-batch",
        headers=auth_headers,
        json={"query": "ketupat_batch, angklung_batch", "count": 2, "use_ai_svg": True},
    )
    assert batch_resp.status_code == 201
    assert batch_resp.get_json()["created_count"] == 2


def test_icon_custom_prompt_svg_and_50_random_non_duplicate_batch(client, auth_headers):
    # 1. Input custom bebas pada Generate Aset SVG AI
    custom_resp = client.post(
        "/api/icons/generate",
        headers=auth_headers,
        json={
            "query": "ketupat hijau dengan anyaman rapi dan pita kuning",
            "mode": "ai_svg",
        },
    )
    assert custom_resp.status_code == 200
    suggestion = custom_resp.get_json()["suggestion"]
    assert suggestion["kode_hex"].startswith("ai_")
    assert suggestion["kata_utama"] == "ketupat"
    assert "<svg" in suggestion["svg_content"].lower()
    assert 'viewBox="0 0 512 512"' in suggestion["svg_content"]

    # 2. Generate 50 gambar random baru sekaligus dan pastikan semua belum ada di katalog
    before_icons = client.get("/api/icons", headers=auth_headers).get_json()["icons"]
    before_names = {ic["nama_id"] for ic in before_icons}

    rand_resp = client.post(
        "/api/icons/generate-batch",
        headers=auth_headers,
        json={"query": "", "count": 50, "use_ai_svg": True},
    )
    assert rand_resp.status_code == 201
    rand_data = rand_resp.get_json()
    assert rand_data["created_count"] == 50
    assert len(set(rand_data["created"])) == 50
    assert all(name not in before_names for name in rand_data["created"])

    # 3. Panggilan batch ulang tidak boleh menduplikasi ikon yang sudah ada
    dup_check_resp = client.post(
        "/api/icons/generate-batch",
        headers=auth_headers,
        json={"query": "", "count": 50, "use_ai_svg": True},
    )
    assert dup_check_resp.status_code == 201
    dup_names = set(dup_check_resp.get_json()["created"])
    assert dup_names.isdisjoint(set(rand_data["created"]))


def test_usage_endpoint_compare_models_and_cartoon_svg_sanitization(app, client, auth_headers):
    from backend.services.llm.base import _sanitize_svg_vector
    from backend.services.usage_service import record_llm_usage_summary

    # 1. Cek GET /api/usage awal
    u0 = client.get("/api/usage", headers=auth_headers)
    assert u0.status_code == 200
    u0_data = u0.get_json()
    assert u0_data["token_budget"] == 1000000
    assert u0_data["total_terpakai"] == 0

    # 2. Simulasikan catatan pemakaian Gemini ke tabel llm_usage -> sisa_token berkurang
    with app.app_context():
        record_llm_usage_summary(
            {
                "provider": "gemini",
                "model": "gemini-3.1-flash-lite",
                "input_tokens": 300,
                "output_tokens": 150,
                "total_tokens": 450,
                "duration_ms": 820,
            }
        )
    u1 = client.get("/api/usage", headers=auth_headers).get_json()
    assert u1["total_terpakai"] == 450
    assert u1["sisa_token"] == 1000000 - 450
    assert u1["last_call"]["total_tokens"] == 450
    assert u1["last_call"]["duration_ms"] == 820

    # 3. Generate biasa menyertakan token_usage (Mock -> tokens_na=True, tidak menambah total_terpakai)
    pkg_id = client.get("/api/packages", headers=auth_headers).get_json()["packages"][0]["id"]
    gen_resp = client.post(
        "/api/generate",
        headers=auth_headers,
        json={"paket_id": pkg_id, "tema": "Uji Usage", "jumlah": 3, "bahasa": "id"},
    )
    assert gen_resp.status_code == 201
    gen_data = gen_resp.get_json()
    assert "token_usage" in gen_data
    assert gen_data["token_usage"]["total_terpakai"] == 450
    assert gen_data["token_usage"]["last_call"]["tokens_na"] is True

    # 4. Bandingkan Model: 1 model error (tanpa API key) tidak menghentikan model mock
    cmp_resp = client.post(
        "/api/generate/compare",
        headers=auth_headers,
        json={
            "models": ["claude-sonnet-4-20250514", "mock"],
            "paket_id": pkg_id,
            "tema": "Uji Banding",
            "jumlah": 20,
            "jumlah_bab": 2,
            "bahasa": "id",
        },
    )
    assert cmp_resp.status_code == 200
    cmp_data = cmp_resp.get_json()
    assert len(cmp_data["results"]) == 2
    err_res = cmp_data["results"][0]
    ok_res = cmp_data["results"][1]
    assert err_res["status"] == "error"
    assert err_res["error"]
    assert ok_res["status"] == "sukses"
    assert ok_res["jumlah_soal"] == 20
    assert ok_res["struktur_lolos"] is True

    # 5. Tugas C: kartun animasi 2D viewBox 512x512 & sanitasi SVG ketat
    ketupat_resp = client.post(
        "/api/icons/generate",
        headers=auth_headers,
        json={
            "query": "ketupat",
            "arahan": "hijau cerah pita kuning senyum ramah anak",
            "mode": "ai_svg",
        },
    )
    assert ketupat_resp.status_code == 200
    ketupat_svg = ketupat_resp.get_json()["suggestion"]["svg_content"]
    assert 'viewBox="0 0 512 512"' in ketupat_svg
    assert "<linearGradient" in ketupat_svg

    dirty = (
        '<svg viewBox="0 0 512 512" onload="alert(1)">'
        "<script>alert(1)</script>"
        "<foreignObject><div>x</div></foreignObject>"
        '<image href="https://evil.test/x.png"/>'
        '<a xlink:href="https://evil.test"><circle cx="10" cy="10" r="5" onclick="x()"/></a>'
        '<defs><linearGradient id="g1"><stop offset="0%" stop-color="#fff"/></linearGradient></defs>'
        '<path d="M10 10 L50 50" fill="url(#g1)" stroke="#000" stroke-width="4"/>'
        "</svg>"
    )
    cleaned = _sanitize_svg_vector(dirty, default_viewbox="0 0 512 512")
    assert "<script" not in cleaned.lower()
    assert "foreignobject" not in cleaned.lower()
    assert "<image" not in cleaned.lower()
    assert "onload" not in cleaned.lower()
    assert "onclick" not in cleaned.lower()
    assert "evil.test" not in cleaned.lower()
    assert "<linearGradient" in cleaned
    assert "<path" in cleaned








