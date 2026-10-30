import { describe, expect, it } from "vitest";
import {
  buildIncidentSnapshot,
  centeredViewEnd,
  classMetrics,
  countPredictedClasses,
  eventsLabel,
  filterIncidents,
  findPredictionIncident,
  formatDuration,
  incidentStatus,
  incidentsToCsv,
  INCIDENT_PAGE_SIZE,
  isScenarioComplete,
  noteChangeMessage,
  orderIncidents,
  paginateIncidents,
  playbackDelay,
  PLAYBACK_SPEEDS,
  previousAttackIncident,
  remainingSeconds,
  selectPredictionWindow,
  selectRecentIncidents,
} from "./dashboard";
import type { DemoIncident, DemoPrediction } from "./types";

describe("paginateIncidents", () => {
  const incidents = Array.from({ length: 120 }, (_, index) => ({
    ...incident,
    id: `EP-${index + 1}`,
  }));

  it("dzieli listę na strony i ogranicza numer strony", () => {
    const last = paginateIncidents(incidents, null, 3);

    expect(INCIDENT_PAGE_SIZE).toBe(50);
    expect(paginateIncidents(incidents, null, 1).rows).toHaveLength(50);
    expect(last).toMatchObject({ page: 3, pageCount: 3 });
    expect(last.rows.map((item) => item.id)).toEqual(incidents.slice(100).map((item) => item.id));
    expect(paginateIncidents(incidents, null, 9).page).toBe(3);
    expect(paginateIncidents([], null, 2)).toMatchObject({ rows: [], page: 1, pageCount: 1 });
  });

  it("pokazuje otwarty wpis na każdej stronie bez powielania go", () => {
    const page = paginateIncidents(incidents, "EP-120", 2);

    expect(page.rows[0].id).toBe("EP-120");
    expect(page.rows).toHaveLength(51);
    expect(page.rows.filter((item) => item.id === "EP-120")).toHaveLength(1);
  });
});

describe("eventsLabel", () => {
  it("odmienia słowo zdarzenie zgodnie z liczbą", () => {
    expect([1, 2, 4, 5, 12, 14, 22, 1699].map(eventsLabel)).toEqual([
      "zdarzenie",
      "zdarzenia",
      "zdarzenia",
      "zdarzeń",
      "zdarzeń",
      "zdarzeń",
      "zdarzenia",
      "zdarzeń",
    ]);
  });
});

describe("noteChangeMessage", () => {
  it("potwierdza tylko rzeczywistą zmianę notatki", () => {
    expect(noteChangeMessage(undefined, undefined)).toBeNull();
    expect(noteChangeMessage("Skan portów", "Skan portów")).toBeNull();
    expect(noteChangeMessage(undefined, "Skan portów")).toBe("Notatka zapisana");
    expect(noteChangeMessage("Skan", "Skan portów")).toBe("Notatka zapisana");
    expect(noteChangeMessage("Skan portów", undefined)).toBe("Notatka usunięta");
  });
});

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
  event_count: 290,
  confidence: "93.8%",
  recommendation: "Zweryfikuj ruch.",
  records: [
    {
      record_number: 848,
      confidence: 0.8,
      protocol: "tcp",
      service: "private",
      flag: "S0",
      duration: 0,
      source_bytes: 0,
      destination_bytes: 0,
      connection_count: 120,
      syn_error_rate: 1,
    },
    {
      record_number: 900,
      confidence: 0.9,
      protocol: "tcp",
      service: "private",
      flag: "S0",
      duration: 0,
      source_bytes: 0,
      destination_bytes: 0,
      connection_count: 121,
      syn_error_rate: 1,
    },
  ],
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
    expect(snapshot.records.map((record) => record.record_number)).toEqual([848]);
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

  it("odtwarza każdy zakres z taką samą liczbą rekordów na sekundę", () => {
    for (const speed of PLAYBACK_SPEEDS) {
      const delays = [100, 200, 1400].map(() => playbackDelay(1000, speed));

      expect(new Set(delays).size).toBe(1);
      expect(50 / (delays[0] / 1000)).toBe(50 * speed);
    }
  });

  it("wylicza pozostały czas dla wybranej prędkości", () => {
    expect(remainingSeconds(100, 19, 1000, 1)).toBe(80);
    expect(remainingSeconds(1400, 0, 1000, 20)).toBe(70);
    expect(remainingSeconds(100, 99, 1000, 1)).toBe(0);
    expect(formatDuration(5)).toBe("5 s");
    expect(formatDuration(76)).toBe("1 min 16 s");
    expect(formatDuration(1399)).toBe("23 min 19 s");
    expect(formatDuration(3723)).toBe("1 godz. 2 min 3 s");
  });

  it("wskazuje incydent rekordu tylko dla jego klasy i zakresu", () => {
    const attack = { ...incident, attack_class: "DoS" as const, start_record: 10, end_record: 20 };
    const find = (record_number: number, predicted_class: DemoPrediction["predicted_class"]) =>
      findPredictionIncident([attack], { record_number, predicted_class, confidence: 0.9 });

    expect(find(10, "DoS")).toBe(attack);
    expect(find(20, "DoS")).toBe(attack);
    expect(find(9, "DoS")).toBeUndefined();
    expect(find(21, "DoS")).toBeUndefined();
    expect(find(15, "Normal")).toBeUndefined();
  });

  it("traktuje incydent bez zmienionego statusu jako nowy", () => {
    expect(incidentStatus({}, "EP-001")).toBe("Nowy");
    expect(incidentStatus({ "EP-001": "Zamknięty" }, "EP-001")).toBe("Zamknięty");
  });

  it("cofa się po incydentach klasy i wraca do najnowszego", () => {
    const first = { ...incident, id: "EP-001", attack_class: "Probe" as const };
    const other = { ...incident, id: "EP-002", attack_class: "DoS" as const };
    const second = { ...incident, id: "EP-003", attack_class: "Probe" as const };
    const third = { ...incident, id: "EP-004", attack_class: "Probe" as const };
    const incidents = [first, other, second, third];

    expect(previousAttackIncident(incidents, "Probe", null)?.id).toBe("EP-004");
    expect(previousAttackIncident(incidents, "Probe", other)?.id).toBe("EP-004");
    expect(previousAttackIncident(incidents, "Probe", third)?.id).toBe("EP-003");
    expect(previousAttackIncident(incidents, "Probe", second)?.id).toBe("EP-001");
    expect(previousAttackIncident(incidents, "Probe", first)?.id).toBe("EP-004");
    expect(previousAttackIncident(incidents, "R2L", null)).toBeUndefined();
  });

  it("ustawia rekord na środku okna i zachowuje pełne okno przy krawędziach", () => {
    expect(centeredViewEnd(1000, 100, 5000)).toBe(1050);
    expect(centeredViewEnd(3, 100, 5000)).toBe(100);
    expect(centeredViewEnd(4990, 100, 5000)).toBe(5000);
    expect(centeredViewEnd(10, 100, 40)).toBe(40);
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

  it("utrzymuje wybrany incydent na górze rejestru mimo nowych wykryć", () => {
    const incidents = ["EP-001", "EP-002", "EP-003"].map((id, index) => ({
      ...incident,
      id,
      start_record: 800 + index * 100,
    }));

    expect(orderIncidents(incidents, "EP-001", "newest").map((item) => item.id)).toEqual([
      "EP-001",
      "EP-003",
      "EP-002",
    ]);
  });

  it("sortuje incydenty według typu, ale pozostawia wybrany na górze", () => {
    const incidents = [
      { ...incident, id: "EP-001", attack_class: "Probe" as const, start_record: 800 },
      { ...incident, id: "EP-002", attack_class: "DoS" as const, start_record: 900 },
      { ...incident, id: "EP-003", attack_class: "R2L" as const, start_record: 1000 },
    ];

    expect(orderIncidents(incidents, "EP-003", "type").map((item) => item.id)).toEqual([
      "EP-003",
      "EP-002",
      "EP-001",
    ]);
  });

  it("zwraca incydent na właściwe miejsce po zamknięciu notatki", () => {
    const incidents = ["EP-001", "EP-002", "EP-003"].map((id, index) => ({
      ...incident,
      id,
      start_record: 800 + index * 100,
    }));

    expect(orderIncidents(incidents, null, "newest").map((item) => item.id)).toEqual([
      "EP-003",
      "EP-002",
      "EP-001",
    ]);
  });

  it("sortuje według czasu, priorytetu, liczby zdarzeń i pewności", () => {
    const incidents = [
      { ...incident, id: "EP-001", start_record: 100, priority: "Średni", event_count: 2, confidence: "90.0%" },
      { ...incident, id: "EP-002", start_record: 200, priority: "Krytyczny", event_count: 5, confidence: "brak" },
      { ...incident, id: "EP-003", start_record: 300, priority: "Wysoki", event_count: 9, confidence: "70.0%" },
      { ...incident, id: "EP-004", start_record: 400, priority: "Wysoki", event_count: 1, confidence: "100.0%" },
    ];
    const ids = (sort: Parameters<typeof orderIncidents>[2]) =>
      orderIncidents(incidents, null, sort).map((item) => item.id);

    expect(ids("oldest")).toEqual(["EP-001", "EP-002", "EP-003", "EP-004"]);
    expect(ids("priority")).toEqual(["EP-002", "EP-004", "EP-003", "EP-001"]);
    expect(ids("events")).toEqual(["EP-003", "EP-002", "EP-001", "EP-004"]);
    expect(ids("confidence")).toEqual(["EP-003", "EP-001", "EP-004", "EP-002"]);
    expect(ids("confidence-high")).toEqual(["EP-004", "EP-001", "EP-003", "EP-002"]);
  });

  it("filtruje incydenty według typu i statusu", () => {
    const incidents = [
      { ...incident, id: "EP-001", attack_class: "DoS" as const },
      { ...incident, id: "EP-002", attack_class: "DoS" as const },
      { ...incident, id: "EP-003", attack_class: "R2L" as const },
    ];
    const statuses = { "EP-002": "Potwierdzony" as const };
    const ids = (type: "all" | "DoS", status: "all" | "Nowy" | "Potwierdzony") =>
      filterIncidents(incidents, { type, status }, statuses).map((item) => item.id);

    expect(ids("DoS", "all")).toEqual(["EP-001", "EP-002"]);
    expect(ids("all", "Nowy")).toEqual(["EP-001", "EP-003"]);
    expect(ids("DoS", "Potwierdzony")).toEqual(["EP-002"]);
  });

  it("liczy klasy wyłącznie dla już przeanalizowanych rekordów", () => {
    const counts = countPredictedClasses(
      [
        { record_number: 1, predicted_class: "Normal", confidence: 1 },
        { record_number: 2, predicted_class: "DoS", confidence: 1 },
        { record_number: 3, predicted_class: "DoS", confidence: 1 },
      ],
      2,
    );

    expect(counts).toEqual({ Normal: 1, DoS: 1, Probe: 0, R2L: 0, U2R: 0 });
  });

  it("liczy metryki klas dla niekwadratowej macierzy pomyłek", () => {
    const { classes, macroF1 } = classMetrics({
      row_labels: ["DoS", "Normal", "U2R"],
      column_labels: ["DoS", "Normal", "Probe"],
      values: [
        [8, 2, 0],
        [1, 88, 1],
        [0, 2, 0],
      ],
    });
    const byLabel = Object.fromEntries(classes.map((item) => [item.label, item]));

    expect(byLabel.DoS.precision).toBeCloseTo(8 / 9);
    expect(byLabel.DoS.recall).toBeCloseTo(0.8);
    expect(byLabel.DoS.f1).toBeCloseTo(16 / 19);
    expect(byLabel.U2R).toEqual({ label: "U2R", precision: null, recall: 0, f1: 0, support: 2 });
    expect(byLabel.Probe).toEqual({ label: "Probe", precision: 0, recall: null, f1: null, support: 0 });
    expect(macroF1).toBeCloseTo((16 / 19 + 176 / 182 + 0) / 3);
  });

  it("eksportuje CSV z polskimi znakami i poprawnym cytowaniem", () => {
    const csv = incidentsToCsv(
      [{ ...incident, id: "EP-001" }],
      { "EP-001": "Zamknięty" },
      { "EP-001": 'Sprawdź; "źródło"\nponownie' },
    );
    const [header, row] = csv.slice(1).split("\r\n");

    expect(csv.charCodeAt(0)).toBe(0xfeff);
    expect(header.split(";")).toHaveLength(9);
    expect(row).toContain("Zamknięty");
    expect(row).toContain('"Sprawdź; ""źródło""\nponownie"');
  });
});
