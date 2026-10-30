import { ClassBars } from "../components/ClassBars";
import { IncidentCard } from "../components/IncidentCard";
import { StatusStrip } from "../components/StatusStrip";
import { ATTACK_CLASSES, countPredictedClasses, selectRecentIncidents } from "../dashboard";
import { PredictionTimeline } from "../PredictionTimeline";
import type { Theme } from "../components/Sidebar";
import type { DemoIncident, DemoPayload, DemoPrediction, IncidentStatus } from "../types";

export function MonitoringView({
  demo,
  currentRecord,
  remaining,
  completed,
  incidents,
  statuses,
  selectedIncidentId,
  theme,
  onSelectPrediction,
  onOpenIncident,
}: {
  demo: DemoPayload;
  currentRecord: number;
  remaining: number;
  completed: boolean;
  incidents: DemoIncident[];
  statuses: Record<string, IncidentStatus>;
  selectedIncidentId: string | null;
  theme: Theme;
  onSelectPrediction: (prediction: DemoPrediction) => void;
  onOpenIncident: (id: string) => void;
}) {
  const counts = countPredictedClasses(demo.predictions, currentRecord);
  const attacks = ATTACK_CLASSES.reduce((total, label) => total + counts[label], 0);
  const recentIncidents = selectRecentIncidents(incidents, selectedIncidentId);

  return (
    <>
      <StatusStrip
        analysed={currentRecord}
        attacks={attacks}
        completed={completed}
        incidentCount={incidents.length}
        remaining={remaining}
        toReview={incidents.filter((item) => !statuses[item.id]).length}
        total={demo.total_records}
      />

      <section className="panel chart-panel">
        <div className="panel-heading"><h2>Klasyfikacja kolejnych rekordów</h2></div>
        <PredictionTimeline
          predictions={demo.predictions}
          currentRecord={currentRecord}
          incidents={incidents}
          onSelectPrediction={onSelectPrediction}
          selectedIncident={incidents.find((item) => item.id === selectedIncidentId) ?? null}
          theme={theme}
        />
      </section>

      <div className="monitor-bottom">
        <section className="panel">
          <div className="panel-heading"><h2>Ostatnie wykrycia</h2></div>
          {incidents.length ? (
            <div className="recent-list">
              {recentIncidents.map((incident) => (
                <IncidentCard
                  incident={incident}
                  key={incident.id}
                  onOpen={() => onOpenIncident(incident.id)}
                  selected={incident.id === selectedIncidentId}
                />
              ))}
            </div>
          ) : (
            <p className="empty">Pierwsze wykrycie pojawi się po sklasyfikowaniu rekordu jako atak.</p>
          )}
        </section>
        <section className="panel">
          <div className="panel-heading"><h2>Wykrycia według klasy</h2></div>
          <ClassBars rows={ATTACK_CLASSES.map((label) => ({ label, value: counts[label] }))} />
        </section>
      </div>

      <p className="page-note">
        Prototyp: odtwarzanie historycznych rekordów KDD Cup 1999. Aplikacja nie przechwytuje ruchu sieciowego na żywo.
      </p>
    </>
  );
}
