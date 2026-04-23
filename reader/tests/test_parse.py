from unittest.mock import patch

import feedparser
from django.contrib.auth import get_user_model
from django.test import TestCase

from reader.models import Feed, Group, Item
from reader.tests._fixtures import load_fixture
from reader.utils import parse_and_store

User = get_user_model()


class ParseAndStoreTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("u1", "u1@test.com", "pass")
        self.group = Group.objects.create(owner=self.user, name="G1", position=0)
        self.feed = Feed.objects.create(
            group=self.group,
            url="https://example.com/feed.xml",
            position=0,
        )

    def _run_fixture(self, name: str):
        parsed = feedparser.parse(load_fixture(name))
        with patch("reader.utils.feedparser.parse", return_value=parsed):
            return parse_and_store(self.feed)

    def test_hn_rss2_parses(self):
        c, u = self._run_fixture("hn_rss2.xml")
        self.assertGreater(c + u, 0)
        self.assertGreater(Item.objects.count(), 0)
        it = Item.objects.first()
        self.assertTrue(it.title)
        self.assertTrue(it.link)
        self.assertFalse(it.image_url)

    def test_xkcd_atom_image_from_summary(self):
        self._run_fixture("xkcd_atom.xml")
        it = Item.objects.exclude(image_url="").first()
        self.assertIsNotNone(it)
        self.assertIn("imgs.xkcd.com", it.image_url)

    def test_slashdot_rss1(self):
        c, u = self._run_fixture("slashdot_rss1.xml")
        self.assertGreater(Item.objects.count(), 0)

    def test_buzzsprout_podcast_audio(self):
        self._run_fixture("buzzsprout_podcast.xml")
        audio = Item.objects.exclude(audio_url="").first()
        self.assertIsNotNone(audio)
        self.assertTrue(audio.audio_url.endswith(".mp3") or "buzzsprout" in audio.audio_url)

    def test_malformed_records_error(self):
        parsed = feedparser.parse(load_fixture("malformed.xml"))
        with patch("reader.utils.feedparser.parse", return_value=parsed):
            parse_and_store(self.feed)
        self.feed.refresh_from_db()
        self.assertTrue(self.feed.last_error or Item.objects.count() == 0)

    def test_synthetic_thumbnail_wins(self):
        self._run_fixture("synthetic_image_order.xml")
        it = Item.objects.get(guid="g1")
        self.assertEqual(it.image_url, "https://example.com/thumb.jpg")

    def test_idempotent_second_parse(self):
        self._run_fixture("hn_rss2.xml")
        n = Item.objects.count()
        self._run_fixture("hn_rss2.xml")
        self.assertEqual(Item.objects.count(), n)
