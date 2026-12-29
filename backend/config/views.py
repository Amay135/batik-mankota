import logging

from django.db import connection
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET

from config.cache import cache_tersedia

logger = logging.getLogger(__name__)


def _db_ok() -> bool:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return True
    except Exception:
        return False


@require_GET
def health_live(request):
    """Liveness: proses Django hidup, tanpa memeriksa dependency."""
    return JsonResponse({"status": "ok"})


@require_GET
def health_ready(request):
    """Readiness: DB + cache/Redis siap. Tidak membocorkan detail galat."""
    db_ok = _db_ok()
    cache_ok = cache_tersedia()
    sehat = db_ok and cache_ok
    if not sehat:
        logger.warning(
            "Health readiness gagal (db=%s cache=%s)",
            "ok" if db_ok else "gagal",
            "ok" if cache_ok else "gagal",
        )
    return JsonResponse(
        {
            "status": "ok" if sehat else "unavailable",
            "timestamp": timezone.now().isoformat(),
            "checks": {
                "database": "ok" if db_ok else "gagal",
                "redis": "ok" if cache_ok else "gagal",
            },
        },
        status=200 if sehat else 503,
    )


# Alias lama `/api/v1/health/` = readiness.
health = health_ready
