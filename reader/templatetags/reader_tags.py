from __future__ import annotations

import re
from urllib.parse import urlparse

from django import template

register = template.Library()


@register.filter
def is_starred(item):
    return bool(getattr(item, "is_starred", False))


# A small palette of deterministic gradients used as a fallback "hero" when a
# feed item has no image. Paired to keep good contrast with the white favicon
# badge and the semi-transparent publication overlay.
_FALLBACK_GRADIENTS = (
    ("#4f46e5", "#9333ea"),
    ("#0891b2", "#2563eb"),
    ("#db2777", "#7c3aed"),
    ("#ea580c", "#db2777"),
    ("#059669", "#0d9488"),
    ("#7c3aed", "#db2777"),
    ("#1d4ed8", "#6366f1"),
    ("#0f766e", "#16a34a"),
    ("#b91c1c", "#f59e0b"),
    ("#0284c7", "#14b8a6"),
)

# Allowed characters in a hostname for safe embedding in a url() value.
_HOSTNAME_RE = re.compile(r"^[a-z0-9.\-]+$")


def _hostname(url: str) -> str:
    if not url:
        return ""
    try:
        host = (urlparse(url).hostname or "").lower()
    except ValueError:
        return ""
    if not host or host in {"localhost", "127.0.0.1"}:
        return ""
    if not _HOSTNAME_RE.match(host):
        return ""
    return host


@register.filter
def site_favicon(url):
    """Return a favicon URL for the host of `url`, or "" if not derivable.

    Uses DuckDuckGo's public favicon service, which resolves silently when the
    site has no icon. Rendered inside an <img onerror> that hides the badge on
    load failure, so a missing icon degrades gracefully to the gradient.
    """
    host = _hostname(url)
    if not host:
        return ""
    return f"https://icons.duckduckgo.com/ip3/{host}.ico"


@register.filter
def feed_gradient(feed_id):
    """Pick a deterministic 135° gradient for a given feed id."""
    try:
        idx = int(feed_id)
    except (TypeError, ValueError):
        idx = 0
    a, b = _FALLBACK_GRADIENTS[idx % len(_FALLBACK_GRADIENTS)]
    return f"linear-gradient(135deg, {a}, {b})"
