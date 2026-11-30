/**
 * Tes End-to-End sederhana (melalui Next.js API Route Handlers + Cookie HttpOnly -> Flask Backend mode mock):
 * Alur: login -> ambil paket -> generate -> edit inline + validasi ulang -> setujui -> ekspor JSON & CSV.
 *
 * Prasyarat: Backend Flask berjalan (default http://127.0.0.1:5000, LLM_PROVIDER=mock)
 * dan Frontend Next.js berjalan (default http://127.0.0.1:3000).
 */

import assert from "node:assert/strict";

const FRONTEND_URL = (process.env.FRONTEND_URL || "http://127.0.0.1:3000").replace(
  /\/+$/,
  ""
);
const ADMIN_USERNAME = process.env.ADMIN_USERNAME || "admin";
const ADMIN_PASSWORD = process.env.ADMIN_PASSWORD || "admin123";

async function main() {
  console.log(`[E2E] Menjalankan uji alur di ${FRONTEND_URL} ...`);

  // 1. Login melalui Next.js session endpoint dan ambil cookie HttpOnly
  const loginRes = await fetch(`${FRONTEND_URL}/api/session/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      username: ADMIN_USERNAME,
      password: ADMIN_PASSWORD,
    }),
  });
  assert.equal(loginRes.status, 200, "Login harus mengembalikan HTTP 200");
  const setCookie = loginRes.headers.get("set-cookie") || "";
  assert.ok(
    setCookie.includes("main_yuk_jwt=") && setCookie.toLowerCase().includes("httponly"),
    "Cookie JWT harus bertipe HttpOnly"
  );
  const cookieHeader = setCookie.split(";")[0];
  console.log("[E2E] 1. Login JWT (HttpOnly cookie) OK");

  const authHeaders = {
    Cookie: cookieHeader,
    "Content-Type": "application/json",
  };

  // 2. Ambil daftar paket lewat proxy Next.js
  const pkgRes = await fetch(`${FRONTEND_URL}/api/backend/packages`, {
    headers: authHeaders,
  });
  assert.equal(pkgRes.status, 200, "GET /api/backend/packages harus HTTP 200");
  const pkgData = await pkgRes.json();
  assert.ok(pkgData.packages.length >= 1, "Minimal 1 paket seed tersedia");
  const pkg = pkgData.packages[0];
  console.log(`[E2E] 2. Paket ditemukan: ${pkg.nama}`);

  // 3. Generate 4 soal (aturan sisa: 4 Mudah) memakai mode mock
  const genRes = await fetch(`${FRONTEND_URL}/api/backend/generate`, {
    method: "POST",
    headers: authHeaders,
    body: JSON.stringify({
      paket_id: pkg.id,
      tema: "Peribahasa Uji E2E",
      jumlah: 4,
      catatan: "Tes E2E otomatis",
      bahasa: "id",
    }),
  });
  assert.equal(genRes.status, 201, "POST /api/backend/generate harus HTTP 201");
  const genData = await genRes.json();
  const jobId = genData.job.id;
  const firstDraft = genData.job.drafts[0];
  assert.equal(genData.job.drafts.length, 4, "Harus menghasilkan 4 draf");
  console.log(`[E2E] 3. Generate OK (Job #${jobId}, 4 draf)`);

  // 4. Edit inline draf pertama (validasi ulang oleh backend)
  const editRes = await fetch(
    `${FRONTEND_URL}/api/backend/drafts/${firstDraft.id}`,
    {
      method: "PATCH",
      headers: authHeaders,
      body: JSON.stringify({
        petunjuk: "Ungkapan populer yang bermakna mendalam dalam kehidupan sehari-hari.",
      }),
    }
  );
  assert.equal(editRes.status, 200, "PATCH draft harus HTTP 200");
  const editData = await editRes.json();
  assert.equal(editData.draft.validasi.status, "lolos", "Draf hasil edit harus lolos validasi");
  console.log(`[E2E] 4. Edit & validasi ulang OK (Draft #${firstDraft.id})`);

  // 5. Setujui draf
  const approveRes = await fetch(
    `${FRONTEND_URL}/api/backend/drafts/${firstDraft.id}/approve`,
    {
      method: "POST",
      headers: authHeaders,
    }
  );
  assert.equal(approveRes.status, 200, "Approve draft harus HTTP 200");
  const approveData = await approveRes.json();
  assert.equal(approveData.draft.status, "disetujui");
  console.log("[E2E] 5. Setujui draf OK");

  // 6. Ekspor JSON & CSV (hanya yang disetujui)
  const expJsonRes = await fetch(
    `${FRONTEND_URL}/api/backend/jobs/${jobId}/export?format=json`,
    { headers: { Cookie: cookieHeader } }
  );
  assert.equal(expJsonRes.status, 200, "Ekspor JSON harus HTTP 200");
  const exportedJson = await expJsonRes.json();
  assert.equal(exportedJson.length, 1, "Ekspor hanya berisi 1 soal yang disetujui");
  assert.equal(exportedJson[0].jawaban_utama, firstDraft.jawaban_utama);

  const expCsvRes = await fetch(
    `${FRONTEND_URL}/api/backend/jobs/${jobId}/export?format=csv`,
    { headers: { Cookie: cookieHeader } }
  );
  assert.equal(expCsvRes.status, 200, "Ekspor CSV harus HTTP 200");
  const exportedCsv = await expCsvRes.text();
  assert.ok(
    exportedCsv.includes("jawaban_utama") && exportedCsv.includes(firstDraft.jawaban_utama),
    "Ekspor CSV harus memuat header dan jawaban yang disetujui"
  );
  console.log("[E2E] 6. Ekspor JSON & CSV OK");

  console.log("[E2E] SEMUA LANGKAH ALUR END-TO-END LULUS!");
}

main().catch((err) => {
  console.error("[E2E] GAGAL:", err);
  process.exit(1);
});
