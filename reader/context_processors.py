from django.conf import settings

from .models import Star


def fts_available(request):
    return {"fts_available": getattr(settings, "FTS5_AVAILABLE", False)}


def starred_count(request):
    if not request.user.is_authenticated:
        return {"starred_count": 0}
    return {"starred_count": Star.objects.filter(user=request.user).count()}
