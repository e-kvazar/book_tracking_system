interface Props {
  offset: number;
  limit: number;
  total: number;
  onChange: (offset: number) => void;
}

export function Pager({ offset, limit, total, onChange }: Props) {
  // Always rendered so nothing below it moves. No books (or not loaded yet) reads "Page 1 of 1".
  const pages = Math.max(1, Math.ceil(total / limit));
  const current = Math.floor(offset / limit) + 1;

  return (
    <nav className="pager" aria-label="Pagination">
      <button
        type="button"
        className="quiet"
        aria-label="Previous page"
        disabled={current <= 1}
        onClick={() => onChange(offset - limit)}
      >
        Previous
      </button>
      <p role="status">
        Page {current} of {pages}
      </p>
      <button
        type="button"
        className="quiet"
        aria-label="Next page"
        disabled={current >= pages}
        onClick={() => onChange(offset + limit)}
      >
        Next
      </button>
    </nav>
  );
}
