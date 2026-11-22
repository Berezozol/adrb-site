# Open-Meteo fixtures

Recorded on 2026-11-21 at about 23:51 UTC (2026-11-22 00:51 Europe/Belgrade) by
`scripts/record_fixtures.py open-meteo` (`User-Agent: adrb-site/fixtures`, one thread, 2 s pause,
connect timeout 5 s, read timeout 15 s, TLS verification on, no redirects). 2 requests in total.

## Real recordings

| File | Request | Status | `Content-Type` | Changed |
|---|---|---|---|---|
| `forecast_kalemegdan.json` | `GET https://api.open-meteo.com/v1/forecast?latitude=44.8233&longitude=20.4503&hourly=cloud_cover,cloud_cover_low,cloud_cover_mid,cloud_cover_high,precipitation,wind_speed_10m&wind_speed_unit=ms&forecast_days=3` | 200 | `application/json; charset=utf-8` | nothing cut (72 hours, 3358 bytes); re-indented only |
| `error_400_bad_variable.json` | the same with `hourly=cloud_cover,bogus_variable` | 400 | `application/json; charset=utf-8` | no |

Content of the forecast: `utc_offset_seconds` 0, `timezone` `GMT`, `hourly.time` from
`2026-11-21T00:00` to `2026-11-23T23:00` (format `YYYY-MM-DDTHH:MM`, no offset), `hourly_units`:
`%`, `mm`, `m/s`. Cloud cover values are integers 0-100, `precipitation` and `wind_speed_10m` are
floats with one decimal; no `null`. The response carries `generationtime_ms` (differs on every
request). The grid point is 44.83395, 20.445572 (not the requested coordinates), elevation 123 m.

The 400 body is `{"error": true, "reason": "..."}`; the reason echoes the whole `hourly` value.

## Synthetic fixtures (hand-made, same format as the recording)

| File | Content |
|---|---|
| `synthetic_nulls.json` | 4 hours (19-22 UTC on 2026-11-26) with `null` in every array, `cloud_cover` 45.5 (rounds to 46), precipitation 2.34 and wind 4.26 (round to one decimal) |
| `synthetic_length_mismatch.json` | `cloud_cover` has 3 values, `time` has 4 |
| `synthetic_wrong_units.json` | `hourly_units.wind_speed_10m` is `km/h` |
| `synthetic_local_time.json` | `utc_offset_seconds` 3600, `timezone` `Europe/Belgrade` |
| `synthetic_error_429.json` | 429 body `{"error": true, "reason": "Too many concurrent requests"}` (the test sets the status and `Retry-After`) |
