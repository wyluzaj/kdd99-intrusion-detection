import { useEffect, useMemo, useState } from "react";
import {
  createTestSession,
  getTestSession,
  getTestSessionResult,
  loadApplication,
} from "./api";
import {
  buildIncidentSnapshot,
  isScenarioComplete,
  selectRecentIncidents,
} from "./dashboard";
import { PredictionTimeline } from "./PredictionTimeline";
import type {
  ApplicationData,
  DashboardData,
  DemoIncident,
  DemoPrediction,
  IncidentStatus,
  TestMode,
  TestSession,
} from "./types";

type View = "tests" | "monitoring" | "incidents" | "model";
type Theme = "dark" | "light";

const number = new Intl.NumberFormat("pl-PL");
const TARGET_PLAYBACK_DURATION_MS = 90_000;

function Brand() {
  return (
    <div className="brand">
      <div className="brand-mark">X</div>
      <div><b>XNetwork</b><span>KDD99 IDS</span></div>
    </div>
  );
}

function ThemeToggle({ theme, onToggle }: { theme: Theme; onToggle: () => void }) {
  const nextTheme = theme === "dark" ? "jasny" : "ciemny";
  return (
    <button
      aria-label={`Włącz tryb ${nextTheme}`}
      className="theme-toggle"
      onClick={onToggle}
      title={`Włącz tryb ${nextTheme}`}
      type="button"
    >
      <b aria-hidden="true">{theme === "dark" ? "☀" : "☾"}</b>
      <span>Tryb {nextTheme}</span>
    </button>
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

function IncidentCard({
  incident,
  active,
  selected,
  onOpen,
}: {
  incident: DemoIncident;
  active?: boolean;
  selected?: boolean;
  onOpen?: () => void;
}) {
  return (
    <article
      aria-current={selected ? "true" : undefined}
      className={`incident-card ${active ? "incident-active" : ""} ${selected ? "incident-selected" : ""} ${onOpen ? "incident-clickable" : ""}`}
      onClick={onOpen}
      onKeyDown={(event) => {
        if (onOpen && (event.key === "Enter" || event.key === " ")) {
          event.preventDefault();
          onOpen();
        }
      }}
      role={onOpen ? "button" : undefined}
      tabIndex={onOpen ? 0 : undefined}
    >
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
  const [selectedIncidentId, setSelectedIncidentId] = useState<string | null>(null);
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [noteDraft, setNoteDraft] = useState("");
  const [theme, setTheme] = useState<Theme>(() => {
    const saved = window.localStorage.getItem("xnetwork-theme");
    if (saved === "dark" || saved === "light") return saved;
    return window.matchMedia?.("(prefers-color-scheme: light)").matches ? "light" : "dark";
  });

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
    document.documentElement.dataset.theme = theme;
    window.localStorage.setItem("xnetwork-theme", theme);
  }, [theme]);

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

  useEffect(() => {
    if (view !== "incidents" || !selectedIncidentId) return;
    const frame = window.requestAnimationFrame(() => {
      document.getElementById(`incident-${selectedIncidentId}`)?.scrollIntoView({
        behavior: "smooth",
        block: "center",
      });
    });
    return () => window.cancelAnimationFrame(frame);
  }, [selectedIncidentId, view]);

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
        buildIncidentSnapshot(item, data.demo.predictions, current.record_end),
      );
  }, [current, data]);
  const activeIncident = visibleIncidents.find(
    (item) => current && item.start_record <= current.record_end && item.close_record > current.record_end,
  );
  const recentIncidents = useMemo(
    () => selectRecentIncidents(visibleIncidents, selectedIncidentId),
    [selectedIncidentId, visibleIncidents],
  );
  const progress = data && current ? (current.record_end / data.demo.total_records) * 100 : 0;

  function reset() {
    setCurrentIndex(0);
    setStatuses({});
    setSelectedIncidentId(null);
    setNotes({});
    setNoteDraft("");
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
    setSelectedIncidentId(null);
    setNotes({});
    setNoteDraft("");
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

  function selectPrediction(prediction: DemoPrediction) {
    if (prediction.predicted_class === "Normal") {
      setSelectedIncidentId(null);
      return;
    }
    const incident = data?.demo.incidents.find(
      (item) =>
        item.attack_class === prediction.predicted_class &&
        item.start_record <= prediction.record_number &&
        item.end_record >= prediction.record_number,
    );
    setSelectedIncidentId(incident?.id ?? null);
  }

  function openIncident(incidentId: string) {
    setSelectedIncidentId(incidentId);
    setNoteDraft(notes[incidentId] ?? "");
    setView("incidents");
  }

  function saveIncidentNote() {
    if (!selectedIncidentId) return;
    setNotes((currentNotes) => ({
      ...currentNotes,
      [selectedIncidentId]: noteDraft.trim(),
    }));
  }

  if (error) {
    return (
      <main className="state-screen">
        <div className="brand-mark">X</div>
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
        <div className="brand-mark pulse">X</div>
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
          <Brand />
          <nav><button className="active"><span>▷</span> Test</button></nav>
          <ThemeToggle theme={theme} onToggle={() => setTheme((value) => value === "dark" ? "light" : "dark")} />
          <div className="sidebar-footer"><span className="online-dot" /><div><b>Model gotowy</b><small>wersja {application.model.model_version}</small></div></div>
        </aside>
        <main className="content">
          <header className="topbar"><h1>Uruchom demonstrację</h1></header>
          <TestLauncher application={application} session={session} starting={starting} onStart={startTest} />
        </main>
      </div>
    );
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <Brand />
        <nav>
          <button className={view === "tests" ? "active" : ""} onClick={() => setView("tests")}><span>▷</span> Test</button>
          <button className={view === "monitoring" ? "active" : ""} onClick={() => setView("monitoring")}><span>◉</span> Monitoring</button>
          <button className={view === "incidents" ? "active" : ""} onClick={() => setView("incidents")}><span>◇</span> Incydenty <em>{visibleIncidents.length}</em></button>
          <button className={view === "model" ? "active" : ""} onClick={() => setView("model")}><span>⌁</span> Model i jakość</button>
        </nav>
        <ThemeToggle theme={theme} onToggle={() => setTheme((value) => value === "dark" ? "light" : "dark")} />
        <div className="sidebar-footer">
          <span className="online-dot" />
          <div><b>Backend online</b><small>model {data.model.model_version}</small></div>
        </div>
      </aside>

      <main className="content">
        <header className="topbar">
          <h1>{view === "tests" ? "Uruchom demonstrację" : view === "monitoring" ? "Monitoring sieci" : view === "incidents" ? "Rejestr incydentów" : "Model i jakość detekcji"}</h1>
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
              <Metric label="Wykrycia w ostatniej partii" value={number.format(current.alarm_count)} detail={`${current.attack_share.toFixed(0)}% z ${data.demo.batch_size} rekordów`} tone={current.alarm_count ? "danger" : "good"} />
              <Metric label="Otwarte incydenty" value={activeIncident ? "1" : "0"} detail={activeIncident ? `${activeIncident.attack_class} wymaga uwagi` : "brak aktywnych zagrożeń"} tone={activeIncident ? "danger" : "good"} />
              <Metric label="Dominująca klasa wykryć" value={current.attack_class ?? "Normal"} detail={current.confidence ? `${(current.confidence * 100).toFixed(1)}% średniej pewności` : "brak wykryć w ostatniej partii"} tone={current.attack_class ? "danger" : "good"} />
            </section>

            <section className="monitor-grid">
              <div className="panel chart-panel">
                <div className="panel-heading"><h2>Klasyfikacja kolejnych rekordów</h2></div>
                <PredictionTimeline
                  predictions={data.demo.predictions}
                  currentRecord={current.record_end}
                  onSelectPrediction={selectPrediction}
                  theme={theme}
                />
                <p className="panel-note">Linia schodkowa pokazuje indywidualne decyzje klasyfikatora. Pionowy skok oznacza zmianę klasy, a wyróżnione markery wskazują wykrycia ataków.</p>
              </div>
              <div className="side-stack">
                {activeIncident ? <IncidentCard incident={activeIncident} active /> : (
                  <article className="all-clear"><span>✓</span><h3>Brak aktywnego incydentu</h3><p>Ostatnie rekordy nie zawierają trwającej serii wykryć.</p></article>
                )}
                <article className="panel evidence-panel">
                  <h2>Bieżąca partia</h2>
                  <dl><div><dt>Zakres</dt><dd>{number.format(Math.max(1, current.record_end - data.demo.batch_size + 1))}–{number.format(current.record_end)}</dd></div><div><dt>Alarmy</dt><dd>{current.alarm_count}</dd></div><div><dt>Klasa</dt><dd>{current.attack_class ?? "—"}</dd></div><div><dt>Czas</dt><dd>{current.time_seconds} s</dd></div></dl>
                </article>
              </div>
            </section>

            <section className="panel recent-panel">
              <div className="panel-heading"><h2>Ostatnie wykrycia</h2></div>
              {visibleIncidents.length ? <div className="recent-list">{recentIncidents.map((incident) => <IncidentCard key={incident.id} incident={incident} selected={incident.id === selectedIncidentId} onOpen={() => openIncident(incident.id)} />)}</div> : <p className="empty">Pierwsze wykrycie pojawi się po sklasyfikowaniu rekordu jako atak.</p>}
            </section>
          </>
        )}

        {view === "incidents" && (
          <section className="panel registry">
            <div className="panel-heading"><h2>Incydenty wykryte do tej chwili</h2><span className="count-badge">{visibleIncidents.length}</span></div>
            {visibleIncidents.length === 0 ? <p className="empty">Monitoring nie wykrył jeszcze żadnego incydentu.</p> : visibleIncidents.slice().reverse().map((incident) => {
              const status = statuses[incident.id] ?? "Nowy";
              const selected = incident.id === selectedIncidentId;
              return <div className="registry-entry" key={incident.id}>
                <article
                  aria-current={selected ? "true" : undefined}
                  className={`registry-row ${selected ? "registry-row-selected" : ""}`}
                  id={`incident-${incident.id}`}
                  onClick={() => openIncident(incident.id)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter" || event.key === " ") {
                      event.preventDefault();
                      openIncident(incident.id);
                    }
                  }}
                  role="button"
                  tabIndex={0}
                >
                  <div><span className={`class-pill class-${incident.attack_class.toLowerCase()}`}>{incident.attack_class}</span><b>{incident.id}</b><small>rekordy {number.format(incident.start_record)}–{number.format(incident.end_record)}</small></div>
                  <div className="registry-description"><b>{incident.priority} priorytet · {incident.event_count} zdarzeń</b><span>{incident.recommendation}</span></div>
                  <span className={`status status-${status.toLowerCase()}`}>{status}</span>
                  <div className="row-actions">
                    {notes[incident.id] && <span aria-label="Incydent ma notatkę" className="note-indicator" title="Incydent ma notatkę">✎</span>}
                    <button disabled={status !== "Nowy"} onClick={(event) => { event.stopPropagation(); setIncidentStatus(incident.id, "Potwierdzony"); }}>Potwierdź</button>
                    <button disabled={status === "Zamknięty" || current.record_end < incident.close_record} onClick={(event) => { event.stopPropagation(); setIncidentStatus(incident.id, "Zamknięty"); }}>Zamknij</button>
                  </div>
                </article>
                {selected && <section className="incident-detail">
                  <div><h3>Notatka operatora</h3><span>{incident.id}</span></div>
                  <textarea
                    aria-label={`Notatka dla incydentu ${incident.id}`}
                    onChange={(event) => setNoteDraft(event.target.value)}
                    placeholder="Dodaj obserwacje, podjęte działania lub wynik weryfikacji…"
                    rows={4}
                    value={noteDraft}
                  />
                  <div className="note-actions">
                    <span aria-live="polite">{noteDraft.trim() === (notes[incident.id] ?? "") ? (notes[incident.id] ? "Notatka zapisana" : "") : "Niezapisane zmiany"}</span>
                    <button disabled={noteDraft.trim() === (notes[incident.id] ?? "")} onClick={saveIncidentNote}>Zapisz notatkę</button>
                  </div>
                </section>}
              </div>;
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
