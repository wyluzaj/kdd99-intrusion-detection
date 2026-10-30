import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import {
  centeredViewEnd,
  eventsLabel,
  findPredictionIncident,
  number,
  previousAttackIncident,
  selectPredictionWindow,
} from "./dashboard";
import type { AttackClass, DemoIncident, DemoPrediction } from "./types";

const CLASS_ORDER: AttackClass[] = ["U2R", "R2L", "Probe", "DoS", "Normal"];
const CLASS_COLORS: Record<AttackClass, string> = {
  Normal: "#33d6c5",
  DoS: "#ff5f68",
  Probe: "#ffb85c",
  R2L: "#a073ff",
  U2R: "#ff7a1a",
};
const DEFAULT_WINDOW_SIZE = 100;
const MIN_WINDOW_SIZE = 30;
const MAX_WINDOW_SIZE = 500;
const CHART_HEIGHT = 310;
const MARGINS = { left: 68, right: 18, top: 24, bottom: 38 };
const ROW_GAP = (CHART_HEIGHT - MARGINS.top - MARGINS.bottom) / (CLASS_ORDER.length - 1);
const BAR_HEIGHT = 28;
const MIN_BAR_WIDTH = 3;
const MIN_FRAME_WIDTH = 8;
const SELECTION_COLOR = "#ffffff";

function clamp(value: number, minimum: number, maximum: number) {
  return Math.min(maximum, Math.max(minimum, value));
}

export function PredictionTimeline({
  predictions,
  currentRecord,
  incidents,
  onSelectPrediction,
  selectedIncident,
  theme,
}: {
  predictions: DemoPrediction[];
  currentRecord: number;
  incidents: DemoIncident[];
  onSelectPrediction?: (prediction: DemoPrediction) => void;
  selectedIncident: DemoIncident | null;
  theme: "dark" | "light";
}) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const dragRef = useRef<{ pointerId: number; startX: number; startEnd: number } | null>(null);
  const suppressClickRef = useRef(false);
  const [chartWidth, setChartWidth] = useState(800);
  const [windowSize, setWindowSize] = useState(DEFAULT_WINDOW_SIZE);
  const [viewEnd, setViewEnd] = useState(currentRecord);
  const [followingLive, setFollowingLive] = useState(true);
  const [hovered, setHovered] = useState<DemoPrediction | null>(null);

  useLayoutEffect(() => {
    if (followingLive) setViewEnd(currentRecord);
  }, [currentRecord, followingLive]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const observer = new ResizeObserver(([entry]) => {
      if (entry) setChartWidth(Math.max(320, entry.contentRect.width));
    });
    observer.observe(canvas);
    return () => observer.disconnect();
  }, []);

  const visible = useMemo(
    () => selectPredictionWindow(predictions, currentRecord, windowSize, viewEnd),
    [currentRecord, predictions, viewEnd, windowSize],
  );
  const visibleStart = visible.at(0)?.record_number ?? 0;
  const visibleEnd = visible.at(-1)?.record_number ?? 0;
  const hoveredIncident = hovered && findPredictionIncident(incidents, hovered);
  const selectedInView =
    selectedIncident &&
    selectedIncident.end_record >= visibleStart &&
    selectedIncident.start_record <= visibleEnd
      ? selectedIncident
      : null;
  const inspected = hoveredIncident ?? selectedInView;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ratio = window.devicePixelRatio || 1;
    const pixelWidth = Math.round(chartWidth * ratio);
    const pixelHeight = Math.round(CHART_HEIGHT * ratio);
    if (canvas.width !== pixelWidth) canvas.width = pixelWidth;
    if (canvas.height !== pixelHeight) canvas.height = pixelHeight;
    const context = canvas.getContext("2d");
    if (!context) return;
    const canvasStyle = window.getComputedStyle(canvas);
    const gridColor = canvasStyle.getPropertyValue("--chart-grid").trim();
    const labelColor = canvasStyle.getPropertyValue("--chart-label").trim();
    const normalColor = canvasStyle.getPropertyValue("--chart-normal").trim();
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    context.clearRect(0, 0, chartWidth, CHART_HEIGHT);

    const plotWidth = chartWidth - MARGINS.left - MARGINS.right;
    const yForClass = (attackClass: AttackClass) =>
      MARGINS.top + CLASS_ORDER.indexOf(attackClass) * ROW_GAP;
    const cellWidth = plotWidth / Math.max(1, visible.length);
    const xForIndex = (index: number) => MARGINS.left + index * cellWidth;

    context.font = '13px "Segoe UI", sans-serif';
    context.textBaseline = "middle";
    CLASS_ORDER.forEach((attackClass) => {
      const y = yForClass(attackClass);
      context.beginPath();
      context.strokeStyle = gridColor;
      context.lineWidth = 1;
      context.moveTo(MARGINS.left, y);
      context.lineTo(chartWidth - MARGINS.right, y);
      context.stroke();
      // Etykiety klas ataków są przyciskami nałożonymi na wykres.
      if (attackClass === "Normal") {
        context.fillStyle = labelColor;
        context.textAlign = "right";
        context.fillText(attackClass, MARGINS.left - 12, y);
      }
    });

    // Sąsiednie rekordy tej samej klasy tworzą jeden ciągły pasek.
    let runStart = 0;
    for (let index = 1; index <= visible.length; index += 1) {
      const runClass = visible[runStart].predicted_class;
      if (index < visible.length && visible[index].predicted_class === runClass) continue;
      context.fillStyle = runClass === "Normal" ? normalColor : CLASS_COLORS[runClass];
      context.fillRect(
        xForIndex(runStart),
        yForClass(runClass) - BAR_HEIGHT / 2,
        Math.max(MIN_BAR_WIDTH, (index - runStart) * cellWidth),
        BAR_HEIGHT,
      );
      runStart = index;
    }

    if (selectedInView) {
      // Znacznik wyboru leży wewnątrz paska incydentu, a nie wokół niego.
      const first = Math.max(0, selectedInView.start_record - visibleStart);
      const last = Math.min(visible.length - 1, selectedInView.end_record - visibleStart);
      const x = xForIndex(first);
      const top = yForClass(selectedInView.attack_class) - BAR_HEIGHT / 2;
      const width = Math.max(MIN_BAR_WIDTH, (last - first + 1) * cellWidth);
      context.fillStyle = SELECTION_COLOR;
      context.strokeStyle = SELECTION_COLOR;
      context.lineWidth = 2;
      if (width >= MIN_FRAME_WIDTH) {
        context.strokeRect(x + 3, top + 3, width - 6, BAR_HEIGHT - 6);
      } else {
        context.fillRect(x + width / 2 - 1, top + 5, 2, BAR_HEIGHT - 10);
      }
    }

    context.fillStyle = labelColor;
    context.textBaseline = "alphabetic";
    context.textAlign = "left";
    context.fillText(String(visibleStart), MARGINS.left, CHART_HEIGHT - 9);
    context.textAlign = "right";
    context.fillText(String(visibleEnd), chartWidth - MARGINS.right, CHART_HEIGHT - 9);
  }, [chartWidth, selectedInView, theme, visible, visibleEnd, visibleStart]);

  function predictionAt(clientX: number) {
    const canvas = canvasRef.current;
    if (!canvas || visible.length === 0) return null;
    const bounds = canvas.getBoundingClientRect();
    const plotWidth = bounds.width - MARGINS.left - MARGINS.right;
    const ratio = clamp((clientX - bounds.left - MARGINS.left) / plotWidth, 0, 1);
    return visible[Math.min(visible.length - 1, Math.floor(ratio * visible.length))] ?? null;
  }

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const handleWheel = (event: WheelEvent) => {
      event.preventDefault();
      event.stopPropagation();
      if (event.deltaY === 0) return;

      const bounds = canvas.getBoundingClientRect();
      const cursorRatio = clamp(
        (event.clientX - bounds.left - MARGINS.left) /
          (bounds.width - MARGINS.left - MARGINS.right),
        0,
        1,
      );
      const nextSize = clamp(
        Math.round(windowSize * (event.deltaY > 0 ? 1.2 : 0.8)),
        MIN_WINDOW_SIZE,
        MAX_WINDOW_SIZE,
      );
      const currentStart = viewEnd - windowSize + 1;
      const anchorRecord = currentStart + cursorRatio * (windowSize - 1);
      const nextStart = anchorRecord - cursorRatio * (nextSize - 1);
      const nextEnd = clamp(Math.round(nextStart + nextSize - 1), 1, currentRecord);
      setFollowingLive(false);
      setWindowSize(nextSize);
      setViewEnd(nextEnd);
    };

    canvas.addEventListener("wheel", handleWheel, { passive: false });
    return () => canvas.removeEventListener("wheel", handleWheel);
  }, [currentRecord, viewEnd, windowSize]);

  function returnToLive() {
    setFollowingLive(true);
    setViewEnd(currentRecord);
    setHovered(null);
  }

  function jumpToIncident(incident: DemoIncident) {
    const end = Math.min(incident.end_record, currentRecord);
    const prediction = predictions.find((item) => item.record_number === end);
    setFollowingLive(false);
    setViewEnd(centeredViewEnd(Math.round((incident.start_record + end) / 2), windowSize, currentRecord));
    setHovered(null);
    if (prediction) onSelectPrediction?.(prediction);
  }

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
        <div className="timeline-mode">
          <span className={followingLive ? "live" : "history"}>
            {followingLive ? "Najnowsze rekordy" : `Historia ${visibleStart}–${visibleEnd}`}
          </span>
          {!followingLive && (
            <button onClick={returnToLive} type="button">Powrót do najnowszych</button>
          )}
        </div>
      </div>

      <div className="canvas-wrap">
        <canvas
          aria-label={`Linia klasyfikacji rekordów od ${visibleStart} do ${visibleEnd}`}
          className="prediction-canvas"
          onClick={(event) => {
            if (suppressClickRef.current) {
              suppressClickRef.current = false;
              return;
            }
            const prediction = predictionAt(event.clientX);
            if (prediction) onSelectPrediction?.(prediction);
          }}
          onDoubleClick={returnToLive}
          onMouseLeave={() => setHovered(null)}
          onPointerMove={(event) => {
            if (dragRef.current) {
              const bounds = event.currentTarget.getBoundingClientRect();
              const delta = event.clientX - dragRef.current.startX;
              if (Math.abs(delta) > 3) {
                suppressClickRef.current = true;
                setFollowingLive(false);
              }
              const recordShift = Math.round((-delta / bounds.width) * windowSize);
              setViewEnd(clamp(dragRef.current.startEnd + recordShift, 1, currentRecord));
            } else {
              setHovered(predictionAt(event.clientX));
            }
          }}
          onPointerDown={(event) => {
            event.currentTarget.setPointerCapture(event.pointerId);
            dragRef.current = {
              pointerId: event.pointerId,
              startX: event.clientX,
              startEnd: viewEnd,
            };
            suppressClickRef.current = false;
            setHovered(null);
          }}
          onPointerCancel={() => {
            dragRef.current = null;
          }}
          onPointerUp={(event) => {
            if (dragRef.current?.pointerId === event.pointerId) {
              event.currentTarget.releasePointerCapture(event.pointerId);
              dragRef.current = null;
            }
          }}
          ref={canvasRef}
          role="img"
        />
        {CLASS_ORDER.map((attackClass, index) => {
          if (attackClass === "Normal") return null;
          const target = previousAttackIncident(incidents, attackClass, selectedIncident);
          const stepping = selectedIncident?.attack_class === attackClass;
          return (
            <button
              className="axis-jump"
              disabled={!target}
              key={attackClass}
              onClick={() => target && jumpToIncident(target)}
              style={{ top: MARGINS.top + index * ROW_GAP }}
              title={target ? `Przejdź do ${stepping ? "poprzedniego" : "ostatniego"} ataku ${attackClass}` : `Brak wykryć ${attackClass}`}
              type="button"
            >
              {attackClass}
            </button>
          );
        })}
      </div>

      <div className="chart-info" aria-live="polite">
        {inspected && (
          <div className="chart-tooltip">
            <span>Incydent <b>{inspected.id}</b></span>
            <span>Klasa <b className={`text-${inspected.attack_class.toLowerCase()}`}>{inspected.attack_class}</b></span>
            <span><b>{number.format(inspected.event_count)}</b> {eventsLabel(inspected.event_count)}</span>
            <span>Pewność <b>{inspected.confidence}</b></span>
          </div>
        )}
      </div>
    </div>
  );
}
