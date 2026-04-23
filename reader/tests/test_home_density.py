from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from reader.models import Feed, Group, Item, UserPreference

User = get_user_model()


class HomeDensityTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("d@test.com", "d@test.com", "pw")
        g = Group.objects.create(owner=self.user, name="G", position=0)
        self.f1 = Feed.objects.create(group=g, url="http://a", title="Alpha", position=0)
        self.f2 = Feed.objects.create(group=g, url="http://b", title="Bravo", position=1)
        Item.objects.create(
            feed=self.f1,
            guid="a1",
            title="A1",
            link="http://a/1",
            summary_text="",
            published_at=timezone.now(),
        )
        Item.objects.create(
            feed=self.f2,
            guid="b1",
            title="B1",
            link="http://b/1",
            summary_text="",
            published_at=timezone.now(),
        )

    def test_default_density_is_cards(self):
        self.client.force_login(self.user)
        r = self.client.get(reverse("reader:home"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["density"], "cards")

    def test_persists_compact_preference(self):
        self.client.force_login(self.user)
        r = self.client.get(reverse("reader:home"), {"density": "compact"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(
            UserPreference.objects.get(user=self.user).home_density,
            "compact",
        )

    def test_compact_persists_for_anonymous_via_cookie(self):
        r = self.client.get(reverse("reader:home"), {"density": "compact"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.client.cookies.get("rp_density").value, "compact")
        r2 = self.client.get(reverse("reader:home"))
        self.assertEqual(r2.context["density"], "compact")

    def test_groups_view_compact_attaches_items_to_feeds(self):
        self.client.force_login(self.user)
        self.client.get(reverse("reader:home"), {"density": "compact"})
        r = self.client.get(reverse("reader:home"))
        self.assertEqual(r.context["view_mode"], "groups")
        self.assertEqual(r.context["density"], "compact")
        groups = r.context["groups_enriched"]
        self.assertEqual(len(groups), 1)
        feeds = list(groups[0].feeds.all())
        self.assertEqual({f.id for f in feeds}, {self.f1.id, self.f2.id})
        for f in feeds:
            self.assertTrue(hasattr(f, "recent_items"))
        by_id = {f.id: f for f in feeds}
        self.assertEqual([i.title for i in by_id[self.f1.id].recent_items], ["A1"])
        self.assertEqual([i.title for i in by_id[self.f2.id].recent_items], ["B1"])

    def test_groups_cards_does_not_enrich_each_feed(self):
        self.client.force_login(self.user)
        r = self.client.get(reverse("reader:home"))
        groups = r.context["groups_enriched"]
        self.assertEqual(len(groups), 1)
        self.assertTrue(hasattr(groups[0], "recent_items"))
        self.assertEqual(
            {i.title for i in groups[0].recent_items},
            {"A1", "B1"},
        )

    def test_all_items_compact_renders_feed_cards(self):
        self.client.force_login(self.user)
        self.client.get(reverse("reader:home"), {"view": "all"})
        self.client.get(reverse("reader:home"), {"density": "compact"})
        r = self.client.get(reverse("reader:home"))
        self.assertEqual(r.context["view_mode"], "all")
        self.assertEqual(r.context["density"], "compact")
        # Compact + all should hand back feeds_enriched, not day_buckets.
        self.assertEqual(r.context["day_buckets"], [])
        feeds = r.context["feeds_enriched"]
        self.assertEqual({f.id for f in feeds}, {self.f1.id, self.f2.id})

    def test_all_items_compact_sorts_feeds_by_recency(self):
        # Make f2 freshest, f1 older.
        Item.objects.filter(feed=self.f1).update(
            published_at=timezone.now() - timedelta(days=3)
        )
        Item.objects.filter(feed=self.f2).update(
            published_at=timezone.now() - timedelta(hours=1)
        )
        self.client.force_login(self.user)
        self.client.get(reverse("reader:home"), {"view": "all"})
        self.client.get(reverse("reader:home"), {"density": "compact"})
        r = self.client.get(reverse("reader:home"))
        feeds = r.context["feeds_enriched"]
        self.assertEqual([f.id for f in feeds], [self.f2.id, self.f1.id])

    def test_compact_caps_items_per_feed_at_15(self):
        # Seed 20 items for f1; the compact view should only expose 15.
        now = timezone.now()
        for i in range(20):
            Item.objects.create(
                feed=self.f1,
                guid=f"a-extra-{i}",
                title=f"Extra {i}",
                link=f"http://a/extra/{i}",
                summary_text="",
                published_at=now - timedelta(minutes=i),
            )
        self.client.force_login(self.user)
        self.client.get(reverse("reader:home"), {"density": "compact"})
        r = self.client.get(reverse("reader:home"))
        groups = r.context["groups_enriched"]
        by_id = {f.id: f for f in groups[0].feeds.all()}
        self.assertEqual(len(by_id[self.f1.id].recent_items), 15)

    def test_compact_renders_feed_card_markup(self):
        self.client.force_login(self.user)
        self.client.get(reverse("reader:home"), {"density": "compact"})
        r = self.client.get(reverse("reader:home"))
        self.assertContains(r, "rp-compact-grid")
        self.assertContains(r, "rss-feed-compact")
        self.assertContains(r, "rp-item-row")

    def test_compact_renders_shown_over_total_count(self):
        # Seed f1 with 20 items, so compact shows 15 of 21 (1 initial + 20).
        now = timezone.now()
        for i in range(20):
            Item.objects.create(
                feed=self.f1,
                guid=f"a-extra-{i}",
                title=f"Extra {i}",
                link=f"http://a/extra/{i}",
                summary_text="",
                published_at=now - timedelta(minutes=i),
            )
        self.client.force_login(self.user)
        self.client.get(reverse("reader:home"), {"density": "compact"})
        r = self.client.get(reverse("reader:home"))
        # The shown/total pair should be rendered, e.g. "15/21" for f1.
        self.assertContains(r, "/21")
        self.assertContains(r, "rss-feed-compact-count-total")
