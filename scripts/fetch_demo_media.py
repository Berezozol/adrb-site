# ruff: noqa: E501
"""Fetch the demo photo set (spec 2026-12-15-demo-content, section 9).

Sub-commands (one HTTP request each unless noted; one thread, throttled, no retries):

  adrb-list [--page N]            list adrb.org media (WP REST), compact table
  adrb-get URL DEST               download one adrb.org upload, shrink, record
  commons-search QUERY [--limit]  search File: pages on Commons (titles only)
  commons-info TITLE...           imageinfo + extmetadata (one request per <= 50 titles)
  commons-get TITLE DEST          download the 1280 px thumbnail from upload.wikimedia.org
  stats                           request counters per host

DEST is relative to content/demo/media/, e.g. people/djordje-nikolic.jpg.
Raw API responses go to RAW_DIR (outside the repository). Request counters are
persisted there so the approved budget survives separate runs.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote

import httpx
from PIL import Image

USER_AGENT = "ADRB-demo-media/1.0 (https://solindex.net)"
ROOT = Path(__file__).resolve().parent.parent
MEDIA_DIR = ROOT / "content" / "demo" / "media"
RAW_DIR = Path("/tmp/demo_media_raw")  # noqa: S108 - raw responses stay outside the repo
COUNTER = RAW_DIR / "counters.json"
FETCHED = RAW_DIR / "fetched.json"

LIMITS = {"adrb.org": 31, "commons.wikimedia.org": 86, "upload.wikimedia.org": 86}
WIKIMEDIA_TOTAL = 86
PAUSE = {"adrb.org": 3.0, "commons.wikimedia.org": 5.5, "upload.wikimedia.org": 5.5}
MAX_SIDE = 1600
MAX_BYTES = 1_000_000
COMMONS_API = "https://commons.wikimedia.org/w/api.php"

_last: dict[str, float] = {}


def _load(path: Path, default: Any) -> Any:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def _save(path: Path, data: Any) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def _budget(host: str) -> None:
    counters = _load(COUNTER, {})
    wiki = sum(v for k, v in counters.items() if k.endswith("wikimedia.org"))
    if counters.get(host, 0) >= LIMITS[host] or (
        host.endswith("wikimedia.org") and wiki >= WIKIMEDIA_TOTAL
    ):
        sys.exit(f"request budget exhausted for {host}: {counters}")
    counters[host] = counters.get(host, 0) + 1
    _save(COUNTER, counters)


def fetch(url: str, params: dict[str, Any] | None = None) -> httpx.Response:
    host = httpx.URL(url).host
    _budget(host)
    wait = PAUSE[host] - (time.time() - _load(RAW_DIR / "last.json", {}).get(host, 0.0))
    if wait > 0:
        time.sleep(wait)
    response = httpx.get(
        url,
        params=params,
        headers={"User-Agent": USER_AGENT},
        timeout=60,
        follow_redirects=False,
    )
    _save(RAW_DIR / "last.json", {**_load(RAW_DIR / "last.json", {}), host: time.time()})
    print(f"# {response.status_code} {response.url} ({len(response.content)} B)", file=sys.stderr)
    if response.status_code != 200:
        sys.exit(
            f"stop: HTTP {response.status_code} from {host} (Retry-After={response.headers.get('retry-after')}); no retry (report to the team lead)"
        )
    return response


def shrink(raw: bytes) -> tuple[bytes, str, tuple[int, int]]:
    """Resize to MAX_SIDE, drop metadata, aim at <= MAX_BYTES. Returns (bytes, ext, size)."""
    opened = Image.open(io.BytesIO(raw))
    opened.load()
    image: Image.Image = opened
    has_alpha = (
        image.mode in ("RGBA", "LA", "P") and "transparency" in image.info
    ) or image.mode in ("RGBA", "LA")
    image.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
    if has_alpha:
        image = image.convert("RGBA")
        ext, fmt = "webp", "WEBP"
    else:
        image = image.convert("RGB")
        ext, fmt = "jpg", "JPEG"
    # Fresh image object: no EXIF/ICC/other metadata is carried over.
    for quality in (88, 82, 76, 70, 62):
        buf = io.BytesIO()
        image.save(buf, format=fmt, quality=quality)
        if buf.tell() <= MAX_BYTES:
            break
    return buf.getvalue(), ext, image.size


def store(raw: bytes, dest: str, meta: dict[str, Any]) -> None:
    data, ext, size = shrink(raw)
    if Path(dest).is_absolute() or ".." in Path(dest.replace("\\", "/")).parts:
        sys.exit(f"DEST must be a relative path without '..': {dest}")
    rel = str(Path(dest).with_suffix("." + ext)).replace("\\", "/")
    path = (MEDIA_DIR / rel).resolve()
    if not path.is_relative_to(MEDIA_DIR.resolve()):
        sys.exit(f"DEST escapes {MEDIA_DIR}: {dest}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    entry = {
        "file": rel,
        "sha256": digest,
        "bytes": len(data),
        "size": f"{size[0]}x{size[1]}",
        **meta,
    }
    fetched = _load(FETCHED, {})
    fetched[rel] = entry
    _save(FETCHED, fetched)
    print(json.dumps(entry, ensure_ascii=False))


def cmd_adrb_list(args: argparse.Namespace) -> None:
    response = fetch(
        "https://adrb.org/wp-json/wp/v2/media",
        {
            "media_type": "image",
            "per_page": 100,
            "page": args.page,
            "_fields": "id,date,slug,title,alt_text,source_url,media_details,post",
        },
    )
    _save(RAW_DIR / f"adrb_media_{args.page}.json", response.json())
    print(
        "total pages:",
        response.headers.get("x-wp-totalpages"),
        "total:",
        response.headers.get("x-wp-total"),
    )
    for item in response.json():
        details = item.get("media_details") or {}
        sizes = details.get("sizes") or {}
        print(
            item["id"],
            item["date"][:10],
            f"{details.get('width')}x{details.get('height')}",
            item["source_url"].replace("https://adrb.org/wp-content/uploads/", ""),
            "|",
            (item.get("title") or {}).get("rendered", "")[:50],
            "| sizes:",
            ",".join(
                f"{k}:{v['width']}" for k, v in sizes.items() if k in ("large", "medium_large")
            ),
        )


def cmd_adrb_get(args: argparse.Namespace) -> None:
    if not args.url.startswith("https://adrb.org/wp-content/uploads/"):
        sys.exit("only https://adrb.org/wp-content/uploads/ URLs")
    response = fetch(args.url)
    store(
        response.content,
        args.dest,
        {"host": "adrb.org", "download_url": args.url, "original_bytes": len(response.content)},
    )


def cmd_commons_search(args: argparse.Namespace) -> None:
    response = fetch(
        COMMONS_API,
        {
            "action": "query",
            "list": "search",
            "srsearch": args.query,
            "srnamespace": 6,
            "srlimit": args.limit,
            "format": "json",
        },
    )
    _save(
        RAW_DIR
        / f"commons_search_{hashlib.sha1(args.query.encode(), usedforsecurity=False).hexdigest()[:8]}.json",
        response.json(),
    )
    if "error" in response.json():
        sys.exit(
            f"stop: API error {response.json()['error']['code']}; no retry (report to the team lead)"
        )
    for hit in response.json()["query"]["search"]:
        print(hit["title"], "|", hit.get("size"), "B")


def _strip(value: str) -> str:
    import re

    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", value or "")).strip()


def cmd_commons_info(args: argparse.Namespace) -> None:
    titles = [t if t.startswith("File:") else "File:" + t for t in args.titles]
    for i in range(0, len(titles), 50):
        response = fetch(
            COMMONS_API,
            {
                "action": "query",
                "titles": "|".join(titles[i : i + 50]),
                "prop": "imageinfo",
                "iiprop": "url|extmetadata|size|mime",
                "iiurlwidth": 1280,
                "format": "json",
                "formatversion": 2,
            },
        )
        _save(RAW_DIR / f"commons_info_{int(time.time())}.json", response.json())
        if "error" in response.json():
            sys.exit(f"stop: API error {response.json()['error']['code']}; no retry")
        for page in response.json()["query"]["pages"]:
            info = (page.get("imageinfo") or [{}])[0]
            meta = info.get("extmetadata") or {}
            print(
                json.dumps(
                    {
                        "title": page["title"],
                        "page": "https://commons.wikimedia.org/wiki/"
                        + quote(page["title"].replace(" ", "_")),
                        "size": f"{info.get('width')}x{info.get('height')}",
                        "mime": info.get("mime"),
                        "thumb": info.get("thumburl"),
                        "artist": _strip(meta.get("Artist", {}).get("value", "")),
                        "license": meta.get("LicenseShortName", {}).get("value"),
                        "license_url": meta.get("LicenseUrl", {}).get("value"),
                        "restrictions": meta.get("Restrictions", {}).get("value"),
                        "desc": _strip(meta.get("ImageDescription", {}).get("value", ""))[:160],
                    },
                    ensure_ascii=False,
                )
            )


def cmd_commons_get(args: argparse.Namespace) -> None:
    # Re-use the thumb URL recorded by commons-info (no extra API request).
    thumb = args.thumb
    if not thumb.startswith("https://upload.wikimedia.org/"):
        sys.exit("only https://upload.wikimedia.org/ URLs")
    response = fetch(thumb)
    store(
        response.content,
        args.dest,
        {
            "host": "upload.wikimedia.org",
            "download_url": thumb,
            "title": unquote(args.title),
            "original_bytes": len(response.content),
        },
    )


def cmd_commons_cat(args: argparse.Namespace) -> None:
    response = fetch(
        COMMONS_API,
        {
            "action": "query",
            "list": "categorymembers",
            "cmtitle": "Category:" + args.category.removeprefix("Category:"),
            "cmtype": "file",
            "cmlimit": args.limit,
            "format": "json",
        },
    )
    data = response.json()
    if "error" in data:
        sys.exit(f"stop: API error {data['error']['code']}; no retry")
    for member in data["query"]["categorymembers"]:
        print(member["title"])


def cmd_stats(_args: argparse.Namespace) -> None:
    print(json.dumps(_load(COUNTER, {}), indent=1))


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("adrb-list")
    p.add_argument("--page", type=int, default=1)
    p.set_defaults(func=cmd_adrb_list)
    p = sub.add_parser("adrb-get")
    p.add_argument("url")
    p.add_argument("dest")
    p.set_defaults(func=cmd_adrb_get)
    p = sub.add_parser("commons-search")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=8)
    p.set_defaults(func=cmd_commons_search)
    p = sub.add_parser("commons-info")
    p.add_argument("titles", nargs="+")
    p.set_defaults(func=cmd_commons_info)
    p = sub.add_parser("commons-get")
    p.add_argument("title")
    p.add_argument("thumb", help="thumb URL from commons-info")
    p.add_argument("dest")
    p.set_defaults(func=cmd_commons_get)
    p = sub.add_parser("commons-cat")
    p.add_argument("category")
    p.add_argument("--limit", type=int, default=50)
    p.set_defaults(func=cmd_commons_cat)
    p = sub.add_parser("stats")
    p.set_defaults(func=cmd_stats)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
