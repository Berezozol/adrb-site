# Mars API fixtures

Recorded on 2026-11-21 by `scripts/record_fixtures.py mars-api` (`User-Agent: adrb-site/fixtures`,
1 s pause between requests, 5 requests in total).
Base URL: `https://mars-api.sungrazing-menkent.ts.net`.

Statuses and headers are NOT stored in the files: tests set them explicitly.

## Real recordings

All responses: `Content-Type: application/json`. Every response carried
`X-RateLimit-Limit: 60`, `X-RateLimit-Remaining`, `X-RateLimit-Reset` headers, so the server
runs Mars API with the rate-limit headers (stage 18D, `abf1b3a` or newer). The site does not use them.

| File | Request | Status | ETag | Trimmed |
|---|---|---|---|---|
| `photos_full_perseverance.json` | `GET /api/v2/rovers/perseverance/photos?sample_type=full&per_page=50` | 200 | weak (`W/"..."`) | no, 50 items; `total` 579521 |
| `photos_full_curiosity.json` | `GET /api/v2/rovers/curiosity/photos?sample_type=full&per_page=50` | 200 | weak | no, 50 items; `total` 156464 |
| `latest_full_perseverance.json` | `GET /api/v2/rovers/perseverance/photos/latest?sample_type=full&per_page=50` | 200 | weak | nothing to cut (1 item <= 5); `sol` 2032, `total` 1 |
| `latest_full_curiosity.json` | `GET /api/v2/rovers/curiosity/photos/latest?sample_type=full&per_page=50` | 200 | weak | nothing to cut; `sol` 5080, `total` 0, `items` empty |
| `error_404_rover_not_found.json` | `GET /api/v2/rovers/notarover/photos?sample_type=full&per_page=1` | 404 | none | no |

`latest_full_*.json` are evidence for decision 1 of stage 1 (why the site does not use
`photos/latest`): Curiosity's latest sol has no full frames (`total: 0`), Perseverance's has one.
They are not used by tests.

Both `photos_full_*.json` files are needed untrimmed for the stage 5 selection rule
("one frame per camera, no photos without credit").

## Synthetic fixtures (hand-made, same format as the recordings)

| File | Content |
|---|---|
| `synthetic_photos_empty.json` | `items: []`, `total: 0`, `nearest_sols: null` |
| `synthetic_photos_nulls.json` | one Perseverance photo with `title`, `credit`, `source.link`, `images.small/medium/large`, `width`, `height` all `null` |
| `synthetic_error_429.json` | error body `rate_limited` (the test adds `Retry-After`) |
| `synthetic_error_503.json` | error body `db_unavailable` |
