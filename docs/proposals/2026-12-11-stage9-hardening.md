# Этап 9. Укрепление: бэкенд без демо-хоста — спецификация

Статус: одобрено владельцем 2026-12-12 (ответы на вопросы §10 — по рекомендациям; внешние запросы — ровно по §9)
Автор: architect. База: `02f12c2`. Issue: #? (метка `stage:9`).

## 0. Цель и границы
- **Цель:** владелец получает сайт, который ещё до демо-хоста закрывает пункты security-ревью, не зависящие от хоста: исходящие запросы источников не уходят во внутреннюю сеть, через прокси из окружения и не распаковывают бомбу; prod-настройки не стартуют с опасными значениями; публичный сайт отдаёт `Permissions-Policy` и CSP в режиме Report-Only, медиа — песочницу; осиротевшие медиафайлы убираются командой.
- **Входит:**
  1. Фабрика httpx-клиентов источников: `trust_env=False`, `Accept-Encoding: identity`, отказ от сжатого ответа (пункты 5.5, 5.6 таблицы §2а `stage-7.md`).
  2. Проверка приватных адресов исходящих запросов — ADR 0013 (пункт 5.7).
  3. `config/settings/prod.py`: проверки `SITE_URL`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` при `DEBUG=False` (пункт 3.1; полностью совпадает с AC-31 `stage-7.md`, см. §1, факт 12).
  4. `check --deploy --fail-level WARNING`: закрыть всё, что закрывается без хоста; HSTS — записать, не включать.
  5. `Permissions-Policy` расширенная, из Django (пункт 0.5).
  6. CSP публичного сайта, Report-Only, на встроенной поддержке Django 6.1 (пункты 0.4, 5.2); `/admin/` исключён.
  7. `/media/*`: `Content-Security-Policy: default-src 'none'; sandbox` в dev из Django; для prod — строка Caddy (пункт 2.3).
  8. Чистка осиротевших медиафайлов — команда `cleanup_media` (журнал Р4).
  9. `pip-audit` — подключение описано; запуск и зависимость — только после «ок» (пункт 0.7).
- **Не входит:**
  - Всё, что требует демо-хоста: Funnel, site-блок Caddy по имени хоста, `ALLOWED_HOSTS`/`CSRF_TRUSTED_ORIGINS`/`SITE_URL` под хост (значения), HSTS (включение), `mem_limit`, `request_body`, бэкапы, изоляция сети демо, внешняя проверка доступности — этап 7.
  - CSP админки (Unfold): отдельный пункт этапа 9 со своей спецификацией. Вход — `ARCHITECTURE.md` §9 «CSP админки»; сейчас `/admin/` не получает ни одного CSP-заголовка (Р8).
  - Мониторинг `SourceStatus` (пункты 4.2, 5.4): нужен канал оповещения — решение владельца; отдельная задача этапа 9.
  - Лимит попыток входа и 2FA (0.2а), ICC-профиль (2.5), readonly `URLField` Unfold (5.8), реальный IP посетителя — этап 9, отдельно.
  - Закрепление базовых образов по digest (0.6): actions уже закреплены по SHA (`.github/workflows/ci.yml`), образы (`python:3.13-slim`, `postgres:17-alpine`, `caddy:2-alpine`) — нет. Без хоста возможно, но нужен `docker pull`/запрос digest в реестр (внешний запрос) и зона `devops` — вопрос 6.
  - Отчёт тестов-витрина, Lighthouse, открытие кода — этап 9, отдельно.
  - Правка `ARCHITECTURE.md` §6/§9, `MARS-API.md`, `DATA-SOURCES.md` — после «ок» (§4, §5).
- **Готово, когда (эта часть):** все AC §2 зелёные в `/check`; `manage.py check --deploy` под `config.settings.prod` с корректным env даёт ровно `security.W004` (HSTS, ждёт хоста); reviewer и security-reviewer — APPROVE. Этап 9 целиком (`docs/PLAN.md`) — не закрывается этой частью.

## 1. Факты
1. Django 6.1.3, `httpx` 0.28.1, `httpcore` 1.0.9, `respx` 0.23.1 (контейнер `web`, 2026-12-11).
2. В Django 6.1 есть CSP: `django.middleware.csp.ContentSecurityPolicyMiddleware`, `SECURE_CSP`, `SECURE_CSP_REPORT_ONLY` (по умолчанию `{}` — заголовка нет), `django.utils.csp.CSP` (`SELF`, `NONE`, `NONCE`…), `build_policy(config, nonce)`, декораторы `csp_override`/`csp_report_only_override` (ставят `response._csp_config`/`_csp_ro_config`), контекст-процессор `django.template.context_processors.csp`. Middleware не перезаписывает заголовок, если он уже есть в ответе; пустой конфиг — заголовка нет. Проверки: `security.E026` (не dict), `security.W027` (есть `CSP.NONCE`, нет контекст-процессора). Источник: `.venv/…/django/middleware/csp.py`, `utils/csp.py`, `core/checks/security/base.py`.
3. В Django 6.1 нет настройки `Permissions-Policy` (grep по пакету — 0). По умолчанию `SECURE_REFERRER_POLICY="same-origin"`, `SECURE_CROSS_ORIGIN_OPENER_POLICY="same-origin"`, `SECURE_CONTENT_TYPE_NOSNIFF=True` (`global_settings.py`).
4. `respx` по умолчанию подменяет `handle_request` у `httpcore.ConnectionPool`/`HTTPConnection`/`HTTPProxy` (`respx/mocks.py`, `HTTPCoreMocker`) — network backend пула в `respx`-тестах не вызывается. `httpx.HTTPTransport.__init__` не принимает `network_backend`, строит `self._pool = httpcore.ConnectionPool(...)`; `httpcore.ConnectionPool` принимает `network_backend`. `httpx.map_httpcore_exceptions` пропускает исключения не из `httpcore` без изменений. `httpcore` передаёт в `start_tls` `server_hostname` из origin запроса (`httpcore/_sync/connection.py:151`).
5. Три места создают `httpx.Client`: `apps/sky/sources/http.py:99` (`BaseSourceClient`), `apps/mars/sources/mars_api.py:330` (`MarsApiClient`), `apps/mars/sources/images.py:58` (`ImageDownloader`). Везде `follow_redirects=False`, `trust_env` по умолчанию (`True`), `Accept-Encoding` по умолчанию `httpx` (`gzip, deflate`). Предел размера считается по распакованным блокам (`iter_bytes`).
6. Отвечают ли источники без сжатия на `Accept-Encoding: identity` — **не проверено** (в фикстурах `tests/fixtures/upstream/` заголовков ответа нет).
7. `MARS_API_BASE_URL=https://solindex.net` в `.env` и `.env.example`; `ARCHITECTURE.md` §9 допускает на демо `http://host.docker.internal:8000`.
8. `config/settings/test.py` наследует `base`, не `prod` (`from .base import *`), `ALLOWED_HOSTS=["*"]`, `DEBUG=False` — проверки `prod.py` тесты не затрагивают. `base.py` читает `.env`, если `DJANGO_SETTINGS_MODULE` не оканчивается на `.test` → `manage.py --settings config.settings.prod` в контейнере читает локальный `.env`.
9. `check --deploy` под `config.settings.prod` с 64-символьным `DJANGO_SECRET_KEY` (локально, 2026-12-11): `security.W004` (HSTS) и `security.W008` (из локального `.env`: `DJANGO_SECURE_SSL_REDIRECT=false`). Других предупреждений нет. Без хоста закрывать в настройках нечего, кроме того, чтобы проверка не зависела от локального `.env` (Р6).
10. `templates/base.html:19–23` — единственный исполняемый inline-скрипт сайта (тема до первой отрисовки); JSON-LD — `type="application/ld+json"` (CSP его не исполняет). Атрибутов `style=`, `on*=`, элементов `<style>`, `<iframe>` в `templates/` — 0. `url(` в `static/css` — только шрифты. `hx-` атрибутов в `templates/` — 0 (htmx подключён, но не используется). htmx 2 при загрузке вставляет `<style>` для `.htmx-indicator` (`includeIndicatorStyles`, по умолчанию `true`) — нарушение `style-src 'self'`.
11. Санитайзер текста (`apps/core/html.py`): атрибуты — только `a[href]`; `img` и `style` недопустимы → в rich text нет картинок и inline-стилей.
12. `docs/proposals/stage-7.md` (черновик, отложен) относит к «до показа» пункты 2.3 (`/media/*` CSP в Caddy) и 3.1 (`prod.py`, AC-31/AC-32). Эта спецификация делает код 3.1 и dev-часть 2.3 сейчас; при «ок» тимлид отмечает в `stage-7.md`, что AC-31/AC-32 закрыты этапом 9, а строка Caddy — задача `devops` (§7).
13. `infra/Caddyfile` ставит для всего `:80` `X-Content-Type-Options`, `Referrer-Policy "strict-origin-when-cross-origin"`, `Permissions-Policy "camera=(), microphone=(), geolocation=()"`, `-Server`. Из-за `-Server` блок `header` отложенный (`defer`) и **перезаписывает** одноимённые заголовки Django: в prod `Referrer-Policy` — `strict-origin-when-cross-origin`, в dev — `same-origin` (расхождение dev/prod; не проверено на работающем Caddy).
14. Файлы медиа пишутся в `FileField.pre_save` внутри транзакции: админка (`changeform_view` под `transaction.atomic`), `load_content` (в `atomic`, но фото запрещены фикстурами). Старые файлы удаляются после коммита (`apps/core/images.py::delete_file_after_commit`), новые при откате остаются. Превью Марса (`apps/mars/services.py::_store_preview`) — вне транзакции, свой `try/except` удаляет файл. Каталоги загрузок: `blog/`, `blog/observations/`, `events/`, `society/people/`, `society/telescopes/`, `mars/<rover>/`. `InMemoryStorage` (тесты) поддерживает `listdir` и `get_modified_time`.
15. Actions в CI закреплены по SHA; базовые образы — по тегам (`Dockerfile`, `docker-compose*.yml`).

## 2. Критерии приёмки
Общие условия: обычные тесты не ходят в сеть (`respx` или подмена `apps.core.outbound.resolve_host` и `httpcore.SyncBackend.connect_tcp`); время фиксировано там, где важен возраст файла.

### 2.1. Исходящие запросы (ADR 0013)
| AC | Вход → результат | Кто проверяет | Слой теста |
|---|---|---|---|
| AC-1 | `is_public_address(x)` → `True` для `8.8.8.8`, `1.1.1.1`, `93.184.215.14`, `2606:4700:4700::1111`; `False` для `127.0.0.1`, `10.0.0.1`, `172.16.0.1`, `192.168.65.254`, `100.64.0.1`, `100.100.100.100`, `169.254.169.254`, `0.0.0.0`, `255.255.255.255`, `224.0.0.1`, `192.0.2.1`, `198.18.0.1`, `::1`, `::`, `fe80::1`, `fc00::1`, `fd7a:115c:a1e0::1`, `ff02::1`, `::ffff:127.0.0.1`, `::ffff:10.0.0.1`, `""`, `"mars.nasa.gov"` | qa-engineer | unit |
| AC-2 | `PublicOnlyNetworkBackend().connect_tcp("img.example", 443, timeout=5)`, `resolve_host` → `["93.184.215.14"]`, `SyncBackend.connect_tcp` подменён и записывает аргументы → вызван один раз с `host="93.184.215.14"`, `port=443`, `timeout=5` | qa-engineer | unit |
| AC-3 | То же, `resolve_host` → `["93.184.215.14", "10.0.0.5"]` (и отдельно `["127.0.0.1"]`, `["::ffff:169.254.169.254"]`) → `BlockedAddressError`; `str(exc)` содержит `img.example`; `exc.host == "img.example"`; `SyncBackend.connect_tcp` не вызван | qa-engineer | unit |
| AC-4 | Хост — IP-литерал `127.0.0.1` (резолвер настоящий, сети не нужно) → `BlockedAddressError`; `resolve_host` бросает `socket.gaierror` → `httpcore.ConnectError` | qa-engineer | unit |
| AC-5 | `resolve_host` → `["93.184.215.14", "93.184.215.15"]`, первый `connect_tcp` бросает `httpcore.ConnectError`, второй успешен → возвращён поток второго; оба падают → `httpcore.ConnectError` | qa-engineer | unit |
| AC-6 | `make_source_http_client(headers={"User-Agent": "x", "Accept": "application/json"}, timeout=httpx.Timeout(10, connect=5))` → `client.trust_env is False`, `client.follow_redirects is False`, `client.headers["Accept-Encoding"] == "identity"`, `client.headers["User-Agent"] == "x"`; переданный `Accept-Encoding: gzip` всё равно даёт `identity` | qa-engineer | unit |
| AC-7 | Без `respx`: клиент из `make_source_http_client(..., public_only=True)`, `resolve_host` → `["93.184.215.14"]`, `SyncBackend.connect_tcp` подменён и возвращает поток, у которого `start_tls(ssl_context, server_hostname, timeout)` записывает `server_hostname` и бросает `httpcore.ConnectError` → `GET https://mars.nasa.gov/a.jpg` бросает `httpx.ConnectError`; записано `host="93.184.215.14"`, `server_hostname="mars.nasa.gov"` (страж подмены `_pool` и TLS по имени) | qa-engineer | integration |
| AC-8 | То же с `public_only=False` и `resolve_host` → `["10.0.0.5"]` → `resolve_host` не вызван, `connect_tcp` вызван с `host="mars.nasa.gov"` (обычный backend) | qa-engineer | integration |
| AC-9 | `SevenTimerClient`, `OpenMeteoClient`, `MarsApiClient`, `ImageDownloader` из `from_settings()` под `respx` → у записанного запроса `Accept-Encoding: identity`; `User-Agent` и `Accept` — как раньше | qa-engineer | unit (7Timer, Open-Meteo, картинки), contract (Mars API) |
| AC-10 | `respx` отвечает 200 с `Content-Encoding: gzip` и gzip-телом валидного JSON/картинки → `SourceFormatError` (7Timer, Open-Meteo), `MarsApiContractError` (Mars API), `MarsImageError` (картинка); сообщение содержит `Content-Encoding`; ровно 1 запрос (без повтора). `Content-Encoding: identity` и `Content-Encoding: ` (пусто) → ответ принят | qa-engineer | unit / contract (Mars API) |
| AC-11 | Без `respx`, `resolve_host` → `["10.0.0.5"]`: `SevenTimerClient.from_settings()` → `SourceRequestError`, `reason == "blocked_address"`, `resolve_host` вызван 1 раз (без повторов); `MarsApiClient.from_settings()` при `MARS_API_ALLOW_PRIVATE_ADDRESS=False` → `MarsApiRequestError`, `code == "blocked_address"`; `ImageDownloader.from_settings().fetch("https://mars.nasa.gov/a.jpg")` → `MarsImageError`, сообщение `image host resolves to a non-public address` | qa-engineer | unit (sky, картинки), contract (Mars API) |
| AC-12 | `MARS_API_ALLOW_PRIVATE_ADDRESS=True`, `resolve_host` → `["10.0.0.5"]`, `SyncBackend.connect_tcp` подменён и записывает → `MarsApiClient.from_settings()` соединяется (`connect_tcp` вызван с `host` = имя из `MARS_API_BASE_URL`); `ImageDownloader.from_settings()` с тем же флагом → по-прежнему `MarsImageError` (флаг не действует на картинки) | qa-engineer | contract (Mars API), unit (картинки) |
| AC-13 | Редирект картинки: `respx` для `https://mars.nasa.gov/a.jpg` → 302 на `https://mars.nasa.gov/b.jpg` → 200; существующие проверки `_check_url` (схема, порт, хост) не изменились — текущие тесты `tests/unit/test_mars_images_source.py` зелёные без правок | qa-engineer | unit |
| AC-14 | `refresh_7timer` с заблокированным адресом (подмена `resolve_host` → `["127.0.0.1"]`, без `respx`) → код ≠ 0; `SourceStatus("7timer")`: `consecutive_failures` +1, `last_error` содержит `non-public address`; снимки `ForecastSnapshot` и `ForecastPoint` не изменились | qa-engineer | integration |
| AC-15 | `MARS_API_ALLOW_PRIVATE_ADDRESS`: env `true`/`false`/не задано → `True`/`False`/`False`; `config/settings/test.py` задаёт `False` явно | qa-engineer | unit |
| AC-16 | В `apps/` нет `httpx.Client(` вне `apps/core/outbound.py` (поиск по исходникам) | reviewer | ревью (ручная: grep) |

### 2.2. Prod-настройки и `check --deploy`
| AC | Вход → результат | Кто проверяет | Слой теста |
|---|---|---|---|
| AC-17 | `validate_production_settings(debug=False, site_url=…, allowed_hosts=…, csrf_trusted_origins=…)` → `ImproperlyConfigured` с именем нарушенной настройки в сообщении для каждого: `site_url=""`; `"http://adrb.example"`; `allowed_hosts=["*"]`; `[".adrb.example"]`; `["adrb.example", "*"]`; `[]`; хост `SITE_URL` не в `allowed_hosts` (`"https://adrb.example"` при `["other.example"]`); `csrf_trusted_origins=["http://adrb.example"]`; `["https://*.adrb.example"]`; `["*"]` | qa-engineer | unit |
| AC-18 | Корректные наборы → `None`: (`"https://adrb.example"`, `["adrb.example"]`, `[]`); (`"https://adrb.example:8443"`, `["adrb.example", "localhost"]`, `["https://adrb.example:8443"]`). `debug=True` с любыми значениями из AC-17 → `None` | qa-engineer | unit |
| AC-19 | Подпроцесс `python -c "import config.settings.prod"` с env `DJANGO_READ_ENV_FILE=false`, `DJANGO_SECRET_KEY` (64 символа), `DATABASE_URL` (как у тестов): `SITE_URL=""` → код ≠ 0, в stderr `SITE_URL`; `SITE_URL=https://adrb.example`, `DJANGO_ALLOWED_HOSTS=adrb.example` → код 0 | qa-engineer | integration |
| AC-20 | Подпроцесс `python manage.py check --deploy --settings config.settings.prod` с env AC-19 (корректный набор), без `DJANGO_SECURE_SSL_REDIRECT` и `DJANGO_HSTS_SECONDS` → множество ID предупреждений == `{"security.W004"}` | qa-engineer | integration |
| AC-21 | `DJANGO_READ_ENV_FILE=false` → `base.py` не читает `.env` при любом `DJANGO_SETTINGS_MODULE`; не задано → поведение прежнее. Проверка: AC-20 в контейнере разработчика, где `.env` содержит `DJANGO_SECURE_SSL_REDIRECT=false`, даёт ровно `W004` (без `W008`) — значит `.env` не прочитан; условие в `base.py` — ревью | reviewer | ревью + AC-20 локально |

### 2.3. Заголовки
Точные значения — §6.3.
| AC | Вход → результат | Кто проверяет | Слой теста |
|---|---|---|---|
| AC-22 | `GET /sr/`, `/en/`, `/sr-latn/`, `/sr/mars/`, `/sr/nepostoji/` (404), `/health`, `/robots.txt`, `/admin/login/` → заголовок `Permissions-Policy` ровно один, значение == `PERMISSIONS_POLICY_HEADER` (§6.3) | qa-engineer | views |
| AC-23 | `GET /sr/`, `/en/`, `/sr-latn/`, `/sr/mars/`, `/sr/nepostoji/` → `Content-Security-Policy-Report-Only` ровно один, значение == `CSP_REPORT_ONLY_HEADER`; заголовка `Content-Security-Policy` нет | qa-engineer | views |
| AC-24 | `GET /admin/login/`, `/admin/` (302) → нет ни `Content-Security-Policy`, ни `Content-Security-Policy-Report-Only` | qa-engineer | views |
| AC-25 | `GET /media/blog/nepostoji.jpg` (в тестах маршрута нет → 404) → `Content-Security-Policy: default-src 'none'; sandbox` ровно один, `X-Content-Type-Options: nosniff`, `Content-Security-Policy-Report-Only` нет | qa-engineer | views |
| AC-26 | Вью с уже выставленным `Permissions-Policy` или `Content-Security-Policy-Report-Only` (тестовая вью в `tests/`) → значение вью не перезаписано, заголовок не задвоен | qa-engineer | views |
| AC-27 | HTML `/sr/` и `/sr-latn/`: каждый `<script>` без `src` имеет `type="application/ld+json"`; есть `<script src="/static/js/theme-init.js">` (dev-хранилище) без `defer` и `async`, стоит раньше первого `<link rel="stylesheet">`; есть `<meta name="htmx-config">`, чей `content` — JSON с `"includeIndicatorStyles": false`, `"allowEval": false`, `"allowScriptTags": false` | qa-engineer | views |
| AC-28 | Браузер: `/sr/`, `/en/`, `/sr-latn/`, `/sr/prognoza/`, `/sr/nebo/`, `/sr/mars/`, запись блога, 404 × светлая и тёмная тема → 0 событий `securitypolicyviolation`; тема из `localStorage` применена до первой отрисовки (существующие e2e темы зелёные) | e2e-qa | e2e |

### 2.4. Медиа
| AC | Вход → результат | Кто проверяет | Слой теста |
|---|---|---|---|
| AC-29 | `InMemoryStorage` (фикстура `isolated_media`), время заморожено: `blog/a.jpg` — обложка `Post`; `blog/observations/o.jpg` — `ObservationPhoto.image`; `events/e.jpg` — `Event.cover`; `society/people/p.jpg` — `Person.photo`; `mars/perseverance/1.jpg` — `MarsPhoto.preview` (все созданы 48 ч назад); без ссылок: `blog/b.jpg` (48 ч), `society/telescopes/t.jpg` (48 ч), `blog/c.jpg` (1 ч), `other/z.jpg` (48 ч), `.gitkeep` в корне → `cleanup_media --dry-run` печатает ровно `blog/b.jpg` и `society/telescopes/t.jpg` (по строке, в порядке сортировки) и итог `would delete 2 file(s)`; хранилище не изменилось | qa-engineer | integration |
| AC-30 | То же без `--dry-run` → удалены ровно `blog/b.jpg` и `society/telescopes/t.jpg`, итог `deleted 2 file(s)`; повторный запуск → `deleted 0 file(s)`; код 0 | qa-engineer | integration |
| AC-31 | `--min-age-hours 0` → удаляется и `blog/c.jpg`; `--min-age-hours -1` → `CommandError`; по умолчанию `--min-age-hours` = 24 (файл 23 ч — остаётся, 25 ч — удаляется) | qa-engineer | integration |
| AC-32 | Откат: в `transaction.atomic()` сохранён `Post` с новой обложкой, затем исключение → файл в хранилище есть, строки нет; через 25 ч `cleanup_media` → файл удалён | qa-engineer | integration |
| AC-33 | Ошибка удаления одного файла (`storage.delete` бросает `OSError`) → остальные удалены, файл в выводе с `failed`, код ≠ 0 | qa-engineer | integration |

### 2.5. `pip-audit` (после «ок», вопрос 4)
| AC | Вход → результат | Кто проверяет | Слой теста |
|---|---|---|---|
| AC-34 | Команда §8 в контейнере → 0 уязвимостей или каждая записана в отчёт этапа с решением (обновить / принять / не затрагивает) | backend-dev; security-reviewer | ручная (команда) |
| AC-35 | CI-job `audit` в `.github/workflows/ci.yml` выполняет ту же команду на `uv.lock`; найденная уязвимость → job красный | devops | ручная (прогон CI) |

## 3. Решения
| # | Вопрос | Варианты | Рекомендация | Почему |
|---|---|---|---|---|
| Р1 | Где настраивать httpx-клиенты | правка в трёх местах; одна фабрика | фабрика `apps/core/outbound.py::make_source_http_client` | Одно место для `trust_env`, `identity`, транспорта; AC-16 не даёт обойти |
| Р2 | Проверка приватных адресов | А. резолв до запроса; Б. network backend: резолв + проверка + соединение по тому же IP; В. только allowlist; Г. egress демо | **Б** (ADR 0013) | Нет TOCTOU/rebinding, покрывает редиректы, `respx`-тесты не меняются, проверка тестируется без сети; цена — опора на `HTTPTransport._pool` и верхняя граница `httpx<0.29` |
| Р3 | Внутренний `MARS_API_BASE_URL` | проверять всех; не проверять базовые адреса из env; флаг | флаг `MARS_API_ALLOW_PRIVATE_ADDRESS` (по умолчанию `false`), только для Mars API | Сейчас адрес публичный — защита включена; внутренний на демо — явным решением в env, видно в `/release` |
| Р4 | Сжатые ответы | только `identity`; `identity` + отказ при `Content-Encoding`; своя распаковка с пределом | **`identity` + отказ** при условии проверки источников (§9, вопрос 2) | Закрывает бомбу без своего распаковщика; если источник сжимает вопреки `identity` — для него отдельная задача, отказ не включается |
| Р5 | Где проверки prod | код в `prod.py`; чистая функция | `config/settings/validation.py::validate_production_settings`, вызов в конце `prod.py` | Таблица AC-17/18 тестируется unit, без импорта модуля настроек |
| Р6 | Тест prod-настроек читает локальный `.env` | оставить; флаг | env `DJANGO_READ_ENV_FILE` (по умолчанию `true`) в `base.py` | AC-19/20 воспроизводимы в контейнере и в CI; поведение dev не меняется |
| Р7 | Где `Permissions-Policy` | Caddy; Django middleware | **Django** `apps.core.middleware.PermissionsPolicyMiddleware` + удалить строку из Caddy (devops) | Одинаково в dev, prod и тестах (views); Caddy с `defer` перезаписал бы значение Django |
| Р8 | CSP: механизм и охват | `django-csp`; встроенная Django 6.1; Caddy | встроенная: подкласс `SiteContentSecurityPolicyMiddleware`; публичный сайт — Report-Only; `/admin/` — без CSP; `/media/` — блокирующая `default-src 'none'; sandbox` | Без новой зависимости; админке нужны `'unsafe-eval'` и nonce importmap без своих шаблонов Unfold — это отдельная работа, Report-Only на ней дал бы только шум |
| Р9 | Inline-скрипт темы | файл без `defer`; hash; nonce | **файл** `static/js/theme-init.js`, блокирующий, на том же месте в `<head>` | Политика остаётся `script-src 'self'`; hash ломается от любой правки пробела, nonce — лишняя машинерия; блокирующий скрипт до CSS не даёт вспышки темы |
| Р10 | Отчёты о нарушениях | `report-uri` во вью с логированием; без `report-uri` | **без `report-uri`**; сигнал — e2e AC-28 (`securitypolicyviolation`) и консоль | Публичная POST-ручка без авторизации = мусор в логах и поверхность; внешних сервисов не берём. Перед блокирующей CSP — пересмотреть |
| Р11 | Стиль `.htmx-indicator` и `eval` htmx | убрать htmx; `<meta name="htmx-config">` | meta-config (`includeIndicatorStyles:false`, `allowEval:false`, `allowScriptTags:false`) | htmx в стеке (`CLAUDE.md`); без вставки `<style>` и `eval` политика `'self'` чистая. Что htmx сейчас не используется ни одним шаблоном — вопрос 5 |
| Р12 | `/media/*` в dev и prod | вью с заголовком; middleware по префиксу `MEDIA_URL`; только Caddy | **middleware** (тот же `SiteContentSecurityPolicyMiddleware`) в dev; в prod — `header /media/* Content-Security-Policy "default-src 'none'; sandbox"` в Caddy (devops, «ок») | `static()` не трогаем; тестируется views (AC-25); в prod медиа до Django не доходят |
| Р13 | Осиротевшие файлы | хук отката (в Django нет `on_rollback`); реестр «ожидающих» файлов + чистка в конце запроса; **команда по расписанию** | `cleanup_media [--dry-run] [--min-age-hours N]`, раз в сутки в `scheduler` | Минимум кода, ловит и откаты, и любые прочие утечки (сбой процесса, `OSError` при удалении); окно 24 ч исключает гонку с загрузкой и `refresh_mars` |
| Р14 | `pip-audit` | одноразовый контейнер (`stage-7.md`, 0.7а); dev-зависимость | **dev-зависимость** `pip-audit` (версия в `uv.lock`) + job `audit` в CI | Одна версия локально и в CI; запуск — внешние запросы (§9) → только после «ок» |
| Р15 | HSTS | включить сейчас; ждать хоста | ждать: `DJANGO_HSTS_SECONDS` остаётся env (по умолчанию 0), `W004` — единственное допустимое предупреждение | HSTS привязан к имени хоста (`*.ts.net` даёт W005/W021, `stage-7.md` Р5) |

## 4. Изменения контрактов
`docs/MARS-API.md`, строка 12 «Заголовки запроса» — заменить на (одобряется вместе со спецификацией):

> - Заголовки запроса: `User-Agent: adrb-site/<версия из pyproject.toml>`, `Accept: application/json`, `Accept-Encoding: identity`. Таймаут — 5 с на соединение, 10 с на запрос. Редиректы не выполняем. Прокси из окружения не используем. Тело ответа больше 2 000 000 байт или ответ с `Content-Encoding`, отличным от `identity`, — нарушение контракта, без повтора. Адрес, в который резолвится хост Mars API, должен быть публичным, если не задан `MARS_API_ALLOW_PRIVATE_ADDRESS=true` (ADR 0013).

Сам Mars API ничего менять не должен, если он не сжимает ответ на `identity` (проверка — §9, п. 3). `DATA-SOURCES.md` — предложение тимлиду: в описание запросов 7Timer и Open-Meteo добавить `Accept-Encoding: identity` и правило про `Content-Encoding`.

## 5. ADR
- **0013 «Исходящие запросы источников: только публичные адреса, без прокси из окружения, без сжатия»** — `docs/adr/0013-outbound-public-address-guard.md`, статус «Предложено». Новых зависимостей нет (кроме dev `pip-audit` — по Р14, без ADR: инструмент разработки).
- CSP и `Permissions-Policy` — без ADR (настройки, легко откатить); после «ок» — абзац в `ARCHITECTURE.md` §9 «Заголовки безопасности», и в §9 — `MARS_API_ALLOW_PRIVATE_ADDRESS`, `DJANGO_READ_ENV_FILE`, `cleanup_media` в расписании; в §6 — строка про фабрику клиентов.

## 6. Модель данных и поток
Моделей и миграций нет.

### 6.1. `apps/core/outbound.py` (новый)
- `resolve_host(host: str, port: int) -> list[str]` — уникальные IP из `socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)` в порядке ответа. Модульный атрибут: тесты подменяют `apps.core.outbound.resolve_host`; backend вызывает его через модуль, не через локальную ссылку.
- `is_public_address(ip: str) -> bool` — ADR 0013, п. 3.
- `class BlockedAddressError(Exception)` — атрибуты `host: str`, `addresses: tuple[str, ...]`; сообщение `"<host> resolves to a non-public address"`. Не наследует `OSError` и исключения `httpx`/`httpcore`.
- `class PublicOnlyNetworkBackend(httpcore.SyncBackend)` — `connect_tcp(host, port, timeout=None, local_address=None, socket_options=None)`: `resolve_host`; `socket.gaierror`/пустой список → `httpcore.ConnectError`; любой непубличный → `BlockedAddressError`; иначе `super().connect_tcp(ip, port, …)` по адресам по порядку, первый успех возвращается, все неудачны → последний `httpcore.ConnectError`.
- `class PublicOnlyTransport(httpx.HTTPTransport)` — ADR 0013, п. 2.
- `make_source_http_client(*, headers: Mapping[str, str], timeout: httpx.Timeout, public_only: bool = True) -> httpx.Client` — ADR 0013, п. 1. Константа `IDENTITY_ENCODING = "identity"`.
- `check_content_encoding(response: httpx.Response) -> str | None` — значение `Content-Encoding` (`strip().lower()`), если оно не пусто и не `identity`, иначе `None`; клиенты источников вызывают до чтения тела и превращают в свою ошибку формата.

### 6.2. Клиенты источников
- `BaseSourceClient.__init__`: `self._http = make_source_http_client(headers={"User-Agent": …, "Accept": "application/json"}, timeout=…)`. `_get_json_once`: `except BlockedAddressError` → `SourceRequestError(f"{name} {exc}", reason="blocked_address")` (не повторяется); `check_content_encoding` → `SourceFormatError(f"{name} response has Content-Encoding {value}", status=status)`.
- `MarsApiClient`: фабрика с `public_only=not settings.MARS_API_ALLOW_PRIVATE_ADDRESS` (в `from_settings`; конструктор получает `public_only: bool = True`); `BlockedAddressError` → `MarsApiRequestError(..., code="blocked_address")`; `Content-Encoding` → `MarsApiContractError`.
- `ImageDownloader`: фабрика с `public_only=True` всегда; `BlockedAddressError` → `MarsImageError("image host resolves to a non-public address")`; `Content-Encoding` → `MarsImageError("image response has Content-Encoding <value>", status=status)`.
- `pyproject.toml`: `httpx>=0.28,<0.29`.

### 6.3. Настройки и заголовки
- `config/settings/base.py`:
  - `DJANGO_READ_ENV_FILE` (env bool, по умолчанию `true`) — условие чтения `.env` дополняется им.
  - `MARS_API_ALLOW_PRIVATE_ADDRESS: bool = env.bool("MARS_API_ALLOW_PRIVATE_ADDRESS", default=False)`.
  - `MIDDLEWARE`: сразу после `django.middleware.security.SecurityMiddleware` — `apps.core.middleware.PermissionsPolicyMiddleware`, затем `apps.core.middleware.SiteContentSecurityPolicyMiddleware` (встроенный `django.middleware.csp.ContentSecurityPolicyMiddleware` в списке **не** указывается — подкласс заменяет его).
  - `PERMISSIONS_POLICY: dict[str, list[str]]` — функции по алфавиту, все с пустым списком.
  - `SECURE_CSP = {}`; `SECURE_CSP_REPORT_ONLY` — словарь на `CSP.SELF`/`CSP.NONE` в порядке ниже.
  - `MEDIA_CSP = {"default-src": [CSP.NONE], "sandbox": True}`.
  - Контекст-процессор `django.template.context_processors.csp` не добавляется (nonce не используется; `W027` не возникает).
- `config/settings/test.py`: `MARS_API_ALLOW_PRIVATE_ADDRESS = False` явно.
- `config/settings/validation.py::validate_production_settings(*, debug: bool, site_url: str, allowed_hosts: Sequence[str], csrf_trusted_origins: Sequence[str]) -> None`; правила — AC-17/18 (`SITE_URL` непустой и `https://`; `ALLOWED_HOSTS` непустой, без `*` и без элементов, начинающихся с `.`; хост `SITE_URL` — в `ALLOWED_HOSTS`; каждый `CSRF_TRUSTED_ORIGINS` — `https://`, без `*`). `prod.py` в конце: `validate_production_settings(debug=DEBUG, site_url=SITE_URL, allowed_hosts=ALLOWED_HOSTS, csrf_trusted_origins=CSRF_TRUSTED_ORIGINS)`.
- `apps/core/middleware.py` (те же имена — в тестах как константы ожидаемых значений):
  - `PermissionsPolicyMiddleware` — на каждый ответ, если заголовка нет: `Permissions-Policy` = `", ".join(f"{f}=({' '.join(v)})" for f, v in settings.PERMISSIONS_POLICY.items())`.
  - `SiteContentSecurityPolicyMiddleware(ContentSecurityPolicyMiddleware)` — `process_response`: путь начинается с `reverse("admin:index")` → ответ без изменений; путь начинается с `settings.MEDIA_URL` → `Content-Security-Policy` = `build_policy(settings.MEDIA_CSP)` (если нет), Report-Only не ставится; иначе — поведение родителя.

Ожидаемые значения (точные строки для тестов):
- `PERMISSIONS_POLICY_HEADER = "accelerometer=(), browsing-topics=(), camera=(), display-capture=(), geolocation=(), gyroscope=(), hid=(), magnetometer=(), microphone=(), midi=(), payment=(), screen-wake-lock=(), serial=(), usb=(), xr-spatial-tracking=()"`. Не включены намеренно: `publickey-credentials-get` (2FA через ключи доступа — этап 9), `fullscreen`, `autoplay` (не нужны, вреда нет), `interest-cohort` (устарел, Chrome пишет «Unrecognized feature»).
- `CSP_REPORT_ONLY_HEADER = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"`.
- `MEDIA_CSP_HEADER = "default-src 'none'; sandbox"`.
- Без изменений: `X-Frame-Options: DENY` (prod), `Referrer-Policy: same-origin`, `Cross-Origin-Opener-Policy: same-origin`, `X-Content-Type-Options: nosniff` — Django.

### 6.4. Шаблон (frontend-dev, минимальная правка)
- `templates/base.html`: inline `<script>(function(){…})();</script>` (строки 19–23) → `<script src="{% static 'js/theme-init.js' %}"></script>` на том же месте (до `preload` и `stylesheet`), без `defer`/`async`.
- `static/js/theme-init.js` — тот же код без изменений логики.
- Перед `<script src="{% static 'vendor/htmx.min.js' %}" defer>` — `<meta name="htmx-config" content='{"includeIndicatorStyles":false,"allowEval":false,"allowScriptTags":false}'>`.
- `static/js/theme.js`: комментарий «set by the inline script in `<head>`» → «set by `theme-init.js`».
- Координация: `<head>` `base.html` сейчас правит сессия Р5 (шрифты). Правку этапа 9 вносить после слияния Р5 или тимлид сводит обе; конфликт — только соседние строки.

### 6.5. Команда `cleanup_media` (`apps/core/management/commands/cleanup_media.py`)
- Аргументы: `--dry-run`, `--min-age-hours N` (int ≥ 0, по умолчанию 24; меньше 0 → `CommandError`).
- Хранилище — `default_storage`. Обходятся только каталоги `CLEANUP_MEDIA_DIRS = ("blog", "events", "society", "mars")` (константа модуля) рекурсивно через `storage.listdir`; файлы, чьё имя начинается с `.`, пропускаются.
- Занятые имена — объединение значений всех `FileField` (включая `ImageField`) всех моделей `django.apps.apps.get_models()` (непустые `name`).
- Кандидат: файл не занят и `now - storage.get_modified_time(name) >= min_age`. Вывод: по строке на кандидата в порядке сортировки (`<name>`; при ошибке удаления — `<name> failed: <ошибка>`), затем итог `would delete N file(s)` / `deleted N file(s)`. Любая ошибка удаления → код ≠ 0 после обработки всех файлов.
- Расписание (devops, после «ок» — вопрос 3): `infra/crontab` — `53 2 * * *    python /app/manage.py cleanup_media`.

## 7. Задания ролям и общие имена
| Роль | Задача | Файлы |
|---|---|---|
| backend-dev | §6.1–6.3, §6.5: фабрика и проверка адресов, правка трёх клиентов, настройки (`DJANGO_READ_ENV_FILE`, `MARS_API_ALLOW_PRIVATE_ADDRESS`, `PERMISSIONS_POLICY`, CSP, `MEDIA_CSP`, `MIDDLEWARE`), `validation.py` + вызов в `prod.py`, middleware, команда `cleanup_media`, `httpx<0.29`; `.env.example` — закомментированные `MARS_API_ALLOW_PRIVATE_ADDRESS=false` и `DJANGO_READ_ENV_FILE` с пояснением. После «ок» на вопрос 4 — `pip-audit` в dev-группу, `uv lock`, прогон §8. Самопроверка: ruff, mypy, весь `pytest tests` | `apps/core/outbound.py`, `apps/core/middleware.py`, `apps/core/management/commands/cleanup_media.py`, `apps/sky/sources/http.py`, `apps/mars/sources/mars_api.py`, `apps/mars/sources/images.py`, `config/settings/{base,prod,test,validation}.py`, `pyproject.toml`, `uv.lock`, `.env.example` |
| qa-engineer | AC-1…AC-15, AC-17…AC-20, AC-22…AC-27, AC-29…AC-33; по документам, не по реализации. Проверки без сети: подмена `apps.core.outbound.resolve_host` и `httpcore.SyncBackend.connect_tcp`; подпроцессы AC-19, AC-20 — `sys.executable`, `cwd` = корень проекта, env копия `os.environ` + перечисленное. Существующие тесты заголовков запроса дополнить `Accept-Encoding` | `tests/unit/test_outbound.py`, `tests/unit/test_production_settings.py`, `tests/integration/test_outbound_transport.py`, `tests/integration/test_prod_settings_process.py`, `tests/integration/test_cleanup_media.py`, `tests/views/test_security_headers.py`, правки `tests/unit/test_forecast_sources.py`, `tests/unit/test_mars_images_source.py`, `tests/contract/test_mars_api_client.py`, `tests/integration/test_refresh_commands.py` |
| frontend-dev | §6.4 (после слияния Р5 или вместе с тимлидом) | `templates/base.html`, `static/js/theme-init.js`, `static/js/theme.js` |
| e2e-qa | AC-28 (сбор `securitypolicyviolation` через `page.add_init_script` до загрузки) | `e2e/test_csp_report_only.py` |
| devops (после «ок», вопрос 3) | `infra/Caddyfile`: убрать `Permissions-Policy` и `Referrer-Policy` из общего `header` (их ставит Django); добавить `header /media/* Content-Security-Policy "default-src 'none'; sandbox"`; `X-Content-Type-Options` и `-Server` оставить. `infra/crontab`: строка `cleanup_media`. CI: job `audit` (AC-35) | `infra/Caddyfile`, `infra/crontab`, `.github/workflows/ci.yml` |

**Общие имена на стыке:** `apps.core.outbound.{resolve_host, is_public_address, BlockedAddressError, PublicOnlyNetworkBackend, PublicOnlyTransport, make_source_http_client, check_content_encoding, IDENTITY_ENCODING}`; `config.settings.validation.validate_production_settings`; настройки `MARS_API_ALLOW_PRIVATE_ADDRESS`, `PERMISSIONS_POLICY`, `SECURE_CSP`, `SECURE_CSP_REPORT_ONLY`, `MEDIA_CSP`; env `DJANGO_READ_ENV_FILE`, `MARS_API_ALLOW_PRIVATE_ADDRESS`; middleware `apps.core.middleware.PermissionsPolicyMiddleware`, `apps.core.middleware.SiteContentSecurityPolicyMiddleware`; ошибки `SourceRequestError.reason == "blocked_address"`, `MarsApiRequestError.code == "blocked_address"`, `MarsImageError` с `"image host resolves to a non-public address"`; заголовки — три строки §6.3; команда `cleanup_media` (`--dry-run`, `--min-age-hours`), итоги `would delete N file(s)` / `deleted N file(s)`, `CLEANUP_MEDIA_DIRS`; статика `js/theme-init.js`; `<meta name="htmx-config">`.

## 8. Проверка и бюджет
- `/check` (ruff, format, mypy, `makemigrations --check` — миграций нет, `pytest -m unit|integration|views|contract`, e2e).
- Вручную в контейнере: `docker compose -f docker-compose.dev.yml exec -T -e DJANGO_READ_ENV_FILE=false -e SITE_URL=https://adrb.example -e DJANGO_ALLOWED_HOSTS=adrb.example -e DJANGO_SECRET_KEY=<64 символа> web python manage.py check --deploy --settings config.settings.prod --fail-level WARNING` → только `W004`.
- `pip-audit` (только после «ок»): `docker compose -f docker-compose.dev.yml exec -T web sh -c "uv export --frozen --no-dev --format requirements-txt -o /tmp/req-audit.txt && python -m pip_audit --disable-pip --require-hashes -r /tmp/req-audit.txt --progress-spinner off"`.
- Глазами: `/sr/`, `/en/`, `/sr-latn/` × светлая/тёмная × 360 px — тема без вспышки при перезагрузке; DevTools → Console: нет сообщений CSP и «Unrecognized feature»; `/admin/` — без изменений, вкладки и редактор работают.
- Расход architect на эту спецификацию — ~110k токенов (в пределах лимита запуска). data-engineer — один короткий запуск (§9, п. 3), ориентир ≤ 1% недельного лимита.

## 9. Внешние запросы
Одобряются разом. Ни один не выполнялся.
| # | Хост | Сколько | Зачем | Кто |
|---|---|---|---|---|
| 1 | `pypi.org`, `files.pythonhosted.org` | установка `pip-audit` с зависимостями (~15 пакетов) при `uv lock`/пересборке образа | dev-зависимость (Р14) | backend-dev |
| 2 | `pypi.org` (JSON API уязвимостей; база OSV через PyPI) | ~70 запросов за прогон (по пакету `uv.lock`), разово локально; далее — в CI с раннеров GitHub при каждом прогоне | AC-34, AC-35 | backend-dev; devops |
| 3 | `www.7timer.info`, `api.open-meteo.com`, `solindex.net` (Mars API), `mars.nasa.gov` | по 1 GET с `Accept-Encoding: identity` (те же параметры, что в `refresh_*`; для `mars.nasa.gov` — одна картинка из фикстуры `photos_full_perseverance.json`); сохраняются только заголовки ответа | Условие Р4: подтвердить, что ответ без `Content-Encoding` | data-engineer (`/budget before`/`after`), отчёт — `docs/reports/` |

## 10. Вопросы владельцу
1. **ADR 0013 и Р2–Р3** — проверка адресов на уровне соединения для всех источников, внутренний адрес Mars API — только флагом `MARS_API_ALLOW_PRIVATE_ADDRESS`. Рекомендую «да». Если «не проверять базовые адреса из env» — флаг не нужен, guard только у `ImageDownloader` (`public_only` у `BaseSourceClient`/`MarsApiClient` = `False`), AC-11/12/14 сужаются до картинок.
2. **Р4 и §4** — `Accept-Encoding: identity` + отказ от сжатого ответа; правка `MARS-API.md` текстом §4. Рекомендую «да» при условии §9, п. 3. Если «только заголовок» — AC-10 убирается, остаточный риск распаковки записывается в ADR.
3. **Зона devops (Caddy, crontab, CI)** — правки §7 сейчас (без хоста, проверка — локальный `adrb-demo` из `stage-7.md`) или вместе с этапом 7? Рекомендую сейчас: иначе в prod Caddy перезапишет `Permissions-Policy`, а `/media/*` останется без песочницы. `cleanup_media` в расписании удаляет файлы — первый запуск на демо с `--dry-run` и просмотром вывода. Если «с этапом 7» — тимлид переносит строки в `stage-7.md`.
4. **`pip-audit`** — dev-зависимость + разовый прогон + job в CI (§9, п. 1–2). Рекомендую «да». Если «нет» — AC-34/35 откладываются, остаётся разовый одноразовый контейнер этапа 7 (0.7а).
5. **htmx не используется ни одним шаблоном** (`hx-` — 0). Оставить подключённым (с meta-config) или убрать `<script>` до первого использования? Рекомендую оставить — он в стеке, а политика с meta-config чистая; убрать — меньше JS на странице, AC-27 теряет пункт про meta.
6. **Базовые образы по digest** — делать в этом этапе (devops, запрос digest в Docker Hub = внешний запрос) или с этапом 7? Рекомендую с этапом 7: там же обновляются теги `caddy`/`postgres`/`tailscale` (AC-16 `stage-7.md`).
7. **`stage-7.md`** — AC-31/AC-32 (проверки `prod.py`) и код пункта 2.3 переходят сюда; согласны, что тимлид отметит это в `stage-7.md` после «ок»? Рекомендую «да».
