"""Test settings: independent of the local .env; only DATABASE_URL comes from the environment."""

import os
import warnings

from .base import *  # noqa: F403

# Parallel runs of different roles can use separate test databases: TEST_DB_NAME=test_adrb_qa.
DATABASES["default"]["TEST"] = {"NAME": os.environ.get("TEST_DB_NAME") or None}  # noqa: F405

SECRET_KEY = "test-secret-key-not-for-production"
DEBUG = False
ALLOWED_HOSTS = ["*"]
CSRF_TRUSTED_ORIGINS = []
MARS_API_BASE_URL = "https://mars-api.test"
MARS_API_PUBLIC_URL = ""
MARS_API_ALLOW_PRIVATE_ADDRESS = False
MARS_IMAGE_HOSTS = ["mars.nasa.gov"]
SEVENTIMER_BASE_URL = "https://www.7timer.info"
OPEN_METEO_BASE_URL = "https://api.open-meteo.com"
DEFAULT_FROM_EMAIL = "ADRB <noreply@adrb.test>"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
WHITENOISE_AUTOREFRESH = True
warnings.filterwarnings("ignore", message="No directory at", category=UserWarning)
