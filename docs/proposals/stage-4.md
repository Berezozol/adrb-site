# Этап 4. Прогноз для наблюдений (фича 3) — спецификация

Статус: одобрено владельцем 2026-11-22 («ок, по рекомендациям»: решения и вопросы 1–13 — по рекомендациям, внешние запросы раздела 9 одобрены)
Автор: architect. База: `1524ab9`. Issue: #5.

## 0. Цель и границы
- **Цель:** посетитель на главной и на странице «Прогноза» видит для ближайших пятницы и субботы, будет ли публичное наблюдение в обсерватории возможным по погоде («Посматрамо» / «Под знаком питања» / «Не посматрамо»), и почему; видит почасовую облачность по слоям, seeing и прозрачность и ссылки на источники. Данные обновляются по расписанию; если источник лёг, сайт показывает последнее с пометкой.
- **Входит:**
  - приложение `apps.sky` (`ARCHITECTURE.md` §3): модели `ForecastSnapshot`, `ForecastPoint`; клиенты `apps/sky/sources/seventimer.py`, `open_meteo.py` (общий HTTP-слой `sources/http.py`); нормализация; команды `refresh_7timer`, `refresh_openmeteo`; правила вердикта (чистая функция) и сервисы окна наблюдений;
  - `core.SourceStatus` (общий для всех источников, Mars — этап 5) и его админка (только просмотр);
  - расписание в `infra/crontab`; dev-`scheduler` не стартует по умолчанию (решение 23);
  - страница `/<lang>/prognoza/` и виджет на главной вместо пункта «Forecast for observing» в `#soon`; пункт меню «Прогноза» (9 пунктов);
  - деградация: устаревшие данные — с пометкой «ажурирано пре …»; данных нет — пустое состояние; ссылки на источники видны всегда;
  - проверка источников `data-engineer` и запись фикстур `/record-fixtures 7timer`, `open-meteo`; правила вердикта переносятся в `DATA-SOURCES.md`;
  - e2e-сценарии 1 и 6, axe, 360 px; ADR 0009.
- **Не входит:** Луна и сумерки в вердикте (этап 6: `PLAN.md`, «Готово, когда» этапа 6 — «Луна учитывается в вердикте»; Skyfield и эфемериды в образе — тоже этап 6); прогноз на другие дни недели и «вечерас» в будни; рассылка о ясных ночах (следующие слои); графики на JS/SVG (решение 19); HTMX-подгрузка виджета (решение 20); кэш страниц (решение 17); показ ошибок источников посетителю; `/health` со статусом источников; CSP (этап 7).
- **Готово, когда** (из `docs/PLAN.md`, с уточнениями): e2e-сценарии 1 и 6 в формулировке 6.8 зелёные (AC-34, AC-35); у каждого дня есть причина вердикта по таблице текстов 6.3.5 (AC-14, AC-22, AC-26); ссылки на 7Timer и Open-Meteo (с лицензией CC BY 4.0) видны на главной и странице во всех состояниях (AC-28); правила вердикта — в `DATA-SOURCES.md` и покрыты unit-тестами граничных случаев 6.3.4 (AC-13, AC-43); «не проверено» по 7Timer и Open-Meteo снято доказательствами из фикстур или записано, что осталось (AC-43); живой прогон обеих команд в dev (AC-45).

## 1. Факты
| # | Факт | Источник |
|---|---|---|
| F1 | Окно обсерватории в контенте: пт и сб (`weekdays` `[5, 6]`), зима — с 20:00, лето — с 21:00, **`closes_at` пустой** («од 20:00»); примечание: «Само када је ведро и не дува ветар. Време није потврђено — проверите телефоном.» Планетарий (сб 19:00) — не наблюдения. Расхождение 20:00/21:00 — вопрос к обществу в `CONTENT.md`. | `content/schedule.json`, `docs/CONTENT.md` |
| F2 | `OpeningHours`: `venue` (`observatory`/`planetarium`), `weekdays` (ISO 1–7), `opens_at`, `closes_at` (может быть пустым; ограничение `closes_at > opens_at` — окно не переходит через полночь), `season` (`all`/`winter`/`summer`). Сезон дня — `apps.society.services.season_for(day)` (летнее время в полдень дня по Белграду). | `apps/society/models.py`, `apps/society/services.py` |
| F3 | `SiteSettings.observatory_lat`/`observatory_lon` — `DecimalField(9, 6)`, по умолчанию 44.8233 / 20.4503, без проверки диапазона. | `apps/core/models.py` |
| F4 | Образец клиента — `apps/mars/sources/mars_api.py`: `httpx.Client` (таймаут 10 с, connect 5 с, `follow_redirects=False`, `User-Agent: adrb-site/<APP_VERSION>`), `tenacity` до 3 попыток только на 500/502/503/504 и сетевые сбои, `429` и прочие `4xx`/`3xx` без повтора, ответ не по формату — отдельный класс ошибки; разбор в frozen dataclass-ы; сырой `httpx`-исключение наружу не выходит. | код |
| F5 | Настройки: `MARS_API_BASE_URL` из env; `CACHES` — LocMem с комментарием «the final choice is a stage 4 decision»; `TIME_ZONE = "Europe/Belgrade"`, `USE_TZ = True`. Зависимости `httpx`, `tenacity`, `respx`, `time-machine` уже есть; Skyfield — нет (в `Dockerfile` комментарий: эфемериды — этап 6). Новых пакетов этапу не нужно. | `config/settings/base.py`, `pyproject.toml`, `Dockerfile` |
| F6 | `infra/crontab` пуст (время в UTC). `scheduler` в `docker-compose.dev.yml` стартует вместе со стеком (`up`) на dev-настройках и тем же crontab → после заполнения расписания **каждый dev-запуск делает живые запросы** к 7Timer и Open-Meteo. В `docker-compose.yml` `scheduler` — тот же образ с `.env`. CI compose не поднимает. | `docker-compose*.yml`, `.github/workflows/ci.yml` |
| F7 | Макет `design/home.html`: блок `forecast-verdict` («Да ли вечерас посматрамо?»), дни списком, бейджи `.verdict-badge.verdict-ok/-maybe` с иконкой ✓/? и текстом «Посматрамо», «Под знаком питања», причина `.why`, строка `.updated` «Ажурирано пре 2 сата · 7Timer, Open-Meteo»; переменные `--ok`, `--maybe`, `--no` есть в `static/css/main.css` (обе темы), стилей `.forecast-verdict` в `main.css` нет. Пример причины в макете упоминает Луну — это этап 6. | `design/home.html`, `design/README.md`, `static/css/main.css` |
| F8 | Главная: `#soon` содержит «Forecast for observing», «Mars today», «Sky over Belgrade tonight»; тест `test_home.py` проверяет `#soon`. Меню — 8 пунктов `nav-*`. | `templates/home.html`, `templates/components/site_header.html`, `tests/views/test_home.py` |
| F9 | Общие помощники: `apps.core.dates.format_long_date`, `BELGRADE`; `apps.society.weekdays.Weekday` (метки дней переведены); `apps.society.formatting.format_time_range`; формат «Недеља, 28. март 2027, 19:00–21:00» — `apps.events.formatting.format_event_when`. | код |
| F10 | Тесты: `freeze_*` в `tests/conftest.py` (`time_machine`), `tests/html_helpers.py` (поиск по `data-testid`, `CYRILLIC`), `TEST_DB_NAME` для параллельных прогонов; фикстуры Mars — `tests/fixtures/upstream/mars_api/` + `README.md` + синтетические причуды; `scripts/record_fixtures.py` умеет только `mars-api`. e2e: `live_server` чистит БД, время реальное, Page Objects в `e2e/pages/`. | `tests/`, `scripts/`, `e2e/` |
| F11 | **7Timer ASTRO** (проверено `data-engineer` 2026-11-22, кроме отмеченного): ответ — объект `{"product": "astro", "init": "YYYYMMDDHH", "dataseries": [...]}`; 24 точки `timepoint` 3…72 (шаг 3 ч от `init`, первая — `init + 3 ч`, UTC при `tzshift=0`); `init` — прогон модели GFS в **00, 06, 12 или 18 UTC** (4 раза в сутки; в записи `2026112118`), поэтому точки лежат на часах UTC, кратных 3; поля `cloudcover` 1–9, `seeing` 1–8, `transparency` 1–8 (**1 — лучше**), `lifted_index`, `rh2m` (код −4…16, не проценты), `wind10m: {direction, speed 1–8}`, `temp2m`, `prec_type` (`none`, `rain`, `snow`, `frzr`, `icep`); пропуск — `-9999` (по документации; **в реальной записи не встретился**); `Content-Type` — `text/html; charset=UTF-8`, тело — JSON; **HTTPS работает**, сертификат валиден, тело побайтово равно ответу по HTTP. **Не подтверждено:** ответы по 10–30 с (в записи 0,1–0,2 с, одно измерение); лимиты 7Timer не опубликованы. Шкалы — таблица 6.4.1. | фикстуры `tests/fixtures/upstream/7timer/` (`astro_kalemegdan.json`, `https_probe.md`), документация 7Timer; `docs/reports/stage-4-sources.md` |
| F12 | **Open-Meteo** (проверено `data-engineer` 2026-11-22, кроме отмеченного): `GET /v1/forecast` → `{"latitude", "longitude", "utc_offset_seconds", "timezone", "hourly_units": {...}, "hourly": {"time": [...], "<переменная>": [...]}}`; без параметра `timezone` время — GMT (`timezone: "GMT"`, `utc_offset_seconds: 0`), строки `YYYY-MM-DDTHH:MM` без смещения; с `timezone=Europe/Belgrade` — местное время без смещения (на переходе времени — неоднозначно); `forecast_days=3` — 72 ч с 00:00 UTC текущих суток; ошибка — `400` с `{"error": true, "reason": "..."}`; `cloud_cover*` в %, `precipitation` — мм за предыдущий час (`(T−1, T]`), `wind_speed_10m` — км/ч, с `wind_speed_unit=ms` — м/с; в ответе меняющееся `generationtime_ms`; бесплатно для некоммерческого использования (< 10 000 запросов в сутки, 5 000 в час, 600 в минуту); данные — CC BY 4.0, ссылка на источник и лицензию рядом с каждым местом показа. **Не подтверждено:** `null` на краю горизонта (в записи нет, документация молчит — обработка остаётся защитной). | фикстуры `tests/fixtures/upstream/open_meteo/`, документация Open-Meteo; `docs/reports/stage-4-sources.md` |
| F13 | По памяти, **не проверено**: `django.utils.timesince.timesince` ставит неразрывный пробел (U+00A0) между числом и единицей; каталог Django `sr` переводит его единицы («2 сата», «10 сати»). | Django |
| F14 | `ARCHITECTURE.md` §6: 7Timer — каждые 3 ч, Open-Meteo — каждый час; данные старше трёх интервалов — с пометкой «ажурирано пре …»; §6 «Прогноз» упоминает Луну и сумерки — по `PLAN.md` это вход этапа 6. §8: сценарии 1 и 6 — одной строкой, без шагов. ADR 0002: команда идемпотентна («не создаёт дублей»), ненулевой код при неудаче, результат — в `core.SourceStatus`. | `docs/ARCHITECTURE.md`, ADR 0002 |
| F15 | Черновик правил (`DATA-SOURCES.md`): «не смотрим» — облачность ≥ 70 % (Open-Meteo) или `cloudcover` 7Timer ≥ 7 или осадки; «смотрим» — облачность ≤ 30 % и `seeing` ≤ 4 и `transparency` ≤ 4; иначе «под вопросом»; Луна — пометка без смены вердикта. | `docs/DATA-SOURCES.md` |

## 2. Критерии приёмки
Общее для unit/integration/views: время зафиксировано — **`FORECAST_NOW` = 2026-11-26 12:00 Europe/Belgrade (четверг, UTC+1 = 11:00Z)**, новая фикстура `freeze_forecast_now` в `tests/conftest.py`; ближайшие дни — пятница 2026-11-27 и суббота 2026-11-28, окно (зима, 20:00, `closes_at` пуст) — 19:00Z–22:00Z. Данные прогноза для правил и страниц строятся фабриками (`tests/sky_factories.py`) по набору S1 (6.3.7); записанные фикстуры — только для разбора и команд. Сеть закрыта: `respx` с `assert_all_mocked=True`. Ожидаемые сербские строки — 6.3.5 (переводит `content-editor`; до перевода views-тесты на `/sr/` падают — порядок работ, раздел 7). HTML сравнивается разбором (`tests/html_helpers.py`); пробелы в строках `timesince` нормализуются (F13).

| AC | Вход → результат | Кто проверяет | Слой |
|---|---|---|---|
| AC-1 | `migrate sky zero` и `migrate core 0003` → таблиц `sky_*` и `core_sourcestatus` нет; снова `migrate` → есть; `makemigrations --check` → новых нет | qa-engineer | integration |
| AC-2 | `ForecastPoint`: `cloud_cover=101`, `cloud_low=-1`, `seeing=0`, `seeing=9`, `transparency=9` → `IntegrityError` (имена ограничений 6.1); все необязательные поля `None` → сохраняется; две точки одного снимка с одним `time` → `IntegrityError` (`sky_forecastpoint_unique_time`); удаление снимка удаляет его точки | qa-engineer | integration |
| AC-3 | `SourceStatus.record_success` / `record_failure` (6.1) на пустой таблице и поверх существующей записи → поля по 6.1: успех обнуляет `consecutive_failures`, не трогает `last_error*`; ошибка увеличивает `consecutive_failures`, не трогает `last_success_at`; `last_error` обрезается до 500 символов; `expected_interval` перезаписывается | qa-engineer | integration |
| AC-4 | `SourceStatus.is_stale(now)` по таблице 6.3.6 (без БД: экземпляр модели) → значения таблицы | qa-engineer | unit |
| AC-5 | `parse_astro(fixture)` на записанной `7timer/astro_kalemegdan.json` → число точек = длине `dataseries`; `issued_at` = `init` в UTC; `time` = `init + timepoint` ч; `cloud_cover` по таблице 6.4.1 (код → %), `seeing`/`transparency` — коды, `wind_speed` — нижняя граница кода, `precipitation_type` — значение `prec_type`; `cloud_low/mid/high`, `precipitation_mm` — `None` | qa-engineer | unit |
| AC-6 | Причуды 7Timer (синтетика 6.4.3): `-9999` и коды вне шкалы → `None` у этого поля, точка остаётся; неизвестный `prec_type` → `""`; тело JSON при `Content-Type: text/html` → разбирается; не JSON, нет `dataseries`, пустой `dataseries`, `init` не из 10 цифр, повтор `timepoint` → `SourceFormatError` | qa-engineer | unit |
| AC-7 | `parse_forecast(fixture)` на записанной `open_meteo/forecast_kalemegdan.json` → число точек = длине `hourly.time`; `time` — UTC; `cloud_cover`, `cloud_low/mid/high` — целые 0–100; `precipitation_mm` и `wind_speed` — `Decimal` с одним знаком; `seeing`, `transparency` — `None`; `precipitation_type` — `""`; `issued_at` — `None` | qa-engineer | unit |
| AC-8 | Причуды Open-Meteo (6.4.3): `null` в массиве → `None` у поля; дробное `cloud_cover` 45.5 → 46; длины массивов не совпадают, нет `hourly.time`, `utc_offset_seconds ≠ 0`, `hourly_units.wind_speed_10m ≠ "m/s"`, время не `YYYY-MM-DDTHH:MM`, пустой `hourly.time` (уточнение тимлида по ревью: пустой снимок не должен затирать кэш) → `SourceFormatError`; `400` с `{"error": true, "reason": "X"}` → `SourceRequestError`, в сообщении есть «X» | qa-engineer | unit |
| AC-9 | Политика HTTP обоих клиентов (таблица 6.4.4, `respx`, `backoff_seconds=0`) → класс ошибки и **точное число запросов** по таблице: `500`/`502`/`503`/`504` ×3 → `SourceUnavailable`, 3 запроса; `503`, `503`, `200` → успех, 3 запроса; `501` → `SourceUnavailable`, 1; `429` → `SourceRateLimited`, 1; `400`, `404`, `301` → `SourceRequestError`, 1; `httpx.ConnectTimeout` ×3 → `SourceUnavailable`, 3; тело > 2 000 000 байт → `SourceFormatError`, 1; наружу не выходит ни одно исключение `httpx` | qa-engineer | unit |
| AC-10 | Запрос клиентов (`respx`, проверка `request.url` и заголовков): 7Timer — путь `/bin/astro.php`, параметры ровно `lon`, `lat`, `ac=0`, `unit=metric`, `output=json`, `tzshift=0`; Open-Meteo — `/v1/forecast`, параметры ровно по 6.4.2; координаты из `SiteSettings` с 4 знаками (`44.8233`, `20.4503`); `User-Agent: adrb-site/<APP_VERSION>`; базовый адрес — из `SEVENTIMER_BASE_URL` / `OPEN_METEO_BASE_URL` | qa-engineer | unit |
| AC-11 | `observing_window(day)` по таблице 6.3.1а → `None` или `(start, end)` в UTC из таблицы | qa-engineer | integration |
| AC-12 | `observing_days(now)` по таблице 6.3.1б → список дат таблицы | qa-engineer | integration |
| AC-13 | `expected_hours(window)`, `expected_points(window)` по таблице 6.3.2; `evaluate(window, open_meteo_points, seventimer_points)` по таблице 6.3.4 (37 строк) → `Verdict.code` и **список причин с параметрами и порядком** из таблицы | qa-engineer | unit |
| AC-14 | `reason_text(reason)` и метки вердиктов под `override("sr")` и `("en")` по 6.3.5 → строки таблицы (`cloud`, `wind` — целые; источник — «Open-Meteo»/«7Timer» без перевода) | qa-engineer | unit |
| AC-15 | Метки шкал: `seeing_label(code)`, `transparency_label(code)` (1–2, 3–4, 5, 6–8 → «одличан/добар/просечан/лош», ж. р. для прозрачности), `precipitation_label(type)`, `cloud_level(percent)` (0…10) по 6.3.5 → строки таблицы; `None` → «—» | qa-engineer | unit |
| AC-16 | `refresh_7timer` (`call_command`, `respx` на записанной фикстуре, время зафиксировано на дату записи из `README.md`) → 1 `ForecastSnapshot(source="7timer")` с `raw` = телом ответа, `issued_at`, `content_hash`, точками по AC-5; `SourceStatus("7timer")`: `last_success_at` = now, `expected_interval` = 3 ч, `consecutive_failures` = 0; stdout — одна строка по 6.5; исключения нет | qa-engineer | integration |
| AC-17 | `refresh_openmeteo` → то же для Open-Meteo: 1 снимок, точки по AC-7, `issued_at` пуст, `expected_interval` = 1 ч | qa-engineer | integration |
| AC-18 | Ошибка источника при существующем снимке: `503` ×3, `429`, `SourceFormatError` (синтетика), неожиданное исключение при разборе (патч) → `CommandError` (ненулевой код); число снимков и точек, `fetched_at` снимка — без изменений; `SourceStatus`: `last_error_at` = now, `last_error` начинается с имени класса ошибки и содержит статус (`503`), `consecutive_failures` +1, `last_success_at` прежний; при `429` — ровно 1 запрос | qa-engineer | integration |
| AC-19 | Идемпотентность (6.5): два запуска на одной фикстуре с шагом 1 ч → 1 снимок, его `fetched_at` = время второго запуска, точки те же, stdout второго — `confirmed`; фикстура с изменённым значением одной точки → 2 снимка | qa-engineer | integration |
| AC-20 | Хранение: снимки того же источника с `fetched_at` = now − 7 дней − 1 мин удаляются после успешного обновления, now − 7 дней — остаются; снимки другого источника не трогаются; при ошибке не удаляется ничего | qa-engineer | integration |
| AC-21 | Админка (`admin_client`): списки `SourceStatus` и `ForecastSnapshot` → `200`, колонки `list_display` 6.2; страница снимка — `200`; `GET …/add/` → `403`; POST изменения и удаления → `403`, запись не изменена | qa-engineer | integration |
| AC-22 | `GET /<lang>/prognoza/` (`sr`, `sr-latn`, `en`) на S1 → `200`, корень `page-forecast`, один `<h1>`; два `forecast-day` с `data-date` `2026-11-27`, `2026-11-28` и `data-verdict` `go`, `no_go`; `forecast-day-name` = «Петак, 27. новембар 2026»; `forecast-window` = «Прогноза за 20:00–23:00»; `verdict-badge` = «Посматрамо» / «Не посматрамо»; `verdict-reason` (`data-reason`) — 6.3.7 | qa-engineer | views |
| AC-23 | Таблицы дня на S1: `forecast-hours-open-meteo` — 4 строки `forecast-hour` (20:00, 21:00, 22:00, 23:00 по Белграду, `<time datetime="2026-11-27T20:00:00+01:00">`…), значения облачности (всего и три слоя, «%»), ветра (`2,0`) и осадков (`0,0`) на `sr` с запятой, на `en` с точкой; `data-level` ячейки облачности = `cloud_level`; `forecast-points-7timer` — 2 строки (19:00, 22:00) с облачностью %, метками seeing/прозрачности и осадков 6.3.5; отсутствующее значение → «—» | qa-engineer | views |
| AC-24 | Главная на S1: `forecast-verdict` — те же два дня, вердикты и причины, что AC-22 (тот же partial); `forecast-link` → `/sr/prognoza/` (на `/en/` — `/en/…`); в `#soon` нет «Прогноза за посматрање»/«Forecast for observing» | qa-engineer | views |
| AC-25 | Свежесть (6.3.6) на S1: `source-updated` по источнику, `data-source`, `data-state`; 7Timer `fetched_at` = now − 9 ч → `fresh`, нет `forecast-stale`; now − 9 ч 1 мин → `stale`, есть `forecast-stale`, вердикт и таблицы по тем же данным; текст `source-updated` = «7Timer: ажурирано пре 9 сати» (`en`: «7Timer: updated 9 hours ago»); Open-Meteo now − 3 ч 1 мин → `stale` | qa-engineer | views |
| AC-26 | Состояния дня: S1-nosat (`weekdays=[5]`) → суббота `data-verdict="no_session"`, бейдж «Нема јавног посматрања», причина `no_session`, таблиц нет; S1-short (данных на субботу нет) → `no_data`, «Још нема прогнозе», причина `not_yet` | qa-engineer | views |
| AC-27 | Пусто: снимков нет → страница и главная `200`, `forecast-empty` («Прогноза тренутно није доступна.»), `forecast-day` нет; `source-updated` обоих источников — `data-state="missing"`, текст «%(source)s: још нема података» | qa-engineer | views |
| AC-28 | Источники в каждом состоянии (S1, stale, пусто, `no_session`) на странице и главной: `source-link-7timer` (`href` = `SEVENTIMER_SITE_URL` 6.6), `source-link-open-meteo` (`https://open-meteo.com/`), `source-license-open-meteo` (`https://creativecommons.org/licenses/by/4.0/`), `forecast-disclaimer` | qa-engineer | views |
| AC-29 | Без внешних запросов и утечек: при `respx` без маршрутов (`assert_all_mocked`) страница и главная → `200`; число запросов к БД страницы одинаково для снимков с 24 и с 240 точками; `SourceStatus.last_error = "<script>x</script> HTTP 503"` → этого текста на страницах нет | qa-engineer | views |
| AC-30 | `/sr-latn/prognoza/` и `/sr-latn/` на S1, stale и пусто → нет кириллицы в видимом тексте и атрибутах `title`/`alt`/`aria-label`; `/en/` → английские строки 6.3.5 | qa-engineer | views |
| AC-31 | SEO и меню: `<title>` «Прогноза за посматрање — <society_name>», `meta description` непуст, canonical, `hreflang` трёх языков; `sitemap.xml` содержит `/sr/prognoza/`, `/sr-latn/prognoza/`, `/en/prognoza/` с alternates; шапка на всех страницах — 9 ссылок `nav-*` в порядке 6.6, на `/sr/prognoza/` `aria-current="page"` только у `nav-forecast` | qa-engineer | views |
| AC-32 | Фикстуры (`/record-fixtures 7timer`, `open-meteo`): файлы 6.4.3 в `tests/fixtures/upstream/7timer/` и `open_meteo/`, у каждого каталога `README.md` (дата записи, точный запрос, статус, `Content-Type`, что обрезано); синтетика 6.4.3; секретов и персональных данных нет | тимлид (ручная) | — |
| AC-33 | `infra/crontab`: две строки 6.5; `supercronic -test /app/infra/crontab` в контейнере → без ошибок; `docker compose -f docker-compose.dev.yml up -d` не запускает `scheduler`, с `--profile scheduler` — запускает | devops (самопроверка), тимлид | — |
| AC-34 | e2e-сценарий 1 (6.8) → зелёный | e2e-qa | e2e |
| AC-35 | e2e-сценарий 6 (6.8, оба варианта) → зелёный | e2e-qa | e2e |
| AC-36 | axe: `/prognoza/` и главная в состояниях S1, stale, пусто × `sr`, `en` × 360/1280 × светлая/тёмная → нет `serious`/`critical` | e2e-qa | e2e |
| AC-37 | 360 px: `/prognoza/` (S1) и главная → `document.scrollingElement.scrollWidth ≤ 360` (таблицы — в обёртке со своей прокруткой); меню из 9 пунктов открывается кнопкой | e2e-qa | e2e |
| AC-38 | Браузер на `/prognoza/` и главной не делает запросов к хостам, кроме `live_server` (в том числе к `7timer.info`, `open-meteo.com`) | e2e-qa | e2e |
| AC-39 | `observing_window`, `observing_days`, `evaluate` — без обращения к сети и к `timezone.now()` внутри `evaluate` (чистая функция; `now` — параметр сервисов) | reviewer | — |
| AC-40 | Формат чужих API — только в `apps/sky/sources/`: вне его нет ключей `dataseries`, `hourly`, `cloudcover`, `prec_type`, кодов `-9999` | reviewer | — |
| AC-41 | `/check` → ruff, `ruff format --check`, mypy strict, `makemigrations --check`, pytest (все слои), e2e — зелёные; `/translations` → в `locale/sr` нет пустых `msgstr`, нигде нет `fuzzy` | тимлид | все |
| AC-42 | Скриншоты 8.1 → нет сломанной вёрстки, кириллицы на `sr-latn`, сербского на `en`; бейджи различимы не только цветом | тимлид (ручная: глазами) | — |
| AC-43 | `DATA-SOURCES.md` после `data-engineer`: запросы 6.4.2, поля и шкалы 6.4.1 подтверждены ссылкой на фикстуру или помечены «не проверено» с причиной; направление шкал seeing/прозрачности («1 — лучше»), HTTPS у 7Timer, условия и точный текст указания Open-Meteo и 7Timer; раздел «Правила оценки» = 6.3 (одобренный текст) | тимлид (ручная) | — |
| AC-44 | Если `data-engineer` нашёл расхождение с 6.4 (поле, шкала, единицы, сетка 3 ч) — спецификация и тесты исправлены до разработки клиента, решение тимлида записано в журнал | тимлид (ручная) | — |
| AC-45 | Живой прогон в dev (раздел 9, запросы 10–11): `refresh_7timer`, `refresh_openmeteo` → код 0, по снимку в БД, `/sr/prognoza/` показывает вердикты и таблицы; время и число запросов — в журнал | тимлид (ручная) | — |

## 3. Решения
| # | Вопрос | Варианты | Рекомендация | Почему |
|---|---|---|---|---|
| 1 | Где код | а) `apps.sky` (прогноз + небо этапа 6), `SourceStatus` в `core`; б) отдельное `apps.forecast` | **а** | Так в `ARCHITECTURE.md` §3/§4; `SourceStatus` нужен и Mars (этап 5) — поэтому в `core`, без знания об источниках. |
| 2 | Нормализованные точки | а) таблица `ForecastPoint` с типизированными полями; б) `JSONField points` у снимка | **а** | Ограничения диапазонов в БД, понятные имена полей для тестов, выборка по времени окна. Объём мал: ≤ 96 точек на пару снимков, 7 дней хранения — ~13 тыс. строк. |
| 3 | Идемпотентность (ADR 0002 «не создаёт дублей») | а) `content_hash` нормализованных точек: совпал с последним снимком источника — обновить его `fetched_at`; б) всегда новый снимок; в) ключ по `init` | **а** | 7Timer пересчитывается реже, чем мы спрашиваем (F11), Open-Meteo — не каждый час; б плодит дубли. в не работает для Open-Meteo (нет времени прогона в ответе). Хеш по точкам, не по `raw`: в `raw` Open-Meteo есть `generationtime_ms`, он разный всегда (F12). |
| 4 | Хранение | а) 7 дней по `fetched_at`, очистка после успешного обновления своего источника; `raw` хранится; б) только последний снимок; в) без очистки | **а** | Ошибка не стирает кэш (очистка только при успехе, новый снимок не старше 7 дней). Неделя `raw` — материал для разбора причуд и будущей сверки прогноза; ~1–2 МБ. |
| 5 | Запрос Open-Meteo | а) UTC (без `timezone`), `hourly=cloud_cover,cloud_cover_low,cloud_cover_mid,cloud_cover_high,precipitation,wind_speed_10m`, `wind_speed_unit=ms`, `forecast_days=3`; б) как в `DATA-SOURCES.md` (`timezone=Europe/Belgrade`, `visibility`) | **а** — предложение к `DATA-SOURCES.md` | Местное время без смещения неоднозначно при переходе (F12); правило «время хранится в UTC». Осадки и ветер нужны правилам 6.3; `visibility` правилам не нужна. 3 дня — тот же горизонт, что у 7Timer. |
| 6 | 7Timer по HTTP | а) базовый адрес из env `SEVENTIMER_BASE_URL`; по умолчанию `https://www.7timer.info`, если `data-engineer` подтвердит валидный сертификат, иначе `http://www.7timer.info`; проверка TLS не отключается никогда; б) прокси; в) отказ от 7Timer | **а** | Запрос делает только `scheduler`, браузер к 7Timer не ходит — CSP этапа 7 его не касается (на странице — только ссылка `<a>`). Ключей и cookie нет; риск HTTP — подмена значений по пути: они проходят проверку диапазонов и выводятся экранированными, худший итог — неверный вердикт. Смена на HTTPS — значение env, без кода. **Итог проверки (2026-11-22, `https_probe.md`): HTTPS работает, сертификат валиден → по умолчанию `https://www.7timer.info`; `http://` — запасной вариант значением env (одна проба — слабая выборка по стабильности сертификата).** |
| 7 | Ошибки и повторы | как у Mars (F4): 500/502/503/504, таймаут, обрыв — до 3 попыток (паузы 5 и 10 с); прочие `5xx` — без повтора; `429` — без повтора; `4xx`/`3xx` — без повтора; тело не по формату — без повтора; тело > 2 МБ — ошибка формата | **как слева**; таймауты: 7Timer — connect 5 с, чтение 30 с; Open-Meteo — 5 с / 15 с | 7Timer медленный (F11); худший прогон 7Timer ≈ 2 мин ≪ 3 ч. Предел размера — защита памяти `scheduler` от чужого ответа. Классы — 6.4.4. |
| 8 | Нормализация | коды 7Timer → % облачности (середина интервала), ветер → нижняя граница интервала, м/с; всё в `apps/sky/sources/` | **как слева** | Одна шкала облачности для обоих источников и одни пороги; нижняя граница ветра делает пороги 8,0 и 10,8 м/с точными границами кодов 4 и 5. Таблицы — 6.4.1. |
| 9 | Какие дни | а) ближайшие пятница и суббота, окно которых ещё не кончилось (6.3.1б); б) «сегодня» + пт/сб; в) все дни из `OpeningHours` обсерватории | **а**, дни недели — константа `OBSERVING_WEEKDAYS = (5, 6)` | Так в `PLAN.md` (фича 3). Прогноз есть на ~3 дня вперёд (F11, решение 5): пока источники не покрывают окно, день показывается как «Још нема прогнозе» — честно, без прогноза из ниоткуда. **Уточнение по проверке источников (2026-11-22):** пятница получает вердикт со среды, суббота — с четверга (Open-Meteo покрывает окно пятницы со среды UTC, субботы — с четверга; у 7Timer нужен прогон ср 00 UTC и позже для пятницы, чт 00 UTC и позже для субботы); в среду суббота ещё `no_data`. |
| 10 | Окно наблюдений | из `OpeningHours` обсерватории на дату (сезон — `season_for`): начало — самое раннее `opens_at`, конец — самое позднее из `closes_at` или `opens_at + 3 ч`, если пусто | **как слева**, `DEFAULT_WINDOW_HOURS = 3` | В контенте `closes_at` пуст (F1); без длительности нет окна. 3 ч — типичный публичный вечер; вопрос 5. На странице выводится «Прогноза за 20:00–23:00» — это окно прогноза, не часы работы. |
| 11 | Покрытие окна источником | источник «покрывает» окно, если все ожидаемые точки окна (6.3.2) есть и в каждой известна облачность (у 7Timer — ещё прозрачность; seeing на покрытие не влияет — решение владельца 2026-11-22) | **как слева** | Иначе вердикт по половине окна. Неполный источник не участвует вовсе — правило простое и проверяемое. |
| 12 | Свёртка по окну | облачность, прозрачность (seeing в вердикте не участвует — решение 14) — среднее, округлённое до целого (половина вверх), и сравнение уже округлённого; ветер — максимум; осадки — «хоть одна точка» | **как слева** | Показанное число = сравниваемое (нет «70 %, но не 70»). Ветер и дождь портят вечер в любой час. |
| 13 | Два источника | «не посматрамо» — достаточно одного покрывающего источника; «посматрамо» — оба покрывают и оба «за»; один источник → не выше «под знаком питања» | **как слева** (как черновик F15: «или» для «нет», «и» для «да») | Посетитель едет через город: ошибка «посматрамо» дороже ошибки «под вопросом». Устаревший, но покрывающий снимок участвует (горизонт 72 ч), так что 7Timer должен лежать сутками, чтобы «посматрамо» исчезло. |
| 14 | Seeing и прозрачность | а) в вердикте: среднее ≥ 6 (seeing > 1,5″, прозрачность > 0,7 mag) → «под вопросом»; б) черновик: «посматрамо» только при ≤ 4; в) только подписи, без влияния | **а** | Обсерватория — в центре города, публика смотрит Луну и планеты; seeing 5 (1,25–1,5″) для этого хорош. Порог 4 из черновика (≥ 5 → «под вопросом»), по-видимому, увёл бы в «под вопросом» большинство ясных ночей — **не проверено**: распределение значений для Белграда смотрит `data-engineer` в фикстуре. Вопрос 2. | **Решение владельца 2026-11-22 (после проверки `data-engineer`, `docs/reports/stage-4-sources.md`): seeing на вердикт не влияет — только подпись в таблице; прозрачность — по варианту а) (≥ 6 → «под вопросом»).**
| 15 | Ветер | максимум в окне ≥ 8,0 м/с → «под вопросом», ≥ 10,8 м/с → «не посматрамо» (оба источника) | **как слева** | Правило самого общества: «само када је ведро и не дува ветар» (F1); в Белграде — кошава. Пороги совпадают с границами кодов 7Timer 4 и 5. Вопрос 3. |
| 16 | Луна и сумерки | этап 6 | **этап 6** | `PLAN.md`: «Луна учитывается в вердикте» — критерий этапа 6; Skyfield на этапе 4 не нужен, эфемерид в образе нет. Правка `ARCHITECTURE.md` §6. |
| 17 | Где считать вердикт | а) при запросе страницы чистой функцией по последним снимкам; б) в команде и хранить | **а**; кэша страниц нет, `CACHES` — LocMem без изменений (комментарий «stage 4 decision» убрать) | Вердикт зависит от `now` и от `OpeningHours`, которые правит волонтёр: хранимый устарел бы. Расчёт — две выборки и десятки точек. |
| 18 | Свежесть | по `fetched_at` последнего снимка источника: старше 3 интервалов (7Timer > 9 ч, Open-Meteo > 3 ч) — `stale`; снимка нет — `missing` | **как слева** | `ARCHITECTURE.md` §6. Устаревшие данные участвуют в вердикте (если покрывают окно), с пометкой; `SourceStatus` — для админки и этапа 5. |
| 19 | График или таблица | а) `<table>` + полоски CSS по классу уровня (`data-level` 0–10), без JS и без `style=`; б) inline SVG с сервера; в) Chart.js | **а** | Доступно (таблица с `caption`/`scope`), числа видны текстом, работает без JS, не мешает строгому CSP этапа 7 (нет `style=`-атрибутов). SVG — позже при желании, URL не меняется. |
| 20 | Виджет на главной | inclusion-тег `{% forecast_block %}` после hero; без HTMX | **как слева** | Как блоки этапов 2–3; HTMX-подгрузка ничего не даёт: данные уже в БД. |
| 21 | Меню | «Прогноза» (`nav-forecast`) вторым пунктом, 9 пунктов | **как слева** | Главная ценность сайта (`ARCHITECTURE.md` §1, принцип 3). `designer` проверяет, что 9 пунктов помещаются на 960 px. Вопрос 6. |
| 22 | URL | `/<lang>/prognoza/`, `sky:forecast` | **как слева** | Слаг латиницей, как `dogadjaji/`. |
| 23 | `scheduler` в dev | а) профиль compose `scheduler`: в dev не стартует без `--profile scheduler`; б) переменная «выключить обновления»; в) как есть | **а** | Иначе каждый `up` на машине разработки — живые запросы без «ок» (F6). На демо (`docker-compose.yml`) `scheduler` работает всегда. |
| 24 | Команды | `refresh_7timer`, `refresh_openmeteo`; любая ошибка (и неожиданная) → `SourceStatus.record_failure` и `CommandError`; запись снимка, очистка и `record_success` — одна транзакция | **как слева** | ADR 0002: ненулевой код видно в логах supercronic; ошибка не стирает кэш. |
| 25 | Админка | `SourceStatus`, `ForecastSnapshot` — только просмотр (Unfold `ModelAdmin`, без вкладок языков) | **как слева** | Данные пишут только команды. Волонтёру/владельцу видно, жив ли источник. |
| 26 | Ошибки источников посетителю | не показывать текст ошибки; только «ажурирано пре …» и пометку | **как слева** | Текст ошибки — служебный (адреса, статусы). |
| 27 | Подписи вердиктов | «Посматрамо» / «Под знаком питања» / «Не посматрамо»; плюс «Још нема прогнозе», «Нема јавног посматрања»; иконка ✓ ? ✕ — у каждого текст | **как слева** | Из макета (F7). Не только цвет (доступность). Заголовок виджета «Да ли посматрамо?» вместо «…вечерас…»: дни — пт/сб, не обязательно сегодня. |

## 4. Изменения контрактов
Нет: Mars API не затрагивается, `docs/MARS-API.md` не меняется.

Предложения к `docs/DATA-SOURCES.md` (файл `data-engineer`; вносит он после «ок» и проверки): запрос Open-Meteo — по решению 5; запрос 7Timer — схема по решению 6; таблицы шкал 6.4.1; раздел «Правила оценки» заменить текстом 6.3 (одобренным); причуды — по фикстурам.

## 5. ADR
После «ок» владельца пишет `architect`:
- **ADR 0009 «Прогноз для наблюдений: кэш внешних источников погоды»**. Контекст: F6, F11, F12, ADR 0002. Решение: `ForecastSnapshot` (сырой ответ + хеш) и `ForecastPoint` (нормализованные точки в UTC) в `apps.sky`, `SourceStatus` в `core`; хранение 7 дней, очистка только после успеха; идемпотентность по хешу точек; 7Timer по HTTP допустим только с сервера (TLS не отключается, HTTPS — значением env); Open-Meteo в UTC, с указанием источника и лицензии CC BY 4.0 на каждой странице с прогнозом; предел ответа 2 МБ; вердикт считается при запросе страницы, без кэша. Последствия: смена источника — новый модуль `sources/` и значение `source`, схема та же; Mars (этап 5) использует `SourceStatus`; dev-`scheduler` — по профилю.
- **Уточнение ADR 0002:** dev-`scheduler` в профиле compose `scheduler` (не стартует по умолчанию); поля `SourceStatus` (6.1); «не создаёт дублей» для прогноза — через `content_hash`.

Правки `docs/ARCHITECTURE.md` (пишет `architect` после «ок»): §3 — состав `apps/sky/` (6.6, 7), `core.SourceStatus`; §4 — `ForecastSnapshot`, `ForecastPoint`, `SourceStatus` по 6.1; §6 — запрос Open-Meteo в UTC, интервалы и `stale`, «Луна и сумерки — с этапа 6», ссылка на правила в `DATA-SOURCES.md`; §8 — сценарии 1 и 6 по 6.8; §9 — `SEVENTIMER_BASE_URL`, `OPEN_METEO_BASE_URL`, профиль `scheduler` в dev; §10 — ADR 0009.

## 6. Модель данных и поток

### 6.1 Модели
Общее: `verbose_name`/`help_text` — `gettext_lazy`, msgid английские; переводимых полей нет (`translation.py` не нужен). По одной миграции: `sky/0001_initial`, `core/0004_sourcestatus` — только схема, обратимые.

**`apps.core.SourceStatus`** (`verbose_name = _("Source status")`, plural `_("Source statuses")`)
| Поле | Тип | Примечание |
|---|---|---|
| `source` | `CharField(40, unique=True)` | ключ: `7timer`, `open-meteo` (этап 5 — `mars`) |
| `expected_interval` | `DurationField` | пишет команда при каждом запуске |
| `last_attempt_at` | `DateTimeField(null=True)` | |
| `last_success_at` | `DateTimeField(null=True)` | |
| `last_error_at` | `DateTimeField(null=True)` | |
| `last_error` | `CharField(500, blank=True)` | `"<ИмяКласса>: <сообщение>"`, обрезка до 500 |
| `consecutive_failures` | `PositiveIntegerField(default=0)` | |

`ordering = ["source"]`; `__str__` → `source`. Методы: `is_stale(now) -> bool` (`last_success_at is None` или `now − last_success_at > 3 × expected_interval`); classmethods `record_success(source, interval, now)` (создаёт или обновляет: `last_attempt_at = last_success_at = now`, `consecutive_failures = 0`, `expected_interval`), `record_failure(source, interval, now, message)` (`last_attempt_at = last_error_at = now`, `last_error`, `consecutive_failures += 1`, `expected_interval`). `STALE_FACTOR = 3`.

**`apps.sky.ForecastSnapshot`** (`verbose_name = _("Forecast snapshot")`; приложение `verbose_name = _("Sky")`)
| Поле | Тип | Примечание |
|---|---|---|
| `source` | `CharField(20, choices=Source)` | `SEVENTIMER = "7timer", "7Timer"`; `OPEN_METEO = "open-meteo", "Open-Meteo"` (метки — названия, не переводятся) |
| `fetched_at` | `DateTimeField` | время успешного получения или подтверждения (решение 3), UTC |
| `issued_at` | `DateTimeField(null=True, blank=True)` | `init` 7Timer; у Open-Meteo пусто |
| `content_hash` | `CharField(64)` | sha256 нормализованных точек + `issued_at` (6.5) |
| `raw` | `JSONField` | разобранное тело ответа без изменений |

`ordering = ["-fetched_at", "-pk"]`; индекс `sky_snapshot_source_fetched_ix` (`source`, `-fetched_at`). `__str__` → `"7Timer 2026-11-26 09:00Z"`.

**`apps.sky.ForecastPoint`** (`verbose_name = _("Forecast point")`)
| Поле | Тип | 7Timer | Open-Meteo |
|---|---|---|---|
| `snapshot` | `ForeignKey(ForecastSnapshot, CASCADE, related_name="points")` | | |
| `time` | `DateTimeField` | `init + timepoint` ч | `hourly.time` (UTC) |
| `cloud_cover` | `PositiveSmallIntegerField(null=True)` | код → % (6.4.1) | `cloud_cover` |
| `cloud_low`, `cloud_mid`, `cloud_high` | `PositiveSmallIntegerField(null=True)` | `None` | `cloud_cover_low/mid/high` |
| `precipitation_mm` | `DecimalField(5, 1, null=True)` | `None` | `precipitation` |
| `precipitation_type` | `CharField(10, choices=PrecipitationType, blank=True)` | `prec_type` | `""` |
| `wind_speed` | `DecimalField(4, 1, null=True)` | нижняя граница кода, м/с | `wind_speed_10m`, м/с |
| `seeing` | `PositiveSmallIntegerField(null=True)` | код 1–8 | `None` |
| `transparency` | `PositiveSmallIntegerField(null=True)` | код 1–8 | `None` |

`PrecipitationType`: `NONE = "none" "none"`, `RAIN = "rain" "rain"`, `SNOW = "snow" "snow"`, `FREEZING_RAIN = "frzr" "freezing rain"`, `ICE_PELLETS = "icep" "ice pellets"`. `ordering = ["time"]`. Ограничения: `sky_forecastpoint_unique_time` (`snapshot`, `time`); `sky_forecastpoint_cloud_range` — `cloud_cover`, `cloud_low`, `cloud_mid`, `cloud_high` в 0–100 или `NULL`; `sky_forecastpoint_seeing_range`, `sky_forecastpoint_transparency_range` — 1–8 или `NULL`.

### 6.2 Админка (Unfold `unfold.admin.ModelAdmin`, без своих шаблонов; `has_add/change/delete_permission` → `False`)
| Модель | `list_display` | `list_filter` | Прочее |
|---|---|---|---|
| `SourceStatus` | `source`, `last_success_at`, `last_error_at`, `consecutive_failures`, `is_stale_now` (boolean, «Stale») | — | детальная страница: все поля, `last_error` |
| `ForecastSnapshot` | `source`, `fetched_at`, `issued_at`, `point_count` (аннотация) | `source` | `date_hierarchy = "fetched_at"`; `raw` — только чтение; `ForecastPoint` в админке нет |

### 6.3 Правила предметной области
Время — UTC, показ — Europe/Belgrade (`BELGRADE`). «Округление» — до целого, половина вверх (`Decimal.quantize(ROUND_HALF_UP)`).

**6.3.1 Дни и окно** (`apps.sky.services`).
`observing_window(day: date) -> Window | None`: записи `OpeningHours` с `venue = observatory`, `day.isoweekday() in weekdays`, `season in ("all", season_for(day))`. Нет записей → `None`. `start` = `day` + самое раннее `opens_at` (Белград → UTC); `end` = самое позднее из (`day` + `closes_at`) или (`day` + `opens_at` + `DEFAULT_WINDOW_HOURS` ч), если `closes_at` пуст. `Window(start, end)` — aware UTC, `end` может быть в следующих сутках.

`observing_days(now: datetime) -> list[date]`: перебираем даты с `localdate(now)` вперёд; день `d` с `isoweekday() in OBSERVING_WEEKDAYS` берётся, если `observing_window(d).end > now` (окна нет — конец дня `d + 1` 00:00 по Белграду); результат — первые два таких дня.

Таблица **6.3.1а** (`OpeningHours`: R1 — обсерватория `[5, 6]` 20:00, пусто, `winter`; R2 — обсерватория `[5, 6]` 21:00, пусто, `summer`; R3 — планетарий `[6]` 19:00, `all`):
| # | Записи | `day` | Результат (UTC) |
|---|---|---|---|
| 1 | R1, R2, R3 | 2026-11-27 (пт) | 2026-11-27 19:00 – 22:00 |
| 2 | R1, R2, R3 | 2026-11-28 (сб) | 2026-11-28 19:00 – 22:00 |
| 3 | R1, R2, R3 | 2026-07-17 (пт, лето) | 2026-07-17 19:00 – 22:00 (21:00–00:00 CEST) |
| 4 | R1, R2, R3 | 2027-03-26 (пт, зима, до перехода 28.03) | 2027-03-26 19:00 – 22:00 |
| 5 | R1, R2, R3 | 2027-04-02 (пт, лето) | 2027-04-02 19:00 – 22:00 |
| 6 | R1, R2, R3 | 2026-11-26 (чт) | `None` |
| 7 | только R3 | 2026-11-28 | `None` (планетарий не считается) |
| 8 | R4 — обсерватория `[5]` 20:30–22:00, `all` | 2026-11-27 | 19:30 – 21:00 |
| 9 | R1 + R5 — обсерватория `[5]` 19:00–22:30, `winter` | 2026-11-27 | 18:00 – 22:00 (раннее 19:00, позднее 23:00 по умолчанию у R1) |

Таблица **6.3.1б** (записи R1, R2):
| # | `now` (Белград) | Дни |
|---|---|---|
| 1 | 2026-11-26 12:00 (чт) | 2026-11-27, 2026-11-28 |
| 2 | 2026-11-27 22:59 | 2026-11-27, 2026-11-28 |
| 3 | 2026-11-27 23:00 | 2026-11-28, 2026-12-04 |
| 4 | 2026-11-28 23:00 | 2026-12-04, 2026-12-05 |
| 5 | 2026-11-29 12:00 (вс) | 2026-12-04, 2026-12-05 |
| 6 | без записей, 2026-11-27 23:30 | 2026-11-27, 2026-11-28 |
| 7 | без записей, 2026-11-28 00:00 | 2026-11-28, 2026-12-04 |

**6.3.2 Ожидаемые точки окна.** Open-Meteo — `expected_hours(window)`: целые часы UTC от начала часа, в котором `start`, до начала часа, в котором `end`, включительно. 7Timer — `expected_points(window)`: часы UTC, кратные 3, с `start − 90 мин < t < end + 90 мин` (точка 7Timer представляет ±1,5 ч).
| Окно (UTC) | `expected_hours` | `expected_points` |
|---|---|---|
| 19:00–22:00 | 19, 20, 21, 22 | 18, 21 |
| 19:30–21:00 | 19, 20, 21 | 21 (18:00 = `start − 90 мин` не входит: строго больше) |
| 18:00–21:00 | 18, 19, 20, 21 | 18, 21 |
| 19:30–22:30 | 19, 20, 21, 22 | 21 (18:00 не входит: строго больше) |
| 22:00–01:00 | 22, 23, 00, 01 | 21, 00 |

Источник **покрывает** окно, если для каждой ожидаемой точки есть точка его последнего снимка с тем же `time` и в ней `cloud_cover` не `None` (у 7Timer ещё `transparency` не `None`; `seeing` на покрытие не влияет — решение владельца 2026-11-22). Используется только последний снимок источника (по `fetched_at`), в том числе устаревший.

**6.3.3 Вердикт** — `apps.sky.verdict.evaluate(window, open_meteo_points, seventimer_points) -> Verdict` (чистая функция; на входе — точки последних снимков, функция сама отбирает ожидаемые). `Verdict(code, reasons: tuple[Reason, ...])`, `Reason(code, cloud: int | None, wind: int | None, source: str | None)`.
1. `covering` — источники, покрывающие окно. Пусто → `no_data`, причины `(not_yet,)`.
2. По каждому покрывающему: `cloud_s` = округлённое среднее `cloud_cover` ожидаемых точек; `wind_s` = максимум известных `wind_speed` (нет известных — `None`); осадки: Open-Meteo — хоть один `precipitation_mm ≥ 0.1`; 7Timer — хоть один `precipitation_type` из `rain`, `snow`, `frzr`, `icep`. 7Timer ещё: `transparency_m` — округлённое среднее (`seeing` в вердикте не участвует, только показывается).
3. `cloud` = максимум `cloud_s`, `cloud_source` — его источник (равенство → Open-Meteo); `wind` = максимум `wind_s` (сравнивается без округления; в тексте — округлённое).
4. Причины «не посматрамо», по порядку: `precipitation` (осадки у любого); `cloudy` (`cloud ≥ 70`); `wind_strong` (`wind ≥ 10.8`). Есть хоть одна → `no_go`.
5. Иначе причины «под вопросом», по порядку: `partly_cloudy` (`cloud > 30`); `wind` (`wind ≥ 8.0`); `transparency_poor` (7Timer покрывает и `transparency_m ≥ 6`); `single_source` (покрывает один источник; `source` — он). Есть хоть одна → `maybe`.
6. Иначе → `go`, причины `(clear,)` с `cloud`.
Параметры причин: `cloudy`, `partly_cloudy` — `cloud`, `source = cloud_source`; `clear` — `cloud`; `wind`, `wind_strong` — округлённый `wind`; `single_source` — `source`. Имена источников — `"7Timer"`, `"Open-Meteo"`.

Сводная таблица порогов (рекомендация; вопросы 1–4):
| Величина | Источник | Свёртка в окне | «Посматрамо» требует | «Не посматрамо», если |
|---|---|---|---|---|
| облачность, % | Open-Meteo `cloud_cover`; 7Timer `cloudcover` → % | округлённое среднее | ≤ 30 у каждого | ≥ 70 у любого |
| осадки | Open-Meteo `precipitation`, мм; 7Timer `prec_type` | хоть одна точка | нет | ≥ 0,1 мм или тип из `rain`, `snow`, `frzr`, `icep` (неизвестный тип → `""` → сухо; 6.3.3 п. 2 — норма) |
| ветер, м/с | Open-Meteo `wind_speed_10m`; 7Timer `wind10m.speed` → нижняя граница | максимум | < 8,0 | ≥ 10,8 |
| seeing (код, 1 — лучше) | 7Timer | — (только показ в таблице) | на вердикт не влияет (решение владельца 2026-11-22 по данным `data-engineer`: зимой seeing 6 — норма для Белграда) | — |
| прозрачность (код, 1 — лучше) | 7Timer | округлённое среднее | ≤ 5 | — |
| источники | — | — | оба покрывают окно | хватает одного |

**6.3.4 Граничные случаи `evaluate`** — окно 2026-11-27 19:00Z–22:00Z. База: Open-Meteo (часы 19, 20, 21, 22): `cloud_cover` `[10, 10, 10, 10]`, `precipitation_mm` `0.0` ×4, `wind_speed` `3.0` ×4; 7Timer (18, 21): `cloudcover`-коды `[2, 2]` (→ 13 %), `seeing` `[3, 3]`, `transparency` `[3, 3]`, ветер-коды `[2, 2]` (→ 0.3), `prec_type` `none`. В строке — только отличия от базы. «ОМ» — Open-Meteo, «7Т» — 7Timer.
| # | Отличия | `code` | Причины |
|---|---|---|---|
| 1 | — | `go` | `clear(13)` |
| 2 | ОМ облачность `[30, 30, 30, 30]`, 7Т коды `[3, 3]` (25) | `go` | `clear(30)` |
| 3 | ОМ `[30, 30, 30, 31]` (30,25 → 30) | `go` | `clear(30)` |
| 4 | ОМ `[30, 30, 31, 31]` (30,5 → 31) | `maybe` | `partly_cloudy(31, ОМ)` |
| 5 | ОМ `[69, 69, 69, 70]` (69,25 → 69) | `maybe` | `partly_cloudy(69, ОМ)` |
| 6 | ОМ `[69, 69, 70, 70]` (69,5 → 70) | `no_go` | `cloudy(70, ОМ)` |
| 7 | 7Т коды `[6, 7]` ((63 + 75) / 2 = 69) | `maybe` | `partly_cloudy(69, 7Т)` |
| 8 | 7Т коды `[7, 7]` (75) | `no_go` | `cloudy(75, 7Т)` |
| 9 | 7Т коды `[4, 4]` (38) | `maybe` | `partly_cloudy(38, 7Т)` |
| 10 | ОМ `[40, 40, 40, 40]`, 7Т `[4, 4]` (38) | `maybe` | `partly_cloudy(40, ОМ)` |
| 11 | ОМ `[38, 38, 38, 38]`, 7Т `[4, 4]` (38, равенство) | `maybe` | `partly_cloudy(38, ОМ)` |
| 12 | ОМ осадки `[0.0, 0.0, 0.1, 0.0]` | `no_go` | `precipitation` |
| 13 | ОМ осадки `[0.0, 0.0, 0.0, 0.0]` (база) | `go` | `clear(13)` |
| 14 | 7Т `prec_type` `[none, rain]` | `no_go` | `precipitation` |
| 15 | 7Т `prec_type` `[icep, none]` | `no_go` | `precipitation` |
| 16 | ОМ ветер `[3.0, 3.0, 7.9, 3.0]` | `go` | `clear(13)` |
| 17 | ОМ ветер `[3.0, 3.0, 8.0, 3.0]` | `maybe` | `wind(8)` |
| 18 | ОМ ветер `[3.0, 10.7, 3.0, 3.0]` | `maybe` | `wind(11)` |
| 19 | ОМ ветер `[3.0, 10.8, 3.0, 3.0]` | `no_go` | `wind_strong(11)` |
| 20 | 7Т ветер-коды `[2, 4]` (8.0) | `maybe` | `wind(8)` |
| 21 | 7Т ветер-коды `[5, 2]` (10.8) | `no_go` | `wind_strong(11)` |
| 22 | ОМ ветер `None` ×4 | `go` | `clear(13)` |
| 23 | 7Т seeing `[5, 5]` | `go` | `clear(13)` |
| 24 | 7Т seeing `[5, 6]` (5,5 → 6) | `go` | `clear(13)` (seeing не влияет) |
| 25 | 7Т прозрачность `[6, 5]` (5,5 → 6) | `maybe` | `transparency_poor` |
| 26 | 7Timer нет | `maybe` | `single_source(ОМ)` |
| 27 | Open-Meteo нет | `maybe` | `single_source(7Т)` |
| 28 | у ОМ нет часа 21:00 | `maybe` | `single_source(7Т)` |
| 29 | у ОМ `cloud_cover` 22:00 = `None` | `maybe` | `single_source(7Т)` |
| 30 | у 7Т `seeing` 21:00 = `None` (было `-9999`) | `go` | `clear(13)` (seeing не влияет на покрытие) |
| 31 | у 7Т нет точки 18:00 | `maybe` | `single_source(ОМ)` |
| 32 | обоих нет | `no_data` | `not_yet` |
| 33 | 7Timer нет, ОМ `[80, 80, 80, 80]` | `no_go` | `cloudy(80, ОМ)` |
| 34 | ОМ осадки `[0.5, 0.0, 0.0, 0.0]`, ОМ облачность `[75 ×4]`, 7Т ветер-коды `[5, 5]` | `no_go` | `precipitation`, `cloudy(75, ОМ)`, `wind_strong(11)` |
| 35 | ОМ облачность `[40 ×4]`, ОМ ветер `[9.0 ×4]`, 7Т seeing `[6, 6]`, прозрачность `[7, 7]` | `maybe` | `partly_cloudy(40, ОМ)`, `wind(9)`, `transparency_poor` |
| 36 | 7Timer нет, ОМ облачность `[40 ×4]`, ветер `[9.0 ×4]` | `maybe` | `partly_cloudy(40, ОМ)`, `wind(9)`, `single_source(ОМ)` |
| 37 | точки вне окна: ОМ 18:00 и 23:00 с облачностью 100 и осадками 5.0; 7Т 15:00 и 00:00 с кодом 9 и `rain` | `go` | `clear(13)` |

**6.3.5 Тексты** (msgid английские, `sr` — предложение для `content-editor`; `%%` — знак процента в python-format).
| Ключ | msgid | `sr` |
|---|---|---|
| `go` | `Observing` | Посматрамо |
| `maybe` | `Uncertain` | Под знаком питања |
| `no_go` | `Not observing` | Не посматрамо |
| `no_data` | `No forecast yet` | Још нема прогнозе |
| `no_session` | `No public observing` | Нема јавног посматрања |
| `clear` | `Clear sky: %(cloud)s%% cloud cover, no precipitation, little wind.` | Ведро: облачност %(cloud)s%%, без падавина, слаб ветар. |
| `precipitation` | `Precipitation is expected.` | Очекују се падавине. |
| `cloudy` | `Overcast: %(cloud)s%% cloud cover (%(source)s).` | Облачно: %(cloud)s%% неба (%(source)s). |
| `wind_strong` | `Strong wind: about %(wind)s m/s.` | Јак ветар: око %(wind)s m/s. |
| `partly_cloudy` | `Partly cloudy: %(cloud)s%% cloud cover (%(source)s).` | Делимично облачно: %(cloud)s%% неба (%(source)s). |
| `wind` | `Windy: about %(wind)s m/s.` | Ветровито: око %(wind)s m/s. |
| `transparency_poor` | `Hazy sky (poor transparency).` | Измаглица (слаба прозрачност неба). |
| `single_source` | `Only one forecast source is available (%(source)s).` | Доступан је само један извор прогнозе (%(source)s). |
| `not_yet` | `The forecast for this evening is not available yet; it appears about three days ahead.` | Прогноза за ово вече још није доступна — појављује се око три дана унапред. |
| `no_session` | `The observatory has no public observing on this day.` | Опсерваторија тог дана нема јавно посматрање. |
| заголовок страницы | `Observing forecast` | Прогноза за посматрање |
| меню | `Forecast` | Прогноза |
| заголовок виджета | `Are we observing?` | Да ли посматрамо? |
| ссылка виджета | `Detailed forecast` | Детаљна прогноза |
| окно | `Forecast for %(start)s–%(end)s` | Прогноза за %(start)s–%(end)s |
| имя дня | `%(weekday)s, %(date)s` | (тот же порядок) → «Петак, 27. новембар 2026» |
| обновлено | `%(source)s: updated %(age)s ago` | %(source)s: ажурирано пре %(age)s |
| нет снимка | `%(source)s: no data yet` | %(source)s: још нема података |
| устарело | `Some forecast data is out of date; the latest received data is shown.` | Део прогнозе није ажуран; приказани су последњи примљени подаци. |
| пусто | `The forecast is not available right now.` | Прогноза тренутно није доступна. |
| источники | `Forecast sources:` | Извори прогнозе: |
| оговорка | `This is an estimate based on weather forecasts; the decision to observe is made on the evening itself. Please check by phone.` | Ово је процена на основу прогнозе; о посматрању се одлучује истог вечери. Проверите телефоном. |
| таблица ОМ | `Cloud cover by layer, hourly (Open-Meteo)`; столбцы `Time`, `Total`, `Low`, `Middle`, `High`, `Wind, m/s`, `Precipitation, mm` | Облачност по слојевима, по сатима (Open-Meteo); Време, Укупно, Ниски, Средњи, Високи, Ветар, m/s, Падавине, mm |
| таблица 7Т | `Seeing and transparency, every 3 hours (7Timer)`; `Time`, `Clouds`, `Seeing`, `Transparency`, `Precipitation` | Seeing и прозрачност, на свака 3 сата (7Timer); Време, Облачност, Seeing, Прозрачност, Падавине |
| шкалы | `pgettext("seeing", …)` и `pgettext("transparency", …)`: `excellent` (1–2), `good` (3–4), `average` (5), `poor` (6–8) | одличан/добар/просечан/лош; одлична/добра/просечна/лоша |
| осадки | `none`, `rain`, `snow`, `freezing rain`, `ice pellets` (метки `PrecipitationType`) | нема, киша, снег, ледена киша, ледена зрна |

`cloud_level(percent)` = `percent // 10` (0…10); `None` → нет атрибута. Числа: `%` и проценты — целые; ветер и осадки в таблице — один знак (`floatformat:1`, на `sr` запятая); в причинах ветер — целое.

**6.3.6 Свежесть** (`apps.sky.services.source_freshness(snapshot, source, now)`; `REFRESH_INTERVALS = {"7timer": 3 ч, "open-meteo": 1 ч}`; та же граница у `SourceStatus.is_stale`):
| Источник | `now − fetched_at` | `state` |
|---|---|---|
| 7timer | 8 ч 59 мин | `fresh` |
| 7timer | 9 ч 0 мин | `fresh` |
| 7timer | 9 ч 1 мин | `stale` |
| open-meteo | 3 ч 0 мин | `fresh` |
| open-meteo | 3 ч 1 мин | `stale` |
| любой | снимка нет | `missing` |
Для `SourceStatus.is_stale` (AC-4) — та же таблица с `last_success_at` вместо `fetched_at` и `expected_interval` = интервал источника; `last_success_at = None` → `True`. `age_label` = `timesince(fetched_at, now, depth=1)`. `forecast-stale` выводится, если хоть один источник `stale`.

**6.3.7 Набор S1** (`tests/sky_factories.py`, `FORECAST_NOW` = 2026-11-26 11:00Z). `OpeningHours`: обсерватория `[5, 6]`, 20:00, `closes_at` пуст, `all`.
- Open-Meteo, `fetched_at` 2026-11-26 10:30Z, часы 2026-11-26 00:00Z … 2026-11-28 23:00Z (72); по умолчанию облачность 50 (low 50, mid 0, high 0), ветер 4.0, осадки 0.0. Пт 27, 19–22Z: облачность `[10, 10, 20, 20]` (15), low `[0, 0, 5, 5]`, mid `[0, 0, 0, 0]`, high `[10, 10, 15, 15]`, ветер `[2.0, 2.5, 3.0, 3.5]`. Сб 28, 19–22Z: облачность `[80, 85, 90, 85]` (85), low `[70, 80, 85, 80]`, mid `[20, 20, 30, 20]`, high `[0, 0, 0, 0]`, ветер 5.0.
- 7Timer, `fetched_at` 2026-11-26 09:00Z, `issued_at` 2026-11-26 00:00Z, точки 03Z 26-го … 00Z 29-го (24); по умолчанию код облачности 5 (50), seeing 4, прозрачность 4, ветер-код 2, `none`. Пт 18Z, 21Z: коды `[2, 2]`, seeing `[3, 4]`, прозрачность `[3, 3]`. Сб 18Z, 21Z: коды `[7, 7]` (75), seeing `[5, 5]`, прозрачность `[5, 5]`.
- Ожидается: пт — `go`, `clear(15)` → «Ведро: облачность 15%, без падавина, слаб ветар.»; сб — `no_go`, `cloudy(85, Open-Meteo)` → «Облачно: 85% неба (Open-Meteo).»; оба источника `fresh` («пре 30 минута», «пре 2 сата»).
- Варианты: **S1-stale** — 7Timer `fetched_at` = now − 9 ч 1 мин; **S1-nosat** — `weekdays = [5]`; **S1-short** — точки обоих источников только до 2026-11-27 23:00Z; **S1-empty** — снимков нет.

### 6.4 Источники (`apps/sky/sources/`)

**6.4.1 Шкалы 7Timer** (подтверждено `data-engineer` 2026-11-22 по документации 7Timer и фикстуре, `docs/reports/stage-4-sources.md`; 1 — лучше; константы в `seventimer.py`):
| Код | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|
| `cloudcover`, интервал % | 0–6 | 6–19 | 19–31 | 31–44 | 44–56 | 56–69 | 69–81 | 81–94 | 94–100 |
| → `CLOUD_COVER_PERCENT` | 3 | 13 | 25 | 38 | 50 | 63 | 75 | 88 | 97 |
| `seeing`, ″ | < 0,5 | 0,5–0,75 | 0,75–1 | 1–1,25 | 1,25–1,5 | 1,5–2 | 2–2,5 | > 2,5 | — |
| `transparency`, mag | < 0,3 | 0,3–0,4 | 0,4–0,5 | 0,5–0,6 | 0,6–0,7 | 0,7–0,85 | 0,85–1 | > 1 | — |
| `wind10m.speed`, м/с | < 0,3 | 0,3–3,4 | 3,4–8,0 | 8,0–10,8 | 10,8–17,2 | 17,2–24,5 | 24,5–32,6 | > 32,6 | — |
| → `WIND_SPEED_LOWER_BOUND` | 0.0 | 0.3 | 3.4 | 8.0 | 10.8 | 17.2 | 24.5 | 32.6 | — |

**6.4.2 Запросы.** Координаты — `SiteSettings.load()`, 4 знака после точки.
- 7Timer: `GET {SEVENTIMER_BASE_URL}/bin/astro.php?lon=20.4503&lat=44.8233&ac=0&unit=metric&output=json&tzshift=0`.
- Open-Meteo: `GET {OPEN_METEO_BASE_URL}/v1/forecast?latitude=44.8233&longitude=20.4503&hourly=cloud_cover,cloud_cover_low,cloud_cover_mid,cloud_cover_high,precipitation,wind_speed_10m&wind_speed_unit=ms&forecast_days=3` (без `timezone` — GMT).
- Заголовки: `User-Agent: adrb-site/<APP_VERSION>`, `Accept: application/json`; `follow_redirects=False`; TLS проверяется.
- Настройки (`config/settings/base.py`, env, в `.env.example` закомментированы): `SEVENTIMER_BASE_URL` (по умолчанию `https://www.7timer.info` — HTTPS подтверждён `data-engineer` 2026-11-22, `tests/fixtures/upstream/7timer/https_probe.md`; было `http://www.7timer.info`; на `https://…` — по итогу `data-engineer`, решение 6), `OPEN_METEO_BASE_URL` = `https://api.open-meteo.com`; в `config/settings/test.py` — те же значения явно. Ссылки на сайтах источников для страницы — константы `SEVENTIMER_SITE_URL` (пока `http://www.7timer.info/`: главная по HTTPS не проверялась), `OPEN_METEO_SITE_URL` = `https://open-meteo.com/`, `OPEN_METEO_LICENSE_URL` = `https://creativecommons.org/licenses/by/4.0/` в `apps/sky/sources/__init__.py`.

**6.4.3 Разбор и фикстуры.**
- **Правдоподобие (уточнение тимлида по ревью этапа, 2026-11-22; иначе «правильный по форме», но пустой ответ сохранялся как успех и затирал кэш):** `parse_astro(data, *, now)` и `parse_forecast(data, *, now)` получают `now`; 7Timer — `init` в `[now − 2 сут, now + 1 сут]`, `timepoint` ≤ 400; Open-Meteo — `hourly.time` не пуст, каждое время в `[now − 2 сут, now + 16 сут]`; у обоих — хотя бы одна точка в `[now, now + 3 сут]`; `OverflowError`, `decimal.InvalidOperation` и т. п. внутри разбора → `SourceFormatError` (значение вне диапазона поля — `None`). Нарушение → `SourceFormatError`: кэш не трогается, ошибка видна в `SourceStatus`.
- **HTTP (по security-ревью):** общий дедлайн чтения ответа 60 с (`SourceUnavailable`); базовые адреса из env проверяются при старте (`http`/`https`, без userinfo, query, fragment; `http` — предупреждение в лог); страница и виджет читают точки только в интервале окон показываемых дней.
- `seventimer.parse_astro(payload: object, *, now: datetime) -> SourceForecast` и `open_meteo.parse_forecast(payload: object, *, now: datetime) -> SourceForecast`; `SourceForecast(issued_at: datetime | None, raw: object, points: tuple[NormalizedPoint, ...])`, `NormalizedPoint` — поля `ForecastPoint` без `snapshot` (`apps/sky/sources/types.py`). Клиенты `SevenTimerClient`, `OpenMeteoClient`: `from_settings()`, `fetch(lat: Decimal, lon: Decimal) -> SourceForecast`, параметры конструктора `timeout`, `connect_timeout`, `max_attempts=3`, `backoff_seconds=5.0`, `max_bytes=2_000_000`; контекстный менеджер.
- 7Timer: тело читается как JSON независимо от `Content-Type`; верхний уровень — объект с `init` (строка из 10 цифр, UTC) и непустым списком `dataseries`, иначе `SourceFormatError`; у элемента без целого `timepoint` ≥ 0 — элемент пропускается; повтор времени → `SourceFormatError`; значения вне шкал 6.4.1 (в том числе `-9999`) → `None`; `prec_type` вне 5 значений → `""`. Если `data-engineer` подтвердит `product: "astro"` — другое значение → `SourceFormatError`.
- Open-Meteo: `hourly` — объект с `time` и шестью массивами той же длины; `hourly_units.wind_speed_10m == "m/s"`; `utc_offset_seconds` отсутствует или 0 — иначе `SourceFormatError`; время — `YYYY-MM-DDTHH:MM` → UTC; облачность — число 0–100 (дробное округляется), иначе `None`; осадки и ветер — число ≥ 0 → `Decimal` с 1 знаком, иначе `None`.
- Записанные фикстуры (`qa-engineer`, `/record-fixtures`): `tests/fixtures/upstream/7timer/astro_kalemegdan.json` (24 точки, не обрезать), `7timer/https_probe.md` (что ответил HTTPS-запрос: статус, сертификат, тело совпадает или нет — без тела); `tests/fixtures/upstream/open_meteo/forecast_kalemegdan.json` (72 часа, не обрезать), `open_meteo/error_400_bad_variable.json`. В `README.md` каждого каталога — дата, запрос, статус, `Content-Type`.
- Синтетика: 7Timer — `synthetic_missing_values.json` (`-9999` в `seeing`, код облачности 0 и 10, `prec_type: "hail"`), `synthetic_empty_dataseries.json`, `synthetic_bad_init.json`, `synthetic_duplicate_timepoint.json`, `synthetic_not_json.txt`; Open-Meteo — `synthetic_nulls.json`, `synthetic_length_mismatch.json`, `synthetic_wrong_units.json` (`km/h`), `synthetic_local_time.json` (`utc_offset_seconds: 3600`), `synthetic_error_429.json`.

**6.4.4 Ошибки** (`apps/sky/sources/http.py`; `SourceError(message, status)` — база):
| Ответ | Класс | Повтор |
|---|---|---|
| `200`, разобран | — | — |
| `200`, не JSON / не по формату 6.4.3 / тело > `max_bytes` | `SourceFormatError` | нет |
| `500`, `502`, `503`, `504`, таймаут, обрыв | `SourceUnavailable` | до 3 попыток, паузы `backoff`, `2 × backoff` |
| прочие `5xx` | `SourceUnavailable` | нет |
| `429` | `SourceRateLimited` (`retry_after`) | нет |
| прочие `4xx`, `3xx`; неверный базовый адрес | `SourceRequestError` (у Open-Meteo — с `reason` из тела) | нет |
| `1xx`, `2xx` кроме `200` | `SourceFormatError` | нет |

### 6.5 Команды, расписание, хранение
- `apps/sky/management/commands/refresh_7timer.py`, `refresh_openmeteo.py` — общий код в `apps.sky.services.refresh_source(source, client_factory, now)`. Поток: `now = timezone.now()` → координаты → `fetch` → в одной транзакции `store_snapshot(source, forecast, now) -> tuple[ForecastSnapshot, bool]`, удаление снимков источника с `fetched_at < now − SNAPSHOT_RETENTION` (`timedelta(days=7)`), `SourceStatus.record_success(source, REFRESH_INTERVALS[source], now)`. Любое исключение → `record_failure(…, f"{type(exc).__name__}: {exc}")` вне транзакции и `CommandError` (ненулевой код), кэш не меняется.
- `store_snapshot`: `content_hash` = sha256 от JSON `{"issued_at": ISO|null, "points": [точки по времени, все поля, Decimal — строкой]}` с `sort_keys=True`; совпал с последним снимком источника → обновить его `fetched_at` (и `raw`), вернуть `(snapshot, False)`; иначе новый снимок с точками (`bulk_create`) → `(snapshot, True)`.
- stdout (английский), одна строка: `7timer: 24 points, issued 2026-11-26T00:00Z, snapshot 12 (new)` / `… (confirmed)`; у Open-Meteo — `issued -`.
- `infra/crontab` (UTC):
  ```
  7 * * * *     python /app/manage.py refresh_openmeteo
  23 */3 * * *  python /app/manage.py refresh_7timer
  ```
  Минуты не нулевые — не в пик нагрузки источников; Open-Meteo — 24 запроса в сутки, 7Timer — 8 (с повторами не больше 72 и 24).
- `docker-compose.dev.yml`: у `scheduler` — `profiles: ["scheduler"]`; комментарий в шапке: `docker compose -f docker-compose.dev.yml --profile scheduler up -d` — включить обновления в dev (живые запросы).

### 6.6 URL, views, шаблоны, контекст
`apps/sky/urls.py` (`app_name = "sky"`), `include` внутри `i18n_patterns`; `sky:forecast` — в `StaticSitemap`.
| Путь | URL-имя | Шаблон | Контекст | `<title>` |
|---|---|---|---|---|
| `/<lang>/prognoza/` | `sky:forecast` | `sky/forecast.html` | `forecast`, `meta_description` | `Observing forecast` |

`meta_description` msgid: `Will the sky be clear on Friday and Saturday? Observing forecast for the public observatory in Belgrade: clouds, wind, seeing and transparency.`

**Inclusion tag:** `apps/sky/templatetags/sky_tags.py` — `{% forecast_block %}` → `sky/_home_forecast.html`, контекст `forecast`, `forecast_url`. На главной — сразу после hero; из `#soon` убрать «Forecast for observing».

**Сервис:** `apps.sky.services.forecast_overview(now) -> ForecastOverview`:
- `ForecastOverview`: `days: tuple[DayForecast, ...]` (два), `sources: tuple[SourceFreshness, ...]` (7Timer, Open-Meteo), `is_empty: bool` (снимков нет ни одного), `has_stale: bool`.
- `DayForecast`: `date`, `name_label` («Петак, 27. новембар 2026»), `window` (`Window | None`), `window_label` («Прогноза за 20:00–23:00» или `""`), `state` (`go`, `maybe`, `no_go`, `no_data`, `no_session`), `state_label`, `reasons: tuple[ReasonView, ...]` (`code`, `text`), `open_meteo_hours: tuple[HourRow, ...]`, `seventimer_points: tuple[PointRow, ...]`.
- `HourRow`: `time` (aware, Белград), `cloud_cover`, `cloud_low`, `cloud_mid`, `cloud_high`, `cloud_level`, `wind_speed`, `precipitation_mm` — по ожидаемым часам, отсутствующее — `None`. `PointRow`: `time`, `cloud_cover`, `cloud_level`, `seeing`, `seeing_label`, `transparency`, `transparency_label`, `precipitation_label`.
- `SourceFreshness`: `source`, `name`, `site_url`, `fetched_at`, `state` (`fresh`, `stale`, `missing`), `text` (строка 6.3.5).
- При `is_empty` дни не считаются (`days = ()`).

**Шаблоны** (`frontend-dev`): `sky/forecast.html`; partials `sky/_forecast_days.html` (список дней: имя, окно, бейдж, причины; общий для страницы и виджета), `sky/_home_forecast.html`, `sky/_hours_open_meteo.html`, `sky/_points_7timer.html`, `sky/_sources.html` (свежесть, пометка, ссылки, лицензия, оговорка — на странице и в виджете). Таблицы — `<table>` с `<caption>`, `<th scope>`, в обёртке `.table-wrap`; время — `<time datetime>` со смещением Белграда; полоска облачности — класс и `data-level`, без `style=`. Без `|safe`. Ссылки на источники — обычные `<a href>`, без `target`.

**Меню** (`components/site_header.html`): `home`, `sky:forecast` «Forecast» (`nav-forecast`), `events:list`, `blog:list`, `society:schedule`, `society:prices`, `society:telescopes`, `society:about`, `society:contact`.

### 6.7 `data-testid`
- шапка: `nav-forecast` (+ восемь существующих);
- корень страницы: `page-forecast`; виджет: `forecast-verdict` (как в макете), `forecast-link`;
- день: `forecast-day` (`data-date="YYYY-MM-DD"`, `data-verdict` = `state`), `forecast-day-name`, `forecast-window`, `verdict-badge`, `verdict-reasons` (`<ul>`), `verdict-reason` (`data-reason` = код причины);
- таблицы: `forecast-hours-open-meteo`, `forecast-points-7timer`, строки `forecast-hour` (`data-time` = ISO UTC), ячейка облачности `cloud-cell` (`data-level`); строки 7Timer — `forecast-point` (`data-time` = ISO UTC; уточнение тимлида по макету, 2026-11-22); в таблице 7Timer столбца ветра нет (код 7Timer — не м/с; ветер — в таблице Open-Meteo).
- источники: `forecast-sources`, `source-updated` (`data-source`, `data-state`), `forecast-stale`, `forecast-empty`, `source-link-7timer`, `source-link-open-meteo`, `source-license-open-meteo`, `forecast-disclaimer`.
Существующие `data-testid` не меняются.

### 6.8 e2e-сценарии (текст для `ARCHITECTURE.md` §8)
- **1.** «Посетитель открывает главную → видит прогноз на пятницу/субботу и вердикт.» ORM: `OpeningHours` обсерватории `[5, 6]`, 20:00, `closes_at` пуст, `all`; снимки обоих источников с `fetched_at` = сейчас − 30 мин, точки на 9 суток от начала сегодняшних суток UTC (Open-Meteo — каждый час, 7Timer — каждые 3 ч UTC): в пятницу по Белграду — облачность 10 / код 2, seeing 3, прозрачность 3, ветер 3.0 / код 2, без осадков; в субботу — облачность 85 / код 7; в остальные дни — 50 / код 5. e2e время не фиксирует: какие два дня покажет сайт, тест не вычисляет, а проверяет по `data-date` каждого `forecast-day`. `/sr/` → `forecast-verdict` виден; ровно 2 `forecast-day`; пятница → `data-verdict="go"`, `verdict-badge` «Посматрамо», `verdict-reason[data-reason="clear"]`; суббота → `no_go`, «Не посматрамо», `verdict-reason[data-reason="cloudy"]` содержит «85%» и «Open-Meteo»; `source-link-7timer`, `source-link-open-meteo` видны с `href` по 6.4.2. Клик `forecast-link` → `/sr/prognoza/`, `page-forecast`, у пятницы `forecast-hours-open-meteo` — 4 строки `forecast-hour`, `forecast-points-7timer` — не пусто. `/en/prognoza/` → «Observing», «Not observing».
- **6.** «Источник прогноза недоступен → сайт показывает последние данные с пометкой, без ошибки.» Вариант А: данные сценария 1, но снимок 7Timer с `fetched_at` = сейчас − 10 ч и `SourceStatus("7timer")` с `last_error_at` = сейчас − 5 мин, `last_error` = `"SourceUnavailable: 7Timer returned HTTP 503"`, `consecutive_failures` = 3. `/sr/` и `/sr/prognoza/` → ответ `200`, нет `pageerror`; вердикты дней как в сценарии 1; `source-updated[data-source="7timer"]` — `data-state="stale"`, текст содержит «10»; `forecast-stale` виден; текста «503» и «SourceUnavailable» на страницах нет. Вариант Б: снимков нет → на главной и `/sr/prognoza/` `forecast-empty`, ссылки на источники видны, `200`. Отказ самой команды (`refresh_7timer` при `503`) проверяют integration-тесты (AC-18), не e2e.

### 6.9 Поток
`scheduler` (supercronic, `infra/crontab`) → `refresh_openmeteo` (каждый час) / `refresh_7timer` (каждые 3 ч) → `OpenMeteoClient`/`SevenTimerClient` (`httpx`, таймауты, повторы, предел 2 МБ) → `parse_*` (нормализация в `NormalizedPoint`, UTC) → транзакция: `ForecastSnapshot` + `ForecastPoint` (или подтверждение по хешу), очистка > 7 дней, `SourceStatus.record_success`; ошибка → `record_failure`, кэш не тронут, ненулевой код. Страница и виджет → `forecast_overview(now)` → последние снимки (2 выборки + точки) + `OpeningHours` → `observing_days` → `observing_window` → `evaluate` → шаблоны. Внешних запросов со страниц нет.

## 7. Задания ролям и общие имена
Порядок: «ок» владельца на спецификацию и раздел 9 → **параллельно:** `qa-engineer` — `/record-fixtures 7timer`, `open-meteo` (запросы 1–4), затем тесты правил (AC-4, AC-11…AC-15 — по спецификации, не по коду); `designer`; `backend-dev` (модели, `SourceStatus`, админка, окно и дни, `evaluate`, view и тег — сразу; клиенты и разбор — после фикстур); `devops`; `architect` (ADR 0009, `ARCHITECTURE.md`) → **после фикстур:** `data-engineer` (внутри `/budget`: фикстуры + запросы 5–9) → тимлид разбирает расхождения (AC-44; при расхождении в шкалах или полях — стоп `backend-dev`/`qa-engineer` по разбору до правки 6.4) → `frontend-dev` (после макета) + `e2e-qa` → `content-editor` (`/translations`) → `tech-writer` → `/check` → `reviewer` + `security-reviewer` → живой прогон AC-45 (запросы 10–11) → скриншоты → коммит.

Параллельные прогоны pytest — разные `TEST_DB_NAME`: `backend-dev` — `test_adrb_backend`, `qa-engineer` — `test_adrb_qa`, `e2e-qa` — `test_adrb_e2e`, `/check` — по умолчанию.

| Роль | Задача | Файлы |
|---|---|---|
| data-engineer | Внутри `/budget before data-engineer этап 4` … `after`. По фикстурам `tests/fixtures/upstream/7timer/`, `open_meteo/` и документации (запросы 5–9) — подтвердить или опровергнуть F11, F12 и 6.4.1: формат, `init` и сетку 3 ч UTC, направление шкал seeing/прозрачности, `-9999`, `Content-Type`, HTTPS 7Timer (по `https_probe.md`), время Open-Meteo в GMT, `null`, единицы, формат ошибки; условия использования и точный текст указания источника (Open-Meteo, 7Timer). Распределение seeing/прозрачности в фикстуре (для решения 14). Обновить `DATA-SOURCES.md`: запросы 6.4.2, шкалы, причуды, снять «не проверено» со ссылкой на фикстуру, раздел «Правила оценки» = одобренный 6.3. Отчёт: что подтверждено, что нет, расхождения со спецификацией. Сеть — только запросы 5–9 | `docs/DATA-SOURCES.md`, `docs/reports/stage-4-sources.md` |
| qa-engineer | (1) `/record-fixtures 7timer`, `open-meteo`: `scripts/record_fixtures.py` — источники `7timer`, `open-meteo` (запросы 1–4, координаты-константы, пауза ≥ 2 с, без повторов; HTTPS 7Timer — только записать итог в `https_probe.md`), `README.md`, синтетика 6.4.3 (AC-32). (2) AC-1…AC-31: правила (unit), разбор и HTTP (unit, `respx`), модели, команды, админка, окно и дни (integration), страница и главная (views); фикстура `freeze_forecast_now`, фабрики S1. Обновить тесты меню (8 → 9) и `#soon` | `scripts/record_fixtures.py`, `tests/fixtures/upstream/7timer/**`, `tests/fixtures/upstream/open_meteo/**`, `tests/conftest.py`, `tests/sky_factories.py`, `tests/unit/test_forecast_verdict.py`, `tests/unit/test_forecast_sources.py`, `tests/unit/test_forecast_formatting.py`, `tests/unit/test_source_status.py`, `tests/integration/test_forecast_models.py`, `tests/integration/test_forecast_windows.py`, `tests/integration/test_refresh_commands.py`, `tests/integration/test_forecast_admin.py`, `tests/views/test_forecast_page.py`, `tests/views/test_home.py`, `tests/views/test_seo.py`, `tests/views/test_society_pages.py` |
| backend-dev | Приложение `apps.sky` по 6.1–6.6: модели, миграция, `admin.py`, `sources/` (`__init__.py`, `types.py`, `http.py`, `seventimer.py`, `open_meteo.py`), `verdict.py`, `services.py`, `formatting.py` (тексты 6.3.5, метки шкал), `views.py`, `urls.py`, `templatetags/sky_tags.py`, команды; `core.SourceStatus` + миграция + админка; `StaticSitemap` + `sky:forecast`; настройки `SEVENTIMER_BASE_URL`, `OPEN_METEO_BASE_URL`, `INSTALLED_APPS`, комментарий `CACHES`; `.env.example`. Клиенты и разбор — по фикстурам `qa-engineer`; найденное расхождение с 6.4 — стоп и отчёт тимлиду | `apps/sky/**`, `apps/core/models.py`, `apps/core/admin.py`, `apps/core/migrations/0004_sourcestatus.py`, `apps/core/sitemaps.py`, `config/settings/base.py`, `config/settings/test.py`, `config/urls.py`, `.env.example` |
| designer | Макет страницы «Прогноза» и виджета по 6.6–6.7: дни со всеми пятью состояниями (бейдж: иконка + текст + цвет `--ok/--maybe/--no`, нейтральный для `no_data`/`no_session`), причины, окно; таблицы по слоям и 7Timer с полосками облачности по `data-level` (без `style=`), `.table-wrap` на 360 px; блок источников (свежесть, пометка «устарело», ссылки, лицензия, оговорка); пустое состояние; меню из 9 пунктов на 960 px. Светлая/тёмная, 360 px | `design/forecast.html`, `design/home.html`, `design/README.md` |
| frontend-dev | Шаблоны 6.6 по макетам, меню, главная (блок после hero, `#soon` без прогноза), CSS. Правила ADR 0003 (без `|safe`, кнопки — `<button>`); `<time datetime>` со смещением; таблицы с `caption`/`scope` | `templates/sky/forecast.html`, `_forecast_days.html`, `_home_forecast.html`, `_hours_open_meteo.html`, `_points_7timer.html`, `_sources.html`, `templates/home.html`, `templates/components/site_header.html`, `static/css/main.css` |
| e2e-qa | AC-34…AC-38: сценарии 1 и 6 (6.8), axe, 360 px, отсутствие внешних запросов; данные — ORM (фабрика точек на 9 суток) | `e2e/pages/forecast_pages.py`, `e2e/test_forecast.py`, `e2e/test_accessibility.py`, `e2e/test_mobile_layout.py`, `e2e/conftest.py`, `e2e/README.md` |
| content-editor | `/translations`: строки 6.3.5 (`sr` — предложения из таблицы, можно улучшить, смысл не менять), `pgettext` `seeing`/`transparency`, метки моделей и админки (`Source status`, `Forecast snapshot`, `Sky`, `Stale` …) | `locale/sr/LC_MESSAGES/django.po`/`.mo`, `locale/en/LC_MESSAGES/django.po`/`.mo` |
| devops | `infra/crontab` (6.5); профиль `scheduler` в `docker-compose.dev.yml` с комментарием; проверка `supercronic -test` (AC-33). `Dockerfile`, `docker-compose.yml` не меняются | `infra/crontab`, `docker-compose.dev.yml` |
| tech-writer | README: страница прогноза, команды `refresh_7timer`/`refresh_openmeteo` (ручной запуск — живые запросы), `--profile scheduler` в dev, переменные `SEVENTIMER_BASE_URL`, `OPEN_METEO_BASE_URL` | `README.md` |
| architect | После «ок»: ADR 0009, уточнение ADR 0002, правки `ARCHITECTURE.md` (раздел 5) | `docs/adr/0009-*.md`, `docs/adr/0002-*.md`, `docs/ARCHITECTURE.md` |
| тимлид | `PLAN.md` (отметки, журнал), вопросы к обществу в `CONTENT.md` (вопрос 11); AC-32, AC-43…AC-45; при смене имени каталога фикстур — `.claude/skills/record-fixtures/SKILL.md` | `docs/PLAN.md`, `docs/CONTENT.md`, `.claude/skills/record-fixtures/SKILL.md` |
| reviewer | Ревью всего этапа, AC-39, AC-40 | — |
| security-reviewer | Нужен: исходящие запросы сервера (фиксированные хосты из env, HTTP у 7Timer, TLS, редиректы, предел размера), разбор чужого JSON, данные источников в шаблонах и в админке (`raw`), новая публичная страница, текст ошибок не утекает, профиль `scheduler` | — |

**Общие имена на стыке** (все — раздел 6):
- приложение `apps.sky` (`verbose_name` «Sky»); модели `ForecastSnapshot` (`Source`: `"7timer"`, `"open-meteo"`), `ForecastPoint` (`PrecipitationType`), `core.SourceStatus`; поля 6.1; ограничения `sky_forecastpoint_unique_time`, `sky_forecastpoint_cloud_range`, `sky_forecastpoint_seeing_range`, `sky_forecastpoint_transparency_range`; индекс `sky_snapshot_source_fetched_ix`; `SourceStatus.is_stale`, `record_success`, `record_failure`, `STALE_FACTOR`;
- `apps.sky.sources`: `SevenTimerClient`, `OpenMeteoClient`, `parse_astro`, `parse_forecast`, `SourceForecast`, `NormalizedPoint`, `CLOUD_COVER_PERCENT`, `WIND_SPEED_LOWER_BOUND`, ошибки `SourceError`, `SourceUnavailable`, `SourceRateLimited`, `SourceRequestError`, `SourceFormatError`; `SEVENTIMER_SITE_URL`, `OPEN_METEO_SITE_URL`, `OPEN_METEO_LICENSE_URL`;
- `apps.sky.verdict`: `evaluate`, `Verdict`, `Reason`, коды вердиктов `go`, `maybe`, `no_go`, `no_data`, `no_session` и причин 6.3.5; `apps.sky.services`: `Window`, `observing_window`, `observing_days`, `expected_hours`, `expected_points`, `forecast_overview`, `source_freshness`, `store_snapshot`, `refresh_source`, `OBSERVING_WEEKDAYS`, `DEFAULT_WINDOW_HOURS`, `REFRESH_INTERVALS`, `SNAPSHOT_RETENTION`; `apps.sky.formatting`: `reason_text`, `seeing_label`, `transparency_label`, `precipitation_label`, `cloud_level`;
- команды `refresh_7timer`, `refresh_openmeteo`; настройки `SEVENTIMER_BASE_URL`, `OPEN_METEO_BASE_URL`; профиль compose `scheduler`;
- URL `sky:forecast`; контекст `forecast`, `forecast_url`, `meta_description`; тег `{% forecast_block %}` (`{% load sky_tags %}`); шаблоны 6.6; `data-testid` 6.7;
- тесты: `freeze_forecast_now`, `tests/sky_factories.py` (S1 и варианты), каталоги фикстур `tests/fixtures/upstream/7timer/`, `open_meteo/`.

## 8. Проверка и бюджет
### 8.1 Сборка и глазами
- `/check` полностью; `/translations`.
- После живого прогона AC-45 — встроенный браузер (`http://localhost:8100`): главная и `/prognoza/` × `sr` светлая × 360/1280 — 4; × `sr-latn` и `en`, светлая, 1280 — 4; × `sr` тёмная 360 — 2; админка: списки `SourceStatus` и `ForecastSnapshot`, 1280 — 2. Итого 12 (AC-42). Состояния stale и «пусто» на живых данных не воспроизводятся — их показывают e2e (AC-35, AC-36) и, при желании, скриншоты e2e по `E2E_SCREENSHOTS_DIR`.

### 8.2 Ручная проверка владельца
Не требуется сверх «ок» на правила (вопросы 1–5): вердикт проверяется тестами, живой прогон — тимлид (AC-45).

### 8.3 Бюджет
- `architect`: этот запуск ~170k токенов (+0–1 % недельного лимита, как спецификации этапов 2–3); второй после «ок» — ADR 0009, уточнение 0002, `ARCHITECTURE.md`, ~70k (≤ 1 %).
- `data-engineer`: один запуск — чтение двух фикстур (~10k), до 5 страниц документации (страница документации Open-Meteo большая — до ~30k), правка `DATA-SOURCES.md` и отчёт; оценка 60–90k токенов, **1–2 %** недельного лимита, внутри `/budget before|after`. Повторный запуск — только если тимлид после разбора расхождений попросит (≤ 30k).
- Основной расход этапа — пары разработки (`backend-dev` + `qa-engineer`: 37 строк правил и ~30 AC). Оценки — не измерения; учёт — `/budget`.

## 9. Внешние запросы
Одно «ок» на весь список. Все — только чтение, без ключей, `User-Agent` `adrb-site/fixtures` (запись) или `adrb-site/<версия>` (команды), один поток, пауза ≥ 2 с.

| # | Кто | Запрос | Сколько | Зачем |
|---|---|---|---|---|
| 1 | qa-engineer (`/record-fixtures 7timer`) | `GET http://www.7timer.info/bin/astro.php?lon=20.4503&lat=44.8233&ac=0&unit=metric&output=json&tzshift=0` | 1 (+ до 2 при таймауте) | фикстура `astro_kalemegdan.json` |
| 2 | qa-engineer | тот же запрос по `https://www.7timer.info/…` | 1 | работает ли HTTPS с валидным сертификатом (`https_probe.md`, решение 6) |
| 3 | qa-engineer (`/record-fixtures open-meteo`) | `GET https://api.open-meteo.com/v1/forecast?latitude=44.8233&longitude=20.4503&hourly=cloud_cover,cloud_cover_low,cloud_cover_mid,cloud_cover_high,precipitation,wind_speed_10m&wind_speed_unit=ms&forecast_days=3` | 1 | фикстура `forecast_kalemegdan.json` |
| 4 | qa-engineer | тот же с `hourly=cloud_cover,bogus_variable` | 1 | фикстура ошибки `error_400_bad_variable.json` |
| 5 | data-engineer | документация 7Timer: `http://www.7timer.info/doc.php?lang=en` или вики `https://github.com/Yeqzids/7timer-issues/wiki/Wiki` | 1–2 | шкалы, `init`, сетка, условия |
| 6 | data-engineer | `https://open-meteo.com/en/docs` | 1 | переменные, единицы, время, `null` |
| 7 | data-engineer | `https://open-meteo.com/en/terms` | 1 | некоммерческое использование, лимиты |
| 8 | data-engineer | `https://open-meteo.com/en/licence` | 1 | точный текст указания источника, CC BY 4.0 |
| 9 | — | резерв `data-engineer`: одна страница по ссылке из 5–8, если там нет ответа | 0–1 | с отчётом, какая |
| 10 | тимлид (AC-45) | `docker compose … exec web python manage.py refresh_7timer` | 1 (с повторами ≤ 3) | живой прогон |
| 11 | тимлид (AC-45) | `… refresh_openmeteo` | 1 (с повторами ≤ 3) | живой прогон |

Итого: к 7Timer — 3 (до 7 с повторами), к Open-Meteo API — 3 (до 5), документация — до 6 страниц. **Не нужны:** PyPI (новых пакетов нет, `Dockerfile` не меняется), Mars API, adrb.org, GitHub (пуш — отдельное «ок»). Dev-`scheduler` после этапа не стартует сам (решение 23): живые обновления в dev — только по `--profile scheduler`, на демо — этап 7.

## 10. Вопросы владельцу
1. **Правила вердикта** (6.3.3, таблица порогов): облачность — среднее по окну, «посматрамо» ≤ 30 % у обоих источников, «не посматрамо» ≥ 70 % у любого; осадки в любой час → «не посматрамо»; «посматрамо» — только если оба источника покрывают окно, иначе не выше «под знаком питања». — Рекомендую да. Если «посматрамо» и по одному источнику — строки 26–31 таблицы 6.3.4 становятся `go`; ошибочных «посматрамо» станет больше при падении 7Timer.
2. **Seeing и прозрачность:** влияют на вердикт только при плохих значениях (среднее ≥ 6: seeing хуже 1,5″, прозрачность хуже 0,7 mag) → «под знаком питања». — Рекомендую да (обсерватория в центре города, смотрят Луну и планеты). Если как в черновике (≤ 4 для «посматрамо») — порог 5 вместо 6, по-видимому, больше «под вопросом» в ясные ночи (проверит `data-engineer`); если только подписи — причины `seeing_poor`/`transparency_poor` исчезают. **Решение владельца 2026-11-22 (после проверки `data-engineer`): seeing — только подпись, причины `seeing_poor` нет; прозрачность — среднее ≥ 6 → «под знаком питања» (решение 14, 6.3).**
3. **Ветер:** максимум в окне ≥ 8 м/с → «под знаком питања», ≥ 10,8 м/с → «не посматрамо» — по правилу самого общества «само када … не дува ветар» (кошава). — Рекомендую да. Если ветер не учитывать — убрать `wind`/`wind_strong`, из запроса Open-Meteo — `wind_speed_10m`.
4. **Названия вердиктов:** «Посматрамо» / «Под знаком питања» / «Не посматрамо» (из макета) + оговорка «это оценка по прогнозу, решение — в тот же вечер, проверьте по телефону». — Рекомендую да. Если «Не посматрамо» звучит как решение общества — «Лоши услови» / «Bad conditions».
5. **Длительность окна**, когда у часов работы нет закрытия (сейчас так у обсерватории): 3 часа от открытия (зима 20:00–23:00, лето 21:00–00:00). — Рекомендую да; вопрос к обществу о реальном конце — в `CONTENT.md`. Если 2 часа — `DEFAULT_WINDOW_HOURS = 2`, таблицы 6.3.1–6.3.2 пересчитываются.
6. **Меню:** пункт «Прогноза» вторым, всего 9. — Рекомендую да. Если не в меню — только виджет на главной и ссылка из него; тест меню остаётся на 8.
7. **Дни:** ближайшие пятница и суббота; прогноз появляется примерно за 3 дня: пятница получает вердикт со среды, суббота — с четверга (уточнено 2026-11-22 по проверке источников), до этого — «Још нема прогнозе». — Рекомендую да. Если нужен прогноз всегда — Open-Meteo на 7 дней (только облачность), вердикт для дальних дней не выше «под вопросом» — +правила и AC.
8. **Хранение:** снимки за 7 дней вместе с сырым ответом, очистка после успешного обновления; одинаковые ответы не дублируются. — Рекомендую да. Если только последний снимок — меньше строк, но нечем разбирать причуды задним числом.
9. **7Timer по HTTP**, если HTTPS у него не работает (запрос только с сервера, браузер к 7Timer не ходит; адрес — переменная окружения). — Рекомендую да. Если «только HTTPS» и HTTPS не работает — без 7Timer нет seeing/прозрачности и «посматрамо» не бывает (решение 13): тогда менять источник — отдельная задача. **Итог 2026-11-22: HTTPS у 7Timer работает — по умолчанию `https://`, HTTP — только запасной значением env.**
10. **dev-`scheduler` выключен по умолчанию** (профиль compose): живые запросы в dev — только когда вы сами включите `--profile scheduler`; на демо работает всегда. — Рекомендую да. Если оставить как есть — каждый `up` в dev — 24 запроса в сутки к Open-Meteo и 8 к 7Timer без отдельного «ок».
11. **Вопросы к обществу** (в `CONTENT.md`): до которого часа идёт публичное наблюдение; во сколько принимается решение «смотрим или нет» (в макете — 18:00); какой ветер считается «дува ветар». — Рекомендую записать сейчас; ответы меняют только константы.
12. **Луна и сумерки** — в вердикте с этапа 6, на этапе 4 их нет. — Рекомендую да (так в `PLAN.md`). Если нужна пометка «яркая Луна» уже сейчас — Skyfield и эфемериды в образ на этапе 4 (+`devops`, +PyPI).
13. **Внешние запросы раздела 9** (7Timer — 3, Open-Meteo — 3, документация — до 6 страниц) — одним «ок». — Если запись фикстур не одобрена — разбор пишется по синтетике из памяти (F11, F12), «не проверено» остаётся, AC-32 и AC-43 не выполнены, этап не закрывается.
