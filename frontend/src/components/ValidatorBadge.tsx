"use client";

import React from "react";
import { AlertTriangle, CheckCircle2, XCircle } from "lucide-react";
import type { DraftValidation } from "@/lib/types";

interface ValidatorBadgeProps {
  validasi?: DraftValidation | null;
  showDetails?: boolean;
}

const RULE_LABELS: Record<string, string> = {
  format_jawaban: "Format jawaban",
  panjang_dan_kata: "Batas huruf & kata",
  duplikat: "Cek duplikat",
  aturan_rebus: "Aturan huruf rebus",
  kebocoran_teks: "Kebocoran petunjuk/deskripsi",
  varian_jawaban: "Varian jawaban",
};

export function ValidatorBadge({
  validasi,
  showDetails = true,
}: ValidatorBadgeProps) {
  const status = validasi?.status || "gagal";

  const config =
    status === "lolos"
      ? {
          label: "Lolos validasi",
          bg: "bg-emerald-50 border-emerald-300 text-emerald-900",
          badge: "bg-emerald-700 text-white",
          Icon: CheckCircle2,
        }
      : status === "perlu_ditinjau"
        ? {
            label: "Perlu ditinjau",
            bg: "bg-amber-50 border-amber-300 text-amber-950",
            badge: "bg-amber-600 text-white",
            Icon: AlertTriangle,
          }
        : {
            label: "Gagal validasi",
            bg: "bg-rose-50 border-rose-300 text-rose-950",
            badge: "bg-rose-700 text-white",
            Icon: XCircle,
          };

  const Icon = config.Icon;
  const pesanList = validasi?.pesan || [];
  const aturanEntries = Object.entries(validasi?.aturan || {});

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <span
          role="status"
          aria-label={`Status validator: ${config.label}`}
          className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ${config.badge}`}
        >
          <Icon className="h-3.5 w-3.5" aria-hidden="true" />
          <span>{config.label}</span>
        </span>

        {validasi?.duplikat && (
          <span className="inline-flex items-center rounded-full bg-rose-100 px-2.5 py-0.5 text-xs font-semibold text-rose-900 border border-rose-300">
            Duplikat
          </span>
        )}
        {validasi?.bocor && (
          <span className="inline-flex items-center rounded-full bg-rose-100 px-2.5 py-0.5 text-xs font-semibold text-rose-900 border border-rose-300">
            Teks bocor
          </span>
        )}
      </div>

      {showDetails && pesanList.length > 0 && (
        <div
          role={status === "gagal" ? "alert" : "status"}
          className={`rounded-lg border p-3 text-xs space-y-1 ${config.bg}`}
        >
          <p className="font-semibold">Rincian pemeriksaan validator:</p>
          <ul className="list-disc pl-4 space-y-0.5">
            {aturanEntries
              .filter(([, r]) => r.status !== "lolos")
              .map(([key, r]) => (
                <li key={key}>
                  <strong>{RULE_LABELS[key] || key}:</strong> {r.pesan}
                </li>
              ))}
          </ul>
        </div>
      )}
    </div>
  );
}
