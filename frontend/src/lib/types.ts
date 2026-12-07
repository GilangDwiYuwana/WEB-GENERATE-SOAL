export interface User {
  id: number;
  username: string;
  dibuat_pada?: string | null;
}

export interface PackageItem {
  id: number;
  nama: string;
  jumlah_soal: number;
  komposisi: Record<string, number>;
  batas_huruf: number;
  kata_min: number;
  kata_maks: number;
  bahasa_konten: "id" | "en" | "min" | string;
  kesulitan_diizinkan: string[];
  latest_volume?: number;
  next_volume?: string;
}

export interface IconItem {
  id: number;
  kode_hex: string;
  nama_id: string;
  kata_utama: string;
  ambigu: boolean;
  sinonim: string[];
  nama_en: string;
  deskripsi_netral: string;
  deskripsi_netral_en: string;
  tag: string[];
}

export interface RebusItem {
  tipe: "ikon" | "huruf";
  kode_hex?: string;
  kata?: string;
  coret?: string | null;
  teks?: string;
  ikon_id?: number | null;
  bahasa_ikon?: "id" | "en" | string;
}

export type ValidationStatus = "lolos" | "perlu_ditinjau" | "gagal";

export interface ValidationRuleResult {
  status: ValidationStatus;
  pesan: string;
  [key: string]: unknown;
}

export interface DraftValidation {
  status: ValidationStatus;
  bisa_disetujui: boolean;
  huruf: number;
  kata: number;
  duplikat: boolean;
  bocor: boolean;
  aturan: Record<string, ValidationRuleResult>;
  pesan: string[];
}

export interface DraftItem {
  id: number;
  job_id: number;
  bab?: number;
  urutan: number;
  jawaban_utama: string;
  jumlah_huruf: number;
  jumlah_kata: number;
  deskripsi_visual: string;
  kesulitan: string;
  kesulitan_skor: number;
  kesulitan_manual: boolean;
  varian_jawaban: string[];
  petunjuk: string;
  penjelasan: string;
  rebus: RebusItem[];
  gambar_path: string | null;
  gambar_url?: string | null;
  warna_latar?: string | null;
  gambar_status: "otomatis" | "butuh_susunan_manual" | "gambar_manual" | string;
  validasi: DraftValidation;
  status: "draf" | "disetujui" | "ditolak" | string;
}

export interface LlmUsageSummary {
  provider: string;
  model: string;
  calls: number;
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  estimasi_biaya_usd: number;
}

export interface CompositionCheck {
  status: ValidationStatus;
  pesan: string;
  terpenuhi: boolean;
  target: Record<string, number>;
  aktual: Record<string, number>;
  kurang: Record<string, number>;
  lebih: Record<string, number>;
}

export interface BabCompositionSummary {
  bab: number;
  jumlah: number;
  disetujui: number;
  target: Record<string, number>;
  komposisi_disetujui: CompositionCheck;
}

export interface JobSummary {
  target_komposisi: Record<string, number>;
  komposisi_draf: CompositionCheck;
  komposisi_disetujui: CompositionCheck;
  komposisi_per_bab?: Record<string, BabCompositionSummary>;
  jumlah_disetujui?: number;
  jumlah_total?: number;
}

export type ProgramGameMode =
  | "game_solo"
  | "bermain_bersama"
  | "daily_challenge"
  | "universal";

export type GayaKomposisiMode =
  | "simbol_visual"
  | "teks_warna"
  | "campuran"
  | "satu_gambar";

export interface GenerationJob {
  id: number;
  paket_id: number;
  paket_nama?: string | null;
  tema: string;
  nama_volume?: string;
  jumlah: number;
  jumlah_bab?: number;
  catatan: string;
  bahasa: string;
  program_game?: ProgramGameMode | string;
  gaya_komposisi?: GayaKomposisiMode | string;
  komposisi: Record<string, number> | null;
  llm_usage?: LlmUsageSummary | null;
  status: string;
  dibuat_pada: string | null;
  jumlah_draf: number;
  drafts?: DraftItem[];
}

export interface DifficultyWeights {
  per_extra_cell: number;
  per_crossed_char: number;
  per_added_char: number;
  per_ambiguous_icon: number;
  extra_words_gt3: number;
}

export interface ComparisonModelOption {
  id: string;
  provider: string;
  label: string;
  configured: boolean;
}

export interface TokenUsageLastCall {
  id: number;
  provider: string;
  model: string;
  fallback_from?: string | null;
  input_tokens: number | null;
  output_tokens: number | null;
  total_tokens: number | null;
  tokens_na: boolean;
  duration_ms: number;
  remaining_tokens_provider: number | null;
  created_at: string | null;
}

export interface GeminiFallbackStatusItem {
  model: string;
  status: "aktif" | "cooldown" | string;
  cooldown_until: string | null;
}

export interface ModelQuotaStatus {
  model: string;
  status: "aktif" | "cooldown" | string;
  cooldown_until: string | null;
  tokens_used_today: number;
  requests_today: number;
  token_budget: number;
  sisa_token: number;
  sisa_token_budget: number;
  sisa_token_provider: number | null;
  sisa_token_sumber: "provider" | "budget" | string;
  sisa_pct: number;
}

export interface RateLimitSnapshot {
  enabled: boolean;
  max_requests: number;
  window_seconds: number;
  remaining_requests: number | null;
  retry_after_seconds: number;
}

export interface TokenUsageSnapshot {
  provider: string;
  model: string;
  gemini_model_setting?: string;
  gemini_fallback_order?: string[];
  available_models?: string[];
  fallback_status?: GeminiFallbackStatusItem[];
  model_quotas?: ModelQuotaStatus[];
  selected_model_quota?: ModelQuotaStatus | null;
  token_budget: number;
  periode: string;
  total_terpakai: number;
  sisa_token: number;
  sisa_token_budget: number;
  sisa_token_provider: number | null;
  sisa_token_sumber: "provider" | "budget" | string;
  last_call: TokenUsageLastCall | null;
  rate_limit: RateLimitSnapshot;
}

export interface CompareModelDraft {
  bab: number;
  urutan: number;
  jawaban_utama: string;
  kesulitan: string;
  kesulitan_skor: number;
  petunjuk: string;
  penjelasan: string;
  rebus: RebusItem[];
  validasi_status: string;
}

export interface CompareModelResult {
  model: string;
  requested_model: string;
  provider: string;
  status: "sukses" | "error" | string;
  error: string | null;
  jumlah_soal: number;
  struktur_lolos: boolean;
  struktur_pesan: string;
  komposisi_aktual: Record<string, number>;
  input_tokens: number | null;
  output_tokens: number | null;
  total_tokens: number | null;
  tokens_na: boolean;
  duration_ms: number;
  drafts: CompareModelDraft[];
}

export interface RuntimeSettings {
  bobot_skor: DifficultyWeights;
  warna_pastel: string[];
  mode_netral: boolean;
  gaya_warna_ikon?: "natural" | "red_monochrome" | string;
  kesulitan_diizinkan: string[];
  gemini_model?: string;
  gemini_available_models?: string[];
  gemini_fallback_order?: string[];
  llm_provider?: string;
  llm_model?: string;
  rate_limit_enabled?: boolean;
  rate_limit_max?: number;
  rate_limit_window_seconds?: number;
  token_budget?: number;
  comparison_models?: ComparisonModelOption[];
}

export interface ExistingQuestionItem {
  id: number;
  jawaban: string;
  jawaban_norm: string;
  paket_id: number | null;
  sumber: string;
}
