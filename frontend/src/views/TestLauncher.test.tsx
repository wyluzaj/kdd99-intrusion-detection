// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ApplicationData, TestSession } from "../types";
import { TestLauncher } from "./TestLauncher";

const application = {
  testModes: [
    { mode: "short_window", name: "Krótka analiza", description: "Opis", record_count: 5000, available: true },
    { mode: "full_test", name: "Pełny test", description: "Opis", record_count: 69959, available: false },
  ],
} as ApplicationData;

const session = {
  stage: "prediction",
  progress_percent: 45,
  processed_records: 2500,
  total_records: 5000,
} as TestSession;

afterEach(cleanup);

describe("TestLauncher", () => {
  it("uruchamia tylko dostępny tryb", async () => {
    const onStart = vi.fn();
    render(<TestLauncher application={application} error={null} session={null} starting={false} onStart={onStart} />);

    await userEvent.click(screen.getByRole("button", { name: "Rozpocznij analizę" }));

    expect(onStart).toHaveBeenCalledExactlyOnceWith("short_window");
    expect((screen.getByRole("button", { name: "Tryb niedostępny" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("blokuje przyciski i pokazuje postęp w trakcie analizy", () => {
    render(<TestLauncher application={application} error={null} session={session} starting onStart={vi.fn()} />);

    expect((screen.getByRole("button", { name: "Rozpocznij analizę" }) as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByRole("heading", { name: "Klasyfikowanie rekordów" })).toBeTruthy();
    expect(screen.getByText("45%")).toBeTruthy();
  });

  it("pokazuje błąd analizy na ekranie wyboru", () => {
    render(<TestLauncher application={application} error="Analiza nie powiodła się." session={null} starting={false} onStart={vi.fn()} />);

    expect(screen.getByRole("alert").textContent).toBe("Analiza nie powiodła się.");
  });
});
