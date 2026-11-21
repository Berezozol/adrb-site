"""Root URL configuration."""

from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from apps.core.views import health, home

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health", health, name="health"),
]

urlpatterns += i18n_patterns(
    path("", home, name="home"),
    path("", include("apps.society.urls")),
    prefix_default_language=True,
)

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
