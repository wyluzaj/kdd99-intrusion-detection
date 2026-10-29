import { useEffect, useMemo, useState } from "react";
import {
  createTestSession,
  getTestSession,
  getTestSessionResult,
  loadApplication,
} from "./api";
import { buildIncidentSnapshot, isScenarioComplete } from "./dashboard";
import type {
  ApplicationData,
  DashboardData,
  DemoBatch,
  DemoIncident,
  IncidentStatus,
  TestMode,
  TestSession,
} from "./types";

type View = "tests" | "monitoring" | "incidents" | "model";

const number = new Intl.NumberFormat("pl-PL");
const TARGET_PLAYBACK_DURATION_MS = 90_000;

function Timeline({
  batches,
  currentIndex,
  threshold,
}: {
  batches: DemoBatch[];
  currentIndex: number;
  threshold: number;
}) {
  const width = 1000;
  const height = 250;
  const plotHeight = 190;
  const visible = batches.slice(0, currentIndex + 1);
  const points = visible
    .map((batch, index) => {
      const x = batches.length === 1 ? 0 : (index / (batches.length - 1)) * width;
      const y = plotHeight - (batch.attack_share / 100) * plotHeight + 24;
      return `${x},${y}`;
    })
    .join(" ");
  const lastX =
    batches.length === 1 ? 0 : (currentIndex / (batches.length - 1)) * width;
  const thresholdY = plotHeight - (threshold / 100) * plotHeight + 24;
  const area = points ? `0,${plotHeight + 24} ${points} ${lastX},${plotHeight + 24}` : "";

  return (
    <div className="chart-wrap" aria-label="Natężenie alarmów w czasie">
      <div className="chart-legend">
        <span><i className="legend-line" />Natężenie alarmów</span>
        <span><i className="legend-threshold" />Próg {threshold}%</span>
      </div>
      <svg viewBox={`0 0 ${width} ${height}`} role="img">
        {[25, 50, 75, 100].map((value) => {
          const y = plotHeight - (value / 100) * plotHeight + 24;
          return <line key={value} x1="0" y1={y} x2={width} y2={y} className="grid-line" />;
        })}
        <line x1="0" y1={thresholdY} x2={width} y2={thresholdY} className="threshold-line" />
        {area && <polygon points={area} className="chart-area" />}
        {points && <polyline points={points} className="chart-line" />}
        <line x1={lastX} y1="18" x2={lastX} y2={plotHeight + 24} className="cursor-line" />
      </svg>
      <div className="axis-labels"><span>0 s</span><span>{batches.at(-1)?.time_seconds ?? 0} s</span></div>
    </div>
  );
}

function Metric({ label, value, detail, tone = "neutral" }: {
  label: string;
  value: string;
  detail: string;
  tone?: "neutral" | "danger" | "good";
}) {
  return (
    <article className={`metric metric-${tone}`}>
      <div className="metric-label">{label}</div>
      <strong>{value}</strong>
      <span>{detail}</span>
    </article>
  );
}

function IncidentCard({ incident, active }: { incident: DemoIncident; active?: boolean }) {
  return (
    <article className={`incident-card ${active ? "incident-active" : ""}`}>
      <div className="incident-topline">
        <span className={`class-pill class-${incident.attack_class.toLowerCase()}`}>{incident.attack_class}</span>
        <span className="incident-id">{incident.id}</span>
      </div>
      <h3>{active ? "Aktywne zagrożenie" : `Wykrycie ${incident.attack_class}`}</h3>
      <p>{incident.recommendation}</p>
      <div className="incident-stats">
        <span><b>{incident.event_count}</b> zdarzeń</span>
        <span><b>{incident.confidence}</b> pewności</span>
        <span><b>{incident.evidence.service}</b> usługa</span>
      </div>
    </article>
  );
}

const stageLabels: Record<string, string> = {
  queued: "Oczekiwanie na rozpoczęcie",
  preparing: "Przygotowywanie danych",
  prediction: "Klasyfikowanie rekordów",
  aggregation: "Budowanie incydentów i podsumowania",
  completed: "Analiza gotowa",
  failed: "Analiza nie powiodła się",
};

function TestLauncher({
  application,
  session,
  starting,
  onStart,
}: {
  application: ApplicationData;
  session: TestSession | null;
  starting: boolean;
  onStart: (mode: TestMode) => void;
}) {
  return (
    <section className="test-launcher">
      <div className="test-intro">
        <p className="eyebrow">DEMONSTRACJA SYSTEMU IDS</p>
        <h2>Wybierz zakres ruchu do analizy</h2>
        <p>
          Każdy wariant wykorzystuje rzeczywiste rekordy ze zbioru testowego KDD99.
          Po przygotowaniu wyników aplikacja automatycznie uruchomi monitoring.
        </p>
      </div>
      <div className="test-mode-grid">
        {application.testModes.map((item) => (
          <article className="test-mode-card" key={item.mode}>
            <div>
              <span className="record-count">{number.format(item.record_count)} rekordów</span>
              <h3>{item.name}</h3>
              <p>{item.description}</p>
            </div>
            <button
              className="button-primary"
              disabled={starting || !item.available}
              onClick={() => onStart(item.mode)}
            >
              {item.available ? "Uruchom analizę" : "Tryb niedostępny"}
            </button>
          </article>
        ))}
      </div>
      {session && starting && (
        <article className="session-progress" aria-live="polite">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">PRZYGOTOWANIE MONITORINGU</p>
              <h2>{stageLabels[session.stage] ?? session.stage}</h2>
            </div>
            <strong>{session.progress_percent.toFixed(0)}%</strong>
          </div>
          <div className="progress-track">
            <span style={{ width: `${session.progress_percent}%` }} />
          </div>
          <p>
            Przeanalizowano {number.format(session.processed_records)} z {number.format(session.total_records)} rekordów.
          </p>
        </article>
      )}
    </section>
  );
}

function App() {
  const [application, setApplication] = useState<ApplicationData | null>(null);
  const [data, setData] = useState<DashboardData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [session, setSession] = useState<TestSession | null>(null);
  const [starting, setStarting] = useState(false);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [running, setRunning] = useState(true);
  const [view, setView] = useState<View>("tests");
  const [statuses, setStatuses] = useState<Record<string, IncidentStatus>>({});

  useEffect(() => {
    let cancelled = false;
    loadApplication()
      .then((loaded) => {
        if (!cancelled) setApplication(loaded);
      })
      .catch((reason: unknown) => {
        if (!cancelled) {
          setError(reason instanceof Error ? reason.message : "Nieznany błąd połączenia.");
        }
      });
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    if (!data || !running || currentIndex >= data.demo.batches.length - 1) return;
    const playbackInterval = Math.max(
      40,
      Math.min(
        data.demo.interval_ms,
        TARGET_PLAYBACK_DURATION_MS / data.demo.batches.length,
      ),
    );
    const timer = window.setTimeout(
      () => setCurrentIndex((index) => index + 1),
      playbackInterval,
    );
    return () => window.clearTimeout(timer);
  }, [currentIndex, data, running]);

  const current = data?.demo.batches[currentIndex];
  const completed = isScenarioComplete(
    currentIndex,
    data?.demo.batches.length ?? 0,
  );
  const visibleIncidents = useMemo(() => {
    if (!data || !current) return [];
    return data.demo.incidents
      .filter((item) => item.start_record <= current.record_end)
      .map((item) =>
        buildIncidentSnapshot(item, data.demo.batches, current.record_end),
      );
  }, [current, data]);
  const activeIncident = visibleIncidents.find(
    (item) => current && item.start_record <= current.record_end && item.close_record > current.record_end,
  );
  const progress = data && current ? (current.record_end / data.demo.total_records) * 100 : 0;

  function reset() {
    setCurrentIndex(0);
    setStatuses({});
    setRunning(true);
    setView("monitoring");
  }

  function setIncidentStatus(id: string, status: IncidentStatus) {
    setStatuses((currentStatuses) => ({ ...currentStatuses, [id]: status }));
  }

  async function startTest(mode: TestMode) {
    if (!application || starting) return;
    setStarting(true);
    setError(null);
    setStatuses({});
    try {
      let currentSession = await createTestSession(mode);
      setSession(currentSession);
      while (currentSession.status === "queued" || currentSession.status === "running") {
        await new Promise((resolve) => window.setTimeout(resolve, 300));
        currentSession = await getTestSession(currentSession.session_id);
        setSession(currentSession);
      }
      if (currentSession.status === "failed") {
        throw new Error(currentSession.error ?? "Analiza nie powiodła się.");
      }
      const demo = await getTestSessionResult(currentSession.session_id);
      setData({ health: application.health, model: application.model, demo });
      setCurrentIndex(0);
      setRunning(true);
      setView("monitoring");
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Nie udało się uruchomić analizy.");
    } finally {
      setStarting(false);
    }
  }

  if (error) {
    return (
      <main className="state-screen">
        <div className="brand-mark">S</div>
        <h1>Nie udało się połączyć z backendem</h1>
        <p>{error}</p>
        <code>docker compose up --build</code>
        <button onClick={() => window.location.reload()}>Spróbuj ponownie</button>
      </main>
    );
  }

  if (!application) {
    return (
      <main className="state-screen">
        <div className="brand-mark pulse">S</div>
        <h1>Łączenie z aplikacją</h1>
        <p>Sprawdzanie dostępności modelu i wariantów demonstracji.</p>
        <div className="loader"><span /></div>
      </main>
    );
  }

  if (!data || !current) {
    return (
      <div className="app-shell">
        <aside className="sidebar">
          <div className="brand"><div className="brand-mark">S</div><div><b>Sentinel</b><span>KDD99 IDS</span></div></div>
          <nav><button className="active"><span>▷</span> Test</button></nav>
          <div className="sidebar-footer"><span className="online-dot" /><div><b>Model gotowy</b><small>wersja {application.model.model_version}</small></div></div>
        </aside>
        <main className="content">
          <header className="topbar"><div><p className="eyebrow">LABORATORYJNE CENTRUM OPERACYJNE</p><h1>Uruchom demonstrację</h1></div></header>
          <TestLauncher application={application} session={session} starting={starting} onStart={startTest} />
        </main>
      </div>
    );
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><div className="brand-mark">S</div><div><b>Sentinel</b><span>KDD99 IDS</span></div></div>
        <nav>
          <button className={view === "tests" ? "active" : ""} onClick={() => setView("tests")}><span>▷</span> Test</button>
          <button className={view === "monitoring" ? "active" : ""} onClick={() => setView("monitoring")}><span>◉</span> Monitoring</button>
          <button className={view === "incidents" ? "active" : ""} onClick={() => setView("incidents")}><span>◇</span> Incydenty <em>{visibleIncidents.length}</em></button>
          <button className={view === "model" ? "active" : ""} onClick={() => setView("model")}><span>⌁</span> Model i jakość</button>
        </nav>
        <div className="sidebar-footer">
          <span className="online-dot" />
          <div><b>Backend online</b><small>model {data.model.model_version}</small></div>
        </div>
      </aside>

      <main className="content">
        <header className="topbar">
          <div><p className="eyebrow">LABORATORYJNE CENTRUM OPERACYJNE</p><h1>{view === "tests" ? "Uruchom demonstrację" : view === "monitoring" ? "Monitoring sieci" : view === "incidents" ? "Rejestr incydentów" : "Model i jakość detekcji"}</h1></div>
          {view !== "tests" && <div className="controls">
            <button className="button-secondary" disabled={completed} onClick={() => setRunning((value) => !value)}>{completed ? "Zakończono" : running ? "Wstrzymaj" : "Wznów"}</button>
            <button className="button-primary" onClick={reset}>Uruchom od nowa</button>
          </div>}
        </header>

        {view !== "tests" && <><div className="progress-track"><span style={{ width: `${progress}%` }} /></div>
        <div className="run-caption"><span>Rekord {number.format(current.record_end)} z {number.format(data.demo.total_records)}</span><span>{completed ? "Scenariusz zakończony" : running ? "Analiza trwa" : "Symulacja wstrzymana"} · {current.time_seconds} s</span></div></>}

        {view === "tests" && <TestLauncher application={application} session={session} starting={starting} onStart={startTest} />}

        {view === "monitoring" && (
          <>
            <section className="metrics-grid">
              <Metric label="Przetworzone rekordy" value={number.format(current.record_end)} detail={`${progress.toFixed(0)}% scenariusza`} />
              <Metric label="Natężenie alarmów" value={`${current.attack_share.toFixed(0)}%`} detail={`próg alarmowy ${data.demo.threshold}%`} tone={current.attack_share >= data.demo.threshold ? "danger" : "good"} />
              <Metric label="Otwarte incydenty" value={activeIncident ? "1" : "0"} detail={activeIncident ? `${activeIncident.attack_class} wymaga uwagi` : "brak aktywnych zagrożeń"} tone={activeIncident ? "danger" : "good"} />
              <Metric label="Bieżący sygnał" value={current.attack_class ?? "Normal"} detail={current.confidence ? `${(current.confidence * 100).toFixed(1)}% pewności` : "ruch poniżej progu"} tone={current.attack_class ? "danger" : "good"} />
            </section>

            <section className="monitor-grid">
              <div className="panel chart-panel">
                <div className="panel-heading"><div><p className="eyebrow">TELEMETRIA</p><h2>Natężenie alarmów</h2></div><span className="live-badge"><i /> LIVE</span></div>
                <Timeline batches={data.demo.batches} currentIndex={currentIndex} threshold={data.demo.threshold} />
                <p className="panel-note">Każdy punkt reprezentuje partię {data.demo.batch_size} rekordów. Przekroczenie linii progowej rozpoczyna analizę incydentu.</p>
              </div>
              <div className="side-stack">
                {activeIncident ? <IncidentCard incident={activeIncident} active /> : (
                  <article className="all-clear"><span>✓</span><h3>Brak aktywnego incydentu</h3><p>Ruch pozostaje poniżej ustalonego progu alarmowego.</p></article>
                )}
                <article className="panel evidence-panel">
                  <p className="eyebrow">BIEŻĄCA PARTIA</p>
                  <dl><div><dt>Zakres</dt><dd>{number.format(Math.max(1, current.record_end - data.demo.batch_size + 1))}–{number.format(current.record_end)}</dd></div><div><dt>Alarmy</dt><dd>{current.alarm_count}</dd></div><div><dt>Klasa</dt><dd>{current.attack_class ?? "—"}</dd></div><div><dt>Czas</dt><dd>{current.time_seconds} s</dd></div></dl>
                </article>
              </div>
            </section>

            <section className="panel recent-panel">
              <div className="panel-heading"><div><p className="eyebrow">HISTORIA</p><h2>Ostatnie wykrycia</h2></div><button className="text-button" onClick={() => setView("incidents")}>Pokaż rejestr →</button></div>
              {visibleIncidents.length ? <div className="recent-list">{visibleIncidents.slice(-3).reverse().map((incident) => <IncidentCard key={incident.id} incident={incident} />)}</div> : <p className="empty">Pierwsze wykrycie pojawi się po przekroczeniu progu alarmowego.</p>}
            </section>
          </>
        )}

        {view === "incidents" && (
          <section className="panel registry">
            <div className="panel-heading"><div><p className="eyebrow">KOLEJKA OPERATORA</p><h2>Incydenty wykryte do tej chwili</h2></div><span className="count-badge">{visibleIncidents.length}</span></div>
            {visibleIncidents.length === 0 ? <p className="empty">Monitoring nie wykrył jeszcze żadnego incydentu.</p> : visibleIncidents.slice().reverse().map((incident) => {
              const status = statuses[incident.id] ?? "Nowy";
              return <article className="registry-row" key={incident.id}>
                <div><span className={`class-pill class-${incident.attack_class.toLowerCase()}`}>{incident.attack_class}</span><b>{incident.id}</b><small>rekordy {number.format(incident.start_record)}–{number.format(incident.end_record)}</small></div>
                <div className="registry-description"><b>{incident.priority} priorytet · {incident.event_count} zdarzeń</b><span>{incident.recommendation}</span></div>
                <span className={`status status-${status.toLowerCase()}`}>{status}</span>
                <div className="row-actions">
                  <button disabled={status !== "Nowy"} onClick={() => setIncidentStatus(incident.id, "Potwierdzony")}>Potwierdź</button>
                  <button disabled={status === "Zamknięty" || current.record_end < incident.close_record} onClick={() => setIncidentStatus(incident.id, "Zamknięty")}>Zamknij</button>
                </div>
              </article>;
            })}
          </section>
        )}

        {view === "model" && (
          <div className="model-grid">
            <section className="panel model-card">
              <p className="eyebrow">AKTYWNY ARTEFAKT</p><h2>Random Forest pipeline</h2>
              <dl><div><dt>Wersja modelu</dt><dd>{data.model.model_version}</dd></div><div><dt>scikit-learn</dt><dd>{data.model.sklearn_version}</dd></div><div><dt>Wejście API</dt><dd>{data.model.input_feature_count} cech</dd></div><div><dt>Cechy modelu</dt><dd>{data.model.model_feature_count} cech</dd></div></dl>
              <div className="hash"><span>SHA-256</span><code>{data.model.artifact_sha256}</code></div>
            </section>
            {completed ? (
              <>
                <section className="panel quality-card">
                  <p className="eyebrow">SCENARIUSZ DEMONSTRACYJNY</p><h2>Jakość klasyfikacji</h2>
                  <div className="quality-number">{(data.demo.evaluation.accuracy * 100).toFixed(2)}<span>%</span></div><p>accuracy na {number.format(data.demo.evaluation.processed)} rekordach scenariusza</p>
                  <div className="quality-errors"><span><b>{data.demo.evaluation.false_alarms}</b> fałszywe alarmy</span><span><b>{data.demo.evaluation.missed_attacks}</b> pominięte ataki</span></div>
                  <p className="panel-note">To wynik demonstracji. Oficjalne wyniki całego zbioru testowego są zapisane oddzielnie w raporcie eksperymentu.</p>
                </section>
                <section className="panel class-card">
                  <p className="eyebrow">ROZKŁAD PREDYKCJI</p><h2>Klasy ruchu</h2>
                  <div className="class-bars">{data.model.classes.map((label) => {
                    const value = data.demo.evaluation.class_counts[label] ?? 0;
                    const max = Math.max(...Object.values(data.demo.evaluation.class_counts));
                    return <div key={label}><span>{label}</span><div><i style={{ width: `${(value / max) * 100}%` }} /></div><b>{number.format(value)}</b></div>;
                  })}</div>
                </section>
              </>
            ) : (
              <section className="panel quality-card">
                <p className="eyebrow">SCENARIUSZ DEMONSTRACYJNY</p><h2>Ocena po zakończeniu</h2>
                <p>Wyniki jakości i rozkład predykcji pojawią się po przetworzeniu wszystkich rekordów.</p>
                <p className="panel-note">Zapobiega to ujawnianiu rezultatu symulacji przed jej zakończeniem.</p>
              </section>
            )}
          </div>
        )}
      </main>
    </div>
  );
}

export default App;
