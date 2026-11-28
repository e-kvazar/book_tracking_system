import type { Book, BookStatus } from '../types/book';
import { BookItem } from './BookItem';

interface Props {
  books: Book[];
  total: number;
  filtered: boolean;
  initialLoading: boolean;
  busy: boolean;
  loadError: string | null;
  onRetry: () => void;
  pending: Record<string, boolean>;
  itemErrors: Record<string, string>;
  onStatusChange: (id: string, status: BookStatus) => void;
  onRemove: (id: string) => void;
}

export function BookList({ books, total, filtered, initialLoading, busy, loadError, onRetry, pending, itemErrors, onStatusChange, onRemove }: Props) {
  if (initialLoading) return <p className="muted">Loading…</p>;
  if (loadError) {
    return (
      <div className="error-box" role="alert">
        <p>{loadError}</p>
        <button type="button" onClick={onRetry}>
          Retry
        </button>
      </div>
    );
  }
  if (total === 0) {
    return <p className="muted">{filtered ? 'No books with this status' : 'Your shelf is empty — add your first book'}</p>;
  }
  return (
    <ul className="books">
      {books.map((b) => (
        <BookItem
          key={b.id}
          book={b}
          pending={busy || !!pending[b.id]}
          error={itemErrors[b.id]}
          onStatusChange={onStatusChange}
          onRemove={onRemove}
        />
      ))}
    </ul>
  );
}
