import { useCallback, useEffect, useState } from 'react';
import { createBook, deleteBook, listBooks, messageOf, updateStatus } from '../api/books';
import { type BookPage, type BookStatus, type NewBook } from '../types/book';

const SLOW_MS = 300;

// The shown list remembers which query it answers; a failure remembers which request failed.
// "Loading" is derived from these, never set by hand, so it can't outlive its request.
interface Shown {
  page: BookPage;
  filter: BookStatus | null;
  offset: number;
}
interface Failure {
  message: string;
  request: string;
}
const requestKey = (filter: BookStatus | null, offset: number, reloadKey: number) =>
  `${filter}|${offset}|${reloadKey}`;

export function useBooks() {
  // Default view on load is Reading (user's choice); "All" stays one click away.
  const [filter, setFilter] = useState<BookStatus | null>('reading');
  const [offset, setOffset] = useState(0);
  const [reloadKey, setReloadKey] = useState(0);
  const [shown, setShown] = useState<Shown | null>(null);
  const [failure, setFailure] = useState<Failure | null>(null);
  const [slow, setSlow] = useState(false);
  const [pending, setPending] = useState<Record<string, boolean>>({});
  const [itemErrors, setItemErrors] = useState<Record<string, string>>({});
  const [addNotice, setAddNotice] = useState<string | null>(null);

  // One request per (filter, offset, reloadKey). The cleanup aborts it the moment a newer one
  // starts (or on unmount), and an aborted request never touches state: only the latest wins.
  useEffect(() => {
    const controller = new AbortController();
    listBooks(filter, offset, controller.signal)
      .then((result) => {
        if (controller.signal.aborted) return;
        if (result.items.length === 0 && result.total > 0) {
          // Past the end (e.g. books were removed elsewhere): go to the last page that exists.
          setOffset((Math.ceil(result.total / result.limit) - 1) * result.limit);
          return;
        }
        setShown({ page: result, filter, offset });
        setFailure(null);
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setFailure({ message: messageOf(err), request: requestKey(filter, offset, reloadKey) });
      });
    return () => controller.abort();
  }, [filter, offset, reloadKey]);

  const loadError = failure?.request === requestKey(filter, offset, reloadKey) ? failure.message : null;
  // The shown list is for another filter/page, or a Retry is running: dim it until replaced.
  // A refetch after a mutation keeps filter/offset, so it doesn't dim.
  const busy =
    loadError === null && shown !== null && (shown.filter !== filter || shown.offset !== offset || failure !== null);

  // The text indicator appears only if the wait passes SLOW_MS. One timer per busy spell: a
  // newer request superseding an older one doesn't restart it (the user is still waiting).
  useEffect(() => {
    if (!busy) return;
    const timer = setTimeout(() => setSlow(true), SLOW_MS);
    return () => {
      clearTimeout(timer);
      setSlow(false);
    };
  }, [busy]);

  const changeFilter = useCallback((next: BookStatus | null) => {
    setAddNotice(null);
    setFilter(next);
    setOffset(0);
  }, []);

  const reload = useCallback(() => setReloadKey((k) => k + 1), []);

  const addBook = useCallback(
    async (input: NewBook) => {
      // Errors propagate to the form, which shows them next to the inputs.
      setAddNotice(null);
      const book = await createBook(input);
      if (filter !== null && book.status !== filter) {
        setAddNotice('Added. Hidden by the current filter.');
        return; // The filtered list and its total are unchanged.
      }
      // Newest first: the new book is at the top of page 1, so show page 1.
      setOffset(0);
      reload();
    },
    [filter, reload],
  );

  const runItem = useCallback(async (id: string, action: () => Promise<void>) => {
    setPending((p) => ({ ...p, [id]: true }));
    setItemErrors(({ [id]: _, ...rest }) => rest);
    try {
      await action();
    } catch (err) {
      setItemErrors((e) => ({ ...e, [id]: messageOf(err) }));
    } finally {
      setPending(({ [id]: _, ...rest }) => rest);
    }
  }, []);

  // Apply the server's answer at once, then refetch so the page refills and `total` is exact.
  // The only book on a later page stays (dimmed) instead: the refetch comes back empty, the
  // effect steps back a page, and that page replaces it, so the list never flashes empty.
  const dropAndRefresh = useCallback(
    (id: string) => {
      setShown((s) => {
        if (!s || (s.offset > 0 && s.page.items.length === 1)) return s;
        const items = s.page.items.filter((b) => b.id !== id);
        return { ...s, page: { ...s.page, items, total: s.page.total - (s.page.items.length - items.length) } };
      });
      reload();
    },
    [reload],
  );

  const changeStatus = useCallback(
    (id: string, status: BookStatus) =>
      runItem(id, async () => {
        const updated = await updateStatus(id, status);
        if (filter !== null && updated.status !== filter) {
          dropAndRefresh(id); // no longer matches the active filter
        } else {
          // Order is by created_at, so the page's contents don't change.
          setShown((s) => s && { ...s, page: { ...s.page, items: s.page.items.map((b) => (b.id === id ? updated : b)) } });
        }
      }),
    [runItem, filter, dropAndRefresh],
  );

  const removeBook = useCallback(
    (id: string) =>
      runItem(id, async () => {
        await deleteBook(id);
        dropAndRefresh(id);
      }),
    [runItem, dropAndRefresh],
  );

  return {
    books: shown?.page.items ?? [],
    total: shown?.page.total ?? 0,
    // The pager describes the list on screen, so it changes together with the list.
    offset: shown?.offset ?? 0,
    goToOffset: setOffset,
    filter,
    setFilter: changeFilter,
    addNotice,
    initialLoading: shown === null && loadError === null,
    busy,
    slow: busy && slow,
    loadError,
    retry: reload,
    pending,
    itemErrors,
    addBook,
    changeStatus,
    removeBook,
  };
}
