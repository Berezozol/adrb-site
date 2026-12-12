"""Downloader of photo previews from the hosts allowed by ``MARS_IMAGE_HOSTS``.

The addresses come from foreign data, so every request (and every redirect step) is checked:
``https`` only, port 443, the host must be in the allowed list (exact match, no subdomains).
The body is read as a stream and cut off at ``max_bytes``. No retries: the next run tries again.
No ``httpx`` exception leaves this module; the only error class is ``MarsImageError``.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Collection
from types import TracebackType
from typing import Self
from urllib.parse import urljoin, urlsplit

import httpx
from django.conf import settings

from apps.core.outbound import BlockedAddressError, check_content_encoding, make_source_http_client

PREVIEW_MAX_BYTES = 10_000_000
# Total time for one image: all redirect steps and the body together (httpx timeouts are per read).
PREVIEW_DEADLINE_SECONDS = 30.0
_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})


class MarsImageError(Exception):
    """A preview could not be downloaded or made; ``status`` is the HTTP status, if any."""

    def __init__(self, message: str, *, status: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status = status


class ImageDownloader:
    """Synchronous, size-limited, host-restricted downloader. Use as a context manager."""

    def __init__(
        self,
        allowed_hosts: Collection[str],
        *,
        user_agent: str = "adrb-site",
        timeout: float = 15.0,
        connect_timeout: float = 5.0,
        max_bytes: int = PREVIEW_MAX_BYTES,
        max_redirects: int = 3,
        clock: Callable[[], float] = time.monotonic,
        deadline: float = PREVIEW_DEADLINE_SECONDS,
    ) -> None:
        self._clock = clock
        self._deadline = deadline
        self._timeout = timeout
        self._connect_timeout = connect_timeout
        self._allowed_hosts = frozenset(host.strip().lower() for host in allowed_hosts)
        self._max_bytes = max_bytes
        self._max_redirects = max_redirects
        self._http = make_source_http_client(
            headers={"User-Agent": user_agent, "Accept": "image/jpeg,image/png"},
            timeout=httpx.Timeout(timeout, connect=connect_timeout),
        )

    @classmethod
    def from_settings(cls) -> ImageDownloader:
        return cls(settings.MARS_IMAGE_HOSTS, user_agent=f"adrb-site/{settings.APP_VERSION}")

    def _check_url(self, url: str) -> None:
        """Raise ``MarsImageError`` unless the url may be requested."""
        try:
            parts = urlsplit(url)
            port = parts.port
        except ValueError:
            raise MarsImageError("image address is invalid") from None
        if parts.scheme != "https":
            raise MarsImageError("image address is not https")
        if parts.username is not None or parts.password is not None:
            raise MarsImageError("image address has credentials")
        if port not in (None, 443):
            raise MarsImageError("image address uses a port other than 443")
        host = (parts.hostname or "").lower()
        if host not in self._allowed_hosts:
            raise MarsImageError(f"image host {host!r} is not allowed")

    def fetch(self, url: str) -> bytes:
        """Download an image; raise ``MarsImageError`` on anything but a complete 200 body."""
        current = url
        deadline = self._clock() + self._deadline
        for redirects in range(self._max_redirects + 1):
            self._check_url(current)
            remaining = deadline - self._clock()
            if remaining <= 0:
                raise MarsImageError("image download is too slow")
            timeout = httpx.Timeout(
                min(self._timeout, remaining), connect=min(self._connect_timeout, remaining)
            )
            try:
                with self._http.stream("GET", current, timeout=timeout) as response:
                    status = response.status_code
                    if self._clock() >= deadline:
                        raise MarsImageError("image download is too slow", status=status)
                    if status in _REDIRECT_STATUSES:
                        location = response.headers.get("Location", "")
                        if not location:
                            raise MarsImageError("redirect without a location", status=status)
                        if redirects >= self._max_redirects:
                            raise MarsImageError("too many redirects", status=status)
                        current = urljoin(current, location)
                        continue
                    if status != 200:
                        raise MarsImageError(f"image host returned HTTP {status}", status=status)
                    encoding = check_content_encoding(response)
                    if encoding is not None:
                        raise MarsImageError(
                            f"image response has Content-Encoding {encoding}", status=status
                        )
                    return self._read_body(response, deadline)
            except MarsImageError:
                raise
            except BlockedAddressError as exc:
                raise MarsImageError("image host resolves to a non-public address") from exc
            except (httpx.HTTPError, httpx.InvalidURL) as exc:
                raise MarsImageError(f"image request failed: {type(exc).__name__}") from exc
        raise MarsImageError("too many redirects")  # pragma: no cover - the loop always returns

    def _read_body(self, response: httpx.Response, deadline: float) -> bytes:
        status = response.status_code
        declared = response.headers.get("Content-Length", "")
        if declared.isascii() and declared.isdigit() and int(declared) > self._max_bytes:
            raise MarsImageError(f"image is larger than {self._max_bytes} bytes", status=status)
        chunks: list[bytes] = []
        size = 0
        for chunk in response.iter_bytes():
            size += len(chunk)
            if size > self._max_bytes:
                raise MarsImageError(f"image is larger than {self._max_bytes} bytes", status=status)
            if self._clock() >= deadline:
                raise MarsImageError("image download is too slow", status=status)
            chunks.append(chunk)
        return b"".join(chunks)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()
