from django.core.management.base import BaseCommand

from reader.models import Feed, Group


class Command(BaseCommand):
    help = "Create default public Tech News group with Slashdot and Hacker News feeds"

    def handle(self, *args, **options):
        g = Group.objects.filter(owner__isnull=True, is_public=True, name="Tech News").first()
        if not g:
            g = Group.objects.create(owner=None, is_public=True, name="Tech News", position=0)
            self.stdout.write(self.style.SUCCESS("Created public group Tech News"))
        feeds = [
            "https://rss.slashdot.org/Slashdot/slashdotMain",
            "https://news.ycombinator.com/rss",
        ]
        for i, url in enumerate(feeds):
            f, created = Feed.objects.get_or_create(
                group=g,
                url=url,
                defaults={"position": i},
            )
            if created:
                self.stdout.write(self.style.SUCCESS(f"Added feed {url}"))
        self.stdout.write("Done.")
