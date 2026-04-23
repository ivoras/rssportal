# RSS Portal

Django 5.2 RSS/Atom/Podcast reader with magic-code email login, SQLite + FTS5 search, and per-user feed groups.

## Requirements

- Python **3.10.x**
- Use the project virtualenv: `./.venv/bin/python` (do not recreate `.venv` in this repo setup)

## Setup

```bash
source .venv/bin/activate
pip install -r requirements.txt
mkdir -p db
python manage.py migrate
python manage.py seed_defaults
python manage.py fetch
python manage.py runserver
```

Open http://127.0.0.1:8000 — anonymous users see the default **Tech News** group (Slashdot + Hacker News).

## Cron

```bash
*/15 * * * * cd /path/to/rssportal && .venv/bin/python manage.py fetch
```

## Email

Development uses the console email backend (codes print to the terminal). For production set `EMAIL_BACKEND` and SMTP-related env vars (see `rssportal/settings.py`).

## Magic codes & `SECRET_KEY`

Codes are **HMAC-SHA256** with `SECRET_KEY`. Rotating `SECRET_KEY` invalidates outstanding codes (they expire in 15 minutes).

## Tests

```bash
.venv/bin/python manage.py test reader.tests.test_parse reader.tests.test_auth reader.tests.test_fetch_command reader.tests.test_mgmt reader.tests.test_search reader.tests.test_refresh reader.tests.test_home_all reader.tests.test_star
```

Refresh downloaded fixtures: `python manage.py refresh_test_fixtures`

Rebuild FTS index: `python manage.py rebuild_search`

## Project layout

- `reader/` — app (models, views, templates, static)
- `db/` — SQLite database file
- `reader/tests/fixtures/` — RSS snapshots for tests (see `fixtures/README.md`)

See **AGENTS.md** for a short developer orientation.
