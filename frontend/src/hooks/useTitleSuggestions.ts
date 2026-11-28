import { useEffect, useState } from 'react';
import { searchTitles, type TitleSuggestion } from '../api/openLibrary';

const MIN_CHARS = 3;
const DEBOUNCE_MS = 300;
const TIMEOUT_MS = 5000;

/** Up to 3 Open Library matches for `input`. Any failure or timeout → [] silently. */
export function useTitleSuggestions(input: string): TitleSuggestion[] {
  const query = input.trim();
  // The results remember which query they answer, so a changed input never shows stale ones.
  const [result, setResult] = useState<{ query: string; items: TitleSuggestion[] }>({ query: '', items: [] });

  useEffect(() => {
    if (query.length < MIN_CHARS) return;
    const ctrl = new AbortController();
    let timeout: ReturnType<typeof setTimeout> | undefined;
    const debounce = setTimeout(() => {
      timeout = setTimeout(() => ctrl.abort(), TIMEOUT_MS);
      searchTitles(query, ctrl.signal)
        .then((items) => {
          if (!ctrl.signal.aborted) setResult({ query, items });
        })
        .catch(() => {
          // Offline, blocked, non-2xx, bad JSON, timeout or superseded: no suggestions.
        })
        .finally(() => clearTimeout(timeout));
    }, DEBOUNCE_MS);
    return () => {
      clearTimeout(debounce);
      clearTimeout(timeout);
      ctrl.abort();
    };
  }, [query]);

  return query.length >= MIN_CHARS && result.query === query ? result.items : [];
}
