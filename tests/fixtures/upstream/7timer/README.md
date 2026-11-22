# 7Timer ASTRO fixtures

Recorded on 2026-11-21 at about 23:51 UTC (2026-11-22 00:51 Europe/Belgrade) by
`scripts/record_fixtures.py 7timer` (`User-Agent: adrb-site/fixtures`, one thread, 2 s pause,
connect timeout 5 s, read timeout 30 s, TLS verification on, no redirects). 2 requests in total
(1 over HTTP, 1 over HTTPS); no retries were needed.

## Real recordings

| File | Request | Status | `Content-Type` | Changed |
|---|---|---|---|---|
| `astro_kalemegdan.json` | `GET http://www.7timer.info/bin/astro.php?lon=20.4503&lat=44.8233&ac=0&unit=metric&output=json&tzshift=0` | 200 | `text/html; charset=UTF-8` (not `application/json`) | nothing cut (24 points, 5355 bytes); re-indented only, values untouched |
| `https_probe.md` | the same query over `https://www.7timer.info` | 200 | `text/html; charset=UTF-8` | outcome only, no body: HTTPS works, certificate valid, body byte-identical to HTTP |

Response time of both requests: 0.1-0.2 s.

Content of the recording: `product` = `astro`, `init` = `2026112118` (18 UTC), 24 points with
`timepoint` 3, 6, ..., 72. No `-9999`, no `null`. Observed codes: `cloudcover` 1, 2, 3, 5, 8, 9;
`seeing` 3-6; `transparency` 2-5 and 8; wind speed 2-4; `prec_type` `none` and `rain`.

## Synthetic fixtures (hand-made, same format as the recording)

| File | Content |
|---|---|
| `synthetic_missing_values.json` | `init` `2026112600`; 6 points: normal (3 h), `seeing` `-9999` (6 h), `cloudcover` 0 (9 h), `cloudcover` 10 (12 h), `prec_type` `hail` (15 h), `cloudcover`, `transparency` and wind speed `-9999` (18 h) |
| `synthetic_empty_dataseries.json` | `dataseries: []` |
| `synthetic_bad_init.json` | `init` is `26112600` (8 digits) |
| `synthetic_duplicate_timepoint.json` | `timepoint` 6 twice |
| `synthetic_not_json.txt` | an HTML error page instead of JSON |
