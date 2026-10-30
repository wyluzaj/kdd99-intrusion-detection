import { CheckIcon } from "./Icons";

export function Toast({ toast }: { toast: { id: number; message: string } | null }) {
  return (
    <div aria-live="polite" className="toast-region" role="status">
      {toast && <div className="toast" key={toast.id}><CheckIcon /> {toast.message}</div>}
    </div>
  );
}
