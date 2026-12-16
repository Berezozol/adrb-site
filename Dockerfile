# syntax=docker/dockerfile:1
# Build context is the repository root. Targets: dev, prod.

# supercronic is downloaded in a throwaway stage so curl stays out of the final images.
# tag 3.13-slim, digest of 2026-12-15
FROM python:3.15-slim@sha256:b70a7fb3e60ceaf202ec9643be7d05cfddd334840ec58c54cda64242d743e41d AS supercronic
ARG SUPERCRONIC_VERSION=v0.2.51
ARG TARGETARCH
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*
# sha1 values come from the GitHub release page of the pinned version.
RUN set -eu; \
    case "${TARGETARCH:-amd64}" in \
      amd64) SHA1=1692066e350a88ff4d7d6474fe3c7a6c41ec5e89 ;; \
      arm64) SHA1=9d4c2000493215a1898502b2fc2dada3e8ea8c7a ;; \
      *) echo "unsupported arch: ${TARGETARCH}" >&2; exit 1 ;; \
    esac; \
    curl -fsSL -o /supercronic \
      "https://github.com/aptible/supercronic/releases/download/${SUPERCRONIC_VERSION}/supercronic-linux-${TARGETARCH:-amd64}"; \
    echo "${SHA1}  /supercronic" | sha1sum -c -; \
    chmod +x /supercronic

# tag 3.13-slim, digest of 2026-12-15
FROM python:3.15-slim@sha256:b70a7fb3e60ceaf202ec9643be7d05cfddd334840ec58c54cda64242d743e41d AS base
# tag 0.13.9, digest of 2026-12-15
COPY --from=ghcr.io/astral-sh/uv:0.13.9@sha256:d3b601f0c7b118bc1753febf7c41cc80981df678445e0254284eecf84db79a7d /uv /uvx /bin/
COPY --from=supercronic /supercronic /usr/local/bin/supercronic
ENV UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
WORKDIR /app

# gettext is needed for compilemessages.
RUN apt-get update \
    && apt-get install -y --no-install-recommends gettext \
    && rm -rf /var/lib/apt/lists/*

# Skyfield ephemeris: an excerpt of JPL DE440s ships in apps/sky/data (ADR 0011);
# nothing is downloaded at build time or at runtime.

# ---------- dev ----------
FROM base AS dev
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
# libatomic1 is required by the Playwright node driver before the browser install.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 \
    && rm -rf /var/lib/apt/lists/*
RUN python -m playwright install --with-deps chromium
COPY . .
EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

# ---------- prod ----------
FROM base AS prod
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY . .
# Build-only dummy values; none is used at runtime. config.settings.prod refuses to load
# without an https SITE_URL whose host is in ALLOWED_HOSTS and https CSRF_TRUSTED_ORIGINS.
RUN export DJANGO_SETTINGS_MODULE=config.settings.prod \
        DJANGO_SECRET_KEY=build-only-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx \
        DATABASE_URL=sqlite:////tmp/build.sqlite3 \
        SITE_URL=https://build.invalid \
        DJANGO_ALLOWED_HOSTS=build.invalid \
        DJANGO_CSRF_TRUSTED_ORIGINS=https://build.invalid \
    && python manage.py collectstatic --noinput \
    && python manage.py compilemessages
RUN useradd --system --uid 10001 --home-dir /app --shell /usr/sbin/nologin app \
    && mkdir -p /app/media \
    && chown -R app:app /app/media /app/staticfiles
USER app
ENV DJANGO_SETTINGS_MODULE=config.settings.prod
EXPOSE 8000
# Keep in step with docker-compose.yml: 3 sync workers; one 49 MP photo upload takes up to
# ~450 MB per worker, which is what mem_limit of web (1536m) is sized for. Change both together.
CMD ["gunicorn", "config.wsgi:application", "-b", "0.0.0.0:8000", "--workers", "3", "--access-logfile", "-"]
