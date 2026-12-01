"use client";

import React from "react";
import { Download, ImageOff, Wrench } from "lucide-react";
import { twemojiSvgUrl } from "@/lib/composition";
import type { IconItem, RebusItem } from "@/lib/types";

const CREAM_BG = "#FDE5C9";

interface RebusCardPreviewProps {
  draftId: number;
  urutan: number;
  jawabanUtama: string;
  rebus: RebusItem[];
  gambarPath: string | null;
  warnaLatar?: string | null;
  gambarStatus: string;
  iconsById: Record<number, IconItem>;
  pastelColors?: string[];
  imageVersion?: number;
  busy?: boolean;
  onChangeBackground?: () => void;
  onDownloadImage?: () => void;
}

export function RebusCardPreview({
  draftId,
  jawabanUtama,
  rebus,
  gambarPath,
  warnaLatar,
  gambarStatus,
  iconsById,
  imageVersion = 0,
  busy = false,
  onDownloadImage,
}: RebusCardPreviewProps) {
  const bgColor = warnaLatar || CREAM_BG;

  if (gambarStatus === "gambar_manual") {
    return (
      <div
        className="rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 aspect-[980/780] flex flex-col items-center justify-center p-4 text-center"
        aria-label="Soal memerlukan gambar manual"
      >
        <ImageOff className="h-8 w-8 text-slate-500 mb-2" aria-hidden="true" />
        <p className="text-sm font-semibold text-brand-ink">
          Gambar Manual (English Rebus Teks)
        </p>
        <p className="text-xs text-slate-600 mt-1 max-w-sm">
          Format tampilan teks dibuat terpisah oleh desainer. Draf teks dan
          validasi tetap aktif.
        </p>
      </div>
    );
  }

  if (!rebus || rebus.length === 0 || gambarStatus === "butuh_susunan_manual") {
    return (
      <div
        className="rounded-xl border-2 border-dashed border-amber-400 bg-amber-50 aspect-[980/780] flex flex-col items-center justify-center p-4 text-center"
        aria-label="Soal membutuhkan susunan rebus manual"
      >
        <Wrench className="h-8 w-8 text-amber-700 mb-2" aria-hidden="true" />
        <p className="text-sm font-semibold text-amber-950">
          Butuh Susunan Manual
        </p>
        <p className="text-xs text-amber-900 mt-1 max-w-sm">
          Penyusun otomatis belum menemukan susunan 3–4 sel yang valid. Gunakan
          tombol &ldquo;Susun Rebus Manual&rdquo; untuk memilih ikon, coretan,
          dan sel huruf.
        </p>
      </div>
    );
  }

  const renderedImgUrl = gambarPath
    ? `/api/backend/drafts/${draftId}/image?v=${imageVersion}`
    : null;

  return (
    <div className="space-y-2">
      {renderedImgUrl ? (
        <div
          style={{ backgroundColor: bgColor }}
          className="rounded-xl overflow-hidden border border-slate-200 shadow-sm"
        >
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={renderedImgUrl}
            alt={`Kartu soal rebus ${jawabanUtama}`}
            className="w-full aspect-[980/780] object-contain block"
          />
        </div>
      ) : (
        <div
          style={{ backgroundColor: bgColor }}
          className={`rounded-xl border border-slate-200 aspect-[980/780] p-4 grid ${
            rebus.length === 1
              ? "grid-cols-1 grid-rows-1"
              : "grid-cols-2 grid-rows-2 gap-2"
          } place-items-center overflow-hidden`}
          aria-label={`Pratinjau kartu rebus ${rebus.length} sel`}
        >
          {rebus.map((cell, idx) => {
            const isSingleFull = rebus.length === 1;
            const isThirdOfThree = rebus.length === 3 && idx === 2;
            const icon = cell.ikon_id ? iconsById[cell.ikon_id] : undefined;
            const hex = cell.kode_hex || icon?.kode_hex;
            const svgUrl = twemojiSvgUrl(hex);

            return (
              <div
                key={idx}
                className={`relative flex flex-col items-center justify-center w-full h-full ${
                  isThirdOfThree ? "col-span-2" : ""
                }`}
              >
                {cell.tipe === "huruf" ? (
                  <span className="text-4xl font-extrabold text-[#D93A3C] drop-shadow-sm">
                    {cell.teks}
                  </span>
                ) : (
                  <div className="relative flex items-center justify-center">
                    {cell.coret && (
                      <span className="absolute -top-3 -left-5 rounded-full bg-white border-2 border-[#8A8A8A] px-2 py-0.5 text-xs font-bold text-[#8A8A8A] line-through decoration-[#D93A3C] decoration-2">
                        {cell.coret}
                      </span>
                    )}
                    {svgUrl ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={svgUrl}
                        alt={cell.kata || icon?.kata_utama || "ikon"}
                        className={
                          isSingleFull
                            ? "h-36 w-36 object-contain"
                            : "h-20 w-20 object-contain"
                        }
                      />
                    ) : (
                      <span className="text-xs font-bold text-[#9C1F26]">
                        {cell.kata}
                      </span>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 text-xs text-slate-600">
          <span
            className="inline-block h-4 w-4 rounded border border-slate-300"
            style={{ backgroundColor: bgColor }}
            aria-hidden="true"
          />
          <span className="font-mono text-[11px]">{bgColor}</span>
          <span className="text-slate-400">·</span>
          <span className="text-[11px]">
            980×780 PNG ·{" "}
            {rebus.length === 1 ? "1 full gambar" : `${rebus.length} sel`}
          </span>
        </div>

        {onDownloadImage && gambarPath && (
          <button
            type="button"
            disabled={busy}
            onClick={onDownloadImage}
            className="inline-flex items-center gap-1 rounded-lg border border-brand-navy/30 bg-brand-navy-light/60 px-2.5 py-1 text-xs font-semibold text-brand-navy hover:bg-brand-navy-light disabled:opacity-50"
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Unduh PNG</span>
          </button>
        )}
      </div>
    </div>
  );
}
