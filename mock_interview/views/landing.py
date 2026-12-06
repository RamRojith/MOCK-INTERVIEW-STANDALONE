"""Public marketing landing page for the standalone app."""

from django.shortcuts import render
from django.views.decorators.http import require_safe


@require_safe
def landing(request):
    """Render the public home page; no database or AI work needed."""
    return render(request, "landing.html")
