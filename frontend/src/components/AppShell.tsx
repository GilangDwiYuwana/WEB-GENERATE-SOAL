"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  FileCheck2,
  LogOut,
  Settings,
  SlidersHorizontal,
  Sparkles,
} from "lucide-react";
import { fetchCurrentUser, logoutSession } from "@/lib/api";
import type { User } from "@/lib/types";

interface AppShellProps {
  children: React.ReactNode;
  activeJobId?: number | string | null;
}

export function AppShell({ children, activeJobId }: AppShellProps) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    let active = true;
    fetchCurrentUser()
      .then((res) => {
        if (active) {
          setUser(res.user);
          setChecking(false);
        }
      })
      .catch(() => {
        if (active) {
          setChecking(false);
          router.replace("/login");
        }
      });
    return () => {
      active = false;
    };
  }, [router]);

  async function handleLogout() {
    try {
      await logoutSession();
    } finally {
      router.replace("/login");
    }
  }

  const navItems = [
    {
      href: "/",
      label: "1. Atur Ketentuan",
      icon: SlidersHorizontal,
      active: pathname === "/",
    },
    {
      href: activeJobId ? `/jobs/${activeJobId}` : "/jobs",
      label: "2. Periksa Draf",
      icon: FileCheck2,
      active: pathname.startsWith("/jobs"),
    },
    {
      href: "/settings",
      label: "3. Pengaturan & Ikon",
      icon: Settings,
      active: pathname.startsWith("/settings"),
    },
  ];

  if (checking) {
    return (
      <div
        className="min-h-screen flex items-center justify-center bg-[#F4F7FB]"
        role="status"
        aria-live="polite"
      >
        <div className="flex flex-col items-center gap-3 text-brand-navy">
          <div className="h-9 w-9 rounded-full border-4 border-brand-navy/20 border-t-brand-navy animate-spin" />
          <p className="text-sm font-medium">Memeriksa sesi editor...</p>
        </div>
      </div>
    );
  }

  if (!user) {
    return null;
  }

  return (
    <div className="min-h-screen flex flex-col">
      <header className="bg-brand-navy text-white shadow-sm sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-center justify-between gap-4 py-3">
            <div className="flex items-center gap-3">
              <Link
                href="/"
                className="flex items-center gap-2.5 rounded-lg px-1 py-0.5 hover:opacity-95"
              >
                <span className="inline-flex h-9 w-9 items-center justify-center rounded-lg bg-brand-green text-brand-ink font-bold shadow-sm">
                  <Sparkles className="h-5 w-5" aria-hidden="true" />
                </span>
                <div>
                  <span className="block text-base font-bold leading-tight tracking-tight">
                    Generator Soal Main Yuk!
                  </span>
                  <span className="block text-xs text-blue-100">
                    Alat bantu editor internal
                  </span>
                </div>
              </Link>
            </div>

            <nav aria-label="Navigasi utama" className="flex items-center gap-1.5">
              {navItems.map((item) => {
                const Icon = item.icon;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    aria-current={item.active ? "page" : undefined}
                    className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition-colors ${
                      item.active
                        ? "bg-white text-brand-navy shadow-sm font-semibold"
                        : "text-blue-50 hover:bg-white/15"
                    }`}
                  >
                    <Icon className="h-4 w-4" aria-hidden="true" />
                    <span>{item.label}</span>
                  </Link>
                );
              })}
            </nav>

            <div className="flex items-center gap-3">
              <span className="text-xs sm:text-sm text-blue-100">
                Editor: <strong className="text-white">{user.username}</strong>
              </span>
              <button
                type="button"
                onClick={handleLogout}
                className="inline-flex items-center gap-1.5 rounded-lg border border-white/30 bg-white/10 px-3 py-1.5 text-xs sm:text-sm font-medium text-white hover:bg-white/20 transition-colors"
              >
                <LogOut className="h-4 w-4" aria-hidden="true" />
                <span>Keluar</span>
              </button>
            </div>
          </div>
        </div>
      </header>

      <main
        id="konten-utama"
        tabIndex={-1}
        className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6"
      >
        {children}
      </main>

      <div className="border-t border-slate-200 bg-white/80 py-3 text-center text-xs text-slate-500">
        Generator Soal Main Yuk! · Ikon memakai{" "}
        <Link
          href="/attribution"
          className="font-semibold text-brand-navy underline hover:text-brand-navy-dark"
        >
          Atribusi Twemoji (CC-BY 4.0) &amp; Poppins
        </Link>
      </div>
    </div>
  );
}
