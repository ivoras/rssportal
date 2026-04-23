from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("reader", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
                CREATE VIRTUAL TABLE reader_item_fts USING fts5(
                  title,
                  summary_text,
                  description_html,
                  content='reader_item',
                  content_rowid='id',
                  tokenize='porter unicode61 remove_diacritics 2'
                );
            """,
            reverse_sql="DROP TABLE IF EXISTS reader_item_fts;",
        ),
    ]
