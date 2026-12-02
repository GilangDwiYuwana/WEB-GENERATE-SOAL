"use client";

import React from "react";
import { Activity, Clock, Cpu, Gauge, RefreshCw, ShieldCheck } from "lucide-react";
import type { TokenUsageSnapshot } from "@/lib/types";

interface TokenUsagePanelProps {
  usage: TokenUsageSnapshot | null;
  loading?: boolean;
  onRefresh?: () => void;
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
}: TokenUsagePanelProps) {
  const budget = Math.max(1, usage?.token_budget ?? 1_000_000);
  const totalTerpakai = usage?.total_terpakai ?? 0;
  const sisaToken = usage?.sisa_token ?? budget;
  const remainingPct = Math.max(
    0,
    Math.min(100, Math.round((sisaToken / budget) * 100))
  );
  const usedPct = Math.max(0, Math.min(100, 100 - remainingPct));

  const last = usage?.last_call ?? null;
  const isLastMock = Boolean(last?.tokens_na || last?.provider === "mock");
  const fallbackDisplay =
    usage?.model === "auto" ? "Auto (Fallback)" : usage?.model;
  const activeModel = last?.model || fallbackDisplay || "mock";
  const activeProvider = (last?.provider || usage?.provider || "mock").toUpperCase();
  const fallbackFrom = last?.fallback_from || null;
  const fallbackStatus = usage?.fallback_status ?? [];

  const barColor =
    remainingPct <= 15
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

  return (
    <section
      aria-label="Penggunaan Token"
      className="rounded-2xl border border-[#DCE6CF] bg-white p-5 shadow-sm space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
        <div className="flex items-center gap-2">
          <Activity className="h-4 w-4 text-brand-green" aria-hidden="true" />
          <h2 className="text-sm font-bold text-brand-navy">
            Penggunaan Token
          </h2>
          <span className="rounded-md bg-brand-navy-light px-2 py-0.5 text-[11px] font-bold text-brand-navy">
            {activeProvider} · {activeModel}
          </span>
        </div>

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

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        <div className="rounded-xl border border-slate-200 bg-studio-bg/50 px-3 py-2.5">
          <span className="flex items-center gap-1 text-[11px] font-semibold text-studio-muted">
            <Cpu className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Model</span>
          </span>
          <p className="mt-1 text-xs font-bold text-brand-ink truncate" title={activeModel}>
            {activeModel}
          </p>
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
            Total Terpakai Hari Ini
          </span>
          <p className="mt-1 text-sm font-extrabold text-brand-ink">
            {formatNum(totalTerpakai)}
          </p>
          <span className="block text-[10px] text-studio-muted">
            dari {formatNum(budget)}
          </span>
        </div>

        <div className="rounded-xl border border-slate-200 bg-studio-bg/50 px-3 py-2.5">
          <span className="flex items-center gap-1 text-[11px] font-semibold text-studio-muted">
            <Gauge className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Sisa Token</span>
          </span>
          <p className="mt-1 text-sm font-extrabold text-brand-green-dark">
            {formatNum(sisaToken)}
          </p>
          <span className="block text-[10px] text-studio-muted">
            {usage?.sisa_token_sumber === "provider"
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
          <span>Kapasitas Token Harian Tersisa</span>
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

      {fallbackStatus.length > 0 && (
        <div
          aria-label="Status Urutan Fallback Model Gemini"
          className="rounded-xl border border-[#DCE6CF] bg-studio-bg/40 px-3 py-2.5 space-y-2"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-bold text-brand-ink">
            <span>Status Urutan Fallback Gemini</span>
            {usage?.gemini_model_setting === "auto" && (
              <span className="rounded bg-brand-navy-light px-1.5 py-0.5 text-[10px] font-bold text-brand-navy">
                Auto (Fallback) Aktif
              </span>
            )}
          </div>
          <div className="flex flex-wrap gap-2">
            {fallbackStatus.map((item, idx) => {
              const isCooldown = item.status === "cooldown";
              return (
                <div
                  key={item.model}
                  className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-[11px] font-semibold ${
                    isCooldown
                      ? "border-amber-300 bg-amber-50 text-amber-900"
                      : "border-emerald-200 bg-emerald-50 text-emerald-900"
                  }`}
                >
                  <span className="text-[10px] opacity-70">{idx + 1}.</span>
                  <span className="font-mono">{item.model}</span>
                  <span
                    className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${
                      isCooldown
                        ? "bg-amber-200/70 text-amber-950"
                        : "bg-emerald-200/70 text-emerald-950"
                    }`}
                  >
                    {isCooldown
                      ? `Cooldown sampai ${formatCooldownTime(item.cooldown_until)}`
                      : "Aktif"}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </section>
  );
}
