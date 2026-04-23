import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from reader.models import Feed, Group

User = get_user_model()


class MgmtTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("a@test.com", "a@test.com", "pw")
        self.client.force_login(self.user)

    def test_add_group(self):
        r = self.client.post(reverse("reader:add_group"), {"name": "News"})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Group.objects.filter(owner=self.user, name="News").exists())

    def test_add_feed(self):
        g = Group.objects.create(owner=self.user, name="G", position=0)
        r = self.client.post(
            reverse("reader:add_feed"),
            {"url": "https://news.ycombinator.com/rss", "group_id": str(g.id)},
        )
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Feed.objects.filter(group=g).exists())

    def test_reorder_groups(self):
        g1 = Group.objects.create(owner=self.user, name="A", position=0)
        g2 = Group.objects.create(owner=self.user, name="B", position=1)
        r = self.client.post(
            reverse("reader:reorder_groups"),
            data=json.dumps({"order": [g2.id, g1.id]}),
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200)
        g1.refresh_from_db()
        g2.refresh_from_db()
        self.assertEqual(g2.position, 0)
        self.assertEqual(g1.position, 1)

    def test_other_user_404(self):
        u2 = User.objects.create_user("b@test.com", "b@test.com", "pw")
        g = Group.objects.create(owner=u2, name="X", position=0)
        r = self.client.post(reverse("reader:delete_group", args=[g.id]))
        self.assertEqual(r.status_code, 404)
