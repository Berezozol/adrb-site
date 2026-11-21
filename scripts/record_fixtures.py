"""Record upstream fixtures for tests (run once, with the owner's approval).

Usage:
    MARS_API_LIVE_BASE_URL=https://... python scripts/record_fixtures.py mars-api

Only `httpx` is used. Requests are sequential with a pause between them. Any unexpected
status aborts the run (no blind retries). Output goes to tests/fixtures/upstream/<source>/.
"""

from __future__ import annotations

import argparse
import json
import os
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", choices=["mars-api"])
    args = parser.parse_args()
    if args.source == "mars-api":
        return record_mars_api()
    return 2


if __name__ == "__main__":
    sys.exit(main())
