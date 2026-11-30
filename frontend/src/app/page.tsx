"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Clock } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import {
  GenerateForm,
  type GenerateFormValues,
} from "@/components/GenerateForm";
import {
  ApiError,
  createGenerationJob,
  fetchJobs,
  fetchPackages,
} from "@/lib/api";
import type { GenerationJob, PackageItem } from "@/lib/types";

export default function HomeAturKetentuanPage() {
  const router = useRouter();
  const [packages, setPackages] = useState<PackageItem[]>([]);
  const [recentJobs, setRecentJobs] = useState<GenerationJob[]>([]);
  const [loadingInitial, setLoadingInitial] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([fetchPackages(), fetchJobs()])
      .then(([pkgRes, jobsRes]) => {
        if (!active) return;
        setPackages(pkgRes.packages || []);
        setRecentJobs(jobsRes.jobs || []);
        setLoadingInitial(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err instanceof ApiError
            ? err.message
            : "Gagal memuat daftar paket dari server."
        );
        setLoadingInitial(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleGenerate(values: GenerateFormValues) {
    setError(null);
    setSubmitting(true);
    try {
      const res = await createGenerationJob(values);
      router.push(`/jobs/${res.job.id}`);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Gagal membuat draf soal. Silakan coba kembali."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AppShell activeJobId={recentJobs[0]?.id ?? null}>
      <div className="space-y-8">
        {loadingInitial ? (
          <div
            role="status"
            aria-live="polite"
            className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-600"
          >
            Memuat paket soal dan riwayat pekerjaan...
          </div>
        ) : (
          <GenerateForm
            packages={packages}
            submitting={submitting}
            error={error}
            onSubmit={handleGenerate}
          />
        )}

        {/* Riwayat Job Terbaru */}
        {recentJobs.length > 0 && (
          <section
            aria-labelledby="heading-riwayat"
            className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4"
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-brand-navy">
                <Clock className="h-5 w-5" aria-hidden="true" />
                <h2 id="heading-riwayat" className="text-base font-bold">
                  Riwayat Generate Terbaru
                </h2>
              </div>
              <Link
                href="/jobs"
                className="text-xs font-semibold text-brand-navy hover:underline"
              >
                Lihat semua →
              </Link>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {recentJobs.slice(0, 6).map((job) => (
                <Link
                  key={job.id}
                  href={`/jobs/${job.id}`}
                  className="group rounded-xl border border-slate-200 p-4 hover:border-brand-navy hover:bg-brand-navy-light/30 transition-colors flex flex-col justify-between gap-2"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-bold text-brand-navy">
                        Job #{job.id}
                      </span>
                      <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-700">
                        {job.jumlah_draf} draf · {job.bahasa.toUpperCase()}
                      </span>
                    </div>
                    <p className="mt-1 text-sm font-bold text-brand-ink line-clamp-1">
                      {job.tema}
                    </p>
                    <p className="text-xs text-slate-600">
                      {job.paket_nama || `Paket #${job.paket_id}`}
                    </p>
                  </div>
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-brand-green-dark group-hover:translate-x-0.5 transition-transform">
                    <span>Periksa draf</span>
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </span>
                </Link>
              ))}
            </div>
          </section>
        )}
      </div>
    </AppShell>
  );
}
