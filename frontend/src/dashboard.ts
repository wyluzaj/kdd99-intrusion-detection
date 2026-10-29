import type { DemoIncident, DemoPrediction } from "./types";

const PENDING_EVIDENCE = "dostępne po zakończeniu epizodu";

export function isScenarioComplete(currentIndex: number, batchCount: number) {
  return batchCount > 0 && currentIndex >= batchCount - 1;
}

export function buildIncidentSnapshot(
  incident: DemoIncident,
  predictions: DemoPrediction[],
  currentRecord: number,
): DemoIncident {
  if (currentRecord >= incident.close_record) return incident;

  const observed = predictions.filter(
    (prediction) =>
      prediction.record_number >= incident.start_record &&
      prediction.record_number <= currentRecord &&
      prediction.predicted_class === incident.attack_class,
  );
  const eventCount = observed.length;
  const confidenceWeight = observed.reduce(
    (total, batch) =>
      total + (batch.confidence ?? 0),
    0,
  );

  return {
    ...incident,
    end_record: currentRecord,
    event_count: eventCount,
    confidence: eventCount ? `${((confidenceWeight / eventCount) * 100).toFixed(1)}%` : "brak",
    evidence: {
      suspicious_records: eventCount,
      protocol: PENDING_EVIDENCE,
      service: PENDING_EVIDENCE,
      flag: PENDING_EVIDENCE,
      median_duration: PENDING_EVIDENCE,
      median_source_bytes: PENDING_EVIDENCE,
      median_destination_bytes: PENDING_EVIDENCE,
      mean_connection_count: PENDING_EVIDENCE,
      mean_syn_error_rate: PENDING_EVIDENCE,
    },
  };
}
