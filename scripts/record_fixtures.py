"""Record upstream fixtures for tests (run once, with the owner's approval).

Usage:
    MARS_API_LIVE_BASE_URL=https://... python scripts/record_fixtures.py mars-api
    python scripts/record_fixtures.py 7timer
    python scripts/record_fixtures.py open-meteo

Only `httpx` is used. Requests are sequential with a pause between them. Any unexpected
status aborts the run (no blind retries). Output goes to tests/fixtures/upstream/<source>/.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import ssl
import sys
import time
from pathlib import Path

import httpx

FIXTURES_ROOT = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "upstream"
USER_AGENT = "adrb-site/fixtures"
PAUSE_SECONDS = 1.0
LATEST_KEEP_ITEMS = 5

# (file name, path, query, expected status, keep at most N items or None)
MARS_API_REQUESTS: tuple[tuple[str, str, dict[str, str | int], int, int | None], ...] = (
    (
        "photos_full_perseverance.json",
        "/api/v2/rovers/perseverance/photos",
        {"sample_type": "full", "per_page": 50},
        200,
        None,
    ),
    (
        "photos_full_curiosity.json",
        "/api/v2/rovers/curiosity/photos",
        {"sample_type": "full", "per_page": 50},
        200,
        None,
    ),
    (
        "latest_full_perseverance.json",
        "/api/v2/rovers/perseverance/photos/latest",
        {"sample_type": "full", "per_page": 50},
        200,
        LATEST_KEEP_ITEMS,
    ),
    (
        "latest_full_curiosity.json",
        "/api/v2/rovers/curiosity/photos/latest",
        {"sample_type": "full", "per_page": 50},
        200,
        LATEST_KEEP_ITEMS,
    ),
    (
        "error_404_rover_not_found.json",
        "/api/v2/rovers/notarover/photos",
        {"sample_type": "full", "per_page": 1},
        404,
        None,
    ),
)


def record_mars_api() -> int:
    base = os.environ.get("MARS_API_LIVE_BASE_URL", "").strip().rstrip("/")
    if not base:
        print("error: MARS_API_LIVE_BASE_URL is not set", file=sys.stderr)
        return 2
    out_dir = FIXTURES_ROOT / "mars_api"
    out_dir.mkdir(parents=True, exist_ok=True)
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    with httpx.Client(base_url=base, headers=headers, timeout=15.0) as client:
        for index, (name, path, params, expected, keep) in enumerate(MARS_API_REQUESTS):
            if index:
                time.sleep(PAUSE_SECONDS)
            response = client.get(path, params=params)
            meta = {
                "file": name,
                "request": str(response.request.url).replace(base, ""),
                "status": response.status_code,
                "content-type": response.headers.get("content-type"),
                "etag": response.headers.get("etag"),
                "x-ratelimit": {
                    k: v for k, v in response.headers.items() if k.lower().startswith("x-ratelimit")
                },
            }
            print(json.dumps(meta, ensure_ascii=False))
            if response.status_code != expected:
                print(f"error: expected {expected} for {name}, stopping", file=sys.stderr)
                return 1
            body = response.json()
            if keep is not None:
                body["items"] = body["items"][:keep]
            (out_dir / name).write_text(
                json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
    return 0


# --- 7Timer and Open-Meteo (stage 4) --------------------------------------------------------------
# Coordinates of the observatory (Kalemegdan); the same values as the SiteSettings defaults.
LAT = "44.8233"
LON = "20.4503"
FORECAST_PAUSE_SECONDS = 2.0
SEVENTIMER_HTTP = "http://www.7timer.info"
SEVENTIMER_HTTPS = "https://www.7timer.info"
SEVENTIMER_PATH = "/bin/astro.php"
SEVENTIMER_PARAMS = {
    "lon": LON,
    "lat": LAT,
    "ac": "0",
    "unit": "metric",
    "output": "json",
    "tzshift": "0",
}
SEVENTIMER_ATTEMPTS = 3  # the request plus up to 2 retries, and only after a timeout
OPEN_METEO_BASE = "https://api.open-meteo.com"
OPEN_METEO_PATH = "/v1/forecast"
OPEN_METEO_HOURLY = (
    "cloud_cover,cloud_cover_low,cloud_cover_mid,cloud_cover_high,precipitation,wind_speed_10m"
)
OPEN_METEO_PARAMS = {
    "latitude": LAT,
    "longitude": LON,
    "hourly": OPEN_METEO_HOURLY,
    "wind_speed_unit": "ms",
    "forecast_days": "3",
}


def _print_meta(name: str, response: httpx.Response, elapsed: float) -> None:
    meta = {
        "file": name,
        "request": str(response.request.url),
        "status": response.status_code,
        "content-type": response.headers.get("content-type"),
        "content-length": len(response.content),
        "elapsed-seconds": round(elapsed, 2),
    }
    print(json.dumps(meta, ensure_ascii=False))


def _client(timeout: httpx.Timeout) -> httpx.Client:
    # TLS verification stays on; redirects are not followed (the site's clients do the same).
    return httpx.Client(
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        timeout=timeout,
        follow_redirects=False,
    )


def _write_body(path: Path, response: httpx.Response) -> None:
    """Store the JSON body; indentation only keeps diffs readable, the data is untouched."""
    path.write_text(
        json.dumps(response.json(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def record_7timer() -> int:
    out_dir = FIXTURES_ROOT / "7timer"
    out_dir.mkdir(parents=True, exist_ok=True)
    name = "astro_kalemegdan.json"
    with _client(httpx.Timeout(30.0, connect=5.0)) as client:
        response = None
        for attempt in range(SEVENTIMER_ATTEMPTS):
            if attempt:
                time.sleep(FORECAST_PAUSE_SECONDS)
            started = time.monotonic()
            try:
                response = client.get(SEVENTIMER_HTTP + SEVENTIMER_PATH, params=SEVENTIMER_PARAMS)
            except httpx.TimeoutException as exc:
                print(f"timeout on attempt {attempt + 1}: {type(exc).__name__}", file=sys.stderr)
                continue
            _print_meta(name, response, time.monotonic() - started)
            break
        if response is None:
            print("error: 7Timer did not answer, stopping", file=sys.stderr)
            return 1
        if response.status_code != 200:
            print(f"error: expected 200 for {name}, stopping", file=sys.stderr)
            return 1
        _write_body(out_dir / name, response)

        time.sleep(FORECAST_PAUSE_SECONDS)
        probe = _probe_https(client, response.text)
    (out_dir / "https_probe.md").write_text(probe, encoding="utf-8")
    return 0


def _probe_https(client: httpx.Client, http_body: str) -> str:
    """One HTTPS request; only the outcome (never the body) is returned, as Markdown."""
    lines = [
        "# 7Timer over HTTPS: probe",
        "",
        f"Request: `GET {SEVENTIMER_HTTPS}{SEVENTIMER_PATH}` with the same query as the HTTP "
        "recording. One request, TLS verification on, redirects not followed.",
        "",
    ]
    started = time.monotonic()
    try:
        response = client.get(SEVENTIMER_HTTPS + SEVENTIMER_PATH, params=SEVENTIMER_PARAMS)
    except httpx.ConnectError as exc:
        cause = exc.__cause__ or exc
        verify_failed = isinstance(cause, ssl.SSLError) or "CERTIFICATE" in str(exc).upper()
        print(json.dumps({"https_probe": "connect error", "error": str(exc)[:200]}))
        lines += [
            "- Works: no (connection failed)",
            "- Certificate valid: "
            + ("no" if verify_failed else "unknown (failed before verification)"),
            f"- Error: `{type(exc).__name__}: {str(exc)[:200]}`",
            "- Same response as over HTTP: not applicable",
        ]
        return "\n".join(lines) + "\n"
    except httpx.HTTPError as exc:
        print(json.dumps({"https_probe": "http error", "error": str(exc)[:200]}))
        lines += [
            "- Works: no",
            "- Certificate valid: unknown",
            f"- Error: `{type(exc).__name__}: {str(exc)[:200]}`",
            "- Same response as over HTTP: not applicable",
        ]
        return "\n".join(lines) + "\n"
    elapsed = time.monotonic() - started
    _print_meta("https_probe", response, elapsed)
    same_series = False
    with contextlib.suppress(ValueError, AttributeError):
        same_series = response.json().get("dataseries") == json.loads(http_body).get("dataseries")
    works = response.status_code == 200
    lines += [
        f"- Works: {'yes' if works else 'no'} (status {response.status_code})",
        "- Certificate valid: yes (the request succeeded with verification enabled)",
        f"- `Content-Type`: `{response.headers.get('content-type')}`",
        f"- Response time: {elapsed:.1f} s",
        f"- Body byte-identical to the HTTP body: {'yes' if response.text == http_body else 'no'}",
        f"- `dataseries` equal to the HTTP one: {'yes' if same_series else 'no'}",
    ]
    return "\n".join(lines) + "\n"


def record_open_meteo() -> int:
    out_dir = FIXTURES_ROOT / "open_meteo"
    out_dir.mkdir(parents=True, exist_ok=True)
    bad_params = {**OPEN_METEO_PARAMS, "hourly": "cloud_cover,bogus_variable"}
    requests = (
        ("forecast_kalemegdan.json", OPEN_METEO_PARAMS, 200),
        ("error_400_bad_variable.json", bad_params, 400),
    )
    with _client(httpx.Timeout(15.0, connect=5.0)) as client:
        for index, (name, params, expected) in enumerate(requests):
            if index:
                time.sleep(FORECAST_PAUSE_SECONDS)
            started = time.monotonic()
            response = client.get(OPEN_METEO_BASE + OPEN_METEO_PATH, params=params)
            _print_meta(name, response, time.monotonic() - started)
            if response.status_code != expected:
                print(f"error: expected {expected} for {name}, stopping", file=sys.stderr)
                return 1
            _write_body(out_dir / name, response)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", choices=["mars-api", "7timer", "open-meteo"])
    args = parser.parse_args()
    if args.source == "mars-api":
        return record_mars_api()
    if args.source == "7timer":
        return record_7timer()
    if args.source == "open-meteo":
        return record_open_meteo()
    return 2


if __name__ == "__main__":
    sys.exit(main())
