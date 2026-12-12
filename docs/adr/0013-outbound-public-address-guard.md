# 0013. Исходящие запросы источников: только публичные адреса, без прокси из окружения, без сжатия

- Статус: Принято
- Дата: 2026-12-11
- Решение: владелец, 2026-12-12 — спецификация этапа 9 (бэкенд без демо-хоста) [`docs/proposals/2026-12-11-stage9-hardening.md`](../proposals/2026-12-11-stage9-hardening.md), решения Р1–Р4
- Связано: [0002](0002-scheduled-commands.md) (обновления — команды в `scheduler`), [0009](0009-forecast-cache.md) (клиенты прогноза), [0010](0010-mars-photo-cache.md) (Mars API и превью с `mars.nasa.gov`)

## Контекст

Сервер (`scheduler`) делает исходящие HTTP-запросы четырём адресатам: 7Timer и Open-Meteo (`apps/sky/sources/http.py::BaseSourceClient`), Mars API (`apps/mars/sources/mars_api.py::MarsApiClient`) и хост картинок NASA (`apps/mars/sources/images.py::ImageDownloader`). Базовые адреса первых трёх задаёт окружение (`SEVENTIMER_BASE_URL`, `OPEN_METEO_BASE_URL`, `MARS_API_BASE_URL`), редиректы не выполняются. Адреса картинок приходят из чужих данных (ответ Mars API) и могут редиректить; сейчас их проверяет `ImageDownloader._check_url`: `https`, порт 443, хост из `MARS_IMAGE_HOSTS`, на каждом шаге редиректа.

Что не закрыто (security-ревью этапов 4 и 5, `docs/PLAN.md`, этап 7, пункты 5.5–5.7):
1. **Адрес, в который резолвится имя, не проверяется.** `mars.nasa.gov` из списка разрешений, но если его DNS (или DNS любого источника) вернёт `127.0.0.1`, `10.x`, `192.168.65.254` (хост Docker Desktop), `100.64.x` (tailnet) или `169.254.169.254` (метаданные облака), `scheduler` сходит во внутреннюю сеть: к БД, к production Mars API на `host.docker.internal:8000`, к соседним сервисам ноутбука. Это SSRF только методом GET и с разбором ответа как JSON/картинки, но рядом стоит чужой production — проверка дешевле, чем разбор последствий.
2. **`httpx` по умолчанию читает окружение** (`trust_env=True`): `HTTP(S)_PROXY`, `ALL_PROXY`, `NO_PROXY`, `SSL_CERT_FILE`, `.netrc`. Случайная переменная прокси в контейнере уводит все запросы источников через чужой узел.
3. **Сжатый ответ.** `httpx` по умолчанию просит `gzip, deflate` и распаковывает ответ по `Content-Encoding`. Предел размера (`DEFAULT_MAX_BYTES`, `MAX_RESPONSE_BYTES`, `PREVIEW_MAX_BYTES`) считается по распакованным блокам, но один сжатый блок раскрывается в память целиком — до ~65 МБ на блок (ревью этапа 4).

Ограничения: обычные тесты не ходят в сеть и мокают источники `respx` (`CLAUDE.md`, «Правила тестов»); `respx` 0.23 подменяет `httpcore.ConnectionPool.handle_request` (проверено в контейнере 2026-12-11), т. е. всё, что ниже пула соединений, в `respx`-тестах не выполняется. Версии: `httpx` 0.28.1, `httpcore` 1.0.9; `httpx.HTTPTransport` не принимает `network_backend`, `httpcore.ConnectionPool` — принимает. `MARS_API_BASE_URL` сейчас публичный (`https://solindex.net`, `.env.example`), но `ARCHITECTURE.md` §9 разрешает внутренний адрес на демо (`http://host.docker.internal:8000`).

## Варианты

| Вариант | Что делает | Плюсы | Минусы |
|---|---|---|---|
| А. Проверка до запроса | `socket.getaddrinfo(host)` в `_check_url`/перед запросом; любой непубличный адрес → отказ; затем обычный запрос | Просто, рядом с текущей проверкой хоста | **TOCTOU / DNS rebinding:** `httpx` резолвит имя ещё раз при соединении, второй ответ DNS может быть другим (TTL 0). Двойной DNS-запрос. В `respx`-тестах резолв реальный → тестам нужна сеть или мок резолвера везде |
| Б. Проверка на уровне соединения (рекомендуется) | Свой `httpcore` network backend: резолвит имя один раз, проверяет **все** адреса, соединяется по IP из этого же ответа; TLS (SNI и проверка сертификата) — по имени хоста, как раньше | Нет окна между проверкой и соединением; покрывает каждый шаг редиректа и любой будущий клиент, собранный той же фабрикой; `respx`-тесты не меняются (мок выше уровня соединения); проверку тестируют отдельно, без сети, подменой резолвера | Опора на приватный атрибут `HTTPTransport._pool` (у `httpx` нет публичного параметра) → верхняя граница версии `httpx` и тест-страж; ~60 строк кода |
| В. Только список разрешений по источнику | Доверять env и `MARS_IMAGE_HOSTS`, ничего не резолвить | Ноль кода | Не закрывает пункт 1: имя из списка может резолвиться во внутренний адрес |
| Г. Сетевая изоляция | Egress-правила или прокси-allowlist для `scheduler` | Защищает и от ошибок кода | Нужен демо-хост и devops (этап 7, Р3); прокси противоречит пункту 2; не тестируется в `tests/` |

Для базового адреса из env отдельно: (а) проверять как все; (б) не проверять (доверенная конфигурация); (в) проверять по умолчанию и явно разрешать внутренний адрес флагом окружения.

Для сжатия: (а) только `Accept-Encoding: identity`; (б) `identity` + отказ от ответа с `Content-Encoding`, отличным от `identity`, до чтения тела; (в) читать `iter_raw()` и распаковывать самим с пределом.

## Решение

1. **Одна фабрика клиентов источников** — `apps/core/outbound.py::make_source_http_client(*, headers, timeout, public_only=True) -> httpx.Client`. Её используют `BaseSourceClient`, `MarsApiClient` и `ImageDownloader`; собственных `httpx.Client(...)` в `apps/*/sources/` больше нет. Клиент: `trust_env=False`, `follow_redirects=False`, заголовок `Accept-Encoding: identity` (поверх переданных `headers`), транспорт `PublicOnlyTransport` при `public_only=True`, иначе `httpx.HTTPTransport(trust_env=False)`.
2. **Вариант Б.** `PublicOnlyNetworkBackend(httpcore.SyncBackend)` переопределяет `connect_tcp(host, port, …)`: адреса имени — функцией `resolve_host(host, port) -> list[str]` (обёртка над `socket.getaddrinfo`, атрибут модуля — точка подмены в тестах); если **хоть один** адрес непубличный — `BlockedAddressError` (без соединения); иначе соединение с адресами по порядку через `SyncBackend.connect_tcp(ip, …)`. Ошибка DNS — `httpcore.ConnectError` (обычная сетевая ошибка, с повторами по правилам клиента). `PublicOnlyTransport(httpx.HTTPTransport)` после `super().__init__(trust_env=False)` подменяет `self._pool` на `httpcore.ConnectionPool(ssl_context=httpx.create_ssl_context(trust_env=False), network_backend=PublicOnlyNetworkBackend())`. TLS не меняется: `httpcore` передаёт в `start_tls` `server_hostname` из URL запроса, не IP.
3. **Публичный адрес** — `is_public_address(ip: str) -> bool`: `ipaddress.ip_address(ip)`; IPv4-mapped IPv6 (`::ffff:a.b.c.d`) проверяется как IPv4; публичный, если `is_global` и не `is_multicast`. Не IP-строка → `False`. Тем самым отсекаются loopback, RFC 1918, CGNAT/tailnet `100.64.0.0/10`, link-local и метаданные `169.254.169.254`, `0.0.0.0`, `::`, ULA `fc00::/7`, документационные и зарезервированные сети, multicast.
4. **Кому разрешён внутренний адрес** — вариант (в): только Mars API и только флагом `MARS_API_ALLOW_PRIVATE_ADDRESS` (bool из env, по умолчанию `false`). 7Timer, Open-Meteo и хосты картинок — всегда только публичные, флага нет. Флаг не действует на `ImageDownloader`.
5. **Сжатие** — вариант (б): `Accept-Encoding: identity`; ответ с заголовком `Content-Encoding`, значение которого после `strip().lower()` не пусто и не `identity`, отклоняется до чтения тела как ошибка формата источника (без повтора). Условие: до слияния `data-engineer` подтверждает одним запросом на источник, что 7Timer, Open-Meteo, Mars API и `mars.nasa.gov` отвечают без `Content-Encoding` на `identity`; если кто-то сжимает всё равно — для него вариант (в) отдельной задачей, отказ не включается.
6. Ошибки наружу — классы источника, как сейчас: `BaseSourceClient` → `SourceRequestError(reason="blocked_address")`, `MarsApiClient` → `MarsApiRequestError(code="blocked_address")`, `ImageDownloader` → `MarsImageError`; без повторов; `SourceStatus` записывает отказ, кэш не стирается (`ARCHITECTURE.md` §6).

### Уточнения по итогам ревью этапа 9 (2026-12-12)

7. **Сжатый ответ при любом статусе.** Проверка `Content-Encoding` выполняется до разбора статуса: сжатый ответ отклоняется как ошибка формата источника без повтора **при любом статусе**, в том числе сжатый `500`/`503`, который без сжатия ушёл бы в повтор. Осознанно: тело не распаковывается ни при каком статусе, а источник, сжимающий вопреки `identity`, нарушает условие пункта 5 — это видно в `SourceStatus`, а повторы его не исправят.
8. **IPv6 с вложенным IPv4.** Адрес, внутри которого лежит IPv4, проверяется по этому IPv4 (`is_public_address` от вложенного адреса): IPv4-mapped `::ffff:0:0/96` (пункт 3), NAT64 well-known `64:ff9b::/96`, IPv4-compatible `::/96` (устаревшие), SIIT `::ffff:0:0:0/96` и 6to4 `2002::/16` (IPv4 — биты 16–48). Всегда непубличные, без разбора вложенного адреса: локальный NAT64 `64:ff9b:1::/48` (RFC 8215), Teredo `2001::/32`, site-local `fec0::/10` (устаревшие, но `ipaddress` может счесть часть их глобальными). Так `64:ff9b::7f00:1` или `2002:7f00:1::` не обходят запрет `127.0.0.1`. Тесты — unit по таблице адресов, без сети.

## Последствия

- `+` Внутренняя сеть `scheduler` недостижима через имена источников, включая редиректы картинок и DNS rebinding; прокси и CA из окружения не действуют; распаковочная бомба не доходит до памяти.
- `+` Существующие `respx`-тесты не меняются (кроме новых проверок заголовка); проверка адресов тестируется без сети подменой `resolve_host` и `httpcore.SyncBackend.connect_tcp`.
- `−` Опора на приватный `httpx.HTTPTransport._pool`: в `pyproject.toml` — `httpx>=0.28,<0.29`; integration-тест, проходящий через фабрику до `connect_tcp`, падает, если подмена перестанет работать. При обновлении `httpx` — пересмотреть.
- `−` `trust_env=False` выключает и `SSL_CERT_FILE`/`SSL_CERT_DIR`: корневые сертификаты — только `certifi` из образа. Корпоративный TLS-прокси в будущем потребует явной настройки.
- `−` Новая переменная окружения `MARS_API_ALLOW_PRIVATE_ADDRESS` — в `.env.example` (закомментирована), `config/settings/test.py` (явно `False`), `ARCHITECTURE.md` §9 и чек-лист `/release`: на демо с внутренним `MARS_API_BASE_URL` без неё `refresh_mars` честно падает с `blocked_address`.
- `−` Отказ от сжатых ответов: источник, начавший сжимать вопреки `identity`, перестанет обновляться (видно в `SourceStatus` и мониторинге этапа 9), кэш остаётся.
- Не закрывает: egress-изоляцию демо (этап 7, Р3) — это другой уровень защиты, не замена.
- `MARS-API.md` §«Заголовки запроса» получает `Accept-Encoding: identity` и правило про `Content-Encoding` — только с подтверждения владельца (спецификация, §4).
