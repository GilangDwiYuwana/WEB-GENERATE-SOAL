"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, FileCheck2, PlusCircle } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ApiError, fetchJobs } from "@/lib/api";
import type { GenerationJob } from "@/lib/types";

export default function JobsListPage() {
  const [jobs, setJobs] = useState<GenerationJob[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchJobs()
      .then((res) => {
        setJobs(res.jobs || []);
        setLoading(false);
      })
      .catch((err) => {
        setError(err instanceof ApiError ? err.message : "Gagal memuat daftar job.");
        setLoading(false);
      });
  }, []);

  return (
    <AppShell activeJobId={jobs[0]?.id ?? null}>
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-bold text-brand-navy">
              Daftar Pekerjaan (Periksa Draf)
            </h1>
            <p className="text-sm text-slate-600">
              Pilih salah satu hasil generate untuk memeriksa, menyunting, dan
              menyetujui draf soal.
            </p>
          </div>
          <Link
            href="/"
            className="inline-flex items-center gap-2 rounded-xl bg-brand-navy px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-navy-dark"
          >
            <PlusCircle className="h-4 w-4 text-brand-green" aria-hidden="true" />
            <span>Buat Job Baru</span>
          </Link>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-900"
          >
            {error}
          </div>
        )}

        {loading ? (
          <div
            role="status"
            className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-600"
          >
            Memuat daftar pekerjaan...
          </div>
        ) : jobs.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center space-y-3">
            <FileCheck2
              className="h-10 w-10 text-slate-400 mx-auto"
              aria-hidden="true"
            />
            <p className="text-base font-bold text-brand-ink">
              Belum ada draf soal yang dibuat
            </p>
            <p className="text-sm text-slate-600">
              Mulai dari Layar 1 &ldquo;Atur Ketentuan&rdquo; untuk membuat paket
              draf pertama Anda.
            </p>
            <Link
              href="/"
              className="inline-flex items-center gap-2 rounded-xl bg-brand-navy px-5 py-2.5 text-sm font-semibold text-white hover:bg-brand-navy-dark"
            >
              <span>Ke Atur Ketentuan</span>
            </Link>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {jobs.map((job) => (
              <Link
                key={job.id}
                href={`/jobs/${job.id}`}
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm hover:border-brand-navy hover:shadow-md transition-all flex items-center justify-between gap-4"
              >
                <div className="space-y-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="rounded-md bg-brand-navy-light px-2 py-0.5 text-xs font-bold text-brand-navy">
                      Job #{job.id}
                    </span>
                    <span className="text-xs font-medium text-slate-500">
                      {job.bahasa === "en" ? "English Rebus" : "Indonesia"}
                    </span>
                  </div>
                  <h2 className="text-base font-bold text-brand-ink truncate">
                    {job.tema}
                  </h2>
                  <p className="text-xs text-slate-600">
                    {job.paket_nama || `Paket #${job.paket_id}`} · {job.jumlah_draf}{" "}
                    draf
                  </p>
                </div>
                <span className="inline-flex items-center gap-1 rounded-lg bg-brand-green-light px-3 py-1.5 text-xs font-bold text-brand-green-dark shrink-0">
                  <span>Buka</span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </span>
              </Link>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
