"use client";

import React, { useMemo, useState } from "react";
import {
  Cpu,
  Edit2,
  Loader2,
  Plus,
  Save,
  Search,
  Sparkles,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import {
  ApiError,
  createIcon,
  deleteIcon,
  generateIconBatch,
  generateIconSuggestion,
  updateIcon,
} from "@/lib/api";
import { twemojiSvgUrl } from "@/lib/composition";
import type { IconItem, RuntimeSettings, TokenUsageSnapshot } from "@/lib/types";

interface IconCatalogManagerProps {
  icons: IconItem[];
  onChanged: () => Promise<void>;
  onFeedback: (type: "success" | "error", msg: string) => void;
  runtimeSettings?: RuntimeSettings | null;
  tokenUsage?: TokenUsageSnapshot | null;
  onUpdateRuntimeSettings?: (patch: Partial<RuntimeSettings>) => Promise<void>;
  onTokenUsageChange?: (usage: TokenUsageSnapshot) => void;
  onRefreshUsage?: () => Promise<void>;
}

const GEMINI_ICON_MODEL_OPTIONS = [
  "auto",
  "gemini-3.8-flash",
  "gemini-3.5-flash-lite",
  "gemini-3.6-flash",
  "gemini-2.0-flash",
  "gemini-3.1-flash-lite",
  "gemini-2.5-flash",
];

const EMPTY_FORM = {
  kode_hex: "",
  nama_id: "",
  kata_utama: "",
  ambigu: false,
  sinonim: "",
  nama_en: "",
  deskripsi_netral: "",
  deskripsi_netral_en: "",
  tag: "benda",
};

export function IconCatalogManager({
  icons,
  onChanged,
  onFeedback,
  runtimeSettings = null,
  tokenUsage = null,
  onUpdateRuntimeSettings,
  onTokenUsageChange,
  onRefreshUsage,
}: IconCatalogManagerProps) {
  const [search, setSearch] = useState("");
  const [showAddForm, setShowAddForm] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [svgContent, setSvgContent] = useState("");
  const [svgFileName, setSvgFileName] = useState("");
  const [genQuery, setGenQuery] = useState("");
  const [genArahan, setGenArahan] = useState("");
  const [genMode, setGenMode] = useState<"twemoji" | "ai_svg">("ai_svg");
  const [batchQuery, setBatchQuery] = useState("");
  const [batchCount, setBatchCount] = useState(50);
  const [batchUseAiSvg, setBatchUseAiSvg] = useState(false);
  const [generatingBatch, setGeneratingBatch] = useState(false);
  const [generatingIcon, setGeneratingIcon] = useState(false);
  const [updatingModel, setUpdatingModel] = useState(false);
  const [saving, setSaving] = useState(false);

  const llmProvider = (
    runtimeSettings?.llm_provider ||
    tokenUsage?.provider ||
    "mock"
  ).toLowerCase();
  const activeGeminiSetting =
    runtimeSettings?.gemini_model ||
    tokenUsage?.gemini_model_setting ||
    "auto";
  const activeModelName =
    llmProvider === "gemini"
      ? activeGeminiSetting
      : runtimeSettings?.llm_model || tokenUsage?.model || llmProvider;
  const activeModelLabel =
    activeModelName === "auto" ? "Auto (Fallback)" : activeModelName;
  const geminiModels =
    runtimeSettings?.gemini_available_models || GEMINI_ICON_MODEL_OPTIONS;
  const fallbackStatus =
    tokenUsage?.fallback_status && tokenUsage.fallback_status.length > 0
      ? tokenUsage.fallback_status
      : (runtimeSettings?.gemini_fallback_order || []).map((m) => ({
          model: m,
          status: "aktif",
          cooldown_until: null,
        }));
  const lastCall = tokenUsage?.last_call ?? null;

  async function handleModelChange(nextModel: string) {
    if (!onUpdateRuntimeSettings) return;
    setUpdatingModel(true);
    try {
      await onUpdateRuntimeSettings({ gemini_model: nextModel });
      await onRefreshUsage?.();
    } catch (err) {
      onFeedback(
        "error",
        err instanceof ApiError
          ? err.message
          : "Gagal mengubah model Gemini untuk generate ikon."
      );
    } finally {
      setUpdatingModel(false);
    }
  }

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return icons;
    return icons.filter((ic) => {
      const hay = [
        ic.kode_hex,
        ic.nama_id,
        ic.nama_en,
        ic.deskripsi_netral,
        ...ic.sinonim,
        ...ic.tag,
      ]
        .join(" ")
        .toLowerCase();
      return hay.includes(q);
    });
  }, [icons, search]);

  function startEdit(icon: IconItem) {
    setEditingId(icon.id);
    setShowAddForm(true);
    setForm({
      kode_hex: icon.kode_hex,
      nama_id: icon.nama_id,
      kata_utama: icon.kata_utama || icon.nama_id,
      ambigu: Boolean(icon.ambigu),
      sinonim: (icon.sinonim || []).join(", "),
      nama_en: icon.nama_en || "",
      deskripsi_netral: icon.deskripsi_netral,
      deskripsi_netral_en: icon.deskripsi_netral_en || "",
      tag: (icon.tag || []).join(", "),
    });
  }

  function resetForm() {
    setEditingId(null);
    setShowAddForm(false);
    setForm(EMPTY_FORM);
    setSvgContent("");
    setSvgFileName("");
    setGenQuery("");
    setGenArahan("");
  }

  async function handleGenerateIcon() {
    if (!genQuery.trim()) {
      onFeedback("error", "Ketik nama benda terlebih dahulu untuk generate ikon.");
      return;
    }
    setGeneratingIcon(true);
    try {
      const res = await generateIconSuggestion(
        genQuery.trim(),
        genMode,
        genArahan.trim()
      );
      const s = res.suggestion;
      setForm({
        kode_hex: s.kode_hex || "",
        nama_id: s.nama_id || "",
        kata_utama: s.kata_utama || s.nama_id || "",
        ambigu: Boolean(s.ambigu),
        sinonim: (s.sinonim || []).join(", "),
        nama_en: s.nama_en || "",
        deskripsi_netral: s.deskripsi_netral || "",
        deskripsi_netral_en: s.deskripsi_netral_en || "",
        tag: (s.tag || []).join(", "),
      });
      if (genMode === "ai_svg" && s.svg_content) {
        setSvgContent(s.svg_content);
        setSvgFileName(`${s.kode_hex || "ai_asset"}.svg (AI)`);
      } else {
        setSvgContent("");
        setSvgFileName("");
      }
      if (res.token_usage && onTokenUsageChange) {
        onTokenUsageChange(res.token_usage);
      } else {
        await onRefreshUsage?.();
      }
      onFeedback(
        "success",
        res.already_exists
          ? `Detail ikon '${s.nama_id}' (${s.kode_hex}) ditemukan, namun kode_hex ini sudah ada di katalog.`
          : genMode === "ai_svg"
            ? `Aset SVG AI untuk '${s.nama_id}' (${s.kode_hex}) berhasil dibuat. Periksa pratinjau lalu klik Simpan Ikon.`
            : `Detail ikon '${s.nama_id}' (${s.kode_hex}) berhasil digenerate${
                res.svg_cached ? " & SVG Twemoji terunduh" : ""
              }. Periksa lalu klik Simpan Ikon.`
      );
    } catch (err) {
      await onRefreshUsage?.();
      onFeedback(
        "error",
        err instanceof ApiError ? err.message : "Gagal generate ikon otomatis."
      );
    } finally {
      setGeneratingIcon(false);
    }
  }

  async function handleGenerateBatch(overrideCount?: number, overrideQuery?: string) {
    const targetCount = overrideCount ?? batchCount;
    const targetQuery = (overrideQuery ?? batchQuery).trim();
    setGeneratingBatch(true);
    try {
      const res = await generateIconBatch(
        targetQuery,
        targetCount,
        batchUseAiSvg
      );
      if (res.token_usage && onTokenUsageChange) {
        onTokenUsageChange(res.token_usage);
      } else {
        await onRefreshUsage?.();
      }
      onFeedback(
        "success",
        `Berhasil membuat & menyimpan ${res.created_count} ikon/aset baru yang belum ada di katalog${
          res.created.length > 0
            ? ` (${res.created.slice(0, 8).join(", ")}${
                res.created.length > 8 ? `, +${res.created.length - 8} lainnya` : ""
              })`
            : ""
        }${res.skipped_count ? ` · ${res.skipped_count} duplikat dilewati` : ""}.`
      );
      setBatchQuery("");
      await onChanged();
    } catch (err) {
      await onRefreshUsage?.();
      onFeedback(
        "error",
        err instanceof ApiError ? err.message : "Gagal generate batch ikon AI."
      );
    } finally {
      setGeneratingBatch(false);
    }
  }

  async function handleSvgUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    const text = await file.text();
    if (!text.toLowerCase().includes("<svg")) {
      onFeedback("error", "File yang diunggah bukan berkas SVG yang valid.");
      return;
    }
    setSvgContent(text);
    setSvgFileName(file.name);
    if (!form.kode_hex.trim()) {
      const slug = file.name
        .replace(/\.svg$/i, "")
        .toLowerCase()
        .replace(/[^a-z0-9_-]+/g, "_");
      setForm((prev) => ({
        ...prev,
        kode_hex: `custom_${slug || Date.now()}`,
      }));
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      const payload = {
        kode_hex: form.kode_hex.trim().toLowerCase(),
        nama_id: form.nama_id.trim().toLowerCase(),
        kata_utama: (form.kata_utama || form.nama_id).trim().toLowerCase(),
        ambigu: Boolean(form.ambigu),
        sinonim: form.sinonim
          .split(",")
          .map((s) => s.trim().toLowerCase())
          .filter(Boolean),
        nama_en: form.nama_en.trim().toLowerCase(),
        deskripsi_netral: form.deskripsi_netral.trim(),
        deskripsi_netral_en: form.deskripsi_netral_en.trim(),
        tag: form.tag
          .split(",")
          .map((t) => t.trim().toLowerCase())
          .filter(Boolean),
        ...(svgContent ? { svg_content: svgContent } : {}),
      };

      if (editingId) {
        await updateIcon(editingId, payload);
        onFeedback("success", `Ikon "${payload.nama_id}" berhasil diperbarui.`);
      } else {
        await createIcon(payload);
        onFeedback("success", `Ikon "${payload.nama_id}" berhasil ditambahkan.`);
      }
      resetForm();
      await onChanged();
    } catch (err) {
      onFeedback(
        "error",
        err instanceof ApiError ? err.message : "Gagal menyimpan data ikon."
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(icon: IconItem) {
    setSaving(true);
    try {
      await deleteIcon(icon.id);
      onFeedback("success", `Ikon "${icon.nama_id}" dihapus.`);
      await onChanged();
    } catch (err) {
      onFeedback(
        "error",
        err instanceof ApiError ? err.message : "Gagal menghapus ikon."
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="relative flex-1 min-w-[240px] max-w-md">
          <Search
            className="h-4 w-4 text-slate-400 absolute left-3 top-3"
            aria-hidden="true"
          />
          <label htmlFor="cari-ikon" className="sr-only">
            Cari ikon berdasarkan nama, sinonim, kode hex, atau tag
          </label>
          <input
            id="cari-ikon"
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Cari ikon (nama, sinonim, kode hex, tag)..."
            className="w-full rounded-xl border border-slate-300 bg-white pl-9 pr-3 py-2 text-sm"
          />
        </div>

        <button
          type="button"
          onClick={() => {
            if (showAddForm) {
              resetForm();
            } else {
              setEditingId(null);
              setForm(EMPTY_FORM);
              setShowAddForm(true);
            }
          }}
          className="inline-flex items-center gap-1.5 rounded-[10px] bg-studio-terracotta px-4 py-2 text-sm font-bold text-white hover:bg-studio-terracotta-dark"
        >
          {showAddForm ? (
            <>
              <X className="h-4 w-4" aria-hidden="true" />
              <span>Tutup Formulir</span>
            </>
          ) : (
            <>
              <Plus className="h-4 w-4 text-studio-lime" aria-hidden="true" />
              <span>Generate / Tambah Ikon Baru</span>
            </>
          )}
        </button>
      </div>

      {showAddForm && (
        <form
          onSubmit={handleSubmit}
          className="rounded-2xl border border-[#DCE6CF] bg-studio-banner/60 p-5 space-y-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-bold text-brand-ink">
              {editingId
                ? "Edit Ikon Katalog"
                : "Generate Ikon Otomatis (AI + Twemoji) atau Unggah SVG Custom"}
            </h3>
          </div>

          {!editingId && (
            <div className="rounded-xl border border-[#D8E1D2] bg-white p-3.5 space-y-3">
              <div
                aria-label="Informasi Model AI Generate Ikon"
                className="rounded-lg border border-[#DCE6CF] bg-studio-banner/50 px-3 py-2 space-y-1.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2 text-xs font-bold text-brand-ink">
                    <Cpu className="h-3.5 w-3.5 text-brand-green" aria-hidden="true" />
                    <span>
                      Model AI Ikon:{" "}
                      <span className="uppercase">{llmProvider}</span>{" "}
                      <span className="font-mono text-brand-green-dark">
                        ({activeModelLabel})
                      </span>
                    </span>
                    {lastCall?.model && (
                      <span className="rounded bg-white border border-[#DCE6CF] px-2 py-0.5 text-[11px] font-semibold text-brand-navy">
                        Terakhir dipakai: <span className="font-mono">{lastCall.model}</span>
                      </span>
                    )}
                    {lastCall?.fallback_from && (
                      <span className="rounded bg-amber-100 border border-amber-300 px-2 py-0.5 text-[11px] font-bold text-amber-900">
                        Fallback dari {lastCall.fallback_from}
                      </span>
                    )}
                  </div>

                  {llmProvider === "gemini" && onUpdateRuntimeSettings && (
                    <div className="flex items-center gap-2">
                      <label
                        htmlFor="icon-select-gemini-model"
                        className="text-[11px] font-semibold text-brand-ink"
                      >
                        Pilih Model:
                      </label>
                      <select
                        id="icon-select-gemini-model"
                        aria-label="Pilihan Model Gemini Ikon"
                        value={activeGeminiSetting}
                        disabled={generatingIcon || generatingBatch || saving || updatingModel}
                        onChange={(e) => handleModelChange(e.target.value)}
                        className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold text-brand-ink"
                      >
                        {geminiModels.map((m) => (
                          <option key={m} value={m}>
                            {m === "auto" ? "Auto (Fallback)" : m}
                          </option>
                        ))}
                      </select>
                    </div>
                  )}
                </div>

                {llmProvider === "gemini" && fallbackStatus.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5 pt-1 border-t border-[#DCE6CF]/70">
                    <span className="text-[10px] font-bold text-studio-muted">
                      Urutan Anti-Limit:
                    </span>
                    {fallbackStatus.map((item, idx) => {
                      const isCooldown = item.status === "cooldown";
                      const quota = (tokenUsage?.model_quotas || []).find(
                        (q) => q.model === item.model
                      );
                      return (
                        <span
                          key={item.model}
                          className={`inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[10px] font-semibold border ${
                            isCooldown
                              ? "border-amber-300 bg-amber-50 text-amber-900"
                              : "border-emerald-200 bg-emerald-50 text-emerald-900"
                          }`}
                        >
                          <span>{idx + 1}.</span>
                          <span className="font-mono">{item.model}</span>
                          <span>· {isCooldown ? "Cooldown" : "Aktif"}</span>
                          {quota && (
                            <span className="text-slate-600">
                              ({quota.sisa_token.toLocaleString("id-ID")} · {quota.sisa_pct}%)
                            </span>
                          )}
                        </span>
                      );
                    })}
                  </div>
                )}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-bold text-brand-ink">
                  Mode Generate Ikon / Aset AI:
                </span>
                <div className="flex gap-1.5" role="group" aria-label="Mode generate ikon">
                  <button
                    type="button"
                    disabled={generatingIcon || saving}
                    onClick={() => setGenMode("twemoji")}
                    className={`rounded-lg px-2.5 py-1 text-xs font-bold border transition-colors ${
                      genMode === "twemoji"
                        ? "bg-brand-navy text-white border-brand-navy"
                        : "bg-white text-brand-ink border-slate-300 hover:bg-slate-50"
                    }`}
                  >
                    Twemoji + Metadata AI
                  </button>
                  <button
                    type="button"
                    disabled={generatingIcon || saving}
                    onClick={() => setGenMode("ai_svg")}
                    className={`rounded-lg px-2.5 py-1 text-xs font-bold border transition-colors ${
                      genMode === "ai_svg"
                        ? "bg-brand-green text-white border-brand-green"
                        : "bg-white text-brand-ink border-slate-300 hover:bg-slate-50"
                    }`}
                  >
                    Generate Aset SVG AI
                  </button>
                </div>
              </div>

              <div className="flex flex-wrap items-end gap-2">
                <div className="flex-1 min-w-[240px]">
                  <label
                    htmlFor="generate-icon-query"
                    className="block text-xs font-semibold text-brand-ink mb-1"
                  >
                    {genMode === "ai_svg"
                      ? "Objek Kartun Animasi 2D (SVG viewBox 512×512)"
                      : "Generate Otomatis dari Nama Benda (AI + Twemoji)"}
                  </label>
                  <input
                    id="generate-icon-query"
                    type="text"
                    value={genQuery}
                    onChange={(e) => setGenQuery(e.target.value)}
                    disabled={generatingIcon || saving}
                    placeholder={
                      genMode === "ai_svg"
                        ? "Contoh objek: ketupat, angklung, kompor, kucing..."
                        : "Contoh: pizza, penguin, stroberi, kaktus, gitar..."
                    }
                    className="w-full rounded-lg border border-slate-300 bg-studio-input px-3 py-2 text-sm"
                  />
                  {genMode === "ai_svg" && (
                    <input
                      id="generate-icon-arahan"
                      type="text"
                      value={genArahan}
                      onChange={(e) => setGenArahan(e.target.value)}
                      disabled={generatingIcon || saving}
                      placeholder="Arahan detail kartun (opsional): mis. anyaman hijau kuning dengan pita berkibar dan senyum ramah..."
                      className="mt-2 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
                    />
                  )}
                </div>
                <button
                  type="button"
                  disabled={generatingIcon || saving || !genQuery.trim()}
                  onClick={handleGenerateIcon}
                  className="min-h-[38px] inline-flex items-center gap-1.5 rounded-lg bg-studio-terracotta px-4 py-2 text-xs font-bold text-white hover:bg-studio-terracotta-dark disabled:opacity-50"
                >
                  {generatingIcon ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                      <span>Menggambar SVG AI...</span>
                    </>
                  ) : (
                    <>
                      <Sparkles className="h-3.5 w-3.5 text-studio-lime" aria-hidden="true" />
                      <span>
                        {genMode === "ai_svg" ? "Generate SVG AI" : "Generate Ikon"}
                      </span>
                    </>
                  )}
                </button>
              </div>

              {/* Generate Batch Banyak Ikon/Aset Sekaligus (hingga 50 random baru) */}
              <div className="pt-2.5 border-t border-slate-100 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <label
                    htmlFor="generate-batch-query"
                    className="block text-xs font-semibold text-brand-ink"
                  >
                    Generate Banyak Gambar Random / Batch (Otomatis Cek Belum Ada di Katalog)
                  </label>
                  <div className="flex items-center gap-1.5">
                    {[10, 25, 50].map((presetNum) => (
                      <button
                        key={presetNum}
                        type="button"
                        disabled={generatingBatch || saving}
                        onClick={() => setBatchCount(presetNum)}
                        className={`rounded-md px-2 py-0.5 text-[11px] font-bold border transition-colors ${
                          batchCount === presetNum
                            ? "bg-brand-green text-white border-brand-green"
                            : "bg-white text-brand-ink border-slate-300 hover:bg-slate-50"
                        }`}
                      >
                        {presetNum} {presetNum === 50 ? "Random" : ""}
                      </button>
                    ))}
                  </div>
                </div>
                <div className="flex flex-wrap items-end gap-2">
                  <div className="flex-1 min-w-[200px]">
                    <input
                      id="generate-batch-query"
                      type="text"
                      value={batchQuery}
                      onChange={(e) => setBatchQuery(e.target.value)}
                      disabled={generatingBatch || saving}
                      placeholder="Kosongkan untuk random baru, atau ketik tema / daftar benda dipisah koma..."
                      className="w-full rounded-lg border border-slate-300 bg-studio-input px-3 py-2 text-xs"
                    />
                  </div>
                  <div className="w-20">
                    <label
                      htmlFor="generate-batch-count"
                      className="block text-[11px] font-semibold text-slate-600 mb-1"
                    >
                      Jumlah (1–50)
                    </label>
                    <input
                      id="generate-batch-count"
                      type="number"
                      min={1}
                      max={50}
                      value={batchCount}
                      onChange={(e) =>
                        setBatchCount(Math.max(1, Math.min(50, Number(e.target.value) || 50)))
                      }
                      disabled={generatingBatch || saving}
                      className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs font-semibold"
                    />
                  </div>
                  <label className="inline-flex items-center gap-1.5 text-xs font-medium text-brand-ink pb-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={batchUseAiSvg}
                      onChange={(e) => setBatchUseAiSvg(e.target.checked)}
                      disabled={generatingBatch || saving}
                      className="rounded border-slate-300"
                    />
                    <span>SVG AI</span>
                  </label>
                  <button
                    type="button"
                    disabled={generatingBatch || saving}
                    onClick={() => handleGenerateBatch()}
                    className="min-h-[34px] inline-flex items-center gap-1.5 rounded-lg bg-brand-navy px-3.5 py-2 text-xs font-bold text-white hover:bg-brand-navy-dark disabled:opacity-50"
                  >
                    {generatingBatch ? (
                      <>
                        <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                        <span>Membuat {batchCount} gambar baru...</span>
                      </>
                    ) : (
                      <>
                        <Sparkles className="h-3.5 w-3.5 text-studio-lime" aria-hidden="true" />
                        <span>
                          {batchQuery.trim()
                            ? `Generate & Simpan (${batchCount})`
                            : `Generate ${batchCount} Random Baru`}
                        </span>
                      </>
                    )}
                  </button>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-100">
                <label className="inline-flex items-center gap-2 text-xs font-semibold text-brand-ink cursor-pointer">
                  <Upload className="h-3.5 w-3.5 text-studio-muted" aria-hidden="true" />
                  <span>Atau unggah file SVG custom:</span>
                  <input
                    type="file"
                    accept=".svg,image/svg+xml"
                    onChange={handleSvgUpload}
                    className="text-xs font-normal"
                  />
                </label>

                {form.kode_hex && (
                  <div className="inline-flex items-center gap-3 rounded-xl bg-[#FDE5C9] border border-[#E1E6DC] px-3 py-2 shadow-sm">
                    {svgContent ? (
                      <span
                        className="h-14 w-14 inline-flex items-center justify-center overflow-hidden [&>svg]:w-full [&>svg]:h-full"
                        dangerouslySetInnerHTML={{ __html: svgContent }}
                      />
                    ) : (
                      /* eslint-disable-next-line @next/next/no-img-element */
                      <img
                        src={
                          twemojiSvgUrl(form.kode_hex) ||
                          `/api/backend/icons/${encodeURIComponent(form.kode_hex)}/svg`
                        }
                        alt={`Pratinjau ${form.nama_id || form.kode_hex}`}
                        className="h-14 w-14 object-contain"
                      />
                    )}
                    <div className="text-xs">
                      <span className="block font-bold text-brand-ink">
                        {svgFileName ? `Custom: ${svgFileName}` : `Pratinjau (${form.kode_hex})`}
                      </span>
                      {form.kata_utama && (
                        <span className="text-[11px] text-studio-muted">
                          Kata utama: {form.kata_utama}
                        </span>
                      )}
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div>
              <label
                htmlFor="icon-hex"
                className="block text-xs font-semibold text-slate-700 mb-1"
              >
                Kode Hex Twemoji *
              </label>
              <input
                id="icon-hex"
                type="text"
                value={form.kode_hex}
                onChange={(e) => setForm({ ...form, kode_hex: e.target.value })}
                placeholder="Contoh: 1f9e9"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                required
              />
            </div>

            <div>
              <label
                htmlFor="icon-nama-id"
                className="block text-xs font-semibold text-slate-700 mb-1"
              >
                Kata Utama (Indonesia) *
              </label>
              <input
                id="icon-nama-id"
                type="text"
                value={form.nama_id}
                onChange={(e) =>
                  setForm({
                    ...form,
                    nama_id: e.target.value,
                    kata_utama: e.target.value,
                  })
                }
                placeholder="Contoh: bunga"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                required
              />
            </div>

            <div className="flex items-end pb-2">
              <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-700 cursor-pointer">
                <input
                  type="checkbox"
                  checked={form.ambigu}
                  onChange={(e) => setForm({ ...form, ambigu: e.target.checked })}
                  className="rounded border-slate-300 text-brand-navy"
                />
                <span>Ikon ambigu (hanya untuk Sulit)</span>
              </label>
            </div>

            <div>
              <label
                htmlFor="icon-sinonim"
                className="block text-xs font-semibold text-slate-700 mb-1"
              >
                Sinonim (pisahkan koma)
              </label>
              <input
                id="icon-sinonim"
                type="text"
                value={form.sinonim}
                onChange={(e) => setForm({ ...form, sinonim: e.target.value })}
                placeholder="jam, waktu"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label
                htmlFor="icon-tag"
                className="block text-xs font-semibold text-slate-700 mb-1"
              >
                Tag (pisahkan koma)
              </label>
              <input
                id="icon-tag"
                type="text"
                value={form.tag}
                onChange={(e) => setForm({ ...form, tag: e.target.value })}
                placeholder="hewan, populer, simbol"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
            </div>

            <div className="sm:col-span-2">
              <label
                htmlFor="icon-desc-id"
                className="block text-xs font-semibold text-slate-700 mb-1"
              >
                Deskripsi Netral (ID) — tanpa menyebut nama benda *
              </label>
              <textarea
                id="icon-desc-id"
                rows={2}
                value={form.deskripsi_netral}
                onChange={(e) =>
                  setForm({ ...form, deskripsi_netral: e.target.value })
                }
                placeholder="Jelaskan bentuk, warna, dan bagian tanpa menyebut nama bendanya."
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                required
              />
            </div>

            <div>
              <label
                htmlFor="icon-nama-en"
                className="block text-xs font-semibold text-slate-700 mb-1"
              >
                Nama Inggris
              </label>
              <input
                id="icon-nama-en"
                type="text"
                value={form.nama_en}
                onChange={(e) => setForm({ ...form, nama_en: e.target.value })}
                placeholder="hourglass"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label
                htmlFor="icon-desc-en"
                className="block text-xs font-semibold text-slate-700 mb-1"
              >
                Deskripsi Netral (EN)
              </label>
              <textarea
                id="icon-desc-en"
                rows={2}
                value={form.deskripsi_netral_en}
                onChange={(e) =>
                  setForm({ ...form, deskripsi_netral_en: e.target.value })
                }
                placeholder="Neutral visual description in English"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={resetForm}
              className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              Batal
            </button>
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-1.5 rounded-lg bg-brand-green-dark px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-800 disabled:opacity-60"
            >
              <Save className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{saving ? "Menyimpan..." : "Simpan Ikon"}</span>
            </button>
          </div>
        </form>
      )}

      <div className="text-xs text-slate-600 flex flex-wrap items-center justify-between gap-2">
        <span>
          Menampilkan <strong>{filtered.length}</strong> dari{" "}
          <strong>{icons.length}</strong> ikon.
        </span>
        <span>
          Sumber ikon: <strong>Twemoji</strong> (lisensi{" "}
          <a
            href="https://creativecommons.org/licenses/by/4.0/"
            target="_blank"
            rel="noreferrer"
            className="text-brand-navy underline"
          >
            CC-BY 4.0
          </a>
          ).
        </span>
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
        <table className="min-w-full text-left text-xs sm:text-sm">
          <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-600">
            <tr>
              <th scope="col" className="px-3 py-2.5">Ikon</th>
              <th scope="col" className="px-3 py-2.5">Nama &amp; Sinonim</th>
              <th scope="col" className="px-3 py-2.5">Deskripsi Netral</th>
              <th scope="col" className="px-3 py-2.5">Tag</th>
              <th scope="col" className="px-3 py-2.5 text-right">Aksi</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {filtered.map((ic) => (
              <tr key={ic.id} className="hover:bg-slate-50/70">
                <td className="px-3 py-2.5 whitespace-nowrap">
                  <div className="flex items-center gap-2">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={twemojiSvgUrl(ic.kode_hex) || ""}
                      alt={ic.nama_id}
                      className="h-7 w-7 object-contain"
                      loading="lazy"
                    />
                    <code className="text-[11px] text-slate-500">
                      {ic.kode_hex}
                    </code>
                  </div>
                </td>
                <td className="px-3 py-2.5">
                  <div className="flex items-center gap-1.5">
                    <span className="font-bold text-brand-ink">
                      {ic.kata_utama || ic.nama_id}
                    </span>
                    {ic.ambigu && (
                      <span className="rounded bg-amber-100 border border-amber-300 px-1.5 py-0.5 text-[10px] font-bold text-amber-900">
                        Ambigu
                      </span>
                    )}
                  </div>
                  {ic.sinonim.length > 0 && (
                    <div className="text-xs text-slate-500">
                      Sinonim: {ic.sinonim.join(", ")}
                    </div>
                  )}
                </td>
                <td className="px-3 py-2.5 text-xs text-slate-700 max-w-md">
                  {ic.deskripsi_netral}
                </td>
                <td className="px-3 py-2.5">
                  <div className="flex flex-wrap gap-1">
                    {ic.tag.map((t) => (
                      <span
                        key={t}
                        className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] font-medium text-slate-700"
                      >
                        {t}
                      </span>
                    ))}
                  </div>
                </td>
                <td className="px-3 py-2.5 text-right whitespace-nowrap">
                  <div className="inline-flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => startEdit(ic)}
                      aria-label={`Edit ikon ${ic.nama_id}`}
                      className="rounded-md border border-slate-200 p-1.5 text-brand-navy hover:bg-brand-navy-light"
                    >
                      <Edit2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      disabled={saving}
                      onClick={() => handleDelete(ic)}
                      aria-label={`Hapus ikon ${ic.nama_id}`}
                      className="rounded-md border border-rose-200 p-1.5 text-rose-700 hover:bg-rose-50"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
