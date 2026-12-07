"use client";

import React, { useState } from "react";
import { Activity, Clock, Cpu, Gauge, RefreshCw, ShieldCheck } from "lucide-react";
import type { ModelQuotaStatus, TokenUsageSnapshot } from "@/lib/types";

interface TokenUsagePanelProps {
  usage: TokenUsageSnapshot | null;
  loading?: boolean;
  onRefresh?: () => void;
  availableModels?: string[];
  onSelectModel?: (model: string) => Promise<void> | void;
}

function formatNum(val: number | null | undefined): string {
  if (val === null || val === undefined) return "N/A";
  return val.toLocaleString("id-ID");
}

function formatDuration(ms: number | null | undefined): string {
  if (ms === null || ms === undefined) return "-";
  if (ms >= 1000) return `${(ms / 1000).toFixed(2)} dtk (${ms} ms)`;
  return `${ms} ms`;
}

function formatCooldownTime(iso: string | null | undefined): string {
  if (!iso) return "-";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return parsed.toLocaleTimeString("id-ID", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

export function TokenUsagePanel({
  usage,
  loading = false,
  onRefresh,
  availableModels,
  onSelectModel,
}: TokenUsagePanelProps) {
  const [updatingModel, setUpdatingModel] = useState(false);

  const last = usage?.last_call ?? null;
  const isLastMock = Boolean(last?.tokens_na || last?.provider === "mock");
  const activeProviderRaw = (usage?.provider || last?.provider || "mock").toLowerCase();
  const activeProvider = activeProviderRaw.toUpperCase();

  const geminiSetting = usage?.gemini_model_setting;
  const isAutoMode =
    activeProviderRaw === "gemini" &&
    (geminiSetting === "auto" || usage?.model === "auto" || usage?.model === "Auto (Fallback)");

  const configuredModel =
    activeProviderRaw === "gemini"
      ? isAutoMode
        ? "Auto (Fallback)"
        : geminiSetting || (usage?.model === "auto" ? "Auto (Fallback)" : usage?.model) || "Auto (Fallback)"
      : usage?.model || last?.model || "mock";

  const activeModel = configuredModel;
  const fallbackFrom = last?.fallback_from || null;
  const fallbackStatus = usage?.fallback_status ?? [];
  const modelQuotas: ModelQuotaStatus[] = usage?.model_quotas ?? [];
  const selectedQuota = !isAutoMode ? (usage?.selected_model_quota ?? null) : null;

  const budget = Math.max(
    1,
    selectedQuota?.token_budget ?? usage?.token_budget ?? 1_000_000
  );
  const totalTerpakai = selectedQuota
    ? selectedQuota.tokens_used_today
    : (usage?.total_terpakai ?? 0);
  const sisaToken = selectedQuota
    ? selectedQuota.sisa_token
    : (usage?.sisa_token ?? budget);
  const remainingPct = Math.max(
    0,
    Math.min(100, Math.round((sisaToken / budget) * 100))
  );
  const usedPct = Math.max(0, Math.min(100, 100 - remainingPct));

  const barColor =
    selectedQuota?.status === "cooldown"
      ? "bg-amber-500"
      : remainingPct <= 15
        ? "bg-rose-600"
        : remainingPct <= 40
          ? "bg-amber-500"
          : "bg-brand-green";

  const rl = usage?.rate_limit;
  const limiterText = !rl
    ? "-"
    : !rl.enabled
      ? "Tanpa Limit"
      : `${rl.remaining_requests ?? rl.max_requests}/${rl.max_requests} per ${rl.window_seconds} dtk`;

  const selectableModels =
    availableModels && availableModels.length > 0
      ? availableModels
      : usage?.available_models && usage.available_models.length > 0
        ? usage.available_models
        : [];
  const currentSelectValue = geminiSetting || (isAutoMode ? "auto" : activeModel);

  async function handleSelectModel(nextModel: string) {
    if (!onSelectModel || updatingModel) return;
    setUpdatingModel(true);
    try {
      await onSelectModel(nextModel);
    } finally {
      setUpdatingModel(false);
    }
  }

  // Satukan status + sisa limit tiap model (pakai model_quotas bila tersedia, fallback ke fallback_status)
  const displayModelCards: Array<{
    model: string;
    status: string;
    cooldown_until: string | null;
    tokens_used_today?: number;
    requests_today?: number;
    sisa_token?: number;
    sisa_pct?: number;
  }> =
    modelQuotas.length > 0
      ? modelQuotas
      : fallbackStatus.map((f) => ({
          model: f.model,
          status: f.status,
          cooldown_until: f.cooldown_until,
        }));

  return (
    <section
      aria-label="Penggunaan Token"
      className="rounded-2xl border border-[#DCE6CF] bg-white p-5 shadow-sm space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
        <div className="flex flex-wrap items-center gap-2">
          <Activity className="h-4 w-4 text-brand-green" aria-hidden="true" />
          <h2 className="text-sm font-bold text-brand-navy">
            Penggunaan Token
          </h2>
          <span className="rounded-md bg-brand-navy-light px-2 py-0.5 text-[11px] font-bold text-brand-navy">
            {activeProvider} · {activeModel}
          </span>
          {last?.model && last.model !== activeModel && (
            <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-700">
              Terakhir: {last.model}
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {activeProviderRaw === "gemini" &&
            onSelectModel &&
            selectableModels.length > 0 && (
              <div className="flex items-center gap-1.5">
                <label
                  htmlFor="usage-select-gemini-model"
                  className="text-[11px] font-semibold text-studio-muted"
                >
                  Model AI:
                </label>
                <select
                  id="usage-select-gemini-model"
                  aria-label="Pilih Model AI di Penggunaan Token"
                  value={currentSelectValue}
                  disabled={loading || updatingModel}
                  onChange={(e) => handleSelectModel(e.target.value)}
                  className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold text-brand-ink"
                >
                  {selectableModels.map((m) => (
                    <option key={m} value={m}>
                      {m === "auto" ? "Auto (Fallback)" : m}
                    </option>
                  ))}
                </select>
              </div>
            )}

          {onRefresh && (
            <button
              type="button"
              disabled={loading}
              onClick={onRefresh}
              className="inline-flex items-center gap-1 text-xs font-semibold text-brand-navy hover:underline disabled:opacity-50"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
                aria-hidden="true"
              />
              <span>Segarkan</span>
            </button>
          )}
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        <div className="rounded-xl border border-slate-200 bg-studio-bg/50 px-3 py-2.5">
          <span className="flex items-center gap-1 text-[11px] font-semibold text-studio-muted">
            <Cpu className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Model</span>
          </span>
          <p className="mt-1 text-xs font-bold text-brand-ink truncate" title={activeModel}>
            {activeModel}
          </p>
          {last?.model && last.model !== activeModel && (
            <span className="mt-0.5 block text-[10px] text-studio-muted truncate" title={last.model}>
              Dipakai: {last.model}
            </span>
          )}
          {fallbackFrom && (
            <span
              className="mt-0.5 block text-[10px] font-semibold text-amber-700"
              title={`Fallback dari ${fallbackFrom}`}
            >
              Fallback dari {fallbackFrom}
            </span>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-studio-bg/50 px-3 py-2.5">
          <span className="block text-[11px] font-semibold text-studio-muted">
            Token Generate Terakhir
          </span>
          <p className="mt-1 text-sm font-extrabold text-brand-navy">
            {!last ? "-" : isLastMock ? "N/A" : formatNum(last.total_tokens)}
          </p>
          {last && !isLastMock && (
            <span className="block text-[10px] text-studio-muted">
              In {formatNum(last.input_tokens)} · Out {formatNum(last.output_tokens)}
            </span>
          )}
          {last && isLastMock && (
            <span className="block text-[10px] text-studio-muted">
              Mode Mock (tanpa kuota)
            </span>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-studio-bg/50 px-3 py-2.5">
          <span className="block text-[11px] font-semibold text-studio-muted">
            {selectedQuota
              ? `Terpakai (${selectedQuota.model})`
              : "Total Terpakai Hari Ini"}
          </span>
          <p className="mt-1 text-sm font-extrabold text-brand-ink">
            {formatNum(totalTerpakai)}
          </p>
          <span className="block text-[10px] text-studio-muted">
            dari {formatNum(budget)}
            {selectedQuota ? ` · ${selectedQuota.requests_today} req` : ""}
          </span>
        </div>

        <div className="rounded-xl border border-slate-200 bg-studio-bg/50 px-3 py-2.5">
          <span className="flex items-center gap-1 text-[11px] font-semibold text-studio-muted">
            <Gauge className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{selectedQuota ? "Sisa Limit Model" : "Sisa Token"}</span>
          </span>
          <p className="mt-1 text-sm font-extrabold text-brand-green-dark">
            {formatNum(sisaToken)}
          </p>
          <span className="block text-[10px] text-studio-muted">
            {selectedQuota?.status === "cooldown"
              ? `Cooldown sampai ${formatCooldownTime(selectedQuota.cooldown_until)}`
              : (selectedQuota?.sisa_token_sumber ?? usage?.sisa_token_sumber) === "provider"
                ? "Sisa asli provider"
                : `${remainingPct}% dari anggaran`}
          </span>
        </div>

        <div className="rounded-xl border border-slate-200 bg-studio-bg/50 px-3 py-2.5">
          <span className="flex items-center gap-1 text-[11px] font-semibold text-studio-muted">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Sisa Request Limiter</span>
          </span>
          <p className="mt-1 text-xs font-bold text-brand-ink">
            {limiterText}
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-studio-bg/50 px-3 py-2.5">
          <span className="flex items-center gap-1 text-[11px] font-semibold text-studio-muted">
            <Clock className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Waktu Respons</span>
          </span>
          <p className="mt-1 text-xs font-bold text-brand-ink">
            {last ? formatDuration(last.duration_ms) : "-"}
          </p>
        </div>
      </div>

      {/* Progress bar sisa token */}
      <div className="space-y-1">
        <div className="flex items-center justify-between text-[11px] font-semibold text-studio-muted">
          <span>
            {selectedQuota
              ? `Kapasitas Tersisa (${selectedQuota.model})`
              : "Kapasitas Token Harian Tersisa"}
          </span>
          <span>
            {formatNum(sisaToken)} / {formatNum(budget)} ({remainingPct}% tersisa · {usedPct}% terpakai)
          </span>
        </div>
        <div
          role="progressbar"
          aria-label="Sisa token harian"
          aria-valuenow={remainingPct}
          aria-valuemin={0}
          aria-valuemax={100}
          className="h-2.5 w-full rounded-full bg-slate-100 border border-slate-200 overflow-hidden"
        >
          <div
            className={`h-full rounded-full transition-all duration-300 ${barColor}`}
            style={{ width: `${remainingPct}%` }}
          />
        </div>
      </div>

      {displayModelCards.length > 0 && (
        <div
          aria-label="Status Urutan Fallback Model Gemini"
          className="rounded-xl border border-[#DCE6CF] bg-studio-bg/40 px-3 py-2.5 space-y-2"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-bold text-brand-ink">
            <span>Status Urutan Fallback Gemini &amp; Sisa Limit per Model</span>
            <div className="flex items-center gap-2">
              {isAutoMode && (
                <span className="rounded bg-brand-navy-light px-1.5 py-0.5 text-[10px] font-bold text-brand-navy">
                  Auto (Fallback) Aktif
                </span>
              )}
              {onSelectModel && !isAutoMode && (
                <button
                  type="button"
                  disabled={loading || updatingModel}
                  onClick={() => handleSelectModel("auto")}
                  className="rounded border border-brand-navy/30 bg-white px-2 py-0.5 text-[10px] font-bold text-brand-navy hover:bg-brand-navy-light"
                >
                  Aktifkan Auto (Fallback)
                </button>
              )}
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2">
            {displayModelCards.map((item, idx) => {
              const isCooldown = item.status === "cooldown";
              const isSelected = !isAutoMode && geminiSetting === item.model;
              const isLastUsed = last?.model === item.model;
              const Wrapper = onSelectModel ? "button" : "div";
              return (
                <Wrapper
                  key={item.model}
                  {...(onSelectModel
                    ? {
                        type: "button" as const,
                        disabled: loading || updatingModel,
                        onClick: () => handleSelectModel(item.model),
                      }
                    : {})}
                  className={`text-left rounded-lg border px-2.5 py-2 text-[11px] transition-colors ${
                    isSelected
                      ? "border-brand-navy bg-white ring-2 ring-brand-navy/20"
                      : isCooldown
                        ? "border-amber-300 bg-amber-50 text-amber-900"
                        : "border-emerald-200 bg-emerald-50/70 text-emerald-950 hover:bg-emerald-50"
                  }`}
                >
                  <div className="flex items-center justify-between gap-1.5">
                    <span className="font-mono font-bold truncate" title={item.model}>
                      {idx + 1}. {item.model}
                    </span>
                    <span
                      className={`shrink-0 rounded px-1.5 py-0.5 text-[10px] font-bold ${
                        isCooldown
                          ? "bg-amber-200/80 text-amber-950"
                          : "bg-emerald-200/80 text-emerald-950"
                      }`}
                    >
                      {isCooldown
                        ? `Cooldown sampai ${formatCooldownTime(item.cooldown_until)}`
                        : "Aktif"}
                    </span>
                  </div>
                  {(item.sisa_token !== undefined || isSelected || isLastUsed) && (
                    <div className="mt-1 flex flex-wrap items-center justify-between gap-1 text-[10px] text-slate-600">
                      {item.sisa_token !== undefined && (
                        <span>
                          Sisa{" "}
                          <strong className="text-brand-ink">
                            {formatNum(item.sisa_token)}
                          </strong>{" "}
                          ({item.sisa_pct ?? 100}%) · {item.requests_today ?? 0} req
                        </span>
                      )}
                      {isSelected ? (
                        <span className="font-bold text-brand-navy">Dipilih</span>
                      ) : isLastUsed ? (
                        <span className="font-semibold text-brand-green-dark">Terakhir dipakai</span>
                      ) : null}
                    </div>
                  )}
                </Wrapper>
              );
            })}
          </div>
        </div>
      )}
    </section>
  );
}
