"""Client for the Mars API (the author's own service); the contract is docs/MARS-API.md.

This module is the only place that knows the wire format of the Mars API.
"""

from __future__ import annotations

import json
import logging
import re
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from types import TracebackType
from typing import Any, Self

import httpx
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from tenacity import (
    RetryCallState,
    Retrying,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from apps.core.outbound import BlockedAddressError, check_content_encoding, make_source_http_client

logger = logging.getLogger(__name__)

ROVERS: tuple[str, ...] = ("perseverance", "curiosity")
DEFAULT_PER_PAGE = 50
# A response body larger than this is a contract violation (the real one is about 60 KB).
MAX_RESPONSE_BYTES = 2_000_000
# Total time of one attempt (headers and body together); httpx timeouts are per read.
ATTEMPT_DEADLINE_SECONDS = 60.0
_MAX_PER_PAGE = 100
_RETRYABLE_STATUSES = frozenset({500, 502, 503, 504})
_EARTH_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
# Extended ISO 8601 only (the basic form such as 20261107T101500Z is rejected).
_TAKEN_AT_RE = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}")


# --- Result types ------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class MarsApiCamera:
    code: str
    name: str


@dataclass(frozen=True, slots=True)
class MarsApiImages:
    small: str | None
    medium: str | None
    large: str | None
    full: str


@dataclass(frozen=True, slots=True)
class MarsApiPhoto:
    id: int
    rover: str
    sol: int
    earth_date: date
    taken_at: datetime  # aware, UTC
    camera: MarsApiCamera
    sample_type: str
    title: str | None
    img_src: str
    images: MarsApiImages
    credit: str | None
    source_link: str | None
    width: int | None
    height: int | None


@dataclass(frozen=True, slots=True)
class MarsApiPhotoPage:
    items: tuple[MarsApiPhoto, ...]
    page: int
    per_page: int
    total: int


# --- Errors ------------------------------------------------------------------


class MarsApiError(Exception):
    """Base class: status is the HTTP status (None if there was no response)."""

    def __init__(self, message: str, *, status: int | None = None, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code


class MarsApiUnavailable(MarsApiError):
    """500/502/503/504, timeout or connection error after all attempts; other 5xx at once."""

    # Internal: whether the retry loop may try again after this failure.
    retryable: bool = False


class MarsApiRateLimited(MarsApiError):
    """429; retry_after is whole seconds from Retry-After, if given and numeric."""

    def __init__(
        self,
        message: str,
        *,
        status: int | None = None,
        code: str | None = None,
        retry_after: int | None = None,
    ) -> None:
        super().__init__(message, status=status, code=code)
        self.retry_after = retry_after


class MarsApiRequestError(MarsApiError):
    """Other 4xx and 3xx: retrying would not help."""


class MarsApiContractError(MarsApiError):
    """A response the contract does not describe: a 200 that does not match
    docs/MARS-API.md, a corrupted body, or an unexpected 1xx/2xx."""


# --- Parsing -----------------------------------------------------------------


def _contract(message: str) -> MarsApiContractError:
    return MarsApiContractError(message, status=200)


def _mapping(value: object, where: str) -> Mapping[str, Any]:
    if not isinstance(value, dict):
        raise _contract(f"{where}: expected an object")
    return value


def _field(obj: Mapping[str, Any], key: str, where: str) -> Any:
    if key not in obj:
        raise _contract(f"{where}: missing key {key!r}")
    return obj[key]


def _int(value: object, where: str, *, minimum: int) -> int:
    # bool is a subclass of int, but is never a valid number here.
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise _contract(f"{where}: expected an integer >= {minimum}")
    return value


def _str(value: object, where: str) -> str:
    if not isinstance(value, str):
        raise _contract(f"{where}: expected a string")
    return value


def _opt_str(value: object, where: str) -> str | None:
    return None if value is None else _str(value, where)


def _parse_taken_at(value: object, where: str) -> datetime:
    text = _str(value, where)
    try:
        if not _TAKEN_AT_RE.match(text):
            raise ValueError(text)
        parsed = datetime.fromisoformat(text)
    except ValueError:
        raise _contract(f"{where}: not an ISO 8601 datetime") from None
    if parsed.tzinfo is None:
        raise _contract(f"{where}: datetime has no time zone")
    return parsed.astimezone(UTC)


def _parse_earth_date(value: object, where: str) -> date:
    text = _str(value, where)
    try:
        if not _EARTH_DATE_RE.fullmatch(text):
            raise ValueError(text)
        return date.fromisoformat(text)
    except ValueError:
        raise _contract(f"{where}: not a YYYY-MM-DD date") from None


def _parse_photo(raw: object, index: int) -> MarsApiPhoto:
    where = f"items[{index}]"
    obj = _mapping(raw, where)

    camera = _mapping(_field(obj, "camera", where), f"{where}.camera")
    images = _mapping(_field(obj, "images", where), f"{where}.images")
    source = _mapping(_field(obj, "source", where), f"{where}.source")

    width_raw = _field(obj, "width", where)
    height_raw = _field(obj, "height", where)
    width: int | None
    height: int | None
    if width_raw is None and height_raw is None:
        width = height = None
    elif width_raw is None or height_raw is None:
        raise _contract(f"{where}: width and height must be both set or both null")
    else:
        width = _int(width_raw, f"{where}.width", minimum=1)
        height = _int(height_raw, f"{where}.height", minimum=1)

    return MarsApiPhoto(
        id=_int(_field(obj, "id", where), f"{where}.id", minimum=1),
        rover=_str(_field(obj, "rover", where), f"{where}.rover"),
        sol=_int(_field(obj, "sol", where), f"{where}.sol", minimum=0),
        earth_date=_parse_earth_date(_field(obj, "earth_date", where), f"{where}.earth_date"),
        taken_at=_parse_taken_at(_field(obj, "taken_at", where), f"{where}.taken_at"),
        camera=MarsApiCamera(
            code=_str(_field(camera, "code", f"{where}.camera"), f"{where}.camera.code"),
            name=_str(_field(camera, "name", f"{where}.camera"), f"{where}.camera.name"),
        ),
        sample_type=_str(_field(obj, "sample_type", where), f"{where}.sample_type"),
        title=_opt_str(_field(obj, "title", where), f"{where}.title"),
        img_src=_str(_field(obj, "img_src", where), f"{where}.img_src"),
        images=MarsApiImages(
            small=_opt_str(_field(images, "small", f"{where}.images"), f"{where}.images.small"),
            medium=_opt_str(_field(images, "medium", f"{where}.images"), f"{where}.images.medium"),
            large=_opt_str(_field(images, "large", f"{where}.images"), f"{where}.images.large"),
            full=_str(_field(images, "full", f"{where}.images"), f"{where}.images.full"),
        ),
        credit=_opt_str(_field(obj, "credit", where), f"{where}.credit"),
        source_link=_opt_str(_field(source, "link", f"{where}.source"), f"{where}.source.link"),
        width=width,
        height=height,
    )


def _parse_page(payload: object) -> MarsApiPhotoPage:
    body = _mapping(payload, "response")
    items = _field(body, "items", "response")
    if not isinstance(items, list):
        raise _contract("response.items: expected a list")
    return MarsApiPhotoPage(
        items=tuple(_parse_photo(raw, i) for i, raw in enumerate(items)),
        page=_int(_field(body, "page", "response"), "response.page", minimum=1),
        per_page=_int(_field(body, "per_page", "response"), "response.per_page", minimum=1),
        total=_int(_field(body, "total", "response"), "response.total", minimum=0),
    )


def _error_code(raw: bytes) -> str | None:
    """Take error.code from a {"error": {"code": ...}} body; None if the body is not that."""
    try:
        body = json.loads(raw)
    except ValueError:
        return None
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, dict) and isinstance(error.get("code"), str):
            return str(error["code"])
    return None


def photo_page_url(base_url: str, photo_id: int) -> str:
    """Address of the photo page in the Mars API: ``<base>/photos/<id>``."""
    return f"{base_url.rstrip('/')}/photos/{photo_id}"


def _too_slow() -> MarsApiUnavailable:
    error = MarsApiUnavailable(
        f"Mars API response is too slow (over {ATTEMPT_DEADLINE_SECONDS:.0f} s)"
    )
    error.retryable = True
    return error


def _read_limited(response: httpx.Response, clock: Callable[[], float], deadline: float) -> bytes:
    """Read the body of a response, refusing more than MAX_RESPONSE_BYTES or too slow a read."""
    declared = response.headers.get("Content-Length", "")
    if declared.isascii() and declared.isdigit() and int(declared) > MAX_RESPONSE_BYTES:
        raise MarsApiContractError(
            f"response is larger than {MAX_RESPONSE_BYTES} bytes", status=response.status_code
        )
    chunks: list[bytes] = []
    size = 0
    for chunk in response.iter_bytes():
        size += len(chunk)
        if size > MAX_RESPONSE_BYTES:
            raise MarsApiContractError(
                f"response is larger than {MAX_RESPONSE_BYTES} bytes", status=response.status_code
            )
        if clock() >= deadline:
            raise _too_slow()
        chunks.append(chunk)
    return b"".join(chunks)


def _retry_after(response: httpx.Response) -> int | None:
    value = response.headers.get("Retry-After", "").strip()
    return int(value) if value.isascii() and value.isdigit() else None


def _is_retryable(exc: BaseException) -> bool:
    return isinstance(exc, MarsApiUnavailable) and exc.retryable


# --- Client ------------------------------------------------------------------


class MarsApiClient:
    """Synchronous Mars API client. Use as a context manager or call close()."""

    def __init__(
        self,
        base_url: str,
        *,
        user_agent: str = "adrb-site",
        timeout: float = 10.0,
        connect_timeout: float = 5.0,
        max_attempts: int = 3,
        backoff_seconds: float = 2.0,
        clock: Callable[[], float] = time.monotonic,
        deadline: float = ATTEMPT_DEADLINE_SECONDS,
        public_only: bool = True,
    ) -> None:
        self._clock = clock
        self._attempt_deadline = deadline
        self._timeout = timeout
        self._connect_timeout = connect_timeout
        self._base_url = base_url.rstrip("/")
        self._max_attempts = max_attempts
        self._backoff_seconds = backoff_seconds
        self._http = make_source_http_client(
            headers={"User-Agent": user_agent, "Accept": "application/json"},
            timeout=httpx.Timeout(timeout, connect=connect_timeout),
            public_only=public_only,
        )

    @classmethod
    def from_settings(cls) -> MarsApiClient:
        if not settings.MARS_API_BASE_URL:
            raise ImproperlyConfigured("MARS_API_BASE_URL is not set")
        return cls(
            settings.MARS_API_BASE_URL,
            user_agent=f"adrb-site/{settings.APP_VERSION}",
            public_only=not settings.MARS_API_ALLOW_PRIVATE_ADDRESS,
        )

    def recent_full_photos(
        self, rover: str, *, per_page: int = DEFAULT_PER_PAGE
    ) -> MarsApiPhotoPage:
        """Newest full-frame photos of a rover: the first page, newest first."""
        if rover not in ROVERS:
            raise ValueError(f"unknown rover {rover!r}; expected one of {ROVERS}")
        if isinstance(per_page, bool) or not 1 <= per_page <= _MAX_PER_PAGE:
            raise ValueError(f"per_page must be between 1 and {_MAX_PER_PAGE}")
        payload = self._get_json(
            f"/api/v2/rovers/{rover}/photos", {"sample_type": "full", "per_page": per_page}
        )
        return _parse_page(payload)

    def photo_page_url(self, photo_id: int) -> str:
        return photo_page_url(self._base_url, photo_id)

    def _get_json(self, path: str, params: dict[str, str | int]) -> object:
        """GET; returns decoded JSON of a 200, raises MarsApiError otherwise.

        Only 500/502/503/504, timeouts and other transport errors are retried (up to
        max_attempts in total); everything else fails at once. No raw httpx error escapes.
        """
        retrying = Retrying(
            retry=retry_if_exception(_is_retryable),
            stop=stop_after_attempt(self._max_attempts),
            # Pause after failed attempt n (before attempt n + 1): backoff * 2 ** (n - 1).
            wait=wait_exponential(multiplier=self._backoff_seconds, exp_base=2),
            before_sleep=self._log_retry,
            reraise=True,
        )
        return retrying(self._get_json_once, path, params)

    @staticmethod
    def _log_retry(state: RetryCallState) -> None:
        outcome = state.outcome
        error = outcome.exception() if outcome is not None else None
        logger.warning("Mars API attempt %d failed, retrying: %s", state.attempt_number, error)

    def _get_json_once(self, path: str, params: dict[str, str | int]) -> object:
        deadline = self._clock() + self._attempt_deadline
        timeout = httpx.Timeout(
            min(self._timeout, self._attempt_deadline),
            connect=min(self._connect_timeout, self._attempt_deadline),
        )
        try:
            with self._http.stream(
                "GET", f"{self._base_url}{path}", params=params, timeout=timeout
            ) as response:
                status = response.status_code
                if self._clock() >= deadline:
                    raise _too_slow()
                encoding = check_content_encoding(response)
                if encoding is not None:
                    raise MarsApiContractError(
                        f"response has Content-Encoding {encoding}", status=status
                    )
                body = _read_limited(response, self._clock, deadline)
                retry_after = _retry_after(response)
        except BlockedAddressError as exc:
            raise MarsApiRequestError(str(exc), code="blocked_address") from exc
        except (httpx.UnsupportedProtocol, httpx.InvalidURL) as exc:
            # A broken base URL is a configuration error; retrying cannot help.
            raise MarsApiRequestError(f"Mars API URL is invalid: {exc}") from exc
        except httpx.DecodingError as exc:
            raise _contract(f"response body is corrupted: {exc}") from exc
        except httpx.TransportError as exc:
            error = MarsApiUnavailable(f"Mars API request failed: {exc!r}")
            error.retryable = True
            raise error from exc
        except httpx.HTTPError as exc:
            raise MarsApiRequestError(f"Mars API request failed: {exc!r}") from exc

        if status == 200:
            try:
                return json.loads(body)
            except ValueError:
                raise _contract("response body is not JSON") from None

        code = _error_code(body)
        message = f"Mars API returned HTTP {status}" + (f" ({code})" if code else "")
        if 500 <= status < 600:
            error = MarsApiUnavailable(message, status=status, code=code)
            # Only these statuses may be transient; e.g. 501 or 505 will not get better.
            error.retryable = status in _RETRYABLE_STATUSES
            raise error
        if status == 429:
            raise MarsApiRateLimited(message, status=status, code=code, retry_after=retry_after)
        if 300 <= status < 500:
            raise MarsApiRequestError(message, status=status, code=code)
        # Unexpected 1xx or 2xx other than 200: not what the contract describes, no retry.
        raise MarsApiContractError(message, status=status, code=code)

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
