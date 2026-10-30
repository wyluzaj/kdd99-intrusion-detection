import { describe, expect, it } from "vitest";
import {
  buildIncidentSnapshot,
  isScenarioComplete,
  selectPredictionWindow,
  selectRecentIncidents,
} from "./dashboard";
import type { DemoIncident, DemoPrediction } from "./types";

const predictions: DemoPrediction[] = [
  { record_number: 848, predicted_class: "Probe", confidence: 0.8 },
  { record_number: 849, predicted_class: "Probe", confidence: 0.9 },
  { record_number: 850, predicted_class: "Probe", confidence: 1.0 },
];

const incident: DemoIncident = {
  id: "EP-001",
  attack_class: "Probe",
  priority: "Średni",
  start_record: 801,
  end_record: 1300,
  close_record: 1400,
  start_seconds: 16,
  end_seconds: 26,
  event_count: 290,
  confidence: "93.8%",
  recommendation: "Zweryfikuj ruch.",
  evidence: {
    suspicious_records: 290,
    protocol: "tcp",
    service: "private",
    flag: "SF",
    median_duration: "0 s",
    median_source_bytes: "0 B",
    median_destination_bytes: "0 B",
    mean_connection_count: "10",
    mean_syn_error_rate: "5%",
  },
};

describe("logika dashboardu", () => {
  it("nie ujawnia końcowych danych aktywnego incydentu", () => {
    const snapshot = buildIncidentSnapshot(incident, predictions, 850);

    expect(snapshot.end_record).toBe(850);
    expect(snapshot.event_count).toBe(3);
    expect(snapshot.confidence).toBe("90.0%");
    expect(snapshot.evidence.service).toContain("po zakończeniu");
  });

  it("nie ujawnia pełnych danych przed zamknięciem epizodu", () => {
    expect(buildIncidentSnapshot(incident, predictions, 1300).evidence.service).toContain(
      "po zakończeniu",
    );
  });

  it("zwraca pełne dane po zamknięciu epizodu", () => {
    expect(buildIncidentSnapshot(incident, predictions, 1400)).toBe(incident);
  });

  it("rozpoznaje ostatnią partię jako koniec scenariusza", () => {
    expect(isScenarioComplete(97, 98)).toBe(true);
    expect(isScenarioComplete(96, 98)).toBe(false);
  });

  it("wybiera przesuwane okno indywidualnych predykcji", () => {
    const stream: DemoPrediction[] = Array.from({ length: 250 }, (_, index) => ({
      record_number: index + 1,
      predicted_class: index === 198 ? "U2R" : "Normal",
      confidence: 0.9,
    }));

    const visible = selectPredictionWindow(stream, 200, 100);

    expect(visible).toHaveLength(100);
    expect(visible[0].record_number).toBe(101);
    expect(visible.at(-1)?.record_number).toBe(200);
    expect(visible.find((item) => item.predicted_class === "U2R")?.record_number).toBe(199);
  });

  it("pozwala przeglądać wcześniejszy fragment bez ujawniania przyszłości", () => {
    const stream: DemoPrediction[] = Array.from({ length: 300 }, (_, index) => ({
      record_number: index + 1,
      predicted_class: "Normal",
      confidence: 1,
    }));

    const visible = selectPredictionWindow(stream, 220, 60, 120);

    expect(visible[0].record_number).toBe(61);
    expect(visible.at(-1)?.record_number).toBe(120);
    expect(selectPredictionWindow(stream, 220, 60, 999).at(-1)?.record_number).toBe(220);
  });

  it("utrzymuje wybrany starszy incydent na liście ostatnich wykryć", () => {
    const incidents = ["EP-001", "EP-002", "EP-003", "EP-004"].map((id) => ({
      ...incident,
      id,
    }));

    expect(selectRecentIncidents(incidents, "EP-001").map((item) => item.id)).toEqual([
      "EP-001",
      "EP-004",
      "EP-003",
    ]);
    expect(selectRecentIncidents(incidents, "EP-004").map((item) => item.id)).toEqual([
      "EP-004",
      "EP-003",
      "EP-002",
    ]);
  });
});
