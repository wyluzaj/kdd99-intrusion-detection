import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { selectPredictionWindow } from "./dashboard";
import type { AttackClass, DemoPrediction } from "./types";

const CLASS_ORDER: AttackClass[] = ["U2R", "R2L", "Probe", "DoS", "Normal"];
const CLASS_COLORS: Record<AttackClass, string> = {
  Normal: "#33d6c5",
  DoS: "#ff5f68",
  Probe: "#ffb85c",
  R2L: "#a073ff",
  U2R: "#ff4459",
};
const DEFAULT_WINDOW_SIZE = 100;
const MIN_WINDOW_SIZE = 30;
const MAX_WINDOW_SIZE = 500;
const CHART_HEIGHT = 310;
const MARGINS = { left: 68, right: 18, top: 24, bottom: 38 };

function confidenceLabel(confidence: number | null) {
  return confidence === null ? "brak danych" : `${(confidence * 100).toFixed(1)}%`;
}

function clamp(value: number, minimum: number, maximum: number) {
  return Math.min(maximum, Math.max(minimum, value));
}

export function PredictionTimeline({
  predictions,
  currentRecord,
  onSelectPrediction,
  theme,
}: {
  predictions: DemoPrediction[];
  currentRecord: number;
  onSelectPrediction?: (prediction: DemoPrediction) => void;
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
  const [selected, setSelected] = useState<DemoPrediction | null>(null);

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
  const inspected = hovered ?? selected;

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
    const transitionColor = canvasStyle.getPropertyValue("--chart-transition").trim();
    const selectionColor = canvasStyle.getPropertyValue("--chart-selection").trim();
    const markerOutline = canvasStyle.getPropertyValue("--chart-marker-outline").trim();
    const normalColor = canvasStyle.getPropertyValue("--chart-normal").trim();
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    context.clearRect(0, 0, chartWidth, CHART_HEIGHT);

    const plotWidth = chartWidth - MARGINS.left - MARGINS.right;
    const plotHeight = CHART_HEIGHT - MARGINS.top - MARGINS.bottom;
    const rowGap = plotHeight / (CLASS_ORDER.length - 1);
    const yForClass = (attackClass: AttackClass) =>
      MARGINS.top + CLASS_ORDER.indexOf(attackClass) * rowGap;
    const xForIndex = (index: number) =>
      visible.length <= 1
        ? MARGINS.left + plotWidth / 2
        : MARGINS.left + (index / (visible.length - 1)) * plotWidth;

    context.font = '11px "Segoe UI", sans-serif';
    context.textBaseline = "middle";
    CLASS_ORDER.forEach((attackClass, index) => {
      const y = MARGINS.top + index * rowGap;
      context.beginPath();
      context.strokeStyle = gridColor;
      context.lineWidth = 1;
      context.moveTo(MARGINS.left, y);
      context.lineTo(chartWidth - MARGINS.right, y);
      context.stroke();
      context.fillStyle = labelColor;
      context.textAlign = "right";
      context.fillText(attackClass, MARGINS.left - 12, y);
    });

    for (let index = 0; index < visible.length - 1; index += 1) {
      const current = visible[index];
      const next = visible[index + 1];
      const x = xForIndex(index);
      const nextX = xForIndex(index + 1);
      const y = yForClass(current.predicted_class);
      const nextY = yForClass(next.predicted_class);

      context.beginPath();
      context.strokeStyle = current.predicted_class === "Normal"
        ? normalColor
        : CLASS_COLORS[current.predicted_class];
      context.globalAlpha = current.predicted_class === "Normal" ? 0.55 : 1;
      context.lineWidth = current.predicted_class === "Normal" ? 2 : 3.5;
      context.moveTo(x, y);
      context.lineTo(nextX, y);
      context.stroke();

      if (y !== nextY) {
        context.beginPath();
        context.strokeStyle = transitionColor;
        context.globalAlpha = 1;
        context.lineWidth = 1.5;
        context.moveTo(nextX, y);
        context.lineTo(nextX, nextY);
        context.stroke();
      }
    }
    context.globalAlpha = 1;

    visible.forEach((prediction, index) => {
      if (prediction.predicted_class === "Normal") return;
      const x = xForIndex(index);
      const y = yForClass(prediction.predicted_class);
      const isRare = prediction.predicted_class === "R2L" || prediction.predicted_class === "U2R";
      context.beginPath();
      context.fillStyle = CLASS_COLORS[prediction.predicted_class];
      context.strokeStyle = isRare ? markerOutline : canvasStyle.color;
      context.lineWidth = isRare ? 2.5 : 1.5;
      context.arc(x, y, 5.5, 0, Math.PI * 2);
      context.fill();
      context.stroke();
    });

    if (selected) {
      const selectedIndex = visible.findIndex(
        (prediction) => prediction.record_number === selected.record_number,
      );
      if (selectedIndex >= 0) {
        const x = xForIndex(selectedIndex);
        const y = yForClass(selected.predicted_class);
        context.beginPath();
        context.strokeStyle = selectionColor;
        context.lineWidth = 2;
        context.arc(x, y, 9, 0, Math.PI * 2);
        context.stroke();
      }
    }

    context.fillStyle = labelColor;
    context.textBaseline = "alphabetic";
    context.textAlign = "left";
    context.fillText(String(visibleStart), MARGINS.left, CHART_HEIGHT - 9);
    context.textAlign = "right";
    context.fillText(String(visibleEnd), chartWidth - MARGINS.right, CHART_HEIGHT - 9);
  }, [chartWidth, selected, theme, visible, visibleEnd, visibleStart]);

  function predictionAt(clientX: number) {
    const canvas = canvasRef.current;
    if (!canvas || visible.length === 0) return null;
    const bounds = canvas.getBoundingClientRect();
    const plotWidth = bounds.width - MARGINS.left - MARGINS.right;
    const ratio = clamp((clientX - bounds.left - MARGINS.left) / plotWidth, 0, 1);
    return visible[Math.round(ratio * (visible.length - 1))] ?? null;
  }

  function returnToLive() {
    setFollowingLive(true);
    setViewEnd(currentRecord);
    setSelected(null);
    setHovered(null);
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
            {followingLive ? "Bieżący ruch" : `Historia ${visibleStart}–${visibleEnd}`}
          </span>
          {!followingLive && (
            <button onClick={returnToLive} type="button">Powrót do bieżącego</button>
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
            setSelected(prediction);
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
          onWheel={(event) => {
            event.preventDefault();
            const bounds = event.currentTarget.getBoundingClientRect();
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
            setSelected(null);
          }}
          ref={canvasRef}
          role="img"
        />
        {inspected && (
          <div className="chart-tooltip" aria-live="polite">
            <span>Rekord <b>{inspected.record_number}</b></span>
            <span>Klasa <b className={`text-${inspected.predicted_class.toLowerCase()}`}>{inspected.predicted_class}</b></span>
            <span>Pewność <b>{confidenceLabel(inspected.confidence)}</b></span>
          </div>
        )}
      </div>

      <div className="timeline-help">
        <span>Przeciągnij: historia</span>
        <span>Kółko myszy: przybliżenie</span>
        <span>Podwójne kliknięcie: bieżący ruch</span>
        <b>{visible.length} rekordów w widoku</b>
      </div>
    </div>
  );
}
