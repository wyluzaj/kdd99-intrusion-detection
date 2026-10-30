import { formatDuration, number } from "../dashboard";

export function StatusStrip({
  analysed,
  total,
  remaining,
  completed,
  attacks,
  incidentCount,
  toReview,
}: {
  analysed: number;
  total: number;
  remaining: number;
  completed: boolean;
  attacks: number;
  incidentCount: number;
  toReview: number;
}) {
  return (
    <section aria-label="Stan analizy" className="status-strip">
      <div className="progress-track"><span style={{ width: `${(analysed / total) * 100}%` }} /></div>
      <div className="status-items">
        <div>
          <span>Przeanalizowano</span>
          <strong>{number.format(analysed)} / {number.format(total)}</strong>
          <small>{completed ? "analiza zakończona" : `pozostało około ${formatDuration(remaining)}`}</small>
        </div>
        <div>
          <span>Wykryte ataki</span>
          <strong>{number.format(attacks)}</strong>
          <small>{((attacks / analysed) * 100).toFixed(1)}% przeanalizowanych rekordów</small>
        </div>
        <div>
          <span>Incydenty</span>
          <strong>{number.format(incidentCount)}</strong>
          <small>{number.format(toReview)} do przejrzenia</small>
        </div>
      </div>
    </section>
  );
}
