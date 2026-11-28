# QA Report — Personal Bookshelf

## 1. Summary

**Verdict: Approved at the API, DB and infra level. The UI is not verified.**
Round 4 (2026-11-28, ~22:18–22:25 UTC) started from a clean state (`docker compose down -v`) and re-ran
every automated and manual check in sections A–D against the current contract (§1 features 1–8, §4 pagination).
No product defects were found. All quality gates (section 5 of the QA brief) pass.

**Open defects**

| ID | Severity | Owner | What |
|----|----------|-------|------|
| E1 | minor (environment, not product) | **user** (`.env`) | `.env` line 10 `TEST_DATABASE_URL` names `bookshelfß_test`. The backend suite run exactly as in contract §5 gives `47 errors`. With the URL fixed via `-e` it gives `47 passed`. |

No defects are open for backend-engineer, frontend-engineer or devops-engineer.

Features 7 and 8 (Open Library) and the frontend loading/pager fixes are frontend-only. QA has no browser,
so they are **Not tested (manual)**. They were checked only by reading the code and with read-only GETs to openlibrary.org (section 5).

| Status      | Count |
|-------------|-------|
| Passed      | 37 (tests 1–27 and P1–P10) |
| Failed      | 0 (E1 is an environment defect, see section 4) |
| Blocked     | 0 |
| Not tested (manual) | 33 UI items (U1–U10, UP1–UP7, UF1–UF5, OL1–OL6, EC1–EC5; section 5) |

Earlier observations:

| Item | Round 4 status |
|------|----------------|
| Q1 503 on DB down | **Resolved**, re-verified (test 23) |
| Q2 POST rejects unknown fields | **Resolved**, re-verified (test 24) |
| Q3 DB CHECKs after trim | **Resolved**, re-verified (tests 14, 25) |
| Q4 add under a non-matching filter | Resolved in code. Still **Not tested (manual)** (U10). It now shows on every default add, because the list opens on Reading and the form defaults to Want to read (contract question CQ2) |
| O1 one clock on create | **Resolved**, re-verified (test 26) |
| O2 frontend exit 143 | Not a defect (unchanged, not re-run) |
| O3 test DB built with `create_all` | Info, still the case (`backend/tests/conftest.py:20`) |
| O4 `compose run backend` re-runs `migrate` | Info, still the case (seen in every `run`: `migrate-1 Started`), harmless |
| E1 `.env` typo | **Reproduced. Still open**, owner user |

## 2. Environment

- Date: 2026-11-28, round 4 ~22:18–22:25 UTC (rounds 1–3 earlier the same day).
- `docker compose version`: `Docker Compose version v2.39.4-desktop.1` (macOS, Docker Desktop).
- Git: `main` @ `1b098dd` (Initial commit). The app files are uncommitted, so results apply to the working tree.
- `.env` (the user's file, not edited): `POSTGRES_USER=postgres`, `POSTGRES_DB=bookshelf`, and line 10 has the
  `bookshelfß_test` typo. `.env` is git-ignored (`.gitignore:153:.env`).
- Black-box suite: `qa/` (pytest + httpx), run in the compose network against `http://backend:8000`.

## 3. Results

All rows were run in round 4.

| ID | Description | Status | Evidence |
|----|-------------|--------|----------|
| 1  | POST → 201, exact §4 fields, defaults, UUID, ISO TZ timestamps | Passed | `test_create_book_shape` |
| 2  | GET lists it (`items`), newest first | Passed | `test_list_contains_and_newest_first` |
| 3  | `?status=reading` filters; `?status=bogus` → 422 | Passed | `test_filter_by_status`, `test_filter_bogus_status_422` |
| 4  | PATCH status → 200 with updated book | Passed | `test_patch_status` |
| 5  | DELETE → 204, gone, second DELETE → 404 `Book not found.` | Passed | `test_delete` |
| 6  | PATCH unknown id → 404; PATCH with `title` → 422 | Passed | `test_patch_unknown_404`, `test_patch_extra_field_422`, `test_patch_invalid_status_and_bad_id_422` |
| 7  | Validation 422s; title 300 / author 200 → 201 | Passed | `test_validation_errors_422`, `test_max_lengths_accepted`, `test_length_checked_after_trim` |
| 8  | Trim on save | Passed | `test_whitespace_trimmed` |
| 9  | `/health`, `/health/ready` → 200 `{"status":"ok"}` | Passed | `test_health` |
| 10 | Every §2 transition row + same-status no-op | Passed | `test_status_rules.py` (12 tests incl. `test_updated_at_changes`) |
| 11 | Create with `finished` / `reading` sets the date | Passed | `test_create_finished`, `test_create_reading` |
| 12 | Duplicates → 409 + message; case/space → 409; other author → 201 | Passed | `test_duplicates.py`. Through the proxy: `"  qa EX 01 "` / `" qa"` vs `QA ex 01` / `QA` → `{"detail":"This book is already on your shelf."} 409` |
| 13 | Duplicate allowed after delete | Passed | `test_duplicate_allowed_after_delete` |
| 14 | Schema matches §3 | Passed | `\d books`: `id uuid not null gen_random_uuid()`, `title varchar(300) not null`, `author varchar(200) not null`, `status book_status not null 'want_to_read'`, `started_at`/`finished_at timestamptz` nullable, `created_at`/`updated_at timestamptz not null now()`. Enum `book_status` = want_to_read, reading, finished. `ix_books_status btree (status)`. `uq_books_title_author UNIQUE (lower(TRIM(BOTH FROM title)), lower(TRIM(BOTH FROM author)))`. `ck_books_title_length` 1–300 and `ck_books_author_length` 1–200 after TRIM. `alembic_version` = `0002` |
| 15 | Migrations: current = head, upgrade no-op, base → head cycle | Passed | App DB: `0002 (head)`. A second `upgrade head` logged no `Running upgrade`. Scratch DB `bookshelf_qa`: `-> 0001`, `0001 -> 0002`, `0002 (head)`, `downgrade 0002 -> 0001`, `0001 -> `, `upgrade -> 0001`, `0001 -> 0002`, `0002 (head)`. Constraints after the cycle: `books_pkey`, `ck_books_author_length`, `ck_books_title_length`. Scratch DB dropped |
| 16 | Persistence: restart backend / restart postgres / `down` + `up` | Passed | md5 over all 3 pages of 14 books: `50c8c6fa992a82959f9d36d92a59c318` before, after `restart backend`, after `restart postgres` and after `down` (no `-v`) + `up -d --wait` |
| 17 | Postgres stopped → health 200, ready 503; start → ready 200, no backend restart | Passed | `{"status":"ok"} 200`, `/health/ready` `{"detail":"Database unavailable."} 503`. After `start postgres`: `t=1s ready=200`. Backend `2026-11-28T22:20:19.483801344Z restarts=0` before and after |
| 18 | Connections ≤ 15 (pool 5 + overflow 10) | Passed | After 200 sequential requests: `5\|idle,idle,idle,idle,idle`. After a further 100 requests, 30 at a time: `5\|idle,…` |
| 19 | Clean start from `down -v` | Passed | After `down -v`: `ps -a` empty, `pgdata` volume gone. `up -d --build --wait` in 14 s: postgres `Up (healthy)`, migrate `Exited (0)`, backend `Up (healthy)`, frontend `Up`. Order: migrate `started 22:18:18.22` → `finished 22:18:19.38` (ran 0001, 0002) → backend `started 22:18:19.83`. `bookshelf_test` exists (init script ran) |
| 20 | Proxy `:5173/api/v1/books` == `:8000` | Passed | No params, `limit=6&offset=0&status=reading`, `offset=6`, `offset=12`, `offset=18`: all `IDENTICAL` (6/14, 0/0, 6/14, 2/14, 0/14). Proxy `limit=7` → 422. Proxy 409 (test 12). Proxy with postgres stopped → `503` JSON |
| 21 | `:5173/` serves index.html | Passed | `200`, `<title>Bookshelf</title>` |
| 22 | No credentials in tracked files | Passed | `git grep --untracked` (without qa/ and this report): only `.env.example:4,8,10` and the placeholder examples in `docs/CONTRACT.md` §5. `.env` is ignored |
| 23 | Q1: DB endpoints → 503 `{"detail":"Database unavailable."}` | Passed | `qa/test_db_down.py` with `QA_DB_DOWN=1`, `--no-deps`, postgres stopped → `2 passed` |
| 24 | Q2: POST unknown fields → 422 | Passed | `test_post_extra_field_422` |
| 25 | Q3: direct SQL insert of blank title/author rejected | Passed | `ERROR: new row for relation "books" violates check constraint "ck_books_title_length"`, and the same for `"ck_books_author_length"` |
| 26 | O1: on create, status date == `created_at` == `updated_at` | Passed | `test_create_timestamps_one_clock` |
| 27 | Migrate container sees the current migrations (mount) | Passed | `docker compose run --rm --no-deps migrate uv run alembic current` → `0002 (head)` |

Pagination (contract §1.6, §4). File `qa/test_pagination.py`. It does not assume an empty DB.

| ID | Description | Status | Evidence |
|----|-------------|--------|----------|
| P1 | `limit` 0, 7, -1, `abc`, 2.5 and `offset` -1, `abc`, 1.5 → 422, FastAPI format, not clamped | Passed | `test_bounds_422` (8 cases). curl: `limit=0 422`, `limit=7 422`, `offset=-1 422` |
| P2 | `limit=1` and `limit=6` accepted, echoed, that many items | Passed | `test_limit_edges_ok[1]`, `[6]` |
| P3 | Defaults: no params → `limit 6`, `offset 0`; keys exactly `items,total,limit,offset` | Passed | `test_defaults_echoed`. On the empty DB: `{"items":[],"total":0,"limit":1,"offset":0}` for `?limit=1` |
| P4 | Contract example: 14 books, `offset=12` → 2 items, `total 14` | Passed | Literal, on the empty DB after `down -v`, 14 books "QA ex 01..14": `? ['14'..'09'] total 14 limit 6 offset 0`, `?offset=6 ['08'..'03']`, `?offset=12 ['02','01'] {'total': 14, 'limit': 6, 'offset': 12}` |
| P5 | Create 14, walk all pages: no overlap, no skip, newest first | Passed | `test_pages_cover_all_without_overlap_in_order` (now 14 books): `len(ids) == len(set(ids)) == total`, `created_at` non-increasing, own 14 books are `ids[:14]` in reverse creation order. The literal walk in P4 also shows 14 → 01 with no gap |
| P6 | `offset ≥ total` → 200, `items []`, correct `total` | Passed | `test_offset_equal_and_beyond_total`. curl: `?offset=14 [] total 14`, `?offset=99 [] total 14` |
| P7 | `total` counted after filtering; filter → sort → paginate | Passed | `test_total_after_filter_and_filter_then_paginate`. curl: `?status=want_to_read&offset=12 → 2 items, total 14`; `?status=reading → [] total 0` |
| P8 | Status change moves a book between filtered totals | Passed | `test_status_change_moves_book_between_filtered_totals` |
| P9 | DELETE lowers `total` by 1 | Passed | `test_delete_updates_total` |
| P10 | Proxy serves the UI's query shape identically | Passed | Test 20 |

Suites:
- QA suite: `49 passed, 2 skipped in 5.12s`. The 2 skipped tests are `test_db_down.py`; they were run separately in test 23 → `2 passed`.
- Backend suite, run exactly as contract §5 says: `47 errors in 4.61s`,
  `asyncpg.exceptions.InvalidCatalogNameError: database "bookshelfß_test" does not exist` → E1.
- Backend suite with `-e TEST_DATABASE_URL=<.env value with bookshelf_test>`: `47 passed in 0.25s`.

## 4. Defects

| ID | Severity | Test | Expected (contract ref) | Actual (output) | Owner | Status |
|----|----------|------|-------------------------|-----------------|-------|--------|
| E1 | minor (environment) | Backend suite (§5 "Backend test") | `TEST_DATABASE_URL` → `…/bookshelf_test` (§5 env table; DB created by `infra/postgres/init/01-create-test-db.sh`) | Repro: `docker compose run --rm backend uv run pytest` → `47 errors`, `database "bookshelfß_test" does not exist`. `.env` line 10: `…@postgres:5432/bookshelfß_test`. The product is fine: with the corrected URL → `47 passed`. `.env.example` is correct | user (`.env`) | **Open** — fix: change `bookshelfß_test` to `bookshelf_test` on `.env` line 10 |

No product defects in round 4.

## 5. UI checklist (manual: for the user)

None of these was run in a browser; QA cannot drive one. Each note says what was checked instead (code reading
in `frontend/src`, proxy requests, or read-only GETs to openlibrary.org).
Note: the list now opens on **Reading** (`useBooks.ts`: `useState('reading')`). So "empty shelf" on load reads
"No books with this status". Click **All** to see "Your shelf is empty — add your first book".

### Core (U) and pagination (UP)

| # | Item | Status | Checked without a browser |
|---|------|--------|---------------------------|
| U1 | Empty shelf → empty-state message (on All: "Your shelf is empty — add your first book"; on the default Reading tab: "No books with this status") | Not tested (manual) | Code: `BookList.tsx` `if (total === 0)` |
| U2 | Add a book → at the top, form clears | Not tested (manual) | POST through the proxy works. Code: `save()` clears the fields |
| U3 | Duplicate → "This book is already on your shelf." at the form | Not tested (manual) | Proxy returns 409 with that `detail` |
| U4 | Empty / whitespace title blocked client-side | Not tested (manual) | Code: trim, then "Title and author are required." |
| U5 | Status change → date appears / clears per rules | Not tested (manual) | API rules pass (test 10) |
| U6 | Each filter tab correct; empty filter → "No books with this status" | Not tested (manual) | Proxy `?status=` identical (test 20) |
| U7 | Delete needs a second click, then the book disappears | Not tested (manual) | Code: Remove → "Confirm remove" / "Cancel" |
| U8 | Stop backend → error + Retry; start → Retry works. Stop postgres → "Database unavailable." | Not tested (manual) | Proxy with postgres stopped → 503 JSON (test 20) |
| U9 | Usable at ~360px | Not tested (manual) | Not checked |
| U10 | Add a book hidden by the active filter → "Added. Hidden by the current filter." | Not tested (manual) | Code: `useBooks.ts` `addBook` |
| UP1 | > 6 books: Previous / "Page X of Y" / Next, 6 per page, newest first; ends disabled | Not tested (manual) | Code: `Pager.tsx`. API P1–P7 |
| UP2 | **Changed:** pager is always rendered (0 books, initial load, errors). 0 books → "Page 1 of 1", both buttons disabled | Not tested (manual) | Code: `Pager.tsx` `Math.max(1, …)`, no `return null`. `App.tsx` renders it between the filter and the list |
| UP3 | Filter change on page 2+ → page 1 of the filtered list | Not tested (manual) | Code: `changeFilter` → `setOffset(0)`. API P7 |
| UP4 | Remove the only book on the last page → previous page shown, no empty-state flash | Not tested (manual) | Code: `dropAndRefresh` keeps the row, the effect steps back when `items` is empty and `total > 0`. API P6 |
| UP5 | Add (matching filter) on page 2+ → page 1, new book at the top | Not tested (manual) | Code: `addBook` → `setOffset(0)` + reload |
| UP6 | Empty-state only when `total === 0` | Not tested (manual) | Code: `BookList.tsx` |
| UP7 | Status change moving a book out of the filter → row goes, page refills | Not tested (manual) | Code: `dropAndRefresh`. API P8 |

### Frontend fixes (UF)

| # | Item | Status | Checked without a browser |
|---|------|--------|---------------------------|
| UF1 | Click filter tabs quickly (incl. the already-active one, and with a slow network via DevTools throttling) → "Loading…" never sticks; the last tab clicked wins | Not tested (manual) | Code: there is no `loading` flag set by hand. `busy` and `initialLoading` are derived from `shown` (list + the filter/offset it answers) and `failure`. Each effect run aborts the previous request, and aborted requests return before `setState`. Re-clicking the active tab on page 1 changes neither `filter` nor `offset`, so nothing becomes busy |
| UF2 | During a filter or page change the old list stays, dimmed (opacity 0.5), rows disabled, `aria-busy="true"`. If the wait passes 300 ms, a "Loading…" note shows over the list | Not tested (manual) | Code: `App.tsx` `.list-area > [aria-busy]`, `app.css:266` `opacity: 0.5`. `useBooks.ts` `SLOW_MS = 300`. `BookList` passes `busy` to the rows as `pending` |
| UF3 | Pager is always rendered, between the filter tabs and the list | Not tested (manual) | Code: `App.tsx` order `StatusFilter` → `Pager` → `.list-area` |
| UF4 | Pager buttons don't move between pages or filters (e.g. "Page 1 of 1" vs "Page 2 of 3") | Not tested (manual) | Code: `.pager { justify-content: space-between }`, `.pager p { min-width: 14ch; font-variant-numeric: tabular-nums }` |
| UF5 | After an error, Retry: the last good list comes back dimmed (or "Loading…" if nothing has loaded yet), then the new list | Not tested (manual) | Code: `busy` includes `failure !== null` after a new `reloadKey` |

### Feature 7: title suggestions (OL)

| # | Item | Status | Checked without a browser |
|---|------|--------|---------------------------|
| OL1 | Typing < 3 chars (after trim) → no request, no list. 3+ chars → after ~300 ms, up to 3 options "Title — Authors" | Not tested (manual) | Code: `useTitleSuggestions.ts` `MIN_CHARS 3`, `DEBOUNCE_MS 300`, `limit=3`. Real GET `search.json?q=good%20omens&fields=key,title,author_name&limit=3` → `HTTP 200`, `access-control-allow-origin: *`, `[('Good Omens','Terry Pratchett, Neil Gaiman'), ('Quite Nice and Fairly Accurate Good Omens Script Book','Neil Gaiman'), ('Good Omens','Dirk Maggs')]` |
| OL2 | Choosing an option (click, or ArrowDown/Up + Enter) fills title and author(s); the list closes; no new search | Not tested (manual) | Code: `choose()`, `closeSuggestions()` |
| OL3 | Escape closes the list; Enter with nothing highlighted submits normally; manual entry always works | Not tested (manual) | Code: `handleTitleKeyDown` |
| OL4 | Fast typing never shows suggestions for an older query | Not tested (manual) | Code: results keyed by query; previous request aborted |
| OL5 | **openlibrary.org blocked** (DevTools → request blocking, or offline) → no list, no error text, add works as before | Not tested (manual) | Code: `.catch(() => {})` → `[]` |
| OL6 | **openlibrary.org slow** (throttle) → no list after 5 s timeout, form unaffected | Not tested (manual) | Code: `TIMEOUT_MS 5000` → abort |

### Feature 8: existence check (EC)

| # | Item | Status | Checked without a browser |
|---|------|--------|---------------------------|
| EC1 | Typed manually and found ("Dune" / "Frank Herbert") → button "Checking…", then saved, no dialog | Not tested (manual) | Real GET `search.json?title=Dune&author=Frank%20Herbert&fields=key&limit=1` → `HTTP 200`, docs not empty (`numFound 50`) → `found` |
| EC2 | Typed and not found ("Klara and the Sun" / "Kzuo Ishiguro") → modal "Are you sure the book title and author are provided correctly?" / "Could not confirm book existence", focus on Back | Not tested (manual) | Real GET → `HTTP 200`, `numFound 0`, `docs []` → `not_found`. Code: `<dialog>` `showModal()`, those exact strings |
| EC3 | Back / Escape / backdrop click → closes, values kept, title focused. Confirm → saves (a duplicate still shows the 409 message) | Not tested (manual) | Code: `handleDialogClose` reads `returnValue` |
| EC4 | Chosen suggestion, not edited → no check request (Network tab). Edited after choosing (not just spaces at the ends) → check runs | Not tested (manual) | Code: `picked` compared with the trimmed values |
| EC5 | **openlibrary.org blocked** / non-2xx / > 3 s → saved without the modal | Not tested (manual) | Code: `checkBookExists` returns `unavailable` on any error or after `CHECK_TIMEOUT_MS 3000`, and `unavailable` → `save()` |

## 6. Contract questions (for the user, not defects)

- **CQ1 — §1 contradicts itself.** "Out of scope for v1" still lists "external book APIs", but features 7 and 8 use
  Open Library. Suggest removing that item from the out-of-scope list (owner: user).
- **CQ2 — Default filter.** The UI opens on **Reading**. The doc says this is the user's choice, but the contract doesn't
  say so, and feature 2 is "List all books". Knock-on effects: an empty shelf on load says "No books with this status", and a
  default add (Want to read) always shows "Added. Hidden by the current filter.". Suggest adding one line to §1 or §4,
  or going back to All.
- **CQ3 — Privacy (info).** Feature 8 sends the typed title **and author** to openlibrary.org on submit (feature 7
  sends the typed title). The README could mention it.
- **CQ4 — "Slow" in §1.7 vs §1.8.** §1.7 says that when Open Library is slow, the form behaves as if the feature didn't exist. The existence check can
  delay a save by up to 3 s ("Checking…") before it saves anyway. That matches §1.8 ("unreachable → save"), but it is
  a visible delay. Is 3 s acceptable?

## 7. Commands run (round 4)

```bash
docker compose ps -a; docker volume ls                       # before: 4 containers, book_tracking_system_pgdata
docker compose down -v                                       # ... Volume book_tracking_system_pgdata Removed
docker compose ps -a; docker volume ls | grep -c book_tracking   # empty; 0
docker compose up -d --build --wait                          # 14 s, all healthy / migrate Exited
docker inspect -f '... {{.State.StartedAt}} {{.State.FinishedAt}} {{.State.ExitCode}}' book_tracking_system-<svc>-1
docker compose logs --timestamps migrate backend

# A + B + P (qa/test_pagination.py page-walk test extended from 8 to 14 books)
docker compose run --rm -v ./qa:/qa -e BASE_URL=http://backend:8000 backend uv run pytest /qa -v -p no:cacheprovider
#   -> 49 passed, 2 skipped in 5.12s

# backend suite: as in §5, then with the corrected URL (built from .env, password not printed)
docker compose run --rm backend uv run pytest                 # -> 47 errors (bookshelfß_test does not exist)
FIXED=$(grep '^TEST_DATABASE_URL=' .env | cut -d= -f2- | sed 's/bookshelfß_test/bookshelf_test/')
docker compose run --rm -e TEST_DATABASE_URL="$FIXED" backend uv run pytest -q   # -> 47 passed

# P4 literal: 14 x POST "QA ex NN", GET ?offset=0|6|12|14|99, ?status=want_to_read&offset=12, ?status=reading, ?limit=0|7, ?offset=-1
# 20-22
for q in "" "limit=6&offset=0&status=reading" "limit=6&offset=6" "limit=6&offset=12" "limit=6&offset=18"; do
  [ "$(curl -s "localhost:5173/api/v1/books?$q")" = "$(curl -s "localhost:8000/api/v1/books?$q")" ] && echo IDENTICAL; done
curl -XPOST localhost:5173/api/v1/books -d '{"title":"  qa EX 01 ","author":" qa"}'   # 409
curl -s localhost:5173/ | grep -o '<title>.*</title>'
git grep --untracked -n "change-me\|POSTGRES_PASSWORD=" -- . ':!qa' ':!docs/QA_REPORT.md'; git check-ignore -v .env

# 14 / 25
docker compose exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "\d books" -c "\dT+ book_status" -c "select * from alembic_version"'
psql ... -c "insert into books(title,author) values ('   ','A')"   # ck_books_title_length
psql ... -c "insert into books(title,author) values ('T','  ')"    # ck_books_author_length

# 15 / 27
docker compose run --rm --no-deps migrate sh -c 'uv run alembic current; uv run alembic upgrade head'
psql ... -c 'create database bookshelf_qa'
docker compose run --rm --no-deps -e DATABASE_URL=<.env DATABASE_URL with /bookshelf_qa> migrate sh -c \
  'uv run alembic upgrade head; uv run alembic current; uv run alembic downgrade base; uv run alembic current; uv run alembic upgrade head; uv run alembic current'
psql ... -c 'drop database bookshelf_qa'

# 16 (md5 over GET ?limit=6&offset=0|6|12)
docker compose restart backend; docker compose restart postgres; docker compose down; docker compose up -d --wait

# 17 / 23
docker compose stop postgres
curl localhost:8000/api/v1/{health,health/ready,books}; curl localhost:5173/api/v1/books?...
docker compose run --rm --no-deps -v ./qa:/qa -e BASE_URL=http://backend:8000 -e QA_DB_DOWN=1 backend uv run pytest /qa/test_db_down.py -q   # 2 passed
docker compose start postgres   # poll /health/ready every 1 s; docker inspect backend StartedAt/RestartCount before/after

# 18
200 x curl localhost:8000/api/v1/books?...; seq 1 100 | xargs -P 30 curl ...
psql -At < conn.sql   # select count(*), string_agg(state, ',') from pg_stat_activity where datname=current_database() and pid<>pg_backend_pid()

# Open Library, read-only, 3 GETs in total
curl -H 'Origin: http://localhost:5173' 'https://openlibrary.org/search.json?q=good%20omens&fields=key,title,author_name&limit=3'
curl 'https://openlibrary.org/search.json?title=Dune&author=Frank%20Herbert&fields=key&limit=1'
curl 'https://openlibrary.org/search.json?title=Klara%20and%20the%20Sun&author=Kzuo%20Ishiguro&fields=key&limit=1'

# cleanup: DELETE the 14 "QA ex" books (14 x 204)
curl localhost:8000/api/v1/books?limit=1     # {"items":[],"total":0,"limit":1,"offset":0}
psql ... -Atc 'select count(*) from books'   # 0
```

Final state (~22:25 UTC): postgres `Up (healthy)`, migrate `Exited (0)`, backend `Up (healthy)`, frontend `Up`.
App DB `bookshelf` at revision `0002`, **0 rows** in `books`. `bookshelf_test` exists. Scratch DB `bookshelf_qa` dropped.
The user's 22 books are **not** restored. They were deleted by the requested `down -v`, and the main session holds the backup.
