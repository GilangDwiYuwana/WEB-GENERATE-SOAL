import type { GayaKomposisiMode, ProgramGameMode } from "./types";

export interface ProgramGameOption {
  value: ProgramGameMode;
  label: string;
  subtitle: string;
  badge: string;
}

export interface GayaKomposisiOption {
  value: GayaKomposisiMode;
  label: string;
  subtitle: string;
}

export const PROGRAM_GAME_OPTIONS: ProgramGameOption[] = [
  {
    value: "game_solo",
    label: "Game Solo",
    subtitle: "Petualangan level",
    badge: "SOLO",
  },
  {
    value: "bermain_bersama",
    label: "Bermain Bersama",
    subtitle: "Duel / party cepat",
    badge: "PARTY",
  },
  {
    value: "daily_challenge",
    label: "Daily Challenge",
    subtitle: "Tantangan harian",
    badge: "DAILY",
  },
  {
    value: "universal",
    label: "Universal",
    subtitle: "Semua program",
    badge: "UNIVERSAL",
  },
];

export const GAYA_KOMPOSISI_OPTIONS: GayaKomposisiOption[] = [
  {
    value: "simbol_visual",
    label: "Simbol & Elemen Visual",
    subtitle: "Posisi kiri/kanan/tengah, warna, ukuran, kontras/lawan makna",
  },
  {
    value: "teks_warna",
    label: "Susunan Teks & Warna",
    subtitle: "Posisi vertikal/horizontal, warna, ukuran tipografi kata",
  },
  {
    value: "campuran",
    label: "Campuran Simbol & Teks",
    subtitle: "Kombinasi dinamis simbol dan tipografi",
  },
  {
    value: "satu_gambar",
    label: "Satu Full Gambar",
    subtitle: "1 gambar penuh ukuran besar di tengah kartu (tanpa grid 2×2)",
  },
];

export function getProgramGameLabel(value?: string | null): string {
  const found = PROGRAM_GAME_OPTIONS.find((opt) => opt.value === value);
  return found ? found.label : "Universal";
}

export function getGayaKomposisiLabel(value?: string | null): string {
  const found = GAYA_KOMPOSISI_OPTIONS.find((opt) => opt.value === value);
  return found ? found.label : "Campuran Simbol & Teks";
}
