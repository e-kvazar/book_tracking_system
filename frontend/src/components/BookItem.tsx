import { useState } from 'react';
import { STATUSES, STATUS_LABELS, type Book, type BookStatus } from '../types/book';

interface Props {
  book: Book;
  pending: boolean;
  error: string | undefined;
  onStatusChange: (id: string, status: BookStatus) => void;
  onRemove: (id: string) => void;
}

const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' });

function relevantDate(book: Book): string | null {
  if (book.status === 'reading' && book.started_at) {
    return `Started ${dateFormat.format(new Date(book.started_at))}`;
  }
  if (book.status === 'finished' && book.finished_at) {
    return `Finished ${dateFormat.format(new Date(book.finished_at))}`;
  }
  return null;
}

export function BookItem({ book, pending, error, onStatusChange, onRemove }: Props) {
  const [confirming, setConfirming] = useState(false);
  const date = relevantDate(book);
  const selectId = `status-${book.id}`;

  return (
    <li className="book" data-status={book.status} aria-busy={pending}>
      <div className="book-main">
        <p className="book-title">{book.title}</p>
        <p className="book-author">{book.author}</p>
        {date && <p className="book-date">{date}</p>}
      </div>
      <div className="book-actions">
        <label className="visually-hidden" htmlFor={selectId}>
          Status for {book.title}
        </label>
        <select
          id={selectId}
          value={book.status}
          disabled={pending}
          onChange={(e) => onStatusChange(book.id, e.target.value as BookStatus)}
        >
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {STATUS_LABELS[s]}
            </option>
          ))}
        </select>
        {confirming ? (
          <>
            <button type="button" className="danger" disabled={pending} onClick={() => onRemove(book.id)}>
              Confirm remove
            </button>
            <button type="button" className="quiet" disabled={pending} onClick={() => setConfirming(false)}>
              Cancel
            </button>
          </>
        ) : (
          <button type="button" className="quiet" disabled={pending} onClick={() => setConfirming(true)}>
            Remove
          </button>
        )}
      </div>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </li>
  );
}
