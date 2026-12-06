"""Operational probes: ``/health`` (liveness) and ``/health/ready`` (readiness).

Liveness must stay cheap, so it touches nothing. Readiness answers the only
question a process manager needs: can this instance reach its database? The AI
engines (Whisper, Kokoro, Ollama, Qdrant) are deliberately out of scope here:
``AppConfig.ready`` already warms them once at startup, and probing them per
request would be slow and would report a healthy web tier as down.
"""

import logging

from django.db import connections
from django.http import JsonResponse
from django.views.decorators.http import require_safe

logger = logging.getLogger(__name__)

SERVICE_NAME = "mock-interview"


@require_safe
def liveness(request):
    """Process is alive: no database, no models, no settings lookups."""
    return JsonResponse(
        {
            "status": "healthy",
            "service": SERVICE_NAME,
            "message": "Application is running",
        }
    )


@require_safe
def readiness(request):
    """Process can serve traffic: the default database answers ``SELECT 1``."""
    database_ok = _database_reachable()
    checks = {"database": "healthy" if database_ok else "unhealthy"}
    if database_ok:
        return JsonResponse({"status": "ready", "checks": checks})
    return JsonResponse({"status": "not_ready", "checks": checks}, status=503)


def _database_reachable():
    try:
        with connections["default"].cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        # The driver message can reveal host names and credentials, so it goes
        # to the server log only and never into the response body.
        logger.warning("Readiness check: database unreachable", exc_info=True)
        return False
    return True
