"""Shared HTTP layer of the forecast clients: timeouts, retries, size limit, error classes.

No ``httpx`` exception leaves this module. Retries happen only for 500/502/503/504, timeouts and
connection errors (up to ``max_attempts`` in total); everything else fails at once.
"""

from __future__ import annotations

import json
import logging
import time
from types import TracebackType
from typing import Self

import httpx
from tenacity import (
    RetryCallState,
    Retrying,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from apps.core.outbound import BlockedAddressError, check_content_encoding, make_source_http_client

logger = logging.getLogger(__name__)

RETRYABLE_STATUSES = frozenset({500, 502, 503, 504})
DEFAULT_MAX_BYTES = 2_000_000
READ_DEADLINE_SECONDS = 60.0


class SourceError(Exception):
    """Base class: ``status`` is the HTTP status (None if there was no response)."""

    def __init__(self, message: str, *, status: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status = status


class SourceUnavailable(SourceError):
    """500/502/503/504, timeout or connection error after all attempts; other 5xx at once."""

    # Internal: whether the retry loop may try again after this failure.
    retryable: bool = False


class SourceRateLimited(SourceError):
    """429; ``retry_after`` is whole seconds from Retry-After, if given and numeric."""

    def __init__(
        self, message: str, *, status: int | None = None, retry_after: int | None = None
    ) -> None:
        super().__init__(message, status=status)
        self.retry_after = retry_after


class SourceRequestError(SourceError):
    """Other 4xx and 3xx, or a broken base URL: retrying would not help."""

    def __init__(
        self, message: str, *, status: int | None = None, reason: str | None = None
    ) -> None:
        super().__init__(message, status=status)
        self.reason = reason


class SourceFormatError(SourceError):
    """A response that does not match the expected format (or is too large, or not JSON)."""


def _is_retryable(exc: BaseException) -> bool:
    return isinstance(exc, SourceUnavailable) and exc.retryable


def _retry_after(response: httpx.Response) -> int | None:
    value = response.headers.get("Retry-After", "").strip()
    return int(value) if value.isascii() and value.isdigit() else None


class BaseSourceClient:
    """Synchronous JSON-over-HTTP client with the policy above. Subclasses set ``name``."""

    name = "source"

    def __init__(
        self,
        base_url: str,
        *,
        user_agent: str = "adrb-site",
        timeout: float = 10.0,
        connect_timeout: float = 5.0,
        max_attempts: int = 3,
        backoff_seconds: float = 5.0,
        max_bytes: int = DEFAULT_MAX_BYTES,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._max_attempts = max_attempts
        self._backoff_seconds = backoff_seconds
        self._max_bytes = max_bytes
        self._http = make_source_http_client(
            headers={"User-Agent": user_agent, "Accept": "application/json"},
            timeout=httpx.Timeout(timeout, connect=connect_timeout),
        )

    def _error_reason(self, body: object) -> str | None:
        """Hook: extract a human reason from an error body (the format is source-specific)."""
        return None

    def _get_json(self, path: str, params: dict[str, str]) -> object:
        """GET and return the decoded JSON of a 200; raise ``SourceError`` otherwise."""
        retrying = Retrying(
            retry=retry_if_exception(_is_retryable),
            stop=stop_after_attempt(self._max_attempts),
            # Pause after failed attempt n: backoff * 2 ** (n - 1).
            wait=wait_exponential(multiplier=self._backoff_seconds, exp_base=2),
            before_sleep=self._log_retry,
            reraise=True,
        )
        return retrying(self._get_json_once, path, params)

    def _log_retry(self, state: RetryCallState) -> None:
        outcome = state.outcome
        error = outcome.exception() if outcome is not None else None
        logger.warning("%s attempt %d failed, retrying: %s", self.name, state.attempt_number, error)

    def _read_body(self, response: httpx.Response) -> bytes:
        declared = response.headers.get("Content-Length", "")
        if declared.isascii() and declared.isdigit() and int(declared) > self._max_bytes:
            raise SourceFormatError(
                f"{self.name} response is larger than {self._max_bytes} bytes",
                status=response.status_code,
            )
        chunks: list[bytes] = []
        size = 0
        deadline = time.monotonic() + READ_DEADLINE_SECONDS
        for chunk in response.iter_bytes():
            if time.monotonic() > deadline:
                error = SourceUnavailable(
                    f"{self.name} response is too slow (over {READ_DEADLINE_SECONDS:.0f} s)"
                )
                error.retryable = True
                raise error
            size += len(chunk)
            if size > self._max_bytes:
                raise SourceFormatError(
                    f"{self.name} response is larger than {self._max_bytes} bytes",
                    status=response.status_code,
                )
            chunks.append(chunk)
        return b"".join(chunks)

    def _get_json_once(self, path: str, params: dict[str, str]) -> object:
        try:
            with self._http.stream("GET", f"{self._base_url}{path}", params=params) as response:
                status = response.status_code
                encoding = check_content_encoding(response)
                if encoding is not None:
                    raise SourceFormatError(
                        f"{self.name} response has Content-Encoding {encoding}", status=status
                    )
                body = self._read_body(response)
                retry_after = _retry_after(response)
        except BlockedAddressError as exc:
            raise SourceRequestError(f"{self.name} {exc}", reason="blocked_address") from exc
        except (httpx.UnsupportedProtocol, httpx.InvalidURL) as exc:
            # A broken base URL is a configuration error; retrying cannot help.
            raise SourceRequestError(f"{self.name} URL is invalid: {exc}") from exc
        except httpx.DecodingError as exc:
            raise SourceFormatError(f"{self.name} response body is corrupted: {exc}") from exc
        except httpx.TransportError as exc:
            error = SourceUnavailable(f"{self.name} request failed: {exc!r}")
            error.retryable = True
            raise error from exc
        except httpx.HTTPError as exc:
            raise SourceRequestError(f"{self.name} request failed: {exc!r}") from exc

        if status == 200:
            try:
                return json.loads(body)
            except ValueError:
                raise SourceFormatError(
                    f"{self.name} response body is not JSON", status=status
                ) from None

        message = f"{self.name} returned HTTP {status}"
        if 500 <= status < 600:
            error = SourceUnavailable(message, status=status)
            # Only these statuses may be transient; e.g. 501 or 505 will not get better.
            error.retryable = status in RETRYABLE_STATUSES
            raise error
        if status == 429:
            raise SourceRateLimited(message, status=status, retry_after=retry_after)
        if 300 <= status < 500:
            reason = self._reason_from_body(body)
            if reason:
                message = f"{message}: {reason}"
            raise SourceRequestError(message, status=status, reason=reason)
        # Unexpected 1xx or 2xx other than 200: not what we expect, no retry.
        raise SourceFormatError(message, status=status)

    def _reason_from_body(self, body: bytes) -> str | None:
        try:
            decoded = json.loads(body)
        except ValueError:
            return None
        reason = self._error_reason(decoded)
        return reason[:200] if reason else None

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
