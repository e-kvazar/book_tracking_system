// Open Library: title suggestions (contract §1.7) and the pre-save existence check (§1.8). Separate from the backend client:
// it goes straight to openlibrary.org (which sends `Access-Control-Allow-Origin: *`).
// A plain GET with no custom headers or credentials, so the browser sends no preflight.
import { AUTHOR_MAX, TITLE_MAX } from '../types/book';

export interface TitleSuggestion {
  title: string;
  authors: string;
}

// Successful results only: errors and aborts are not cached, so a later try can work.
// ponytail: unbounded for the page's lifetime; a few KB per query typed. Cap it if it matters.
const cache = new Map<string, TitleSuggestion[]>();

export async function searchTitles(query: string, signal: AbortSignal): Promise<TitleSuggestion[]> {
  const q = query.trim();
  const key = q.toLowerCase();
  const hit = cache.get(key);
  if (hit) return hit;

  const url = `https://openlibrary.org/search.json?q=${encodeURIComponent(q)}&fields=key,title,author_name&limit=3`;
  const res = await fetch(url, { signal });
  if (!res.ok) throw new Error(`Open Library ${res.status}`);
  const suggestions = toSuggestions(await res.json());
  cache.set(key, suggestions);
  return suggestions;
}

function toSuggestions(body: unknown): TitleSuggestion[] {
  if (!body || typeof body !== 'object' || !('docs' in body) || !Array.isArray(body.docs)) return [];
  const out: TitleSuggestion[] = [];
  for (const doc of body.docs as unknown[]) {
    if (!doc || typeof doc !== 'object') continue;
    const title = 'title' in doc && typeof doc.title === 'string' ? doc.title.trim() : '';
    const names: unknown[] = 'author_name' in doc && Array.isArray(doc.author_name) ? doc.author_name : [];
    // No author_name → authors "" (choosing it fills only the title).
    const authors = names.filter((n): n is string => typeof n === 'string').join(', ').trim();
    // Too long to save (contract §3) → skip rather than truncate into a wrong title/author.
    if (!title || title.length > TITLE_MAX || authors.length > AUTHOR_MAX) continue;
    out.push({ title, authors });
  }
  return out.slice(0, 3);
}

export type BookCheck = 'found' | 'not_found' | 'unavailable';

const CHECK_TIMEOUT_MS = 3000;

/** Pre-save existence check (contract §1.8). Never throws: any failure or the 3 s timeout → "unavailable". */
export async function checkBookExists(title: string, author: string, signal: AbortSignal): Promise<BookCheck> {
  const url =
    `https://openlibrary.org/search.json?title=${encodeURIComponent(title)}` +
    `&author=${encodeURIComponent(author)}&fields=key&limit=1`;
  // One controller for both the caller's abort and the timeout (also covers reading the body).
  const ctrl = new AbortController();
  const stop = () => ctrl.abort();
  const timer = setTimeout(stop, CHECK_TIMEOUT_MS);
  signal.addEventListener('abort', stop);
  try {
    const res = await fetch(url, { signal: ctrl.signal });
    if (!res.ok) return 'unavailable';
    const body: unknown = await res.json();
    if (!body || typeof body !== 'object' || !('docs' in body) || !Array.isArray(body.docs)) return 'unavailable';
    return body.docs.length > 0 ? 'found' : 'not_found';
  } catch {
    return 'unavailable';
  } finally {
    clearTimeout(timer);
    signal.removeEventListener('abort', stop);
  }
}
