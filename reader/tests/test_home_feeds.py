from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from reader.models import Feed, Group, Item, UserPreference

User = get_user_model()


class HomeFeedsViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("f@test.com", "f@test.com", "pw")
        g1 = Group.objects.create(owner=self.user, name="G1", position=0)
        g2 = Group.objects.create(owner=self.user, name="G2", position=1)
        self.f1 = Feed.objects.create(group=g1, url="http://a", title="Alpha", position=0)
        self.f2 = Feed.objects.create(group=g1, url="http://b", title="Bravo", position=1)
        self.f3 = Feed.objects.create(group=g2, url="http://c", title="Charlie", position=0)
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

    def test_persists_feeds_preference(self):
        self.client.force_login(self.user)
        r = self.client.get(reverse("reader:home"), {"view": "feeds"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(
            UserPreference.objects.get(user=self.user).home_view,
            "feeds",
        )

    def test_feeds_view_lists_every_feed(self):
        self.client.force_login(self.user)
        r = self.client.get(reverse("reader:home"), {"view": "feeds"}, follow=True)
        self.assertEqual(r.status_code, 200)
        feeds = r.context["feeds_enriched"]
        ids = [f.id for f in feeds]
        self.assertEqual(ids, [self.f1.id, self.f2.id, self.f3.id])
        self.assertEqual(r.context["view_mode"], "feeds")
        self.assertEqual(r.context["groups_enriched"], [])
        self.assertEqual(r.context["day_buckets"], [])

    def test_feeds_view_items_scoped_to_their_feed(self):
        self.client.force_login(self.user)
        r = self.client.get(reverse("reader:home"), {"view": "feeds"}, follow=True)
        by_id = {f.id: f for f in r.context["feeds_enriched"]}
        self.assertEqual([i.title for i in by_id[self.f1.id].recent_items], ["A1"])
        self.assertEqual([i.title for i in by_id[self.f2.id].recent_items], ["B1"])
        self.assertEqual(list(by_id[self.f3.id].recent_items), [])
