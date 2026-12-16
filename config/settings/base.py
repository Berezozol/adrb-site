"""Common settings. All secrets and addresses come from environment variables (.env.example)."""

import logging
import os
import re
import tomllib
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import environ
from django.core.exceptions import ImproperlyConfigured
from django.templatetags.static import static
from django.utils.csp import CSP
from django.utils.translation import gettext_lazy as _

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
_FALSE_VALUES = {"false", "0", "no", "off", "n", "f"}
# Tests must be reproducible, so they never read the local .env. DJANGO_READ_ENV_FILE=false
# does the same for any settings module (checks of the production settings in a dev container).
if (
    (BASE_DIR / ".env").exists()
    and not os.environ.get("DJANGO_SETTINGS_MODULE", "").endswith(".test")
    and os.environ.get("DJANGO_READ_ENV_FILE", "true").strip().lower() not in _FALSE_VALUES
):
    environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("DJANGO_SECRET_KEY", default="dev-insecure-change-me")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS: list[str] = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])
CSRF_TRUSTED_ORIGINS: list[str] = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])

INSTALLED_APPS = [
    # modeltranslation must come before django.contrib.admin
    "modeltranslation",
    "unfold",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "django.contrib.sitemaps",
    "django_prose_editor",
    "apps.core",
    "apps.mars",
    "apps.society",
    "apps.events",
    "apps.blog",
    "apps.sky",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.core.middleware.PermissionsPolicyMiddleware",
    # Replaces django.middleware.csp.ContentSecurityPolicyMiddleware (a subclass of it).
    "apps.core.middleware.SiteContentSecurityPolicyMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Last: it post-processes the finished HTML response.
    "apps.core.middleware.LatinScriptMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.core.context_processors.site",
            ],
        },
    },
]

# DATABASE_URL is required (PostgreSQL), also for tests.
DATABASES = {"default": env.db("DATABASE_URL")}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Cache: LocMem everywhere. Pages are not cached (the forecast verdict is computed per request
# from the database, ADR 0009).
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- Languages ---------------------------------------------------------------
# Content is stored in sr (Cyrillic) and en. Latin (sr-latn) is produced on the fly
# by transliteration: see apps/core/transliteration.py and LatinScriptMiddleware.
LANGUAGE_CODE = "sr"
LANGUAGES = [("sr", "Српски"), ("sr-latn", "Srpski (latinica)"), ("en", "English")]
MODELTRANSLATION_LANGUAGES = ("sr", "en")
MODELTRANSLATION_DEFAULT_LANGUAGE = "sr"
MODELTRANSLATION_FALLBACK_LANGUAGES = {"default": ("sr",)}
# Tabbed admin loads jQuery UI from our own static files, not from a CDN (file: static/vendor/).
# The setting name has no MODELTRANSLATION_ prefix: that is what modeltranslation reads.
JQUERY_UI_URL = "vendor/jquery-ui/jquery-ui.min.js"
LOCALE_PATHS = [BASE_DIR / "locale"]
USE_I18N = True
TIME_ZONE = "Europe/Belgrade"
USE_TZ = True

# --- Static and media --------------------------------------------------------
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
# 12 observation photos + a cover with a reserve (Django default is 100; keep it small).
DATA_UPLOAD_MAX_NUMBER_FILES = 20

STORAGES: dict[str, dict[str, object]] = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

# Single source of truth for the version: [project].version in pyproject.toml.
with (BASE_DIR / "pyproject.toml").open("rb") as _pyproject:
    APP_VERSION: str = tomllib.load(_pyproject)["project"]["version"]

# --- Public address and indexing ----------------------------------------------
# Origin of the public site, no trailing slash ("https://adrb.example"). Empty: absolute
# addresses (canonical, Open Graph, sitemap, RSS) are built from the request.
SITE_URL = env("SITE_URL", default="").strip()
if SITE_URL and not re.fullmatch(r"https?://[A-Za-z0-9.-]+(?::[0-9]+)?", SITE_URL):
    raise ImproperlyConfigured(
        "SITE_URL must be an origin like https://adrb.example (http or https, no path, "
        f"no trailing slash); got {SITE_URL!r}."
    )
# robots.txt closes the site to crawlers until this is true (the demo copies adrb.org texts).
SITE_ALLOW_INDEXING = env.bool("SITE_ALLOW_INDEXING", default=False)

# --- External sources --------------------------------------------------------
MARS_API_BASE_URL = env("MARS_API_BASE_URL", default="")
# Public address of the Mars API for links shown to visitors; empty: MARS_API_BASE_URL is used.
# Needed when refresh_mars talks to an internal address (the demo).
MARS_API_PUBLIC_URL = env("MARS_API_PUBLIC_URL", default="").strip()
# Hosts refresh_mars may download photo previews from (exact match, https only).
MARS_IMAGE_HOSTS: list[str] = [
    host.strip().lower()
    for host in env("MARS_IMAGE_HOSTS", default="mars.nasa.gov").split(",")
    if host.strip()
]
# Set to true only when MARS_API_BASE_URL is an internal address (the demo, ADR 0013). Never
# applies to photo previews or the forecast sources.
MARS_API_ALLOW_PRIVATE_ADDRESS: bool = env.bool("MARS_API_ALLOW_PRIVATE_ADDRESS", default=False)
# Demo content (photos of the demo set, `load_demo_media`): off by default; true only on the demo
# server, never on the production site.
DEMO_CONTENT_ENABLED: bool = env.bool("DEMO_CONTENT_ENABLED", default=False)
# Forecast sources (apps/sky). 7Timer: HTTPS verified, TLS check is on.
SEVENTIMER_BASE_URL = env("SEVENTIMER_BASE_URL", default="https://www.7timer.info")
OPEN_METEO_BASE_URL = env("OPEN_METEO_BASE_URL", default="https://api.open-meteo.com")

# Sky over Belgrade (apps/sky, ADR 0011). The ephemeris excerpt ships with the repository;
# a full DE440s file can be used instead through the environment variable.
SKYFIELD_EPHEMERIS_PATH = env.str(
    "SKYFIELD_EPHEMERIS_PATH",
    default=str(BASE_DIR / "apps" / "sky" / "data" / "de440s-excerpt.bsp"),
)
# Constants, not environment variables: tests override them.
SKY_DAYS_AHEAD = 60  # nights after the default one that can be chosen on the page
SKY_BACKFILL_PER_RUN = 14  # missing past nights filled by one daily refresh_sky run
SKY_BATCH_NIGHTS = 31  # nights per transaction in "refresh_sky --from"


def _checked_base_url(name: str, url: str) -> str:
    """A source base URL: http(s), a host, no userinfo, query or fragment (like SITE_URL)."""
    parts = urlsplit(url)
    if (
        parts.scheme not in ("http", "https")
        or not parts.hostname
        or "@" in parts.netloc
        or parts.query
        or parts.fragment
    ):
        raise ImproperlyConfigured(
            f"{name} must be an http(s) URL without credentials, query or fragment; got {url!r}."
        )
    if parts.scheme == "http":
        logging.getLogger(__name__).warning("%s uses plain http: %s", name, url)
    return url


SEVENTIMER_BASE_URL = _checked_base_url("SEVENTIMER_BASE_URL", SEVENTIMER_BASE_URL)
OPEN_METEO_BASE_URL = _checked_base_url("OPEN_METEO_BASE_URL", OPEN_METEO_BASE_URL)
if MARS_API_BASE_URL:
    MARS_API_BASE_URL = _checked_base_url("MARS_API_BASE_URL", MARS_API_BASE_URL)
if MARS_API_PUBLIC_URL:
    MARS_API_PUBLIC_URL = _checked_base_url("MARS_API_PUBLIC_URL", MARS_API_PUBLIC_URL)
_HOST_NAME_RE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?")
if not MARS_IMAGE_HOSTS or not all(_HOST_NAME_RE.fullmatch(host) for host in MARS_IMAGE_HOSTS):
    raise ImproperlyConfigured(
        "MARS_IMAGE_HOSTS must be a non-empty comma-separated list of host names "
        f"(no scheme, port or wildcard); got {MARS_IMAGE_HOSTS!r}."
    )

# --- Security headers ----------------------------------------------------------
# Permissions-Policy (no Django setting exists): every feature listed is denied for everyone.
PERMISSIONS_POLICY: dict[str, list[str]] = {
    feature: []
    for feature in (
        "accelerometer",
        "browsing-topics",
        "camera",
        "display-capture",
        "geolocation",
        "gyroscope",
        "hid",
        "magnetometer",
        "microphone",
        "midi",
        "payment",
        "screen-wake-lock",
        "serial",
        "usb",
        "xr-spatial-tracking",
    )
}
# CSP of the public site: blocking. /admin/ gets its own policy (ADMIN_CSP*, ADR 0015); /media/
# gets MEDIA_CSP. Rollback to Report-Only is a swap of the two values:
# SECURE_CSP = {}, SECURE_CSP_REPORT_ONLY = <the dict below>.
SECURE_CSP: dict[str, Any] = {
    "default-src": [CSP.SELF],
    "script-src": [CSP.SELF],
    "style-src": [CSP.SELF],
    "img-src": [CSP.SELF],
    "font-src": [CSP.SELF],
    "connect-src": [CSP.SELF],
    "object-src": [CSP.NONE],
    "base-uri": [CSP.NONE],
    "form-action": [CSP.SELF],
    "frame-ancestors": [CSP.NONE],
}
SECURE_CSP_REPORT_ONLY: dict[str, Any] = {}
# CSP of /admin/ (ADR 0015). 'unsafe-eval' is for Alpine/htmx, style 'unsafe-inline' for inline
# <style> and style attributes; CSP.NONCE is for the importmap of the rich-text editor
# (CSPNonceMediaMixin). Step B: blocking. Rollback to step A (Report-Only) is a swap of the two
# values: ADMIN_CSP = {}, ADMIN_CSP_REPORT_ONLY = <the dict below>.
ADMIN_CSP: dict[str, Any] = {
    "default-src": [CSP.SELF],
    "script-src": [CSP.SELF, CSP.UNSAFE_EVAL, CSP.NONCE],
    "style-src": [CSP.SELF, CSP.UNSAFE_INLINE],
    "img-src": [CSP.SELF],
    "font-src": [CSP.SELF],
    "connect-src": [CSP.SELF],
    "frame-src": [CSP.SELF],
    "frame-ancestors": [CSP.SELF],
    "form-action": [CSP.SELF],
    "object-src": [CSP.NONE],
    "base-uri": [CSP.NONE],
}
ADMIN_CSP_REPORT_ONLY: dict[str, Any] = {}
# Uploaded files are data, never pages: no script, no framing, sandboxed if opened directly.
MEDIA_CSP: dict[str, Any] = {"default-src": [CSP.NONE], "sandbox": True}

# --- E-mail ------------------------------------------------------------------
# Django 6.1+: MAILERS replaces the legacy EMAIL_* settings. Dev uses Mailpit on 1025.
MAILERS = {
    "default": {
        "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "OPTIONS": {
            "host": env("EMAIL_HOST", default="localhost"),
            "port": env.int("EMAIL_PORT", default=1025),
            "username": env("EMAIL_HOST_USER", default=""),
            "password": env("EMAIL_HOST_PASSWORD", default=""),
            "use_tls": env.bool("EMAIL_USE_TLS", default=False),
        },
    }
}
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="ADRB <noreply@adrb.org>")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", default="INFO")},
}

# Admin: Unfold theme. The admin CSS (tabs, editor, 360 px fix) is attached through STYLES; the
# callable resolves the URL at request time. SITE_TITLE is required (the login <title> shows
# "None" without it). The theme follows the system with Unfold's own switcher (no THEME key).
LOGIN_REDIRECT_URL = "admin:index"
UNFOLD = {
    "SITE_TITLE": _("ADRB administration"),
    "SITE_HEADER": _("ADRB administration"),
    "STYLES": [lambda request: static("css/admin.css")],
    # Red label in the header when a data source needs attention (stage 9).
    "ENVIRONMENT": "apps.core.monitoring.admin_environment",
}
