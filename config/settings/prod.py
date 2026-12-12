from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403
from .base import STORAGES, env
from .validation import validate_production_settings

DEBUG = False

# No default: production must get a real secret from the environment.
SECRET_KEY = env("DJANGO_SECRET_KEY")
_KNOWN_PLACEHOLDERS = {"change-me-to-a-long-random-string", "dev-insecure-change-me"}
if len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 5 or SECRET_KEY in _KNOWN_PLACEHOLDERS:
    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY must be a random string of at least 50 characters "
        "with at least 5 unique characters, and not a placeholder from .env.example."
    )

STORAGES["staticfiles"] = {
    "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
}

# TLS is terminated by the reverse proxy.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env.bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
SECURE_REDIRECT_EXEMPT = [r"^health$"]
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = env.int("DJANGO_HSTS_SECONDS", default=0)  # enable after checking HTTPS
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

# Last: refuses to start with an unsafe SITE_URL, ALLOWED_HOSTS or CSRF_TRUSTED_ORIGINS.
validate_production_settings(
    debug=DEBUG,
    site_url=SITE_URL,  # noqa: F405
    allowed_hosts=ALLOWED_HOSTS,  # noqa: F405
    csrf_trusted_origins=CSRF_TRUSTED_ORIGINS,  # noqa: F405
)
