// Mirrors docs/CONTRACT.md §4.
export type BookStatus = 'reading' | 'want_to_read' |'finished';

export interface Book {
  id: string;
  title: string;
  author: string;
  status: BookStatus;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface BookPage {
  items: Book[];
  total: number;
  limit: number;
  offset: number;
}

export interface NewBook {
  title: string;
  author: string;
  status?: BookStatus;
}

export const STATUS_LABELS: Record<BookStatus, string> = {
  reading: 'Reading',
  want_to_read: 'Want to read',
  finished: 'Finished',
};

export const STATUSES = Object.keys(STATUS_LABELS) as BookStatus[];

// Contract §3.
export const TITLE_MAX = 300;
export const AUTHOR_MAX = 200;

// Contract §4: page size is at most 6.
export const PAGE_SIZE = 6;
