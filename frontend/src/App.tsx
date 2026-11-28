import { AddBookForm } from './components/AddBookForm';
import { BookList } from './components/BookList';
import { Pager } from './components/Pager';
import { StatusFilter } from './components/StatusFilter';
import { useBooks } from './hooks/useBooks';
import { PAGE_SIZE } from './types/book';

export function App() {
  const shelf = useBooks();

  return (
    <main className="app">
      <h1>My bookshelf</h1>
      <AddBookForm onAdd={shelf.addBook} notice={shelf.addNotice} />
      <section aria-labelledby="list-heading">
        <h2 id="list-heading">Books</h2>
        <StatusFilter value={shelf.filter} onChange={shelf.setFilter} />
        <Pager offset={shelf.offset} limit={PAGE_SIZE} total={shelf.total} onChange={shelf.goToOffset} />
        <div className="list-area">
          <p className="busy-note" role="status">
            {shelf.slow ? 'Loading…' : ''}
          </p>
          <div aria-live="polite" aria-busy={shelf.busy}>
            <BookList
              books={shelf.books}
              total={shelf.total}
              filtered={shelf.filter !== null}
              initialLoading={shelf.initialLoading}
              busy={shelf.busy}
              loadError={shelf.loadError}
              onRetry={shelf.retry}
              pending={shelf.pending}
              itemErrors={shelf.itemErrors}
              onStatusChange={shelf.changeStatus}
              onRemove={shelf.removeBook}
            />
          </div>
        </div>
      </section>
    </main>
  );
}
