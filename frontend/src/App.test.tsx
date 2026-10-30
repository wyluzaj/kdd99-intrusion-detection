// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";

const CONNECTION_ERROR = "Nie udało się połączyć z backendem";

const startup: Record<string, unknown> = {
  "/health": { status: "ready", model_version: "abc123" },
  "/api/v1/model": { model_version: "abc123", classes: [] },
  "/api/v1/test-modes": {
    modes: [{ mode: "short_window", name: "Krótka analiza", description: "Opis", record_count: 5000, available: true }],
  },
};

const failedSession = {
  session_id: "session-1",
  status: "failed",
  stage: "failed",
  progress_percent: 0,
  processed_records: 0,
  total_records: 5000,
  error: "Analiza nie powiodła się. Sprawdź logi backendu.",
};

function jsonResponse(payload: unknown, status = 200) {
  return { ok: status < 400, status, json: () => Promise.resolve(payload) };
}

function stubBackend(onStart: (init: RequestInit) => unknown, sessions: unknown[] = []) {
  vi.stubGlobal("fetch", vi.fn((url: string, init: RequestInit = {}) => {
    const path = url.replace(/^https?:\/\/[^/]+/, "");
    if (path === "/api/v1/test-sessions") {
      return Promise.resolve(init.method === "POST" ? onStart(init) : jsonResponse({ sessions }));
    }
    return Promise.resolve(jsonResponse(startup[path] ?? failedSession));
  }));
}

async function startAnalysis() {
  render(<App />);
  await userEvent.click(await screen.findByRole("button", { name: "Rozpocznij analizę" }));
}

beforeEach(() => {
  vi.stubGlobal("scrollTo", vi.fn());
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("App", () => {
  it("dołącza do trwającej analizy zamiast pokazywać błąd połączenia", async () => {
    stubBackend(
      () => jsonResponse({ detail: "Inna sesja analizy jest już aktywna." }, 409),
      [{ ...failedSession, status: "running" }],
    );

    await startAnalysis();

    expect(await screen.findByText("Dołączono do trwającej analizy")).toBeTruthy();
    expect((await screen.findByRole("alert")).textContent).toBe(failedSession.error);
    expect(screen.queryByText(CONNECTION_ERROR)).toBeNull();
  });

  it("pokazuje błąd analizy obok wyboru zakresu", async () => {
    stubBackend(() => jsonResponse(failedSession));

    await startAnalysis();

    expect((await screen.findByRole("alert")).textContent).toBe(failedSession.error);
    expect(screen.getByRole("button", { name: "Rozpocznij analizę" })).toBeTruthy();
    expect(screen.queryByText(CONNECTION_ERROR)).toBeNull();
  });

  it("zgłasza odrzucenie analizy przez backend obok wyboru zakresu", async () => {
    stubBackend(() => jsonResponse({ detail: "Dane testowe są niedostępne." }, 503));

    await startAnalysis();

    expect((await screen.findByRole("alert")).textContent).toBe("Dane testowe są niedostępne.");
  });

  it("zachowuje ekran połączenia, gdy backend przestaje odpowiadać", async () => {
    stubBackend(() => Promise.reject(new TypeError("Failed to fetch")));

    await startAnalysis();

    expect(await screen.findByRole("heading", { name: CONNECTION_ERROR })).toBeTruthy();
  });
});
