"""Root URL configuration."""

from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path

from apps.blog.sitemaps import PostsSitemap
from apps.core.sitemaps import StaticSitemap
from apps.core.views import favicon, health, home, robots_txt
from apps.events.sitemaps import EventsSitemap

sitemaps = {
    "static": StaticSitemap,
    "events": EventsSitemap,
    "posts": PostsSitemap,
}

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health", health, name="health"),
    path("robots.txt", robots_txt, name="robots_txt"),
    path("favicon.ico", favicon, name="favicon"),
    path("sitemap.xml", sitemap, {"sitemaps": sitemaps}, name="sitemap"),
]

urlpatterns += i18n_patterns(
    path("", home, name="home"),
    path("", include("apps.society.urls")),
    path("", include("apps.events.urls")),
    path("", include("apps.blog.urls")),
    path("", include("apps.sky.urls")),
    path("", include("apps.mars.urls")),
    prefix_default_language=True,
)

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
