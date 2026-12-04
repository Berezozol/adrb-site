"""Base sitemap: all languages with alternates; addresses honour SITE_URL."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.sitemaps import Sitemap
from django.urls import reverse


class SiteUrlSitemap(Sitemap):  # type: ignore[type-arg]
    """Base class: all languages with alternates; addresses honour ``settings.SITE_URL``."""

    i18n = True
    alternates = True
    # The Django x-default drops the language prefix, which is not a page on this site.
    x_default = False

    def get_urls(  # type: ignore[override]
        self, page: int = 1, site: Any = None, protocol: str | None = None
    ) -> list[Any]:
        site_url = str(getattr(settings, "SITE_URL", "") or "")
        if site_url:
            parts = urlsplit(site_url)
            return list(self._urls(page, parts.scheme, parts.netloc))
        return list(super().get_urls(page=page, site=site, protocol=protocol))

    def _urls(self, page: int, protocol: str, domain: str) -> list[Any]:
        urls: list[Any] = super()._urls(page, protocol, domain)  # type: ignore[misc]
        default = settings.LANGUAGE_CODE
        for info in urls:
            for alternate in list(info["alternates"]):
                if alternate["lang_code"] == default:
                    info["alternates"].append(
                        {"location": alternate["location"], "lang_code": "x-default"}
                    )
                    break
        return urls


class StaticSitemap(SiteUrlSitemap):
    """Fixed pages by URL name."""

    names = (
        "home",
        "society:about",
        "society:telescopes",
        "society:prices",
        "society:schedule",
        "society:contact",
        "sky:forecast",
        "sky:tonight",
        "mars:today",
        "events:list",
        "events:archive",
        "blog:list",
        "blog:observations",
    )

    def items(self) -> list[str]:
        return list(self.names)

    def location(self, item: str) -> str:
        return reverse(item)
