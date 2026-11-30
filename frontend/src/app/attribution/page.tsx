"use client";

import React from "react";
import Link from "next/link";
import { ArrowLeft, ExternalLink, ShieldCheck } from "lucide-react";
import { AppShell } from "@/components/AppShell";

export default function AttributionPage() {
  return (
    <AppShell>
      <div className="max-w-3xl mx-auto space-y-6">
        <Link
          href="/"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand-navy hover:underline"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Kembali ke Beranda</span>
        </Link>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 sm:p-8 shadow-sm space-y-6">
          <div className="flex items-start gap-3">
            <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-brand-navy-light text-brand-navy shrink-0">
              <ShieldCheck className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <h1 className="text-xl sm:text-2xl font-bold text-brand-navy">
                Atribusi Aset Pihak Ketiga
              </h1>
              <p className="text-sm text-slate-600 mt-1">
                Daftar lisensi dan atribusi resmi yang digunakan oleh Generator
                Soal Main Yuk! (juga tersedia di berkas <code>ATTRIBUTION</code>{" "}
                dan setiap arsip ZIP hasil ekspor).
              </p>
            </div>
          </div>

          <section
            aria-labelledby="twemoji-heading"
            className="rounded-xl border border-slate-200 bg-slate-50/70 p-5 space-y-2.5"
          >
            <h2 id="twemoji-heading" className="text-base font-bold text-brand-ink">
              1. Twemoji (Twitter Emoji) — CC-BY 4.0
            </h2>
            <p className="text-sm text-slate-700 leading-relaxed">
              Seluruh ikon SVG pada katalog dan gambar kartu soal rebus berasal
              dari proyek <strong>Twemoji</strong> oleh Twitter, Inc. dan para
              kontributornya. Grafis Twemoji dilisensikan di bawah{" "}
              <strong>
                Creative Commons Attribution 4.0 International (CC-BY 4.0)
              </strong>
              .
            </p>
            <ul className="text-xs text-slate-600 space-y-1 list-disc pl-5">
              <li>Hak Cipta: Copyright 2020 Twitter, Inc and other contributors</li>
              <li>
                Repositori:{" "}
                <a
                  href="https://github.com/twitter/twemoji"
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 text-brand-navy underline font-medium"
                >
                  github.com/twitter/twemoji
                  <ExternalLink className="h-3 w-3" aria-hidden="true" />
                </a>
              </li>
              <li>
                Lisensi:{" "}
                <a
                  href="https://creativecommons.org/licenses/by/4.0/"
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 text-brand-navy underline font-medium"
                >
                  creativecommons.org/licenses/by/4.0
                  <ExternalLink className="h-3 w-3" aria-hidden="true" />
                </a>
              </li>
            </ul>
          </section>

          <section
            aria-labelledby="poppins-heading"
            className="rounded-xl border border-slate-200 bg-slate-50/70 p-5 space-y-2.5"
          >
            <h2 id="poppins-heading" className="text-base font-bold text-brand-ink">
              2. Font Poppins — SIL Open Font License 1.1 (OFL-1.1)
            </h2>
            <p className="text-sm text-slate-700 leading-relaxed">
              Tipografi antarmuka editor dan label aturan huruf pada kartu soal
              (Poppins Bold) menggunakan font <strong>Poppins</strong> karya
              Indian Type Foundry yang dirilis di bawah lisensi{" "}
              <strong>SIL Open Font License 1.1</strong>.
            </p>
            <ul className="text-xs text-slate-600 space-y-1 list-disc pl-5">
              <li>
                Sumber:{" "}
                <a
                  href="https://fonts.google.com/specimen/Poppins"
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 text-brand-navy underline font-medium"
                >
                  fonts.google.com/specimen/Poppins
                  <ExternalLink className="h-3 w-3" aria-hidden="true" />
                </a>
              </li>
              <li>
                Lisensi:{" "}
                <a
                  href="https://scripts.sil.org/OFL"
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 text-brand-navy underline font-medium"
                >
                  scripts.sil.org/OFL
                  <ExternalLink className="h-3 w-3" aria-hidden="true" />
                </a>
              </li>
            </ul>
          </section>
        </div>
      </div>
    </AppShell>
  );
}
