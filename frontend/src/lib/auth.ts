import type { Session } from "@/types/auth";
import { ApiError, requestApi } from "./api";

let session: Session | null = null;
let pendingRefresh: Promise<Session | null> | null = null;

async function withCookieLock<T>(operation: () => Promise<T>): Promise<T> {
  return navigator.locks ? await navigator.locks.request("receptionist-auth", operation) : operation();
}

function browserPost(method: string, data?: unknown): Promise<Session> {
  return requestApi<Session>(`/auth/${method}`, {
    method: "POST",
    headers: { "X-CSRF-Protection": "1" },
    body: data === undefined ? undefined : JSON.stringify(data),
  });
}

export function login(email: string, password: string): Promise<Session> {
  return withCookieLock(async () => {
    session = await browserPost("login", { email, password });
    return session;
  });
}

export async function activate(token: string, password: string): Promise<void> {
  await browserPost("activate", { token, password });
}

export function restoreSession(): Promise<Session | null> {
  if (session) return Promise.resolve(session);
  if (!pendingRefresh) {
    pendingRefresh = withCookieLock(async () => {
      try {
        session = await browserPost("refresh");
      } catch (error) {
        if (!(error instanceof ApiError) || error.status !== 401) throw error;
        session = null;
      }
      return session;
    }).finally(() => { pendingRefresh = null; });
  }
  return pendingRefresh;
}

export function logout(): Promise<void> {
  return withCookieLock(async () => {
    await browserPost("logout");
    session = null;
  });
}

export async function authenticatedApi<T>(path: string, init?: RequestInit): Promise<T> {
  const current = await restoreSession();
  if (!current) throw new ApiError(401, "Sign in to continue.");

  function send(currentSession: Session): Promise<T> {
    const headers = new Headers(init?.headers);
    headers.set("Authorization", `Bearer ${currentSession.access_token}`);
    return requestApi<T>(path, { ...init, headers });
  }

  try {
    return await send(current);
  } catch (error) {
    if (!(error instanceof ApiError) || error.status !== 401) throw error;
    if (session === current) session = null;
    const renewed = await restoreSession();
    if (!renewed) {
      window.dispatchEvent(new Event("receptionist-session-ended"));
      throw new ApiError(401, "Your session has ended. Sign in again.");
    }
    return send(renewed);
  }
}
