// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ComponentProps } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { DemoIncident } from "../types";
import { IncidentsView } from "./IncidentsView";

const incident: DemoIncident = {
  id: "INC-0001",
  attack_class: "DoS",
  priority: "Wysoki",
  start_record: 1,
  end_record: 10,
  close_record: 20,
  event_count: 10,
  confidence: "99,0%",
  recommendation: "Sprawdź źródło ruchu.",
  evidence: {
    suspicious_records: 10,
    protocol: "tcp",
    service: "http",
    flag: "S0",
    median_duration: "0 s",
    median_source_bytes: "0 B",
    median_destination_bytes: "0 B",
    mean_connection_count: "511",
    mean_syn_error_rate: "100,0%",
  },
  records: [],
};

function renderView(overrides: Partial<ComponentProps<typeof IncidentsView>> = {}) {
  const props: ComponentProps<typeof IncidentsView> = {
    incidents: [incident],
    counts: { all: 1, notes: 0 },
    tab: "all",
    sort: "newest",
    filters: { type: "all", status: "all" },
    statuses: {},
    notes: {},
    currentRecord: 10,
    openIncidentId: incident.id,
    noteOpen: true,
    noteDraft: "",
    scrollTarget: null,
    onTabChange: vi.fn(),
    onSortChange: vi.fn(),
    onFiltersChange: vi.fn(),
    onToggleIncident: vi.fn(),
    onDraftChange: vi.fn(),
    onSaveNote: vi.fn(),
    onOpenNote: vi.fn(),
    onCloseNote: vi.fn(),
    onStatusChange: vi.fn(),
    onExport: vi.fn(),
    onScrollHandled: vi.fn(),
    ...overrides,
  };
  render(<IncidentsView {...props} />);
  return props;
}

const button = (name: string) => screen.getByRole("button", { name }) as HTMLButtonElement;

afterEach(cleanup);

describe("IncidentsView", () => {
  it("przekazuje wpisany tekst notatki", () => {
    const props = renderView();

    fireEvent.change(screen.getByRole("textbox", { name: "Notatka dla incydentu INC-0001" }), {
      target: { value: "Skan z jednego hosta" },
    });

    expect(props.onDraftChange).toHaveBeenCalledExactlyOnceWith("Skan z jednego hosta");
  });

  it("pozwala zapisać notatkę tylko po zmianie treści", async () => {
    const props = renderView({ noteDraft: "Nowa treść" });
    expect(screen.getByText("Niezapisane zmiany")).toBeTruthy();

    await userEvent.click(button("Zapisz notatkę"));

    expect(props.onSaveNote).toHaveBeenCalledOnce();
    cleanup();
    renderView({ noteDraft: "Nowa treść", notes: { [incident.id]: "Nowa treść" } });
    expect(button("Zapisz notatkę").disabled).toBe(true);
    expect(screen.getByText("Notatka zapisana")).toBeTruthy();
  });

  it("nie zamyka incydentu, zanim minie jego epizod", async () => {
    const props = renderView({ currentRecord: 10 });
    expect(button("Zamknij").disabled).toBe(true);

    await userEvent.click(button("Potwierdź"));

    expect(props.onStatusChange).toHaveBeenCalledExactlyOnceWith(incident.id, "Potwierdzony");
    expect(props.onToggleIncident).not.toHaveBeenCalled();
    cleanup();
    renderView({ currentRecord: 20 });
    expect(button("Zamknij").disabled).toBe(false);
  });

  it("pokazuje podgląd zapisanej notatki po jej zamknięciu", async () => {
    const props = renderView({ noteOpen: false, notes: { [incident.id]: "Fałszywy alarm" } });

    expect(screen.getByText("Fałszywy alarm")).toBeTruthy();
    await userEvent.click(button("Edytuj notatkę"));
    expect(props.onOpenNote).toHaveBeenCalledOnce();
  });
});
