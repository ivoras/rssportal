from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from reader.models import Feed, Group

User = get_user_model()


class FetchCommandTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("u", "u@test.com", "x")
        g = Group.objects.create(owner=self.user, name="G", position=0)
        self.f1 = Feed.objects.create(group=g, url="http://a.com/1", position=0)
        self.f2 = Feed.objects.create(group=g, url="http://a.com/2", position=1)

    @patch("reader.management.commands.fetch.parse_and_store", return_value=(1, 0))
    def test_fetch_all(self, mock_parse):
        out = StringIO()
        call_command("fetch", stdout=out)
        self.assertEqual(mock_parse.call_count, 2)

    @patch("reader.management.commands.fetch.parse_and_store", return_value=(0, 0))
    def test_fetch_one_id(self, mock_parse):
        call_command("fetch", feed_id=self.f1.id)
        self.assertEqual(mock_parse.call_count, 1)
