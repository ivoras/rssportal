from __future__ import annotations

import re

from django.db import connection

from .models import Item

_FTS_SAFE = re.compile(r"[^\w\s]", re.UNICODE)


def sanitize_fts_query(q: str) -> str:
    tokens = [t for t in _FTS_SAFE.sub(" ", q).split() if t]
    if not tokens:
        return ""
    quoted = [f'"{t}"' for t in tokens]
    quoted[-1] = f"{quoted[-1]}*"
    return " ".join(quoted)


def search_items(user, raw_query: str, *, starred_only: bool = False, limit: int = 100):
    q = sanitize_fts_query(raw_query)
    if not q:
        return []

    star_join = ""
    params: list = [q]
    if starred_only and user.is_authenticated:
        star_join = "JOIN reader_star s ON s.item_id = i.id AND s.user_id = %s"
        params.append(user.id)

    if user.is_authenticated:
        visibility_sql = "(g.owner_id = %s OR g.is_public = 1)"
        params.append(user.id)
    else:
        visibility_sql = "g.is_public = 1"

    params.append(limit)

    sql = f"""
        SELECT i.id,
               snippet(reader_item_fts, 1, '<mark>', '</mark>', '…', 12) AS snip
        FROM reader_item_fts
        JOIN reader_item i ON i.id = reader_item_fts.rowid
        JOIN reader_feed f ON f.id = i.feed_id
        JOIN reader_group g ON g.id = f.group_id
        {star_join}
        WHERE reader_item_fts MATCH %s AND {visibility_sql}
        ORDER BY rank
        LIMIT %s
    """

    with connection.cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()

    ids = [r[0] for r in rows]
    items = Item.objects.in_bulk(ids)
    order = {r[0]: r[1] for r in rows}
    return [(items[i], order[i]) for i in ids if i in items]
