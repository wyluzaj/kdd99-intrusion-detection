import { describe, expect, it } from "vitest";
import { buildIncidentSnapshot, isScenarioComplete } from "./dashboard";
import type { DemoBatch, DemoIncident } from "./types";

const batches: DemoBatch[] = [
  {
    time_seconds: 17,
    record_end: 850,
    attack_share: 62,
    attack_class: "Probe",
    alarm_count: 31,
    dominant_class_count: 28,
    confidence: 0.9,
  },
  {
    time_seconds: 18,
    record_end: 900,
    attack_share: 72,
    attack_class: "Probe",
    alarm_count: 36,
    dominant_class_count: 33,
    confidence: 0.96,
  },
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
    const snapshot = buildIncidentSnapshot(incident, batches, 850);

    expect(snapshot.end_record).toBe(850);
    expect(snapshot.event_count).toBe(28);
    expect(snapshot.confidence).toBe("90.0%");
    expect(snapshot.evidence.service).toContain("po zakończeniu");
  });

  it("nie ujawnia pełnych danych przed zamknięciem epizodu", () => {
    expect(buildIncidentSnapshot(incident, batches, 1300).evidence.service).toContain(
      "po zakończeniu",
    );
  });

  it("zwraca pełne dane po zamknięciu epizodu", () => {
    expect(buildIncidentSnapshot(incident, batches, 1400)).toBe(incident);
  });

  it("rozpoznaje ostatnią partię jako koniec scenariusza", () => {
    expect(isScenarioComplete(97, 98)).toBe(true);
    expect(isScenarioComplete(96, 98)).toBe(false);
  });
});
