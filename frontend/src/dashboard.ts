import type {
  AttackClass,
  DemoIncident,
  DemoPayload,
  DemoPrediction,
  IncidentStatus,
} from "./types";

const PENDING_EVIDENCE = "dostępne po zakończeniu epizodu";
export const PLAYBACK_SPEEDS = [1, 5, 20] as const;
export const ATTACK_CLASSES: DemoIncident["attack_class"][] = ["DoS", "Probe", "R2L", "U2R"];
export const INCIDENT_STATUSES: IncidentStatus[] = ["Nowy", "Potwierdzony", "Zamknięty"];
export type PlaybackSpeed = (typeof PLAYBACK_SPEEDS)[number];
export type IncidentSort =
  | "newest"
  | "oldest"
  | "priority"
  | "events"
  | "confidence"
  | "confidence-high"
  | "type";
export interface IncidentFilters {
  type: DemoIncident["attack_class"] | "all";
  status: IncidentStatus | "all";
}
export interface ClassMetric {
  label: string;
  precision: number | null;
  recall: number | null;
  f1: number | null;
  support: number;
}

export const number = new Intl.NumberFormat("pl-PL");
export const INCIDENT_PAGE_SIZE = 50;
const PRIORITY_RANKS: Record<string, number> = { Krytyczny: 3, Wysoki: 2, Średni: 1 };

export function isScenarioComplete(currentIndex: number, batchCount: number) {
  return batchCount > 0 && currentIndex >= batchCount - 1;
}

export function playbackDelay(intervalMs: number, speed: PlaybackSpeed) {
  return intervalMs / speed;
}

export function remainingSeconds(
  batchCount: number,
  currentIndex: number,
  intervalMs: number,
  speed: PlaybackSpeed,
) {
  const remainingBatches = Math.max(0, batchCount - 1 - currentIndex);
  return Math.ceil((remainingBatches * playbackDelay(intervalMs, speed)) / 1000);
}

export function formatDuration(totalSeconds: number) {
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  if (hours) return `${hours} godz. ${minutes} min ${seconds} s`;
  return minutes ? `${minutes} min ${seconds} s` : `${seconds} s`;
}

export function eventsLabel(count: number) {
  if (count === 1) return "zdarzenie";
  const lastDigit = count % 10;
  const lastTwoDigits = count % 100;
  const few = lastDigit >= 2 && lastDigit <= 4 && (lastTwoDigits < 12 || lastTwoDigits > 14);
  return few ? "zdarzenia" : "zdarzeń";
}

export function noteChangeMessage(previous: string | undefined, next: string | undefined) {
  if ((previous ?? "") === (next ?? "")) return null;
  return next ? "Notatka zapisana" : "Notatka usunięta";
}

export function incidentStatus(statuses: Record<string, IncidentStatus>, id: string) {
  return statuses[id] ?? "Nowy";
}

export function filterIncidents(
  incidents: DemoIncident[],
  filters: IncidentFilters,
  statuses: Record<string, IncidentStatus>,
) {
  return incidents.filter(
    (item) =>
      (filters.type === "all" || item.attack_class === filters.type) &&
      (filters.status === "all" || incidentStatus(statuses, item.id) === filters.status),
  );
}

function priorityRank(incident: DemoIncident) {
  return PRIORITY_RANKS[incident.priority] ?? 0;
}

// Wpisy bez pewności trafiają na koniec listy w obu kierunkach sortowania.
function confidenceValue(incident: DemoIncident, missing: number) {
  const value = Number.parseFloat(incident.confidence);
  return Number.isNaN(value) ? missing : value;
}

function compareIncidents(left: DemoIncident, right: DemoIncident, sort: IncidentSort) {
  switch (sort) {
    case "priority": return priorityRank(right) - priorityRank(left);
    case "events": return right.event_count - left.event_count;
    case "confidence":
      return confidenceValue(left, Number.POSITIVE_INFINITY) - confidenceValue(right, Number.POSITIVE_INFINITY);
    case "confidence-high":
      return confidenceValue(right, Number.NEGATIVE_INFINITY) - confidenceValue(left, Number.NEGATIVE_INFINITY);
    case "type": return left.attack_class.localeCompare(right.attack_class, "pl");
    default: return 0;
  }
}

export function orderIncidents(
  incidents: DemoIncident[],
  pinnedIncidentId: string | null,
  sort: IncidentSort,
) {
  const ordered = incidents.slice().sort((left, right) => (
    compareIncidents(left, right, sort)
    || (sort === "oldest" ? left.start_record - right.start_record : right.start_record - left.start_record)
  ));
  if (!pinnedIncidentId) return ordered;

  const pinnedIndex = ordered.findIndex((item) => item.id === pinnedIncidentId);
  if (pinnedIndex <= 0) return ordered;
  const [pinned] = ordered.splice(pinnedIndex, 1);
  return [pinned, ...ordered];
}

export function paginateIncidents(
  incidents: DemoIncident[],
  pinnedIncidentId: string | null,
  page: number,
) {
  const pinned = incidents.find((item) => item.id === pinnedIncidentId);
  const rest = pinned ? incidents.filter((item) => item !== pinned) : incidents;
  const pageCount = Math.max(1, Math.ceil(rest.length / INCIDENT_PAGE_SIZE));
  const currentPage = Math.min(Math.max(page, 1), pageCount);
  const start = (currentPage - 1) * INCIDENT_PAGE_SIZE;
  const rows = rest.slice(start, start + INCIDENT_PAGE_SIZE);
  // Otwarty wpis pozostaje widoczny niezależnie od przeglądanej strony.
  return { rows: pinned ? [pinned, ...rows] : rows, page: currentPage, pageCount };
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

export function findPredictionIncident(incidents: DemoIncident[], prediction: DemoPrediction) {
  return incidents.find(
    (item) =>
      item.attack_class === prediction.predicted_class &&
      item.start_record <= prediction.record_number &&
      item.end_record >= prediction.record_number,
  );
}

// Kolejne kliknięcia cofają wybór, a po najstarszym incydencie wraca najnowszy.
export function previousAttackIncident(
  incidents: DemoIncident[],
  attackClass: AttackClass,
  selected: DemoIncident | null,
) {
  const matching = incidents.filter((item) => item.attack_class === attackClass);
  const position = matching.findIndex((item) => item.id === selected?.id);
  return matching.at(position > 0 ? position - 1 : -1);
}

// Wybrany rekord trafia na środek okna, a przy krawędziach danych okno pozostaje pełne.
export function centeredViewEnd(record: number, windowSize: number, currentRecord: number) {
  const earliestEnd = Math.min(windowSize, currentRecord);
  return Math.min(currentRecord, Math.max(earliestEnd, record + Math.floor(windowSize / 2)));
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

export function countPredictedClasses(predictions: DemoPrediction[], currentRecord: number) {
  const counts: Record<AttackClass, number> = { Normal: 0, DoS: 0, Probe: 0, R2L: 0, U2R: 0 };
  for (const prediction of predictions) {
    if (prediction.record_number > currentRecord) break;
    counts[prediction.predicted_class] += 1;
  }
  return counts;
}

export function classMetrics(confusion: DemoPayload["evaluation"]["confusion"]) {
  const { row_labels: rows, column_labels: columns, values } = confusion;
  const labels = [...rows, ...columns.filter((label) => !rows.includes(label))];
  const classes: ClassMetric[] = labels.map((label) => {
    const row = rows.indexOf(label);
    const column = columns.indexOf(label);
    const truePositives = row >= 0 && column >= 0 ? values[row][column] : 0;
    const support = row >= 0 ? values[row].reduce((total, value) => total + value, 0) : 0;
    const predicted =
      column >= 0 ? values.reduce((total, cells) => total + cells[column], 0) : 0;
    return {
      label,
      precision: predicted ? truePositives / predicted : null,
      recall: support ? truePositives / support : null,
      f1: support ? (2 * truePositives) / (support + predicted) : null,
      support,
    };
  });
  const scored = classes.flatMap((item) => (item.f1 === null ? [] : [item.f1]));
  return {
    classes,
    macroF1: scored.length
      ? scored.reduce((total, value) => total + value, 0) / scored.length
      : null,
  };
}

function csvCell(value: string | number) {
  const text = String(value);
  return /[;"\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

export function incidentsToCsv(
  incidents: DemoIncident[],
  statuses: Record<string, IncidentStatus>,
  notes: Record<string, string>,
) {
  const header = ["ID", "Klasa", "Priorytet", "Pierwszy rekord", "Ostatni rekord", "Zdarzenia", "Pewność", "Status", "Notatka"];
  const rows = incidents.map((item) => [
    item.id,
    item.attack_class,
    item.priority,
    item.start_record,
    item.end_record,
    item.event_count,
    item.confidence,
    incidentStatus(statuses, item.id),
    notes[item.id] ?? "",
  ]);
  const lines = [header, ...rows].map((cells) => cells.map(csvCell).join(";"));
  return `\uFEFF${lines.join("\r\n")}\r\n`;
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
    records: incident.records.filter((record) => record.record_number <= currentRecord),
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
