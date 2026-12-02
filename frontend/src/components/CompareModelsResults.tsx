"use client";

import React from "react";
import { AlertCircle, CheckCircle2, Download, XCircle } from "lucide-react";
import type { CompareModelResult } from "@/lib/types";

interface CompareModelsResultsProps {
  results: CompareModelResult[];
  targetKomposisi: Record<string, number>;
}

function escapeCsv(val: unknown): string {
  const str = String(val ?? "");
  if (/[",\n\r]/.test(str)) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

export function CompareModelsResults({
  results,
  targetKomposisi,
}: CompareModelsResultsProps) {
  if (!results || results.length === 0) return null;

  function handleExportCsv() {
    const headers = [
      "model",
      "provider",
      "status",
      "jumlah_soal",
      "struktur_lolos",
      "struktur_pesan",
      "input_tokens",
      "output_tokens",
      "total_tokens",
      "duration_ms",
      "error",
      "daftar_jawaban",
    ];
    const lines = [headers.join(",")];
    for (const r of results) {
      const answers = (r.drafts || [])
        .map((d) => `[Bab ${d.bab} #${d.urutan} ${d.kesulitan}] ${d.jawaban_utama}`)
        .join(" | ");
      lines.push(
        [
          r.model,
          r.provider,
          r.status,
          r.jumlah_soal,
          r.struktur_lolos ? "LOLOS" : "TIDAK_LOLOS",
          r.struktur_pesan,
          r.tokens_na ? "N/A" : r.input_tokens ?? "",
          r.tokens_na ? "N/A" : r.output_tokens ?? "",
          r.tokens_na ? "N/A" : r.total_tokens ?? "",
          r.duration_ms,
          r.error || "",
          answers,
        ]
          .map(escapeCsv)
          .join(",")
      );
    }
    const blob = new Blob([lines.join("\n")], {
      type: "text/csv;charset=utf-8",
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `perbandingan_model_${Date.now()}.csv`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  return (
    <section
      aria-label="Hasil Perbandingan Model"
      className="rounded-2xl border border-[#DCE6CF] bg-white p-6 shadow-sm space-y-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-brand-navy">
            Hasil Perbandingan Model
          </h2>
          <p className="text-xs text-studio-muted mt-0.5">
            Target komposisi:{" "}
            {Object.entries(targetKomposisi)
              .map(([k, v]) => `${k} ${v}`)
              .join(" · ")}
          </p>
        </div>

        <button
          type="button"
          onClick={handleExportCsv}
          className="inline-flex items-center gap-1.5 rounded-xl bg-brand-navy px-4 py-2 text-xs font-bold text-white hover:bg-brand-navy-dark"
        >
          <Download className="h-4 w-4 text-studio-lime" aria-hidden="true" />
          <span>Ekspor CSV</span>
        </button>
      </div>

      {/* Tabel ringkasan di atas */}
      <div className="overflow-x-auto rounded-xl border border-slate-200">
        <table className="w-full text-left text-xs border-collapse">
          <thead className="bg-studio-banner/60 text-brand-ink">
            <tr>
              <th className="px-3.5 py-2.5 font-bold">Model</th>
              <th className="px-3.5 py-2.5 font-bold">Jumlah Soal</th>
              <th className="px-3.5 py-2.5 font-bold">Cek Struktur</th>
              <th className="px-3.5 py-2.5 font-bold">Token (In / Out / Total)</th>
              <th className="px-3.5 py-2.5 font-bold">Waktu</th>
              <th className="px-3.5 py-2.5 font-bold">Error</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {results.map((r) => (
              <tr key={r.requested_model} className="hover:bg-slate-50/70">
                <td className="px-3.5 py-2.5 font-bold text-brand-navy">
                  <span>{r.model}</span>
                  <span className="block text-[10px] font-normal text-studio-muted uppercase">
                    {r.provider}
                  </span>
                </td>
                <td className="px-3.5 py-2.5 font-semibold">
                  {r.jumlah_soal} soal
                </td>
                <td className="px-3.5 py-2.5">
                  {r.struktur_lolos ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-bold text-emerald-900">
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Lolos</span>
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 rounded-full bg-rose-100 px-2.5 py-0.5 text-[11px] font-bold text-rose-900">
                      <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Tidak Lolos</span>
                    </span>
                  )}
                </td>
                <td className="px-3.5 py-2.5 font-mono text-[11px]">
                  {r.status === "error"
                    ? "-"
                    : r.tokens_na
                      ? "N/A (Mock)"
                      : `${(r.input_tokens ?? 0).toLocaleString("id-ID")} / ${(r.output_tokens ?? 0).toLocaleString("id-ID")} / ${(r.total_tokens ?? 0).toLocaleString("id-ID")}`}
                </td>
                <td className="px-3.5 py-2.5 font-semibold">
                  {(r.duration_ms / 1000).toFixed(2)} dtk
                </td>
                <td className="px-3.5 py-2.5 text-rose-700 max-w-[240px] truncate" title={r.error || ""}>
                  {r.error || "-"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Hasil berdampingan per model */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {results.map((r) => (
          <article
            key={r.requested_model}
            className="rounded-xl border border-slate-200 bg-studio-bg/40 p-4 space-y-3"
          >
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-2.5">
              <div>
                <h3 className="text-sm font-bold text-brand-navy">{r.model}</h3>
                <p className="text-[11px] text-studio-muted uppercase">
                  {r.provider} · {(r.duration_ms / 1000).toFixed(2)} dtk ·{" "}
                  {r.tokens_na ? "Token: N/A" : `Token: ${r.total_tokens ?? 0}`}
                </p>
              </div>
              <span
                className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                  r.status === "error"
                    ? "bg-rose-100 text-rose-900"
                    : r.struktur_lolos
                      ? "bg-emerald-100 text-emerald-900"
                      : "bg-amber-100 text-amber-900"
                }`}
              >
                {r.status === "error"
                  ? "Error"
                  : r.struktur_lolos
                    ? "Struktur Lolos"
                    : "Struktur Perlu Cek"}
              </span>
            </div>

            {r.error ? (
              <div className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-900">
                <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
                <span>{r.error}</span>
              </div>
            ) : (
              <>
                <p className="text-xs text-slate-700">{r.struktur_pesan}</p>
                <div className="max-h-72 overflow-y-auto space-y-2 pr-1">
                  {r.drafts.map((d) => (
                    <div
                      key={`${r.requested_model}-${d.urutan}`}
                      className="rounded-lg border border-slate-200 bg-white p-2.5 text-xs space-y-1"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-brand-ink">
                          Bab {d.bab} #{d.urutan} · {d.jawaban_utama}
                        </span>
                        <span className="rounded bg-brand-navy-light px-1.5 py-0.5 text-[10px] font-bold text-brand-navy">
                          {d.kesulitan}
                        </span>
                      </div>
                      <p className="text-[11px] text-studio-muted">
                        {d.petunjuk}
                      </p>
                    </div>
                  ))}
                </div>
              </>
            )}
          </article>
        ))}
      </div>
    </section>
  );
}
