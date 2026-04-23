from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("reader", "0002_reader_item_fts"),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
                CREATE TRIGGER reader_item_ai AFTER INSERT ON reader_item BEGIN
                  INSERT INTO reader_item_fts(rowid, title, summary_text, description_html)
                  VALUES (new.id, new.title, new.summary_text, new.description_html);
                END;
                CREATE TRIGGER reader_item_ad AFTER DELETE ON reader_item BEGIN
                  INSERT INTO reader_item_fts(reader_item_fts, rowid, title, summary_text, description_html)
                  VALUES ('delete', old.id, old.title, old.summary_text, old.description_html);
                END;
                CREATE TRIGGER reader_item_au AFTER UPDATE ON reader_item BEGIN
                  INSERT INTO reader_item_fts(reader_item_fts, rowid, title, summary_text, description_html)
                  VALUES ('delete', old.id, old.title, old.summary_text, old.description_html);
                  INSERT INTO reader_item_fts(rowid, title, summary_text, description_html)
                  VALUES (new.id, new.title, new.summary_text, new.description_html);
                END;
            """,
            reverse_sql="""
                DROP TRIGGER IF EXISTS reader_item_au;
                DROP TRIGGER IF EXISTS reader_item_ad;
                DROP TRIGGER IF EXISTS reader_item_ai;
            """,
        ),
    ]
