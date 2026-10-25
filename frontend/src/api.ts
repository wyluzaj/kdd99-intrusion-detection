import type { DashboardData, DemoPayload, HealthResponse, ModelInfo } from "./types";

const API_URL = (import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000").replace(
  /\/$/,
  "",
);

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    headers: { Accept: "application/json" },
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

export async function loadDashboard(): Promise<DashboardData> {
  const [health, model, demo] = await Promise.all([
    getJson<HealthResponse>("/health"),
    getJson<ModelInfo>("/api/v1/model"),
    getJson<DemoPayload>("/api/v1/demo"),
  ]);
  return { health, model, demo };
}
