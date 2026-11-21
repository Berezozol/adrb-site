"""Page-number handling shared by list views."""

from __future__ import annotations

from typing import Any

from django.core.paginator import Page, Paginator
from django.http import Http404, HttpRequest


def paginate(request: HttpRequest, queryset: Any, per_page: int) -> Page:  # type: ignore[type-arg]
    """Return the requested page; a bad or out-of-range ``page`` is a 404.

    An empty list still has page 1.
    """
    raw = request.GET.get("page", "1")
    # A very long number would overflow int(); no real page number has more than 6 digits.
    if not (raw.isascii() and raw.isdecimal()) or len(raw) > 6:
        raise Http404("Invalid page")
    number = int(raw)
    paginator = Paginator(queryset, per_page)
    if number < 1 or number > paginator.num_pages:
        raise Http404("Page out of range")
    return paginator.page(number)
