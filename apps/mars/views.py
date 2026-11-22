from __future__ import annotations

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .services import mars_overview

META_DESCRIPTION = _(
    "Fresh raw photos from the Perseverance and Curiosity rovers on Mars: the latest frame "
    "from each camera, with sol, date and credit."
)


def today(request: HttpRequest) -> HttpResponse:
    """Newest photos of the rovers (reads the database only)."""
    context = {
        "mars": mars_overview(timezone.now()),
        "meta_description": META_DESCRIPTION,
    }
    return render(request, "mars/today.html", context)
