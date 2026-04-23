from django.core.management.base import BaseCommand

from reader.models import Feed
from reader.utils import parse_and_store


class Command(BaseCommand):
    help = "Fetch all RSS feeds and store items"

    def add_arguments(self, parser):
        parser.add_argument("--feed-id", type=int, default=None)

    def handle(self, *args, **options):
        feed_id = options.get("feed_id")
        qs = Feed.objects.all()
        if feed_id:
            qs = qs.filter(id=feed_id)
        for feed in qs:
            c, u = parse_and_store(feed)
            self.stdout.write(f"{feed.url}: +{c} ~{u}")
