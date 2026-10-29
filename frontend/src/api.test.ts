import { afterEach, describe, expect, it, vi } from "vitest";
import { loadDashboard } from "./api";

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
  {
    test: {
      mode: "guided",
      seed: 42,
      source_start: null,
      source_end: null,
    },
    total_records: 4900,
    batch_size: 50,
    interval_ms: 1000,
    threshold: 25,
    batches: [],
    incidents: [],
    evaluation: {
      processed: 4900,
      accuracy: 0.9,
      missed_attacks: 1,
      false_alarms: 2,
      class_counts: {},
      confusion: { row_labels: [], column_labels: [], values: [] },
    },
  },
];

afterEach(() => vi.unstubAllGlobals());

describe("loadDashboard", () => {
  it("pobiera stan, model i scenariusz równolegle", async () => {
    const fetchMock = vi.fn().mockImplementation((url: string) => {
      const index = url.endsWith("/health") ? 0 : url.endsWith("/model") ? 1 : 2;
      return Promise.resolve({ ok: true, json: () => Promise.resolve(responses[index]) });
    });
    vi.stubGlobal("fetch", fetchMock);

    const result = await loadDashboard();

    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(result.health.status).toBe("ready");
    expect(result.model.input_feature_count).toBe(41);
    expect(result.demo.total_records).toBe(4900);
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

    await expect(loadDashboard()).rejects.toThrow("Brak danych demonstracyjnych.");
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

    await expect(loadDashboard()).rejects.toThrow("HTTP 502");
  });
});
