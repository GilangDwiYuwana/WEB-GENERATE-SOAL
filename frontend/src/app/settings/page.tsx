"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Database,
  Palette,
  Plus,
  Save,
  Sliders,
  Sparkles,
  Trash2,
  Upload,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { IconCatalogManager } from "@/components/IconCatalogManager";
import { TokenUsagePanel } from "@/components/TokenUsagePanel";
import {
  ApiError,
  fetchExistingQuestions,
  fetchIcons,
  fetchSettings,
  fetchUsage,
  importExistingQuestionsCsv,
  updateSettings,
} from "@/lib/api";
import type {
  DifficultyWeights,
  ExistingQuestionItem,
  IconItem,
  RuntimeSettings,
  TokenUsageSnapshot,
} from "@/lib/types";

type TabId = "ikon" | "bobot" | "pastel" | "impor";

const WEIGHT_FIELDS: { key: keyof DifficultyWeights; label: string; hint: string }[] = [
  {
    key: "per_extra_cell",
    label: "Bobot per sel tambahan (> 2 sel)",
    hint: "Dikalikan (jumlah_sel - 2). Bawaan: 3",
  },
  {
    key: "per_crossed_char",
    label: "Bobot per huruf yang dicoret",
    hint: "Jumlah huruf di dalam balon coretan. Bawaan: 1",
  },
  {
    key: "per_added_char",
    label: "Bobot per huruf yang ditambahkan",
    hint: "Jumlah huruf di seluruh sel huruf. Bawaan: 1",
  },
  {
    key: "per_ambiguous_icon",
    label: "Bobot tiap ikon bertanda ambigu",
    hint: "Tambahan untuk ikon bertanda ambigu=true. Bawaan: 2",
  },
  {
    key: "extra_words_gt3",
    label: "Bobot jawaban lebih dari 3 kata",
    hint: "Tambahan bila jumlah kata > 3. Bawaan: 2",
  },
];

export default function SettingsPage() {
  const [activeTab, setActiveTab] = useState<TabId>("ikon");
  const [icons, setIcons] = useState<IconItem[]>([]);
  const [settings, setSettings] = useState<RuntimeSettings | null>(null);
  const [tokenUsage, setTokenUsage] = useState<TokenUsageSnapshot | null>(null);
  const [loadingUsage, setLoadingUsage] = useState(false);
  const [existingQuestions, setExistingQuestions] = useState<ExistingQuestionItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const [newPastel, setNewPastel] = useState("#E8F8F5");
  const [csvText, setCsvText] = useState("");
  const [csvFile, setCsvFile] = useState<File | null>(null);

  const [feedback, setFeedback] = useState<{
    type: "success" | "error";
    message: string;
  } | null>(null);

  const showFeedback = useCallback((type: "success" | "error", message: string) => {
    setFeedback({ type, message });
  }, []);

  const refreshUsage = useCallback(async () => {
    setLoadingUsage(true);
    try {
      const usageRes = await fetchUsage();
      setTokenUsage(usageRes);
    } catch {
      // Abaikan kegagalan segarkan pasif
    } finally {
      setLoadingUsage(false);
    }
  }, []);

  const loadAll = useCallback(async () => {
    try {
      const [iconsRes, settingsRes, existingRes, usageRes] = await Promise.all([
        fetchIcons(),
        fetchSettings(),
        fetchExistingQuestions(),
        fetchUsage().catch(() => null),
      ]);
      setIcons(iconsRes.icons || []);
      setSettings(settingsRes.settings);
      setExistingQuestions(existingRes.existing_questions || []);
      if (usageRes) {
        setTokenUsage(usageRes);
      }
    } catch (err) {
      showFeedback(
        "error",
        err instanceof ApiError ? err.message : "Gagal memuat pengaturan."
      );
    } finally {
      setLoading(false);
    }
  }, [showFeedback]);

  const handleUpdateAiSettings = useCallback(
    async (patch: Partial<RuntimeSettings>) => {
      const res = await updateSettings(patch);
      setSettings(res.settings);
      await refreshUsage();
    },
    [refreshUsage]
  );

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  async function handleSaveWeights(e: React.FormEvent) {
    e.preventDefault();
    if (!settings) return;
    setSaving(true);
    try {
      const res = await updateSettings({
        bobot_skor: settings.bobot_skor,
        mode_netral: settings.mode_netral,
        kesulitan_diizinkan: settings.kesulitan_diizinkan,
        gemini_model: settings.gemini_model,
        rate_limit_enabled: settings.rate_limit_enabled,
      });
      setSettings(res.settings);
      showFeedback("success", "Bobot skor kesulitan dan mode netral berhasil disimpan.");
    } catch (err) {
      showFeedback(
        "error",
        err instanceof ApiError ? err.message : "Gagal menyimpan pengaturan."
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleSaveIconColorMode(mode: "natural" | "red_monochrome") {
    setSaving(true);
    try {
      const res = await updateSettings({ gaya_warna_ikon: mode });
      setSettings(res.settings);
      showFeedback(
        "success",
        `Gaya pewarnaan ikon bawaan diubah ke ${
          mode === "natural"
            ? "Warna Asli Objek (Twemoji + garis tepi tipis)"
            : "Gaya Merah 4 Warna"
        }.`
      );
    } catch (err) {
      showFeedback(
        "error",
        err instanceof ApiError
          ? err.message
          : "Gagal menyimpan gaya warna ikon."
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleSavePastels(nextColors: string[]) {
    setSaving(true);
    try {
      const res = await updateSettings({ warna_pastel: nextColors });
      setSettings(res.settings);
      showFeedback("success", "Daftar warna pastel kartu berhasil diperbarui.");
    } catch (err) {
      showFeedback(
        "error",
        err instanceof ApiError ? err.message : "Gagal menyimpan warna pastel."
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleImportCsv(e: React.FormEvent) {
    e.preventDefault();
    if (!csvFile && !csvText.trim()) {
      showFeedback("error", "Pilih berkas CSV atau tempel teks CSV terlebih dahulu.");
      return;
    }
    setSaving(true);
    try {
      const res = await importExistingQuestionsCsv(csvFile || csvText);
      showFeedback(
        "success",
        `Impor selesai: ${res.diimpor} soal ditambahkan, ${res.dilewati} dilewati (kosong/duplikat).`
      );
      setCsvText("");
      setCsvFile(null);
      await loadAll();
    } catch (err) {
      showFeedback(
        "error",
        err instanceof ApiError ? err.message : "Gagal mengimpor CSV soal eksisting."
      );
    } finally {
      setSaving(false);
    }
  }

  const tabs: { id: TabId; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
    { id: "ikon", label: `Katalog Ikon (${icons.length})`, icon: Sparkles },
    { id: "bobot", label: "Bobot Skor & Mode Netral", icon: Sliders },
    { id: "pastel", label: "Warna Pastel Kartu", icon: Palette },
    { id: "impor", label: `Soal Eksisting (${existingQuestions.length})`, icon: Database },
  ];

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold text-brand-navy">
            Pengaturan dan Katalog Ikon
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Kelola katalog ikon Twemoji (nama, sinonim, deskripsi netral), bobot
            skor kesulitan, warna pastel kartu soal, dan impor daftar soal yang
            sudah ada.
          </p>
        </div>

        {feedback && (
          <div
            role={feedback.type === "error" ? "alert" : "status"}
            aria-live="polite"
            className={`flex items-start gap-2.5 rounded-xl border px-4 py-3 text-sm font-medium ${
              feedback.type === "error"
                ? "border-rose-300 bg-rose-50 text-rose-900"
                : "border-emerald-300 bg-emerald-50 text-emerald-950"
            }`}
          >
            {feedback.type === "error" ? (
              <AlertCircle className="h-5 w-5 shrink-0 mt-0.5 text-rose-700" aria-hidden="true" />
            ) : (
              <CheckCircle2 className="h-5 w-5 shrink-0 mt-0.5 text-emerald-700" aria-hidden="true" />
            )}
            <span>{feedback.message}</span>
          </div>
        )}

        {/* Tab navigasi aksesibel */}
        <div
          role="tablist"
          aria-label="Bagian pengaturan"
          className="flex flex-wrap gap-2 border-b border-slate-200 pb-3"
        >
          {tabs.map((tab) => {
            const Icon = tab.icon;
            const selected = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                role="tab"
                type="button"
                id={`tab-${tab.id}`}
                aria-selected={selected}
                aria-controls={`panel-${tab.id}`}
                onClick={() => setActiveTab(tab.id)}
                className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold transition-colors ${
                  selected
                    ? "bg-brand-navy text-white shadow-sm"
                    : "bg-white text-slate-700 border border-slate-200 hover:bg-slate-50"
                }`}
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>

        {loading ? (
          <div
            role="status"
            className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-600"
          >
            Memuat pengaturan dan katalog ikon...
          </div>
        ) : (
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            {/* Tab 1: Katalog Ikon */}
            {activeTab === "ikon" && (
              <div
                role="tabpanel"
                id="panel-ikon"
                aria-labelledby="tab-ikon"
                className="space-y-5"
              >
                <TokenUsagePanel
                  usage={tokenUsage}
                  loading={loadingUsage}
                  onRefresh={refreshUsage}
                  availableModels={settings?.gemini_available_models}
                  onSelectModel={(model) =>
                    handleUpdateAiSettings({ gemini_model: model })
                  }
                />
                <IconCatalogManager
                  icons={icons}
                  onChanged={loadAll}
                  onFeedback={showFeedback}
                  runtimeSettings={settings}
                  tokenUsage={tokenUsage}
                  onUpdateRuntimeSettings={handleUpdateAiSettings}
                  onTokenUsageChange={setTokenUsage}
                  onRefreshUsage={refreshUsage}
                />
              </div>
            )}

            {/* Tab 2: Bobot Skor & Mode Netral */}
            {activeTab === "bobot" && settings && (
              <form
                role="tabpanel"
                id="panel-bobot"
                aria-labelledby="tab-bobot"
                onSubmit={handleSaveWeights}
                className="space-y-6 max-w-3xl"
              >
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 flex items-start justify-between gap-4">
                  <div>
                    <label
                      htmlFor="toggle-mode-netral"
                      className="text-sm font-bold text-brand-navy block"
                    >
                      Mode Deskripsi Visual Netral
                    </label>
                    <p className="text-xs text-slate-600 mt-0.5">
                      Bila aktif, deskripsi visual hanya menjelaskan bentuk, warna,
                      dan posisi tanpa menyebut nama benda ikon.
                    </p>
                  </div>
                  <input
                    id="toggle-mode-netral"
                    type="checkbox"
                    checked={settings.mode_netral}
                    onChange={(e) =>
                      setSettings({ ...settings, mode_netral: e.target.checked })
                    }
                    className="h-5 w-5 rounded border-slate-300 text-brand-navy mt-1"
                  />
                </div>

                {/* Pengaturan Model Gemini & Limit */}
                <div className="rounded-xl border border-[#DCE6CF] bg-studio-banner/50 p-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <p className="text-sm font-bold text-brand-navy">
                        Model AI &amp; Batas Limit Permintaan ({(settings.llm_provider || "mock").toUpperCase()})
                      </p>
                      <p className="text-xs text-slate-600 mt-0.5">
                        Atur apakah generate soal memakai batas laju ({settings.rate_limit_max ?? 10}x / {settings.rate_limit_window_seconds ?? 60} detik) atau tanpa limit.
                      </p>
                    </div>
                    <label className="inline-flex items-center gap-2 text-xs font-bold text-brand-ink cursor-pointer">
                      <input
                        type="checkbox"
                        checked={settings.rate_limit_enabled ?? true}
                        onChange={(e) =>
                          setSettings({
                            ...settings,
                            rate_limit_enabled: e.target.checked,
                          })
                        }
                        className="h-4 w-4 rounded border-slate-300 text-brand-navy"
                      />
                      <span>
                        {settings.rate_limit_enabled ?? true
                          ? "Pakai Limit (Aktif)"
                          : "Tanpa Limit (Unlimited)"}
                      </span>
                    </label>
                  </div>

                  {settings.llm_provider === "gemini" && (
                    <div className="space-y-1.5 pt-2 border-t border-[#DCE6CF]">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <label
                          htmlFor="settings-gemini-model"
                          className="text-xs font-semibold text-brand-ink"
                        >
                          Model Gemini Aktif
                        </label>
                        <select
                          id="settings-gemini-model"
                          value={settings.gemini_model || "auto"}
                          onChange={(e) =>
                            setSettings({
                              ...settings,
                              gemini_model: e.target.value,
                            })
                          }
                          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-brand-ink"
                        >
                          {(
                            settings.gemini_available_models || [
                              "auto",
                              "gemini-3.8-flash",
                              "gemini-3.5-flash-lite",
                              "gemini-3.6-flash",
                              "gemini-2.0-flash",
                              "gemini-3.1-flash-lite",
                              "gemini-2.5-flash",
                            ]
                          ).map((m) => (
                            <option key={m} value={m}>
                              {m === "auto" ? "Auto (Fallback)" : m}
                            </option>
                          ))}
                        </select>
                      </div>
                      {(settings.gemini_model || "auto") === "auto" && (
                        <p className="text-[11px] text-studio-muted">
                          Urutan Auto Fallback:{" "}
                          <span className="font-mono text-brand-ink">
                            {(
                              settings.gemini_fallback_order || [
                                "gemini-3.8-flash",
                                "gemini-3.5-flash-lite",
                                "gemini-3.6-flash",
                                "gemini-2.0-flash",
                              ]
                            ).join(" → ")}
                          </span>
                        </p>
                      )}
                    </div>
                  )}
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  {WEIGHT_FIELDS.map(({ key, label, hint }) => (
                    <div key={key} className="space-y-1">
                      <label
                        htmlFor={`weight-${key}`}
                        className="block text-sm font-semibold text-brand-ink"
                      >
                        {label}
                      </label>
                      <input
                        id={`weight-${key}`}
                        type="number"
                        min={0}
                        max={50}
                        value={settings.bobot_skor[key]}
                        onChange={(e) =>
                          setSettings({
                            ...settings,
                            bobot_skor: {
                              ...settings.bobot_skor,
                              [key]: Math.max(0, Number(e.target.value) || 0),
                            },
                          })
                        }
                        className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm font-semibold"
                      />
                      <p className="text-xs text-slate-500">{hint}</p>
                    </div>
                  ))}
                </div>

                <div>
                  <label
                    htmlFor="input-kesulitan-diizinkan"
                    className="block text-sm font-semibold text-brand-ink mb-1"
                  >
                    Tingkat Kesulitan yang Diizinkan (pisahkan koma)
                  </label>
                  <input
                    id="input-kesulitan-diizinkan"
                    type="text"
                    value={settings.kesulitan_diizinkan.join(", ")}
                    onChange={(e) =>
                      setSettings({
                        ...settings,
                        kesulitan_diizinkan: e.target.value
                          .split(",")
                          .map((s) => s.trim())
                          .filter(Boolean),
                      })
                    }
                    className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
                  />
                  <p className="text-xs text-slate-500 mt-1">
                    Contoh: Mudah, Sedang, Sulit (bisa ditambah Sangat sulit).
                  </p>
                </div>

                <div className="flex justify-end">
                  <button
                    type="submit"
                    disabled={saving}
                    className="inline-flex items-center gap-2 rounded-xl bg-brand-navy px-5 py-2.5 text-sm font-bold text-white hover:bg-brand-navy-dark disabled:opacity-60"
                  >
                    <Save className="h-4 w-4 text-brand-green" aria-hidden="true" />
                    <span>{saving ? "Menyimpan..." : "Simpan Pengaturan"}</span>
                  </button>
                </div>
              </form>
            )}

            {/* Tab 3: Warna Pastel */}
            {activeTab === "pastel" && settings && (
              <div
                role="tabpanel"
                id="panel-pastel"
                aria-labelledby="tab-pastel"
                className="space-y-6 max-w-2xl"
              >
                <div className="rounded-xl border border-[#DCE6CF] bg-studio-banner/60 p-4 space-y-3">
                  <div>
                    <h3 className="text-sm font-bold text-brand-ink">
                      Gaya Pewarnaan Ikon saat Pembuatan Soal
                    </h3>
                    <p className="text-xs text-studio-muted mt-0.5">
                      Pilih apakah ikon pada kartu 980×780 mempertahankan warna
                      asli objek Twemoji atau diwarnai ulang ke palet merah 4
                      warna.
                    </p>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <button
                      type="button"
                      disabled={saving}
                      onClick={() => handleSaveIconColorMode("natural")}
                      className={`rounded-xl border p-3.5 text-left transition-colors ${
                        (settings.gaya_warna_ikon || "natural") === "natural"
                          ? "border-brand-navy bg-white ring-2 ring-brand-navy/20"
                          : "border-[#D8E1D2] bg-white/70 hover:bg-white"
                      }`}
                    >
                      <p className="text-sm font-bold text-brand-ink">
                        Warna Asli Objek (Direkomendasikan)
                      </p>
                      <p className="text-xs text-studio-muted mt-1">
                        Warna asli Twemoji penuh (pisang kuning, daun hijau,
                        apel merah) dengan garis tepi tipis #6B2226.
                      </p>
                    </button>
                    <button
                      type="button"
                      disabled={saving}
                      onClick={() => handleSaveIconColorMode("red_monochrome")}
                      className={`rounded-xl border p-3.5 text-left transition-colors ${
                        settings.gaya_warna_ikon === "red_monochrome"
                          ? "border-brand-navy bg-white ring-2 ring-brand-navy/20"
                          : "border-[#D8E1D2] bg-white/70 hover:bg-white"
                      }`}
                    >
                      <p className="text-sm font-bold text-brand-ink">
                        Gaya Merah 4 Warna (Klasik)
                      </p>
                      <p className="text-xs text-studio-muted mt-1">
                        Palet monokrom putih, merah #D93A3C, merah tua #9C1F26,
                        dan garis tepi #6B2226 di latar krem.
                      </p>
                    </button>
                  </div>
                </div>

                <p className="text-sm text-slate-600">
                  Warna latar kartu soal rebus (bawaan latar krem{" "}
                  <code>#FDE5C9</code>).
                </p>

                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                  {settings.warna_pastel.map((hex) => (
                    <div
                      key={hex}
                      className="rounded-xl border border-slate-200 overflow-hidden bg-white shadow-sm"
                    >
                      <div
                        style={{ backgroundColor: hex }}
                        className="h-16 flex items-center justify-center font-bold text-brand-ink text-sm"
                      >
                        SI = GA +
                      </div>
                      <div className="flex items-center justify-between px-3 py-2">
                        <code className="text-xs font-bold text-slate-700">
                          {hex}
                        </code>
                        <button
                          type="button"
                          disabled={saving || settings.warna_pastel.length <= 1}
                          onClick={() =>
                            handleSavePastels(
                              settings.warna_pastel.filter((c) => c !== hex)
                            )
                          }
                          aria-label={`Hapus warna ${hex}`}
                          className="rounded p-1 text-rose-700 hover:bg-rose-50 disabled:opacity-40"
                        >
                          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>

                <div className="flex flex-wrap items-end gap-3 pt-2 border-t border-slate-100">
                  <div>
                    <label
                      htmlFor="picker-pastel"
                      className="block text-xs font-semibold text-slate-700 mb-1"
                    >
                      Tambah Warna Pastel Baru
                    </label>
                    <div className="flex items-center gap-2">
                      <input
                        id="picker-pastel"
                        type="color"
                        value={newPastel}
                        onChange={(e) => setNewPastel(e.target.value.toUpperCase())}
                        className="h-10 w-12 rounded-lg border border-slate-300 cursor-pointer"
                      />
                      <input
                        type="text"
                        aria-label="Kode hex warna pastel baru"
                        value={newPastel}
                        onChange={(e) => setNewPastel(e.target.value.toUpperCase())}
                        className="w-32 rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono"
                      />
                    </div>
                  </div>
                  <button
                    type="button"
                    disabled={saving}
                    onClick={() => {
                      if (!/^#[0-9A-F]{6}$/.test(newPastel)) {
                        showFeedback("error", "Format warna harus hex 6 digit, misal #FFE8CC.");
                        return;
                      }
                      if (settings.warna_pastel.includes(newPastel)) {
                        showFeedback("error", `Warna ${newPastel} sudah ada dalam daftar.`);
                        return;
                      }
                      handleSavePastels([...settings.warna_pastel, newPastel]);
                    }}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-brand-navy px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-navy-dark disabled:opacity-60"
                  >
                    <Plus className="h-4 w-4 text-brand-green" aria-hidden="true" />
                    <span>Tambah Warna</span>
                  </button>
                </div>
              </div>
            )}

            {/* Tab 4: Impor Soal Eksisting CSV */}
            {activeTab === "impor" && (
              <div
                role="tabpanel"
                id="panel-impor"
                aria-labelledby="tab-impor"
                className="space-y-6"
              >
                <form
                  onSubmit={handleImportCsv}
                  className="space-y-4 max-w-2xl rounded-xl border border-slate-200 bg-slate-50 p-5"
                >
                  <h2 className="text-base font-bold text-brand-navy">
                    Impor Daftar Soal yang Sudah Ada (CSV)
                  </h2>
                  <p className="text-xs text-slate-600 leading-relaxed">
                    Daftar ini dipakai validator untuk menolak soal duplikat (tidak
                    membedakan huruf besar/kecil, spasi, maupun tanda hubung).
                    Kolom CSV minimal memiliki header <code>jawaban</code> atau{" "}
                    <code>jawaban_utama</code>.
                  </p>

                  <div>
                    <label
                      htmlFor="upload-csv"
                      className="block text-xs font-semibold text-slate-700 mb-1"
                    >
                      Unggah Berkas CSV
                    </label>
                    <input
                      id="upload-csv"
                      type="file"
                      accept=".csv,text/csv"
                      onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
                      className="block w-full text-sm text-slate-700 file:mr-3 file:rounded-lg file:border-0 file:bg-brand-navy file:px-3.5 file:py-2 file:text-xs file:font-semibold file:text-white hover:file:bg-brand-navy-dark"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="paste-csv"
                      className="block text-xs font-semibold text-slate-700 mb-1"
                    >
                      Atau Tempel Isi CSV Langsung
                    </label>
                    <textarea
                      id="paste-csv"
                      rows={4}
                      value={csvText}
                      onChange={(e) => setCsvText(e.target.value)}
                      placeholder={"jawaban,paket_id,sumber\nPAGAR MAKAN TANAMAN,1,admin\nNASI JADI BUBUR,1,admin"}
                      className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-mono"
                    />
                  </div>

                  <button
                    type="submit"
                    disabled={saving}
                    className="inline-flex items-center gap-2 rounded-xl bg-brand-green-dark px-5 py-2.5 text-sm font-bold text-white hover:bg-emerald-800 disabled:opacity-60"
                  >
                    <Upload className="h-4 w-4" aria-hidden="true" />
                    <span>{saving ? "Mengimpor..." : "Impor ke Basis Data"}</span>
                  </button>
                </form>

                <div className="space-y-2">
                  <h3 className="text-sm font-bold text-brand-ink">
                    Daftar Soal Eksisting ({existingQuestions.length})
                  </h3>
                  {existingQuestions.length === 0 ? (
                    <p className="text-xs text-slate-500">
                      Belum ada soal eksisting yang tercatat.
                    </p>
                  ) : (
                    <div className="max-h-72 overflow-y-auto rounded-xl border border-slate-200">
                      <table className="min-w-full text-left text-xs">
                        <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 sticky top-0">
                          <tr>
                            <th scope="col" className="px-3 py-2">Jawaban</th>
                            <th scope="col" className="px-3 py-2">Normalisasi</th>
                            <th scope="col" className="px-3 py-2">Sumber</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {existingQuestions.map((q) => (
                            <tr key={q.id}>
                              <td className="px-3 py-2 font-semibold text-brand-ink">
                                {q.jawaban}
                              </td>
                              <td className="px-3 py-2 font-mono text-slate-500">
                                {q.jawaban_norm}
                              </td>
                              <td className="px-3 py-2 text-slate-600">
                                {q.sumber}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </AppShell>
  );
}
