import type {
  ApplicationData,
  DemoPayload,
  HealthResponse,
  ModelInfo,
  TestMode,
  TestModesResponse,
  TestSession,
} from "./types";

const API_URL = (import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000").replace(
  /\/$/,
  "",
);

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      Accept: "application/json",
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...init?.headers,
    },
  });
  if (!response.ok) {
    let detail: string | undefined;
    try {
      const payload = (await response.json()) as { detail?: unknown };
      if (typeof payload.detail === "string") detail = payload.detail;
    } catch {
      // Odpowiedź błędu nie musi zawierać JSON.
    }
    throw new Error(detail ?? `Backend zwrócił HTTP ${response.status}.`);
  }
  return (await response.json()) as T;
}

export async function loadApplication(): Promise<ApplicationData> {
  const [health, model, testModes] = await Promise.all([
    requestJson<HealthResponse>("/health"),
    requestJson<ModelInfo>("/api/v1/model"),
    requestJson<TestModesResponse>("/api/v1/test-modes"),
  ]);
  return { health, model, testModes: testModes.modes };
}

export function createTestSession(mode: TestMode): Promise<TestSession> {
  return requestJson<TestSession>("/api/v1/test-sessions", {
    method: "POST",
    body: JSON.stringify({ mode }),
  });
}

export function getTestSession(sessionId: string): Promise<TestSession> {
  return requestJson<TestSession>(`/api/v1/test-sessions/${sessionId}`);
}

export function getTestSessionResult(sessionId: string): Promise<DemoPayload> {
  return requestJson<DemoPayload>(`/api/v1/test-sessions/${sessionId}/result`);
}
