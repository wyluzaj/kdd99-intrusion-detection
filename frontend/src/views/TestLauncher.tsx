import { number } from "../dashboard";
import type { ApplicationData, TestMode, TestSession } from "../types";

const stageLabels: Record<string, string> = {
  queued: "Oczekiwanie na rozpoczęcie",
  preparing: "Przygotowywanie danych",
  prediction: "Klasyfikowanie rekordów",
  aggregation: "Budowanie incydentów i podsumowania",
  completed: "Analiza gotowa",
  failed: "Analiza nie powiodła się",
};

export function TestLauncher({
  application,
  error,
  session,
  starting,
  onStart,
}: {
  application: ApplicationData;
  error: string | null;
  session: TestSession | null;
  starting: boolean;
  onStart: (mode: TestMode) => void;
}) {
  return (
    <section className="test-launcher">
      <div className="test-intro">
        <h2>Wybierz zakres danych</h2>
        <p>Każdy wariant analizuje rzeczywiste rekordy ze zbioru testowego KDD99.</p>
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
              {item.available ? "Rozpocznij analizę" : "Tryb niedostępny"}
            </button>
          </article>
        ))}
      </div>
      {error && <p className="test-error" role="alert">{error}</p>}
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
