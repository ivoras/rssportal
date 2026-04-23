from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = "Rebuild FTS5 index for reader_item"

    def handle(self, *args, **options):
        with connection.cursor() as cur:
            cur.execute("INSERT INTO reader_item_fts(reader_item_fts) VALUES('rebuild')")
        self.stdout.write(self.style.SUCCESS("FTS5 index rebuilt."))
