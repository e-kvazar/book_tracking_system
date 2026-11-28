import { STATUSES, STATUS_LABELS, type BookStatus } from '../types/book';

interface Props {
  value: BookStatus | null;
  onChange: (value: BookStatus | null) => void;
}

const OPTIONS: { value: BookStatus | null; label: string }[] = [
  { value: null, label: 'All' },
  ...STATUSES.map((s) => ({ value: s, label: STATUS_LABELS[s] })),
];

export function StatusFilter({ value, onChange }: Props) {
  return (
    <div className="filter" role="group" aria-label="Filter by status">
      {OPTIONS.map((o) => (
        <button
          key={o.label}
          type="button"
          aria-pressed={value === o.value}
          onClick={() => onChange(o.value)}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}
