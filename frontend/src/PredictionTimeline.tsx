import { useEffect, useMemo, useState } from "react";
import { selectPredictionWindow } from "./dashboard";
import type { AttackClass, DemoPrediction } from "./types";

const CLASS_ORDER: AttackClass[] = ["U2R", "R2L", "Probe", "DoS", "Normal"];
const WINDOW_SIZES = [60, 100, 200] as const;

function confidenceLabel(confidence: number | null) {
  return confidence === null ? "brak danych" : `${(confidence * 100).toFixed(1)}%`;
}

export function PredictionTimeline({
  predictions,
  currentRecord,
  running,
}: {
  predictions: DemoPrediction[];
  currentRecord: number;
  running: boolean;
}) {
  const [windowSize, setWindowSize] = useState<number>(100);
  const [historyEnd, setHistoryEnd] = useState(currentRecord);
  const [selected, setSelected] = useState<DemoPrediction | null>(null);

  useEffect(() => {
    if (running) {
      setHistoryEnd(currentRecord);
      setSelected(null);
    }
  }, [currentRecord, running]);

  const visible = useMemo(
    () => selectPredictionWindow(predictions, currentRecord, windowSize, historyEnd),
    [currentRecord, historyEnd, predictions, windowSize],
  );

  const width = 1000;
  const height = 310;
  const left = 76;
  const right = 20;
  const top = 24;
  const bottom = 45;
  const plotWidth = width - left - right;
  const plotHeight = height - top - bottom;
  const rowGap = plotHeight / (CLASS_ORDER.length - 1);
  const yForClass = (attackClass: AttackClass) =>
    top + CLASS_ORDER.indexOf(attackClass) * rowGap;
  const xForIndex = (index: number) =>
    visible.length <= 1
      ? left + plotWidth / 2
      : left + (index / (visible.length - 1)) * plotWidth;

  const firstRecord = visible.at(0)?.record_number ?? 0;
  const lastRecord = visible.at(-1)?.record_number ?? 0;

  return (
    <div className="prediction-timeline">
      <div className="timeline-toolbar">
        <div className="timeline-legend" aria-label="Legenda klas">
          {CLASS_ORDER.slice().reverse().map((attackClass) => (
            <span key={attackClass}>
              <i className={`timeline-dot point-${attackClass.toLowerCase()}`} />
              {attackClass}
            </span>
          ))}
        </div>
        <div className="window-controls" aria-label="Liczba widocznych rekordów">
          {WINDOW_SIZES.map((size) => (
            <button
              className={windowSize === size ? "active" : ""}
              key={size}
              onClick={() => {
                setWindowSize(size);
                setSelected(null);
              }}
              type="button"
            >
              {size}
            </button>
          ))}
        </div>
      </div>

      <svg
        aria-label={`Klasyfikacja rekordów od ${firstRecord} do ${lastRecord}`}
        className="prediction-chart"
        role="img"
        viewBox={`0 0 ${width} ${height}`}
      >
        {CLASS_ORDER.map((attackClass, index) => {
          const y = top + index * rowGap;
          return (
            <g key={attackClass}>
              <line className="timeline-grid-line" x1={left} x2={width - right} y1={y} y2={y} />
              <text className="timeline-y-label" textAnchor="end" x={left - 14} y={y + 4}>
                {attackClass}
              </text>
            </g>
          );
        })}
        {visible.map((prediction, index) => {
          const x = xForIndex(index);
          const y = yForClass(prediction.predicted_class);
          const label = `Rekord ${prediction.record_number}: ${prediction.predicted_class}, pewność ${confidenceLabel(prediction.confidence)}`;
          const choose = () => setSelected(prediction);
          return (
            <circle
              aria-label={label}
              className={`prediction-point point-${prediction.predicted_class.toLowerCase()} ${selected?.record_number === prediction.record_number ? "selected" : ""}`}
              cx={x}
              cy={y}
              key={prediction.record_number}
              onClick={choose}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") choose();
              }}
              r={prediction.predicted_class === "Normal" ? 3.2 : 4.8}
              role="button"
              tabIndex={0}
            >
              <title>{label}</title>
            </circle>
          );
        })}
        <text className="timeline-x-label" x={left} y={height - 12}>{firstRecord}</text>
        <text className="timeline-x-label" textAnchor="end" x={width - right} y={height - 12}>{lastRecord}</text>
      </svg>

      <div className="history-control">
        <label htmlFor="timeline-history">
          {running ? "Śledzenie najnowszych rekordów" : "Przeglądanie historii"}
        </label>
        <input
          disabled={running}
          id="timeline-history"
          max={Math.max(1, currentRecord)}
          min="1"
          onChange={(event) => {
            setHistoryEnd(Number(event.target.value));
            setSelected(null);
          }}
          type="range"
          value={Math.min(historyEnd, Math.max(1, currentRecord))}
        />
        <button
          disabled={running || historyEnd === currentRecord}
          onClick={() => {
            setHistoryEnd(currentRecord);
            setSelected(null);
          }}
          type="button"
        >
          Najnowsze
        </button>
      </div>

      {selected && (
        <div className="selected-prediction" aria-live="polite">
          <span>Rekord <b>{selected.record_number}</b></span>
          <span>Klasa <b className={`text-${selected.predicted_class.toLowerCase()}`}>{selected.predicted_class}</b></span>
          <span>Pewność <b>{confidenceLabel(selected.confidence)}</b></span>
        </div>
      )}
    </div>
  );
}
