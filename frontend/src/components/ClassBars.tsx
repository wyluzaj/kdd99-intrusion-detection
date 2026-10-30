import { number } from "../dashboard";

export function ClassBars({ rows }: { rows: { label: string; value: number }[] }) {
  const max = Math.max(...rows.map((row) => row.value), 1);
  return (
    <div className="class-bars">
      {rows.map(({ label, value }) => (
        <div key={label}>
          <span>{label}</span>
          <div><i className={`point-${label.toLowerCase()}`} style={{ width: `${(value / max) * 100}%` }} /></div>
          <b>{number.format(value)}</b>
        </div>
      ))}
    </div>
  );
}
