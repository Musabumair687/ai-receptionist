import type { HealthResponse } from "@/types/api";

export class ApiError extends Error {
  constructor(public readonly status: number, message: string) {
    super(message);
  }
}

export async function requestApi<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  if (init?.body) headers.set("Content-Type", "application/json");
  const response = await fetch(`/api/v1${path}`, {
    ...init, headers, credentials: "same-origin", cache: "no-store",
  });
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    const detail = error?.detail;
    const issue = Array.isArray(detail) ? detail[0] : null;
    const message = typeof detail === "string" ? detail
      : typeof detail?.message === "string" ? detail.message
      : issue ? `${issue.loc?.slice(1).join(".") || "Input"}: ${issue.msg}`
      : `Request failed (HTTP ${response.status}).`;
    throw new ApiError(response.status, message);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export async function getBackendHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const timeout = AbortSignal.timeout(5000);
  const payload = await requestApi<unknown>("/health", {
    signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
  });

  if (!payload || typeof payload !== "object" || !("status" in payload) || payload.status !== "ok") {
    throw new Error("Unexpected health response");
  }

  return { status: payload.status };
}

export type WidgetBranding = {
  clinic_name: string;
  assistant_name: string;
  welcome: string;
  color: string;
  position: "left" | "right";
  logo_path: string;
};

export type WidgetMessage = {
  id: string;
  author_kind: "contact" | "assistant";
  content: string;
  created_at: string;
};

export const getWidgetBranding = (signal?: AbortSignal) =>
  requestApi<WidgetBranding>("/widget/branding", { signal });

export function widgetPost<T>(path: "/session" | "/messages" | "/session/end" | `/booking/${string}`, payload?: object) {
  return requestApi<T>(`/widget${path}`, {
    method: "POST",
    headers: { "X-Widget-Request": "1" },
    body: payload ? JSON.stringify(payload) : undefined,
    signal: AbortSignal.timeout(40_000),
  });
}
