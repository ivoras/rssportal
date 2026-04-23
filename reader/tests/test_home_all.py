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
        Item.objects.create(
            feed=f,
            guid="a",
            title="T",
            link="http://l",
            summary_text="s",
            published_at=timezone.now(),
        )

    def test_persist_preference(self):
        self.client.force_login(self.user)
        r = self.client.get(reverse("reader:home"), {"view": "all"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(
            UserPreference.objects.get(user=self.user).home_view,
            "all",
        )
