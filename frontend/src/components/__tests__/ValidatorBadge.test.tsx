import React from "react";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ValidatorBadge } from "../ValidatorBadge";
import type { DraftValidation } from "@/lib/types";

describe("ValidatorBadge", () => {
  it("menampilkan lencana hijau saat semua aturan lolos", () => {
    const validasi: DraftValidation = {
      status: "lolos",
      bisa_disetujui: true,
      huruf: 13,
      kata: 3,
      duplikat: false,
      bocor: false,
      aturan: {
        format_jawaban: { status: "lolos", pesan: "OK" },
      },
      pesan: [],
    };

    render(<ValidatorBadge validasi={validasi} />);
    expect(screen.getByText("Lolos validasi")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("menampilkan lencana merah, tag bocor, dan rincian pesan saat gagal validasi", () => {
    const validasi: DraftValidation = {
      status: "gagal",
      bisa_disetujui: false,
      huruf: 19,
      kata: 3,
      duplikat: true,
      bocor: true,
      aturan: {
        panjang_dan_kata: {
          status: "gagal",
          pesan: "Jumlah huruf 19 melebihi batas paket (17 huruf).",
        },
        kebocoran_teks: {
          status: "gagal",
          pesan: "Petunjuk membocorkan kata jawaban 'MAKAN'.",
        },
      },
      pesan: [
        "Jumlah huruf 19 melebihi batas paket (17 huruf).",
        "Petunjuk membocorkan kata jawaban 'MAKAN'.",
      ],
    };

    render(<ValidatorBadge validasi={validasi} />);
    expect(screen.getByText("Gagal validasi")).toBeInTheDocument();
    expect(screen.getByText("Duplikat")).toBeInTheDocument();
    expect(screen.getByText("Teks bocor")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Jumlah huruf 19 melebihi batas paket (17 huruf)."
    );
  });

  it("menampilkan lencana kuning saat status perlu_ditinjau", () => {
    const validasi: DraftValidation = {
      status: "perlu_ditinjau",
      bisa_disetujui: true,
      huruf: 10,
      kata: 3,
      duplikat: false,
      bocor: false,
      aturan: {
        format_jawaban: {
          status: "perlu_ditinjau",
          pesan: "Jawaban mengandung karakter khusus (\"'\") yang mungkin tidak didukung kotak huruf.",
        },
      },
      pesan: ["Jawaban mengandung karakter khusus."],
    };

    render(<ValidatorBadge validasi={validasi} />);
    expect(screen.getByText("Perlu ditinjau")).toBeInTheDocument();
  });
});
