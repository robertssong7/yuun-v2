"use client";

import { API_BASE_URL, TOKEN_STORAGE_KEY, BUILD_TIME_TOKEN } from "./config";

export function getToken(): string {
  if (typeof window === "undefined") return BUILD_TIME_TOKEN;
  return window.localStorage.getItem(TOKEN_STORAGE_KEY) ?? BUILD_TIME_TOKEN;
}

export function setToken(t: string): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(TOKEN_STORAGE_KEY, t.trim());
}

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (!headers.has("Content-Type") && init.body && typeof init.body === "string") {
    headers.set("Content-Type", "application/json");
  }
  const res = await fetch(`${API_BASE_URL}${path}`, { ...init, headers });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`${res.status} ${res.statusText}: ${text}`);
  }
  if (res.status === 204) return undefined as unknown as T;
  return (await res.json()) as T;
}

// ─── Types ─────────────────────────────────────────────────────────────────

export type PilotUser = {
  id: string;
  display_name: string | null;
  fitzpatrick_band: "I" | "II" | "III" | "IV" | "V" | "VI" | null;
  age_band: "18-25" | "26-35" | "36-45" | "46-55" | "56-65" | "66+" | null;
  gender_presentation: string | null;
  onboarding_complete: number; // sqlite bool
};

export type MetricKey =
  | "fine_lines"
  | "laxity"
  | "hyperpigmentation"
  | "vascularity"
  | "symmetry"
  | "hairline";

export type Metric = {
  key: MetricKey;
  score: number | null;
  category: string | null;
  percentile: number | null;
  confidence: number;
  label: string;
  detail: Record<string, unknown>;
};

export type CaptureQuality = {
  score: number;
  brightness: number;
  evenness: number;
  sharpness: number;
  face_detected: boolean;
  face_frontality: number;
  resolution_pixels: number;
  rejected: boolean;
  reasons: string[];
};

export type ScanResult = {
  session_id: string;
  rejected: boolean;
  quality: CaptureQuality;
  metrics: Metric[];
  recommendation:
    | { text: string; model: string; fallback: boolean }
    | null;
};

// ─── Endpoints ─────────────────────────────────────────────────────────────

export const api = {
  health: () => call<{ ok: boolean; llm_enabled: boolean; model: string }>("/api/health"),
  getMe: () => call<{ user: PilotUser | null }>("/api/me"),
  saveMe: (profile: {
    display_name?: string | null;
    fitzpatrick_band?: PilotUser["fitzpatrick_band"];
    age_band?: PilotUser["age_band"];
    gender_presentation?: string | null;
    onboarding_complete?: boolean;
  }) =>
    call<{ user: PilotUser }>("/api/me", {
      method: "POST",
      body: JSON.stringify(profile)
    }),
  scan: (image: Blob): Promise<ScanResult> => {
    const fd = new FormData();
    fd.append("image", image, "capture.png");
    return call<ScanResult>("/api/scan", { method: "POST", body: fd });
  },
  listSessions: () =>
    call<{
      sessions: Array<{
        id: string;
        captured_at: string;
        capture_quality_score: number;
        capture_quality_rejected: number;
        capture_quality_reasons: string[];
        metric_count: number;
      }>;
    }>("/api/sessions"),
  getSession: (id: string) =>
    call<{
      session: {
        id: string;
        captured_at: string;
        capture_quality_score: number;
        capture_quality_rejected: number;
        capture_quality_reasons: string[];
      };
      metrics: Metric[];
      recommendation: { text: string; model: string } | null;
    }>(`/api/sessions/${id}`),
  trend: (metric: MetricKey) =>
    call<{
      points: Array<{
        captured_at: string;
        capture_quality_score: number;
        score: number | null;
        category: string | null;
        percentile: number | null;
        confidence: number;
        label: string;
      }>;
    }>(`/api/sessions/trend/${metric}`)
};
