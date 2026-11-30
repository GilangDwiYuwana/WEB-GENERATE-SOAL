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
    draft_id = gen_id.get_json()["job"]["drafts"][0]["id"]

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
        assert answers == ["BUNGA KAMBOJA", "KUCING BURUK"]
        for d in job.drafts:
            assert d.gambar_status == "otomatis"
            assert 3 <= len(d.rebus) <= 4
            assert d.validasi["bisa_disetujui"] is True


