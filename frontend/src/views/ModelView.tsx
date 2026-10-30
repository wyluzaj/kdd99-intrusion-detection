import type { CSSProperties } from "react";
import { ClassBars } from "../components/ClassBars";
import { classMetrics, number } from "../dashboard";
import type { DashboardData, TestModeInfo } from "../types";

function percent(value: number | null) {
  return value === null ? "—" : `${(value * 100).toFixed(1)}%`;
}

function ConfusionMatrix({ confusion }: { confusion: DashboardData["demo"]["evaluation"]["confusion"] }) {
  return (
    <div className="table-scroll">
      <table className="data-table confusion-table">
        <caption>Wiersze: klasa rzeczywista. Kolumny: klasa przewidziana.</caption>
        <thead>
          <tr><th scope="col">Rzeczywista</th>{confusion.column_labels.map((label) => <th key={label} scope="col">{label}</th>)}</tr>
        </thead>
        <tbody>
          {confusion.row_labels.map((rowLabel, rowIndex) => {
            const rowTotal = confusion.values[rowIndex].reduce((total, value) => total + value, 0);
            return (
              <tr key={rowLabel}>
                <th scope="row">{rowLabel}</th>
                {confusion.column_labels.map((columnLabel, columnIndex) => {
                  const value = confusion.values[rowIndex][columnIndex];
                  const share = rowTotal ? value / rowTotal : 0;
                  const hit = rowLabel === columnLabel;
                  return (
                    <td
                      className={hit ? "cell-hit" : value ? "cell-miss" : ""}
                      key={columnLabel}
                      style={{ "--cell-share": `${Math.round(share * 60)}%` } as CSSProperties}
                    >
                      {number.format(value)}
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function ModelView({
  data,
  testModes,
  completed,
}: {
  data: DashboardData;
  testModes: TestModeInfo[];
  completed: boolean;
}) {
  const { demo, model } = data;
  const { evaluation, test } = demo;
  const metrics = classMetrics(evaluation.confusion);
  const sourceRange = test.source_start === null
    ? "cały zbiór testowy"
    : `${number.format(test.source_start)}–${number.format(test.source_end ?? test.source_start)}`;

  return (
    <>
      <div className="model-grid">
        {completed ? (
          <>
            <section className="panel quality-card">
              <h2>Jakość klasyfikacji</h2>
              <div className="quality-number">{(evaluation.accuracy * 100).toFixed(2)}<span>%</span></div>
              <p>accuracy na {number.format(evaluation.processed)} rekordach</p>
              <div className="quality-errors">
                <span><b>{percent(metrics.macroF1)}</b> macro F1</span>
                <span><b>{number.format(evaluation.false_alarms)}</b> fałszywe alarmy</span>
                <span><b>{number.format(evaluation.missed_attacks)}</b> pominięte ataki</span>
              </div>
            </section>
            <section className="panel">
              <h2>Rozkład predykcji</h2>
              <ClassBars rows={model.classes.map((label) => ({ label, value: evaluation.class_counts[label] ?? 0 }))} />
            </section>
            <section className="panel">
              <h2>Macierz pomyłek</h2>
              <ConfusionMatrix confusion={evaluation.confusion} />
            </section>
            <section className="panel">
              <h2>Metryki klas</h2>
              <div className="table-scroll">
                <table className="data-table">
                  <caption>Macro F1 obejmuje klasy obecne w wybranym zakresie.</caption>
                  <thead>
                    <tr><th scope="col">Klasa</th><th scope="col">Precyzja</th><th scope="col">Czułość</th><th scope="col">F1</th><th scope="col">Liczność</th></tr>
                  </thead>
                  <tbody>
                    {metrics.classes.map((item) => (
                      <tr key={item.label}>
                        <th scope="row">{item.label}</th>
                        <td>{percent(item.precision)}</td>
                        <td>{percent(item.recall)}</td>
                        <td>{percent(item.f1)}</td>
                        <td>{number.format(item.support)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        ) : (
          <section className="panel quality-card model-pending">
            <h2>Ocena po zakończeniu</h2>
            <p>Macierz pomyłek, metryki klas i rozkład predykcji pojawią się po przetworzeniu wszystkich rekordów.</p>
          </section>
        )}
        <section className="panel model-card">
          <h2>Random Forest pipeline</h2>
          <dl>
            <div><dt>Wersja modelu</dt><dd>{model.model_version}</dd></div>
            <div><dt>scikit-learn</dt><dd>{model.sklearn_version}</dd></div>
            <div><dt>Wejście API</dt><dd>{model.input_feature_count} cech</dd></div>
            <div><dt>Cechy modelu</dt><dd>{model.model_feature_count} cech</dd></div>
          </dl>
          <div className="hash"><span>SHA-256</span><code>{model.artifact_sha256}</code></div>
        </section>
        <section className="panel model-card">
          <h2>Zakres analizy</h2>
          <dl>
            <div><dt>Tryb</dt><dd>{testModes.find((item) => item.mode === test.mode)?.name ?? test.mode}</dd></div>
            <div><dt>Liczba rekordów</dt><dd>{number.format(demo.total_records)}</dd></div>
            <div><dt>Fragment zbioru testowego</dt><dd>{sourceRange}</dd></div>
          </dl>
          <p className="panel-note">
            Wyniki dotyczą wybranego zakresu. Oficjalna ocena modelu pozostaje w raportach eksperymentalnych.
          </p>
        </section>
      </div>

      <p className="page-note">
        Parametry aktywnego modelu oraz wyniki jakości dla wybranego zakresu danych. To prototyp: wyniki można policzyć,
        ponieważ zbiór KDD Cup 1999 zawiera prawdziwe etykiety. W rzeczywistym działaniu takich etykiet nie ma, więc
        system nie wie, czy dany alarm był trafny.
      </p>
    </>
  );
}
