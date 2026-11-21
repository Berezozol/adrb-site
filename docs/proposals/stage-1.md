# Этап 1. Mars API для сайта — спецификация

Статус: одобрено владельцем 2026-11-21 (все рекомендации, включая список внешних запросов раздела 9)
Автор: architect. База: `012f79a`. Issue: #2.

## 0. Цель и границы
- **Цель:** владелец получает подтверждённый контракт сайта с Mars API и рабочий клиент, который проверяется тестами: на записанных ответах — в CI, на живом сервисе — по команде.
- **Входит:**
  - новый текст `docs/MARS-API.md` (раздел 4): ручка, поля, поведение при ошибках и `429`, бюджет запросов;
  - сверка с живым Mars API: записанные фикстуры отвечают на вопрос из плана, хватает ли `photos/latest` (решение 1);
  - минимальный клиент `apps/mars/sources/mars_api.py`: HTTP-запрос, разбор в типизированные объекты, ошибки, повторы (решение 5, вариант А);
  - фикстуры `tests/fixtures/upstream/mars_api/` и скрипт записи;
  - контрактные тесты `tests/contract/` (маркер `contract`) и живые (маркер `contract_live`, только по явному включению);
  - прогон `/mars-contract` на живом сервисе.
- **Не входит:** модель `MarsPhoto`, команда `refresh_mars`, расписание, `SourceStatus`, правило отбора снимков для показа, страницы и блок «Марс сегодня» — всё это этап 5. Новая ручка в Mars API не нужна (решение 1). ETag/`304` не используются.
- **Готово, когда:** контракт описан и подтверждён владельцем; контрактные тесты зелёные на фикстурах и на живом Mars API (из `docs/PLAN.md`, без изменений). Уточнение: «живой Mars API» — сервис по `MARS_API_LIVE_BASE_URL` (решение 7).

## 1. Факты
Контракт Mars API — `C:\Users\alexa\mars-rover-api\docs\API.md` и `docs/openapi.json`, локальный клон на коммите `abf1b3a` (2026-11-20). **Какая версия выложена на сервере — не проверено** (последняя известная выкладка — после `6e77519`, 2026-11-19, по копии `backup.ps1.bak-6e77519` в `mars-server`).

| # | Факт | Источник |
|---|---|---|
| F1 | `GET /api/v2/rovers/{rover}/photos/latest` — снимки за `max_sol` по всем типам; `sol` в ответе — всегда `max_sol`, даже если с фильтром снимков нет (`total: 0`). Без данных — `sol: null`, пустой список. | API.md, «`/photos/latest`» |
| F2 | `GET /api/v2/rovers/{rover}/photos`: фильтр `sample_type` (`full`, `subframe`, `downsampled`), `per_page` 1–100; сортировка всегда `sol DESC, taken_at DESC, id DESC`; ответ `{"items","page","per_page","total","nearest_sols"}`, `nearest_sols` не `null` только при заданных `sol`/`earth_date` и `total = 0`. | API.md, «`/photos`» |
| F3 | У Curiosity в соле много подкадров: сол 20 — 6 `full` и 518 `subframe`; среди типов источника — `subframe`, `full`, `downsampled`, `chemcam prc`, `mixed`. У Perseverance в 80 полученных снимках — только `Full`. | mars-rover-api `docs/reports/stage7-report.md`, `docs/DATA-SOURCES.md` стр. 30, 80 |
| F4 | У последних солов снимки ещё доходят («`in_sol` может отставать»); JPL публикует снимки Perseverance с задержкой больше 10 дней. | API.md, PhotoDetail и `/health/sync` |
| F5 | Photo v2 (OpenAPI `PhotoOut`): все 14 ключей обязательны; `null` допускают только `title`, `credit`, `source.link`, `width`, `height`, `images.small/medium/large`. `taken_at` — строка, не `null`. `width`/`height` — либо оба `null`, либо оба заданы; у Curiosity всегда `null`. `img_src` всегда равен `images.full`; у Curiosity `small/medium/large` — `null`. | openapi.json; API.md, «Photo» |
| F6 | **Противоречие внутри Mars API:** API.md — «в каждом фото есть `credit`», OpenAPI — `credit: string \| null`, лента RSS — «если источник его не дал — `NASA/JPL-Caltech`». | API.md, openapi.json |
| F7 | Ошибки v2 — `{"error":{"code","message","details"}}`; коды `404`, `422`, `429 rate_limited` (`Retry-After`, целые секунды ≥ 1, `no-store`), `502`, `503` (`db_unavailable`, `converter_busy`), `504`. | API.md, «Общие правила v2», «Ограничение частоты» |
| F8 | Лимит: 60/мин и 2000/ч на IP, на все `/api/v2/*`; не действует на `/health`, `/health/sync` и пути веб-интерфейса. Заголовки `X-RateLimit-*` — с этапа 18D (`abf1b3a`). | API.md, «Ограничение частоты» |
| F9 | Веб-интерфейс Sol Index: `GET /photos/{id}` → `200 text/html` (маршрутизацию и «не найдено» делает сам интерфейс — `200` и для несуществующего `id`); без лимита частоты. Если сборки интерфейса нет — эти пути не обслуживаются. Есть ли сборка на сервере — не проверено. | API.md, «Веб-интерфейс Sol Index» |
| F10 | `width`/`height` добавлены 2026-11-20 (`5b0e200`), после последней известной выкладки. Если сервер старше — ключей нет, живой тест упадёт на обязательных ключах. Не проверено. | git log mars-rover-api |
| F11 | Сайт: `MARS_API_BASE_URL = env(..., default="")` в `config/settings/base.py`; в `config/settings/test.py` жёстко `"https://mars-api.test"`; в `.env.example` — `https://mars-api.sungrazing-menkent.ts.net`. | код `012f79a` |
| F12 | `tenacity` заявлен в стеке (`CLAUDE.md`, `ARCHITECTURE.md` §2, ADR 0002), но в `pyproject.toml` его нет. `httpx`, `respx`, `time-machine` есть. Маркеры `contract`, `contract_live` объявлены; CI запускает `-m "not contract_live"`. | `pyproject.toml`, `.github/workflows/ci.yml` |
| F13 | Mars API слушает `127.0.0.1:8000` этой машины и публично `https://mars-api.sungrazing-menkent.ts.net` (Tailscale Funnel). На Windows-хосте `*.ts.net` резолвится в tailnet-IP 100.x. Как резолвится и маршрутизируется изнутри контейнера Docker Desktop — не проверено. | память тимлида о сервере |
| F14 | `v2 photos?sample_type=full` без `sol` — 31–60 мс на сервере Mars API (count через seq scan ~200 мс до индексов этапа 7). Для 2 запросов в 3 часа несущественно. | stage7-report.md |

## 2. Критерии приёмки
Все тесты `contract` — без сети: `respx` с `assert_all_mocked`, база `https://mars-api.test`, повторы без пауз (`backoff_seconds=0`).

| AC | Вход → результат | Кто проверяет | Слой теста |
|---|---|---|---|
| AC-1 | Текст раздела 4 перенесён в `docs/MARS-API.md` → владелец ответил «ок» | тимлид (ручная: решение владельца) | — |
| AC-2 | Фикстура `photos_full_perseverance.json` на `GET /api/v2/rovers/perseverance/photos?sample_type=full&per_page=50` → `recent_full_photos("perseverance")` возвращает `MarsApiPhotoPage`: `len(items)` и `total` равны фикстуре; у первого снимка `id`, `sol`, `earth_date` (`date`), `taken_at` (`datetime` с tz UTC), `camera.code/name`, `img_src`, `images.*`, `credit`, `source_link`, `width`, `height` равны значениям фикстуры | qa-engineer | contract |
| AC-3 | Фикстура `photos_full_curiosity.json` → у всех снимков `images.small/medium/large is None`, `width is None and height is None`, `img_src` непустой | qa-engineer | contract |
| AC-4 | Любой вызов `recent_full_photos` → ровно один запрос: метод `GET`, путь `/api/v2/rovers/<rover>/photos`, query ровно `sample_type=full&per_page=50`, заголовки `User-Agent: adrb-site/<settings.APP_VERSION>` и `Accept: application/json`; `api_key` и `If-None-Match` нет | qa-engineer | contract |
| AC-5 | Каждая реальная фикстура `photos_full_*.json` → свойства контракта: все `sample_type == "full"`; все `rover` равны запрошенному; `(sol, taken_at)` не возрастает (`id` при равных `taken_at` не проверяется: Mars API сортирует по полному времени, а отдаёт его с точностью до секунды — `app/repositories/photos.py`, `app/api/v2/schemas.py`; уточнение тимлида 2026-11-21); `width`/`height` оба `None` или оба `int > 0`; `img_src == images.full`; `credit` — непустая строка; `len(items) ≤ 50` | qa-engineer | contract |
| AC-6 | `synthetic_photos_nulls.json` (`title`, `credit`, `source.link`, `images.small/medium/large`, `width`, `height` = `null`) → разбор без ошибки, соответствующие поля `None` | qa-engineer | contract |
| AC-7 | `synthetic_photos_empty.json` (`items: []`, `total: 0`) → `MarsApiPhotoPage(items=(), total=0, …)`, без исключения | qa-engineer | contract |
| AC-8 | `429` с телом `synthetic_error_429.json` и `Retry-After: 17` → `MarsApiRateLimited`: `status == 429`, `code == "rate_limited"`, `retry_after == 17`; сделан ровно 1 запрос. Без `Retry-After` или с нечисловым → `retry_after is None` | qa-engineer | contract |
| AC-9 | `503` с телом `synthetic_error_503.json` трижды → `MarsApiUnavailable`, `code == "db_unavailable"`, 3 запроса. `503`, затем `200` → страница снимков, 2 запроса. `httpx.ConnectTimeout` / `httpx.ReadTimeout` / `httpx.ConnectError` трижды → `MarsApiUnavailable`, `status is None`, 3 запроса. `502` с HTML-телом трижды → `MarsApiUnavailable`, `code is None`, 3 запроса | qa-engineer | contract |
| AC-10 | Фикстура `error_404_rover_not_found.json` со статусом `404` → `MarsApiRequestError`, `status == 404`, `code == "rover_not_found"`, 1 запрос. `422` `validation_error` → `MarsApiRequestError`, 1 запрос. `301` → `MarsApiRequestError`, 1 запрос, редирект не выполнен | qa-engineer | contract |
| AC-11 | `200`, но нарушение контракта: (а) у снимка нет ключа `credit`; (б) `width` задан, `height` — `null`; (в) `taken_at` не ISO 8601; (г) тело не JSON; (д) нет ключа `items` → `MarsApiContractError`, 1 запрос (без повтора). Лишний неизвестный ключ в снимке или на верхнем уровне → разбор без ошибки | qa-engineer | contract |
| AC-12 | `recent_full_photos("spirit")` или `per_page=0` / `per_page=101` → `ValueError`, 0 запросов | qa-engineer | contract |
| AC-13 | `MarsApiClient("https://mars-api.test").photo_page_url(81234)` и то же с базой `"https://mars-api.test/"` → `"https://mars-api.test/photos/81234"` | qa-engineer | unit |
| AC-14 | `MarsApiClient.from_settings()` при `MARS_API_BASE_URL=""` → `django.core.exceptions.ImproperlyConfigured`, 0 запросов; при `"https://mars-api.test"` → клиент с этой базой и `User-Agent` `adrb-site/<APP_VERSION>`; `settings.APP_VERSION` равен `[project].version` из `pyproject.toml` | qa-engineer | unit |
| AC-15 | `-m contract_live` при заданном `MARS_API_LIVE_BASE_URL` → для `perseverance` и `curiosity` `recent_full_photos` возвращает ≥ 1 снимок и выполняются все свойства AC-5; `recent_full_photos("notarover")` невозможен (AC-12), поэтому ошибка проверяется прямым `GET /api/v2/rovers/notarover/photos?sample_type=full&per_page=1` через внутренний метод клиента → `MarsApiRequestError`, `code == "rover_not_found"`; `GET {base}/photos/{id первого снимка Perseverance}` → `200`, `Content-Type` начинается с `text/html` | тимлид через `/mars-contract` | contract_live |
| AC-16 | `python -m pytest -q tests` без `MARS_API_LIVE_BASE_URL` → живые тесты помечены SKIPPED с причиной `MARS_API_LIVE_BASE_URL not set`, ни одного сетевого запроса; CI (`-m "not contract_live"`) зелёный | qa-engineer, тимлид (`/check`) | contract_live (пропуск) |
| AC-17 | `/check` → ruff, `ruff format --check`, mypy strict, `makemigrations --check` (новых миграций нет), pytest — зелёные | тимлид | все |

Замечание к AC-15: для проверки формата ошибки на живом сервисе клиенту нужен внутренний метод `_get_json(path: str, params: dict[str, str | int]) -> object` (тот же, через который ходит `recent_full_photos`, с теми же ошибками и повторами). Имя фиксировано как точка стыка.

## 3. Решения
| Вопрос | Варианты | Рекомендация | Почему |
|---|---|---|---|
| 1. Ручка для «Марс сегодня» | А) `photos/latest?sample_type=full&per_page=N`; Б) `photos?sample_type=full&per_page=50` + отбор на сайте; В) новая ручка «лучшие снимки сола» в Mars API | **Б** | А: `latest` берёт только `max_sol` (F1); если в нём нет полных кадров (Curiosity — подкадры, F3) или они ещё не дошли (F4), ответ `total: 0` и блок замирает; кроме того, N кадров одного сола часто — одна камера подряд. Б: один запрос даёт самые свежие полные кадры через несколько солов (F2), отбор «одна камера — один кадр» делает сайт (этап 5). В: не нужна, пока Б справляется; вернуться к ней, если сверка (фикстуры, живой прогон) покажет, что 50 свежих полных кадров стабильно дают меньше камер, чем нужно блоку — тогда отдельная спецификация и задача в `mars-rover-api` через его `/contract-change`. Сверка «хватает ли `latest`» из плана закрывается фикстурами `latest_full_*.json` как доказательством. |
| 2. Нужен ли `GET /api/v2/rovers/{rover}` | да (сол, дата, статус, `last_synced_at` в подписи) / нет | **Нет** | Сол и земная дата есть у каждого снимка; `max_sol` — последний сол со снимками, а не «сегодня» миссии; свежесть для посетителя — время нашего обновления из `SourceStatus`. Минус один запрос на марсоход и меньше контракта. Понадобится — правка `MARS-API.md` на этапе 5. |
| 3. Поля Photo в контракте | весь `PhotoOut` / только используемые | **Только используемые** (таблица в разделе 4): обязательные ключи — все из таблицы; `null` — только там, где допускает OpenAPI; неизвестные ключи игнорируются | Узкий контракт ломается только от того, что сайт правда использует. `width`/`height` — для `aspect-ratio` без сдвига вёрстки; `taken_at` — для порядка и показа; `source.link` — ссылка на NASA, если есть. |
| 4. `credit = null` | пропустить снимок / подставить `NASA/JPL-Caltech` (как лента Mars API) | **Пропустить** (этап 5, отбор) | Правило владельца — авторство видно всегда; выдуманная подпись хуже отсутствующего снимка. В реальных фикстурах `credit` проверяется на непустоту (AC-5) — если пропусков много, вопрос вернётся. Вопрос владельцу 3. |
| 5. Объём кода этапа 1 | А) минимальный клиент `apps/mars/sources/` + контрактные тесты против него; Б) только тесты схемы в `tests/contract/`, клиент — на этапе 5 | **А** | Маркер `contract` в `pyproject.toml` — «source-client tests against recorded fixtures»; при Б тесты схемы и разбор в клиенте этапа 5 — два источника правды, и «зелёный контракт» не доказывает, что клиент сайта читает ответ. Клиент мал (один модуль без моделей и миграций). Переносит пункт «Клиент Mars API» из этапа 5 в этап 1 — вопрос владельцу 4, правка `PLAN.md` ниже. |
| 6. Повторы и ошибки | вслепую повторять всё / по классам | **По классам** (таблица в разделе 4): `500`, `502`, `503`, `504`, таймаут, обрыв — до 3 попыток всего, паузы 2 с и 4 с; прочие `5xx` — недоступность без повтора (уточнение по ревью); `429` — без повтора, `refresh_mars` прекращает запросы до следующего запуска; прочие `4xx`/`3xx` и нарушение контракта — без повтора | `429` при 2 запросах за запуск значит, что IP делит лимит с кем-то ещё — ждать внутри запуска бессмысленно, следующий через 3 ч. Бюджет запуска — 2 запроса, худший случай 6. |
| 7. ETag / `304` | использовать / нет | **Нет** | 2 запроса раз в 3 часа по ~30–60 КБ; страница всё равно читает БД. Лишняя логика и лишняя ветка контракта. |
| 8. `User-Agent` | константа в клиенте / настройка из `pyproject.toml` | **`settings.APP_VERSION`** читается из `[project].version` в `pyproject.toml` (`tomllib`) в `config/settings/base.py`; заголовок `adrb-site/0.1.0` | Версия в одном месте; `pyproject.toml` есть в обоих образах (`Dockerfile`). Фикстуры пишутся с `adrb-site/fixtures` (скилл `/record-fixtures`). |
| 9. Как `contract_live` и запись фикстур достают до Mars API из контейнера | а) публичный `https://mars-api.sungrazing-menkent.ts.net`; б) `http://host.docker.internal:8000`; в) подключить контейнер к сети compose `mars` | **а по умолчанию, б — запасной**; адрес — переменная `MARS_API_LIVE_BASE_URL`, без неё живые тесты пропускаются | а проверяет ту же цепочку, что увидит демо (TLS, Funnel). Не проверено: резолвится ли `*.ts.net` в контейнере (Docker Desktop может не применять NRPT хоста) и маршрутизируется ли 100.x. б — прямой путь к `127.0.0.1:8000` хоста через Docker Desktop; не проверено. в связывает два проекта compose — отклонено. Первый шаг живой работы — по одному `GET /health` на а, при неудаче на б (не в лимите). Выбор адреса для `refresh_mars` демо — этап 7 (`devops`). |
| 10. Как живые тесты включаются | маркер в `addopts` / переменная окружения | **Переменная `MARS_API_LIVE_BASE_URL`** (иначе `skip`) | `pytest -q tests` из `CLAUDE.md` не должен ходить в сеть. `-e MARS_API_BASE_URL` из скилла `/mars-contract` не работает: `config/settings/test.py` жёстко задаёт `https://mars-api.test` (F11). Нужна правка скилла (тимлид). |
| 11. `MARS_API_BASE_URL` по умолчанию | URL в коде / только окружение | **Только окружение** (как в коде сейчас), пустое → `ImproperlyConfigured` | Настройки — через окружение (`CLAUDE.md`); `.env.example` уже содержит адрес. Правится текст `MARS-API.md`, не код. |
| 12. `tenacity` | `tenacity` / свой цикл повторов | **`tenacity`** — добавить в `pyproject.toml` | Уже заявлен в стеке и ADR 0002; новой зависимости в смысле решения нет, ADR не нужен. |

**Правка `docs/PLAN.md` при варианте 5А (делает тимлид):**
- В этап 1 после пункта про `docs/MARS-API.md` добавить: `- [ ] Минимальный клиент Mars API apps/mars/sources/mars_api.py: запрос, разбор в типизированные объекты, ошибки и повторы — без моделей, команды и страниц (перенесено из этапа 5)`.
- Пункт «Если нужна новая ручка — …» оставить с отметкой по итогу (по решению 1 — не нужна).
- Этап 5, первый пункт: заменить `Клиент Mars API по docs/MARS-API.md, MarsPhoto, команда refresh_mars в scheduler` на `MarsPhoto, команда refresh_mars в scheduler на клиенте этапа 1; отбор снимков для показа (не больше одного кадра на камеру, без снимков без credit)`.

## 4. Изменения контрактов
Предлагаемый полный новый текст `docs/MARS-API.md` (переносит тимлид после «ок» владельца):

````markdown
# Mars API: что использует сайт

Mars API — отдельный сервис автора (`Berezozol/mars-rover-api`, FastAPI). Его полный контракт — `docs/API.md` в том репозитории (сверено с коммитом `abf1b3a`). Здесь — только то, на что опирается сайт АДРБ. Контрактные тесты (`tests/contract/`) проверяют ровно этот документ: на записанных фикстурах — всегда, на живом сервисе — маркер `contract_live` при заданном `MARS_API_LIVE_BASE_URL` (скилл `/mars-contract`).

Менять документ — только с подтверждения владельца. Если сайту нужно больше, чем здесь описано, — сначала ручка в Mars API (там `/contract-change`), потом правка этого файла.

## Подключение
- Базовый URL — переменная окружения `MARS_API_BASE_URL` (в `.env.example` — `https://mars-api.sungrazing-menkent.ts.net`). Значения по умолчанию в коде нет: пустое значение — ошибка конфигурации, запросов нет.
- Ключ не нужен, `api_key` не передаём. Лимит Mars API — 60 запросов в минуту и 2000 в час с одного IP; сверх лимита — `429 rate_limited`.
- В Mars API ходят только: команда `refresh_mars` (раз в 3 часа), запись фикстур (`/record-fixtures mars-api`) и живые контрактные тесты (`/mars-contract`). Страницы в Mars API не ходят.
- Заголовки запроса: `User-Agent: adrb-site/<версия из pyproject.toml>`, `Accept: application/json`. Таймаут — 5 с на соединение, 10 с на запрос. Редиректы не выполняем.
- Не используем: `ETag`/`If-None-Match`/`304`, `Cache-Control`, `X-RateLimit-*`.

## Используемые ручки

### `GET /api/v2/rovers/{rover}/photos?sample_type=full&per_page=50`
`{rover}` — `perseverance`, `curiosity`. Один запрос на марсоход за запуск, только первая страница.

Mars API отдаёт полнокадровые снимки в порядке `sol DESC, taken_at DESC, id DESC` — самые свежие полные кадры, даже если в последнем соле их нет или они ещё не дошли. Что из них показать, решает сайт (этап 5).

Почему не `photos/latest`: она отдаёт снимки только за `max_sol` по всем типам; с `sample_type=full` при последнем соле без полных кадров ответ — `total: 0`, и блок перестаёт обновляться.

Ответ `200`:
```json
{"items": [Photo, ...], "page": 1, "per_page": 50, "total": 15230, "nearest_sols": null}
```
Сайт опирается на `items`, `page`, `per_page`, `total`; остальные ключи верхнего уровня игнорирует.

Поля `Photo`. Все ключи из таблицы обязательны: отсутствие ключа — нарушение контракта. `null` допустим только там, где отмечено. Ключи, которых нет в таблице, сайт игнорирует (Mars API может добавлять поля).

| Поле | Тип | `null` | Как используем |
|---|---|---|---|
| `id` | int > 0 | нет | ключ кэша, ссылка на страницу снимка |
| `rover` | str | нет | равен запрошенному `{rover}` |
| `sol` | int ≥ 0 | нет | подпись «сол N» |
| `earth_date` | `YYYY-MM-DD` | нет | подпись с земной датой |
| `taken_at` | ISO 8601, UTC, `Z` | нет | время съёмки (показ — Europe/Belgrade) |
| `camera.code`, `camera.name` | str | нет | отбор «камера — один кадр», подпись камеры |
| `sample_type` | str | нет | всегда `full` (фильтр запроса) |
| `title` | str | да | запасной `alt` |
| `img_src` | str | нет | полный кадр; равен `images.full` |
| `images.small`, `images.medium`, `images.large` | str | да | превью; у Curiosity все `null` → берём `img_src` |
| `images.full` | str | нет | = `img_src` |
| `credit` | str | да | **показываем всегда**; снимок с `null` или пустым `credit` на сайт не попадает |
| `source.link` | str | да | ссылка на страницу снимка у NASA, если есть |
| `width`, `height` | int > 0 | да, только оба вместе | пропорции кадра заранее, без сдвига вёрстки; у Curiosity всегда `null` |

Пустой `items` (`total: 0`) — не ошибка: у марсохода нет полных кадров.

### Страница снимка в Mars API
Ссылка «снимок в Mars API» — `{MARS_API_BASE_URL}/photos/{id}`: страница веб-интерфейса Mars API, `200 text/html`, вне лимита частоты. Сайт строит ссылку сам и в неё не ходит; живой контрактный тест проверяет один такой адрес.

## Ошибки и поведение сайта
Формат ошибки: `{"error": {"code": "...", "message": "...", "details": ...}}`. Тело может быть и не JSON (прокси, Funnel) — тогда код ошибки неизвестен.

| Ответ | Клиент | `refresh_mars` (этап 5) |
|---|---|---|
| `200` по контракту | отдаёт снимки | обновляет кэш марсохода; успех в `SourceStatus` |
| `200`, `items: []` | отдаёт пустой список | кэш не трогает; успех в `SourceStatus` |
| `200`, нарушение контракта (нет ключа, неверный тип, не JSON, `width` без `height`) | ошибка контракта, без повтора | кэш не трогает; ошибка в `SourceStatus`; следующий марсоход |
| `429 rate_limited` | ошибка лимита с `Retry-After` (секунды), без повтора | прекращает все запросы до следующего запуска; ошибка в `SourceStatus` |
| `500`, `502`, `503`, `504`, таймаут, обрыв | до 3 попыток всего, паузы 2 с и 4 с | после 3 неудач — ошибка в `SourceStatus`, кэш не трогает; следующий марсоход |
| прочие `4xx` (`404`, `422`), `3xx` | ошибка запроса, без повтора | ошибка в `SourceStatus`, кэш не трогает; следующий марсоход |

Бюджет одного запуска `refresh_mars`: 2 запроса, не больше 6 с повторами. Ошибка Mars API никогда не стирает кэш.

## Что сайт не использует
`photos/latest`, `/rovers/{rover}`, `/manifest`, `/api/v2/photos/{id}`, `ETag`/`304`, `X-RateLimit-*`. Понадобится — сначала правка этого документа.
````

## 5. ADR
Нет. `tenacity` уже в стеке (ADR 0002); выбор ручки и правила ошибок — содержание контракта `docs/MARS-API.md`, откатываются его правкой.

## 6. Модель данных и поток
Моделей, миграций, URL, шаблонов и команд на этапе 1 нет. Создаётся пакет `apps/mars/` (приложение `apps.mars` в `INSTALLED_APPS`, без моделей) и модуль клиента.

**Интерфейс клиента** (`apps/mars/sources/mars_api.py`, синхронный `httpx.Client`):

```python
ROVERS: tuple[str, ...] = ("perseverance", "curiosity")
DEFAULT_PER_PAGE = 50

@dataclass(frozen=True, slots=True)
class MarsApiCamera: code: str; name: str
@dataclass(frozen=True, slots=True)
class MarsApiImages: small: str | None; medium: str | None; large: str | None; full: str
@dataclass(frozen=True, slots=True)
class MarsApiPhoto:
    id: int; rover: str; sol: int; earth_date: date; taken_at: datetime  # aware, UTC
    camera: MarsApiCamera; sample_type: str; title: str | None
    img_src: str; images: MarsApiImages; credit: str | None
    source_link: str | None; width: int | None; height: int | None
@dataclass(frozen=True, slots=True)
class MarsApiPhotoPage: items: tuple[MarsApiPhoto, ...]; page: int; per_page: int; total: int

class MarsApiError(Exception): status: int | None; code: str | None; message: str
class MarsApiUnavailable(MarsApiError)     # 500/502/503/504, timeout, connection error — after retries; other 5xx — at once
class MarsApiRateLimited(MarsApiError):    # 429; retry_after: int | None
class MarsApiRequestError(MarsApiError)    # other 4xx, 3xx
class MarsApiContractError(MarsApiError)   # 200 that does not match docs/MARS-API.md

class MarsApiClient:
    def __init__(self, base_url: str, *, user_agent: str = "adrb-site",
                 timeout: float = 10.0, connect_timeout: float = 5.0,
                 max_attempts: int = 3, backoff_seconds: float = 2.0) -> None
    @classmethod
    def from_settings(cls) -> "MarsApiClient"   # settings.MARS_API_BASE_URL, adrb-site/<APP_VERSION>
    def recent_full_photos(self, rover: str, *, per_page: int = DEFAULT_PER_PAGE) -> MarsApiPhotoPage
    def photo_page_url(self, photo_id: int) -> str   # f"{base}/photos/{id}", base without trailing "/"
    def _get_json(self, path: str, params: dict[str, str | int]) -> object
    def close(self) -> None; __enter__ / __exit__
```
Паузы повторов: перед попыткой k (k = 2, 3) — `backoff_seconds * 2 ** (k - 2)` (2 с, 4 с; в тестах `backoff_seconds=0`). Клиент не проверяет порядок, `sample_type` и совпадение `rover` — это свойства контракта, их проверяют тесты (AC-5); клиент проверяет наличие ключей, типы, ISO-даты и пару `width`/`height`.

**Поток (этап 5, для ориентира):** `scheduler` → `refresh_mars` → `MarsApiClient.from_settings()` → `recent_full_photos(rover)` для каждого из `ROVERS` → отбор → `MarsPhoto` → `SourceStatus`. Предложение к модели `MarsPhoto` этапа 5 (не входит в этап 1): к полям из `ARCHITECTURE.md` §4 добавить `taken_at`, `width`, `height`, `source_link`; превью — `images.medium` → `images.small` → `img_src`.

## 7. Задания ролям и общие имена
Порядок: «ок» владельца на спецификацию и запросы → тимлид проверяет доступность (`GET /health`, раздел 9) → `qa-engineer` записывает фикстуры → параллельно `backend-dev` (клиент) и `qa-engineer` (тесты) → `/check` → `/mars-contract` → `reviewer`.

| Роль | Задача | Файлы |
|---|---|---|
| backend-dev | Пакет `apps/mars` (`MarsConfig`, `name = "apps.mars"`) и `"apps.mars"` в `INSTALLED_APPS`; клиент по разделу 6 и таблице ошибок раздела 4; `APP_VERSION` из `pyproject.toml`; `tenacity` в зависимостях. Без моделей и миграций. mypy strict, ruff. | `apps/mars/__init__.py`, `apps/mars/apps.py`, `apps/mars/sources/__init__.py`, `apps/mars/sources/mars_api.py`, `config/settings/base.py`, `pyproject.toml`, `uv.lock` |
| qa-engineer | (1) `scripts/record_fixtures.py mars-api`: базовый адрес из `MARS_API_LIVE_BASE_URL` (обязателен), `User-Agent: adrb-site/fixtures`, пауза 1 с, запросы раздела 9; README с датой, URL, статусом и заголовками `Content-Type`, `ETag`, `X-RateLimit-*` (есть/нет — доказательство версии сервера); синтетические фикстуры. (2) Тесты AC-2…AC-14, AC-16; живые — AC-15, только маркер `contract_live`, `skip` без `MARS_API_LIVE_BASE_URL`. | `scripts/record_fixtures.py`, `tests/fixtures/upstream/mars_api/*`, `tests/contract/__init__.py`, `tests/contract/conftest.py`, `tests/contract/test_mars_api_client.py`, `tests/contract/test_mars_api_live.py`, `tests/unit/test_mars_api_config.py` |
| architect | После «ок»: `ARCHITECTURE.md` §7 (лимит 60/мин и 2000/ч, ручка `photos?sample_type=full`), §8 (живой слой включается `MARS_API_LIVE_BASE_URL`), §3 (`apps/mars/sources/`) | `docs/ARCHITECTURE.md` |
| тимлид | `docs/MARS-API.md` — текст раздела 4; правка `docs/PLAN.md` (раздел 3); скилл `/mars-contract`: `-e MARS_API_LIVE_BASE_URL=<адрес>` вместо `-e MARS_API_BASE_URL=…`; проверка доступности и прогон `/mars-contract` | `docs/MARS-API.md`, `docs/PLAN.md`, `.claude/skills/mars-contract/SKILL.md` |
| frontend-dev, designer, e2e-qa, data-engineer, content-editor, tech-writer, devops | не участвуют | — |

**Общие имена на стыке:**
- модуль `apps.mars.sources.mars_api`; классы `MarsApiClient`, `MarsApiPhoto`, `MarsApiCamera`, `MarsApiImages`, `MarsApiPhotoPage`; исключения `MarsApiError`, `MarsApiUnavailable`, `MarsApiRateLimited`, `MarsApiRequestError`, `MarsApiContractError`; атрибуты исключений `status`, `code`, `message`, `retry_after`; константы `ROVERS`, `DEFAULT_PER_PAGE`; методы `from_settings`, `recent_full_photos`, `photo_page_url`, `_get_json`, `close`; параметры конструктора `base_url`, `user_agent`, `timeout`, `connect_timeout`, `max_attempts`, `backoff_seconds`.
- настройки `MARS_API_BASE_URL` (есть), `APP_VERSION` (новая); переменная окружения для живых тестов и записи — `MARS_API_LIVE_BASE_URL`.
- фикстуры `tests/fixtures/upstream/mars_api/`: реальные — `photos_full_perseverance.json`, `photos_full_curiosity.json` (не обрезать: нужны для отбора этапа 5), `latest_full_perseverance.json`, `latest_full_curiosity.json` (доказательство решения 1, тестами не используются; обрезать до 5 снимков, `sol` и `total` сохранить), `error_404_rover_not_found.json`; синтетические — `synthetic_photos_empty.json`, `synthetic_photos_nulls.json`, `synthetic_error_429.json` (`rate_limited`), `synthetic_error_503.json` (`db_unavailable`); `README.md`. Статусы и заголовки задаются в тестах.
- маркеры: `contract` — тесты на фикстурах; `contract_live` — только живые (без `contract`); `unit` — AC-13, AC-14.

## 8. Проверка и бюджет
- `/check` (полный; e2e не затронуты, но идут как обычно).
- Фикстуры: `docker compose -f docker-compose.dev.yml exec -T web python -m pytest -q -m "contract and not contract_live" tests/contract`
- Живой: `docker compose -f docker-compose.dev.yml exec -T -e MARS_API_LIVE_BASE_URL=https://mars-api.sungrazing-menkent.ts.net web python -m pytest -q -m contract_live tests/contract` (запасной адрес — `http://host.docker.internal:8000`, решение 9).
- Глазами смотреть нечего: страниц и шаблонов на этапе нет.
- Бюджет: `architect` — этот запуск (спецификация) и короткая правка `ARCHITECTURE.md` после «ок»; `data-engineer` не нужен (сверку делают фикстуры и живые тесты).

## 9. Внешние запросы
Все — к собственному Mars API владельца (не к NASA: списки отдаются из его БД, страница снимка — статика интерфейса). Хост — `mars-api.sungrazing-menkent.ts.net` (HTTPS), запасной — `host.docker.internal:8000` с той же машины. Все запросы — из контейнера `web`.

| # | Метод и путь | Сколько | Зачем | Лимит |
|---|---|---|---|---|
| 1 | `GET /health` (публичный адрес; при неудаче — запасной) | 1–2 | доступен ли Mars API из контейнера (решение 9) | вне лимита |
| 2 | `GET /api/v2/rovers/perseverance/photos?sample_type=full&per_page=50` | 1 | фикстура `photos_full_perseverance.json` | 1 |
| 3 | `GET /api/v2/rovers/curiosity/photos?sample_type=full&per_page=50` | 1 | фикстура `photos_full_curiosity.json` | 1 |
| 4 | `GET /api/v2/rovers/perseverance/photos/latest?sample_type=full&per_page=50` | 1 | доказательство решения 1 | 1 |
| 5 | `GET /api/v2/rovers/curiosity/photos/latest?sample_type=full&per_page=50` | 1 | доказательство решения 1 | 1 |
| 6 | `GET /api/v2/rovers/notarover/photos?sample_type=full&per_page=1` | 1 | фикстура `error_404_rover_not_found.json` | 1 |
| 7 | Живой прогон AC-15: запросы 2, 3, 6 + `GET /photos/{id}` | 4 за прогон, до 3 прогонов | `/mars-contract` | 3 за прогон |

Итого: не больше 19 запросов за этап, из них в лимите Mars API — не больше 14; пиковая частота — 4 запроса за несколько секунд (лимит 60/мин).

## 10. Вопросы владельцу
1. **Ручка:** `photos?sample_type=full&per_page=50` с отбором на сайте вместо `photos/latest`; `/rovers/{rover}` не используем. — Рекомендую да. Если `latest` — блок замирает, когда в последнем соле нет полных кадров (принять как известное ограничение). Если новая ручка — этап 1 ждёт её выкладки в Mars API, задачу готовлю отдельной спецификацией.
2. **Ссылка «снимок в Mars API»** — `{MARS_API_BASE_URL}/photos/{id}` (страница интерфейса Sol Index), плюс `source.link` на NASA, где есть. — Рекомендую да. Если только NASA — ссылка пропадёт у снимков без `source.link`, и демо не показывает Mars API.
3. **`credit = null`** — снимок не показываем. — Рекомендую да. Альтернатива — подписывать `NASA/JPL-Caltech`, как лента Mars API; тогда правка строки `credit` в разделе 4.
4. **Клиент Mars API — в этапе 1** (вариант 5А), правка `docs/PLAN.md` из раздела 3. — Рекомендую да. Если нет (5Б) — этап 1 даёт только тесты схемы в `tests/contract/`, роль `backend-dev` в этапе не участвует, на этапе 5 тесты переписываются под клиент.
5. **Версия Mars API на сервере:** контракт требует ключи `width`/`height` (с `5b0e200`, 2026-11-20); последняя известная выкладка — 2026-11-19. — Рекомендую до живого прогона обновить сервер Mars API до `abf1b3a` (`mars-server\update.ps1` — владелец или сессия Mars API: из сессии АДРБ стек Mars API не трогаем, `CLAUDE.md`). Если не обновлять — живой тест упадёт на `width`/`height`, и это будет расхождение выкладки, не сайта.
6. **Внешние запросы раздела 9** (до 19 к Mars API, публичный адрес; запасной `host.docker.internal:8000`) — одним «ок». Если только публичный адрес и он не доступен из контейнера — живая часть «Готово, когда» откладывается до решения `devops` о сети.
