import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { IconCatalogManager } from "../IconCatalogManager";
import type { IconItem, RuntimeSettings, TokenUsageSnapshot } from "@/lib/types";

const SAMPLE_ICONS: IconItem[] = [
  {
    id: 1,
    kode_hex: "1f96d",
    nama_id: "mangga",
    kata_utama: "mangga",
    ambigu: false,
    sinonim: [],
    nama_en: "mango",
    deskripsi_netral: "buah oval hijau kekuningan",
    tag: ["buah"],
  },
];

describe("IconCatalogManager", () => {
  it("menampilkan model AI aktif, dropdown Gemini Auto (Fallback), fallback note, dan urutan anti-limit di bagian generate ikon", () => {
    const runtimeSettings: RuntimeSettings = {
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
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
        "gemini-3.6-flash",
        "gemini-2.0-flash",
      ],
      gemini_fallback_order: [
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
        "gemini-3.6-flash",
        "gemini-2.0-flash",
      ],
    };

    const tokenUsage: TokenUsageSnapshot = {
      provider: "gemini",
      model: "auto",
      gemini_model_setting: "auto",
      fallback_status: [
        {
          model: "gemini-3.8-flash",
          status: "cooldown",
          cooldown_until: "2026-12-07T04:00:00Z",
        },
        {
          model: "gemini-3.5-flash-lite",
          status: "aktif",
          cooldown_until: null,
        },
        {
          model: "gemini-3.6-flash",
          status: "aktif",
          cooldown_until: null,
        },
        {
          model: "gemini-2.0-flash",
          status: "aktif",
          cooldown_until: null,
        },
      ],
      token_budget: 1000000,
      periode: "harian",
      total_terpakai: 500,
      sisa_token: 999500,
      sisa_token_budget: 999500,
      sisa_token_provider: null,
      sisa_token_sumber: "budget",
      last_call: {
        id: 1,
        provider: "gemini",
        model: "gemini-3.5-flash-lite",
        fallback_from: "gemini-3.8-flash",
        input_tokens: 300,
        output_tokens: 200,
        total_tokens: 500,
        tokens_na: false,
        duration_ms: 600,
        remaining_tokens_provider: null,
        created_at: "2026-12-07T03:00:00Z",
      },
      rate_limit: {
        enabled: true,
        max_requests: 10,
        window_seconds: 60,
        remaining_requests: 9,
        retry_after_seconds: 0,
      },
    };

    const onUpdateRuntimeSettings = vi.fn().mockResolvedValue(undefined);
    render(
      <IconCatalogManager
        icons={SAMPLE_ICONS}
        onChanged={vi.fn().mockResolvedValue(undefined)}
        onFeedback={vi.fn()}
        runtimeSettings={runtimeSettings}
        tokenUsage={tokenUsage}
        onUpdateRuntimeSettings={onUpdateRuntimeSettings}
        onRefreshUsage={vi.fn().mockResolvedValue(undefined)}
      />
    );

    fireEvent.click(
      screen.getByRole("button", { name: /Generate \/ Tambah Ikon Baru/i })
    );

    expect(screen.getByText(/Model AI Ikon:/i)).toBeInTheDocument();
    expect(screen.getByText(/Fallback dari gemini-3\.8-flash/i)).toBeInTheDocument();
    expect(screen.getByText("Urutan Anti-Limit:")).toBeInTheDocument();

    const select = screen.getByLabelText(
      "Pilihan Model Gemini Ikon"
    ) as HTMLSelectElement;
    expect(select.value).toBe("auto");
    expect(select.options[0].textContent).toBe("Auto (Fallback)");

    fireEvent.change(select, { target: { value: "gemini-3.6-flash" } });
    expect(onUpdateRuntimeSettings).toHaveBeenCalledWith({
      gemini_model: "gemini-3.6-flash",
    });
  });
});
