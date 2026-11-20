"""Root URL configuration."""

from django.conf.urls.i18n import i18n_patterns
from django.contrib import admin
from django.urls import path

from apps.core.views import health, home

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health", health, name="health"),
]

urlpatterns += i18n_patterns(
    path("", home, name="home"),
    prefix_default_language=True,
)
