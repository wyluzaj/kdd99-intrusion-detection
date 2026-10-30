import type { ReactNode } from "react";

function Icon({ children }: { children: ReactNode }) {
  return (
    <svg
      aria-hidden="true"
      className="icon"
      fill="none"
      stroke="currentColor"
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeWidth="1.8"
      viewBox="0 0 24 24"
    >
      {children}
    </svg>
  );
}

export function AnalysisIcon() {
  return <Icon><circle cx="11" cy="11" r="7" /><path d="m20 20-4-4" /></Icon>;
}

export function MonitoringIcon() {
  return <Icon><path d="M3 12h4l3-8 4 16 3-8h4" /></Icon>;
}

export function IncidentsIcon() {
  return <Icon><path d="M12 3 5 6v5c0 4.5 3 8 7 10 4-2 7-5.5 7-10V6z" /><path d="M12 8v4" /><path d="M12 16h.01" /></Icon>;
}

export function ModelIcon() {
  return <Icon><path d="M4 20V10" /><path d="M10 20V4" /><path d="M16 20v-7" /><path d="M22 20H2" /></Icon>;
}

export function SunIcon() {
  return <Icon><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></Icon>;
}

export function MoonIcon() {
  return <Icon><path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z" /></Icon>;
}

export function CheckIcon() {
  return <Icon><path d="m5 13 4 4L19 7" /></Icon>;
}

export function CollapseIcon() {
  return <Icon><path d="m15 6-6 6 6 6" /></Icon>;
}

export function ExpandIcon() {
  return <Icon><path d="m9 6 6 6-6 6" /></Icon>;
}

export function NoteIcon() {
  return <Icon><path d="M4 20h4L19 9l-4-4L4 16z" /><path d="m13 7 4 4" /></Icon>;
}
