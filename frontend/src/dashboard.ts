import type { DemoIncident, DemoPrediction } from "./types";

const PENDING_EVIDENCE = "dostępne po zakończeniu epizodu";
export const PLAYBACK_DURATION_MS = 90_000;
export type IncidentSort = "newest" | "type";

export function isScenarioComplete(currentIndex: number, batchCount: number) {
  return batchCount > 0 && currentIndex >= batchCount - 1;
}

export function playbackInterval(batchCount: number, fallbackInterval: number) {
  if (batchCount <= 0) return fallbackInterval;
  return Math.max(40, Math.min(fallbackInterval, PLAYBACK_DURATION_MS / batchCount));
}

export function orderIncidents(
  incidents: DemoIncident[],
  selectedIncidentId: string | null,
  sort: IncidentSort,
) {
  const ordered = incidents.slice().sort((left, right) => {
    if (sort === "type") {
      const byType = left.attack_class.localeCompare(right.attack_class, "pl");
      if (byType !== 0) return byType;
    }
    return right.start_record - left.start_record;
  });
  if (!selectedIncidentId) return ordered;

  const selectedIndex = ordered.findIndex((item) => item.id === selectedIncidentId);
  if (selectedIndex <= 0) return ordered;
  const [selected] = ordered.splice(selectedIndex, 1);
  return [selected, ...ordered];
}

export function selectPredictionWindow(
  predictions: DemoPrediction[],
  currentRecord: number,
  windowSize: number,
  requestedEndRecord = currentRecord,
): DemoPrediction[] {
  if (windowSize <= 0 || currentRecord <= 0) return [];
  const endRecord = Math.min(currentRecord, Math.max(1, requestedEndRecord));
  const startRecord = Math.max(1, endRecord - windowSize + 1);
  return predictions.filter(
    (prediction) =>
      prediction.record_number >= startRecord &&
      prediction.record_number <= endRecord,
  );
}

export function selectRecentIncidents(
  incidents: DemoIncident[],
  selectedIncidentId: string | null,
  limit = 3,
): DemoIncident[] {
  const recent = incidents.slice(-limit).reverse();
  if (!selectedIncidentId || recent.some((item) => item.id === selectedIncidentId)) {
    return recent;
  }

  const selected = incidents.find((item) => item.id === selectedIncidentId);
  return selected ? [selected, ...recent.slice(0, Math.max(0, limit - 1))] : recent;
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
    (total, prediction) => total + (prediction.confidence ?? 0),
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
