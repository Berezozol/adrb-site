# Этап 5. Марс сегодня (фича 4) — спецификация

Статус: одобрено владельцем 2026-11-22 (все вопросы раздела 10 — по рекомендациям, внешние запросы раздела 9 — одним «ок»)
Автор: architect. База: `001fa7f`. Issue: #6 (метка `stage:5`).

## 0. Цель и границы
- **Цель:** посетитель на главной и на странице «Марс данас» видит свежие снимки марсоходов Perseverance и Curiosity — по одному кадру на камеру, с солом, датой, камерой, авторством (`credit`) и ссылкой на снимок в Mars API. Снимки обновляются по расписанию; если Mars API или хост картинок недоступен, сайт показывает последние снимки с пометкой «ажурирано пре …», без ошибки.
- **Входит:**
  - модель `mars.MarsPhoto` (кэш последних полных кадров, ≤ 50 на марсоход) и её админка (просмотр + «скрыть кадр»);
  - команда `refresh_mars` на клиенте этапа 1: 2 запроса к Mars API, отбор, запись в БД, скачивание и уменьшение превью на сервере (решение 1), `SourceStatus` `mars` и `mars-images`; строка в `infra/crontab`;
  - правило отбора для показа (чистые функции, 6.3) и сервисы страницы и блока главной;
  - страница `/<lang>/mars/` (`mars:today`), блок `mars-strip` на главной вместо пункта «Mars today» в `#soon`, пункт меню «Марс» (10 пунктов);
  - деградация: устарело / нет данных / Mars API недоступен / `429`; текст ошибок посетителю не показывается;
  - SEO по образцу этапов 3–4; `apps/mars/apps.py` — `verbose_name` через gettext;
  - правки `docs/MARS-API.md` (раздел 4, только после «ок»), контрактные тесты на новое, `/mars-contract` в конце;
  - e2e-сценарии 7 и 8 (новые, текст — 6.8), axe, 360 px; ADR 0010.
- **Не входит:** архив снимков, галерея по солам и выбор сола/даты, страница отдельного снимка на нашем сайте, полноразмерные кадры с нашего сервера (только превью ≤ 800 px), `srcset` из нескольких размеров, HTMX-подгрузка, JSON-LD `ImageObject` и `og:image` из снимка, новые ручки Mars API, ручки `/rovers/{rover}` и `/manifest` (по-прежнему не используются), CSP (этап 7), мониторинг `SourceStatus` (этап 7).
- **Готово, когда** (из `docs/PLAN.md`, с уточнениями): снимки обновляются по расписанию — строка `refresh_mars` в `infra/crontab` (AC-41), команда покрыта integration-тестами (AC-11…AC-24), живой прогон в dev (AC-44); при выключенном Mars API сайт показывает последние снимки без ошибки — integration (AC-13, AC-14), views (AC-30), e2e-сценарий 8 (AC-39); контрактные тесты зелёные на фикстурах и `/mars-contract` на живом сервисе (AC-36, AC-37).

## 1. Факты
| # | Факт | Источник |
|---|---|---|
| F1 | Ручка: `GET /api/v2/rovers/{rover}/photos?sample_type=full&per_page=50`, по запросу на марсоход за запуск; ответ отсортирован `sol DESC, taken_at DESC, id DESC`; `items: []` — не ошибка; бюджет запуска — 2 запроса, ≤ 6 с повторами; `429` — прекратить запросы до следующего запуска; ошибка не стирает кэш. | `docs/MARS-API.md` |
| F2 | Клиент этапа 1 готов: `MarsApiClient.from_settings()`, `recent_full_photos(rover) -> MarsApiPhotoPage`, `photo_page_url(id)`, ошибки `MarsApiUnavailable` / `MarsApiRateLimited` (`retry_after`) / `MarsApiRequestError` / `MarsApiContractError`; повторы `tenacity` только 500/502/503/504 и сеть. Клиент **не** проверяет совпадение `rover` и `sample_type`; **предела размера ответа и общего дедлайна нет** (у клиентов этапа 4 — 2 МБ и 60 с). | `apps/mars/sources/mars_api.py` |
| F3 | Фикстура Perseverance (2026-11-21): 50 кадров, солы 2024–2032, камеры `SKYCAM` 3, `SUPERCAM_RMI` 6, `MCZ_LEFT` 20, `MCZ_RIGHT` 21; `credit` у всех непустой (3 варианта); `images.small/medium/large` = `…_320.jpg` / `…_800.jpg` / `…_1200.jpg`, `img_src` — PNG; `width`×`height` 1056×1024, 1648×1200, 2048×2048; `source.link` у всех. | `tests/fixtures/upstream/mars_api/photos_full_perseverance.json` |
| F4 | Фикстура Curiosity: 50 кадров, солы 5073–5079, 10 камер (`NAV_LEFT_B`/`NAV_RIGHT_B`, `FHAZ_*_B`, `RHAZ_*_B`, `MAST_LEFT`/`MAST_RIGHT`, `CHEMCAM_RMI`, `MARDI`); `images.small/medium/large` и `width`/`height` — `null` у всех; `img_src` — полный JPG; `credit` у всех непустой. | `photos_full_curiosity.json` |
| F5 | Все URL картинок в обеих фикстурах — `https://mars.nasa.gov/…` (300 + 150 вхождений, другого хоста нет). Доступны ли они сейчас, какого размера файлы Curiosity, есть ли редиректы — **не проверено** (внешних запросов в этой работе не было). | фикстуры |
| F6 | В фикстуре Perseverance порядок ответа один раз расходится с `(sol, taken_at, id) DESC` (позиция 29: `1751` перед `1753` при равном `taken_at`) — секунды в `taken_at`, уточнение этапа 1 к AC-5. Сайт сортирует сам. | фикстура, `docs/proposals/stage-1.md` AC-5 |
| F7 | Стерео-пары: левая и правая камеры одного прибора снимают почти одинаковые кадры с одинаковым `taken_at` (`NAV_LEFT_B`/`NAV_RIGHT_B` — оба 20:11:34Z; `MAST_LEFT`/`MAST_RIGHT` — 17:28:56Z; `MCZ_LEFT`/`MCZ_RIGHT` — 09:21:53Z/09:21:51Z). | фикстуры |
| F8 | `core.SourceStatus` с `record_success` / `record_failure` / `is_stale` (`STALE_FACTOR = 3`) уже есть; ключ `mars` объявлен в `ARCHITECTURE.md` §4 и ADR 0002. Образец команды — `apps/sky/management/commands/_refresh.py` (`CommandError` с `"<source>: <Class>: <msg>"`). | `apps/core/models.py`, ADR 0002 |
| F9 | `infra/crontab`: `7 * * * *` Open-Meteo, `23 */3 * * *` 7Timer, комментарий «Later stages add: refresh_mars (stage 5)». В dev `scheduler` — профиль compose, живые запросы только с `--profile scheduler`. | `infra/crontab`, `ARCHITECTURE.md` §9 |
| F10 | Медиа: `MEDIA_ROOT = BASE_DIR / "media"`, Caddy отдаёт `/media/*` из общего тома `adrb_media`; `scheduler` в `docker-compose.yml` монтирует тот же том. В тестах `default` storage — `InMemoryStorage`. Pillow, лимит 50 Мп, `delete_file_after_commit` — `apps/core/images.py` (ADR 0006). | `config/settings/*.py`, `docker-compose.yml`, `infra/Caddyfile` |
| F11 | Макет главной уже содержит блок `mars-strip` (`data-testid="mars-strip"`): 4 `<figure>`, подпись «Сол · камера» и `.credit`, строка «Ажурирано пре 3 сата · Mars API»; `design/README.md`: «`<img>` с `alt` на двух языках, `loading="lazy"`, заданные width/height (aspect 4:3)». Страницы Марса в макетах нет. | `design/home.html` стр. 514–523, `design/README.md` стр. 41, 52 |
| F12 | Главная: `#soon` содержит «Mars today» и «Sky over Belgrade tonight»; `tests/views/test_home.py` и `test_forecast_page.py` проверяют «Mars today» в `#soon`. Меню — 9 пунктов `nav-*`; на < 960 px меню свёрнуто кнопкой «Мени», на ≥ 960 px — строка с `flex-wrap: wrap`. | `templates/home.html`, `site_header.html`, `static/css/main.css` стр. 86–101 |
| F13 | `apps/mars/apps.py`: `verbose_name = "Mars"` — без gettext (из ревью этапа 1). | код |
| F14 | Лимит Mars API — 60/мин, 2000/ч с IP; веб-страница `{base}/photos/{id}` — вне лимита, `200 text/html`. На демо `refresh_mars` может ходить во внутренний адрес (`http://host.docker.internal:8000`, этап 1, решение 9) — тогда ссылка `{MARS_API_BASE_URL}/photos/{id}` для посетителя не годится. | `docs/MARS-API.md`, `docs/proposals/stage-1.md` |
| F15 | e2e-сценариев для Марса в `ARCHITECTURE.md` §8 и `e2e/README.md` нет (есть 1–6). | документы |

## 2. Критерии приёмки
Общее для unit/integration/views: время зафиксировано — **`MARS_NOW` = 2026-11-22 12:00 Europe/Belgrade (= 11:00Z)**, новая фикстура `freeze_mars_now` в `tests/conftest.py`. Данные для правил и страниц — фабрики `tests/mars_factories.py` по набору **M1** (6.3.4); записанные фикстуры Mars API — для команды. Картинки для превью генерирует тест (Pillow, в памяти). Сеть закрыта: `respx` с `assert_all_mocked=True`, база Mars API `https://mars-api.test`, хост картинок `https://mars.nasa.gov`, `backoff_seconds=0`. Сербские строки — 6.6.3 (переводит `content-editor`; до перевода views-тесты на `/sr/` падают — порядок работ, раздел 7). HTML сравнивается разбором (`tests/html_helpers.py`).

| AC | Вход → результат | Кто проверяет | Слой |
|---|---|---|---|
| AC-1 | `migrate mars zero` → таблицы `mars_marsphoto` нет; `migrate` → есть; `makemigrations --check` → новых нет | qa-engineer | integration |
| AC-2 | `MarsPhoto`: `credit=""` → `IntegrityError` (`mars_photo_credit_nonempty`); второй с тем же `api_id` → `IntegrityError`; `rover="spirit"` → `IntegrityError` (`mars_photo_rover_valid`); `preview` задан, `preview_width` пуст → `IntegrityError` (`mars_photo_preview_dims`); `preview=""` и размеры заданы → `IntegrityError`; `preview=""` и оба размера `NULL` → сохраняется | qa-engineer | integration |
| AC-3 | `apps.get_app_config("mars").verbose_name` под `override("sr")` → «Марс», `("en")` → «Mars»; главная админки на `sr` содержит раздел «Марс» | qa-engineer | integration |
| AC-4 | `camera_group(code)` по таблице 6.3.2 → значения таблицы | qa-engineer | unit |
| AC-5 | `select_display(M1)` → Perseverance `[101, 103, 104]`, Curiosity `[201, 203, 204, 205, 206]` (по `api_id`, в этом порядке); кадры `102, 105, 106, 107, 108, 109, 202` не выбраны; M1-tie (`taken_at` 202 = 201) → в группе `NAV_B` выбран 202 | qa-engineer | unit |
| AC-6 | `select_home(...)` на M1 → `[101, 103, 201, 203]`; на M1-short (Curiosity только `201`) → `[101, 103, 104, 201]`; на пустом входе → `[]` | qa-engineer | unit |
| AC-7 | `download_candidates(M1, limit=24)` → `[108, 109]`; `limit=1` → `[108]`; кадр без `credit` или скрытый в кандидаты не попадает | qa-engineer | unit |
| AC-8 | `rover_freshness(rover, fetched_at, now)` по таблице 6.3.5 → `state` и `text` таблицы (`sr`, `en`) | qa-engineer | unit |
| AC-9 | `accept_photos(rover, page)` (6.3.1) на записанных фикстурах → 50 из 50 для обоих; `preview_source` у Perseverance — `images.medium` (`…_800.jpg`), у Curiosity — `img_src`; синтетика: `credit` `null`, `""`, `"   "` → кадр отброшен; `source.link` `javascript:alert(1)` или `ftp://x` → `source_link = ""`; `img_src`/превью не `https://` → кадр отброшен; кадр с `rover="curiosity"` в ответе `perseverance` или `sample_type="subframe"` → `MarsApiContractError` на весь ответ | qa-engineer | unit |
| AC-10 | `store_rover_photos("perseverance", photos, now)` на фикстуре → 50 строк, поля по 6.1 (`taken_at` UTC, `camera_code`, `camera_name`, `credit`, `image_url`, `full_image_url`, `source_link`, `fetched_at = now`, `preview = ""`); повтор с тем же набором через 3 ч → 0 новых, 50 обновлено, `fetched_at` = новое время, `is_hidden` и `preview` сохранены; набор без 10 старых и с 1 новым → 10 строк удалены (их файлы превью удалены после коммита), 1 добавлена; у кадра сменился `image_url` → `preview` сброшен, файл удалён; строки Curiosity не тронуты | qa-engineer | integration |
| AC-11 | `call_command("refresh_mars")` на обеих записанных фикстурах + `GET https://mars.nasa.gov/…` → JPEG 1200×900 → код 0; 100 строк; ровно 9 запросов к хосту картинок (по одному на группу камер, 6.3.4-Ф): превью у `api_id` 1723130, 2, 1731 (Perseverance) и 1732097, 1731053, 1724399, 1721234, 196, 8 (Curiosity), у остальных `preview = ""`; у каждого превью ширина ≤ 800, размеры в полях = размеры файла; `SourceStatus("mars")` и `("mars-images")`: `last_success_at = now`, `expected_interval = 3 ч`, `consecutive_failures = 0`; stdout — три строки по 6.5 | qa-engineer | integration |
| AC-12 | Запросы к Mars API в AC-11: ровно 2 (`perseverance`, затем `curiosity`), query ровно `sample_type=full&per_page=50`, `User-Agent: adrb-site/<APP_VERSION>`; к хосту картинок — `User-Agent` тот же | qa-engineer | integration |
| AC-13 | Mars API недоступен: `perseverance` → `503` ×3, `curiosity` → фикстура → `CommandError`; запросов к Mars API 4; строки Perseverance (заранее 50) — без изменений, включая `fetched_at`; Curiosity записан, превью скачаны; `SourceStatus("mars")`: `last_error` начинается с `MarsApiUnavailable: perseverance:` и содержит `503`, `consecutive_failures` +1, `last_success_at` прежний. Сетевой сбой (`httpx.ConnectError` ×3 на оба) → 6 запросов, кэш обоих не тронут | qa-engineer | integration |
| AC-14 | `429` (`Retry-After: 17`) на `perseverance` → **1** запрос к Mars API, `curiosity` не запрашивается; кэш не тронут; `last_error` = `"MarsApiRateLimited: perseverance: Mars API returned HTTP 429 (rate_limited); curiosity: skipped after 429"`; `CommandError`. `429` на `curiosity` → 2 запроса, Perseverance записан | qa-engineer | integration |
| AC-15 | Нарушение контракта (фикстура без ключа `credit` у одного кадра; кадр с чужим `rover`) у `perseverance` → 1 запрос на марсоход, кэш Perseverance не тронут, Curiosity записан, `last_error` начинается с `MarsApiContractError: perseverance:` | qa-engineer | integration |
| AC-16 | `items: []` (`synthetic_photos_empty.json`) у обоих → код 0, строк и `fetched_at` не меняется, `SourceStatus("mars")` — успех; stdout `perseverance: 0 received, cache kept` | qa-engineer | integration |
| AC-17 | `404 rover_not_found`, `422` → 1 запрос, `MarsApiRequestError` в `last_error`, кэш не тронут | qa-engineer | integration |
| AC-18 | `MARS_API_BASE_URL = ""` → 0 запросов, `SourceStatus("mars").last_error` = `"ImproperlyConfigured: MARS_API_BASE_URL is not set"`, `CommandError`, превью не скачиваются | qa-engineer | integration |
| AC-19 | Неожиданное исключение при записи Perseverance (патч `store_rover_photos` → `RuntimeError("boom")` только для него) → транзакция Perseverance откатана, Curiosity записан, `last_error` начинается с `RuntimeError: perseverance: boom`, `CommandError` | qa-engineer | integration |
| AC-20 | Ошибки картинок (каждая — отдельный кадр-кандидат): `404`; `200` с телом не-картинкой; тело > `PREVIEW_MAX_BYTES`; редирект на хост вне `MARS_IMAGE_HOSTS`; `httpx.ReadTimeout` → у этих кадров `preview = ""`, остальные превью сохранены; ровно 1 запрос на кадр (без повторов; на чужой хост редиректа запроса нет); `SourceStatus("mars-images")`: ошибка, `last_error` начинается с `MarsImageError: 5 of 9 previews failed`; `SourceStatus("mars")` — успех; `CommandError` | qa-engineer | integration |
| AC-21 | `make_preview(data)` (6.4.2): PNG 2048×2048 RGB → JPEG 800×800; JPEG 1024×1024 `L` → JPEG 800×800; JPEG 600×400 → 600×400 (без увеличения); PNG RGBA → JPEG без альфы; в результате нет EXIF и ICC; заголовок > 50 Мп → `MarsImageError` до декодирования; не картинка / GIF → `MarsImageError` | qa-engineer | unit |
| AC-22 | `ImageDownloader.fetch(url)` (6.4.1, `respx`): `http://mars.nasa.gov/…`, `https://evil.test/…`, `https://mars.nasa.gov:8443/…` → `MarsImageError`, 0 запросов; `302` → `https://mars.nasa.gov/b.jpg` → следует, 2 запроса; `302` → `https://cdn.other/…` → `MarsImageError`, 1 запрос; 4 редиректа подряд → `MarsImageError`; `Content-Length` > предела и поток > предела → `MarsImageError`; наружу не выходит исключение `httpx` | qa-engineer | unit |
| AC-23 | Идемпотентность: два запуска AC-11 подряд (шаг 3 ч) → 100 строк, второй запуск — 0 запросов к хосту картинок, stdout `previews: 0 downloaded, 0 failed` | qa-engineer | integration |
| AC-24 | Скрытие: у 1723130 (`SKYCAM`) `is_hidden=True` перед вторым запуском → флаг сохранён; скачано превью 1723131 (следующий `SKYCAM`), 1 запрос к хосту картинок; на странице у Perseverance `SKYCAM` — кадр 1723131 | qa-engineer | integration |
| AC-25 | Админка (`admin_client`): список `MarsPhoto` → `200`, колонки 6.2, фильтры `rover`, `is_hidden`; `GET …/add/` → `403`; удаление → `403`; POST формы изменения с `is_hidden=on` и `sol=1` → `is_hidden` сохранён, `sol` не изменился; список `SourceStatus` содержит `mars` и `mars-images` | qa-engineer | integration |
| AC-26 | `GET /<lang>/mars/` (`sr`, `sr-latn`, `en`) на M1 → `200`, корень `page-mars`, один `<h1>` («Марс данас» / «Mars today»); два `mars-rover` (`data-rover` `perseverance`, затем `curiosity`); `mars-photo` по `data-api-id` в порядке AC-5 | qa-engineer | views |
| AC-27 | Подпись кадра 101 на `/sr/mars/`: `mars-photo-rover` «Персеверанс» (по `locale/sr`), `mars-photo-sol` «Сол 2032», `mars-photo-date` — «7. новембар 2026, 12:12» с `<time datetime="2026-11-07T12:12:25+01:00">`, `mars-photo-camera` «MEDA Skycam», `data-camera="SKYCAM"`, `mars-photo-credit` содержит `NASA/JPL-Caltech/CAB`; `mars-photo-link` `href` = `https://mars-api.test/photos/101`; `mars-photo-nasa-link` = `source_link`; у кадра без `source_link` ссылки NASA нет. `<img>`: `src` = URL хранилища `…/mars/perseverance/101.jpg`, `width`/`height` = `preview_width`/`preview_height`, `alt` = «Ровер Персеверанс, сол 2032, MEDA Skycam» (`en`: «Perseverance rover, sol 2032, MEDA Skycam»), `loading="lazy"` у всех, кроме первого кадра страницы | qa-engineer | views |
| AC-28 | Дата по Белграду: `taken_at` 2026-11-07T23:30:00Z → «8. новембар 2026, 00:30»; 2026-07-01T22:30:00Z → «2. јул 2026, 00:30» (`en` — «2 July 2026, 00:30») | qa-engineer | views |
| AC-29 | Главная на M1: `mars-strip` — 4 `mars-photo` в порядке AC-6 (`101, 103, 201, 203`), подпись без времени («7. новембар 2026») и без ссылки NASA, `mars-photo-credit` и `mars-photo-link` есть у каждого; `mars-link` → `/sr/mars/` (на `/en/` — `/en/mars/`); в `#soon` нет «Марс данас»/«Mars today», «Небо над Београдом вечерас» осталось | qa-engineer | views |
| AC-30 | Свежесть (6.3.5) на странице и главной: `fetched_at` Perseverance = now − 9 ч → `mars-updated[data-rover="perseverance"]` `data-state="fresh"`, `mars-stale` нет; now − 9 ч 1 мин → `stale`, `mars-stale` виден, снимки те же; `SourceStatus("mars")` с `last_error="MarsApiRateLimited: perseverance: Mars API returned HTTP 429"`, `consecutive_failures=5` → страница `200`, текстов «429» и «MarsApi» на странице нет | qa-engineer | views |
| AC-31 | Пусто: строк нет → страница и главная `200`, `mars-empty` («Снимци са Марса тренутно нису доступни.»), `mars-photo` нет, оба `mars-updated` — `data-state="missing"`; строки есть только у Curiosity → на странице у Perseverance `mars-rover-empty`; строки Perseverance есть, но все без превью → тоже `mars-rover-empty` | qa-engineer | views |
| AC-32 | На `/sr/mars/` (M1 без 106 — в БД его не создать, AC-2; правило для него — AC-5) нет `mars-photo` с `data-api-id` 102, 105, 107, 108, 109, 202: без превью, скрытый, проигравшие в группе | qa-engineer | views |
| AC-33 | Без внешних запросов и утечек: `respx` без маршрутов → страница и главная `200`; в HTML нет `<img>`/`srcset` с хостом, кроме относительного `/media/…` (в том числе нет `mars.nasa.gov` в `src`); число запросов к БД страницы одинаково для 2 и 40 кадров; `source_link = "javascript:x"`, записанный фабрикой в обход `accept_photos` → ссылки NASA нет | qa-engineer | views |
| AC-34 | `MARS_API_PUBLIC_URL = "https://mars.example"` → `mars-photo-link` = `https://mars.example/photos/101`; `MARS_API_PUBLIC_URL = ""` и `MARS_API_BASE_URL = ""` → ссылки нет, кадр показан | qa-engineer | views |
| AC-35 | `/sr-latn/mars/` и `/sr-latn/` на M1, stale, пусто → нет кириллицы в видимом тексте и `alt`/`title`/`aria-label`; SEO: `<title>` «Марс данас — <society_name>», `meta description` непуст, canonical, `hreflang` трёх языков; `sitemap.xml` содержит `/sr/mars/`, `/sr-latn/mars/`, `/en/mars/`; шапка — 10 ссылок `nav-*` в порядке 6.6.4, на `/sr/mars/` `aria-current="page"` только у `nav-mars` | qa-engineer | views |
| AC-36 | Контракт (решение 9): тело `200` > 2 000 000 байт → `MarsApiContractError`, 1 запрос; функция `photo_page_url("https://mars-api.test/", 5)` → `"https://mars-api.test/photos/5"`; существующие 67 контрактных тестов зелёные без изменения фикстур | qa-engineer | contract |
| AC-37 | `/mars-contract` (живой Mars API) → все `contract_live` зелёные | тимлид | contract_live |
| AC-38 | e2e-сценарий 7 (6.8) → зелёный | e2e-qa | e2e |
| AC-39 | e2e-сценарий 8 (6.8, варианты А и Б) → зелёный | e2e-qa | e2e |
| AC-40 | axe: `/mars/` и главная (M1, stale, пусто) × `sr`, `en` × 360/1280 × светлая/тёмная → нет `serious`/`critical`; 360 px: `scrollWidth ≤ 360`, меню из 10 пунктов открывается кнопкой; браузер на `/mars/` и главной не обращается к хостам, кроме `live_server` | e2e-qa | e2e |
| AC-41 | `infra/crontab`: строка 6.5; `supercronic -test /app/infra/crontab` → без ошибок; `web` и `scheduler` видят один `/app/media` в `docker-compose.yml` и `docker-compose.dev.yml` | devops, тимлид | — |
| AC-42 | Формат Mars API и хоста картинок — только в `apps/mars/sources/`; `httpx` вне `sources/` не импортируется; views и теги не вызывают клиентов; `select_*` — чистые функции без БД и `now()` | reviewer | — |
| AC-43 | `/check` → ruff, `ruff format --check`, mypy strict, `makemigrations --check`, pytest, e2e зелёные; `/translations` → нет пустых `msgstr` и `fuzzy` | тимлид | все |
| AC-44 | Живой прогон в dev (раздел 9, запросы 1–2): `refresh_mars` → код 0, строки обоих марсоходов, превью у выбранных кадров, `/sr/mars/` показывает снимки; второй запуск — 0 скачиваний; число запросов и время — в журнал | тимлид (ручная) | — |
| AC-45 | Скриншоты 8.1 → вёрстка цела, `credit` под каждым снимком, нет логотипов NASA/JPL, на `sr-latn` нет кириллицы | тимлид (ручная: глазами) | — |

## 3. Решения
| # | Вопрос | Варианты | Рекомендация | Почему |
|---|---|---|---|---|
| 1 | **Откуда браузер берёт картинку** | А) прямая ссылка `<img src="https://mars.nasa.gov/…">` (превью `medium → small → img_src`), `referrerpolicy="no-referrer"`; Б) `refresh_mars` скачивает превью выбранных кадров, уменьшает до 800 px, кладёт в медиа; браузер грузит `/media/mars/…` с нашего хоста; В) превью отдаёт Mars API (новая ручка в `mars-rover-api`) | **Б** (ADR 0010) | Б: браузер не ходит на внешние хосты — IP посетителя не уходит третьей стороне, CSP этапа 7 остаётся `img-src 'self'`, e2e-страж «без внешних запросов» не нужно ослаблять; размеры превью известны у обоих марсоходов → `width`/`height` без сдвига вёрстки (у Curiosity в контракте их нет, F4); вес на 360 px предсказуем (≤ 800 px JPEG, порядка 50–150 КБ — оценка, не проверено) вместо полных JPG Curiosity неизвестного размера (F5); снимки видны, даже когда NASA недоступна. Цена: новый внешний хост **для сервера** (`mars.nasa.gov`, список в env), Pillow (уже есть, ADR 0006), ≈ 10–25 скачиваний за запуск в начале и единицы потом, файлы в общем томе. А проще, но: внешние запросы из браузера на каждой странице с блоком, исключение в CSP и в e2e, CLS у Curiosity, зависимость показа от NASA. В — нагрузка на ноутбук Mars API и трафик через Funnel, отдельная задача в чужом репозитории; не нужна, раз Б решает задачу. Вопрос 1. |
| 2 | Что хранить | а) все принятые кадры последнего непустого ответа на марсоход (≤ 50), отбор при показе; б) только отобранные | **а** | ≤ 100 строк; правило отбора и «скрыть кадр» работают без нового запроса; если превью нового кадра не скачалось, показывается прежний кадр той же камеры (он ещё в наборе и с превью). |
| 3 | Идемпотентность и хранение (ADR 0002 «не создаёт дублей») | upsert по `api_id`; строки марсохода, которых нет в новом непустом ответе, удаляются вместе с файлами превью; пустой ответ и ошибка — ничего не меняют | **как слева** | Набор = «50 свежих полных кадров», как в контракте; размер ограничен сам; ошибка и `items: []` кэш не стирают (F1). `is_hidden` и превью при upsert не теряются. |
| 4 | **Правило «один кадр на камеру»** | а) по `camera.code`; б) по группе камер: левая и правая камеры одного прибора — одна камера (`camera_group`, 6.3.2) | **б** | Строже плана («не больше одного кадра на камеру» выполняется), но без почти одинаковых соседних кадров стерео-пар (F7): иначе на главной Curiosity даст две Navcam подряд. На фикстурах: б — 3 + 6 = 9 кадров, а — 4 + 10 = 14. Вопрос 4. |
| 5 | Порядок и количество | порядок марсоходов — `ROVERS` (`perseverance`, `curiosity`); внутри — по `(sol, taken_at, api_id)` выбранного кадра, по убыванию; страница — до `PAGE_PER_ROVER = 12` на марсоход; главная — `HOME_TOTAL = 4`: по 2 от каждого, недостающее добирается из оставшихся (сначала Perseverance) | **как слева** | Макет главной — 4 снимка (F11); оба марсохода видны; детерминировано для тестов. Сайт сортирует сам, не полагаясь на порядок ответа (F6). |
| 6 | Какая дата | а) `earth_date` как есть; б) `taken_at` в Europe/Belgrade | **б**: дата (главная) и дата + время (страница) | `CLAUDE.md`: время показывается в Europe/Belgrade; контракт: «`taken_at` — время съёмки (показ — Europe/Belgrade)». У кадра около полуночи UTC дата по Белграду на день больше `earth_date` — это ожидаемо (AC-28). `earth_date` хранится для админки. |
| 7 | Камера | видимое — `camera.name` («Navigation Camera - Right B»), код — `data-camera` и админка | **как слева** | Коды (`NAV_RIGHT_B`) посетителю ничего не говорят; названия — имена приборов, не переводятся. |
| 8 | Ссылки кадра | «Снимак у Mars API» — всегда (если адрес задан); «на сајту NASA» — только на странице и только при `http(s)` `source_link` | **как слева**; адрес — `MARS_API_PUBLIC_URL`, пусто — `MARS_API_BASE_URL` (вопрос 3) | План требует ссылку в Mars API; на демо базовый адрес команды может быть внутренним (F14). Ссылки из чужих данных — только `http`/`https`. Картинка не ссылка (одна ссылка — один смысл, проще для скринридера). |
| 9 | Предел размера ответа Mars API | добавить в клиент 2 000 000 байт → `MarsApiContractError` (как у источников этапа 4) / оставить | **добавить** | `ARCHITECTURE.md` §6 требует «предел размера» у клиентов источников, у Mars-клиента его нет (раздел 11). Реальный ответ ~60 КБ. Правка контракта — раздел 4. |
| 10 | `SourceStatus` | `mars` — Mars API (успех, только если оба марсохода ответили `200` по контракту, в том числе пусто); `mars-images` — превью (успех, если ни одно скачивание не упало, в том числе «скачивать нечего») | **как слева**, `expected_interval` = 3 ч у обоих | Админ видит отдельно «лежит Mars API» и «лежит хост картинок NASA». Частичный успех марсохода записывается в кэш, но запуск — ошибка (`consecutive_failures` растёт): это сигнал для этапа 7. |
| 11 | Свежесть для посетителя | по марсоходу: `max(fetched_at)` его строк; > 3 × 3 ч = 9 ч — `stale`; строк нет — `missing` | **как слева** | Как у прогноза (по данным, а не по `SourceStatus`). Пустой ответ `fetched_at` не обновляет: подтвердить нечем — через 9 ч честно «устарело». |
| 12 | Скачивание превью | только кандидаты (6.3.3): новейший нескрытый кадр группы без превью, в первых 12 группах марсохода; до `PREVIEW_DOWNLOADS_PER_RUN = 24` за запуск; без повторов (следующий запуск — через 3 ч); источник — `images.medium` → `images.large` → `img_src` | **как слева** | `small` (320 px) мал для 2× на 360 px; полный PNG Perseverance велик. Число запросов к NASA ограничено и предсказуемо. |
| 13 | Безопасность скачивания | только `https`, порт 443, хост — точное совпадение с `MARS_IMAGE_HOSTS` (по умолчанию `mars.nasa.gov`), на каждом шаге редиректа (≤ 3); тело ≤ `PREVIEW_MAX_BYTES = 10 000 000`; формат по содержимому — JPEG/PNG; ≤ 50 Мп; на выходе — перекодированный JPEG без метаданных; имя файла из `rover` и `api_id`, не из URL | **как слева** | URL приходят из чужих данных → защита от SSRF и от «бомб». Перекодирование гарантирует, что из `/media/` отдаётся только наша картинка. |
| 14 | Вид превью | главная — сетка 4:3 с `object-fit: cover`; страница — естественные пропорции по `width`/`height` | **как слева** (решает `designer` в макете) | Макет требует 4:3 (F11), реальные кадры 1056×1024 … 1648×1200 (F3); на странице научный кадр лучше не обрезать. |
| 15 | Меню | «Марс» (`nav-mars`) третьим, после «Прогноза»: 10 пунктов | **как слева**; `designer` проверяет строку на 960 и 1280 px | На < 960 px меню свёрнуто — 10 пунктов в столбик не проблема (F12). На 960 px строка с переносом: если не помещается в одну — короче подписи или порог строки 1100 px (CSS). На этапе 6 добавится «Небо» (11) — тогда стоит решать группировку; вопрос 5. |
| 16 | Блок на главной | inclusion-тег `{% mars_block %}` на месте `mars-strip` из макета; без HTMX | **как слева** | Как виджет прогноза (этап 4). |
| 17 | URL | `/<lang>/mars/`, `mars:today` | **как слева** | Слаг латиницей; «mars» одинаково читается на всех языках. |
| 18 | Админка `MarsPhoto` | только просмотр + поле `is_hidden` (кадр не показывается и не скачивается) | **как слева** | Сырые кадры бывают пустыми (калибровка, тёмное небо) — волонтёр может убрать кадр, не трогая код; остальное пишет только команда. Вопрос 6. |
| 19 | Переводимые поля | нет (`translation.py` не нужен) | **как слева** | Данные Mars API — английские имена приборов и `credit`; подписи — gettext. Названия марсоходов — gettext (`Rover.label`). |
| 20 | `data-engineer` | нужен / нет | **нет** | Источник — свой Mars API, контракт проверен на этапе 1 (фикстуры, `/mars-contract`). Поведение хоста картинок (доступность, редиректы, размеры) проверит живой прогон AC-44 — он дешевле отдельного запуска. |

## 4. Изменения контрактов
Правки `docs/MARS-API.md` — **только после «ок» владельца** (вопрос 3), вносит тимлид. Mars API (сервер и его репозиторий) не меняется.

1. «Подключение», новый пункт после первого:
   > Ссылки для посетителя («снимок в Mars API») строятся от `MARS_API_PUBLIC_URL` — публичного адреса Mars API; пустая — от `MARS_API_BASE_URL`. Нужна, когда `refresh_mars` ходит во внутренний адрес (демо, этап 7).
2. «Подключение», пункт про таймауты, дописать: «Тело ответа больше 2 000 000 байт — нарушение контракта, без повтора.»
3. Таблица полей `Photo`, столбец «Как используем»:
   - `title` — «не показываем (`alt` строит сайт); ключ обязателен»;
   - `img_src` — «полный кадр; равен `images.full`; источник превью, если нет `images.medium` и `images.large`»;
   - `images.small, images.medium, images.large` — «превью: `refresh_mars` скачивает `images.medium`, иначе `images.large`, иначе `img_src`, уменьшает до 800 px и хранит у себя; браузер посетителя к этим адресам не обращается; скачиваются только `https://` с хостов `MARS_IMAGE_HOSTS`»;
   - `width`, `height` — «не используем (размер берётся из превью); ключи обязательны»;
   - `credit` — «… снимок с `null`, пустым или из одних пробелов `credit` на сайт не попадает».
4. «Страница снимка в Mars API»: `{MARS_API_BASE_URL}/photos/{id}` → `{MARS_API_PUBLIC_URL или MARS_API_BASE_URL}/photos/{id}`.
5. «Ошибки и поведение сайта», строка `200` — дописать в столбец `refresh_mars`: «кадр с `rover` не равным запрошенному или `sample_type` не `full` — весь ответ марсохода считается нарушением контракта». После таблицы: «Картинки превью — не Mars API: до 24 скачиваний за запуск, без повторов, ошибка картинки не трогает кэш снимков и пишется в `SourceStatus("mars-images")`.»

## 5. ADR
После «ок» владельца пишет `architect`:
- **ADR 0010 «Снимки Марса: кэш кадров и локальные превью»**. Контекст: F1–F5, F10, правило «страницы не ходят во внешние API», приватность посетителей, CSP этапа 7. Варианты: решение 1 (А/Б/В). Решение: Б — `MarsPhoto` (набор последнего непустого ответа, upsert по `api_id`), превью скачивает `refresh_mars` с хостов `MARS_IMAGE_HOSTS` (только HTTPS, ≤ 10 МБ, ≤ 50 Мп, перекодирование в JPEG ≤ 800 px без метаданных), хранение в медиа (`mars/<rover>/<api_id>.jpg`, общий том `web`/`scheduler`), `SourceStatus` `mars` и `mars-images`. Последствия: новый внешний хост для сервера; браузер — только свой хост; при смене хоста NASA — значение env без кода; полные кадры — по ссылкам, не с нашего сервера; файлы удаляются вместе со строками.
- **Уточнение ADR 0002:** «не создаёт дублей» для Mars — upsert по `api_id` и замена набора марсохода (решение 3); у `refresh_mars` транзакция на марсоход, а не на запуск; ключи `mars`, `mars-images`; строка расписания.

Правки `docs/ARCHITECTURE.md` (пишет `architect` после «ок»): §3 — состав `apps/mars/` (6.1–6.6, 7); §4 — `mars.MarsPhoto` по 6.1, ключи `SourceStatus`; §6 — поток Mars и деградация (решения 3, 10, 11), строка `refresh_mars` в таблице; §7 — превью и `MARS_API_PUBLIC_URL`, предел 2 МБ; §8 — сценарии 7 и 8 по 6.8; §9 — `MARS_API_PUBLIC_URL`, `MARS_IMAGE_HOSTS`, общий том медиа у `scheduler`; §10 — ADR 0010.

## 6. Модель данных и поток

### 6.1 Модель
Общее: `verbose_name`/`help_text` — `gettext_lazy`, msgid английские; переводимых полей нет. Одна миграция `mars/0001_initial` — только схема, обратимая. Приложение: `verbose_name = _("Mars")`.

**`apps.mars.MarsPhoto`** (`verbose_name = _("Mars photo")`, plural `_("Mars photos")`)
| Поле | Тип | Примечание |
|---|---|---|
| `api_id` | `PositiveIntegerField(unique=True)` | `id` Mars API |
| `rover` | `CharField(20, choices=Rover)` | `Rover.PERSEVERANCE = "perseverance", _("Perseverance")`; `Rover.CURIOSITY = "curiosity", _("Curiosity")` |
| `sol` | `PositiveIntegerField` | |
| `earth_date` | `DateField` | как в ответе; посетителю не показывается |
| `taken_at` | `DateTimeField` | UTC |
| `camera_code` | `CharField(40)` | |
| `camera_name` | `CharField(200)` | |
| `credit` | `CharField(300)` | без пробелов по краям, непустой |
| `image_url` | `URLField(1000)` | источник превью (решение 12), `https://` |
| `full_image_url` | `URLField(1000)` | `img_src`, для админки |
| `source_link` | `URLField(1000, blank=True)` | `source.link`, только `http(s)`, иначе `""` |
| `preview` | `ImageField(upload_to=…, blank=True)` | `mars/<rover>/<api_id>.jpg`; `""` — не скачано |
| `preview_width`, `preview_height` | `PositiveSmallIntegerField(null=True, blank=True)` | размер файла превью |
| `is_hidden` | `BooleanField(default=False)` | волонтёр: не показывать и не скачивать |
| `fetched_at` | `DateTimeField` | последний успешный ответ, где был кадр |

`ordering = ["rover", "-sol", "-taken_at", "-api_id"]`; индекс `mars_photo_rover_order_ix` (`rover`, `-sol`, `-taken_at`, `-api_id`). Ограничения: `mars_photo_credit_nonempty` (`credit <> ''`), `mars_photo_rover_valid` (`rover` in choices), `mars_photo_preview_dims` (`preview = ''` и оба размера `NULL`, либо `preview <> ''` и оба размера не `NULL`). `__str__` → `"perseverance 1723130 sol 2032 SKYCAM"`. Свойство `nasa_url` → `source_link`, если начинается с `https://` или `http://`, иначе `""`. Удаление строки (в том числе `QuerySet.delete` в команде) удаляет файл превью после коммита (`apps.core.images.delete_file_after_commit`).

### 6.2 Админка (Unfold `ModelAdmin`, без своих шаблонов)
| Модель | `list_display` | `list_filter` | Прочее |
|---|---|---|---|
| `MarsPhoto` | `preview_thumb` (`<img>` 80 px из `/media/`, пусто — «—»), `api_id`, `rover`, `camera_name`, `sol`, `taken_at`, `has_preview` (boolean), `is_hidden`, `fetched_at` | `rover`, `is_hidden` | `search_fields = ["camera_code", "camera_name", "=api_id"]`; `has_add_permission`, `has_delete_permission` → `False`; на форме изменения редактируется только `is_hidden`, остальное — `readonly_fields`; `date_hierarchy` нет |
| `SourceStatus` | без изменений | | появятся `mars`, `mars-images` |

### 6.3 Правила предметной области
Функции 6.3.1 — в `apps/mars/services.py`; 6.3.2–6.3.4 — чистые функции в `apps/mars/selection.py` (без БД, без `now()`); вход — объекты с атрибутами `api_id`, `rover`, `sol`, `taken_at`, `camera_code`, `credit`, `is_hidden`, `has_preview` (протокол `PhotoLike`; `MarsPhoto` ему соответствует через свойство `has_preview = bool(preview)`).

**6.3.1 Приём ответа** — `accept_photos(rover, page) -> list[AcceptedPhoto]`:
1. Любой кадр с `rover != запрошенный` или `sample_type != "full"` → `MarsApiContractError` на весь ответ.
2. Кадр отбрасывается, если `credit` — `None` или `credit.strip() == ""`; если источник превью (`images.medium` → `images.large` → `img_src`, первый не `None`) или `img_src` не начинается с `https://`.
3. `credit` → `credit.strip()`; `source_link` → как есть, если начинается с `https://` или `http://`, иначе `""`.
4. Пустой результат после фильтра — как `items: []`: кэш не трогается, марсоход — успех.

**6.3.2 Группа камер** — `camera_group(code)`: разбить по `_`, убрать токены, равные `LEFT` или `RIGHT`, склеить `_`; пусто → `code`.
| `code` | группа |
|---|---|
| `NAV_LEFT_B`, `NAV_RIGHT_B` | `NAV_B` |
| `FHAZ_LEFT_B` | `FHAZ_B` |
| `MAST_LEFT`, `MAST_RIGHT` | `MAST` |
| `MCZ_LEFT`, `MCZ_RIGHT` | `MCZ` |
| `FRONT_HAZCAM_LEFT_A` | `FRONT_HAZCAM_A` |
| `SKYCAM`, `CHEMCAM_RMI`, `MARDI` | без изменений |
| `LEFT` | `LEFT` |
| `LEFTCAM` | `LEFTCAM` (токен не равен `LEFT`) |

**6.3.3 Отбор.** Ключ свежести кадра — `(sol, taken_at, api_id)`, больше — свежее.
- `select_display(photos) -> dict[str, list]`: допустимы кадры с непустым `credit`, `not is_hidden`, `has_preview`. В группе `(rover, camera_group)` — самый свежий допустимый. Внутри марсохода — по ключу выбранного кадра по убыванию. Ключи словаря — все `ROVERS` в их порядке (пустой список, если нечего). Срез до `PAGE_PER_ROVER` делает сервис.
- `select_home(by_rover) -> list`: из каждого марсохода по порядку `ROVERS` — первые `HOME_PER_ROVER = 2`; если всего < `HOME_TOTAL = 4` — добор следующими кадрами Perseverance, затем Curiosity; результат упорядочен по марсоходу (`ROVERS`), внутри — по порядку `select_display`.
- `download_candidates(photos, limit) -> list`: допустимы кадры с непустым `credit` и `not is_hidden` (превью не требуется). В группе — самый свежий; группы марсохода упорядочены как выше и обрезаны до `PAGE_PER_ROVER`; кандидат — выбранный кадр без превью. Порядок — по марсоходу, затем по ключу; обрезка до `limit`.

**6.3.4 Набор M1** (`fetched_at` всех = `MARS_NOW − 2 ч`; превью «есть» = `preview="mars/<rover>/<api_id>.jpg"`, 800×600)
| `api_id` | rover | sol | `taken_at` (Z) | `camera_code` | `credit` | скрыт | превью | итог |
|---|---|---|---|---|---|---|---|---|
| 101 | P | 2032 | 2026-11-07 11:12:25 | `SKYCAM` | `NASA/JPL-Caltech/CAB` | | да | показан |
| 102 | P | 2032 | 2026-11-07 10:00:00 | `SKYCAM` | то же | | да | старше 101 |
| 103 | P | 2031 | 2026-11-06 12:16:25 | `SUPERCAM_RMI` | `NASA/JPL-Caltech/LANL/CNES/IRAP` | | да | показан |
| 104 | P | 2024 | 2026-10-30 09:21:53 | `MCZ_LEFT` | `NASA/JPL-Caltech/ASU` | | да | показан |
| 105 | P | 2024 | 2026-10-30 09:21:51 | `MCZ_RIGHT` | то же | | да | группа `MCZ`, старше 104 |
| 106 | P | 2033 | 2026-11-08 08:00:00 | `NAVCAM_LEFT` | `""` | | да | без `credit` (только `select_*`, в БД невозможно) |
| 107 | P | 2033 | 2026-11-08 07:00:00 | `FRONT_HAZCAM_LEFT_A` | `NASA/JPL-Caltech` | да | да | скрыт |
| 108 | P | 2033 | 2026-11-08 06:00:00 | `NAVCAM_RIGHT` | `NASA/JPL-Caltech` | | нет | кандидат на скачивание |
| 109 | P | 2031 | 2026-11-06 13:00:00 | `SUPERCAM_RMI` | `NASA/JPL-Caltech/LANL/CNES/IRAP` | | нет | свежее 103, но без превью → показан 103; кандидат |
| 201 | C | 5079 | 2026-11-19 20:11:34 | `NAV_RIGHT_B` | `NASA/JPL-Caltech` | | да | показан |
| 202 | C | 5079 | 2026-11-19 20:11:33 | `NAV_LEFT_B` | `NASA/JPL-Caltech` | | да | группа `NAV_B`, старше 201 по `taken_at` |
| 203 | C | 5079 | 2026-11-19 19:43:43 | `FHAZ_RIGHT_B` | `NASA/JPL-Caltech` | | да | показан |
| 204 | C | 5078 | 2026-11-18 16:14:14 | `CHEMCAM_RMI` | `NASA/JPL-Caltech/LANL/CNES/CNRS/IRAP/IAS/LPG` | | да | показан |
| 205 | C | 5073 | 2026-11-13 17:28:56 | `MAST_LEFT` | `NASA/JPL-Caltech/MSSS` | | да | показан |
| 206 | C | 5070 | 2026-11-10 10:00:00 | `MARDI` | `NASA/JPL-Caltech/MSSS` | | да | показан последним (старший сол важнее `api_id`) |

Строка 202 (`NAV_LEFT_B`) на секунду старше 201 → проигрывает по `taken_at`, хотя `api_id` больше. Ничья по `(sol, taken_at)` проверяется отдельным случаем M1-tie: 201 и 202 с одинаковым `taken_at` 20:11:34 → выбран **202** (больший `api_id`).

Ожидания: `select_display` → P `[101, 103, 104]`, C `[201, 203, 204, 205, 206]`; `select_home` → `[101, 103, 201, 203]`; `download_candidates(limit=24)` → `[108, 109]` (108 — группа `NAVCAM`, 2033; 109 — `SUPERCAM_RMI`, новее 103). M1-short — M1 без 203–206 и 202: `select_home` → `[101, 103, 104, 201]`.

**Фикстуры (для AC-11):** по записанным `photos_full_*.json` и правилу 6.3.3 кандидаты первого запуска — Perseverance `1723130` (`SKYCAM`), `2` (`SUPERCAM_RMI`), `1731` (`MCZ_LEFT`); Curiosity `1732097` (`NAV_B`), `1731053` (`FHAZ_B`), `1724399` (`RHAZ_B`), `1721234` (`CHEMCAM_RMI`), `196` (`MARDI`), `8` (`MAST`: `MAST_RIGHT` и `MAST_LEFT` с одинаковым `taken_at`, `8 > 7`). Следующий `SKYCAM` после 1723130 — `1723131` (AC-24).

**6.3.5 Свежесть** — `rover_freshness(rover, fetched_at, now)`; предел `STALE_AFTER = SourceStatus.STALE_FACTOR × REFRESH_INTERVAL` = 9 ч, строго больше — `stale`.
| `fetched_at` | `state` | `text` (`sr` / `en`) |
|---|---|---|
| `None` | `missing` | «Персеверанс: још нема снимака» / «Perseverance: no photos yet» |
| now − 2 ч | `fresh` | «Персеверанс: ажурирано пре 2 сата» / «Perseverance: updated 2 hours ago» |
| now − 9 ч | `fresh` | «… пре 9 сати» / «… 9 hours ago» |
| now − 9 ч 1 мин | `stale` | «… пре 9 сати» / «… 9 hours ago» (`timesince`, `depth=1`) |
| now − 3 дня | `stale` | «… пре 3 дана» / «… 3 days ago» |
Пробелы в строках `timesince` нормализуются в тестах (как на этапе 4).

### 6.4 Источники (`apps/mars/sources/`)
- `mars_api.py` (правка): константа `MAX_RESPONSE_BYTES = 2_000_000`; тело больше — `MarsApiContractError` (по `Content-Length` до чтения и по факту при чтении потоком), без повтора; модульная функция `photo_page_url(base_url: str, photo_id: int) -> str` (метод клиента вызывает её). Остальное без изменений.
- **6.4.1 `images.py`** — `ImageDownloader(allowed_hosts: Collection[str], *, user_agent="adrb-site", timeout=15.0, connect_timeout=5.0, max_bytes=PREVIEW_MAX_BYTES, max_redirects=3)`; `from_settings()` (`MARS_IMAGE_HOSTS`, `adrb-site/<APP_VERSION>`); `fetch(url) -> bytes`; контекстный менеджер. Перед каждым запросом (и каждым шагом редиректа) — схема `https`, порт пуст или 443, хост точно в списке (без поддоменов); иначе `MarsImageError` без запроса. Статус ≠ 200 → `MarsImageError` (`status`). Ошибка `MarsImageError(message, *, status=None)` — единственный класс; исключения `httpx` наружу не выходят. Повторов нет.
- **6.4.2 `apps/mars/previews.py`** — `make_preview(data: bytes) -> Preview` (`content: bytes`, `width: int`, `height: int`); `PREVIEW_MAX_SIZE = 800` (вписать в 800×800, без увеличения), JPEG `quality=82`, `optimize=True`, `progressive=True`; режимы `RGB` и `L` сохраняются, остальные → `RGB` (альфа — на белом); форматы входа — JPEG, PNG по содержимому; > `apps.core.images.MAX_PIXELS` → `MarsImageError` до `load()`; без EXIF/ICC/комментариев на выходе.

### 6.5 Команда, расписание, хранение
- `apps/mars/management/commands/refresh_mars.py` → `apps.mars.services.refresh_mars(now, *, client_factory=MarsApiClient.from_settings, downloader_factory=ImageDownloader.from_settings) -> RefreshReport`. Поток:
  1. `client_factory()`; `ImproperlyConfigured` → `record_failure("mars", …)`, `CommandError`, дальше ничего.
  2. Для каждого `rover` из `ROVERS` по порядку: после `429` — `skipped after 429`, без запроса. Иначе `recent_full_photos(rover)` → `accept_photos` → если не пусто, в транзакции `store_rover_photos(rover, accepted, now) -> StoreResult(created, updated, removed)`. Любое исключение марсохода (в том числе неожиданное) ловится, записывается в отчёт как `"<Class>: <rover>: <message>"`, следующий марсоход.
  3. `SourceStatus("mars")`: ошибок нет → `record_success`; иначе `record_failure` с сообщениями через `"; "` (первое — с именем класса, как в AC-14).
  4. Превью (всегда, если шаг 1 прошёл): `download_candidates` по всем строкам → для каждого `downloader.fetch(image_url)` → `make_preview` → сохранить файл и размеры (строка за строкой). Ошибки собираются. `SourceStatus("mars-images")`: ошибок нет (или кандидатов нет) → успех; иначе `record_failure("mars-images", …, "MarsImageError: <k> of <n> previews failed; first: <api_id>: <message>")`.
  5. Есть хоть одна ошибка (шаг 2 или 4) → `CommandError` (ненулевой код).
- `store_rover_photos`: upsert по `api_id` (обновляются все поля из ответа и `fetched_at`; `is_hidden`, `preview`, размеры — сохраняются; если сменился `image_url` — превью сбрасывается и файл удаляется); удаляются строки этого марсохода, `api_id` которых нет в `accepted`.
- Константы `apps/mars/services.py`: `SOURCE = "mars"`, `IMAGES_SOURCE = "mars-images"`, `REFRESH_INTERVAL = timedelta(hours=3)`, `PAGE_PER_ROVER = 12`, `HOME_PER_ROVER = 2`, `HOME_TOTAL = 4`, `PREVIEW_DOWNLOADS_PER_RUN = 24`; `apps/mars/sources/images.py`: `PREVIEW_MAX_BYTES = 10_000_000`.
- stdout (английский), по строке:
  `perseverance: 50 received, 50 accepted (50 new, 0 updated, 0 removed)` / `curiosity: 0 received, cache kept` / `curiosity: error MarsApiUnavailable: Mars API returned HTTP 503 (db_unavailable)` / `curiosity: skipped after 429`; последняя — `previews: 9 downloaded, 0 failed`.
- Бюджет запуска: Mars API — 2 запроса (≤ 6 с повторами); хост картинок — ≤ 24 (без повторов, ≤ 4 запроса на картинку с редиректами).
- `infra/crontab` (UTC): `41 */3 * * *  python /app/manage.py refresh_mars` — минута 41 не совпадает с `7` (Open-Meteo) и `23` (7Timer). Комментарий: «Mars API: 8 requests a day (+ previews from MARS_IMAGE_HOSTS, ≤ 24 per run)»; строку «Later stages add» — только `refresh_sky (stage 6)`.
- Хранение: набор последнего непустого ответа на марсоход (≤ 100 строк), превью — только у кандидатов, вошедших в показ, и у их предшественников, пока те в наборе (порядка 10–30 файлов, оценка).

### 6.6 URL, views, шаблоны, контекст
`apps/mars/urls.py` (`app_name = "mars"`), `include` в `i18n_patterns` (`config/urls.py`); `mars:today` — в `StaticSitemap`.
| Путь | URL-имя | Шаблон | Контекст | `<title>` (msgid) |
|---|---|---|---|---|
| `/<lang>/mars/` | `mars:today` | `mars/today.html` | `mars` (`MarsOverview`), `meta_description` | `Mars today` |

`meta_description` msgid: `Fresh raw photos from the Perseverance and Curiosity rovers on Mars: the latest frame from each camera, with sol, date and credit.`

**6.6.1 Сервисы** (`apps/mars/services.py`):
- `PhotoView`: `api_id`, `rover`, `rover_label`, `sol`, `sol_label` («Сол 2032»), `taken_at` (aware, Europe/Belgrade), `date_label` («7. новембар 2026» — `apps.core.dates.format_long_date`), `datetime_label` («7. новембар 2026, 12:12»), `camera_code`, `camera_name`, `credit`, `image_url` (URL хранилища превью), `width`, `height`, `alt`, `mars_api_url` (`""` — нет адреса), `nasa_url` (`""` — нет).
- `RoverFreshness`: `rover`, `rover_label`, `fetched_at`, `state` (`fresh`/`stale`/`missing`), `text`.
- `RoverPhotos`: `rover`, `rover_label`, `photos: tuple[PhotoView, ...]`, `freshness: RoverFreshness`.
- `MarsOverview`: `rovers: tuple[RoverPhotos, ...]` (оба, в порядке `ROVERS`), `is_empty` (нет ни одного кадра к показу), `has_stale` (хоть один `stale`).
- `MarsHome`: `photos: tuple[PhotoView, ...]` (≤ 4), `freshness: tuple[RoverFreshness, ...]`, `is_empty`, `has_stale`.
- `mars_overview(now) -> MarsOverview`, `mars_home(now) -> MarsHome` — по одной выборке `MarsPhoto` (все строки, ≤ 100) и Python-отбор; `rover_freshness`, `accept_photos`, `store_rover_photos`, `refresh_mars`, `RefreshReport`, `StoreResult`, `AcceptedPhoto`.
- Адрес «в Mars API» — `photo_page_url(settings.MARS_API_PUBLIC_URL or settings.MARS_API_BASE_URL, api_id)`, если адрес непуст.

**6.6.2 Тег:** `apps/mars/templatetags/mars_tags.py` — `{% mars_block %}` → `mars/_home_mars.html`, контекст `mars` (`MarsHome`), `mars_url` (`reverse("mars:today")`). На главной — на месте `mars-strip` по макету; из `#soon` убрать «Mars today».

**Шаблоны** (`frontend-dev`): `mars/today.html`; partials `mars/_photo.html` (общий `<figure>`; параметр `compact` — главная: без времени и без ссылки NASA), `mars/_home_mars.html`, `mars/_freshness.html` (строки свежести, пометка `mars-stale`; на странице и в блоке). `<img>`: `src`, `width`, `height`, `alt`, `decoding="async"`, `loading="lazy"` (на странице первый кадр — без `lazy`, `fetchpriority="high"`). `credit` — в `<figcaption>`, виден всегда, без сворачивания. Ссылки — обычные `<a href>`, без `target`. Без `|safe`, без `style=`. Никаких логотипов NASA/JPL.

**6.6.3 Тексты** (msgid → предложение `sr`; окончательно — `content-editor`):
| msgid | `sr` |
|---|---|
| `Mars today` (есть) | Марс данас |
| `Mars` (меню, приложение) | Марс |
| `Perseverance` / `Curiosity` | Персеверанс / Кјуриосити (вопрос 7) |
| `Sol %(sol)s` | Сол %(sol)s |
| `%(rover)s rover, sol %(sol)s, %(camera)s` (`alt`) | Ровер %(rover)s, сол %(sol)s, %(camera)s |
| `Credit: %(credit)s` | Аутор снимка: %(credit)s |
| `Photo in Mars API` | Снимак у Mars API |
| `On the NASA website` | На сајту NASA |
| `%(rover)s: updated %(age)s ago` | %(rover)s: ажурирано пре %(age)s |
| `%(rover)s: no photos yet` | %(rover)s: још нема снимака |
| `The photos have not been updated for a while.` | Снимци се већ неко време нису ажурирали. |
| `Mars photos are not available at the moment.` | Снимци са Марса тренутно нису доступни. |
| `No photos from this rover yet.` | Још нема снимака овог ровера. |
| `All photos from Mars` (`mars-link`) | Сви снимци са Марса |
| `Raw photos from the Perseverance and Curiosity rovers as NASA publishes them: the newest frame from each camera. Updated every three hours.` (`mars-about`) | Сирови снимци ровера Персеверанс и Кјуриосити онако како их NASA објављује: најновији кадар сваке камере. Ажурира се свака три сата. |
| `Mars photo`, `Mars photos`, `Hidden`, `Has preview`, `Preview`, `API id`, `Camera`, `Credit`, … (модель и админка) | по смыслу |

**6.6.4 Меню** (`components/site_header.html`): `home`, `sky:forecast`, **`mars:today` «Mars» (`nav-mars`)**, `events:list`, `blog:list`, `society:schedule`, `society:prices`, `society:telescopes`, `society:about`, `society:contact`.

### 6.7 `data-testid`
- шапка: `nav-mars` (+ девять существующих);
- страница: `page-mars`, `mars-about`; раздел марсохода `mars-rover` (`data-rover`), `mars-rover-empty`;
- главная: `mars-strip` (из макета), `mars-link`;
- кадр: `mars-photo` (`data-api-id`, `data-rover`, `data-camera` = `camera_code`), `mars-photo-img`, `mars-photo-rover`, `mars-photo-sol`, `mars-photo-date` (`<time datetime>` со смещением Белграда), `mars-photo-camera`, `mars-photo-credit`, `mars-photo-link`, `mars-photo-nasa-link`;
- состояние: `mars-updated` (`data-rover`, `data-state`), `mars-stale`, `mars-empty`.
Существующие `data-testid` не меняются.

### 6.8 e2e-сценарии (текст для `ARCHITECTURE.md` §8)
Картинки в e2e: строки `MarsPhoto` создаются ORM с `preview="mars/<rover>/<api_id>.jpg"` и размерами 800×600; запросы браузера к `**/media/mars/**` тест отвечает через `page.route` маленьким JPEG (в тестах `InMemoryStorage`, `live_server` медиа не отдаёт). Время не фиксируется: `fetched_at` — от реального «сейчас».
- **7.** «Посетитель открывает главную → видит свежие снимки Марса → открывает „Марс данас“.» ORM: набор M1 без 106 (`fetched_at` = сейчас − 30 мин). `/sr/` → `mars-strip` виден, 4 `mars-photo` с `data-api-id` 101, 103, 201, 203; у каждого видны `mars-photo-credit` и `mars-photo-sol`; `mars-photo-img` загружен (`naturalWidth > 0`). Клик `mars-link` → `/sr/mars/`, `page-mars`, два `mars-rover`, у Perseverance 3 кадра, у Curiosity 5; `mars-photo-link` первого кадра — `href` оканчивается на `/photos/101` (по ссылке не переходим). `/en/mars/` → «Mars today», «Perseverance rover, sol 2032, MEDA Skycam» в `alt`.
- **8.** «Mars API недоступен → сайт показывает последние снимки с пометкой, без ошибки.» Вариант А: M1, но `fetched_at` всех = сейчас − 12 ч; `SourceStatus("mars")`: `last_error_at` = сейчас − 5 мин, `last_error` = `"MarsApiUnavailable: perseverance: Mars API returned HTTP 503 (db_unavailable)"`, `consecutive_failures` = 4. `/sr/` и `/sr/mars/` → `200`, нет `pageerror`; кадры как в сценарии 7; `mars-updated[data-rover="perseverance"]` — `data-state="stale"`, текст содержит «12»; `mars-stale` виден; текстов «503», «MarsApi» на страницах нет. Вариант Б: строк нет → `mars-empty` на главной и `/sr/mars/`, `200`. Отказ самой команды (`503`, `429`) проверяют integration-тесты (AC-13, AC-14).

### 6.9 Поток
`scheduler` (`41 */3 * * *`) → `refresh_mars` → `MarsApiClient` (2 запроса) → `accept_photos` → транзакция на марсоход: upsert `MarsPhoto`, удаление выпавших → `SourceStatus("mars")` → `download_candidates` → `ImageDownloader` (≤ 24, `mars.nasa.gov`) → `make_preview` → файл в медиа + размеры → `SourceStatus("mars-images")`. Страница и блок → `mars_overview(now)` / `mars_home(now)` → одна выборка `MarsPhoto` → `select_display` / `select_home` → шаблоны → браузер грузит `/media/mars/…` с нашего хоста. Внешних запросов со страниц и из браузера нет.

## 7. Задания ролям и общие имена
Порядок: «ок» владельца на спецификацию, раздел 4 и раздел 9 → тимлид вносит раздел 4 в `MARS-API.md` → **параллельно:** `designer`; `backend-dev` (модель, отбор, сервисы, источники, команда, админка, view, тег, настройки); `qa-engineer` (сначала unit по 6.3 — по спецификации, не по коду; затем integration/views/contract); `devops`; `architect` (ADR 0010, уточнение 0002, `ARCHITECTURE.md`) → `frontend-dev` (после макета) + `e2e-qa` → `content-editor` (`/translations`) → `tech-writer` → `/check` → `reviewer` + `security-reviewer` → живой прогон AC-44 → `/mars-contract` (AC-37) → скриншоты → коммит.

Параллельные прогоны pytest — разные `TEST_DB_NAME`: `backend-dev` — `test_adrb_backend`, `qa-engineer` — `test_adrb_qa`, `e2e-qa` — `test_adrb_e2e`, `/check` — по умолчанию.

| Роль | Задача | Файлы |
|---|---|---|
| backend-dev | Приложение `apps.mars` по 6.1–6.6: модель и миграция, `admin.py`, `selection.py` (6.3.2–6.3.3), `services.py`, `previews.py`, `sources/images.py`, правка `sources/mars_api.py` (6.4), команда, `views.py`, `urls.py`, `templatetags/mars_tags.py`, `apps.py` (`verbose_name`); `StaticSitemap` + `mars:today`; `config/urls.py`; настройки `MARS_API_PUBLIC_URL` (пусто или `http(s)://…`, иначе `ImproperlyConfigured`), `MARS_IMAGE_HOSTS` (список через запятую, по умолчанию `mars.nasa.gov`) в `base.py` и явно в `test.py`; `.env.example` (закомментированы, с пояснением) | `apps/mars/**`, `apps/core/sitemaps.py`, `config/settings/base.py`, `config/settings/test.py`, `config/urls.py`, `.env.example` |
| qa-engineer | AC-1…AC-36: unit — `camera_group`, `select_*` на M1, свежесть, `accept_photos`, `make_preview`, `ImageDownloader`; integration — модель, `store_rover_photos`, команда (все классы ошибок, точное число запросов к Mars API и к хосту картинок), идемпотентность, скрытие, админка; views — страница, главная, состояния, SEO, меню (9 → 10), `#soon`; contract — предел 2 МБ, `photo_page_url`. Фикстура `freeze_mars_now`, фабрики M1, генератор картинок Pillow. Записанные фикстуры Mars API не перезаписываются (синтетика — правкой загруженного JSON в тесте) | `tests/conftest.py`, `tests/mars_factories.py`, `tests/unit/test_mars_selection.py`, `tests/unit/test_mars_previews.py`, `tests/unit/test_mars_images_source.py`, `tests/unit/test_mars_formatting.py`, `tests/integration/test_mars_models.py`, `tests/integration/test_refresh_mars.py`, `tests/integration/test_mars_admin.py`, `tests/views/test_mars_page.py`, `tests/views/test_home.py`, `tests/views/test_forecast_page.py`, `tests/views/test_seo.py`, `tests/views/test_society_pages.py`, `tests/contract/test_mars_api_client.py` |
| designer | Макет страницы «Марс данас» (`design/mars.html`): описание, разделы марсоходов, карточки кадров с подписью (марсоход, сол, дата и время, камера, `credit`, две ссылки), естественные пропорции; строки свежести, пометка «устарело», пустое состояние, марсоход без снимков; блок `mars-strip` на главной — по 6.7, 4:3 + `object-fit: cover`, строки свежести по марсоходам, `mars-link`; меню из 10 пунктов на 960 и 1280 px (вопрос 5). Светлая/тёмная, 360 px | `design/mars.html`, `design/home.html`, `design/README.md` |
| frontend-dev | Шаблоны 6.6 по макетам, меню, главная (блок на месте `mars-strip`, `#soon` без Марса), CSS. Без `|safe`, без `style=` | `templates/mars/today.html`, `_photo.html`, `_home_mars.html`, `_freshness.html`, `templates/home.html`, `templates/components/site_header.html`, `static/css/main.css` |
| e2e-qa | AC-38…AC-40: сценарии 7 и 8 (6.8), axe, 360 px, отсутствие внешних запросов; `page.route` для `/media/mars/**` | `e2e/pages/mars_pages.py`, `e2e/test_mars.py`, `e2e/test_accessibility.py`, `e2e/test_mobile_layout.py`, `e2e/conftest.py`, `e2e/README.md` |
| content-editor | `/translations`: строки 6.6.3, названия марсоходов (вопрос 7), метки модели и админки | `locale/sr/LC_MESSAGES/django.po`/`.mo`, `locale/en/LC_MESSAGES/django.po`/`.mo` |
| devops | `infra/crontab` (6.5); убедиться, что `scheduler` и `web` монтируют один `/app/media` в обоих compose-файлах (в dev — проверить, поправить при необходимости); `supercronic -test` (AC-41) | `infra/crontab`, `docker-compose.dev.yml` (если нужно) |
| tech-writer | README: страница «Марс данас», `refresh_mars` (ручной запуск — живые запросы к Mars API и `mars.nasa.gov`), переменные `MARS_API_PUBLIC_URL`, `MARS_IMAGE_HOSTS`. Если есть `docs/guide/` — как скрыть кадр в админке | `README.md`, `docs/guide/**` |
| architect | После «ок»: ADR 0010, уточнение ADR 0002, правки `ARCHITECTURE.md` (раздел 5) | `docs/adr/0010-*.md`, `docs/adr/0002-*.md`, `docs/ARCHITECTURE.md` |
| тимлид | Раздел 4 → `docs/MARS-API.md` (после «ок»); `PLAN.md` (отметки, журнал); AC-37, AC-41, AC-43…AC-45 | `docs/MARS-API.md`, `docs/PLAN.md` |
| reviewer | Ревью этапа, AC-42 | — |
| security-reviewer | Нужен: новый исходящий хост сервера (SSRF: схема, порт, хост на каждом редиректе), декодирование чужих картинок (размер, пиксели, формат, перекодирование), файлы в общем томе медиа, ссылки из чужих данных в `href`, редактируемое поле в админке, новая публичная страница, утечка текста ошибок | — |

**Общие имена на стыке** (все — раздел 6):
- приложение `apps.mars` («Mars»); модель `MarsPhoto` (`Rover`: `"perseverance"`, `"curiosity"`), поля 6.1, свойства `has_preview`, `nasa_url`; ограничения `mars_photo_credit_nonempty`, `mars_photo_rover_valid`, `mars_photo_preview_dims`; индекс `mars_photo_rover_order_ix`; путь превью `mars/<rover>/<api_id>.jpg`;
- `apps.mars.selection`: `camera_group`, `select_display`, `select_home`, `download_candidates`, `PhotoLike`;
- `apps.mars.services`: `accept_photos`, `AcceptedPhoto`, `store_rover_photos`, `StoreResult`, `refresh_mars`, `RefreshReport`, `rover_freshness`, `mars_overview`, `mars_home`, `PhotoView`, `RoverFreshness`, `RoverPhotos`, `MarsOverview`, `MarsHome`, `SOURCE`, `IMAGES_SOURCE`, `REFRESH_INTERVAL`, `PAGE_PER_ROVER`, `HOME_PER_ROVER`, `HOME_TOTAL`, `PREVIEW_DOWNLOADS_PER_RUN`;
- `apps.mars.previews`: `make_preview`, `Preview`, `PREVIEW_MAX_SIZE`; `apps.mars.sources.images`: `ImageDownloader`, `MarsImageError`, `PREVIEW_MAX_BYTES`; `apps.mars.sources.mars_api`: `MAX_RESPONSE_BYTES`, `photo_page_url`;
- `SourceStatus` ключи `mars`, `mars-images`; команда `refresh_mars`; настройки `MARS_API_PUBLIC_URL`, `MARS_IMAGE_HOSTS`;
- URL `mars:today`; контекст `mars`, `mars_url`, `meta_description`; тег `{% mars_block %}` (`{% load mars_tags %}`); шаблоны 6.6; `data-testid` 6.7;
- тесты: `freeze_mars_now`, `MARS_NOW`, `tests/mars_factories.py` (M1, M1-short, M1-tie); фикстуры Mars API — существующие, без перезаписи.

## 8. Проверка и бюджет
### 8.1 Сборка и глазами
- `/check` полностью; `/translations`.
- После живого прогона AC-44 — встроенный браузер (`http://localhost:8100`): главная и `/mars/` × `sr` светлая × 360/1280 — 4; × `sr-latn` и `en`, светлая, 1280 — 4; × `sr` тёмная 360 — 2; админка: список `MarsPhoto` и `SourceStatus`, 1280 — 2. Итого 12 (AC-45). Состояния stale и «пусто» — по e2e (AC-39, AC-40).

### 8.2 Ручная проверка владельца
Не требуется сверх «ок» на вопросы 1–8; живой прогон — тимлид.

### 8.3 Бюджет
- `architect`: этот запуск ~150k токенов; второй после «ок» — ADR 0010, уточнение 0002, `ARCHITECTURE.md`, ~60k. Учёт — `/budget`.
- `data-engineer` — не запускается (решение 20).
- Основной расход — пара `backend-dev` + `qa-engineer` (45 AC, две внешние стороны: Mars API и хост картинок).

## 9. Внешние запросы
Одно «ок» на весь список. Все — только чтение, без ключей, из контейнера `web`, `User-Agent` `adrb-site/<версия>`.

| # | Кто | Запрос | Сколько | Зачем |
|---|---|---|---|---|
| 1 | тимлид (AC-44) | `… exec web python manage.py refresh_mars` (первый): Mars API `GET /api/v2/rovers/{perseverance,curiosity}/photos?sample_type=full&per_page=50` + превью с `https://mars.nasa.gov/…` | Mars API 2 (≤ 6 с повторами); `mars.nasa.gov` ≤ 24 (по фикстурам ожидается ≈ 9; с редиректами ≤ 4 на картинку) | живой прогон, проверка хоста картинок (F5) |
| 2 | тимлид (AC-44) | второй запуск `refresh_mars` | Mars API 2 (≤ 6); `mars.nasa.gov` 0–24 (ожидается 0) | идемпотентность |
| 3 | тимлид (`/mars-contract`, AC-37) | `contract_live`: 2 списка + `notarover` + `GET /photos/{id}` | 4 за прогон (3 в лимите), до 2 прогонов | контракт на живом сервисе |
| 4 | — | перезапись фикстур Mars API | 0 | не нужна: фикстуры 2026-11-21 покрывают отбор (F3, F4) |

Итого: Mars API — до 12 запросов (до 20 с повторами), в лимите 60/мин и 2000/ч; `mars.nasa.gov` — до 48 (ожидается ≈ 9–15). **Не нужны:** PyPI (Pillow, `httpx`, `tenacity` уже есть; `Dockerfile` не меняется), 7Timer, Open-Meteo, adrb.org, NASA API ключи, GitHub (пуш — отдельное «ок»). Dev-`scheduler` по-прежнему стартует только с `--profile scheduler`: после этапа в dev он делал бы 16 запросов в сутки к Mars API и до 24 скачиваний за запуск — только когда владелец сам включит профиль.

## 10. Вопросы владельцу
1. **Картинки — локальные превью** (решение 1Б, ADR 0010): `refresh_mars` скачивает превью выбранных кадров с `mars.nasa.gov`, уменьшает до 800 px и отдаёт с нашего хоста; браузер посетителя на внешние хосты не ходит. — Рекомендую да. Если прямые ссылки (1А): без `previews.py`, `images.py`, `mars-images` и вопроса 2; превью `medium → small → img_src`, `referrerpolicy="no-referrer"`, у Curiosity — блок 4:3 без известных размеров; на этапе 7 CSP `img-src` с `https://mars.nasa.gov`; e2e-страж «без внешних запросов» получает исключение для этого хоста; AC-11, AC-20…AC-24 упрощаются.
2. **Новый внешний хост для сервера** — `mars.nasa.gov` (список — переменная `MARS_IMAGE_HOSTS`), до 24 скачиваний за запуск раз в 3 часа, без повторов. — Рекомендую да. Если нет — вариант 1А (картинки из браузера посетителя).
3. **Правки `docs/MARS-API.md`** (раздел 4): `MARS_API_PUBLIC_URL` для ссылки «снимок в Mars API», предел ответа 2 МБ, описание превью, `title`/`width`/`height` не используются, чужой `rover`/`sample_type` — нарушение контракта. — Рекомендую да. Без `MARS_API_PUBLIC_URL` на демо ссылка может вести на внутренний адрес (F14); без предела 2 МБ остаётся расхождение с `ARCHITECTURE.md` §6.
4. **«Один кадр на камеру» — левая и правая камеры прибора считаются одной** (`camera_group`). — Рекомендую да (нет почти одинаковых соседних кадров). Если буквально по коду камеры — `camera_group` = `code`, на фикстурах 14 кадров вместо 9, на главной у Curiosity две Navcam подряд; меняются ожидания AC-5…AC-7, AC-11.
5. **Меню:** пункт «Марс» третьим, всего 10; на телефоне меню свёрнуто, на 960 px `designer` проверяет строку. — Рекомендую да. Если не в меню — только блок на главной и ссылка из него, тесты меню остаются на 9. На этапе 6 («Небо», 11 пунктов) предлагаю вернуться к группировке «Прогноза / Марс / Небо».
6. **Скрытие кадра волонтёром** (`is_hidden` в админке; остальное — только просмотр). — Рекомендую да. Если нет — админка только для просмотра, поле и AC-24 убираются.
7. **Названия марсоходов на `sr`:** «Персеверанс», «Кјуриосити» (на `sr-latn` — «Perseverans», «Kjuriositi» транслитерацией). — Рекомендую кириллицей (так пишут сербские СМИ — не проверено, решит `content-editor`). Если оставить латиницей на всех языках — msgstr = msgid.
8. **Дата под снимком** — по `taken_at` в Europe/Belgrade (страница — с временем), а не `earth_date` как есть. — Рекомендую да. Если `earth_date` — без времени, AC-28 меняется: дата всегда как в Mars API.
9. **Внешние запросы раздела 9** (Mars API до 12, `mars.nasa.gov` до 48) — одним «ок». — Если живой прогон не одобрен, AC-44 не выполнен и «снимки обновляются по расписанию» подтверждено только тестами; хост картинок (F5) остаётся «не проверено».

## 11. Расхождения документов и кода (сторону не выбираю)
1. `ARCHITECTURE.md` §6, «Поток»: у клиента источника — «таймаут, ретраи, **предел размера**»; у `MarsApiClient` предела размера нет (F2). Предложение — решение 9.
2. `ARCHITECTURE.md` §6, «Поток»: «в **одной** транзакции: запись в БД, очистка устаревшего, `record_success`»; для Mars предлагается транзакция на марсоход и `record_success` после обоих (решения 3, 10) — нужна правка §6 и ADR 0002.
3. `ARCHITECTURE.md` §4: `MarsPhoto` — «…превью, ссылка…»; `docs/proposals/stage-1.md` §6 предлагал хранить `width`, `height` и превью `medium → small → img_src`; эта спецификация — локальное превью с размерами файла и `medium → large → img_src` (решения 1, 12).
4. `docs/MARS-API.md`: ссылка `{MARS_API_BASE_URL}/photos/{id}` при возможном внутреннем адресе `refresh_mars` на демо (`stage-1.md`, решение 9) — F14, вопрос 3.
5. `docs/MARS-API.md`: `title` — «запасной `alt`», `width`/`height` — «пропорции кадра заранее»; в этой спецификации оба не используются (раздел 4, п. 3).
6. `design/README.md`: превью главной «заданные width/height (aspect 4:3)», реальные кадры не 4:3 (F3) — решение 14.
7. `apps/mars/apps.py`: `verbose_name = "Mars"` без gettext (F13) — известно, пункт плана этапа 5.
8. `ARCHITECTURE.md` §8 и `e2e/README.md`: сценариев для Марса нет (F15); предлагаются 7 и 8 (6.8).
9. `tests/views/test_home.py`, `test_forecast_page.py` ожидают «Mars today» в `#soon` — после этапа его там нет (задача `qa-engineer`).

## 12. Уточнения тимлида после «ок» (2026-11-22, по отчёту architect при написании ADR 0010)
1. **Дедлайн скачивания превью.** У `ImageDownloader` — общий дедлайн `PREVIEW_DEADLINE_SECONDS = 30` на одну картинку (все редиректы и чтение тела вместе), как дедлайн 60 с у источников этапа 4. Превышение — `MarsImageError`, без повтора, следующий кандидат. Дополняет AC-22 (тест: медленное тело → ошибка, файл не создан).
2. **Источник превью на чужом хосте** — поведение по спецификации не меняется: кадр принимается (6.3.1 проверяет только `https://`), скачивание отклоняется до запроса, `SourceStatus("mars-images")` — ошибка. Это сигнал волонтёру/админу, что NASA сменила хост и нужно поправить `MARS_IMAGE_HOSTS`.
3. **Удаление файла превью** при удалении строки — через сигнал `post_delete` (работает и для `QuerySet.delete`), не через переопределение `Model.delete`.
4. **Путь превью стабилен:** перед сохранением файл по пути `mars/<rover>/<api_id>.jpg`, если он уже есть, удаляется, чтобы хранилище не добавило суффикс; `MarsPhoto.preview` всегда равен этому пути. Дополняет AC-21/AC-23.

## 13. Решения тимлида по ревью (2026-11-22)
По `reviewer` (REQUEST CHANGES: M1, m1–m6, n1–n8) и `security-reviewer` (0 CRITICAL/HIGH/MEDIUM; L1–L3, I1–I10):
1. **Дедлайн картинки — честный и проверяемый** (M1, m1, m2). `ImageDownloader(..., clock: Callable[[], float] = time.monotonic, deadline: float = PREVIEW_DEADLINE_SECONDS)`; каждому запросу — `httpx.Timeout(min(15, remaining), connect=min(5, remaining))`; превышение — `MarsImageError("image download is too slow")`. Тесты — подставными часами, без `sleep`, с проверкой текста ошибки; integration — валидный JPEG кусками.
2. **Дедлайн клиента Mars API** (L2): 60 с на одну попытку (как у источников этапа 4), тем же способом; превышение — `MarsApiUnavailable` (сетевой класс, повтор по общим правилам). `docs/MARS-API.md` не меняется (поведение сайта, не контракт); записывается в ADR 0010 и `ARCHITECTURE.md` §7.
3. **Правила приёма кадра** (m3, I10) — кадр отбрасывается, как кадр без `credit`, если: `credit` после `strip()` длиннее 300 (не обрезать — авторство не искажаем); `camera_code` длиннее 40; `api_id` или `sol` больше 2 147 483 647; URL картинки длиннее 1000 или с логином/паролем. `camera_name` длиннее 200 — обрезается (подпись, не авторство). `source_link` длиннее 1000 или не `http(s)` → `""`. Записать в 6.3.1 (этот раздел) и ADR 0010.
4. **Ссылка «Снимак у Mars API»** (L1): `MARS_API_BASE_URL` проходит ту же проверку, что и `MARS_API_PUBLIC_URL` (без логина, query, fragment); запасной адрес для ссылки посетителя — только `https://`; иначе ссылки нет (шаблон её не выводит). `MARS_API_PUBLIC_URL` — в чек-лист демо (этап 7).
5. **Память превью** (L3): для JPEG — `draft("RGB", (1600, 1600))` до `load()`; предел 50 Мп остаётся (AC-21); `mem_limit` для `scheduler` — этап 7.
6. **`MARS_IMAGE_HOSTS` проверяется при старте** (I5): каждое значение — имя хоста (буквы, цифры, `-`, `.`, без схемы, порта, `*`), список не пуст — иначе `ImproperlyConfigured`.
7. Ссылки наружу в `_photo.html` — `rel="noopener noreferrer"` (I8); значки свежести не читаются скринридером, без `!important` (n7).
8. Мелочи: `logger` (n4), docstring про внешнюю транзакцию (n5), проверка `ROVERS == tuple(Rover.values)` (n6), содержательные проверки текста ошибок (n2), docstring AC-19 (n3), пакет `e2e/data` → `e2e/scenario_data` (n1), счёт запросов: 2 × 8 = **16** запросов в сутки к Mars API (m6; исправлено в 6.5 и разделе 9 этим пунктом).
9. Отложено на этап 7: CSP `img-src 'self'` и заголовки `/media/`, `mem_limit`, мониторинг `SourceStatus` (`mars`, `mars-images`), `trust_env=False` во всех клиентах источников (I3), инвентарь Unfold для readonly `URLField` (I6), `Accept-Encoding: identity` (I1), проверка приватных адресов для всех источников (I4) — решение `architect`.
10. n8 проверено: живого `refresh_mars` не было (в dev нет `SourceStatus("mars")` и строк `MarsPhoto`); пустые каталоги `media/mars/*` — от временных заглушек `frontend-dev`, удалены.
