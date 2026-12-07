"use client";

import React, { useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  BookOpen,
  CalendarDays,
  CheckCircle2,
  Clock,
  Cpu,
  Gamepad2,
  GitCompare,
  Layers,
  Loader2,
  Palette,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  SlidersHorizontal,
  Users,
} from "lucide-react";
import { computeClientComposition } from "@/lib/composition";
import {
  GAYA_KOMPOSISI_OPTIONS,
  PROGRAM_GAME_OPTIONS,
  getGayaKomposisiLabel,
  getProgramGameLabel,
} from "@/lib/generation-options";
import type {
  ComparisonModelOption,
  GayaKomposisiMode,
  PackageItem,
  ProgramGameMode,
  RuntimeSettings,
} from "@/lib/types";

export interface GenerateFormValues {
  paket_id: number;
  tema: string;
  nama_volume: string;
  jumlah: number;
  jumlah_bab: number;
  catatan: string;
  bahasa: string;
  komposisi: Record<string, number>;
  gaya_warna_ikon: "natural" | "red_monochrome";
  program_game: ProgramGameMode;
  gaya_komposisi: GayaKomposisiMode;
}

interface GenerateFormProps {
  packages: PackageItem[];
  submitting: boolean;
  error: string | null;
  runtimeSettings?: RuntimeSettings | null;
  onUpdateRuntimeSettings?: (patch: Partial<RuntimeSettings>) => Promise<void>;
  onSubmit: (values: GenerateFormValues) => Promise<void>;
  onCompare?: (values: GenerateFormValues & { models: string[] }) => Promise<void>;
}

const DEFAULT_COMPARE_MODELS: ComparisonModelOption[] = [
  { id: "gemini-3.8-flash", provider: "gemini", label: "Gemini 3.8 Flash", configured: true },
  { id: "gemini-3.5-flash-lite", provider: "gemini", label: "Gemini 3.5 Flash Lite", configured: true },
  { id: "gemini-3.6-flash", provider: "gemini", label: "Gemini 3.6 Flash", configured: true },
  { id: "gemini-2.0-flash", provider: "gemini", label: "Gemini 2.0 Flash", configured: true },
  { id: "claude-sonnet-4-20250514", provider: "anthropic", label: "Claude Sonnet 4", configured: false },
  { id: "mock", provider: "mock", label: "Mock (Offline Deterministik)", configured: true },
];

type DifficultyMode =
  | "paket"
  | "semua_mudah"
  | "semua_sedang"
  | "semua_sulit"
  | "custom";

type JumlahMode = "1_bab" | "2_bab" | "3_bab" | "custom";

const LANGUAGE_LABELS: Record<string, string> = {
  id: "Indonesia",
  en: "English",
  min: "Minangkabau",
  mix: "Campuran (EN+ID)",
};

const AI_PROMPT_PRESETS: Array<{ label: string; text: string }> = [
  {
    label: "Ramah semua umur",
    text: "Gunakan kosakata akrab yang mudah dikenali semua umur.",
  },
  {
    label: "Peribahasa & kiasan",
    text: "Fokus pada peribahasa, idiom, dan ungkapan kiasan populer.",
  },
  {
    label: "Pemula (kata pendek)",
    text: "Utamakan kata-kata pendek dan populer tingkat pemula (A1-A2).",
  },
  {
    label: "Hindari istilah langka",
    text: "Hindari istilah teknis, singkatan, atau kata yang jarang dipakai.",
  },
  {
    label: "Level Sulit menantang",
    text: "Buat frasa level Sulit benar-benar menantang (kiasan mendalam/3-4 kata) namun tetap bermakna alami dan tidak ngawur.",
  },
  {
    label: "Nuansa lucu & ringan",
    text: "Gunakan frasa sehari-hari yang ringan, ceria, dan menghibur.",
  },
  {
    label: "Makanan & hewan akrab",
    text: "Prioritaskan kombinasi objek makanan, minuman, atau hewan yang akrab di kehidupan sehari-hari.",
  },
  {
    label: "Edukasi & pengetahuan umum",
    text: "Sisipkan frasa bernilai edukatif, profesi, atau pengetahuan umum populer.",
  },
];

const AI_PROMPT_TEMPLATES: Array<{ label: string; text: string }> = [
  {
    label: "Tantangan Sulit Berkualitas (Anti Ngawur)",
    text: "Pilih ungkapan, peribahasa, atau frasa nyata yang menantang untuk level Sulit (3-4 kata). Pastikan setiap jawaban bermakna logis, dikenal luas, dan tidak mengarang kata acak.",
  },
  {
    label: "Duel Party Cepat & Seru",
    text: "Utamakan frasa populer yang mudah memicu tawa dan cepat ditebak saat bermain bersama teman, hindari istilah teknis.",
  },
  {
    label: "Daily Challenge Segar & Unik",
    text: "Pilihkan frasa unik dan bervariasi dari tema budaya, alam, dan kehidupan sehari-hari agar terasa segar sebagai tantangan harian.",
  },
  {
    label: "Ramah Pemula & Keluarga",
    text: "Gunakan kosakata akrab dan sederhana yang ramah semua umur (pemula A1-A2), jelas secara visual, dan menyenangkan.",
  },
];

const GEMINI_FALLBACK_MODEL_OPTIONS = [
  "auto",
  "gemini-3.8-flash",
  "gemini-3.5-flash-lite",
  "gemini-3.6-flash",
  "gemini-2.0-flash",
  "gemini-3.1-flash-lite",
  "gemini-2.5-flash",
];

const PROGRAM_ICON_META: Record<
  ProgramGameMode,
  { Icon: React.ComponentType<{ className?: string }>; colorClass: string }
> = {
  game_solo: { Icon: Gamepad2, colorClass: "text-emerald-600" },
  bermain_bersama: { Icon: Users, colorClass: "text-sky-600" },
  daily_challenge: { Icon: CalendarDays, colorClass: "text-amber-600" },
  universal: { Icon: Sparkles, colorClass: "text-violet-600" },
};

const GENERATE_STAGES = [
  "Meminta & menyaring kandidat jawaban AI",
  "Menyusun sel rebus 3–4 kotak & cek batas huruf",
  "Menulis petunjuk, deskripsi netral & validasi 7 aturan",
  "Merender gambar kartu PNG 980×780",
];

function formatElapsed(seconds: number): string {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

export function GenerateForm({
  packages,
  submitting,
  error,
  runtimeSettings = null,
  onUpdateRuntimeSettings,
  onSubmit,
  onCompare,
}: GenerateFormProps) {
  const [compareMode, setCompareMode] = useState(false);
  const [selectedCompareModels, setSelectedCompareModels] = useState<string[]>([
    "gemini-3.8-flash",
    "mock",
  ]);
  const [filterBahasa, setFilterBahasa] = useState<string>("semua");
  const [selectedPkgId, setSelectedPkgId] = useState<number>(
    packages[0]?.id ?? 0
  );
  const [namaVolume, setNamaVolume] = useState(
    packages[0]?.next_volume || "Vol. 1"
  );
  const [tema, setTema] = useState("");
  const [jumlahMode, setJumlahMode] = useState<JumlahMode>("2_bab");
  const [jumlahBab, setJumlahBab] = useState<number>(2);
  const [jumlah, setJumlah] = useState<number>(
    (packages[0]?.jumlah_soal ?? 10) * 2
  );
  const [difficultyMode, setDifficultyMode] = useState<DifficultyMode>("paket");
  const [updatingAiSetting, setUpdatingAiSetting] = useState(false);
  const [selectedPromptTemplate, setSelectedPromptTemplate] = useState("");
  const [catatan, setCatatan] = useState("");
  const [bahasa, setBahasa] = useState<string>(
    packages[0]?.bahasa_konten ?? "id"
  );
  const [gayaWarnaIkon, setGayaWarnaIkon] = useState<
    "natural" | "red_monochrome"
  >("natural");
  const [programGame, setProgramGame] = useState<ProgramGameMode>("universal");
  const [gayaKomposisi, setGayaKomposisi] =
    useState<GayaKomposisiMode>("campuran");
  const [elapsedSec, setElapsedSec] = useState(0);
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

  // Timer real-time saat proses generate berjalan
  useEffect(() => {
    if (!submitting) {
      setElapsedSec(0);
      return;
    }
    setElapsedSec(0);
    const timer = window.setInterval(() => {
      setElapsedSec((prev) => prev + 1);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [submitting]);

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
      setNamaVolume(first.next_volume || "Vol. 1");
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

  function syncCompositionForMode(
    nextTotal: number,
    mode: DifficultyMode,
    pkg: PackageItem | null = selectedPkg
  ) {
    if (mode === "semua_mudah") {
      setKomposisi({ Mudah: nextTotal, Sedang: 0, Sulit: 0 });
      return;
    }
    if (mode === "semua_sedang") {
      setKomposisi({ Mudah: 0, Sedang: nextTotal, Sulit: 0 });
      return;
    }
    if (mode === "semua_sulit") {
      setKomposisi({ Mudah: 0, Sedang: 0, Sulit: nextTotal });
      return;
    }
    if (mode === "paket" && pkg) {
      setKomposisi(
        computeClientComposition(
          nextTotal,
          pkg.komposisi,
          pkg.kesulitan_diizinkan
        )
      );
    }
  }

  function handlePackageChange(nextId: number) {
    setSelectedPkgId(nextId);
    const pkg = packages.find((p) => p.id === nextId);
    if (pkg) {
      const nextTotal =
        jumlahMode === "custom" ? jumlah : (pkg.jumlah_soal || 10) * jumlahBab;
      setJumlah(nextTotal);
      setBahasa(pkg.bahasa_konten);
      setNamaVolume(pkg.next_volume || "Vol. 1");
      syncCompositionForMode(nextTotal, difficultyMode, pkg);
    }
  }

  function handleTogglePresetPrompt(promptText: string) {
    setCatatan((prev) => {
      const trimmed = prev.trim();
      if (trimmed.includes(promptText)) {
        return trimmed
          .replace(promptText, "")
          .replace(/\s{2,}/g, " ")
          .trim();
      }
      return trimmed ? `${trimmed} ${promptText}` : promptText;
    });
  }

  function handleApplyPromptTemplate(templateText: string) {
    setSelectedPromptTemplate(templateText);
    if (!templateText) return;
    setCatatan((prev) => {
      const trimmed = prev.trim();
      if (trimmed.includes(templateText)) return trimmed;
      return trimmed ? `${trimmed}\n${templateText}` : templateText;
    });
  }

  function handleJumlahModeChange(nextMode: JumlahMode) {
    setJumlahMode(nextMode);
    if (nextMode === "custom") return;
    const babMap: Record<"1_bab" | "2_bab" | "3_bab", number> = {
      "1_bab": 1,
      "2_bab": 2,
      "3_bab": 3,
    };
    const nextBab = babMap[nextMode];
    setJumlahBab(nextBab);
    const perBab = selectedPkg?.jumlah_soal || 10;
    const nextTotal = Math.min(50, perBab * nextBab);
    setJumlah(nextTotal);
    syncCompositionForMode(nextTotal, difficultyMode);
  }

  function handleBabChange(nextBab: number) {
    const safeBab = Math.max(1, Math.min(10, nextBab || 1));
    setJumlahBab(safeBab);
    if (jumlahMode !== "custom") {
      const perBab = selectedPkg?.jumlah_soal || 10;
      const nextTotal = Math.min(50, perBab * safeBab);
      setJumlah(nextTotal);
      syncCompositionForMode(nextTotal, difficultyMode);
    }
  }

  function handleJumlahChange(nextJumlah: number) {
    const safe = Number.isNaN(nextJumlah)
      ? 1
      : Math.max(1, Math.min(50, nextJumlah));
    setJumlah(safe);
    if (safe !== (selectedPkg?.jumlah_soal || 10) * jumlahBab) {
      setJumlahMode("custom");
    }
    syncCompositionForMode(safe, difficultyMode);
  }

  function handleDifficultyModeChange(nextMode: DifficultyMode) {
    setDifficultyMode(nextMode);
    if (nextMode !== "custom") {
      syncCompositionForMode(jumlah, nextMode);
    }
  }

  function handleResetComposition() {
    setDifficultyMode("paket");
    syncCompositionForMode(jumlah, "paket");
  }

  async function handleUpdateAiSetting(patch: Partial<RuntimeSettings>) {
    if (!onUpdateRuntimeSettings) return;
    setUpdatingAiSetting(true);
    try {
      await onUpdateRuntimeSettings(patch);
    } finally {
      setUpdatingAiSetting(false);
    }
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
    if (compositionMismatch) {
      setValidationError(
        `Total komposisi kesulitan (${totalKomposisi}) harus sama dengan jumlah soal (${jumlah}).`
      );
      return;
    }

    const basePayload: GenerateFormValues = {
      paket_id: selectedPkg.id,
      tema: tema.trim() || selectedPkg.nama,
      nama_volume: namaVolume.trim() || selectedPkg.next_volume || "Vol. 1",
      jumlah,
      jumlah_bab: jumlahBab,
      catatan: catatan.trim(),
      bahasa,
      komposisi,
      gaya_warna_ikon: gayaWarnaIkon,
      program_game: programGame,
      gaya_komposisi: gayaKomposisi,
    };

    if (compareMode && onCompare) {
      if (selectedCompareModels.length < 2) {
        setValidationError("Pilih minimal 2 model untuk dibandingkan.");
        return;
      }
      await onCompare({
        ...basePayload,
        models: selectedCompareModels,
      });
      return;
    }

    await onSubmit(basePayload);
  }

  function handleToggleCompareModel(modelId: string) {
    setSelectedCompareModels((prev) =>
      prev.includes(modelId)
        ? prev.filter((m) => m !== modelId)
        : [...prev, modelId]
    );
  }

  const combinedError = validationError || error;
  const activeProgramOption =
    PROGRAM_GAME_OPTIONS.find((opt) => opt.value === programGame) ||
    PROGRAM_GAME_OPTIONS[3];
  const llmProviderName = (runtimeSettings?.llm_provider || "mock").toLowerCase();
  const activeModelName =
    llmProviderName === "gemini"
      ? runtimeSettings?.gemini_model ||
        runtimeSettings?.llm_model ||
        "auto"
      : runtimeSettings?.llm_model || llmProviderName;
  const activeModelLabel =
    activeModelName === "auto" ? "Auto (Fallback)" : activeModelName;
  const geminiModels =
    runtimeSettings?.gemini_available_models || GEMINI_FALLBACK_MODEL_OPTIONS;
  const rateLimitEnabled =
    runtimeSettings?.rate_limit_enabled === undefined
      ? true
      : Boolean(runtimeSettings.rate_limit_enabled);
  const rateLimitMax = runtimeSettings?.rate_limit_max ?? 10;
  const rateLimitWindow = runtimeSettings?.rate_limit_window_seconds ?? 60;
  const estMinSec = Math.max(8, Math.round(jumlah * 0.8));
  const estMaxSec = Math.max(18, Math.round(jumlah * 1.8));
  const activeStageIdx =
    elapsedSec < 4 ? 0 : elapsedSec < 10 ? 1 : elapsedSec < 18 ? 2 : 3;
  const progressPct = submitting
    ? Math.min(94, Math.max(8, Math.round((elapsedSec / Math.max(estMaxSec, 15)) * 100)))
    : 0;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
      {/* Form kiri */}
      <form
        onSubmit={handleFormSubmit}
        className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-5"
        aria-busy={submitting}
      >
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="text-xl font-bold text-brand-navy">
              Atur Ketentuan Pembuatan Soal
            </h1>
            <p className="text-sm text-slate-600 mt-1">
              Standar 1 Volume terdiri dari <strong>2 Bab × 10 soal = 20 soal</strong>{" "}
              (masing-masing bab: 4 Mudah, 4 Sedang, 2 Sulit).
            </p>
          </div>
        </div>

        {/* Panel Model AI Gemini & Pilihan Limit / Tanpa Limit */}
        <section
          aria-label="Pengaturan Model AI dan Batas Permintaan"
          className="rounded-xl border border-[#DCE6CF] bg-studio-banner/50 p-3.5 space-y-2.5"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-xs font-bold text-brand-ink">
              <Cpu className="h-4 w-4 text-brand-green" aria-hidden="true" />
              <span>
                Model AI Aktif:{" "}
                <span className="uppercase">{llmProviderName}</span>{" "}
                <span className="font-mono text-brand-green-dark">
                  ({activeModelLabel})
                </span>
              </span>
            </div>
            <div className="flex items-center gap-1.5" role="group" aria-label="Status limit permintaan AI">
              <button
                type="button"
                disabled={submitting || updatingAiSetting || !onUpdateRuntimeSettings}
                onClick={() => handleUpdateAiSetting({ rate_limit_enabled: true })}
                className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-bold border transition-colors ${
                  rateLimitEnabled
                    ? "bg-brand-navy text-white border-brand-navy"
                    : "bg-white text-brand-ink border-slate-300 hover:bg-slate-50"
                }`}
              >
                <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Pakai Limit ({rateLimitMax}x/{rateLimitWindow}d)</span>
              </button>
              <button
                type="button"
                disabled={submitting || updatingAiSetting || !onUpdateRuntimeSettings}
                onClick={() => handleUpdateAiSetting({ rate_limit_enabled: false })}
                className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-bold border transition-colors ${
                  !rateLimitEnabled
                    ? "bg-amber-600 text-white border-amber-600"
                    : "bg-white text-brand-ink border-slate-300 hover:bg-slate-50"
                }`}
              >
                <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Tanpa Limit</span>
              </button>
            </div>
          </div>

          {llmProviderName === "gemini" && onUpdateRuntimeSettings && (
            <div className="space-y-1.5 pt-2 border-t border-[#DCE6CF]">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <label
                  htmlFor="select-gemini-model"
                  className="text-xs font-semibold text-brand-ink"
                >
                  Pilihan Model Gemini:
                </label>
                <select
                  id="select-gemini-model"
                  value={runtimeSettings?.gemini_model || activeModelName}
                  disabled={submitting || updatingAiSetting}
                  onChange={(e) =>
                    handleUpdateAiSetting({ gemini_model: e.target.value })
                  }
                  className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold text-brand-ink"
                >
                  {geminiModels.map((m) => (
                    <option key={m} value={m}>
                      {m === "auto" ? "Auto (Fallback)" : m}
                    </option>
                  ))}
                </select>
              </div>
              {activeModelName === "auto" && (
                <p className="text-[11px] text-studio-muted">
                  Urutan Anti-Limit:{" "}
                  <span className="font-mono text-brand-ink">
                    {(
                      runtimeSettings?.gemini_fallback_order ||
                      GEMINI_FALLBACK_MODEL_OPTIONS.filter((m) => m !== "auto")
                    ).join(" → ")}
                  </span>
                </p>
              )}
            </div>
          )}

          {onCompare && (
            <div className="pt-2 border-t border-[#DCE6CF] space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="flex items-center gap-1.5 text-xs font-bold text-brand-ink">
                  <GitCompare className="h-3.5 w-3.5 text-brand-green" aria-hidden="true" />
                  <span>Mode Eksekusi:</span>
                </span>
                <div className="flex items-center gap-1.5" role="group" aria-label="Mode generate atau bandingkan model">
                  <button
                    type="button"
                    disabled={submitting}
                    onClick={() => setCompareMode(false)}
                    className={`rounded-lg px-2.5 py-1 text-xs font-bold border transition-colors ${
                      !compareMode
                        ? "bg-brand-navy text-white border-brand-navy"
                        : "bg-white text-brand-ink border-slate-300 hover:bg-slate-50"
                    }`}
                  >
                    Generate Tunggal
                  </button>
                  <button
                    type="button"
                    disabled={submitting}
                    onClick={() => setCompareMode(true)}
                    className={`rounded-lg px-2.5 py-1 text-xs font-bold border transition-colors ${
                      compareMode
                        ? "bg-brand-green text-white border-brand-green"
                        : "bg-white text-brand-ink border-slate-300 hover:bg-slate-50"
                    }`}
                  >
                    Bandingkan Model (2+)
                  </button>
                </div>
              </div>

              {compareMode && (
                <div className="rounded-lg border border-slate-200 bg-white p-3 space-y-2">
                  <p className="text-[11px] font-semibold text-studio-muted">
                    Pilih 2 atau lebih model untuk dijalankan dengan input soal yang sama (dipilih: {selectedCompareModels.length}):
                  </p>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
                    {(runtimeSettings?.comparison_models || DEFAULT_COMPARE_MODELS).map((opt) => {
                      const checked = selectedCompareModels.includes(opt.id);
                      return (
                        <label
                          key={opt.id}
                          className={`flex items-center justify-between gap-2 rounded-lg border px-2.5 py-1.5 text-xs cursor-pointer transition-colors ${
                            checked
                              ? "border-brand-green bg-brand-green-light/40 font-bold text-brand-ink"
                              : "border-slate-200 bg-slate-50/50 text-slate-700"
                          }`}
                        >
                          <span className="flex items-center gap-2 min-w-0">
                            <input
                              type="checkbox"
                              checked={checked}
                              disabled={submitting}
                              onChange={() => handleToggleCompareModel(opt.id)}
                              className="rounded border-slate-300"
                            />
                            <span className="truncate">{opt.label}</span>
                          </span>
                          <span className="text-[10px] uppercase text-studio-muted shrink-0">
                            {opt.configured ? opt.provider : `${opt.provider} (no key)`}
                          </span>
                        </label>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
          )}
        </section>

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
              placeholder={selectedPkg?.next_volume || "Vol. 1"}
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm font-semibold"
            />
            {selectedPkg && (selectedPkg.latest_volume ?? 0) > 0 && (
              <p className="mt-1 text-[11px] text-studio-muted">
                Otomatis lanjut dari Vol. {selectedPkg.latest_volume} yang sudah
                ada → <strong>{selectedPkg.next_volume}</strong>
              </p>
            )}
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
                  {pkg.next_volume ? ` · lanjut ${pkg.next_volume}` : ""}
                </option>
              ))}
            </select>
          </div>

          <div className="sm:col-span-2">
            <div className="flex items-center justify-between gap-2 mb-1.5">
              <label
                htmlFor="input-tema"
                className="block text-sm font-semibold text-brand-ink"
              >
                Tema Soal
              </label>
              <span className="text-xs text-studio-muted">
                Opsional · kosong = pakai nama paket
              </span>
            </div>
            <input
              id="input-tema"
              type="text"
              value={tema}
              onChange={(e) => setTema(e.target.value)}
              disabled={submitting}
              placeholder={
                selectedPkg
                  ? `Opsional (bawaan: ${selectedPkg.nama})`
                  : "Contoh: Hewan Laut, Jajanan Pasar, Peribahasa Populer"
              }
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
            />
          </div>

          <div className="sm:col-span-2 rounded-xl border border-slate-200 bg-studio-bg/40 p-3.5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="flex items-center gap-1.5 text-sm font-semibold text-brand-ink">
                <SlidersHorizontal className="h-4 w-4 text-brand-green" aria-hidden="true" />
                <span>Jumlah Soal &amp; Bab</span>
              </span>
              <div className="flex flex-wrap gap-1.5" role="group" aria-label="Mode jumlah soal">
                {(
                  [
                    { id: "1_bab", label: "1 Bab (10)" },
                    { id: "2_bab", label: "2 Bab (20)" },
                    { id: "3_bab", label: "3 Bab (30)" },
                    { id: "custom", label: "Custom" },
                  ] as const
                ).map((preset) => (
                  <button
                    key={preset.id}
                    type="button"
                    disabled={submitting}
                    onClick={() => handleJumlahModeChange(preset.id)}
                    className={`rounded-lg px-2.5 py-1 text-xs font-bold border transition-colors ${
                      jumlahMode === preset.id
                        ? "bg-brand-navy text-white border-brand-navy"
                        : "bg-white text-brand-ink border-slate-300 hover:bg-studio-banner/50"
                    }`}
                  >
                    {preset.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label
                  htmlFor="select-bab"
                  className="block text-xs font-semibold text-slate-700 mb-1"
                >
                  Jumlah Bab per Volume
                </label>
                {jumlahMode === "custom" ? (
                  <input
                    id="select-bab"
                    type="number"
                    min={1}
                    max={10}
                    value={jumlahBab}
                    onChange={(e) => handleBabChange(Number(e.target.value))}
                    disabled={submitting}
                    className="w-full rounded-xl border border-brand-green bg-white px-3.5 py-2 text-sm font-semibold"
                  />
                ) : (
                  <select
                    id="select-bab"
                    value={jumlahBab}
                    onChange={(e) => {
                      const val = Number(e.target.value);
                      if (val === 1 || val === 2 || val === 3) {
                        setJumlahMode(`${val}_bab` as JumlahMode);
                      }
                      handleBabChange(val);
                    }}
                    disabled={submitting}
                    className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold"
                  >
                    <option value={2}>2 Bab (1 Volume = 20 soal)</option>
                    <option value={1}>1 Bab (10 soal)</option>
                    <option value={3}>3 Bab (30 soal)</option>
                  </select>
                )}
              </div>

              <div>
                <label
                  htmlFor="input-jumlah"
                  className="block text-xs font-semibold text-slate-700 mb-1"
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
                  className={`w-full rounded-xl border bg-white px-3.5 py-2 text-sm font-semibold ${
                    jumlahMode === "custom"
                      ? "border-brand-green ring-1 ring-brand-green/30"
                      : "border-slate-300"
                  }`}
                  required
                />
              </div>
            </div>
            {jumlahMode === "custom" && (
              <p className="text-[11px] text-studio-muted">
                Mode Custom aktif: atur bebas jumlah soal (1–50) dan jumlah bab (1–10) sesuai kebutuhan.
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="select-bahasa"
              className="block text-sm font-semibold text-brand-ink mb-1.5"
            >
              Bahasa &amp; Mode Gambar Soal
            </label>
            <select
              id="select-bahasa"
              value={bahasa}
              onChange={(e) => setBahasa(e.target.value)}
              disabled={submitting}
              className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm"
            >
              <option value="id">Indonesia (Rebus Ikon Indonesia)</option>
              <option value="mix">
                Campuran (Ikon EN + ID → Jawaban Indonesia)
              </option>
              <option value="en">English (Rebus Ikon English Otomatis)</option>
              <option value="min">
                Minangkabau (Kata &amp; Ungkapan Sehari-hari)
              </option>
            </select>
          </div>

          <div>
            <label
              htmlFor="select-warna-ikon"
              className="flex items-center gap-1.5 text-sm font-semibold text-brand-ink mb-1.5"
            >
              <Palette className="h-3.5 w-3.5 text-studio-muted" aria-hidden="true" />
              <span>Pewarnaan Ikon</span>
            </label>
            <select
              id="select-warna-ikon"
              value={gayaWarnaIkon}
              onChange={(e) =>
                setGayaWarnaIkon(
                  e.target.value === "red_monochrome"
                    ? "red_monochrome"
                    : "natural"
                )
              }
              disabled={submitting}
              className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm"
            >
              <option value="natural">
                Warna Asli Objek (Twemoji + garis tepi)
              </option>
              <option value="red_monochrome">
                Gaya Merah 4 Warna (monokrom klasik)
              </option>
            </select>
          </div>
        </div>

        {/* Program Game Main Yuk */}
        <fieldset className="rounded-xl border border-slate-200 bg-studio-bg/50 p-4 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <legend className="flex items-center gap-2 text-xs font-extrabold tracking-wider uppercase text-brand-green-dark">
              <Gamepad2 className="h-4 w-4 text-brand-green" aria-hidden="true" />
              <span>Program Game Main Yuk</span>
            </legend>
            <span className="rounded-md bg-amber-100 border border-amber-200 px-2 py-0.5 text-[11px] font-extrabold tracking-wider text-amber-800 uppercase">
              {activeProgramOption.badge}
            </span>
          </div>

          <div
            role="radiogroup"
            aria-label="Program Game Main Yuk"
            className="grid grid-cols-1 sm:grid-cols-2 gap-2.5"
          >
            {PROGRAM_GAME_OPTIONS.map((opt) => {
              const selected = programGame === opt.value;
              const { Icon, colorClass } = PROGRAM_ICON_META[opt.value];
              return (
                <button
                  key={opt.value}
                  type="button"
                  role="radio"
                  aria-checked={selected}
                  disabled={submitting}
                  onClick={() => setProgramGame(opt.value)}
                  className={`text-left rounded-xl border px-3.5 py-3 transition-all ${
                    selected
                      ? "border-brand-green bg-brand-green-light/60 ring-1 ring-brand-green shadow-sm"
                      : "border-slate-200 bg-white hover:border-brand-green/50 hover:bg-studio-banner/30"
                  }`}
                >
                  <div className="flex items-center gap-2">
                    <Icon className={`h-4 w-4 shrink-0 ${colorClass}`} aria-hidden="true" />
                    <span className="text-sm font-bold text-brand-ink">
                      {opt.label}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-studio-muted">
                    {opt.subtitle}
                  </p>
                </button>
              );
            })}
          </div>
        </fieldset>

        {/* Gaya Komposisi */}
        <fieldset className="rounded-xl border border-slate-200 bg-studio-bg/50 p-4 space-y-3">
          <legend className="flex items-center gap-2 text-xs font-extrabold tracking-wider uppercase text-brand-green-dark">
            <Layers className="h-4 w-4 text-brand-green" aria-hidden="true" />
            <span>Gaya Komposisi</span>
          </legend>

          <div
            role="radiogroup"
            aria-label="Gaya Komposisi"
            className="space-y-2.5"
          >
            {GAYA_KOMPOSISI_OPTIONS.map((opt) => {
              const selected = gayaKomposisi === opt.value;
              return (
                <button
                  key={opt.value}
                  type="button"
                  role="radio"
                  aria-checked={selected}
                  disabled={submitting}
                  onClick={() => setGayaKomposisi(opt.value)}
                  className={`w-full text-left rounded-xl border px-3.5 py-3 transition-all flex items-start gap-3 ${
                    selected
                      ? "border-brand-green bg-brand-green-light/60 ring-1 ring-brand-green shadow-sm"
                      : "border-slate-200 bg-white hover:border-brand-green/50 hover:bg-studio-banner/30"
                  }`}
                >
                  <span
                    aria-hidden="true"
                    className={`mt-0.5 h-4 w-4 rounded-full border-2 flex items-center justify-center shrink-0 ${
                      selected
                        ? "border-brand-green bg-white"
                        : "border-slate-300 bg-white"
                    }`}
                  >
                    {selected && (
                      <span className="h-2 w-2 rounded-full bg-brand-green" />
                    )}
                  </span>
                  <span className="min-w-0">
                    <span className="block text-sm font-bold text-brand-ink">
                      {opt.label}
                    </span>
                    <span className="block text-xs text-studio-muted mt-0.5">
                      {opt.subtitle}
                    </span>
                  </span>
                </button>
              );
            })}
          </div>
        </fieldset>

        {/* Komposisi kesulitan yang bisa diubah + menu custom */}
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

          <div
            className="flex flex-wrap gap-1.5"
            role="group"
            aria-label="Mode komposisi kesulitan"
          >
            {(
              [
                { id: "paket", label: "Bawaan Paket (4/4/2)" },
                { id: "semua_mudah", label: "Semua Mudah" },
                { id: "semua_sedang", label: "Semua Sedang" },
                { id: "semua_sulit", label: "Semua Sulit" },
                { id: "custom", label: "Custom" },
              ] as const
            ).map((opt) => (
              <button
                key={opt.id}
                type="button"
                disabled={submitting}
                onClick={() => handleDifficultyModeChange(opt.id)}
                className={`rounded-lg px-3 py-1.5 text-xs font-bold border transition-colors ${
                  difficultyMode === opt.id
                    ? "bg-brand-green text-white border-brand-green shadow-sm"
                    : "bg-white text-brand-ink border-slate-300 hover:bg-studio-banner/50"
                }`}
              >
                {opt.label}
              </button>
            ))}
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
                  onChange={(e) => {
                    setDifficultyMode("custom");
                    setKomposisi((prev) => ({
                      ...prev,
                      [level]: Math.max(0, Number(e.target.value) || 0),
                    }));
                  }}
                  className={`w-full rounded-lg border bg-white px-3 py-1.5 text-sm font-semibold ${
                    difficultyMode === "custom"
                      ? "border-brand-green ring-1 ring-brand-green/30"
                      : "border-slate-300"
                  }`}
                />
              </div>
            ))}
          </div>

          {difficultyMode === "semua_sulit" && (
            <p className="text-[11px] text-brand-navy bg-brand-navy-light/60 rounded-lg px-2.5 py-1.5">
              Mode <strong>Semua Sulit</strong> aktif: penyusun memilih frasa/kiasan nyata yang menantang serta susunan rebus 4 sel/coretan kompleks (bukan frasa ngawur).
            </p>
          )}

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
              : difficultyMode === "custom"
                ? " — komposisi custom siap."
                : jumlahBab > 1
                  ? ` — dibagi merata ke ${jumlahBab} bab.`
                  : " — sesuai."}
          </p>
        </fieldset>

        <div className="space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <label
              htmlFor="input-catatan"
              className="block text-sm font-semibold text-brand-ink"
            >
              Catatan untuk AI (opsional)
            </label>
            {catatan.trim() && (
              <button
                type="button"
                disabled={submitting}
                onClick={() => {
                  setCatatan("");
                  setSelectedPromptTemplate("");
                }}
                className="text-xs font-semibold text-rose-700 hover:underline"
              >
                Bersihkan catatan
              </button>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <label htmlFor="select-prompt-template" className="text-xs font-semibold text-studio-muted">
              Template Prompt:
            </label>
            <select
              id="select-prompt-template"
              value={selectedPromptTemplate}
              disabled={submitting}
              onChange={(e) => handleApplyPromptTemplate(e.target.value)}
              className="flex-1 min-w-[220px] rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-brand-ink"
            >
              <option value="">-- Pilih template prompt siap pakai --</option>
              {AI_PROMPT_TEMPLATES.map((tpl) => (
                <option key={tpl.label} value={tpl.text}>
                  {tpl.label}
                </option>
              ))}
            </select>
          </div>

          <div
            className="flex flex-wrap gap-1.5"
            aria-label="Pilihan cepat prompt AI"
          >
            {AI_PROMPT_PRESETS.map((preset) => {
              const active = catatan.includes(preset.text);
              return (
                <button
                  key={preset.label}
                  type="button"
                  disabled={submitting}
                  onClick={() => handleTogglePresetPrompt(preset.text)}
                  className={`rounded-full px-3 py-1 text-xs font-semibold border transition-colors ${
                    active
                      ? "bg-brand-navy text-white border-brand-navy"
                      : "bg-studio-bg text-brand-ink border-[#D8E1D2] hover:bg-studio-banner"
                  }`}
                >
                  {active ? "✓ " : "+ "}
                  {preset.label}
                </button>
              );
            })}
          </div>
          <textarea
            id="input-catatan"
            rows={3}
            value={catatan}
            onChange={(e) => setCatatan(e.target.value)}
            disabled={submitting}
            placeholder="Pilih template/chip prompt di atas atau tulis arahan khusus Anda untuk AI..."
            className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
          />
        </div>

        {/* Panel loading dengan penghitung waktu & tahapan progres */}
        {submitting && (
          <div
            role="status"
            aria-live="polite"
            className="rounded-2xl border border-[#DCE6CF] bg-studio-banner p-4 space-y-3"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-sm font-bold text-brand-ink">
                <Loader2
                  className="h-4 w-4 animate-spin text-studio-terracotta"
                  aria-hidden="true"
                />
                <span>Sedang membuat {jumlah} draf soal...</span>
              </div>
              <div className="inline-flex items-center gap-2 rounded-lg bg-white border border-[#DCE6CF] px-2.5 py-1 text-xs font-semibold text-brand-ink">
                <Clock className="h-3.5 w-3.5 text-studio-terracotta" aria-hidden="true" />
                <span>Waktu berjalan: {formatElapsed(elapsedSec)}</span>
                <span className="text-studio-muted font-normal">
                  · Est. ±{estMinSec}–{estMaxSec} dtk
                </span>
              </div>
            </div>

            <div className="h-2 w-full rounded-full bg-white overflow-hidden border border-[#DCE6CF]">
              <div
                className="h-full bg-studio-terracotta transition-all duration-500 rounded-full"
                style={{ width: `${progressPct}%` }}
              />
            </div>

            <ul className="grid grid-cols-1 sm:grid-cols-2 gap-1.5 text-xs">
              {GENERATE_STAGES.map((stage, idx) => {
                const done = idx < activeStageIdx;
                const current = idx === activeStageIdx;
                return (
                  <li
                    key={stage}
                    className={`flex items-center gap-1.5 ${
                      done
                        ? "text-[#24694F] font-semibold"
                        : current
                          ? "text-brand-ink font-bold"
                          : "text-studio-muted"
                    }`}
                  >
                    {done ? (
                      <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                    ) : current ? (
                      <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-studio-terracotta" aria-hidden="true" />
                    ) : (
                      <span className="inline-block h-3.5 w-3.5 text-center">○</span>
                    )}
                    <span>{stage}</span>
                  </li>
                );
              })}
            </ul>
          </div>
        )}

        <div className="pt-1 flex items-center justify-end">
          <button
            type="submit"
            disabled={submitting || !selectedPkg}
            className="min-h-[44px] inline-flex items-center justify-center gap-2 rounded-[10px] bg-studio-terracotta px-6 py-3 text-sm font-bold text-white shadow-sm hover:bg-studio-terracotta-dark disabled:opacity-60 transition-colors"
          >
            {submitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>
                  Memproses ({formatElapsed(elapsedSec)})...
                </span>
              </>
            ) : compareMode ? (
              <>
                <GitCompare className="h-4 w-4 text-studio-lime" aria-hidden="true" />
                <span>
                  Bandingkan {selectedCompareModels.length} Model ({jumlah} Soal)
                </span>
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4 text-studio-lime" aria-hidden="true" />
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
            <div className="flex items-center justify-between gap-2 py-1 border-b border-slate-100">
              <dt className="text-slate-600">Program Game</dt>
              <dd className="font-semibold text-brand-ink text-right">
                {getProgramGameLabel(programGame)}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-2 py-1 border-b border-slate-100">
              <dt className="text-slate-600">Gaya Komposisi</dt>
              <dd className="font-semibold text-brand-ink text-right">
                {getGayaKomposisiLabel(gayaKomposisi)}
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
