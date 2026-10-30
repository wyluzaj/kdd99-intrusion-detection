import { afterEach, describe, expect, it, vi } from "vitest";
import {
  ApiError,
  createTestSession,
  getTestSession,
  getTestSessionResult,
  loadApplication,
  startTestSession,
} from "./api";

const conflict = {
  ok: false,
  status: 409,
  json: () => Promise.resolve({ detail: "Inna sesja analizy jest już aktywna." }),
};

const responses = [
  { status: "ready", model_version: "abc123" },
  {
    model_type: "sklearn.pipeline.Pipeline",
    model_version: "abc123",
    artifact_sha256: "a".repeat(64),
    sklearn_version: "1.9.1",
    input_feature_count: 41,
    model_feature_count: 39,
    expected_features: [],
    classes: ["DoS", "Normal", "Probe", "R2L", "U2R"],
  },
  { modes: [{ mode: "short_window", name: "Krótka analiza", description: "Opis", record_count: 5000, available: true }] },
];

const session = {
  session_id: "session-1",
  mode: "short_window",
  source_start: 1,
  source_end: 5000,
  status: "completed",
  stage: "completed",
  progress_percent: 100,
  processed_records: 5000,
  total_records: 5000,
  created_at: "2026-01-01T00:00:00Z",
  started_at: "2026-01-01T00:00:01Z",
  completed_at: "2026-01-01T00:00:02Z",
  error: null,
  result_available: true,
};

const demo = {
  test: {
    mode: "short_window",
    source_start: null,
    source_end: null,
  },
  total_records: 5000,
  interval_ms: 1000,
  batches: [],
  predictions: [],
  incidents: [],
  evaluation: {
    processed: 5000,
    accuracy: 0.9,
    missed_attacks: 1,
    false_alarms: 2,
    class_counts: {},
    confusion: {
      row_labels: [],
      column_labels: [],
      values: [],
    },
  },
};

afterEach(() => vi.unstubAllGlobals());

describe("API sesji testowej", () => {
  it("pobiera stan, model i tryby bez uruchamiania analizy", async () => {
    const fetchMock = vi.fn().mockImplementation((url: string) => {
      const index = url.endsWith("/health") ? 0 : url.endsWith("/model") ? 1 : 2;
      return Promise.resolve({ ok: true, json: () => Promise.resolve(responses[index]) });
    });
    vi.stubGlobal("fetch", fetchMock);

    const result = await loadApplication();

    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(result.health.status).toBe("ready");
    expect(result.model.input_feature_count).toBe(41);
    expect(result.testModes[0].record_count).toBe(5000);
  });

  it("tworzy sesję wybranego trybu metodą POST", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(session),
    });
    vi.stubGlobal("fetch", fetchMock);

    await createTestSession("short_window");

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/test-sessions"),
      expect.objectContaining({ method: "POST", body: JSON.stringify({ mode: "short_window" }) }),
    );
  });

  it("pobiera stan oraz wynik wskazanej sesji", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(session) })
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(demo) });
    vi.stubGlobal("fetch", fetchMock);

    expect((await getTestSession("session-1")).status).toBe("completed");
    expect((await getTestSessionResult("session-1")).total_records).toBe(5000);
  });

  it("zwraca czytelny błąd statusu HTTP", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 503,
        json: () => Promise.resolve({ detail: "Brak danych demonstracyjnych." }),
      }),
    );

    await expect(loadApplication()).rejects.toThrow("Brak danych demonstracyjnych.");
  });

  it("zachowuje kod HTTP, gdy backend nie zwraca JSON", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 502,
        json: () => Promise.reject(new SyntaxError("niepoprawny JSON")),
      }),
    );

    await expect(loadApplication()).rejects.toThrow("HTTP 502");
  });

  it("zachowuje kod statusu w błędzie API", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(conflict));

    const error = await createTestSession("short_window").catch((reason: unknown) => reason);

    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(409);
  });

  it("tworzy sesję, gdy żadna inna nie jest aktywna", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: () => Promise.resolve(session) }));

    await expect(startTestSession("short_window")).resolves.toEqual({ session, attached: false });
  });

  it("dołącza do aktywnej sesji po konflikcie", async () => {
    const active = { ...session, session_id: "session-2", status: "running" };
    const history = { sessions: [active, session] };
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(conflict)
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(history) });
    vi.stubGlobal("fetch", fetchMock);

    await expect(startTestSession("full_test")).resolves.toEqual({ session: active, attached: true });
    expect(fetchMock).toHaveBeenLastCalledWith(expect.stringContaining("/api/v1/test-sessions"), expect.anything());
  });

  it("nie dołącza do sesji zakończonej przed sprawdzeniem historii", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(conflict)
      .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ sessions: [session] }) });
    vi.stubGlobal("fetch", fetchMock);

    await expect(startTestSession("full_test")).rejects.toThrow("Inna sesja analizy jest już aktywna.");
  });

  it("nie traktuje innych błędów jak konfliktu", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: false,
      status: 503,
      json: () => Promise.resolve({ detail: "Dane testowe są niedostępne." }),
    });
    vi.stubGlobal("fetch", fetchMock);

    await expect(startTestSession("full_test")).rejects.toThrow("Dane testowe są niedostępne.");
    expect(fetchMock).toHaveBeenCalledOnce();
  });
});
