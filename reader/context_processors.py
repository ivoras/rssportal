from django.conf import settings


def fts_available(request):
    return {"fts_available": getattr(settings, "FTS5_AVAILABLE", False)}
