"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, Loader2, Lock } from "lucide-react";
import { ApiError, loginSession } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await loginSession(username.trim(), password);
      router.replace("/");
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Terjadi galat saat mencoba masuk. Silakan coba lagi.");
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <main
      id="konten-utama"
      className="min-h-screen grid place-items-center px-4 py-8 sm:p-9 bg-[#E9EEE3]"
    >
      <div className="w-full max-w-[980px] md:min-h-[610px] grid grid-cols-1 md:grid-cols-[1.06fr_1fr] bg-white rounded-[24px] overflow-hidden shadow-[0_25px_70px_rgba(23,62,50,0.08)]">
        {/* Panel kiri: narasi visual Studio Konten Main Yuk */}
        <section className="bg-[#103F35] text-white p-8 sm:p-10 flex flex-col justify-between gap-10">
          <div className="flex items-center gap-3 font-extrabold tracking-tight">
            <span className="grid place-items-center w-[43px] h-[43px] rounded-[14px] bg-studio-lime text-[#123F34] font-black text-[1.35rem] tracking-[-0.1em] pr-0.5">
              MY
            </span>
            <span className="leading-tight">
              <span className="block text-lg tracking-[-0.035em]">
                Main Yuk · Soal
              </span>
              <small className="block text-[0.56rem] font-bold tracking-[0.14em] text-[#ABC9B7] uppercase mt-0.5">
                STUDIO GENERATOR
              </small>
            </span>
          </div>

          <div className="hidden md:block">
            <span className="block text-[0.69rem] font-extrabold tracking-[0.15em] text-[#A5C686] uppercase mb-3">
              DI BALIK SETIAP TEKA-TEKI
            </span>
            <h1 className="text-[2.35rem] font-extrabold leading-[1.15] tracking-[-0.035em] text-white">
              Tempat ide
              <br />
              menemukan makna.
            </h1>
            <p className="text-[0.84rem] text-[#ACC6B6] mt-4 max-w-[320px] leading-relaxed">
              Susun puzzle rebus, validasi aturan huruf, lalu terbitkan paket
              soal yang layak dibagikan.
            </p>
            <div
              className="mt-8 flex items-center flex-wrap gap-6"
              aria-hidden="true"
            >
              <span className="border border-[#5C8067] px-4 py-3 text-sm font-extrabold tracking-[0.15em] -rotate-3">
                IDE
              </span>
              <span className="bg-[#C9E69A] text-[#174431] border border-[#C9E69A] px-4 py-3 text-sm font-extrabold tracking-[0.15em] rotate-3">
                MAKNA
              </span>
              <small className="w-full text-[#83A888] text-[0.7rem]">
                selalu ada cerita di antaranya
              </small>
            </div>
          </div>

          <small className="hidden md:block text-[#88B09A] text-[0.7rem]">
            Ruang kerja privat untuk tim konten INATECHNO.
          </small>
        </section>

        {/* Panel kanan: form masuk editor */}
        <section className="p-8 sm:p-11 flex flex-col justify-center">
          <span className="block text-[0.69rem] font-extrabold tracking-[0.15em] text-studio-muted uppercase mb-2.5">
            SELAMAT DATANG KEMBALI
          </span>
          <h2 className="text-[1.75rem] font-extrabold tracking-[-0.04em] text-brand-ink">
            Masuk ke studio
          </h2>
          <p className="text-[0.82rem] text-studio-muted mt-2 mb-7">
            Gunakan akun editor internal untuk membuat dan memeriksa soal.
          </p>

          {error && (
            <div
              role="alert"
              className="mb-5 flex items-start gap-2 rounded-[10px] border border-[#F3D7C9] bg-[#FFF1E9] px-4 py-3 text-[0.82rem] text-[#A33E29]"
            >
              <AlertCircle
                className="h-4 w-4 shrink-0 mt-0.5 text-[#A33E29]"
                aria-hidden="true"
              />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4" aria-busy={loading}>
            <div>
              <label
                htmlFor="login-username"
                className="block text-[0.78rem] font-semibold text-[#415D4D] mb-1.5"
              >
                Nama Pengguna
              </label>
              <input
                id="login-username"
                name="username"
                type="text"
                autoComplete="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                disabled={loading}
                placeholder="admin"
                className="w-full rounded-[8px] border border-studio-input-border bg-studio-input px-3.5 py-2.5 min-h-[44px] text-sm text-[#24483A]"
                required
              />
            </div>

            <div>
              <label
                htmlFor="login-password"
                className="block text-[0.78rem] font-semibold text-[#415D4D] mb-1.5"
              >
                Kata Sandi
              </label>
              <input
                id="login-password"
                name="password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                disabled={loading}
                placeholder="Masukkan kata sandi"
                className="w-full rounded-[8px] border border-studio-input-border bg-studio-input px-3.5 py-2.5 min-h-[44px] text-sm text-[#24483A]"
                required
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full min-h-[44px] inline-flex items-center justify-between gap-2 rounded-[10px] bg-studio-terracotta px-5 py-3 text-sm font-bold text-white hover:bg-studio-terracotta-dark disabled:opacity-60 transition-colors"
            >
              {loading ? (
                <>
                  <span className="inline-flex items-center gap-2">
                    <Loader2
                      className="h-4 w-4 animate-spin"
                      aria-hidden="true"
                    />
                    <span>Memverifikasi...</span>
                  </span>
                  <span aria-hidden="true">→</span>
                </>
              ) : (
                <>
                  <span className="inline-flex items-center gap-2">
                    <Lock className="h-4 w-4" aria-hidden="true" />
                    <span>Masuk ke studio</span>
                  </span>
                  <span aria-hidden="true">→</span>
                </>
              )}
            </button>
          </form>

          <div className="border-t border-[#E8EDE0] mt-7 pt-5 text-[0.72rem] text-studio-muted">
            Token sesi JWT disimpan secara aman menggunakan cookie HttpOnly.
          </div>
        </section>
      </div>
    </main>
  );
}
