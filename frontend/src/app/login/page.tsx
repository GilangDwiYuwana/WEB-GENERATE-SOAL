"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, Loader2, Lock, Sparkles } from "lucide-react";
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
      className="min-h-screen flex items-center justify-center px-4 py-12 bg-gradient-to-br from-brand-navy via-[#1A4369] to-[#13324F]"
    >
      <div className="w-full max-w-md rounded-2xl bg-white p-8 shadow-xl border border-white/20 space-y-6">
        <div className="text-center space-y-2">
          <div className="mx-auto inline-flex h-12 w-12 items-center justify-center rounded-xl bg-brand-navy text-brand-green shadow-sm">
            <Sparkles className="h-6 w-6" aria-hidden="true" />
          </div>
          <h1 className="text-2xl font-bold text-brand-navy">
            Generator Soal Main Yuk!
          </h1>
          <p className="text-sm text-slate-600">
            Masuk dengan akun editor internal untuk membuat dan memeriksa soal.
          </p>
        </div>

        {error && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-xl border border-rose-300 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-900"
          >
            <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-rose-700" aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4" aria-busy={loading}>
          <div>
            <label
              htmlFor="login-username"
              className="block text-sm font-semibold text-brand-ink mb-1.5"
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
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
              required
            />
          </div>

          <div>
            <label
              htmlFor="login-password"
              className="block text-sm font-semibold text-brand-ink mb-1.5"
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
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
              required
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-brand-navy px-4 py-3 text-sm font-bold text-white hover:bg-brand-navy-dark disabled:opacity-60 transition-colors"
          >
            {loading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>Memverifikasi...</span>
              </>
            ) : (
              <>
                <Lock className="h-4 w-4 text-brand-green" aria-hidden="true" />
                <span>Masuk ke Editor</span>
              </>
            )}
          </button>
        </form>

        <p className="text-center text-xs text-slate-500">
          Token sesi JWT disimpan secara aman menggunakan cookie HttpOnly.
        </p>
      </div>
    </main>
  );
}
