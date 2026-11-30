# Generator Soal Main Yuk!

Alat bantu internal editor untuk membuat, memvalidasi, merender gambar kartu soal, menyunting, dan mengekspor soal untuk game **Main Yuk! Kuis Tebak Gambar**.

---

## Fitur Utama (Fase 1, 2 & 3)

- **Mesin Rebus & Validator Deterministik (Kode, bukan AI)**: penyusun rebus otomatis 3–4 sel (`solve_rebus`), 2 jenis sel (**Sel Ikon** polos / dengan balon coretan 1–3 huruf buang kemunculan pertama + **Sel Huruf** 1–3 huruf), kriteria soal tidak terlalu mudah (wajib minimal satu sel ikon bercoret diikuti sel huruf, larangan semua polos kecuali Mudah maks 1/kelompok, larangan ikon `ambigu` kecuali Sulit), penghitungan huruf & kata, deteksi duplikat, anti-kebocoran petunjuk & deskripsi netral 2×2, validasi varian, skor kesulitan baru (`(jumlah_sel-2)*3 + huruf_dicoret + huruf_ditambah + 2*ikon_ambigu + 2*(kata>3)`), serta pembagian komposisi paket termasuk aturan sisa (4, 7, 8).
- **Render Gambar Kartu Soal Otomatis (`980×780` PNG, Gaya Merah di Latar Krem 2×2)**: mengunduh & men-cache 126 SVG Twemoji (`assets/twemoji_cache/`), mewarnai ulang berdasarkan luminansi (`>0.93` → `#FFFFFF`, `>0.42` → `#D93A3C`, selain itu → `#9C1F26`, garis tepi `#6B2226` `stroke-width 0.32`), merasterisasi via `cairosvg` (fallback `resvg-py` di Windows), menata 3 atau 4 sel pada latar `#FDE5C9` (ikon `270 px`, balon coretan elips putih tepi `#8A8A8A` + coretan merah diagonal `#D93A3C` 6 px, sel huruf Poppins Bold `200 px`/`140 px` bergantian gaya putih & merah). Bila gabungan hasil sel tidak sama persis dengan jawaban, gambar tidak dibuat.
- **Integrasi LLM Fleksibel & Ringkasan Biaya**: `LLMProvider` mendukung `AnthropicProvider`, `MockLLMProvider` (tanpa API key), dan kerangka `GeminiProvider`, dilengkapi validasi skema JSON (retry maks 2x), rate limiting pada `/api/generate`, serta pencatatan jumlah token & estimasi biaya USD per job.
- **Antarmuka Editor Bahasa Indonesia (Next.js + Tailwind CSS)**: login JWT aman (cookie `HttpOnly`), Layar 1 (*Atur ketentuan*), Layar 2 (*Periksa draf* dengan pratinjau PNG, tombol *Ganti warna latar*, *Unduh PNG*, edit inline, penyusun rebus manual, dan ekspor JSON/CSV/ZIP), Layar 3 (*Pengaturan & katalog ikon*), dan halaman *Atribusi Twemoji (CC-BY 4.0)*.
- **Adapter Web Admin**: `FileAdminClient` (bawaan, baca CSV & tulis JSON/CSV) dan kerangka `HttpAdminClient` siap dilengkapi setelah dokumentasi API web admin tersedia.

---

## Struktur Proyek

```text
.
├── .env.example                # Contoh konfigurasi environment backend
├── ATTRIBUTION                 # Berkas atribusi Twemoji (CC-BY 4.0) & Poppins (OFL)
├── ATTRIBUTION.md              # Versi Markdown atribusi
├── nixpacks.toml               # Konfigurasi deploy Railway (termasuk libcairo2)
├── pytest.ini
├── README.md
├── assets/
│   ├── fonts/Poppins-Bold.ttf  # Font Poppins Bold untuk renderer kartu soal
│   └── twemoji_cache/          # Cache lokal 125 SVG Twemoji
├── docs/
│   ├── acceptance_export/      # Contoh ekspor 5 soal tes penerimaan (JSON, CSV, ZIP, 5 PNG)
│   └── screenshots/            # Tangkapan layar tiga layar utama
├── backend/
│   ├── app.py                  # Flask factory, logging, dan global JSON error handlers
│   ├── config.py
│   ├── Procfile
│   ├── requirements.txt
│   ├── core/                   # normalizer, rebus_rules, rebus_solver, difficulty,
│   │                           # text_builder, validator, image_renderer, rate_limiter
│   ├── models/                 # users, packages, existing_questions, icons,
│   │                           # generation_jobs, drafts, settings
│   ├── routes/                 # REST API (/api/auth, /api/packages, /api/generate,
│   │                           # /api/jobs, /api/drafts, /api/icons, /api/existing-questions, /api/settings)
│   ├── scripts/                # fetch_assets.py, generate_acceptance_samples.py
│   ├── seeds/                  # seed_db.py & icons_seed.py (125 ikon)
│   ├── services/               # llm/ (Anthropic, Mock, Gemini) & admin/ (File, HTTP)
│   └── tests/                  # Suite tes pytest (44 tes)
└── frontend/
    ├── .env.example
    ├── vercel.json             # Konfigurasi deploy Vercel
    ├── package.json
    ├── scripts/e2e_mock_flow.mjs
    └── src/
        ├── app/                # /login, /, /jobs, /jobs/[id], /settings, /attribution, /api/*
        ├── components/         # AppShell, GenerateForm, DraftCard, ValidatorBadge,
        │                       # RebusCardPreview, ManualRebusEditor, IconCatalogManager
        └── lib/
```

---

## Cara Menjalankan Frontend dan Backend Bersama

### 1. Backend Flask (Terminal 1)

```powershell
Copy-Item .env.example .env
pip install -r backend/requirements.txt

# (Opsional bila assets belum ada) unduh Poppins-Bold.ttf & pre-cache 125 SVG Twemoji:
python -m backend.scripts.fetch_assets

# Buat tabel & seed awal (admin, paket "Tebak Peribahasa Populer", 125 ikon, pengaturan)
python -m backend.seeds.seed_db

# Jalankan server API di http://127.0.0.1:5000
python -m backend.app
```

Akun login bawaan (atur ulang lewat `.env`): `admin` / `admin123`.

### 2. Frontend Next.js (Terminal 2)

```powershell
cd frontend
Copy-Item .env.example .env.local
npm install
npm run dev
```

Buka `http://localhost:3000`.

---

## Cara Menjalankan Pengujian

1. **Backend (`pytest`)** — dari root proyek:
   ```powershell
   python -m pytest
   ```
2. **Frontend Komponen (`vitest`)** — dari folder `frontend/`:
   ```powershell
   cd frontend
   npm test
   ```
3. **Frontend Production Build** — dari folder `frontend/`:
   ```powershell
   cd frontend
   npm run build
   ```
4. **End-to-End Mock Flow** (pastikan backend `:5000` & frontend `:3000` berjalan):
   ```powershell
   cd frontend
   npm run test:e2e
   ```
5. **Regenerasi Contoh Ekspor 5 Soal Tes Penerimaan**:
   ```powershell
   python -m backend.scripts.generate_acceptance_samples
   ```

---

## Variabel Environment Utama

### Backend (`.env`)

| Variabel | Default | Keterangan |
|---|---|---|
| `DATABASE_URL` | `sqlite:///main_yuk.db` | SQLite lokal atau MySQL (`mysql+pymysql://user:pass@host:3306/db?charset=utf8mb4`) |
| `JWT_SECRET_KEY` | *(wajib di produksi)* | Kunci penandatanganan JWT (minimal 32 byte) |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | `admin` / `admin123` | Akun admin awal yang dibuat oleh `seed_db.py` |
| `LLM_PROVIDER` | `mock` | Pilihan: `mock`, `anthropic`, `gemini` |
| `ANTHROPIC_API_KEY` / `ANTHROPIC_MODEL` | *(kosong)* | API key & model Anthropic Claude |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | *(kosong)* | API key & model Google Gemini (kerangka) |
| `ADMIN_CLIENT` | `file` | Adapter web admin: `file` atau `http` |
| `ADMIN_API_BASE_URL` / `ADMIN_API_TOKEN` | *(kosong)* | Kredensial untuk `HttpAdminClient` |
| `GENERATE_RATE_LIMIT_MAX` | `10` | Maks permintaan `POST /api/generate` per jendela waktu |
| `GENERATE_RATE_LIMIT_WINDOW_SECONDS` | `60` | Durasi jendela batas laju (detik) |
| `LOG_LEVEL` | `INFO` | Tingkat log server (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |

### Frontend (`frontend/.env.local`)

| Variabel | Default | Keterangan |
|---|---|---|
| `BACKEND_API_URL` | `http://127.0.0.1:5000` | URL backend Flask untuk Next.js server-side proxy |
| `COOKIE_SECURE` | `false` | Setel `true` pada deployment HTTPS (Vercel) |

---

## Panduan Singkat Deploy

- **Backend (Railway)**: hubungkan repositori, gunakan `nixpacks.toml` (otomatis memasang `libcairo2` untuk `cairosvg`), atur `DATABASE_URL` MySQL, `JWT_SECRET_KEY`, `LLM_PROVIDER=anthropic`, dan `ANTHROPIC_API_KEY`.
- **Frontend (Vercel)**: setel Root Directory ke `frontend`, isi environment variable `BACKEND_API_URL` ke domain backend Railway dan `COOKIE_SECURE=true`.

---

## Asumsi & Informasi yang Masih Dibutuhkan untuk `HttpAdminClient`

Karena dokumentasi API web admin yang sudah ada belum diberikan, `HttpAdminClient` (`backend/services/admin/http_client.py`) tetap berupa kerangka tanpa mengarang endpoint. Informasi yang dibutuhkan untuk melengkapinya:
1. Base URL API web admin dan mekanisme autentikasi (Bearer token, API key header, atau sesi/CSRF).
2. Endpoint & format respons daftar paket (`get_packages`).
3. Endpoint & format respons daftar soal eksisting (`get_existing_questions`) termasuk paginasi.
4. Endpoint pembuatan soal (`create_question`) serta mekanisme unggah PNG (`multipart/form-data` atau endpoint media terpisah).
5. Nama field pasti formulir web admin dan nilai enum kesulitan yang diterima (mis. apakah `"Sangat sulit"` dipakai).
6. Format error untuk kasus duplikat/validasi di web admin.
