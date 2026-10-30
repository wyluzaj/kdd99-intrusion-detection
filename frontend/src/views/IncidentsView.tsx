import { useEffect, useState } from "react";
import { NoteIcon } from "../components/Icons";
import { IncidentRecords } from "../components/IncidentRecords";
import {
  ATTACK_CLASSES,
  eventsLabel,
  INCIDENT_STATUSES,
  incidentStatus,
  number,
  paginateIncidents,
} from "../dashboard";
import type { IncidentFilters, IncidentSort } from "../dashboard";
import type { DemoIncident, IncidentEvidence, IncidentStatus } from "../types";

const evidenceLabels: Record<keyof IncidentEvidence, string> = {
  suspicious_records: "Rekordy podejrzane",
  protocol: "Protokół",
  service: "Usługa",
  flag: "Flaga",
  median_duration: "Mediana czasu trwania",
  median_source_bytes: "Mediana bajtów ze źródła",
  median_destination_bytes: "Mediana bajtów do celu",
  mean_connection_count: "Średnia liczba połączeń",
  mean_syn_error_rate: "Średni udział błędów SYN",
};

export type RegistryTab = "all" | "notes";

export function IncidentsView({
  incidents,
  counts,
  tab,
  sort,
  filters,
  statuses,
  notes,
  currentRecord,
  openIncidentId,
  noteOpen,
  noteDraft,
  scrollTarget,
  onTabChange,
  onSortChange,
  onFiltersChange,
  onToggleIncident,
  onDraftChange,
  onSaveNote,
  onOpenNote,
  onCloseNote,
  onStatusChange,
  onExport,
  onScrollHandled,
}: {
  incidents: DemoIncident[];
  counts: { all: number; notes: number };
  tab: RegistryTab;
  sort: IncidentSort;
  filters: IncidentFilters;
  statuses: Record<string, IncidentStatus>;
  notes: Record<string, string>;
  currentRecord: number;
  openIncidentId: string | null;
  noteOpen: boolean;
  noteDraft: string;
  scrollTarget: { id: string | null } | null;
  onTabChange: (tab: RegistryTab) => void;
  onSortChange: (sort: IncidentSort) => void;
  onFiltersChange: (filters: IncidentFilters) => void;
  onToggleIncident: (id: string) => void;
  onDraftChange: (value: string) => void;
  onSaveNote: () => void;
  onOpenNote: () => void;
  onCloseNote: () => void;
  onStatusChange: (id: string, status: IncidentStatus) => void;
  onExport: () => void;
  onScrollHandled: () => void;
}) {
  const [requestedPage, setRequestedPage] = useState(1);
  const { rows, page, pageCount } = paginateIncidents(incidents, openIncidentId, requestedPage);

  useEffect(() => {
    if (!scrollTarget) return;
    const frame = window.requestAnimationFrame(() => {
      const target = scrollTarget.id
        ? document.getElementById(`incident-${scrollTarget.id}`)
        : document.querySelector(".registry");
      target?.scrollIntoView({ behavior: "smooth", block: "start" });
      onScrollHandled();
    });
    return () => window.cancelAnimationFrame(frame);
    // Przewinięcie ma nastąpić tylko raz na żądanie.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [scrollTarget]);

  function changeTab(next: RegistryTab) {
    setRequestedPage(1);
    onTabChange(next);
  }

  function changeSort(next: IncidentSort) {
    setRequestedPage(1);
    onSortChange(next);
  }

  function changeFilters(next: IncidentFilters) {
    setRequestedPage(1);
    onFiltersChange(next);
  }

  function changePage(next: number) {
    setRequestedPage(next);
    document.querySelector(".registry")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  const noteDirty = noteDraft.trim() !== (openIncidentId ? notes[openIncidentId] ?? "" : "");

  return (
    <section className="panel registry">
      <div className="panel-heading">
        <h2>Incydenty wykryte do tej chwili</h2>
        <button className="button-secondary" onClick={onExport} type="button">Eksportuj CSV</button>
      </div>
      <div className="registry-tools">
        <div className="registry-tabs" role="tablist">
          <button aria-selected={tab === "all"} onClick={() => changeTab("all")} role="tab" type="button">
            Wszystkie <em>{number.format(counts.all)}</em>
          </button>
          <button aria-selected={tab === "notes"} onClick={() => changeTab("notes")} role="tab" type="button">
            Z notatkami <em>{number.format(counts.notes)}</em>
          </button>
        </div>
        <div className="registry-filters">
          <label>
            <span>Typ ataku</span>
            <select
              onChange={(event) => changeFilters({ ...filters, type: event.target.value as IncidentFilters["type"] })}
              value={filters.type}
            >
              <option value="all">Wszystkie</option>
              {ATTACK_CLASSES.map((label) => <option key={label} value={label}>{label}</option>)}
            </select>
          </label>
          <label>
            <span>Status</span>
            <select
              onChange={(event) => changeFilters({ ...filters, status: event.target.value as IncidentFilters["status"] })}
              value={filters.status}
            >
              <option value="all">Wszystkie</option>
              {INCIDENT_STATUSES.map((label) => <option key={label} value={label}>{label}</option>)}
            </select>
          </label>
          <label>
            <span>Sortowanie</span>
            <select onChange={(event) => changeSort(event.target.value as IncidentSort)} value={sort}>
              <option value="newest">Najnowsze</option>
              <option value="oldest">Najstarsze</option>
              <option value="priority">Priorytet</option>
              <option value="events">Liczba zdarzeń</option>
              <option value="confidence-high">Najwyższa pewność</option>
              <option value="confidence">Najniższa pewność</option>
              <option value="type">Typ incydentu</option>
            </select>
          </label>
        </div>
      </div>

      {incidents.length === 0 ? (
        <p className="empty">
          {tab === "notes" ? "Żaden incydent spełniający te kryteria nie ma jeszcze notatki." : "Brak incydentów spełniających te kryteria."}
        </p>
      ) : rows.map((incident) => {
        const status = incidentStatus(statuses, incident.id);
        const open = incident.id === openIncidentId;
        const note = notes[incident.id];
        return (
          <div className="registry-entry" key={incident.id}>
            <article
              aria-expanded={open}
              className={`registry-row ${open ? "registry-row-selected" : ""}`}
              id={`incident-${incident.id}`}
              onClick={() => onToggleIncident(incident.id)}
              onKeyDown={(event) => {
                if (event.target === event.currentTarget && (event.key === "Enter" || event.key === " ")) {
                  event.preventDefault();
                  onToggleIncident(incident.id);
                }
              }}
              role="button"
              tabIndex={0}
            >
              <div>
                <span className={`class-pill class-${incident.attack_class.toLowerCase()}`}>{incident.attack_class}</span>
                <b>{incident.id}</b>
                <small>rekordy {number.format(incident.start_record)}–{number.format(incident.end_record)}</small>
              </div>
              <div className="registry-description">
                <b>{incident.priority} priorytet · {number.format(incident.event_count)} {eventsLabel(incident.event_count)} · pewność {incident.confidence}</b>
                <span>{tab === "notes" && note ? note.split("\n")[0] : incident.recommendation}</span>
              </div>
              <span className={`status status-${status.toLowerCase()}`}>{status}</span>
              <div className="row-actions">
                {note && <span aria-label="Incydent ma notatkę" className="note-indicator" title="Incydent ma notatkę"><NoteIcon /></span>}
                <button disabled={status !== "Nowy"} onClick={(event) => { event.stopPropagation(); onStatusChange(incident.id, "Potwierdzony"); }}>Potwierdź</button>
                <button disabled={status === "Zamknięty" || currentRecord < incident.close_record} onClick={(event) => { event.stopPropagation(); onStatusChange(incident.id, "Zamknięty"); }}>Zamknij</button>
              </div>
            </article>
            {open && (
              <section className="incident-detail">
                <dl className="evidence-grid">
                  {(Object.keys(evidenceLabels) as (keyof IncidentEvidence)[]).map((key) => (
                    <div key={key}><dt>{evidenceLabels[key]}</dt><dd>{incident.evidence[key]}</dd></div>
                  ))}
                </dl>
                <IncidentRecords records={incident.records} />
                <div><h3>Notatka operatora</h3><span>{incident.id}</span></div>
                {noteOpen ? (
                  <>
                    <textarea
                      aria-label={`Notatka dla incydentu ${incident.id}`}
                      onChange={(event) => onDraftChange(event.target.value)}
                      placeholder="Dodaj obserwacje, podjęte działania lub wynik weryfikacji…"
                      rows={4}
                      value={noteDraft}
                    />
                    <div className="note-actions">
                      <span>{noteDirty ? "Niezapisane zmiany" : note ? "Notatka zapisana" : ""}</span>
                      <button className="note-close" onClick={onCloseNote} type="button">Zamknij notatkę</button>
                      <button disabled={!noteDirty} onClick={onSaveNote} type="button">Zapisz notatkę</button>
                    </div>
                  </>
                ) : (
                  <>
                    <p className="note-preview">{note ?? "Brak notatki."}</p>
                    <div className="note-actions">
                      <button onClick={onOpenNote} type="button">{note ? "Edytuj notatkę" : "Dodaj notatkę"}</button>
                    </div>
                  </>
                )}
              </section>
            )}
          </div>
        );
      })}

      {pageCount > 1 && (
        <nav aria-label="Strony rejestru" className="registry-pager">
          <button className="button-secondary" disabled={page === 1} onClick={() => changePage(page - 1)} type="button">Poprzednia</button>
          <span>Strona {number.format(page)} z {number.format(pageCount)}</span>
          <button className="button-secondary" disabled={page === pageCount} onClick={() => changePage(page + 1)} type="button">Następna</button>
        </nav>
      )}
    </section>
  );
}
