import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { GenerateForm } from "../GenerateForm";
import type { PackageItem } from "@/lib/types";

const SAMPLE_PACKAGES: PackageItem[] = [
  {
    id: 1,
    nama: "Tebak Peribahasa Populer",
    jumlah_soal: 10,
    komposisi: { Mudah: 4, Sedang: 4, Sulit: 2 },
    batas_huruf: 17,
    kata_min: 2,
    kata_maks: 4,
    bahasa_konten: "id",
    kesulitan_diizinkan: ["Mudah", "Sedang", "Sulit"],
    latest_volume: 4,
    next_volume: "Vol. 5",
  },
  {
    id: 2,
    nama: "English - Beginner",
    jumlah_soal: 10,
    komposisi: { Mudah: 4, Sedang: 4, Sulit: 2 },
    batas_huruf: 20,
    kata_min: 2,
    kata_maks: 5,
    bahasa_konten: "en",
    kesulitan_diizinkan: ["Mudah", "Sedang", "Sulit"],
    latest_volume: 37,
    next_volume: "Vol. 38",
  },
  {
    id: 3,
    nama: "Minangkabau — Kata Sehari-hari",
    jumlah_soal: 10,
    komposisi: { Mudah: 4, Sedang: 4, Sulit: 2 },
    batas_huruf: 17,
    kata_min: 1,
    kata_maks: 3,
    bahasa_konten: "min",
    kesulitan_diizinkan: ["Mudah", "Sedang", "Sulit"],
    latest_volume: 0,
    next_volume: "Vol. 1",
  },
];

describe("GenerateForm (Layar 1 Atur Ketentuan)", () => {
  it("default 2 bab = 20 soal dan menghitung sisa 7 soal menjadi 4 Mudah, 3 Sedang, 0 Sulit", () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(
      <GenerateForm
        packages={SAMPLE_PACKAGES}
        submitting={false}
        error={null}
        onSubmit={onSubmit}
      />
    );

    expect(screen.getByText("Ketentuan Paket")).toBeInTheDocument();
    expect(screen.getByText("≤ 17 huruf")).toBeInTheDocument();
    expect(screen.getByText("2 sampai 4 kata")).toBeInTheDocument();

    // Default 2 bab x 10 soal = 20 soal (8/8/4)
    const jumlahInput = screen.getByLabelText("Total Jumlah Soal") as HTMLInputElement;
    expect(jumlahInput.value).toBe("20");
    expect((screen.getByLabelText("Mudah") as HTMLInputElement).value).toBe("8");
    expect((screen.getByLabelText("Sedang") as HTMLInputElement).value).toBe("8");
    expect((screen.getByLabelText("Sulit") as HTMLInputElement).value).toBe("4");

    // Uji sisa 7 soal -> 4 Mudah, 3 Sedang, 0 Sulit
    fireEvent.change(jumlahInput, { target: { value: "7" } });
    expect((screen.getByLabelText("Mudah") as HTMLInputElement).value).toBe("4");
    expect((screen.getByLabelText("Sedang") as HTMLInputElement).value).toBe("3");
    expect((screen.getByLabelText("Sulit") as HTMLInputElement).value).toBe("0");
  });

  it("memfilter daftar paket berdasarkan Bahasa (Indonesia, English, Minangkabau)", () => {
    render(
      <GenerateForm
        packages={SAMPLE_PACKAGES}
        submitting={false}
        error={null}
        onSubmit={vi.fn().mockResolvedValue(undefined)}
      />
    );

    fireEvent.change(screen.getByLabelText("Bahasa"), {
      target: { value: "min" },
    });
    const pkgSelect = screen.getByLabelText("Pilih Seri Paket") as HTMLSelectElement;
    expect(pkgSelect.options).toHaveLength(1);
    expect(pkgSelect.options[0].textContent).toContain("Minangkabau");
  });

  it("menolak submit bila total komposisi tidak sama dengan jumlah soal", () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(
      <GenerateForm
        packages={SAMPLE_PACKAGES}
        submitting={false}
        error={null}
        onSubmit={onSubmit}
      />
    );

    fireEvent.change(screen.getByLabelText("Mudah"), { target: { value: "12" } });
    fireEvent.click(screen.getByRole("button", { name: /Generate Soal/i }));

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Total komposisi kesulitan (24) harus sama dengan jumlah soal (20)."
    );
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("mengirim payload volume 2 bab x 10 soal (20 soal) saat tombol Generate diklik", async () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(
      <GenerateForm
        packages={SAMPLE_PACKAGES}
        submitting={false}
        error={null}
        onSubmit={onSubmit}
      />
    );

    fireEvent.change(screen.getByLabelText("Tema Soal"), {
      target: { value: "Peribahasa Klasik" },
    });
    fireEvent.change(screen.getByLabelText("Nama / Nomor Volume"), {
      target: { value: "Vol. 5" },
    });
    fireEvent.click(screen.getByRole("button", { name: /\+ Ramah semua umur/i }));
    fireEvent.click(screen.getByRole("button", { name: /Generate Soal/i }));

    expect(onSubmit).toHaveBeenCalledWith({
      paket_id: 1,
      tema: "Peribahasa Klasik",
      nama_volume: "Vol. 5",
      jumlah: 20,
      jumlah_bab: 2,
      catatan: "Gunakan kosakata akrab yang mudah dikenali semua umur.",
      bahasa: "id",
      komposisi: { Mudah: 8, Sedang: 8, Sulit: 4 },
      gaya_warna_ikon: "natural",
      program_game: "universal",
      gaya_komposisi: "campuran",
    });
  });

  it("memilih Program Game Main Yuk dan Gaya Komposisi lalu mengirimkannya saat submit", () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(
      <GenerateForm
        packages={SAMPLE_PACKAGES}
        submitting={false}
        error={null}
        onSubmit={onSubmit}
      />
    );

    expect(
      screen.getByRole("radiogroup", { name: "Program Game Main Yuk" })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("radiogroup", { name: "Gaya Komposisi" })
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("radio", { name: /Daily Challenge/i }));
    expect(screen.getByText("DAILY")).toBeInTheDocument();

    fireEvent.click(
      screen.getByRole("radio", { name: /Simbol & Elemen Visual/i })
    );
    fireEvent.click(screen.getByRole("button", { name: /Generate Soal/i }));

    expect(onSubmit).toHaveBeenCalledWith(
      expect.objectContaining({
        program_game: "daily_challenge",
        gaya_komposisi: "simbol_visual",
      })
    );
  });

  it("mendukung custom jumlah soal, custom kesulitan, gaya Satu Full Gambar, template prompt, dan toggle limit Gemini", () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    const onUpdateSettings = vi.fn().mockResolvedValue(undefined);
    render(
      <GenerateForm
        packages={SAMPLE_PACKAGES}
        submitting={false}
        error={null}
        runtimeSettings={{
          bobot_skor: {
            per_extra_cell: 3,
            per_crossed_char: 1,
            per_added_char: 1,
            per_ambiguous_icon: 2,
            extra_words_gt3: 2,
          },
          warna_pastel: ["#FDE5C9"],
          mode_netral: true,
          kesulitan_diizinkan: ["Mudah", "Sedang", "Sulit"],
          llm_provider: "gemini",
          gemini_model: "gemini-3.1-flash-lite",
          rate_limit_enabled: true,
          rate_limit_max: 10,
          rate_limit_window_seconds: 60,
        }}
        onUpdateRuntimeSettings={onUpdateSettings}
        onSubmit={onSubmit}
      />
    );

    // Toggle Tanpa Limit Gemini
    fireEvent.click(screen.getByRole("button", { name: /Tanpa Limit/i }));
    expect(onUpdateSettings).toHaveBeenCalledWith({ rate_limit_enabled: false });

    // Pilih Custom Jumlah Soal -> 6 soal, 1 bab
    const jumlahGroup = screen.getByRole("group", { name: "Mode jumlah soal" });
    fireEvent.click(jumlahGroup.querySelectorAll("button")[3]); // Custom
    fireEvent.change(screen.getByLabelText("Total Jumlah Soal"), {
      target: { value: "6" },
    });
    fireEvent.change(screen.getByLabelText("Jumlah Bab per Volume"), {
      target: { value: "1" },
    });

    // Pilih mode Semua Sulit
    fireEvent.click(screen.getByRole("button", { name: "Semua Sulit" }));
    expect((screen.getByLabelText("Sulit") as HTMLInputElement).value).toBe("6");

    // Pilih gaya Satu Full Gambar
    fireEvent.click(screen.getByRole("radio", { name: /Satu Full Gambar/i }));

    // Pilih template prompt AI
    fireEvent.change(screen.getByLabelText("Template Prompt:"), {
      target: {
        value:
          "Pilih ungkapan, peribahasa, atau frasa nyata yang menantang untuk level Sulit (3-4 kata). Pastikan setiap jawaban bermakna logis, dikenal luas, dan tidak mengarang kata acak.",
      },
    });

    fireEvent.click(screen.getByRole("button", { name: /Generate Soal/i }));
    expect(onSubmit).toHaveBeenCalledWith(
      expect.objectContaining({
        jumlah: 6,
        jumlah_bab: 1,
        gaya_komposisi: "satu_gambar",
        komposisi: { Mudah: 0, Sedang: 0, Sulit: 6 },
      })
    );
  });

  it("mendukung mode Bandingkan Model (2+ model)", () => {
    const onCompare = vi.fn().mockResolvedValue(undefined);
    render(
      <GenerateForm
        packages={SAMPLE_PACKAGES}
        submitting={false}
        error={null}
        onSubmit={vi.fn().mockResolvedValue(undefined)}
        onCompare={onCompare}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: /Bandingkan Model/i }));
    fireEvent.click(screen.getByRole("button", { name: /Bandingkan 2 Model/i }));

    expect(onCompare).toHaveBeenCalledWith(
      expect.objectContaining({
        models: ["gemini-3.1-flash-lite", "mock"],
        jumlah: 20,
        jumlah_bab: 2,
      })
    );
  });

  it("otomatis lanjut nomor volume sesuai paket terpilih & menampilkan timer saat submitting", () => {
    const { rerender } = render(
      <GenerateForm
        packages={SAMPLE_PACKAGES}
        submitting={false}
        error={null}
        onSubmit={vi.fn().mockResolvedValue(undefined)}
      />
    );

    const volInput = screen.getByLabelText("Nama / Nomor Volume") as HTMLInputElement;
    expect(volInput.value).toBe("Vol. 5");

    fireEvent.change(screen.getByLabelText("Pilih Seri Paket"), {
      target: { value: "2" },
    });
    expect(volInput.value).toBe("Vol. 38");

    rerender(
      <GenerateForm
        packages={SAMPLE_PACKAGES}
        submitting={true}
        error={null}
        onSubmit={vi.fn().mockResolvedValue(undefined)}
      />
    );
    expect(screen.getByText(/Waktu berjalan:/i)).toBeInTheDocument();
  });

  it("menampilkan opsi default Auto (Fallback) pada dropdown Pilihan Model Gemini", () => {
    render(
      <GenerateForm
        packages={SAMPLE_PACKAGES}
        submitting={false}
        error={null}
        runtimeSettings={{
          bobot_skor: {
            per_extra_cell: 3,
            per_crossed_char: 1,
            per_added_char: 1,
            per_ambiguous_icon: 2,
            extra_words_gt3: 2,
          },
          warna_pastel: ["#FDE5C9"],
          mode_netral: true,
          kesulitan_diizinkan: ["Mudah", "Sedang", "Sulit"],
          llm_provider: "gemini",
          gemini_model: "auto",
          gemini_available_models: [
            "auto",
            "gemini-3.5-flash",
            "gemini-3.5-flash-lite",
          ],
          rate_limit_enabled: true,
          rate_limit_max: 10,
          rate_limit_window_seconds: 60,
        }}
        onUpdateRuntimeSettings={vi.fn().mockResolvedValue(undefined)}
        onSubmit={vi.fn().mockResolvedValue(undefined)}
      />
    );

    const select = screen.getByLabelText("Pilihan Model Gemini:") as HTMLSelectElement;
    expect(select.value).toBe("auto");
    expect(select.options[0].textContent).toBe("Auto (Fallback)");
  });
});
