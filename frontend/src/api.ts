import type {
  ApplicationData,
  DemoPayload,
  HealthResponse,
  ModelInfo,
  TestMode,
  TestModesResponse,
  TestSession,
  TestSessionsResponse,
} from "./types";

const API_URL = (import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000").replace(
  /\/$/,
  "",
);

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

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
    throw new ApiError(detail ?? `Backend zwrócił HTTP ${response.status}.`, response.status);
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

// Backend prowadzi jedną analizę naraz, więc po odświeżeniu strony lub w drugiej
// karcie przeglądarka dołącza do trwającej sesji zamiast zgłaszać błąd.
export async function startTestSession(
  mode: TestMode,
): Promise<{ session: TestSession; attached: boolean }> {
  try {
    return { session: await createTestSession(mode), attached: false };
  } catch (reason: unknown) {
    if (!(reason instanceof ApiError) || reason.status !== 409) throw reason;
    const { sessions } = await requestJson<TestSessionsResponse>("/api/v1/test-sessions");
    const active = sessions.find(({ status }) => status === "queued" || status === "running");
    if (!active) throw reason;
    return { session: active, attached: true };
  }
}

export function getTestSession(sessionId: string): Promise<TestSession> {
  return requestJson<TestSession>(`/api/v1/test-sessions/${sessionId}`);
}

export function getTestSessionResult(sessionId: string): Promise<DemoPayload> {
  return requestJson<DemoPayload>(`/api/v1/test-sessions/${sessionId}/result`);
}
