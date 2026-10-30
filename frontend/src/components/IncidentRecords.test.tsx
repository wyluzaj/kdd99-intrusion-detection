// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it } from "vitest";
import type { IncidentRecord } from "../types";
import { IncidentRecords } from "./IncidentRecords";

const records: IncidentRecord[] = Array.from({ length: 120 }, (_, index) => ({
  record_number: index + 1,
  confidence: index === 0 ? null : 0.875,
  protocol: "tcp",
  service: "http",
  flag: "S0",
  duration: 0,
  source_bytes: 0,
  destination_bytes: 0,
  connection_count: 511,
  syn_error_rate: 1,
}));

const bodyRows = () => screen.getAllByRole("row").length - 1;

afterEach(cleanup);

describe("IncidentRecords", () => {
  it("ukrywa tabelę do czasu kliknięcia", async () => {
    render(<IncidentRecords records={records} />);
    expect(screen.queryByRole("table")).toBeNull();

    await userEvent.click(screen.getByRole("button", { name: /Pokaż rekordy/ }));
    expect(screen.getByRole("table")).toBeTruthy();

    await userEvent.click(screen.getByRole("button", { name: "Ukryj rekordy" }));
    expect(screen.queryByRole("table")).toBeNull();
  });

  it("dokłada kolejne rekordy porcjami i kończy na ostatnim", async () => {
    render(<IncidentRecords records={records} />);
    await userEvent.click(screen.getByRole("button", { name: /Pokaż rekordy/ }));
    expect(bodyRows()).toBe(50);

    await userEvent.click(screen.getByRole("button", { name: "Pokaż kolejne 50" }));
    expect(bodyRows()).toBe(100);

    await userEvent.click(screen.getByRole("button", { name: "Pokaż kolejne 20" }));
    expect(bodyRows()).toBe(120);
    expect(screen.queryByRole("button", { name: /Pokaż kolejne/ })).toBeNull();
  });

  it("pokazuje pewność jako procent, a jej brak jako myślnik", async () => {
    render(<IncidentRecords records={records} />);
    await userEvent.click(screen.getByRole("button", { name: /Pokaż rekordy/ }));

    expect(screen.getAllByRole("row")[1].textContent).toContain("—");
    expect(screen.getAllByRole("row")[2].textContent).toContain("87.5%");
  });
});
