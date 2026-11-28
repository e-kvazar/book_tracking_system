import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent, type MouseEvent } from 'react';
import { messageOf } from '../api/books';
import { checkBookExists, type TitleSuggestion } from '../api/openLibrary';
import { useTitleSuggestions } from '../hooks/useTitleSuggestions';
import { AUTHOR_MAX, STATUSES, STATUS_LABELS, TITLE_MAX, type BookStatus, type NewBook } from '../types/book';

interface Props {
  onAdd: (book: NewBook) => Promise<void>;
  notice: string | null;
}

export function AddBookForm({ onAdd, notice }: Props) {
  const [title, setTitle] = useState('');
  const [author, setAuthor] = useState('');
  const [status, setStatus] = useState<BookStatus>('want_to_read');
  const [phase, setPhase] = useState<'idle' | 'checking' | 'saving'>('idle');
  const [error, setError] = useState<string | null>(null);
  // Trimmed title/author as a chosen suggestion filled them; submitting exactly these skips the check.
  const [picked, setPicked] = useState<{ title: string; author: string } | null>(null);
  // The book waiting for Back/Confirm while the "not found" dialog is open.
  const [unconfirmed, setUnconfirmed] = useState<NewBook | null>(null);
  const checkRef = useRef<AbortController | null>(null);
  const titleRef = useRef<HTMLInputElement>(null);
  const dialogRef = useRef<HTMLDialogElement>(null);
  const backRef = useRef<HTMLButtonElement>(null);
  // Suggestions are only fetched while the list may be open (closed after choosing, Escape,
  // blur or submit), so filling the title from a suggestion doesn't trigger a new search.
  const [suggestOpen, setSuggestOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const suggestions = useTitleSuggestions(suggestOpen ? title : '');
  const listVisible = suggestions.length > 0;

  function closeSuggestions() {
    setSuggestOpen(false);
    setActive(-1);
  }

  // Abort a running check on unmount; the null ref also stops its result from acting.
  useEffect(
    () => () => {
      checkRef.current?.abort();
      checkRef.current = null;
    },
    [],
  );

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!unconfirmed || !dialog || dialog.open) return;
    dialog.returnValue = ''; // close() without a value (Escape) keeps the old one otherwise
    dialog.showModal();
    backRef.current?.focus();
  }, [unconfirmed]);

  function choose(s: TitleSuggestion) {
    setTitle(s.title);
    if (s.authors) setAuthor(s.authors);
    // No authors: the author field keeps what was typed, which Open Library hasn't confirmed,
    // so the check still runs.
    setPicked(s.authors ? { title: s.title.trim(), author: s.authors.trim() } : null);
    closeSuggestions();
  }

  function handleTitleKeyDown(e: KeyboardEvent<HTMLInputElement>) {
    if (e.key === 'ArrowDown' && !suggestOpen) {
      setSuggestOpen(true);
      return;
    }
    if (!listVisible) return; // Enter falls through to a normal submit.
    const n = suggestions.length;
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      setActive((i) => (i + 1) % n);
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setActive((i) => (i <= 0 ? n - 1 : i - 1));
    } else if (e.key === 'Enter' && active >= 0 && active < n) {
      e.preventDefault();
      choose(suggestions[active]);
    } else if (e.key === 'Escape') {
      e.preventDefault();
      closeSuggestions();
    }
  }

  async function save(book: NewBook) {
    setPhase('saving');
    try {
      await onAdd(book);
      setTitle('');
      setAuthor('');
      setStatus('want_to_read');
      setPicked(null);
    } catch (err) {
      setError(messageOf(err));
    } finally {
      setPhase('idle');
    }
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (phase !== 'idle' || unconfirmed) return; // Enter while checking/saving
    closeSuggestions();
    const t = title.trim();
    const a = author.trim();
    if (!t || !a) {
      setError('Title and author are required.');
      return;
    }
    setError(null);
    const book = { title: t, author: a, status };
    // Compared trimmed, like the POST: whitespace at the ends isn't an edit, anything else is.
    if (picked && picked.title === t && picked.author === a) return save(book);

    const ctrl = new AbortController();
    checkRef.current = ctrl;
    setPhase('checking');
    const result = await checkBookExists(t, a, ctrl.signal);
    if (checkRef.current !== ctrl) return; // unmounted
    checkRef.current = null;
    if (result === 'not_found') {
      setPhase('idle');
      setUnconfirmed(book);
    } else {
      // "unavailable" saves too: the check is a convenience, not a gate.
      await save(book);
    }
  }

  // Every way out of the dialog (Back, Confirm, Escape, backdrop) ends here, exactly once.
  function handleDialogClose() {
    const book = unconfirmed;
    setUnconfirmed(null);
    if (book && dialogRef.current?.returnValue === 'confirm') void save(book);
    else titleRef.current?.focus();
  }

  function handleDialogClick(e: MouseEvent<HTMLDialogElement>) {
    // A click on the dialog element itself outside its box is the backdrop.
    const dialog = e.currentTarget;
    if (e.target !== dialog) return;
    const r = dialog.getBoundingClientRect();
    const inside = e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom;
    if (!inside) dialog.close();
  }

  return (
    <form className="add-form" onSubmit={handleSubmit} noValidate>
      <h2>Add a book</h2>
      <div className="field-title combo">
        <label>
          Title
          <input
            ref={titleRef}
            value={title}
            onChange={(e) => {
              setTitle(e.target.value);
              setSuggestOpen(true);
              setActive(-1);
            }}
            onKeyDown={handleTitleKeyDown}
            onBlur={closeSuggestions}
            maxLength={TITLE_MAX}
            required
            autoComplete="off"
            role="combobox"
            aria-autocomplete="list"
            aria-expanded={listVisible}
            aria-controls="title-suggestions"
            aria-activedescendant={listVisible && active >= 0 ? `title-suggestion-${active}` : undefined}
          />
        </label>
        {listVisible && (
          <ul className="suggestions" id="title-suggestions" role="listbox" aria-label="Title suggestions">
            {suggestions.map((s, i) => (
              <li
                key={i}
                id={`title-suggestion-${i}`}
                role="option"
                aria-selected={i === active}
                // Keep focus in the input so its blur doesn't close the list before the click.
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => choose(s)}
              >
                {s.authors ? `${s.title} — ${s.authors}` : s.title}
              </li>
            ))}
          </ul>
        )}
      </div>
      <label>
        Author
        <input value={author} onChange={(e) => setAuthor(e.target.value)} maxLength={AUTHOR_MAX} required />
      </label>
      <label>
        Status
        <select value={status} onChange={(e) => setStatus(e.target.value as BookStatus)}>
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {STATUS_LABELS[s]}
            </option>
          ))}
        </select>
      </label>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {/* Always rendered so screen readers pick up changes to the live region. */}
      <p className="notice" role="status">
        {notice}
      </p>
      <button type="submit" className="primary" disabled={phase !== 'idle'}>
        {phase === 'checking' ? 'Checking…' : phase === 'saving' ? 'Adding…' : 'Add book'}
      </button>
      <dialog
        ref={dialogRef}
        className="confirm-dialog"
        aria-labelledby="confirm-heading"
        aria-describedby="confirm-desc"
        onClose={handleDialogClose}
        onClick={handleDialogClick}
      >
        <h2 id="confirm-heading">Are you sure the book title and author are provided correctly?</h2>
        <p id="confirm-desc" className="confirm-desc">
          Could not confirm book existence
        </p>
        <div className="dialog-actions">
          <button type="button" className="outline" ref={backRef} onClick={() => dialogRef.current?.close('back')}>
            Back
          </button>
          <button type="button" className="confirm" onClick={() => dialogRef.current?.close('confirm')}>
            Confirm
          </button>
        </div>
      </dialog>
    </form>
  );
}
