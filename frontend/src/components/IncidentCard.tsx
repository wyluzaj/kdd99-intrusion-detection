import { eventsLabel, number } from "../dashboard";
import type { DemoIncident } from "../types";

export function IncidentCard({
  incident,
  selected,
  onOpen,
}: {
  incident: DemoIncident;
  selected: boolean;
  onOpen: () => void;
}) {
  return (
    <article
      aria-current={selected ? "true" : undefined}
      className={`incident-card incident-clickable ${selected ? "incident-selected" : ""}`}
      onClick={onOpen}
      onKeyDown={(event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          onOpen();
        }
      }}
      role="button"
      tabIndex={0}
    >
      <div>
        <div className="incident-topline">
          <span className={`class-pill class-${incident.attack_class.toLowerCase()}`}>{incident.attack_class}</span>
          <span className="incident-id">{incident.id}</span>
        </div>
        <p>{incident.recommendation}</p>
      </div>
      <div className="incident-stats">
        <span><b>{number.format(incident.event_count)}</b> {eventsLabel(incident.event_count)}</span>
        <span><b>{incident.confidence}</b> pewności</span>
      </div>
    </article>
  );
}
