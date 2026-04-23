# AGENTS.md — RSS Portal

## What this is

Django 5.2 RSS/Atom/Podcast reader portal with magic-code auth, FTS5 search, and per-user feed groups.

## Stack

- Python 3.10, Django 5.2, SQLite + FTS5, Bootstrap 5.3, vanilla JS
- `feedparser`, `beautifulsoup4`, `lxml`, `python-dateutil`

## Environment

- Virtualenv: `./.venv` (use as-is; run everything with `.venv/bin/python`).

## Directory map

- `reader/` — main app (models, views, URLs, templates, static, management commands).
- `rssportal/` — project settings and root URLconf.
- `db/` — SQLite database (`rssportal.sqlite3`).
- `reader/tests/fixtures/` — RSS XML snapshots for parser tests.

## Key commands

- `migrate` — apply schema (includes FTS5 virtual table + triggers).
- `seed_defaults` — public “Tech News” group + default feeds.
- `fetch` — poll all feeds (`--feed-id` for one).
- `refresh_test_fixtures` — re-download test RSS snapshots.
- `rebuild_search` — `INSERT INTO reader_item_fts … 'rebuild'`.
- `test` — run modules under `reader.tests.*` (see README for list).

## Conventions

- Magic-code hashes: `HMAC-SHA256(SECRET_KEY, "magic-code:" + code)`; compare with `hmac.compare_digest`.
- `Group.owner` → `related_name="feed_groups"` (avoid clashing with auth `User.groups`).
- Mutating views: check `group__owner` / `feed__group__owner`; return 404 if not owned.
- Do not hand-edit `reader_item_fts`; triggers keep it in sync with `reader_item`.
- Item visibility for APIs: `group.is_public` OR `group.owner == request.user`.

## Do not

- Use Python 3.11+–only syntax or stdlib modules (`tomllib`, `ExceptionGroup`, …).
- Change production schema outside migrations.
- Call authenticated JSON endpoints without CSRF (use `X-CSRFToken` + cookie/meta).
- Add dependencies without updating `requirements.txt` and this file.

## Pointers

- `README.md` — setup, cron, tests.
- `reader/tests/fixtures/README.md` — fixture sources and licensing note.
- Product/architecture rationale: keep in your internal plan doc, not here.

# Database

## Conventions

When creating enum-like fields, prefer making the actual database fields integers, not strings.
