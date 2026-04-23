from types import SimpleNamespace
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase

from reader.models import Feed, Group, Item
from reader.search import sanitize_fts_query, search_items

User = get_user_model()


def _fts_works():
    try:
        import sqlite3

        c = sqlite3.connect(":memory:")
        c.execute("CREATE VIRTUAL TABLE t USING fts5(x);")
        c.close()
        return True
    except Exception:
        return False


@skipUnless(_fts_works(), "FTS5 not available")
class SearchTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("s@test.com", "s@test.com", "pw")
        self.pub = Group.objects.create(
            owner=None, is_public=True, name="Pub", position=0
        )
        self.priv = Group.objects.create(owner=self.user, name="Mine", position=0)
        f1 = Feed.objects.create(group=self.pub, url="http://p/1", position=0)
        f2 = Feed.objects.create(group=self.priv, url="http://p/2", position=0)
        Item.objects.create(
            feed=f1,
            guid="1",
            title="public django news",
            link="http://l1",
            summary_text="django framework",
            description_html="<p>django</p>",
        )
        Item.objects.create(
            feed=f2,
            guid="2",
            title="secret django",
            link="http://l2",
            summary_text="secret",
            description_html="<p>secret</p>",
        )
        with connection.cursor() as cur:
            cur.execute("INSERT INTO reader_item_fts(reader_item_fts) VALUES('rebuild')")

    def test_sanitize_safe(self):
        self.assertTrue(sanitize_fts_query("foo > bar"))
        self.assertEqual(sanitize_fts_query("   "), "")

    def test_search_public_only_anonymous(self):
        results = search_items(SimpleNamespace(is_authenticated=False), "django")
        self.assertEqual(len(results), 1)

    def test_search_authenticated_sees_own(self):
        results = search_items(self.user, "django")
        titles = [r[0].title for r in results]
        self.assertIn("public django news", titles)
        self.assertIn("secret django", titles)
