from __future__ import annotations

import hashlib
import hmac
import secrets
import time
import traceback
from datetime import datetime, timedelta, timezone as dt_tz
from typing import Any

import feedparser
from bs4 import BeautifulSoup
from dateutil import parser as date_parser
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from .models import Feed, Item, MagicCode


def generate_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_code(code: str) -> str:
    key = settings.SECRET_KEY.encode("utf-8")
    msg = f"magic-code:{code}".encode("utf-8")
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


def verify_code(code: str, stored_hash: str) -> bool:
    return hmac.compare_digest(hash_code(code), stored_hash)


def send_magic_email(email: str, code: str) -> None:
    send_mail(
        subject="Your RSS Portal login code",
        message=f"Your verification code is: {code}\n\nIt expires in 15 minutes.",
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[email],
        fail_silently=False,
    )


def rate_limited_send(email: str) -> bool:
    """Return True if we should reject (rate limited)."""
    cutoff = timezone.now() - timedelta(seconds=60)
    return MagicCode.objects.filter(
        email=email,
        consumed_at__isnull=True,
        expires_at__gt=timezone.now(),
        created_at__gte=cutoff,
    ).exists()


def _href(enc: dict[str, Any]) -> str | None:
    return enc.get("href") or enc.get("url")


def _first_img_src(html: str) -> str:
    if not html:
        return ""
    soup = BeautifulSoup(html, "lxml")
    img = soup.find("img")
    if img and img.get("src"):
        return str(img["src"]).strip()
    return ""


def _entry_datetime(entry: feedparser.FeedParserDict) -> datetime | None:
    for key in ("published_parsed", "updated_parsed", "created_parsed"):
        t = entry.get(key)
        if t:
            return datetime.fromtimestamp(time.mktime(t), tz=dt_tz.utc)
    for key in ("published", "updated", "date", "dc_date"):
        s = entry.get(key)
        if s:
            try:
                dt = date_parser.parse(str(s))
                if timezone.is_naive(dt):
                    dt = timezone.make_aware(dt, dt_tz.utc)
                return dt
            except (ValueError, TypeError, OverflowError):
                continue
    return None


def _entry_description_html(entry: feedparser.FeedParserDict) -> str:
    content = entry.get("content")
    if content and len(content) > 0 and content[0].get("value"):
        return str(content[0]["value"])
    return str(entry.get("summary") or entry.get("description") or "")


def _entry_image_url(entry: feedparser.FeedParserDict, feed_image_href: str) -> str:
    thumbs = entry.get("media_thumbnail") or []
    if thumbs and isinstance(thumbs, list) and thumbs[0].get("url"):
        return str(thumbs[0]["url"])

    for mc in entry.get("media_content") or []:
        if not isinstance(mc, dict):
            continue
        t = (mc.get("type") or "").lower()
        if t.startswith("image/") and _href(mc):
            return str(_href(mc))

    img = entry.get("image")
    if isinstance(img, dict) and img.get("href"):
        return str(img["href"])

    for enc in entry.get("enclosures") or []:
        if not isinstance(enc, dict):
            continue
        t = (enc.get("type") or "").lower()
        if t.startswith("image/") and _href(enc):
            return str(_href(enc))

    desc = _entry_description_html(entry)
    from_html = _first_img_src(desc)
    if from_html:
        return from_html

    return feed_image_href or ""


def _feed_level_image(parsed: Any) -> str:
    fi = getattr(parsed, "feed", None)
    if not fi:
        return ""
    img = fi.get("image") if hasattr(fi, "get") else None
    if isinstance(img, dict) and img.get("href"):
        return str(img["href"])
    if isinstance(img, str):
        return img
    return ""


def _entry_audio(entry: feedparser.FeedParserDict) -> tuple[str, str, int | None]:
    for enc in entry.get("enclosures") or []:
        if not isinstance(enc, dict):
            continue
        t = (enc.get("type") or "").lower()
        if t.startswith("audio/"):
            href = _href(enc) or ""
            length = enc.get("length")
            try:
                ln = int(length) if length else None
            except (TypeError, ValueError):
                ln = None
            return href, enc.get("type") or "audio/mpeg", ln
    return "", "", None


def parse_and_store(feed: Feed) -> tuple[int, int]:
    """Fetch feed URL, parse, upsert items. Returns (created_count, updated_count)."""
    created = 0
    updated = 0
    try:
        parsed = feedparser.parse(
            feed.url,
            etag=feed.etag or None,
            modified=feed.last_modified or None,
        )
        if getattr(parsed, "bozo", False) and not parsed.entries:
            raise ValueError(getattr(parsed, "bozo_exception", "parse error"))

        if parsed.feed.get("title") and not feed.title:
            feed.title = str(parsed.feed.get("title"))[:300]

        if hasattr(parsed, "etag") and parsed.etag:
            feed.etag = str(parsed.etag)[:200]
        if hasattr(parsed, "modified") and parsed.modified:
            feed.last_modified = str(parsed.modified)[:200]

        feed.last_error = ""
        feed_image = _feed_level_image(parsed)

        for entry in parsed.entries:
            guid = str(entry.get("id") or entry.get("link") or entry.get("title") or "").strip()
            if not guid:
                continue
            link = str(entry.get("link") or entry.get("id") or "#")[:1000]
            title = str(entry.get("title") or "(no title)")[:500]
            description_html = _entry_description_html(entry)
            soup = BeautifulSoup(description_html, "lxml")
            summary_text = soup.get_text(" ", strip=True)[:10000]
            published_at = _entry_datetime(entry)
            image_url = (_entry_image_url(entry, feed_image))[:1000]
            audio_url, audio_mime, audio_length = _entry_audio(entry)
            audio_url = audio_url[:1000] if audio_url else ""
            duration = str(entry.get("itunes_duration") or "")[:40]
            author = str(entry.get("author") or entry.get("dc_creator") or "")[:200]

            obj, was_created = Item.objects.update_or_create(
                feed=feed,
                guid=guid[:500],
                defaults={
                    "title": title,
                    "link": link,
                    "description_html": description_html,
                    "summary_text": summary_text,
                    "published_at": published_at,
                    "author": author,
                    "image_url": image_url,
                    "audio_url": audio_url,
                    "audio_mime": (audio_mime or "")[:80],
                    "audio_length": audio_length,
                    "duration": duration,
                },
            )
            if was_created:
                created += 1
            else:
                updated += 1

    except Exception:
        feed.last_error = traceback.format_exc()[-4000:]
    finally:
        feed.last_fetched = timezone.now()
        feed.save()
    return created, updated
