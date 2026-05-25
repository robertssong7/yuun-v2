// Frontend runtime config sourced from NEXT_PUBLIC_* env vars at build time.

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

// The pilot access token is intentionally client-visible — it's the only
// gate to the app. The frontend prompts the user to paste it once, stores
// it in localStorage, and sends it as Bearer on every API call.
export const BUILD_TIME_TOKEN =
  process.env.NEXT_PUBLIC_PILOT_ACCESS_TOKEN ?? "";

export const TOKEN_STORAGE_KEY = "yuun.pilot_token";
