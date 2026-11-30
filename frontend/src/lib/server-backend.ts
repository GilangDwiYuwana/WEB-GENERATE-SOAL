export const AUTH_COOKIE_NAME = "main_yuk_jwt";

export function getBackendApiUrl(): string {
  return (process.env.BACKEND_API_URL || "http://127.0.0.1:5000").replace(
    /\/+$/,
    ""
  );
}

export function isSecureCookie(): boolean {
  return process.env.COOKIE_SECURE === "true";
}
