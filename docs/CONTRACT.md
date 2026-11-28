# Shared Contract — Personal Bookshelf

**Every agent reads this file before starting work.** It is the single source of truth for
the data model, API, environment variables, ports and commands. If you need something that
is not here, or want to change something that is, stop and ask the user.

Only the owner of a section (after user approval) edits it.

## 1. Scope (owner: user)

Required features only for v1:
1. Add a book (title + author, optional initial status)
2. List all books
3. Change a book's reading status
4. Filter the list by status
5. Remove a book
6. Paginate the (filtered) list — 6 books per page
7. Title suggestions while adding a book — after 3+ characters (debounced), show the
   top 3 matches from Open Library; choosing one fills title and author(s).
   Suggestions are a convenience, not validation: manual entry always works, and if
   Open Library is slow or unavailable the form behaves as if the feature didn't exist.
   Frontend-only; the backend API is unchanged.
8. Existence check before saving — if the title/author were typed manually (not chosen
   from a suggestion, or edited after choosing), the frontend checks Open Library on submit.
   Not found → confirmation modal ("Are you sure the book title and author are provided
   correctly?" / "Could not confirm book existence") with Back and Confirm.
   Open Library unreachable → save without the modal. Frontend-only; backend API unchanged.

Out of scope for v1 (README "What I'd do with more time"): editing title/author, ratings,
notes, search, sort selector, tags, auth, detail page, covers.

## 2. Domain rules (owner: user)

### Statuses
`want_to_read` | `reading` | `finished` — default on create: `want_to_read`.

### What happens on status change (backend service layer)

| Transition to  | `started_at`                     | `finished_at`    |
|----------------|----------------------------------|------------------|
| `want_to_read` | cleared (`null`)                 | cleared (`null`) |
| `reading`      | set to now **if currently null** | cleared (`null`) |
| `finished`     | unchanged (may stay `null`)      | set to now       |

- Same status again = no-op (timestamps unchanged).
- Creating with `reading` / `finished` applies the same rules.
- Clients never send `started_at` / `finished_at`.

### Duplicates
Duplicate = title AND author match after trim + lowercase → **409 Conflict**.
- Enforced by a unique index on `(lower(trim(title)), lower(trim(author)))`, not a pre-check.
- Backend catches `IntegrityError` → 409.
- Stored trimmed, original casing kept.

### Default sort
`created_at DESC`, tie-break `id`.

## 3. Data model (owner: backend-engineer)

Table `books`:

| Column        | Type               | Constraints                                |
|---------------|--------------------|--------------------------------------------|
| `id`          | UUID               | PK, server-generated                       |
| `title`       | varchar(300)       | not null, 1–300 chars after trim (CHECK)   |
| `author`      | varchar(200)       | not null, 1–200 chars after trim (CHECK)   |
| `status`      | enum `book_status` | not null, default `want_to_read`           |
| `started_at`  | timestamptz        | nullable                                   |
| `finished_at` | timestamptz        | nullable                                   |
| `created_at`  | timestamptz        | not null, default now()                    |
| `updated_at`  | timestamptz        | not null, default now(), updated on change |

Indexes: unique functional index (§2), index on `status`.

Check constraints (enforced in the DB, not only by the API):
`ck_books_title_length` = `length(trim(title)) BETWEEN 1 AND 300`,
`ck_books_author_length` = `length(trim(author)) BETWEEN 1 AND 200`.

Timestamps: the DB defaults `now()` exist for rows inserted outside the API. On create, the API
sets `created_at`, `updated_at` and any `started_at` / `finished_at` from one service-clock
reading, so they are equal and a status date never precedes `created_at`.

### If user accounts are added later
- `users` table; `books.user_id` FK (not null) + index.
- Duplicate index becomes `(user_id, lower(trim(title)), lower(trim(author)))`.
- All queries scoped by `user_id` via a `current_user` dependency.
- Possible later split: `books` (shared catalog) + `shelf_entries` (per-user status).

## 4. REST API (owner: backend-engineer)

Base path: `/api/v1`. JSON only. Timestamps are ISO 8601 with timezone (UTC).

### Book (response)
```json
{
  "id": "6f1c2d1e-...",
  "title": "Dune",
  "author": "Frank Herbert",
  "status": "reading",
  "started_at": "2026-11-28T11:00:00Z",
  "finished_at": null,
  "created_at": "2026-11-27T09:12:00Z",
  "updated_at": "2026-11-28T11:00:00Z"
}
```

### BookPage (response of `GET /books`)
```json
{
  "items": [Book, ...],
  "total": 14,
  "limit": 6,
  "offset": 6
}
```
- `items`: at most `limit` books for the requested page.
- `total`: number of books matching the filter (after filtering, before pagination).
- `limit` / `offset`: the values actually applied (defaults filled in).

### Endpoints

| Method | Path                    | Body / query                                        | Success                 | Errors                |
|--------|-------------------------|-----------------------------------------------------|-------------------------|-----------------------|
| GET    | `/books`                | query: `status?`, `limit?`, `offset?`               | 200 `BookPage`          | 422                   |
| POST   | `/books`                | `{ "title", "author", "status"? }`                  | 201 `Book`              | 409, 422              |
| PATCH  | `/books/{id}`           | `{ "status" }`                                      | 200 `Book`              | 404, 422              |
| DELETE | `/books/{id}`           | —                                                   | 204                     | 404                   |
| GET    | `/health`               | —                                                   | 200 `{"status":"ok"}`   | —                     |
| GET    | `/health/ready`         | —                                                   | 200 `{"status":"ok"}`   | 503 if DB unreachable |

`PATCH` accepts only `status` in v1; unknown fields are rejected (422).

### Pagination and filtering (`GET /books`)
- **Page size: maximum 6 books.** `limit` is optional, integer 1–6, default `6`.
  `limit` > 6 or < 1 → 422 (not silently clamped).
- `offset` is optional, integer ≥ 0, default `0`. Negative → 422.
- `status` is optional: `want_to_read` | `reading` | `finished`. Invalid value → 422.
  Omitted = all books.
- Order of operations: **filter by status → sort → paginate**.
- Sort: `created_at DESC`, tie-break `id` — stable, so pages never overlap or skip books.
- `total` is the count **after** filtering (e.g. `?status=reading` → number of books being read).
- `offset` ≥ `total` returns `items: []` with the correct `total` (not an error).
- Total pages for the UI: `ceil(total / limit)`; current page: `offset / limit + 1`.
- Example: 14 books, `?offset=12` → `items` has 2 books, `total: 14`, `limit: 6`, `offset: 12`.

### Error format
- 404 / 409 / 503: `{ "detail": "<human readable message>" }`
  - 409 message: `"This book is already on your shelf."`
  - 404 message: `"Book not found."`
- 422: FastAPI's default validation format (`detail` is an array). The frontend shows a
  generic message for 422 and relies on its own client-side validation for good UX.

## 5. Infrastructure (owner: devops-engineer)

| Service    | Build / image                | Port (container→host) | Depends on                                |
|------------|------------------------------|-----------------------|-------------------------------------------|
| `postgres` | `postgres:17-alpine`         | 5432 (not published)  | —                                         |
| `migrate`  | `./backend` (one-shot)       | —                     | `postgres: service_healthy`               |
| `backend`  | `./backend`                  | 8000→8000             | `migrate: service_completed_successfully` |
| `frontend` | `./frontend`                 | 5173→5173             | `backend: service_started`                |

Hostnames: `postgres`, `backend`. Never `localhost` between containers.
Browser → `http://localhost:5173`; Vite proxies `/api` → backend.

### Env vars (`.env`, template `.env.example`)

| Variable                | Example                                                                  | Used by          |
|-------------------------|--------------------------------------------------------------------------|------------------|
| `POSTGRES_USER`         | `bookshelf`                                                              | postgres         |
| `POSTGRES_PASSWORD`     | `change-me`                                                              | postgres         |
| `POSTGRES_DB`           | `bookshelf`                                                              | postgres         |
| `DATABASE_URL`          | `postgresql+asyncpg://bookshelf:change-me@postgres:5432/bookshelf`       | backend, migrate |
| `TEST_DATABASE_URL`     | `postgresql+asyncpg://bookshelf:change-me@postgres:5432/bookshelf_test`  | backend tests    |
| `VITE_API_PROXY_TARGET` | `http://backend:8000`                                                    | frontend         |
| `CHOKIDAR_USEPOLLING`   | empty (`true` on Windows/WSL)                                            | frontend         |

`bookshelf_test` is created by `infra/postgres/init/01-create-test-db.sh`.

### Commands

| Purpose      | Command                                                            |
|--------------|--------------------------------------------------------------------|
| Migrate      | `uv run alembic upgrade head`                                      |
| Backend dev  | `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload`  |
| Backend test | `docker compose run --rm backend uv run pytest`                    |
| Frontend dev | `npm run dev -- --host 0.0.0.0 --port 5173`                        |

### Dev mounts
- `./backend:/app`; venv at `/opt/venv` (`UV_PROJECT_ENVIRONMENT`) so the mount doesn't hide it.
- `./frontend:/app` + anonymous volume `/app/node_modules`.
- Named volume `pgdata` → `/var/lib/postgresql/data`.

## 6. Change log

| Date       | Section | Change           | By   |
|------------|---------|------------------|------|
| 2026-11-28 | all     | Initial contract | user |
| 2026-11-28 | 3, 4    | QA follow-ups Q1–Q3, O1: DB CHECKs on title/author length, one clock on create, POST rejects unknown fields, 503 on DB unavailable | backend-engineer (user-approved) |
| 2026-11-28 | §1, §4 | Pagination on GET /books: limit 1–6 (default 6), offset, BookPage response | user |
| 2026-11-28 | §1 | Title suggestions via Open Library (frontend-only, top 3, 3+ chars) | user |
| 2026-11-28 | §1 | Pre-save existence check via Open Library + confirm modal (frontend-only) | user |