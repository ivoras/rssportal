# Test fixtures

Short snapshots of public RSS/Atom feeds for parser tests. Sources:

| File | URL | Notes |
|------|-----|--------|
| `slashdot_rss1.xml` | Slashdot RDF/RSS 1.0 | Fetched via `manage.py refresh_test_fixtures` |
| `hn_rss2.xml` | Hacker News | idem |
| `xkcd_atom.xml` | xkcd Atom | idem |
| `github_blog_rss.xml` | GitHub Blog | idem (may be trimmed) |
| `buzzsprout_podcast.xml` | Buzzsprout sample podcast | idem |
| `malformed.xml` | — | Hand-crafted broken XML |
| `synthetic_image_order.xml` | — | Hand-crafted precedence test |

Regenerate snapshots: `.venv/bin/python manage.py refresh_test_fixtures`

Used only for interoperability testing; not redistributed as editorial content.
