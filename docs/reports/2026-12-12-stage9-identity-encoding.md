# Этап 9: ответы источников на `Accept-Encoding: identity`

Дата: 2026-12-12 (17:43–17:44 UTC). Условие решения Р4 (`docs/proposals/2026-12-11-stage9-hardening.md`, ADR 0013). Проверено по одному GET на источник (4 запроса, с паузой 2 с), хранились только статус и заголовки (`-o /dev/null`), с хоста через curl. `User-Agent: adrb-site/0.1`; `Accept` как у клиента.

Общий вид: `curl -sS -D - -o /dev/null -H "Accept-Encoding: identity" -H "User-Agent: adrb-site/0.1" -H "Accept: <см. ниже>" <URL>`

| Источник | URL (запрос как у `refresh_*`) | Статус | Content-Encoding | Content-Type | Длина |
|---|---|---|---|---|---|
| 7Timer | `https://www.7timer.info/bin/astro.php?lon=20.4503&lat=44.8233&ac=0&unit=metric&output=json&tzshift=0` (Accept: application/json) | 200 | нет | `text/html; charset=UTF-8` (известная причуда) | `Content-Length: 5352`; `Vary: Accept-Encoding` |
| Open-Meteo | `https://api.open-meteo.com/v1/forecast?latitude=44.8233&longitude=20.4503&hourly=cloud_cover,cloud_cover_low,cloud_cover_mid,cloud_cover_high,precipitation,wind_speed_10m&wind_speed_unit=ms&forecast_days=3` (Accept: application/json) | 200 | нет | `application/json; charset=utf-8` | `Transfer-Encoding: chunked` |
| Mars API | `https://solindex.net/api/v2/rovers/perseverance/photos?sample_type=full&per_page=1` (Accept: application/json) | 200 | нет | `application/json` | `Content-Length: 1498`; `Vary: Origin, Accept-Encoding` |
| mars.nasa.gov | `https://mars.nasa.gov/mars2020-raw-images/pub/ods/surface/sol/02032/ids/edr/browse/meda/WSM_2032_0847320424_000ECM_N0930000MEDA00000_0000LUJ01_320.jpg` (Accept: image/jpeg,image/png; картинка из `tests/fixtures/upstream/mars_api/photos_full_perseverance.json`) | 200 | нет | `image/jpg` (нестандартный тип, не `image/jpeg`) | `Content-Length: 7198`; CloudFront/S3 |

## Выводы
- 7Timer: сжатия нет, `Content-Length` совпадает с несжатым телом. Отклонение сжатых ответов безопасно включать.
- Open-Meteo: сжатия нет (chunked без `Content-Encoding`). Отклонение безопасно включать.
- Mars API: сжатия нет. Отклонение безопасно включать.
- mars.nasa.gov: сжатия нет. Отклонение безопасно включать. Замечание для клиента картинок: сервер отдаёт `Content-Type: image/jpg`; проверка типа не должна требовать строго `image/jpeg` (проверить код `apps/mars/sources/images.py`; определять формат лучше по сигнатуре файла).

## Оговорки
- Одна проба на источник: показывает поведение при `identity` сегодня, не гарантию на будущее. Если источник всё же пришлёт `Content-Encoding` ≠ identity, клиент должен отказаться от ответа без повтора и записать ошибку в `SourceStatus`.
- Тела не сохранялись; значения `Content-Length` не сверялись с телом (отдельного запроса не делалось).
