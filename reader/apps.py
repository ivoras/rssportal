import sqlite3

from django.apps import AppConfig
from django.conf import settings


class ReaderConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "reader"

    def ready(self) -> None:
        try:
            con = sqlite3.connect(":memory:")
            con.execute("CREATE VIRTUAL TABLE _rp_fts5_probe USING fts5(x);")
            con.close()
            settings.FTS5_AVAILABLE = True
        except Exception:
            settings.FTS5_AVAILABLE = False
