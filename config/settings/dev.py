import warnings

from .base import *  # noqa: F403

DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]

# STATIC_ROOT is only created by collectstatic (prod); WhiteNoise warns about it otherwise.
warnings.filterwarnings("ignore", message="No directory at", category=UserWarning)
