import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { TokenUsagePanel } from "../TokenUsagePanel";
import type { TokenUsageSnapshot } from "@/lib/types";

describe("TokenUsagePanel", () => {
  it("menampilkan model, token terakhir, total terpakai, sisa token progress bar, limiter, dan waktu respons", () => {
    const usage: TokenUsageSnapshot = {
      provider: "gemini",
      model: "gemini-3.1-flash-lite",
      token_budget: 1000000,
      periode: "harian",
      total_terpakai: 250000,
      sisa_token: 750000,
      sisa_token_budget: 750000,
      sisa_token_provider: null,
      sisa_token_sumber: "budget",
      last_call: {
        id: 1,
        provider: "gemini",
        model: "gemini-3.1-flash-lite",
        input_tokens: 1200,
        output_tokens: 300,
        total_tokens: 1500,
        tokens_na: false,
        duration_ms: 850,
        remaining_tokens_provider: null,
        created_at: "2026-12-02T08:00:00Z",
      },
      rate_limit: {
        enabled: true,
        max_requests: 10,
        window_seconds: 60,
        remaining_requests: 8,
        retry_after_seconds: 0,
      },
    };

    render(<TokenUsagePanel usage={usage} />);

    expect(screen.getByText("Penggunaan Token")).toBeInTheDocument();
    expect(screen.getByText("gemini-3.1-flash-lite")).toBeInTheDocument();
    expect(screen.getByText("1.500")).toBeInTheDocument();
    expect(screen.getByText("250.000")).toBeInTheDocument();
    expect(screen.getByText("750.000")).toBeInTheDocument();
    expect(screen.getByText("8/10 per 60 dtk")).toBeInTheDocument();
    expect(screen.getByText("850 ms")).toBeInTheDocument();
    const bar = screen.getByRole("progressbar", { name: "Sisa token harian" });
    expect(bar).toHaveAttribute("aria-valuenow", "75");
  });

  it("menampilkan N/A pada token generate terakhir saat mode Mock aktif", () => {
    const mockUsage: TokenUsageSnapshot = {
      provider: "mock",
      model: "mock-deterministic-v1",
      token_budget: 1000000,
      periode: "harian",
      total_terpakai: 0,
      sisa_token: 1000000,
      sisa_token_budget: 1000000,
      sisa_token_provider: null,
      sisa_token_sumber: "budget",
      last_call: {
        id: 2,
        provider: "mock",
        model: "mock-deterministic-v1",
        input_tokens: null,
        output_tokens: null,
        total_tokens: null,
        tokens_na: true,
        duration_ms: 42,
        remaining_tokens_provider: null,
        created_at: "2026-12-02T08:01:00Z",
      },
      rate_limit: {
        enabled: false,
        max_requests: 10,
        window_seconds: 60,
        remaining_requests: null,
        retry_after_seconds: 0,
      },
    };

    render(<TokenUsagePanel usage={mockUsage} />);

    expect(screen.getByText("N/A")).toBeInTheDocument();
    expect(screen.getByText("Tanpa Limit")).toBeInTheDocument();
    expect(screen.getByText("42 ms")).toBeInTheDocument();
  });

  it("menampilkan catatan Fallback dari model awal dan status urutan model Gemini", () => {
    const fallbackUsage: TokenUsageSnapshot = {
      provider: "gemini",
      model: "auto",
      gemini_model_setting: "auto",
      fallback_status: [
        {
          model: "gemini-3.5-flash",
          status: "cooldown",
          cooldown_until: "2026-12-02T10:30:00Z",
        },
        {
          model: "gemini-3.5-flash-lite",
          status: "aktif",
          cooldown_until: null,
        },
      ],
      token_budget: 1000000,
      periode: "harian",
      total_terpakai: 1200,
      sisa_token: 998800,
      sisa_token_budget: 998800,
      sisa_token_provider: null,
      sisa_token_sumber: "budget",
      last_call: {
        id: 3,
        provider: "gemini",
        model: "gemini-3.5-flash-lite",
        fallback_from: "gemini-3.5-flash",
        input_tokens: 800,
        output_tokens: 400,
        total_tokens: 1200,
        tokens_na: false,
        duration_ms: 920,
        remaining_tokens_provider: null,
        created_at: "2026-12-02T09:30:00Z",
      },
      rate_limit: {
        enabled: true,
        max_requests: 10,
        window_seconds: 60,
        remaining_requests: 9,
        retry_after_seconds: 0,
      },
    };

    render(<TokenUsagePanel usage={fallbackUsage} />);

    expect(screen.getByText("Fallback dari gemini-3.5-flash")).toBeInTheDocument();
    expect(screen.getByText(/Status Urutan Fallback Gemini/i)).toBeInTheDocument();
    expect(screen.getByText(/Cooldown sampai/i)).toBeInTheDocument();
    expect(screen.getByText("Aktif")).toBeInTheDocument();
  });

  it("memungkinkan memilih model AI dan menampilkan sisa limit per model terpilih", () => {
    const onSelectModel = vi.fn().mockResolvedValue(undefined);
    const usageWithQuotas: TokenUsageSnapshot = {
      provider: "gemini",
      model: "gemini-3.6-flash",
      gemini_model_setting: "gemini-3.6-flash",
      available_models: [
        "auto",
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
        "gemini-3.6-flash",
        "gemini-2.0-flash",
      ],
      model_quotas: [
        {
          model: "gemini-3.8-flash",
          status: "aktif",
          cooldown_until: null,
          tokens_used_today: 0,
          requests_today: 0,
          token_budget: 1000000,
          sisa_token: 1000000,
          sisa_token_budget: 1000000,
          sisa_token_provider: null,
          sisa_token_sumber: "budget",
          sisa_pct: 100,
        },
        {
          model: "gemini-3.6-flash",
          status: "aktif",
          cooldown_until: null,
          tokens_used_today: 2500,
          requests_today: 2,
          token_budget: 1000000,
          sisa_token: 997500,
          sisa_token_budget: 997500,
          sisa_token_provider: null,
          sisa_token_sumber: "budget",
          sisa_pct: 100,
        },
      ],
      selected_model_quota: {
        model: "gemini-3.6-flash",
        status: "aktif",
        cooldown_until: null,
        tokens_used_today: 2500,
        requests_today: 2,
        token_budget: 1000000,
        sisa_token: 997500,
        sisa_token_budget: 997500,
        sisa_token_provider: null,
        sisa_token_sumber: "budget",
        sisa_pct: 100,
      },
      token_budget: 1000000,
      periode: "harian",
      total_terpakai: 2500,
      sisa_token: 997500,
      sisa_token_budget: 997500,
      sisa_token_provider: null,
      sisa_token_sumber: "budget",
      last_call: null,
      rate_limit: {
        enabled: true,
        max_requests: 10,
        window_seconds: 60,
        remaining_requests: 8,
        retry_after_seconds: 0,
      },
    };

    render(<TokenUsagePanel usage={usageWithQuotas} onSelectModel={onSelectModel} />);

    expect(screen.getByText("Terpakai (gemini-3.6-flash)")).toBeInTheDocument();
    expect(screen.getByText("Sisa Limit Model")).toBeInTheDocument();
    expect(screen.getAllByText("997.500").length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText("Dipilih")).toBeInTheDocument();

    const select = screen.getByLabelText("Pilih Model AI di Penggunaan Token") as HTMLSelectElement;
    fireEvent.change(select, { target: { value: "gemini-3.8-flash" } });
    expect(onSelectModel).toHaveBeenCalledWith("gemini-3.8-flash");
  });
});
