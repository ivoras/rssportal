from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from reader.models import Feed, Group, Item, UserPreference

User = get_user_model()


class HomeAllViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("h@test.com", "h@test.com", "pw")
        g = Group.objects.create(owner=self.user, name="G", position=0)
        f = Feed.objects.create(group=g, url="http://f", position=0)
        self.recent = Item.objects.create(
            feed=f,
            guid="a",
            title="Recent",
            link="http://l",
            summary_text="s",
            published_at=timezone.now(),
        )
        self.old = Item.objects.create(
            feed=f,
            guid="b",
            title="Old",
            link="http://l2",
            summary_text="s2",
            published_at=timezone.now() - timezone.timedelta(days=120),
        )

    def test_persist_preference(self):
        self.client.force_login(self.user)
        r = self.client.get(reverse("reader:home"), {"view": "all"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(
            UserPreference.objects.get(user=self.user).home_view,
            "all",
        )

    def test_all_items_only_last_3_months(self):
        self.client.force_login(self.user)
        r = self.client.get(reverse("reader:home"), {"view": "all"}, follow=True)
        self.assertEqual(r.status_code, 200)
        day_buckets = r.context["day_buckets"]
        items = [item for _label, bucket in day_buckets for item in bucket]
        ids = {i.id for i in items}
        self.assertIn(self.recent.id, ids)
        self.assertNotIn(self.old.id, ids)
