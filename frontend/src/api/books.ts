import { PAGE_SIZE, type Book, type BookPage, type BookStatus, type NewBook } from '../types/book';

const BASE = '/api/v1';

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export const NETWORK_ERROR = 'Could not reach the server.';

async function toApiError(res: Response): Promise<ApiError> {
  if (res.status === 422) return new ApiError(422, 'Invalid input.');
  try {
    const body: unknown = await res.json();
    if (body && typeof body === 'object' && 'detail' in body && typeof body.detail === 'string') {
      return new ApiError(res.status, body.detail);
    }
  } catch {
    // Non-JSON body: fall through.
  }
  // ponytail: a 5xx without a JSON `detail` is the Vite proxy failing to reach the backend
  // (Vite 8 answers 502 text/plain). The backend sends 503 JSON when the DB is down, so only
  // an unhandled backend crash (plain 500) would also be reported as "Could not reach".
  if (res.status >= 500) return new ApiError(0, NETWORK_ERROR);
  return new ApiError(res.status, 'Something went wrong.');
}

async function request(path: string, init?: RequestInit): Promise<Response> {
  let res: Response;
  try {
    res = await fetch(BASE + path, {
      ...init,
      headers: init?.body ? { 'Content-Type': 'application/json' } : undefined,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err;
    throw new ApiError(0, NETWORK_ERROR);
  }
  if (!res.ok) throw await toApiError(res);
  return res;
}

export async function listBooks(
  status: BookStatus | null,
  offset: number,
  signal?: AbortSignal,
): Promise<BookPage> {
  const query = new URLSearchParams({ limit: String(PAGE_SIZE), offset: String(offset) });
  if (status) query.set('status', status);
  return (await request(`/books?${query}`, { signal })).json();
}

export async function createBook(book: NewBook): Promise<Book> {
  return (await request('/books', { method: 'POST', body: JSON.stringify(book) })).json();
}

export async function updateStatus(id: string, status: BookStatus): Promise<Book> {
  return (
    await request(`/books/${id}`, { method: 'PATCH', body: JSON.stringify({ status }) })
  ).json();
}

export async function deleteBook(id: string): Promise<void> {
  await request(`/books/${id}`, { method: 'DELETE' });
}

/** User-facing text for any error thrown by this module. */
export function messageOf(err: unknown): string {
  if (err instanceof ApiError) {
    return err.status === 0 ? `${err.message} Try again.` : err.message;
  }
  return 'Something went wrong.';
}
