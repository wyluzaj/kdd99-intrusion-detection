import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import {
  ApiError,
  getTestSession,
  getTestSessionResult,
  loadApplication,
  startTestSession,
} from "./api";
import { AnalysisIcon, IncidentsIcon, ModelIcon, MonitoringIcon } from "./components/Icons";
import { Sidebar } from "./components/Sidebar";
import type { Theme } from "./components/Sidebar";
import { Toast } from "./components/Toast";
import {
  buildIncidentSnapshot,
  filterIncidents,
  findPredictionIncident,
  formatDuration,
  incidentsToCsv,
  isScenarioComplete,
  noteChangeMessage,
  number,
  orderIncidents,
  playbackDelay,
  PLAYBACK_SPEEDS,
  remainingSeconds,
} from "./dashboard";
import type { IncidentFilters, IncidentSort, PlaybackSpeed } from "./dashboard";
import type {
  ApplicationData,
  DashboardData,
  DemoPrediction,
  IncidentStatus,
  TestMode,
  TestSession,
} from "./types";
import { IncidentsView } from "./views/IncidentsView";
import type { RegistryTab } from "./views/IncidentsView";
import { ModelView } from "./views/ModelView";
import { MonitoringView } from "./views/MonitoringView";
import { TestLauncher } from "./views/TestLauncher";

type View = "tests" | "monitoring" | "incidents" | "model";

const ALL_INCIDENTS: IncidentFilters = { type: "all", status: "all" };
const TOAST_DURATION_MS = 3000;
const viewTitles: Record<View, string> = {
  tests: "Nowa analiza",
  monitoring: "Monitoring",
  incidents: "Rejestr incydentów",
  model: "Model i wyniki",
};

function NavButton({ active, icon, label, badge, onClick }: {
  active: boolean;
  icon: ReactNode;
  label: string;
  badge?: number;
  onClick?: () => void;
}) {
  return (
    <button className={active ? "active" : ""} onClick={onClick} title={label}>
      {icon} {label} {badge !== undefined && <em>{number.format(badge)}</em>}
    </button>
  );
}

function App() {
  const [application, setApplication] = useState<ApplicationData | null>(null);
  const [data, setData] = useState<DashboardData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [startError, setStartError] = useState<string | null>(null);
  const [session, setSession] = useState<TestSession | null>(null);
  const [starting, setStarting] = useState(false);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [running, setRunning] = useState(true);
  const [speed, setSpeed] = useState<PlaybackSpeed>(1);
  const nextTickAt = useRef(0);
  const [view, setView] = useState<View>("tests");
  const [statuses, setStatuses] = useState<Record<string, IncidentStatus>>({});
  const [selectedIncidentId, setSelectedIncidentId] = useState<string | null>(null);
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [openIncidentId, setOpenIncidentId] = useState<string | null>(null);
  const [noteOpen, setNoteOpen] = useState(false);
  const [noteDraft, setNoteDraft] = useState("");
  const [toast, setToast] = useState<{ id: number; message: string } | null>(null);
  const [scrollTarget, setScrollTarget] = useState<{ id: string | null } | null>(null);
  const [incidentSort, setIncidentSort] = useState<IncidentSort>("newest");
  const [incidentFilters, setIncidentFilters] = useState<IncidentFilters>(ALL_INCIDENTS);
  const [registryTab, setRegistryTab] = useState<RegistryTab>("all");
  const [theme, setTheme] = useState<Theme>(() => {
    const saved = window.localStorage.getItem("xnetwork-theme");
    if (saved === "dark" || saved === "light") return saved;
    return window.matchMedia?.("(prefers-color-scheme: light)").matches ? "light" : "dark";
  });
  const [sidebarCollapsed, setSidebarCollapsed] = useState(
    () => window.localStorage.getItem("xnetwork-sidebar") === "collapsed",
  );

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

  // Motyw musi być ustawiony przed rysowaniem wykresu, który odczytuje kolory z CSS.
  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme;
    window.localStorage.setItem("xnetwork-theme", theme);
  }, [theme]);

  useEffect(() => {
    window.localStorage.setItem("xnetwork-sidebar", sidebarCollapsed ? "collapsed" : "expanded");
  }, [sidebarCollapsed]);

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(null), TOAST_DURATION_MS);
    return () => window.clearTimeout(timer);
  }, [toast]);

  useEffect(() => {
    if (!data || !running || currentIndex >= data.demo.batches.length - 1) return;
    const delay = playbackDelay(data.demo.interval_ms, speed);
    const now = performance.now();
    // Termin kolejnej partii nie zależy od czasu renderowania poprzedniej.
    nextTickAt.current = Math.max(nextTickAt.current, now - delay) + delay;
    const timer = window.setTimeout(
      () => setCurrentIndex((index) => index + 1),
      nextTickAt.current - now,
    );
    return () => window.clearTimeout(timer);
  }, [currentIndex, data, running, speed]);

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
  const filteredIncidents = useMemo(
    () => filterIncidents(visibleIncidents, incidentFilters, statuses),
    [incidentFilters, statuses, visibleIncidents],
  );
  const notedIncidents = useMemo(
    () => filteredIncidents.filter((item) => notes[item.id]),
    [filteredIncidents, notes],
  );
  const registryIncidents = useMemo(
    () => orderIncidents(registryTab === "notes" ? notedIncidents : filteredIncidents, openIncidentId, incidentSort),
    [filteredIncidents, incidentSort, notedIncidents, openIncidentId, registryTab],
  );

  function notify(message: string) {
    setToast({ id: Date.now(), message });
  }

  function notesWithDraft() {
    if (!openIncidentId) return notes;
    const text = noteDraft.trim();
    const next = { ...notes };
    if (text) next[openIncidentId] = text;
    else delete next[openIncidentId];
    return next;
  }

  function saveDraft() {
    const saved = notesWithDraft();
    if (openIncidentId) {
      const message = noteChangeMessage(notes[openIncidentId], saved[openIncidentId]);
      if (message) notify(message);
    }
    setNotes(saved);
    return saved;
  }

  function closeNote() {
    if (!openIncidentId) return;
    const saved = saveDraft();
    setNoteDraft(saved[openIncidentId] ?? "");
    setNoteOpen(false);
  }

  function closeIncident() {
    if (!openIncidentId) return;
    saveDraft();
    setScrollTarget({ id: null });
    setOpenIncidentId(null);
    setNoteOpen(false);
    setNoteDraft("");
  }

  useEffect(() => {
    if (openIncidentId && !registryIncidents.some((item) => item.id === openIncidentId)) closeIncident();
  });

  function clearIncidentState() {
    setStatuses({});
    setSelectedIncidentId(null);
    setNotes({});
    setOpenIncidentId(null);
    setNoteOpen(false);
    setNoteDraft("");
    setScrollTarget(null);
    setIncidentFilters(ALL_INCIDENTS);
    setRegistryTab("all");
  }

  function reset() {
    setCurrentIndex(0);
    clearIncidentState();
    setRunning(true);
    setView("monitoring");
  }

  function skipToEnd() {
    if (data) setCurrentIndex(data.demo.batches.length - 1);
  }

  function setIncidentStatus(id: string, status: IncidentStatus) {
    setStatuses((currentStatuses) => ({ ...currentStatuses, [id]: status }));
    notify(`Incydent ${id}: ${status.toLowerCase()}`);
  }

  async function startTest(mode: TestMode) {
    if (!application || starting) return;
    setStarting(true);
    setStartError(null);
    clearIncidentState();
    setSpeed(1);
    try {
      const started = await startTestSession(mode);
      let currentSession = started.session;
      setSession(currentSession);
      if (started.attached) notify("Dołączono do trwającej analizy");
      while (currentSession.status === "queued" || currentSession.status === "running") {
        await new Promise((resolve) => window.setTimeout(resolve, 300));
        currentSession = await getTestSession(currentSession.session_id);
        setSession(currentSession);
      }
      if (currentSession.status === "failed") {
        setStartError(currentSession.error ?? "Analiza nie powiodła się.");
        return;
      }
      const demo = await getTestSessionResult(currentSession.session_id);
      setData({ health: application.health, model: application.model, demo });
      setCurrentIndex(0);
      setRunning(true);
      setView("monitoring");
    } catch (reason: unknown) {
      const message = reason instanceof Error ? reason.message : "Nie udało się uruchomić analizy.";
      if (reason instanceof ApiError) setStartError(message);
      else setError(message);
    } finally {
      setStarting(false);
    }
  }

  function selectPrediction(prediction: DemoPrediction) {
    const incident = findPredictionIncident(data?.demo.incidents ?? [], prediction);
    setSelectedIncidentId(incident?.id ?? null);
  }

  function openIncident(incidentId: string) {
    if (incidentId !== openIncidentId) {
      const saved = saveDraft();
      setOpenIncidentId(incidentId);
      setNoteOpen(true);
      setNoteDraft(saved[incidentId] ?? "");
    }
    if (!registryIncidents.some((item) => item.id === incidentId)) {
      setIncidentFilters(ALL_INCIDENTS);
      setRegistryTab("all");
    }
    setSelectedIncidentId(incidentId);
    setScrollTarget({ id: incidentId });
    setView("incidents");
  }

  function toggleIncident(incidentId: string) {
    if (incidentId === openIncidentId) closeIncident();
    else openIncident(incidentId);
  }

  function showView(next: View) {
    saveDraft();
    setView(next);
  }

  function exportIncidents() {
    if (!data) return;
    const csv = incidentsToCsv(visibleIncidents, statuses, notesWithDraft());
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `xnetwork-incydenty-${data.demo.test.mode}.csv`;
    link.click();
    URL.revokeObjectURL(url);
    notify("Zapisano plik CSV z incydentami");
  }

  const toggleTheme = () => setTheme((value) => value === "dark" ? "light" : "dark");
  const toggleSidebar = () => setSidebarCollapsed((value) => !value);
  const shellClass = `app-shell ${sidebarCollapsed ? "sidebar-collapsed" : ""}`;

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
        <p>Sprawdzanie modelu i dostępnych zakresów analizy.</p>
        <div className="loader"><span /></div>
      </main>
    );
  }

  if (!data || !current) {
    return (
      <div className={shellClass}>
        <Sidebar collapsed={sidebarCollapsed} onToggleCollapsed={toggleSidebar} onToggleTheme={toggleTheme} theme={theme}>
          <NavButton active icon={<AnalysisIcon />} label="Analiza" />
        </Sidebar>
        <main className="content">
          <header className="topbar"><h1>{viewTitles.tests}</h1></header>
          <TestLauncher application={application} error={startError} session={session} starting={starting} onStart={startTest} />
        </main>
        <Toast toast={toast} />
      </div>
    );
  }

  const remaining = remainingSeconds(data.demo.batches.length, currentIndex, data.demo.interval_ms, speed);

  return (
    <div className={shellClass}>
      <Sidebar collapsed={sidebarCollapsed} onToggleCollapsed={toggleSidebar} onToggleTheme={toggleTheme} theme={theme}>
        <NavButton active={view === "tests"} icon={<AnalysisIcon />} label="Analiza" onClick={() => showView("tests")} />
        <NavButton active={view === "monitoring"} icon={<MonitoringIcon />} label="Monitoring" onClick={() => showView("monitoring")} />
        <NavButton active={view === "incidents"} badge={visibleIncidents.length} icon={<IncidentsIcon />} label="Incydenty" onClick={() => showView("incidents")} />
        <NavButton active={view === "model"} icon={<ModelIcon />} label="Model i wyniki" onClick={() => showView("model")} />
      </Sidebar>

      <main className="content">
        <header className="topbar">
          <h1>{viewTitles[view]}</h1>
          {view !== "tests" && <div className="controls">
            <div aria-label="Prędkość odtwarzania" className="speed-control" role="group">
              {PLAYBACK_SPEEDS.map((value) => (
                <button
                  aria-pressed={speed === value}
                  disabled={completed}
                  key={value}
                  onClick={() => setSpeed(value)}
                  title={`${number.format(50 * value)} rekordów na sekundę`}
                  type="button"
                >
                  {value}×
                </button>
              ))}
            </div>
            <button className="button-secondary" disabled={completed} onClick={() => setRunning((value) => !value)}>{completed ? "Zakończono" : running ? "Wstrzymaj" : "Wznów"}</button>
            <button className="button-secondary" disabled={completed} onClick={skipToEnd}>Przejdź do końca</button>
            <button className="button-primary" onClick={reset}>Od początku</button>
          </div>}
        </header>

        {view !== "tests" && view !== "monitoring" && <>
          <div className="progress-track"><span style={{ width: `${(current.record_end / data.demo.total_records) * 100}%` }} /></div>
          <div className="run-caption">
            <span>Rekord {number.format(current.record_end)} z {number.format(data.demo.total_records)}</span>
            <span>{completed ? "Analiza zakończona" : running ? `Pozostało około ${formatDuration(remaining)}` : "Analiza wstrzymana"}</span>
          </div>
        </>}

        {view === "tests" && <TestLauncher application={application} error={startError} session={session} starting={starting} onStart={startTest} />}

        {view === "monitoring" && (
          <MonitoringView
            completed={completed}
            currentRecord={current.record_end}
            demo={data.demo}
            incidents={visibleIncidents}
            onOpenIncident={openIncident}
            onSelectPrediction={selectPrediction}
            remaining={remaining}
            selectedIncidentId={selectedIncidentId}
            statuses={statuses}
            theme={theme}
          />
        )}

        {view === "incidents" && (
          <IncidentsView
            counts={{ all: filteredIncidents.length, notes: notedIncidents.length }}
            currentRecord={current.record_end}
            filters={incidentFilters}
            incidents={registryIncidents}
            noteDraft={noteDraft}
            notes={notes}
            noteOpen={noteOpen}
            onCloseNote={closeNote}
            onDraftChange={setNoteDraft}
            onExport={exportIncidents}
            onFiltersChange={setIncidentFilters}
            onOpenNote={() => setNoteOpen(true)}
            onSaveNote={saveDraft}
            onScrollHandled={() => setScrollTarget(null)}
            onSortChange={setIncidentSort}
            onStatusChange={setIncidentStatus}
            onTabChange={setRegistryTab}
            onToggleIncident={toggleIncident}
            openIncidentId={openIncidentId}
            scrollTarget={scrollTarget}
            sort={incidentSort}
            statuses={statuses}
            tab={registryTab}
          />
        )}

        {view === "model" && <ModelView completed={completed} data={data} testModes={application.testModes} />}
      </main>
      <Toast toast={toast} />
    </div>
  );
}

export default App;
