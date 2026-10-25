import type { DemoBatch, DemoIncident } from "./types";

const PENDING_EVIDENCE = "dostępne po zakończeniu epizodu";

export function isScenarioComplete(currentIndex: number, batchCount: number) {
  return batchCount > 0 && currentIndex >= batchCount - 1;
}

export function buildIncidentSnapshot(
  incident: DemoIncident,
  batches: DemoBatch[],
  currentRecord: number,
): DemoIncident {
  if (currentRecord >= incident.close_record) return incident;

  const observed = batches.filter(
    (batch) =>
      batch.record_end >= incident.start_record &&
      batch.record_end <= currentRecord &&
      batch.attack_class === incident.attack_class,
  );
  const eventCount = observed.reduce(
    (total, batch) => total + batch.dominant_class_count,
    0,
  );
  const confidenceWeight = observed.reduce(
    (total, batch) =>
      total + (batch.confidence ?? 0) * batch.dominant_class_count,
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
