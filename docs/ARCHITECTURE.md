# Архитектура

Новый сайт Астрономского друштва «Руђер Бошковић» (АДРБ, Белград, с 1934 г.). Пишется как собственный проект и приходит в АДРБ готовым демо: разговор с правлением идёт о работающей вещи, а не об идее. Сайт остаётся в портфолио при любом ответе.

Старый сайт: https://adrb.org/ (WordPress). Аудит — в `docs/CONTENT.md`.

## 1. Принципы

1. **Монолит.** Один Django-проект: страницы, админка, фоновые обновления данных. Никакого отдельного фронтенд-сервиса.
2. **Волонтёры работают без нас.** Новости, события, цены, расписание, телескопы — через Django admin, без программиста.
3. **Ценность сайта — ответ на вопрос «смотрим сегодня в телескоп или нет»**, а не очередная погода. Прогноз для наблюдений, небо над Белградом, Марс сегодня.
4. **Mars API — внешний сервис.** Сайт ходит в него как обычный клиент и становится его первым реальным пользователем. Код Mars API живёт в своём репозитории (`Berezozol/mars-rover-api`).
5. **Тесты как витрина.** E2E на ключевые сценарии и контрактные тесты к Mars API показывают автора как QA, а не только как разработчика.
6. **Внешние данные — только через кэш.** Страница никогда не ждёт чужой API: команды по расписанию кладут данные в БД, страница читает БД. Источник лёг — показываем последнее и время обновления.

## 2. Стек

| Слой | Технология | Зачем |
|---|---|---|
| Язык | Python 3.13, `uv`, `ruff`, `mypy` | Единый инструментарий |
| Фреймворк | **Django 6.1** + PostgreSQL 17 | Монолит: ORM, миграции, формы, i18n, админка |
| Админка | **Django admin** + тема **Unfold 0.110.x** (`django-unfold>=0.110.1,<0.111`, точная версия — в `uv.lock`; обновляется вместе с Django, с повторным инвентарём CSP §9); тема по системе с переключателем Unfold (светлая/тёмная); без своих шаблонов админки; переводимые модели — общий класс `TranslatedModelAdmin` (Unfold + `TabbedTranslationAdmin`), `User`/`Group` — на классах и формах Unfold; название «Администрација АДРБ» (`UNFOLD["SITE_TITLE"]`), свой CSS — через `UNFOLD["STYLES"]` (ADR 0008) | Готовая админка для волонтёров, мобильная вёрстка, тёмная тема |
| Изображения | `ImageField` + Pillow, файлы на томе media, без миниатюр (ADR 0006) | Фото людей и телескопов, обложки событий и записей |
| Переводы контента | `django-modeltranslation` | Поля `title_sr` / `title_en` с вкладками в админке |
| Текст статей | `django-prose-editor` (виджет формы админки, статика из пакета, без CDN) + санитайзер `nh3` (`apps.core.html.sanitize_html`, белый список); HTML в `TextField`, санитизация при сохранении и при выводе (фильтр `rich_text`); без изображений в тексте (ADR 0007) | Волонтёрам не нужен Markdown |
| Шаблоны | Django templates + **HTMX** (подгрузка виджетов). Фильтры списков — обычные ссылки с параметром (`?type=<kind>` у событий), работают без JS; HTMX можно добавить поверх позже без смены URL | Без сборки JS и без Node |
| Стили | Чистый CSS с custom properties, светлая и тёмная тема | Без сборщика; Tailwind — только через ADR |
| Фоновые обновления | management-команды по расписанию в контейнере `scheduler` (supercronic) | Без Celery и Redis |
| HTTP-клиент | `httpx` + `tenacity` | Таймауты, ретраи |
| Астрономия | **Skyfield** (эфемериды DE440s), при необходимости Astropy | Луна, планеты, сумерки над Белградом |
| Календарь | `icalendar`: время в UTC (`…Z`) без `VTIMEZONE`, `METHOD:PUBLISH`, `UID` = `<Event.uid>@adrb.org`; в подписке — `X-WR-TIMEZONE:Europe/Belgrade`. Google Календарь — ссылка `calendar.google.com/calendar/render?action=TEMPLATE` с `dates` в UTC и `ctz=Europe/Belgrade` (`apps/events/calendar.py`) | `.ics` для Apple и Outlook, подписка `/<lang>/dogadjaji.ics` |
| SEO | `django.contrib.sitemaps` (`sitemap.xml` с alternates языков), `robots.txt`, canonical, Open Graph, JSON-LD (`Organization`, `Event`, `NewsArticle`/`BlogPosting`); абсолютные адреса — `apps.core.seo.absolute_url` (`SITE_URL`, раздел 9) | Поиск и превью ссылок |
| Тесты | `pytest`, `pytest-django`, `respx`, **Playwright** (`pytest-playwright`), `axe-core` | Слои — раздел 8 |
| Инфраструктура | Docker Compose: `web` (gunicorn), `scheduler`, `db`, `caddy` | Один хост |

## 3. Структура кода

Всё — в корне репозитория (без `backend/` и `frontend/`; каталоги старого каркаса удаляются на этапе 0).

```
manage.py, pyproject.toml, uv.lock
config/              настройки, urls, wsgi                         → backend-dev
apps/
  core/              SiteSettings, транслитерация, middleware sr-latn,
                     команда load_content, robots.txt (views.py);
                     html.py (sanitize_html, plain_text — ADR 0007),
                     images.py (проверка и очистка фото и обложек —
                     ADR 0006), seo.py (absolute_url, canonical_path,
                     jsonld_payload), dates.py (format_long_date),
                     language.py (content_language, localize_text —
                     sr-latn вне HTML, ADR 0003), slugs.py (slug_base,
                     unique_slug), pagination.py (paginate, 404 на
                     неверной странице), sitemaps.py (SiteUrlSitemap,
                     StaticSitemap), admin_editor.py (виджет редактора
                     rich_text_widget — ADR 0007), admin_base.py
                     (TranslatedModelAdmin — база всех ModelAdmin
                     проекта, ADR 0008), admin_strings.py
                     (UNFOLD_STRINGS — msgid Unfold для перевода
                     в locale/, в рантайме не используется), admin.py
                     (SiteSettings, User/Group на Unfold),
                     templatetags/core_tags.py (фильтр rich_text)     → backend-dev
  society/           история, люди, телескопы, цены, расписание;
                     services.py, templatetags/ (часы и цены)        → backend-dev
  events/            Event; services.py (ближайшие, архив),
                     formatting.py (format_event_when), calendar.py
                     (.ics, ссылка «в Google Календарь»), views.py,
                     urls.py, sitemaps.py,
                     templatetags/events_tags.py (блок на главной)   → backend-dev
  blog/              Post, Tag; services.py (видимые записи), feeds.py (RSS),
                     views.py, urls.py, sitemaps.py,
                     templatetags/blog_tags.py (блок на главной)     → backend-dev
  sky/               прогноз для наблюдений, небо над Белградом      → backend-dev
  mars/              клиент Mars API (sources/mars_api.py, этап 1),
                     модели и кэш снимков (этап 5)                   → backend-dev
templates/           все шаблоны                                     → frontend-dev
static/              CSS, JS (HTMX), иконки; css/admin.css — стили
                     админки поверх Unfold (вкладки modeltranslation,
                     редактор, тёмная тема html.dark, 360 px),
                     подключается UNFOLD["STYLES"]; не в static/admin/  → frontend-dev
locale/              переводы интерфейса (.po)                       → content-editor
content/             начальные данные с adrb.org (fixtures; грузит
                     load_content, только в пустые таблицы)          → content-editor
tests/               unit, integration, views, contract              → qa-engineer
e2e/                 Playwright: сквозные сценарии и доступность     → e2e-qa
design/              HTML-макеты                                     → designer
scripts/             утилиты (record_fixtures.py — qa-engineer)      → data-engineer
infra/, compose, .github/, Dockerfile                                → devops
docs/, CLAUDE.md, .claude/                                           → тимлид
```

Слои кода: view → сервис → модель/клиент. Формат чужих API знает только модуль-клиент источника (`apps/<app>/sources/`).

## 4. Модель данных

**Общество** (`society`). Поля, ограничения, админка и правила — `docs/proposals/stage-2.md` §6. У всех моделей — `order` (порядок вывода).
- `HistorySection` — история общества разделами: заголовок, текст (простой, абзацы), порядок. Правится в админке.
- `Person` — основатели, председники, руководство: имя, роль (`founder`, `president`, `board`; одна роль на запись), `year_from`/`year_to` (у основателя — годы жизни, у председника и управы — мандат), биография, фото.
- `Telescope` — название, тип (`refractor`, `reflector`, `catadioptric`, `other`), апертура и фокус (мм; светосила вычисляется), монтировка, год, где стоит (`observatory`, `portable`), доступен ли на публичных наблюдениях, описание, фото.
- `PriceItem` — тарифы: категория (`observatory`, `planetarium`, `groups`, `membership`), название, цена (целые RSD, 0 — бесплатно), единица («по особи», «група до 30»), примечание, действует с/по (включительно, оба необязательны; показываются только действующие на сегодня).
- `OpeningHours` — часы работы: объект (`observatory`, `planetarium`), дни недели (массив ISO 1–7, `Weekday`), открытие, закрытие (может быть пустым — «од 19:00»), сезон (`all`, `winter`, `summer`; лето — когда в Белграде действует летнее время), примечание.
- `Meeting` — регулярные встречи общества: название, периодичность (свободный переводимый текст), время, место, описание. Даты и `.ics` — не здесь, а у `Event`.

Часы и цены — единый источник: сервис `apps/society/services.py` и inclusion tags выводят одни и те же записи на главной, в подвале и на страницах «Цене», «Распоред», «Контакт».

Фото (`Person`, `Telescope`) — `ImageField`, ADR 0006.

**События и блог** (`events`, `blog`). Поля, ограничения, индексы, админка и правила — `docs/proposals/stage-3.md` §6.
- `events.Event` — название, слаг (латиница, из названия и даты начала: `<slugify_sr(title_sr)>-<ГГГГ-ММ-ДД>`), тип (`course`, `lecture`, `observation`, `weekend`, `assembly`, `other`), статус (`draft`, `published`, `cancelled`; отменённое видно с меткой), начало и конец (`starts_at`, `ends_at` — обязательны, `ends_at > starts_at`; хранятся в UTC, показываются и вводятся в админке по Europe/Belgrade; без «весь день» и повторов), место (пусто — адрес из `SiteSettings`), цена (`price_rsd`: пусто — не указана, 0 — бесплатно) и примечание к ней, ссылка на запись (`http`/`https`), анонс, описание (HTML, ADR 0007), обложка (ADR 0006), `uid` (UUID для `.ics`), `sequence` (растёт при смене времени, места, статуса). Выдаёт `.ics` и ссылку Google Calendar. Порядок — по `starts_at`.
- `blog.Post` — блог и новости: заголовок, слаг, тип (`news`, `blog`), статус (`draft`, `published`), дата публикации `published_at` (будущая — запись не видна до наступления), автор (`author_name`, текст, не учётная запись), анонс, текст (HTML, ADR 0007), обложка (ADR 0006), теги. Порядок — по убыванию `published_at`.
- `blog.Tag` — название, слаг.

Переводимые поля: `Event` — `title`, `location`, `price_note`, `summary`, `description`, `cover_alt`; `Post` — `title`, `author_name`, `excerpt`, `body`, `cover_alt`; `Tag` — `name`. Слаг — один на все языки. Предпросмотра черновиков нет.

Правила вывода (решения тимлида по ходу этапа 3):
- ссылка на запись (`event-registration`) выводится только у опубликованного ближайшего события (`shows_calendar_links`); у отменённого и прошедшего её нет. Адрес берётся из `Event.safe_registration_url` — пусто, если схема не `http`/`https`;
- `meta description` события или записи — `summary_text`/`excerpt_text`, обрезанный до 160 символов; если текста нет — описание страницы списка (событий или блога).

**Настройки** (`core.SiteSettings`, одна запись): название, адрес, телефон, e-mail, реквизиты, соцсети, координаты обсерватории.

**Кэш внешних данных** (пишут только команды по расписанию)
- `sky.ForecastSnapshot` — источник (`7timer`, `open-meteo`), время получения, сырые данные (JSON), нормализованные точки прогноза.
- `sky.SkyTonight` — расчёт на дату: сумерки, Луна (фаза, восход/заход), планеты (видимость, высота, направление).
- `mars.MarsPhoto` — последние снимки Curiosity и Perseverance из Mars API: id, марсоход, сол, дата, камера, превью, ссылка, `credit`. Предложение по полям для этапа 5 — `docs/proposals/stage-1.md` §6.
- `core.SourceStatus` — по каждому источнику: последний успех, последняя ошибка, ожидаемый интервал.

Все переводимые поля — через `modeltranslation` (`_sr`, `_en`).

## 5. Языки

- Три версии: `/sr/` (ћирилица, основная), `/sr-latn/` (latinica), `/en/`.
- Контент хранится на `sr` и `en`. **Латиница не хранится:** для `/sr-latn/` берутся поля `sr`, а middleware `apps.core.middleware.LatinScriptMiddleware` транслитерирует `text/html`-ответ только для путей с префиксом `/sr-latn/` (по пути, не по `Accept-Language`; админка, `/health` и всё вне `i18n_patterns` не трогаются). Транслитерируются: текстовые узлы; атрибуты `title`, `alt`, `aria-label`, `placeholder`; `content` у meta `description`, `og:title`, `og:description`, `og:site_name`; строки внутри `<script type="application/ld+json">` (JSON остаётся валидным). Не трогаются: теги, URL, остальные `script`, `style`/`pre`/`code`/`textarea`. На `/sr-latn/` не должно остаться кириллицы. Для сербского транслитерация однозначна (Вук ↔ Гај). Подробно — ADR 0003 (уточнено 2026-11-21).
- Не-HTML ответы middleware не трогает, поэтому `.ics` (событие и подписка), RSS блога и параметры ссылки «в Google Календарь» (`text`, `details`, `location`) транслитерирует код, который их генерирует: сервис получает язык URL (`sr`, `sr-latn`, `en`), для `sr-latn` читает поля под `override("sr")` и прогоняет итоговые строки через `cyr_to_lat`. Метатеги, которых нет в списке middleware (`og:image:alt`, `article:tag`), не выводятся. ADR 0003, уточнение этапа 3.
- Шаблоны: кнопки — `<button>текст</button>`, не `<input type="submit" value>`; текст `<option>`/`<optgroup>` — содержимым, не `label`; без видимого текста в `hx-confirm`/`hx-prompt` (диалог в разметке).
- Безопасность: `|safe` только для вывода санитайзера и значений, сериализованных бэкендом (`site_jsonld`, `page_jsonld` — через `apps.core.seo.jsonld_payload`); текст статей — только фильтром `rich_text` (ADR 0007); JSON-LD — только сериализацией на бэкенде с экранированием `<`, `>`, `&`; middleware экранирует одиночные `<` и `&` в тексте, чтобы транслитерация не создала разметку.
- Строки интерфейса — `gettext` в `locale/sr` и `locale/en`; `sr-latn` генерируется из `sr` той же транслитерацией.
- Слаги — всегда латиница.

## 6. Внешние данные

| Данные | Источник | Как часто | Где |
|---|---|---|---|
| Облачность, seeing, прозрачность на 72 ч | 7Timer ASTRO | каждые 3 ч | `sky` |
| Облачность по слоям (низкая/средняя/высокая) | Open-Meteo (бесплатно для некоммерческого, со ссылкой на источник) | каждый час | `sky` |
| Луна, планеты, сумерки | Skyfield, локальный расчёт | раз в сутки + по запросу на дату | `sky` |
| Снимки марсоходов | Mars API v2 (`docs/MARS-API.md`) | каждые 3 ч | `mars` |

Поток: `scheduler` → `python manage.py refresh_<источник>` → клиент источника (`httpx`, таймаут, ретраи) → нормализация → запись в БД → `SourceStatus`. Страница читает только БД. Если данные старше трёх интервалов — показываем их с пометкой «ажурирано пре …».

Детали источников, поля и причуды — `docs/DATA-SOURCES.md`.

### Прогноз «смотрим или нет»
Для ближайших пятницы и субботы, окно наблюдений — из `OpeningHours` обсерватории на эту дату (время с учётом сезона; точное правило — этап 4, `docs/DATA-SOURCES.md`): облачность (7Timer + Open-Meteo по слоям), seeing и прозрачность (7Timer), Луна (фаза и высота — засветка), сумерки. Итог — одна из трёх оценок: «смотрим», «под вопросом», «не смотрим» — с объяснением, почему. Правила оценки фиксируются в `docs/DATA-SOURCES.md` и покрываются unit-тестами.

## 7. Mars API

Отдельный сервис (`https://mars-api.sungrazing-menkent.ts.net`, FastAPI, свой репозиторий). Базовый URL — только переменная окружения `MARS_API_BASE_URL`, в коде значения нет (пустая — `ImproperlyConfigured`). Сайт использует только то, что перечислено в `docs/MARS-API.md`. Правила:
- ручка — `GET /api/v2/rovers/{rover}/photos?sample_type=full&per_page=50`, по запросу на марсоход (`perseverance`, `curiosity`); не `photos/latest`: она отдаёт только `max_sol`, и без полных кадров в нём блок замирает. Что показать из 50 кадров, решает сайт (этап 5);
- формат ответа Mars API знает только клиент `apps/mars/sources/mars_api.py` (`MarsApiClient`);
- запросы — только из команды `refresh_mars`, записи фикстур и живых контрактных тестов, не из страниц;
- лимит Mars API — 60 запросов в минуту и 2000 в час с IP; бюджет запуска `refresh_mars` — 2 запроса, с повторами не больше 6;
- ошибки — по классам: `500`, `502`, `503`, `504`, таймаут, обрыв — до 3 попыток; прочие `5xx` — недоступность без повтора; `429` — без повтора, запросы прекращаются до следующего запуска; прочие `4xx`/`3xx` — без повтора; `1xx`/`2xx` кроме `200` и ответ не по контракту — нарушение контракта, без повтора. Ошибка не стирает кэш. Таблица — `docs/MARS-API.md`, «Ошибки и поведение сайта»;
- авторство снимков (`credit`) показывается всегда; снимок без `credit` не показывается;
- контрактные тесты (`tests/contract/`) проверяют клиент сайта против `docs/MARS-API.md`: на записанных фикстурах в CI и на живом сервисе — скиллом `/mars-contract` (раздел 8).

Если сайту нужна новая ручка — задача уходит в репозиторий Mars API (там свой `/contract-change`), а сюда — обновление `docs/MARS-API.md`.

## 8. Тесты

| Слой | Где | Что |
|---|---|---|
| unit | `tests/unit/` | транслитерация, санитайзер HTML, форматирование дат, генерация `.ics` и ссылки Google, оценка «смотрим или нет», расчёты неба, нормализация источников |
| integration | `tests/integration/` | модели, админка, `load_content`, команды обновления на тестовой БД (источники мокаются `respx`) |
| views | `tests/views/` | страницы через Django test client: статусы, контент на трёх языках, SEO (`<head>`, JSON-LD), `.ics`, RSS, `sitemap.xml`, `robots.txt`, деградация при пустом кэше |
| contract | `tests/contract/` | клиент Mars API против `docs/MARS-API.md` на фикстурах (маркер `contract`, без сети) |
| contract_live | `tests/contract/` | тот же контракт на живом Mars API (маркер `contract_live`) |
| e2e | `e2e/` | Playwright: ключевые сценарии в браузере + axe-core |

Живой слой включается только переменной окружения `MARS_API_LIVE_BASE_URL` (адрес Mars API); без неё тесты `contract_live` — SKIPPED, сетевых запросов нет. `MARS_API_BASE_URL` в тестах зашит (`config/settings/test.py`) и для этого не используется. CI запускает `-m "not contract_live"`. Фикстуры Mars API (`tests/fixtures/upstream/mars_api/`) записывает `scripts/record_fixtures.py mars-api` (скилл `/record-fixtures`) с тем же `MARS_API_LIVE_BASE_URL`.

Ключевые e2e-сценарии:
1. Посетитель открывает главную → видит прогноз на пятницу/субботу и вердикт «смотрим / нет».
2. Посетитель открывает событие → скачивает `.ics` и видит ссылку «Додај у Google календар».
   ORM-фикстура: опубликованное событие «Предавање: Марс» / «Lecture: Mars», 19:00–21:00 по Белграду через 7 дней от реального сегодня (e2e время не фиксирует). `/sr/` → `home-events` → клик по карточке → `page-event`; `event-google-link` видна, `href` начинается с `https://calendar.google.com/calendar/render?action=TEMPLATE`, `dates` = UTC начала и конца, вычисленные через `zoneinfo` (по ссылке не переходим — тест без внешней сети); `event-ics-link` → скачивание `<slug>.ics` с `BEGIN:VCALENDAR`, `SUMMARY:Предавање: Марс` и тем же `DTSTART`. На `/en/` — `SUMMARY:Lecture: Mars`.
3. Переключение языка `sr` → `sr-latn` → `en` на одной и той же странице.
   Главная, «Телескопи», карточка события и карточка записи: адрес сохраняет слаг (`/sr-latn/dogadjaji/<slug>/`, `/en/…`), меняется `lang`; на `sr-latn` — «Predavanje: Mars» и нет кириллицы, на `en` — «Lecture: Mars».
4. Волонтёр в админке создаёт событие и новость → они появляются на сайте.
   Вход суперпользователем (ORM). Событие: названия во вкладках `sr`/`en`, тип `lecture`, статус `published`, дата и время начала и конца (через 7 дней, 19:00–21:00), текст в редакторе `description_sr` → после сохранения название есть на `/sr/dogadjaji/` и на `/sr/` (`home-events`), английское — на `/en/dogadjaji/`. Новость: тип `news`, статус `published`, `published_at` по умолчанию, жирный (Ctrl+B) в `body_sr`, тег → `post-card` на `/sr/blog/`, `post-body` записи содержит `<strong>`, `post-tags` — тег, `/sr/blog/rss.xml` содержит название. Черновик на `/sr/blog/` не виден. Отдельно — создание события на 360×740. Поле редактора заполняет помощник `AdminChangeForm.fill_rich_text(field, language, text)`.
5. Волонтёр в админке меняет цену и часы работы и добавляет телескоп → изменения видны на главной, в подвале всех страниц и на страницах «Цене», «Распоред», «Телескопи».
6. Источник прогноза недоступен → сайт показывает последние данные с пометкой, без ошибки.

Админка в теме Unfold (`e2e/test_admin_*.py`, ADR 0008): вход и `next`, `User`; без внешних запросов в светлой и тёмной теме; вкладки и редактор — по вычисленным цветам и axe `color-contrast` только на них (полный axe админки — не блокирующий: разметку Unfold без своих шаблонов не исправить); 360 px без горизонтальной прокрутки; селекторы — без классов Tailwind; скриншоты (`test_admin_screens.py`) — только при `E2E_SCREENSHOTS_DIR`. Язык админки задаёт cookie `django_language`, тему — `emulate_media(color_scheme=…)`.

## 9. Развёртывание

- Разработка: на машине разработки порт 8000 занят production-сервером Mars API (его публикует Tailscale Funnel), поэтому dev-сайт ADRB слушает `127.0.0.1:8100` и никогда не 8000. Демо-стек поднимается отдельным проектом compose `adrb` (`-p adrb`), чтобы не пересекаться с контейнерами Mars API.
- Демо: домашний ноутбук рядом с Mars API (Docker Desktop + Tailscale Funnel), отдельное имя хоста. Детали — этап 7, решение `devops`.
- Production — после согласия правления АДРБ: VPS или хостинг общества, домен adrb.org, перенос контента и 301-редиректы.
- Адрес сайта и индексация (переменные окружения, `config/settings/base.py`):
  - `SITE_URL` — необязательная: строго `scheme://hostname[:port]` (схема `http` или `https`, без пути, query, фрагмента и `/` в конце). Проверяется при загрузке настроек: другой формат → `ImproperlyConfigured`, сайт не стартует. Из неё строятся абсолютные адреса (canonical, `og:url`, `og:image`, JSON-LD, `sitemap.xml`, RSS, ссылка `webcal://`) — функция `apps.core.seo.absolute_url`; пустая — адрес берётся из запроса (dev, тесты). На демо (этап 7) задаётся значением в окружении, код не меняется.
  - `SITE_ALLOW_INDEXING` — по умолчанию `false`: `robots.txt` отдаёт `Disallow: /` (демо копирует тексты adrb.org и не конкурирует с ним в поиске); `true` — `Disallow: /admin/` и ссылка на `sitemap.xml`. Включается при переезде на adrb.org (этап 8).

### CSP админки — вход этапа 7

Инвентарь Unfold 0.110.1 + `django-prose-editor` + modeltranslation (задача #15, шаг 0 и security-ревью, 2026-11-21; спецификация `docs/proposals/2026-11-21-admin-unfold.md` §6.6а; ADR 0008, условие 8). Политику пишет этап 7; здесь — что она обязана учесть. При обновлении Unfold инвентарь проходится заново.

- **Внешних хостов нет.** Все `<script src>`, `<link href>`, шрифты Inter и Material Symbols (`woff2`) — с того же хоста: `/static/unfold/…`, `/static/admin/…`, `/static/django_prose_editor/…`, `/static/vendor/jquery-ui/…`, `/static/modeltranslation/…`, `/static/css/admin.css`. Страж — `e2e/test_admin_offline.py`.
- **Inline-скрипты.**
  - `<script type="importmap">` редактора на формах `Event`/`Post` — единственный исполняемый inline-скрипт. При `ManifestStaticFilesStorage` пути в нём содержат хеши файлов → хеш CSP меняется при каждой сборке: nonce или хеш, вычисляемый при сборке образа.
  - `<script id="formClasses" type="application/json">` — данные, не исполняются; CSP не требуется.
  - Атрибутов `on*=`, `style=` и ссылок `javascript:` в серверном HTML — 0.
- **Inline-стили.**
  - `<style id="unfold-theme-colors">` (`unfold/templates/…/skeleton.html:65`) — зависит только от `UNFOLD` и версии пакета → хеш стабилен между сборками.
  - `<style>` `.htmx-indicator`, который вставляет htmx в рантайме, — отключить или дать nonce без своего шаблона нельзя (см. гипотезу ниже).
  - Итог: хеши/nonce в `style-src` или `style-src 'unsafe-inline'` только для `/admin/`.
- **`'unsafe-eval'`.** Alpine.js в Unfold — стандартная сборка (`new Function`, 54–70 атрибутов `x-*` на странице); htmx — `eval`/`new Function` (`allowEval: true` по умолчанию, Unfold не настраивает). Для `/admin/` нужен `'unsafe-eval'` в `script-src`; на публичном сайте — нет.
- **Гипотеза (не проверена в браузере):** файл в `UNFOLD["SCRIPTS"]` с `htmx.config.includeIndicatorStyles = false; htmx.config.allowEval = false;` (стили `.htmx-indicator` — в `static/css/admin.css`) убирает `<style>` и `eval` htmx без своих шаблонов; `'unsafe-eval'` для Alpine остаётся. Проверить на этапе 7 до выбора политики.
- **Фреймы.** Unfold ставит `@xframe_options_sameorigin` на `changelist_view`/`changeform_view` (`unfold/admin.py:106,119`) и открывает «добавить связанный объект» (`a.related-widget-wrapper-link`, `a.related-lookup`) в `<iframe class="related-modal-frame">` (`unfold/static/unfold/js/app.js:75-120`) → на списках и формах `X-Frame-Options: SAMEORIGIN` вместо `DENY` из `prod.py`. Политика: на `/admin/` — `frame-src 'self'`, `frame-ancestors 'self'`; на остальном сайте — `frame-ancestors 'none'`. Caddy не ставит `X-Frame-Options` поверх ответа Django на `/admin/*` (иначе модальные окна связанных объектов сломаются).
- **Прочие директивы для `/admin/`:** `script-src 'self' 'unsafe-eval'` + хеш/nonce importmap, `style-src` — по пункту об inline-стилях, `connect-src 'self'`, `font-src 'self'`, `img-src 'self'`, `form-action 'self'`, `frame-src 'self'`, `frame-ancestors 'self'`. Политика для `/admin/` отдельная от публичного сайта.
- **Порядок включения:** сначала `Content-Security-Policy-Report-Only` (вход, `/admin/`, списки, формы `Event`/`Post`/`Person`, `User`, обе темы, модальное окно связанного объекта), затем — блокирующая.
- **Известное поведение пакета (не CSP, в обзор этапа 7):** `/admin/search/` с нечисловым или выходящим за границы `page` → 500 (`unfold/sites.py:291-292`, только для вошедших); поиск кэширует результаты 5 минут на пользователя. Консоль: «Permissions policy violation: unload» — от jQuery штатной админки, не Unfold.
- **Вендоренный JS для обзора уязвимостей этапа 7:** htmx 2.0.4, Alpine.js 3.16.1, Chart.js 4.4.0 (в пакете Unfold); jQuery штатной админки и jQuery UI из `static/vendor/`.

## 10. Решения (ADR)

Решения, которые трудно откатить, — в `docs/adr/NNNN-название.md`:
- [0001](adr/0001-django-monolith.md) — Django-монолит (шаблоны + HTMX + Django admin) вместо Wagtail headless + Next.js (2026-11-20, решение владельца).
- [0002](adr/0002-scheduled-commands.md) — фоновые обновления командами `refresh_*` по расписанию (supercronic), без Celery и Redis.
- [0003](adr/0003-latin-by-transliteration.md) — латиница `/sr-latn/` генерируется транслитерацией ответа, не хранится; `.ics`, RSS и Google-ссылка транслитерируются при генерации (уточнено на этапе 3).
- [0004](adr/0004-admin-theme.md) — штатный Django admin на этапе 0, тема Unfold — оценка на этапе 2. Заменён 0005.
- [0005](adr/0005-admin-theme-evaluation-stage-3.md) — штатная тема админки до этапа 3; Unfold оценивается на этапе 3 вместе с редактором текста (2026-11-21, решение владельца). Заменён 0008.
- [0006](adr/0006-photos-imagefield-media.md) — фото в моделях: `ImageField` + Pillow, файлы на томе media, без миниатюр (2026-11-21, решение владельца; уточнено на этапе 3: обложки `Event`/`Post`, общий `apps/core/images.py`).
- [0007](adr/0007-rich-text-prose-editor-nh3.md) — текст статей: `django-prose-editor` в админке + санитизация `nh3` при сохранении и при выводе, HTML в `TextField`, без изображений в тексте (2026-11-21, решение владельца).
- [0008](adr/0008-admin-theme-unfold.md) — тема админки Unfold по итогам спайка этапа 3; вводится отдельной задачей до этапа 7 с условиями внедрения (тесты, переводы, тёмная тема вкладок и редактора, 360 px, `next` на логине, mypy, CSP этапа 7) (2026-11-21, решение владельца). Введено 2026-11-21 (задача #15): условия 1–7 выполнены, инвентарь CSP — §9.
