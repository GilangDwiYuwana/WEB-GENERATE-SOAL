"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Clock } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { CompareModelsResults } from "@/components/CompareModelsResults";
import {
  GenerateForm,
  type GenerateFormValues,
} from "@/components/GenerateForm";
import { TokenUsagePanel } from "@/components/TokenUsagePanel";
import {
  ApiError,
  compareGenerationModels,
  createGenerationJob,
  fetchJobs,
  fetchPackages,
  fetchSettings,
  fetchUsage,
  updateSettings,
} from "@/lib/api";
import type {
  CompareModelResult,
  GenerationJob,
  PackageItem,
  RuntimeSettings,
  TokenUsageSnapshot,
} from "@/lib/types";

export default function HomeAturKetentuanPage() {
  const router = useRouter();
  const [packages, setPackages] = useState<PackageItem[]>([]);
  const [recentJobs, setRecentJobs] = useState<GenerationJob[]>([]);
  const [runtimeSettings, setRuntimeSettings] =
    useState<RuntimeSettings | null>(null);
  const [tokenUsage, setTokenUsage] = useState<TokenUsageSnapshot | null>(null);
  const [loadingUsage, setLoadingUsage] = useState(false);
  const [compareResults, setCompareResults] = useState<CompareModelResult[]>([]);
  const [compareTargetKomposisi, setCompareTargetKomposisi] = useState<
    Record<string, number>
  >({});
  const [loadingInitial, setLoadingInitial] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refreshUsage = useCallback(async () => {
    setLoadingUsage(true);
    try {
      const u = await fetchUsage();
      setTokenUsage(u);
    } catch {
      // Abaikan kegagalan segarkan pasif
    } finally {
      setLoadingUsage(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([fetchPackages(), fetchJobs(), fetchSettings(), fetchUsage()])
      .then(([pkgRes, jobsRes, settingsRes, usageRes]) => {
        if (!active) return;
        setPackages(pkgRes.packages || []);
        setRecentJobs(jobsRes.jobs || []);
        setRuntimeSettings(settingsRes.settings || null);
        setTokenUsage(usageRes);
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
      if (res.token_usage) {
        setTokenUsage(res.token_usage);
      } else {
        await refreshUsage();
      }
      router.push(`/jobs/${res.job.id}`);
    } catch (err) {
      await refreshUsage();
      setError(
        err instanceof ApiError
          ? err.message
          : "Gagal membuat draf soal. Silakan coba kembali."
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleCompare(
    values: GenerateFormValues & { models: string[] }
  ) {
    setError(null);
    setSubmitting(true);
    try {
      const res = await compareGenerationModels(values);
      setCompareResults(res.results || []);
      setCompareTargetKomposisi(res.target_komposisi || values.komposisi);
      if (res.token_usage) {
        setTokenUsage(res.token_usage);
      } else {
        await refreshUsage();
      }
    } catch (err) {
      await refreshUsage();
      setError(
        err instanceof ApiError
          ? err.message
          : "Gagal membandingkan model. Silakan coba kembali."
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleUpdateRuntimeSettings(
    patch: Partial<RuntimeSettings>
  ) {
    try {
      const res = await updateSettings(patch);
      setRuntimeSettings(res.settings);
      await refreshUsage();
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Gagal memperbarui pengaturan model/limit AI."
      );
    }
  }

  return (
    <AppShell activeJobId={recentJobs[0]?.id ?? null}>
      <div className="space-y-7">
        {/* Heading & workflow banner seragam dengan Studio Konten Main Yuk */}
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div>
            <span className="block text-[0.69rem] font-extrabold tracking-[0.15em] text-studio-muted uppercase mb-2">
              STUDIO KONTEN
            </span>
            <h1 className="text-2xl sm:text-[2.1rem] font-extrabold tracking-[-0.035em] text-brand-ink leading-tight">
              Ruang untuk paket soal berikutnya.
            </h1>
            <p className="text-sm text-studio-muted mt-2">
              Atur ketentuan volume, hasilkan draf rebus otomatis, lalu periksa
              sebelum diekspor.
            </p>
          </div>
        </div>

        <section className="rounded-2xl bg-studio-banner border border-[#DCE6CF] px-6 py-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <span className="block text-[0.67rem] font-extrabold tracking-[0.15em] text-studio-muted uppercase mb-1.5">
              PROSES YANG TERJAGA
            </span>
            <h2 className="text-base font-bold text-[#193C35] tracking-tight">
              Susun rebus. Validasi aturan. Terbitkan gambar 980×780.
            </h2>
            <p className="text-xs text-[#506642] mt-1 max-w-xl">
              AI mengusulkan kandidat jawaban, kode menyusun sel ikon 2×2 dan
              memeriksa batas huruf/kebocoran secara otomatis.
            </p>
          </div>
          <div className="flex items-center gap-3 text-xs text-[#506642] shrink-0">
            <span className="flex flex-col">
              <span className="text-[0.68rem]">01</span>
              <strong className="text-[#345541]">Atur Paket</strong>
            </span>
            <span aria-hidden="true">→</span>
            <span className="flex flex-col">
              <span className="text-[0.68rem]">02</span>
              <strong className="text-[#345541]">Periksa Draf</strong>
            </span>
            <span aria-hidden="true">→</span>
            <span className="flex flex-col">
              <span className="text-[0.68rem]">03</span>
              <strong className="text-[#345541]">Ekspor ZIP</strong>
            </span>
          </div>
        </section>

        {/* Panel Penggunaan Token selalu terlihat & diperbarui setiap generate */}
        <TokenUsagePanel
          usage={tokenUsage}
          loading={loadingUsage}
          onRefresh={refreshUsage}
          availableModels={runtimeSettings?.gemini_available_models}
          onSelectModel={(model) =>
            handleUpdateRuntimeSettings({ gemini_model: model })
          }
        />

        {loadingInitial ? (
          <div
            role="status"
            aria-live="polite"
            className="rounded-2xl border border-studio-border bg-white p-10 text-center text-sm text-studio-muted"
          >
            Memuat paket soal dan riwayat pekerjaan...
          </div>
        ) : (
          <GenerateForm
            packages={packages}
            submitting={submitting}
            error={error}
            runtimeSettings={runtimeSettings}
            onUpdateRuntimeSettings={handleUpdateRuntimeSettings}
            onSubmit={handleGenerate}
            onCompare={handleCompare}
          />
        )}

        <CompareModelsResults
          results={compareResults}
          targetKomposisi={compareTargetKomposisi}
        />

        {/* Riwayat Job Terbaru */}
        {recentJobs.length > 0 && (
          <section
            aria-labelledby="heading-riwayat"
            className="rounded-2xl border border-studio-border bg-white overflow-hidden"
          >
            <div className="px-6 py-5 flex items-center justify-between gap-2">
              <div>
                <div className="flex items-center gap-2 text-brand-ink">
                  <Clock className="h-4 w-4 text-studio-muted" aria-hidden="true" />
                  <h2 id="heading-riwayat" className="text-base font-bold">
                    Aktivitas Generate Terbaru
                  </h2>
                </div>
                <p className="text-xs text-studio-muted mt-1">
                  Setiap batch draf tersimpan dan dapat ditinjau ulang kapan saja.
                </p>
              </div>
              <Link
                href="/jobs"
                className="text-xs font-bold text-[#386A56] hover:underline"
              >
                Lihat koleksi →
              </Link>
            </div>

            <div className="px-6 pb-3 divide-y divide-[#EDF0E8]">
              {recentJobs.slice(0, 6).map((job) => (
                <Link
                  key={job.id}
                  href={`/jobs/${job.id}`}
                  className="group py-4 flex items-center gap-3.5 hover:bg-studio-bg/60 -mx-2 px-2 rounded-lg transition-colors"
                >
                  <span
                    className="h-2.5 w-2.5 rounded-full bg-[#A7C77C] shrink-0"
                    aria-hidden="true"
                  />
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-bold text-brand-ink truncate">
                      Job #{job.id} · {job.tema}
                    </p>
                    <p className="text-xs text-studio-muted mt-0.5">
                      {job.paket_nama || `Paket #${job.paket_id}`} ·{" "}
                      {job.jumlah_draf} draf · {job.bahasa.toUpperCase()}
                    </p>
                  </div>
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-[#386A56] group-hover:translate-x-0.5 transition-transform shrink-0">
                    <span>Periksa</span>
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
