import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from reader.models import Feed, Group, Item, Star

User = get_user_model()


class StarTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("st@test.com", "st@test.com", "pw")
        self.pub = Group.objects.create(owner=None, is_public=True, name="P", position=0)
        f = Feed.objects.create(group=self.pub, url="http://pf", position=0)
        self.item = Item.objects.create(
            feed=f,
            guid="g",
            title="T",
            link="http://l",
            summary_text="x",
        )

    def test_toggle_star(self):
        self.client.force_login(self.user)
        r = self.client.post(
            reverse("reader:toggle_star", args=[self.item.id]),
            data="{}",
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Star.objects.filter(user=self.user, item=self.item).exists())
        r2 = self.client.post(
            reverse("reader:toggle_star", args=[self.item.id]),
            data="{}",
            content_type="application/json",
        )
        self.assertFalse(Star.objects.filter(user=self.user, item=self.item).exists())

    def test_anonymous_401(self):
        r = self.client.post(
            reverse("reader:toggle_star", args=[self.item.id]),
            data="{}",
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 401)
