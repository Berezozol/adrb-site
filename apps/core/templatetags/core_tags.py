"""Template helpers of the core app."""

from __future__ import annotations

from typing import Any

from django import template
from django.template.context import Context
from django.urls import reverse
from django.utils import timezone
from django.utils.safestring import SafeString, mark_safe

from apps.core.html import sanitize_html
from apps.core.models import SiteSettings
from apps.core.visit import VisitAnswer, build_visit_answer
from apps.sky.services import ForecastOverview, forecast_home_for_request

register = template.Library()


@register.filter
def rich_text(value: object) -> SafeString:
    """Sanitise user-written HTML at output time (the only place that marks it safe)."""
    return mark_safe(sanitize_html(str(value or "")))  # noqa: S308 - sanitised by nh3


def _settings_from(context: Context) -> SiteSettings:
    found = context.get("site_settings")
    return found if isinstance(found, SiteSettings) else SiteSettings.load()


def _contact_links(site_settings: SiteSettings) -> dict[str, Any]:
    """Phone and "how to get there" links shared by the visit card and the invitation."""
    contact_url = reverse("society:contact")
    has_directions = site_settings.has_directions
    return {
        "phone": site_settings.phone,
        "phone_href": site_settings.phone_href,
        "contact_url": contact_url,
        "directions_url": f"{contact_url}#directions",
        "has_directions": has_directions,
    }


_FULL_ANSWER_ATTR = "_visit_answer_full"


def _full_answer(request: Any, site_settings: SiteSettings) -> VisitAnswer | None:
    """The full visit answer, computed once per request (memoised on ``request``)."""
    if request is None:
        return build_visit_answer(timezone.now(), site_settings=site_settings)
    if not hasattr(request, _FULL_ANSWER_ATTR):
        setattr(
            request,
            _FULL_ANSWER_ATTR,
            build_visit_answer(timezone.now(), site_settings=site_settings),
        )
    answer: VisitAnswer | None = getattr(request, _FULL_ANSWER_ATTR)
    return answer


@register.inclusion_tag("components/visit_answer.html", takes_context=True)
def visit_answer(context: Context) -> dict[str, Any]:
    """The "Can I come?" card of the home page: next opening, forecast, facts, nearest event."""
    request = context.get("request")
    site_settings = _settings_from(context)
    answer = _full_answer(request, site_settings)
    home = forecast_home_for_request(request)
    result: dict[str, Any] = {
        "answer": answer,
        "visit_ics_url": reverse("society:visit_ics") if answer and answer.opening else "",
        # The home forecast block (rendered later, same overview) shows the pending line itself.
        "pending_shown_below": bool(home.pending_note) and not home.is_empty,
        **_contact_links(site_settings),
    }
    if request is not None:
        result["request"] = request
    return result


@register.inclusion_tag("components/next_visit.html", takes_context=True)
def next_visit_invite(
    context: Context,
    show_forecast_link: bool = True,
    forecast: ForecastOverview | None = None,
    variant: str = "block",
    show_verdict: bool = True,
) -> dict[str, Any]:
    """The "Come observing" closing block of the home, sky, forecast and Mars pages.

    ``show_verdict=False`` (the forecast page, which already shows that night) is passed to the
    template as ``show_verdict`` so it omits the ``next-visit-verdict`` line.

    ``answer`` is ``None`` without observatory hours (the template then renders nothing).
    ``forecast`` is the overview the page has already computed; its nights are reused.
    ``variant`` is ``"block"`` or ``"strip"``; anything else means ``"block"``.
    ``block`` is the full closing block of the sky, forecast and Mars pages (shows the forecast
    of the opening evening). ``strip`` is the compact line of the events and blog pages: only
    "when" and a link, so the forecast is not read.
    """
    request = context.get("request")
    answer: VisitAnswer | None
    if forecast is None and request is not None and hasattr(request, _FULL_ANSWER_ATTR):
        answer = getattr(request, _FULL_ANSWER_ATTR)  # already computed by ``visit_answer``
    else:
        known = {day.date: day for day in forecast.days} if forecast is not None else None
        answer = build_visit_answer(
            timezone.now(), known, full=False, with_forecast=variant != "strip"
        )
    if answer is not None and answer.opening is None:
        answer = None
    result: dict[str, Any] = {
        "answer": answer,
        **_contact_links(_settings_from(context)),
        "forecast_url": reverse("sky:forecast"),
        "show_forecast_link": show_forecast_link,
        "show_verdict": show_verdict,
        "variant": variant if variant in ("block", "strip") else "block",
    }
    if request is not None:
        result["request"] = request
    return result
