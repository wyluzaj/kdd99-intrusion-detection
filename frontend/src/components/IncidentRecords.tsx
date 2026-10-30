import { useState } from "react";
import { number } from "../dashboard";
import type { IncidentRecord } from "../types";

const RECORD_PAGE_SIZE = 50;

function percent(value: number | null) {
  return value === null ? "—" : `${(value * 100).toFixed(1)}%`;
}

export function IncidentRecords({ records }: { records: IncidentRecord[] }) {
  const [open, setOpen] = useState(false);
  const [limit, setLimit] = useState(RECORD_PAGE_SIZE);

  return (
    <section className="incident-records">
      <button aria-expanded={open} className="button-secondary" onClick={() => setOpen(!open)} type="button">
        {open ? "Ukryj rekordy" : `Pokaż rekordy (${number.format(records.length)})`}
      </button>
      {open && (
        <>
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Rekord</th>
                  <th scope="col">Pewność</th>
                  <th scope="col">Protokół</th>
                  <th scope="col">Usługa</th>
                  <th scope="col">Flaga</th>
                  <th scope="col">Czas</th>
                  <th scope="col">Bajty ze źródła</th>
                  <th scope="col">Bajty do celu</th>
                  <th scope="col">Połączenia</th>
                  <th scope="col">Błędy SYN</th>
                </tr>
              </thead>
              <tbody>
                {records.slice(0, limit).map((record) => (
                  <tr key={record.record_number}>
                    <th scope="row">{number.format(record.record_number)}</th>
                    <td>{percent(record.confidence)}</td>
                    <td>{record.protocol}</td>
                    <td>{record.service}</td>
                    <td>{record.flag}</td>
                    <td>{number.format(record.duration)} s</td>
                    <td>{number.format(record.source_bytes)} B</td>
                    <td>{number.format(record.destination_bytes)} B</td>
                    <td>{number.format(record.connection_count)}</td>
                    <td>{percent(record.syn_error_rate)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {records.length > limit && (
            <button className="button-secondary" onClick={() => setLimit(limit + RECORD_PAGE_SIZE)} type="button">
              Pokaż kolejne {number.format(Math.min(RECORD_PAGE_SIZE, records.length - limit))}
            </button>
          )}
        </>
      )}
    </section>
  );
}
