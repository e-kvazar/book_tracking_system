# Personal Bookshelf

A small single-user web app for tracking a reading list: add books, set their reading
status, filter by status, remove them.

**Stack:** FastAPI · async SQLAlchemy 2 · Alembic · PostgreSQL · React + TypeScript (Vite) · Docker Compose

## How to run

**Prerequisites:** Docker with Compose v2 (Docker Desktop, or Docker Engine + compose plugin).
Ports 8000 and 5173 must be free.

```sh
cp .env.example .env
docker compose up          # postgres -> migrate (alembic upgrade head) -> backend -> frontend
```

- App: http://localhost:5173
- API: http://localhost:8000/api/v1 (interactive docs at http://localhost:8000/docs)

Backend and frontend source are bind-mounted, so code changes reload automatically.

**Tests** (run against the separate `bookshelf_test` database):

```sh
docker compose run --rm backend uv run pytest
```

**Reset** (deletes all data, including the database volume):

```sh
docker compose down -v
```

`bookshelf_test` is created by `infra/postgres/init/` only when the database volume is first
initialised, so after changing that script run `docker compose down -v` once.

**Windows / WSL:** if frontend changes don't trigger Vite reloads (usually when the repo sits on
the Windows filesystem), set `CHOKIDAR_USEPOLLING=true` in `.env`. Keeping the repo inside the
WSL filesystem avoids this.

## Decisions

### Statuses and what happens on change
Three statuses: *want to read*, *reading*, *finished* — the minimum that describes a
reading list. Changing status records dates automatically: moving to *reading* sets
`started_at`, moving to *finished* sets `finished_at`, moving back to *want to read*
clears both. The server sets the dates, so the client can't send inconsistent data.

I considered a fourth status, *abandoned*, where choosing it opens a modal asking why
you stopped. It's useful information, but it adds a modal, a new field and new rules,
so I left it for later (see "What I'd do with more time").


### Duplicate books
The same book can't be added twice: title and author are compared ignoring case and
surrounding spaces, and a duplicate returns `409 Conflict` ("This book is already on
your shelf.").

Re-reading is the case where duplicates seem useful — but a second copy of the book is
the wrong model for it. The better design is one book with several *reading sessions*
(start date, finish date, and later notes or a rating per read). That keeps one entry per
book and gives a history of every read. Not built yet; it's the first thing I'd add.

The rule is enforced by a unique index in the database, not by checking in code first.
A "SELECT, then INSERT" check has a race condition: two requests arriving at the same
time can both see "not found" and both insert. The database checks and inserts as one
operation, so this can't happen — and it's a single query instead of two.

### Data model and user accounts
One `books` table. With accounts: `users` table, `user_id` on books, per-user duplicate
rule, all queries scoped to the current user; later maybe catalog + shelf entries. TODO.

### Frontend approach
I chose React with TypeScript and Vite because I know it well, so I could spend the time
on the actual decisions rather than on learning a tool. React makes it natural to split
the UI into small components (form, filter, list, item, modal) and to keep API calls in
their own layer, separate from the UI. TypeScript types mirror the API contract, so a
mismatch between frontend and backend shows up at compile time.

The React ecosystem means I don't have to reinvent common pieces — but for an app this
size I deliberately kept dependencies minimal: no router, no state library, no data-
fetching library. Plain hooks and `fetch` are enough for one page, and every dependency
is something a reviewer has to understand.

### Going beyond the suggested scope (Postgres, Docker, migrations)
**Docker Compose.** One command (`docker compose up`) starts everything. Compose also
encodes the startup order — Postgres must be healthy, then migrations run, then the
backend starts — instead of the reader starting each service by hand in the right order.

**PostgreSQL instead of SQLite.** The brief says SQLite is fine, and for one user it is.
I chose Postgres because I prefer the database as a separate service from the backend,
and because SQLite allows only one writer at a time — if the app grew to multiple users
(see "user accounts" below), Postgres is what I'd move to anyway. Trade-off: running the
app requires Docker.

**Async SQLAlchemy.** Async lets the backend handle other requests while waiting on the
database. For a single user it makes no measurable difference — I used it because it's
how I'd build a FastAPI service meant to grow, and it costs little to set up from the start.

**Open Library.** Typing a title suggests the top 3 matching books and fills in the
author, which makes adding faster. Before saving a manually typed book, the app checks
Open Library and asks for confirmation if the book can't be found, which catches typos.
It warns but never blocks: if Open Library is down or the book simply isn't in its
catalog, you can still add it.

## Scope
Built: add, list, change status, filter by status, remove.

## What I'd do with more time
- Edit title/author
- Rating and notes for finished books
- Search and sort selector
- Frontend tests (Vitest + Testing Library)
- `Abandoned` status with futher detail collection
- Rating + Data Analysis to recomend books that might be interesting

## Time spent
Aproximatelly 2h