import { getAccessToken } from "@/lib/auth-storage";

export function normalizeApiBaseUrl(raw?: string): string {
  const cleaned = (raw ?? "").trim().replace(/\/+$/, "");
  return cleaned || "http://localhost:8000";
}

export const API_BASE_URL = normalizeApiBaseUrl(process.env.NEXT_PUBLIC_API_BASE_URL);

export class ApiRequestError extends Error {
  constructor(
    public readonly code: string,
    message: string,
    public readonly status: number,
    public readonly details?: unknown,
  ) {
    super(message);
    this.name = "ApiRequestError";
  }
}

export async function apiRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getAccessToken();
  const headers = new Headers(init.headers);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE_URL}${path}`, { ...init, headers });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const err = body?.error;
    throw new ApiRequestError(
      err?.code ?? "HTTP_ERROR",
      err?.message ?? `Request failed (${res.status})`,
      res.status,
      err?.details,
    );
  }
  return (await res.json()) as T;
}

export async function apiDownloadText(path: string): Promise<{ text: string; filename: string }> {
  const token = getAccessToken();
  const headers = new Headers();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE_URL}${path}`, { headers });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const err = body?.error;
    throw new ApiRequestError(
      err?.code ?? "HTTP_ERROR",
      err?.message ?? `Download failed (${res.status})`,
      res.status,
      err?.details,
    );
  }

  const disp = res.headers.get("Content-Disposition") ?? "";
  const match = /filename="?([^";]+)"?/i.exec(disp);
  return {
    text: await res.text(),
    filename: match?.[1] ?? "export.md",
  };
}
