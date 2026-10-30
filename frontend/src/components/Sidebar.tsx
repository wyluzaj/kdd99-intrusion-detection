import type { ReactNode } from "react";
import { CollapseIcon, ExpandIcon, MoonIcon, SunIcon } from "./Icons";

export type Theme = "dark" | "light";

function ThemeToggle({ theme, onToggle }: { theme: Theme; onToggle: () => void }) {
  const nextTheme = theme === "dark" ? "jasny" : "ciemny";
  return (
    <button
      aria-label={`Włącz tryb ${nextTheme}`}
      className="theme-toggle"
      onClick={onToggle}
      title={`Włącz tryb ${nextTheme}`}
      type="button"
    >
      {theme === "dark" ? <SunIcon /> : <MoonIcon />}
      <span>Tryb {nextTheme}</span>
    </button>
  );
}

export function Sidebar({
  theme,
  onToggleTheme,
  collapsed,
  onToggleCollapsed,
  children,
}: {
  theme: Theme;
  onToggleTheme: () => void;
  collapsed: boolean;
  onToggleCollapsed: () => void;
  children: ReactNode;
}) {
  const collapseLabel = collapsed ? "Rozwiń panel" : "Zwiń panel";
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-mark">X</div>
        <div><b>XNetwork</b><span>KDD99 IDS</span></div>
      </div>
      <nav>{children}</nav>
      <ThemeToggle theme={theme} onToggle={onToggleTheme} />
      <button
        aria-expanded={!collapsed}
        aria-label={collapseLabel}
        className="theme-toggle sidebar-toggle"
        onClick={onToggleCollapsed}
        title={collapseLabel}
        type="button"
      >
        {collapsed ? <ExpandIcon /> : <CollapseIcon />}
        <span>{collapseLabel}</span>
      </button>
    </aside>
  );
}
