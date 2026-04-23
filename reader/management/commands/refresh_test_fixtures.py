"""Download live feed snapshots into reader/tests/fixtures/ (run manually)."""

import re
from pathlib import Path
from urllib.request import Request, urlopen

from django.core.management.base import BaseCommand

FIXTURES = [
    ("slashdot_rss1.xml", "https://rss.slashdot.org/Slashdot/slashdotMain"),
    ("hn_rss2.xml", "https://news.ycombinator.com/rss"),
    ("xkcd_atom.xml", "https://xkcd.com/atom.xml"),
    ("github_blog_rss.xml", "https://github.blog/feed/"),
    ("buzzsprout_podcast.xml", "https://feeds.buzzsprout.com/1.rss"),
]
MAX_BYTES = 50_000


class Command(BaseCommand):
    help = "Download RSS fixtures into reader/tests/fixtures/"

    def handle(self, *args, **options):
        base = Path(__file__).resolve().parent.parent.parent / "tests" / "fixtures"
        base.mkdir(parents=True, exist_ok=True)
        for name, url in FIXTURES:
            self.stdout.write(f"Fetching {url} …")
            req = Request(url, headers={"User-Agent": "rssportal-test-fixtures/1.0"})
            with urlopen(req, timeout=60) as resp:
                data = resp.read()
            if len(data) > MAX_BYTES:
                text = data.decode("utf-8", errors="replace")
                items = list(re.finditer(r"<item[\s>]", text, re.I))
                entries = list(re.finditer(r"<entry[\s>]", text, re.I))
                markers = sorted(
                    [m.start() for m in items[:5]] + [m.start() for m in entries[:5]]
                )
                if len(markers) >= 3:
                    end = markers[3]
                    chunk = text[:end]
                    last_close = max(chunk.rfind("</item>"), chunk.rfind("</entry>"))
                    if last_close > 0:
                        text = text[: last_close + len("</item>")]
                    data = text.encode("utf-8")
            (base / name).write_bytes(data)
            self.stdout.write(self.style.SUCCESS(f"Wrote {name} ({len(data)} bytes)"))
        self.stdout.write(self.style.SUCCESS("Done."))
