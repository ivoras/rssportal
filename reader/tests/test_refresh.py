import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from reader.models import Feed, Group

User = get_user_model()


class RefreshTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("r@test.com", "r@test.com", "pw")
        self.client.force_login(self.user)
        g = Group.objects.create(owner=self.user, name="G", position=0)
        self.feed = Feed.objects.create(group=g, url="http://x", position=0)

    @patch("reader.views.parse_and_store", return_value=(2, 1))
    def test_refresh_ok(self, _):
        r = self.client.post(
            reverse("reader:refresh_feed", args=[self.feed.id]),
            data="{}",
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200)
        data = json.loads(r.content)
        self.assertTrue(data["ok"])

    def test_refresh_rate_limited(self):
        self.feed.last_fetched = timezone.now()
        self.feed.save()
        r = self.client.post(
            reverse("reader:refresh_feed", args=[self.feed.id]),
            data="{}",
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 429)
