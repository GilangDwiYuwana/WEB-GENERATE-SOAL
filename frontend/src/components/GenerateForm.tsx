"use client";

import React, { useEffect, useMemo, useState } from "react";
import { AlertCircle, BookOpen, Loader2, RotateCcw, Sparkles } from "lucide-react";
import { computeClientComposition } from "@/lib/composition";
import type { PackageItem } from "@/lib/types";

export interface GenerateFormValues {
  paket_id: number;
  tema: string;
  nama_volume: string;
  jumlah: number;
  jumlah_bab: number;
  catatan: string;
  bahasa: string;
  komposisi: Record<string, number>;
}

interface GenerateFormProps {
  packages: PackageItem[];
  submitting: boolean;
  error: string | null;
  onSubmit: (values: GenerateFormValues) => Promise<void>;
}

const LANGUAGE_LABELS: Record<string, string> = {
  id: "Indonesia",
  en: "English",
  min: "Minangkabau",
};

export function GenerateForm({
  packages,
  submitting,
  error,
  onSubmit,
}: GenerateFormProps) {
  const [filterBahasa, setFilterBahasa] = useState<string>("semua");
  const [selectedPkgId, setSelectedPkgId] = useState<number>(
    packages[0]?.id ?? 0
  );
  const [namaVolume, setNamaVolume] = useState("Vol. 1");
  const [tema, setTema] = useState(packages[0]?.nama || "Peribahasa Nusantara");
  const [jumlahBab, setJumlahBab] = useState<number>(2);
  const [jumlah, setJumlah] = useState<number>(
    (packages[0]?.jumlah_soal ?? 10) * 2
  );
  const [catatan, setCatatan] = useState("");
  const [bahasa, setBahasa] = useState<string>(
    packages[0]?.bahasa_konten ?? "id"
  );
  const [komposisi, setKomposisi] = useState<Record<string, number>>(() =>
    packages[0]
      ? computeClientComposition(
          (packages[0].jumlah_soal ?? 10) * 2,
          packages[0].komposisi,
          packages[0].kesulitan_diizinkan
        )
      : { Mudah: 8, Sedang: 8, Sulit: 4 }
  );
  const [validationError, setValidationError] = useState<string | null>(null);

  const filteredPackages = useMemo(() => {
    if (filterBahasa === "semua") return packages;
    return packages.filter((p) => p.bahasa_konten === filterBahasa);
  }, [packages, filterBahasa]);

  const selectedPkg = useMemo(
    () =>
      filteredPackages.find((p) => p.id === selectedPkgId) ||
      filteredPackages[0] ||
      null,
    [filteredPackages, selectedPkgId]
  );

  // Sinkronisasi saat daftar paket atau filter bahasa berubah
  useEffect(() => {
    if (
      filteredPackages.length > 0 &&
      !filteredPackages.some((p) => p.id === selectedPkgId)
    ) {
      const first = filteredPackages[0];
      const nextTotal = (first.jumlah_soal || 10) * jumlahBab;
      setSelectedPkgId(first.id);
      setBahasa(first.bahasa_konten);
      setTema(first.nama);
      setJumlah(nextTotal);
      setKomposisi(
        computeClientComposition(
          nextTotal,
          first.komposisi,
          first.kesulitan_diizinkan
        )
      );
    }
  }, [filteredPackages, selectedPkgId, jumlahBab]);

  function handlePackageChange(nextId: number) {
    setSelectedPkgId(nextId);
    const pkg = packages.find((p) => p.id === nextId);
    if (pkg) {
      const nextTotal = (pkg.jumlah_soal || 10) * jumlahBab;
      setJumlah(nextTotal);
      setBahasa(pkg.bahasa_konten);
      setTema(pkg.nama);
      setKomposisi(
        computeClientComposition(
          nextTotal,
          pkg.komposisi,
          pkg.kesulitan_diizinkan
        )
      );
    }
  }

  function handleBabChange(nextBab: number) {
    const safeBab = Math.max(1, Math.min(5, nextBab || 1));
    setJumlahBab(safeBab);
    const perBab = selectedPkg?.jumlah_soal || 10;
    const nextTotal = Math.min(50, perBab * safeBab);
    setJumlah(nextTotal);
    if (selectedPkg) {
      setKomposisi(
        computeClientComposition(
          nextTotal,
          selectedPkg.komposisi,
          selectedPkg.kesulitan_diizinkan
        )
      );
    }
  }

  function handleJumlahChange(nextJumlah: number) {
    const safe = Number.isNaN(nextJumlah)
      ? 1
      : Math.max(1, Math.min(50, nextJumlah));
    setJumlah(safe);
    if (selectedPkg) {
      setKomposisi(
        computeClientComposition(
          safe,
          selectedPkg.komposisi,
          selectedPkg.kesulitan_diizinkan
        )
      );
    }
  }

  function handleResetComposition() {
    if (!selectedPkg) return;
    setKomposisi(
      computeClientComposition(
        jumlah,
        selectedPkg.komposisi,
        selectedPkg.kesulitan_diizinkan
      )
    );
  }

  const totalKomposisi = Object.values(komposisi).reduce(
    (sum, n) => sum + Math.max(0, Number(n || 0)),
    0
  );
  const compositionMismatch = totalKomposisi !== jumlah;

  async function handleFormSubmit(e: React.FormEvent) {
    e.preventDefault();
    setValidationError(null);

    if (!selectedPkg) {
      setValidationError("Silakan pilih paket terlebih dahulu.");
      return;
    }
    if (!tema.trim()) {
      setValidationError("Tema soal wajib diisi.");
      return;
    }
    if (compositionMismatch) {
      setValidationError(
        `Total komposisi kesulitan (${totalKomposisi}) harus sama dengan jumlah soal (${jumlah}).`
      );
      return;
    }

    await onSubmit({
      paket_id: selectedPkg.id,
      tema: tema.trim(),
      nama_volume: namaVolume.trim(),
      jumlah,
      jumlah_bab: jumlahBab,
      catatan: catatan.trim(),
      bahasa,
      komposisi,
    });
  }

  const combinedError = validationError || error;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
      {/* Form kiri */}
      <form
        onSubmit={handleFormSubmit}
        className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-5"
        aria-busy={submitting}
      >
        <div>
          <h1 className="text-xl font-bold text-brand-navy">
            Atur Ketentuan Pembuatan Soal
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Standar 1 Volume terdiri dari <strong>2 Bab × 10 soal = 20 soal</strong>{" "}
            (masing-masing bab: 4 Mudah, 4 Sedang, 2 Sulit).
          </p>
        </div>

        {combinedError && (
          <div
            role="alert"
            className="flex items-start gap-2.5 rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-900"
          >
            <AlertCircle
              className="h-5 w-5 shrink-0 mt-0.5 text-rose-700"
              aria-hidden="true"
            />
            <span>{combinedError}</span>
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label
              htmlFor="filter-bahasa"
              className="block text-sm font-semibold text-brand-ink mb-1.5"
            >
              Bahasa
            </label>
            <select
              id="filter-bahasa"
              value={filterBahasa}
              onChange={(e) => setFilterBahasa(e.target.value)}
              disabled={submitting}
              className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-medium text-brand-ink"
            >
              <option value="semua">Semua bahasa ({packages.length} paket)</option>
              <option value="id">Indonesia</option>
              <option value="en">English</option>
              <option value="min">Minangkabau</option>
            </select>
          </div>

          <div>
            <label
              htmlFor="input-volume"
              className="block text-sm font-semibold text-brand-ink mb-1.5"
            >
              Nama / Nomor Volume
            </label>
            <input
              id="input-volume"
              type="text"
              value={namaVolume}
              onChange={(e) => setNamaVolume(e.target.value)}
              disabled={submitting}
              placeholder="Contoh: Vol. 5"
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
            />
          </div>

          <div className="sm:col-span-2">
            <label
              htmlFor="select-paket"
              className="block text-sm font-semibold text-brand-ink mb-1.5"
            >
              Pilih Seri Paket
            </label>
            <select
              id="select-paket"
              value={selectedPkg?.id ?? ""}
              onChange={(e) => handlePackageChange(Number(e.target.value))}
              disabled={submitting || filteredPackages.length === 0}
              className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-medium text-brand-ink"
            >
              {filteredPackages.map((pkg) => (
                <option key={pkg.id} value={pkg.id}>
                  {pkg.nama} (
                  {LANGUAGE_LABELS[pkg.bahasa_konten] || pkg.bahasa_konten})
                </option>
              ))}
            </select>
          </div>

          <div className="sm:col-span-2">
            <label
              htmlFor="input-tema"
              className="block text-sm font-semibold text-brand-ink mb-1.5"
            >
              Tema Soal
            </label>
            <input
              id="input-tema"
              type="text"
              value={tema}
              onChange={(e) => setTema(e.target.value)}
              disabled={submitting}
              placeholder="Contoh: Peribahasa Populer, Makanan Nusantara, Kata Sehari-hari"
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
              required
            />
          </div>

          <div>
            <label
              htmlFor="select-bab"
              className="block text-sm font-semibold text-brand-ink mb-1.5"
            >
              Jumlah Bab per Volume
            </label>
            <select
              id="select-bab"
              value={jumlahBab}
              onChange={(e) => handleBabChange(Number(e.target.value))}
              disabled={submitting}
              className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-semibold"
            >
              <option value={2}>2 Bab (1 Volume = 20 soal)</option>
              <option value={1}>1 Bab (10 soal)</option>
              <option value={3}>3 Bab (30 soal)</option>
            </select>
          </div>

          <div>
            <label
              htmlFor="input-jumlah"
              className="block text-sm font-semibold text-brand-ink mb-1.5"
            >
              Total Jumlah Soal
            </label>
            <input
              id="input-jumlah"
              type="number"
              min={1}
              max={50}
              value={jumlah}
              onChange={(e) => handleJumlahChange(Number(e.target.value))}
              disabled={submitting}
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm font-semibold"
              required
            />
          </div>

          <div className="sm:col-span-2">
            <label
              htmlFor="select-bahasa"
              className="block text-sm font-semibold text-brand-ink mb-1.5"
            >
              Bahasa Konten
            </label>
            <select
              id="select-bahasa"
              value={bahasa}
              onChange={(e) => setBahasa(e.target.value)}
              disabled={submitting}
              className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm"
            >
              <option value="id">Indonesia (Rebus Ikon Otomatis)</option>
              <option value="en">English (English Rebus — Gambar Manual)</option>
              <option value="min">Minangkabau (Kata &amp; Ungkapan Sehari-hari)</option>
            </select>
          </div>
        </div>

        {/* Komposisi kesulitan yang bisa diubah */}
        <fieldset className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <legend className="text-sm font-semibold text-brand-navy">
              Komposisi Kesulitan Total ({jumlahBab} bab, bisa diubah)
            </legend>
            <button
              type="button"
              onClick={handleResetComposition}
              disabled={submitting}
              className="inline-flex items-center gap-1 text-xs font-semibold text-brand-navy hover:underline"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Hitung ulang dari paket</span>
            </button>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
            {Object.entries(komposisi).map(([level, count]) => (
              <div key={level}>
                <label
                  htmlFor={`komp-${level}`}
                  className="block text-xs font-semibold text-slate-700 mb-1"
                >
                  {level}
                </label>
                <input
                  id={`komp-${level}`}
                  type="number"
                  min={0}
                  max={50}
                  value={count}
                  disabled={submitting}
                  onChange={(e) =>
                    setKomposisi((prev) => ({
                      ...prev,
                      [level]: Math.max(0, Number(e.target.value) || 0),
                    }))
                  }
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold"
                />
              </div>
            ))}
          </div>

          <p
            aria-live="polite"
            className={`text-xs font-medium ${
              compositionMismatch ? "text-rose-700" : "text-emerald-800"
            }`}
          >
            Total komposisi: <strong>{totalKomposisi}</strong> dari{" "}
            <strong>{jumlah}</strong> soal
            {compositionMismatch
              ? " — sesuaikan agar sama dengan jumlah soal."
              : jumlahBab > 1
                ? ` — dibagi merata ke ${jumlahBab} bab (tiap bab 4 Mudah / 4 Sedang / 2 Sulit).`
                : " — sesuai."}
          </p>
        </fieldset>

        <div>
          <label
            htmlFor="input-catatan"
            className="block text-sm font-semibold text-brand-ink mb-1.5"
          >
            Catatan untuk AI (opsional)
          </label>
          <textarea
            id="input-catatan"
            rows={3}
            value={catatan}
            onChange={(e) => setCatatan(e.target.value)}
            disabled={submitting}
            placeholder="Contoh: Fokus pada ungkapan akrab untuk semua umur, hindari istilah yang terlalu jarang dipakai."
            className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
          />
        </div>

        <div className="pt-1 flex items-center justify-end">
          <button
            type="submit"
            disabled={submitting || !selectedPkg}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-brand-navy px-6 py-3 text-sm font-bold text-white shadow-sm hover:bg-brand-navy-dark disabled:opacity-60 transition-colors"
          >
            {submitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>Sedang membuat {jumlah} draf soal...</span>
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4 text-brand-green" aria-hidden="true" />
                <span>Generate Soal ({jumlah} Soal)</span>
              </>
            )}
          </button>
        </div>
      </form>

      {/* Panel kanan: Ketentuan Paket */}
      <aside
        aria-label="Ketentuan paket terpilih"
        className="lg:col-span-5 rounded-2xl border border-brand-navy/20 bg-white p-6 shadow-sm space-y-4"
      >
        <div className="flex items-center gap-2.5 text-brand-navy border-b border-slate-100 pb-3">
          <BookOpen className="h-5 w-5" aria-hidden="true" />
          <h2 className="text-base font-bold">Ketentuan Paket</h2>
        </div>

        {selectedPkg ? (
          <dl className="space-y-3 text-sm">
            <div className="flex items-center justify-between gap-2 py-1 border-b border-slate-100">
              <dt className="text-slate-600">Seri Paket</dt>
              <dd className="font-bold text-brand-ink text-right">
                {selectedPkg.nama}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-2 py-1 border-b border-slate-100">
              <dt className="text-slate-600">Struktur Volume</dt>
              <dd className="font-semibold text-brand-ink">
                {jumlahBab} bab × {selectedPkg.jumlah_soal} soal
              </dd>
            </div>
            <div className="flex items-center justify-between gap-2 py-1 border-b border-slate-100">
              <dt className="text-slate-600">Batas Maksimal Huruf</dt>
              <dd className="font-bold text-brand-navy">
                ≤ {selectedPkg.batas_huruf} huruf
              </dd>
            </div>
            <div className="flex items-center justify-between gap-2 py-1 border-b border-slate-100">
              <dt className="text-slate-600">Rentang Jumlah Kata</dt>
              <dd className="font-semibold text-brand-ink">
                {selectedPkg.kata_min} sampai {selectedPkg.kata_maks} kata
              </dd>
            </div>
            <div className="flex items-center justify-between gap-2 py-1 border-b border-slate-100">
              <dt className="text-slate-600">Bahasa Konten</dt>
              <dd className="font-semibold text-brand-ink">
                {LANGUAGE_LABELS[selectedPkg.bahasa_konten] ||
                  selectedPkg.bahasa_konten}
              </dd>
            </div>
            <div className="py-1 border-b border-slate-100">
              <dt className="text-slate-600 mb-1.5">Komposisi Baku per Bab</dt>
              <dd className="flex flex-wrap gap-2">
                {Object.entries(selectedPkg.komposisi).map(([lvl, cnt]) => (
                  <span
                    key={lvl}
                    className="rounded-lg bg-brand-navy-light px-2.5 py-1 text-xs font-semibold text-brand-navy"
                  >
                    {lvl}: {cnt}
                  </span>
                ))}
              </dd>
            </div>
            <div className="py-1">
              <dt className="text-slate-600 mb-1.5">
                Tingkat Kesulitan Diizinkan
              </dt>
              <dd className="flex flex-wrap gap-1.5">
                {selectedPkg.kesulitan_diizinkan.map((lvl) => (
                  <span
                    key={lvl}
                    className="rounded-full bg-brand-green-light border border-emerald-200 px-2.5 py-0.5 text-xs font-semibold text-brand-green-dark"
                  >
                    {lvl}
                  </span>
                ))}
              </dd>
            </div>
          </dl>
        ) : (
          <p className="text-sm text-slate-500">Memuat data paket...</p>
        )}

        <div className="rounded-xl bg-brand-navy-light/70 p-3.5 text-xs text-brand-navy space-y-1">
          <p className="font-bold">Aturan Volume &amp; Sisa Otomatis</p>
          <p className="leading-relaxed">
            Setiap bab berisi 10 soal (4 Mudah, 4 Sedang, 2 Sulit). Untuk 1
            Volume (2 bab = 20 soal), kesulitan dipetakan otomatis per bab. Bila
            ada sisa di bawah 10, diisi berurutan: Mudah, lalu Sedang, lalu
            Sulit.
          </p>
        </div>
      </aside>
    </div>
  );
}
