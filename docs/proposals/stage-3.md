# Этап 3. События и блог (фичи 1 и 2) — спецификация

Статус: одобрено владельцем 2026-11-21 («ок, всё по рекомендациям»: решения 1–23 и вопросы 1–13 — по рекомендациям, внешние запросы раздела 9 одобрены)
Автор: architect. База: `a5c5e7f`. Issue: #4.

## 0. Цель и границы
- **Цель:** посетитель видит ближайшие события общества и новости на трёх языках и в один клик добавляет событие в Google Календарь, Apple Calendar или Outlook; волонтёр создаёт событие и новость в админке с форматированным текстом — без программиста.
- **Входит:**
  - приложения `apps.events` (`Event`, `.ics`, ссылка Google) и `apps.blog` (`Post`, `Tag`, RSS) — `ARCHITECTURE.md` §3; модели, переводы `sr`/`en`, админка на штатных классах (`TabbedTranslationAdmin`);
  - редактор форматированного текста в админке + санитайзер `nh3` (решение 2, ADR 0007); обложки — `ImageField` по ADR 0006 (общий модуль `apps/core/images.py`);
  - статусы: черновик / опубликовано (+ «отменено» у события); `published_at` у записи (будущая дата — не видно до наступления);
  - страницы: события (ближайшие, фильтр по типу), архив прошедших (пагинация), карточка события; блог (список с пагинацией), карточка записи, страница тега; RSS блога;
  - `.ics` на событие, подписка `/<lang>/dogadjaji.ics`, ссылка «Додај у Google календар»;
  - главная: ближайшие события и свежие записи (вместо пунктов «Events»/«Blog» в `#soon`); меню из 8 пунктов;
  - SEO на всех страницах: `<title>`/`description`, canonical, Open Graph, JSON-LD `Event` и `Article`, `hreflang`, `sitemap.xml`, `robots.txt`; переменные окружения `SITE_URL` (необязательная) и `SITE_ALLOW_INDEXING`;
  - перенос событий и новостей с adrb.org (`/content-import events|blog`) → `content/events.json`, `content/blog.json`; `load_content` принимает модели `events`/`blog`;
  - оценка Unfold по ADR 0005 — спайк в отдельной ветке после коммита этапа, итог — ADR 0008 (решение 3);
  - e2e-сценарии 2, 3, 4; axe и 360 px на новых страницах; ручная проверка `.ics` и Google-ссылки владельцем.
- **Не входит:** повторяющиеся события и события «на весь день» (решение 4); изображения внутри текста (решение 2); предпросмотр черновиков на сайте; комментарии, поиск, форма записи на событие (только ссылка); теги у событий; фильтр блога по типу (тип — метка на карточке); `og:image` по умолчанию (нет логотипа — `design/README.md`, вопрос 2); переход на Unfold (только оценка; при «да» — отдельная задача); подписка на календарь по URL в Google/Outlook web — нужен публичный адрес (этап 7); `SECURE_PROXY_SSL_HEADER`, CSP (этап 7); инструкция для волонтёров (этап 8); 301 со старых URL (этап 8); перенос изображений (только с разрешения общества).
- **Готово, когда** (из `docs/PLAN.md`, с уточнениями): e2e-сценарии 2, 3, 4 в формулировке 6.9 зелёные (AC-36…AC-38); `.ics` открывается в Apple Calendar и Outlook — проверено владельцем по шагам 8.2 (AC-42); Google-ссылка совпадает с эталонной строкой (AC-8, AC-20) и создаёт событие с верным временем — проверено владельцем (AC-43); плюс три языка, тёмная тема, 360 px, axe, `sr-latn` без кириллицы (в том числе `.ics` и RSS), JSON-LD разбирается и содержит обязательные поля, `sitemap.xml` с alternates; ADR 0008 по итогам оценки Unfold (AC-44).

## 1. Факты
| # | Факт | Источник |
|---|---|---|
| F1 | В `i18n_patterns` — `home` и `include("apps.society.urls")`; `/admin/`, `/health` — вне; media при `DEBUG`. Слаги страниц — сербская латиница для всех языков (решение 10 этапа 2). | `config/urls.py`, `apps/society/urls.py` |
| F2 | `base.html`: блоки `title`, `description`, `og_title`, `og_description`, `extra_head`; `og:type` зашит `website`; `og:url` = `request.build_absolute_uri` (**с query**); `hreflang` для `sr`, `sr-latn`, `en` + `x-default`=`sr` из `language_urls` (`translate_url(full_path)`, **с query**) и `request.scheme://request.get_host`; Organization JSON-LD — `site_jsonld` из контекст-процессора с экранированием `<`, `>`, `&`. Нет canonical, `og:image`, `robots.txt`, `sitemap.xml`. | `templates/base.html`, `apps/core/context_processors.py` |
| F3 | `LatinScriptMiddleware` обрабатывает только `text/html` под `/sr-latn/`; RSS (`application/rss+xml`) и `.ics` (`text/calendar`) не транслитерирует; из meta — только `description`, `og:title`, `og:description`, `og:site_name` (не `og:image:alt`, не `article:tag`). | `apps/core/middleware.py`, ADR 0003 |
| F4 | `slugify_sr` есть: «Ђачка школа» → `djacka-skola` (ђ→dj, ж→z, ш→s, ч/ћ→c, џ→dz). | `apps/core/transliteration.py` |
| F5 | Помощники фото в `apps/society/images.py` уже общие (параметр `field_name`): проверка формата, удаление EXIF, удаление файла после коммита; путь `society_photo_path` и сигнал `post_delete` — в `apps/society/models.py`. Тесты модуль напрямую не импортируют. | код, `grep` по `tests/` |
| F6 | `load_content`: `ALLOWED_MODELS` — только 6 моделей `society`; отказ, если в фикстуре задано `photo`; `CONTENT_FIXTURES` — 4 имени; проверка пустоты — только таблиц моделей из выбранных файлов. ADR 0006: «`load_content` … работает только с моделями общества». | `apps/core/management/commands/load_content.py`, ADR 0006 |
| F7 | `loaddata` сохраняет объекты в «сыром» режиме: свой `save()` модели не вызывается, `auto_now`/`auto_now_add` не заполняются, значения по умолчанию полей — заполняются при создании объекта. По памяти, **не проверено** в этом репозитории: проверяется AC-34. Следствие: санитизация и автослаг из `save()` фикстуры обходят. | поведение Django |
| F8 | Зависимостей `icalendar`, `nh3` и редактора в `pyproject.toml`/`uv.lock` нет (стек в `CLAUDE.md` и `ARCHITECTURE.md` §2 `icalendar` называет). Есть Django 6.1.3, modeltranslation 0.20.6, Pillow 13.0.0. | `pyproject.toml`, `uv.lock` |
| F9 | Главная: блок `#soon` перечисляет «Events» и «Blog». Макет `design/home.html` — секция «Најближи догађаји» из 3 `event-card` (`<article class="card event-card">`, `<time>`, `h3`, описание, «Детаљније»); стили `.event-card` в макете. Меню макета этапа 1 содержало «Активности», «Блог». | `templates/home.html`, `design/home.html`, `design/README.md` |
| F10 | adrb.org: WP REST открыт, `robots.txt` разрешает `/wp-json/` (2026-11-21); на главной старого сайта — события «Школа астрономије за почетнике», 26. Београдски астрономски сусрети, 43. Београдски астрономски викенд, скупштина, 107. курс (в этап 2 не перенесены). Как устроены «Активности» (страница, категория записей или плагин событий) — **не проверено**. | `content/README.md`, `docs/CONTENT.md` |
| F11 | Тесты: `freeze_summer`/`freeze_winter` в `tests/conftest.py`; `TEST_DB_NAME` для параллельных прогонов (`config/settings/test.py`); `tests/html_helpers.py` — дерево по `data-testid`, `CYRILLIC`; e2e: `live_server` чистит БД, Page Objects в `e2e/pages/`, `AdminChangeForm.fill_translated`, тест «админка без внешних запросов» (`e2e/test_admin_offline.py`). | `tests/`, `e2e/` |
| F12 | По памяти, **не проверено**: форма админки (`SplitDateTimeField`, `USE_TZ`) отклоняет несуществующее и неоднозначное местное время (ошибка `ambiguous_timezone`); `django.contrib.sitemaps` работает без `django.contrib.sites` (`RequestSite`), поддерживает `i18n`, `alternates`, `x_default`; `Feed` экранирует XML и падает на управляющих символах; `prepopulated_fields` (urlify.js) транслитерирует по русской таблице (ж→zh) — расходится с `slugify_sr`. | Django |
| F13 | Переходы времени в Белграде (последнее воскресенье марта/октября, посчитано): 2026 — 29.03 и 25.10; 2027 — 28.03 и 31.10. До перехода весной и после осеннего — UTC+1, между ними — UTC+2. | расчёт; таблица 6.3.3 |
| F14 | По памяти, **не проверено без сети**: `django-prose-editor` — редактор на ProseMirror/Tiptap, статика в пакете (без CDN), есть санитизация через `nh3`, лицензия BSD; CKEditor 5 — GPL-2.0-or-later или коммерческая, с версии 44 нужен ключ лицензии (для GPL — `'GPL'`); CKEditor 4 (`django-ckeditor`) — конец поддержки в 2023, известные уязвимости; TinyMCE с версии 7 — GPL-2.0-or-later (раньше MIT); `nh3` — MIT, обёртка Rust-библиотеки ammonia; `icalendar` — BSD; Unfold — MIT, интеграция с modeltranslation описана в документации, поддержка Django 6.1 и сербская локаль неизвестны. | — |

## 2. Критерии приёмки
Общее для unit/integration/views: время зафиксировано (`time-machine`) — по умолчанию **`NOW` = 2026-11-20 12:00 Europe/Belgrade (пятница, UTC+1 = 11:00Z)**; новая фикстура `freeze_events_now` в `tests/conftest.py`. Данные создаются в тестах, `content/` — только в AC-34. Ожидаемые сербские строки — из 6.3/6.6 (переводит `content-editor`; до перевода views-тесты на `/sr/` падают — порядок работ, раздел 7). `SITE_URL` в тестах пуст (абсолютные адреса — `http://testserver`), кроме AC-31. HTML сравнивается разбором (`tests/html_helpers.py`), не строкой.

| AC | Вход → результат | Кто проверяет | Слой |
|---|---|---|---|
| AC-1 | `migrate events zero` и `migrate blog zero` → таблиц `events_*`, `blog_*` нет; снова `migrate` → есть; `makemigrations --check` → новых нет | qa-engineer | integration |
| AC-2 | `Event` с `ends_at == starts_at` и `ends_at < starts_at` → `IntegrityError` (`events_event_ends_after_starts`); `ends_at = starts_at + 1 мин` → сохраняется; два объекта с одним `slug` → `IntegrityError` | qa-engineer | integration |
| AC-3 | Автослаг по таблице 6.3.5 (`Event`, `Post`, `Tag`; пустой `slug` при `full_clean()`+`save()`) → значения таблицы; заданный вручную слаг не меняется; смена `title_sr` у сохранённой записи слаг не меняет | qa-engineer | integration |
| AC-4 | `sanitize_html(x)` по таблице 6.3.6 → результат таблицы (сравнение разбором: теги, атрибуты, текст) | qa-engineer | unit |
| AC-5 | `plain_text`, `Post.excerpt_text`, `Event.summary_text` по таблице 6.3.7 → строки таблицы | qa-engineer | unit |
| AC-6 | `format_event_when(starts_at, ends_at)` и `format_long_date(day)` по таблице 6.3.2 под `override("sr")` и `("en")` → строки таблицы | qa-engineer | unit |
| AC-7 | `ics_utc(dt)` для местных времён таблицы 6.3.3 (переходы 2026 и 2027) → строки `…Z` таблицы | qa-engineer | unit |
| AC-8 | `google_calendar_url(event, language="en", event_url=…)` для события 6.3.4 → **ровно** эталонная строка 6.3.4; `language="sr-latn"` → в `text`/`details`/`location` после `unquote` нет кириллицы («Predavanje: Mars»); `language="sr"` → `text` после `unquote` = «Предавање: Марс» | qa-engineer | unit |
| AC-9 | `ics_calendar([event], language="en", event_url=…)` для события 6.3.4 → `Calendar.from_ical` даёт 1 `VEVENT`; поля по 6.4: `VERSION:2.0`, `PRODID:-//ADRB//adrb-site//EN`, `METHOD:PUBLISH`, `UID:<uid>@adrb.org`, `DTSTART:20270328T170000Z`, `DTEND:20270328T190000Z`, `DTSTAMP` = `NOW` в UTC (`20261120T110000Z`), `LAST-MODIFIED` = `updated_at`, `SUMMARY:Lecture: Mars`, `LOCATION`, `DESCRIPTION` = текст 6.3.4 с `\n`, `URL`, `STATUS:CONFIRMED`, `SEQUENCE:0`; строки разделены `\r\n`; без `TZID` и `VTIMEZONE` | qa-engineer | unit |
| AC-10 | Отменённое событие (`status=cancelled`) → `STATUS:CANCELLED`, `SUMMARY:Cancelled: Lecture: Mars` (`sr`: «Отказано: …»); `location_sr` и `location_en` пусты → `LOCATION` = `SiteSettings.address` (пустой только `location_en` → `location_sr`, фолбэк modeltranslation) | qa-engineer | integration |
| AC-11 | Инъекция: `title_en = "Talk\r\nBEGIN:VEVENT\r\nSUMMARY:x"`, `location_en = "A;B,C"`, `summary_en = "line1\nline2"` → разбор даёт ровно 1 `VEVENT`; в тексте ответа ровно одна строка, начинающаяся с `BEGIN:VEVENT`; `SUMMARY` без CR/LF («Talk BEGIN:VEVENT SUMMARY:x»); `LOCATION` после разбора = «A;B,C»; `DESCRIPTION` после разбора содержит «line1\nline2» | qa-engineer | unit |
| AC-12 | `ics_calendar(…, language="sr-latn")` → в декодированном теле нет кириллицы; `language="en"` при пустом `title_en` → `title_sr` (фолбэк F4 этапа 2) | qa-engineer | unit |
| AC-13 | `Event.sequence`: создание → 0; `save()` со сменой `starts_at`, `ends_at`, `status`, `location_sr` или `location_en` → +1 за каждое сохранение; смена только `title_sr`/`description_sr` → без изменений | qa-engineer | integration |
| AC-14 | `upcoming_events(NOW)`, `past_events(NOW)` по таблице 6.3.1 (события) → множества и порядок таблицы | qa-engineer | integration |
| AC-15 | `visible_posts(NOW)` по таблице 6.3.1 (записи) → множество и порядок таблицы | qa-engineer | integration |
| AC-16 | Админка (`admin_client`): списки `Event`, `Post`, `Tag` → `200`, колонки `list_display` 6.2; формы — вкладки `sr`/`en`, у `description_sr/_en`, `body_sr/_en` — виджет редактора (класс/атрибут — из отчёта `backend-dev`); POST с `ends_at ≤ starts_at` → ошибка формы, запись не создана; POST с местным временем `2026-03-29 02:30` или `2026-10-25 02:30` → ошибка формы; POST с пустым `slug` → слаг по 6.3.5; POST `body_sr = "<p>a</p><script>x</script>"` → в БД `<p>a</p>` | qa-engineer | integration |
| AC-17 | Обложка через админку: PNG 10×8 → `events/<32 hex>.png` / `blog/<32 hex>.png`, `cover_width=10`, `cover_height=8`; JPEG с EXIF (GPS) → EXIF в файле нет; `.gif`, файл > 5 МБ → ошибка формы; замена обложки, удаление записи и **массовое удаление** в списке админки → старые файлы удалены из хранилища | qa-engineer | integration |
| AC-18 | `GET /<lang>/dogadjaji/` (`sr`, `sr-latn`, `en`) → `200`, корень `page-events`, один `<h1>`; `event-card` — только ближайшие опубликованные и отменённые (6.3.1) по возрастанию `starts_at`; черновиков и прошедших нет; `?type=lecture` → только `lecture`, у `event-filter-lecture` `aria-current="page"`, у `event-filter-all` — нет; `?type=bogus` → `404`; нет ближайших → `events-empty` со ссылкой на архив; `calendar-subscribe` → `href="webcal://testserver/sr/dogadjaji.ics"` (на `/en/` — `/en/…`) | qa-engineer | views |
| AC-19 | `GET /<lang>/dogadjaji/arhiva/` → только прошедшие (6.3.1) по убыванию `starts_at`; 21 прошедшее событие → на странице 1 — 20 `event-card`, `?page=2` — 1; `?page=3`, `?page=0`, `?page=abc` → `404`; `?type=` работает как в AC-18; нет прошедших → `events-archive-empty` | qa-engineer | views |
| AC-20 | `GET /sr/dogadjaji/<slug>/` (событие 6.3.4, время `NOW`): `<h1>` = `title_sr`; `event-when` = «Недеља, 28. март 2027, 19:00–21:00», внутри `<time datetime="2027-03-28T19:00:00+02:00">`; `event-location`; `event-price` = «200 дин.» (`price_rsd=0` → «бесплатно», `None` → элемента нет); `event-registration` → `href` = `registration_url`; `event-google-link` → `href` после разбора HTML = `google_calendar_url(event, language="sr", event_url="http://testserver/sr/dogadjaji/<slug>/")`; `event-ics-link` → `/sr/dogadjaji/<slug>.ics`; черновик или чужой слаг → `404`; `/en/` → `_en` с фолбэком на `_sr` | qa-engineer | views |
| AC-21 | Состояния карточки: `cancelled` → `event-cancelled` («Отказано»), нет `event-google-link` и `event-ics-link`; прошедшее (`ends_at ≤ NOW`) → нет `event-google-link` и `event-ics-link`; `description_sr`, записанный в обход `save()` (`QuerySet.update`) как `<p><strong>x</strong></p><script>alert(1)</script><a href="javascript:alert(1)">y</a>` → в `event-description` есть `<strong>x</strong>`, нет `<script>` и `javascript:` | qa-engineer | views |
| AC-22 | `GET /<lang>/dogadjaji/<slug>.ics` → `200`, `Content-Type: text/calendar; charset=utf-8`, `Content-Disposition: attachment; filename="<slug>.ics"`, тело разбирается, `SUMMARY` на языке URL; `/sr-latn/…` → без кириллицы; черновик → `404`; отменённое и прошедшее → `200`. `GET /<lang>/dogadjaji.ics` → события `published`+`cancelled` со `starts_at ≥ NOW − 365 дней` (событие `NOW − 366 дней` и черновик — нет), `X-WR-CALNAME` (sr: «АДРБ — догађаји», en: «ADRB events»), `X-WR-TIMEZONE:Europe/Belgrade`, `Content-Disposition: attachment; filename="adrb-events.ics"` | qa-engineer | views |
| AC-23 | `GET /<lang>/blog/` → `200`, `page-blog`; `post-card` — видимые записи (6.3.1) по убыванию `published_at`, по 10 на страницу (11 → 10 + 1; `?page=3`/`abc` → `404`); черновик и запись с будущей датой отсутствуют; в карточке — метка типа («Вест»/«Блог»), дата `post-date` «20. новембар 2026», `excerpt_text`; нет записей → `posts-empty`; `tag-list` — только теги, у которых есть видимые записи | qa-engineer | views |
| AC-24 | `GET /<lang>/blog/tag/<slug>/` → `page-tag`, только видимые записи с этим тегом; неизвестный тег → `404`; тег только с черновиками → `200` и `posts-empty`. `GET /<lang>/blog/<slug>/` → `page-post`, `<h1>` = `title`, `post-meta` (дата, `author_name`, если есть), `post-body` санитизирован как в AC-21, `post-tags` со ссылками `tag-link`; черновик / будущая / чужой слаг → `404` | qa-engineer | views |
| AC-25 | `GET /<lang>/blog/rss.xml` → `200`, `application/rss+xml; charset=utf-8`, разбирается XML-парсером; ≤ 20 `item` по убыванию `published_at`; черновиков и будущих нет; `link`/`guid` — абсолютный адрес записи на языке URL; `description` = `excerpt_text`; заголовок `<b>Марс & Јупитер</b>` выводится текстом (XML валиден); управляющий символ `\x0b` в заголовке не ломает ответ; `/sr-latn/…` → нет кириллицы; `/en/…` → английские заголовки | qa-engineer | views |
| AC-26 | Главная: `home-events` — до 3 ближайших (6.3.1) по возрастанию `starts_at` (4 ближайших → 3 первых), ссылка на `events:list`; нет → `home-events-empty`; `home-posts` — 3 последние видимые записи; нет → `home-posts-empty`; в `#soon` нет «Догађаји»/«Блог» (en: «Events»/«Blog») | qa-engineer | views |
| AC-27 | Шапка на всех страницах этапов 2–3 → 8 ссылок `nav-*` (6.6) в порядке 6.6, адреса текущего языка; `aria-current="page"` — только на точном совпадении пути (на `/sr/dogadjaji/` — у `nav-events`; на карточке события — ни у кого) | qa-engineer | views |
| AC-28 | `<head>` каждой страницы (главная, 5 страниц этапа 2, 7 страниц этапа 3): `<title>` по 6.6; `meta description` непуст; ровно один `link rel="canonical"` = абсолютный адрес пути без query (кроме `page` ≥ 2); `og:url` = canonical; `og:type` = `article` на записи, `website` на остальных; `og:image` есть ⇔ у записи/события есть обложка (`http://testserver/media/…`); `hreflang` `sr`, `sr-latn`, `en`, `x-default` — абсолютные адреса той же страницы (тот же слаг) без query, кроме `page` ≥ 2; `link rel="alternate" type="application/rss+xml"` → `/<lang>/blog/rss.xml` | qa-engineer | views |
| AC-29 | JSON-LD события 6.3.4 (`/sr/…`, `/en/…`): ровно один `<script type="application/ld+json">` с `@type` `Event`, `json.loads` проходит; поля 6.5: `name`, `startDate` = `2027-03-28T19:00:00+02:00`, `endDate`, `eventStatus` = `https://schema.org/EventScheduled` (`cancelled` → `…/EventCancelled`), `eventAttendanceMode`, `location` (`Place`, `name` и `address`), `organizer`, `offers` (`price` = `"200"`, `priceCurrency` = `"RSD"`; `price_rsd=None` → нет `offers`; `0` → `isAccessibleForFree: true`), `url` = canonical, `image` ⇔ обложка; `title_sr` с `</script>` → в разметке `</script>`; `/sr-latn/` → JSON валиден, кириллицы нет | qa-engineer | views |
| AC-30 | JSON-LD записи: `@type` = `NewsArticle` (`kind=news`) / `BlogPosting` (`blog`); `headline`, `datePublished` = `2026-11-20T12:00:00+01:00` (для `published_at` = `NOW`), `dateModified`, `author` = `Person` с `author_name` или `Organization`, если пусто; `publisher`; `inLanguage` = `sr-Cyrl` / `sr-Latn` / `en` по URL; `url`; `image` ⇔ обложка | qa-engineer | views |
| AC-31 | `GET /sitemap.xml` → `200`, XML; есть главная, 5 страниц этапа 2, `events:list`, `events:archive`, `blog:list`, опубликованные и отменённые события, видимые записи — каждая на `sr`, `sr-latn`, `en` с `xhtml:link` alternates для трёх языков и `x-default` (= `sr`); черновиков и будущих записей нет; `lastmod` у событий и записей = дата `updated_at`; с `settings.SITE_URL = "https://adrb.example"` → все `loc` начинаются с `https://adrb.example/` | qa-engineer | views |
| AC-32 | `GET /robots.txt` → `text/plain`; `SITE_ALLOW_INDEXING=False` (по умолчанию) → тело ровно `User-agent: *\nDisallow: /\n`; `True` → ровно `User-agent: *\nDisallow: /admin/\nSitemap: http://testserver/sitemap.xml\n` | qa-engineer | views |
| AC-33 | `/sr-latn/` всех 7 новых страниц и главной (с событием и записью, у которых кириллица в названии, месте, тексте, теге, авторе) → в видимом тексте, `title`/`alt`/`aria-label` и JSON-LD нет кириллицы | qa-engineer | views |
| AC-34 | `load_content events blog --path <tmp>` на пустых `events`/`blog` при заполненных таблицах `society` → загружено; `ALLOWED_MODELS` включает `events.event`, `blog.post`, `blog.tag`; фикстура с непустым `cover` → `CommandError`. Настоящие `content/events.json`, `content/blog.json` → загрузка на пустой БД без ошибок; у каждого объекта непустые `title_sr`, `title_en` (`Tag`: `name_sr`, `name_en`); `slug` — латиница, уникален; `uid` — уникальные UUID; `created_at`/`updated_at` заданы; `cover` пуст; `sanitize_html(body_*) == body_*` и то же для `description_*` (тексты уже чистые); нет ссылок на `wp-content`; `status` ≠ `draft` | qa-engineer (тест), content-editor (самопроверка) | integration |
| AC-35 | `content/README.md` → для `events.json` и `blog.json`: запросы (URL, дата), число записей, что выброшено, предположения (например, время окончания), вопросы к обществу | тимлид (ручная) | — |
| AC-36 | e2e-сценарий 2 (6.9) → зелёный | e2e-qa | e2e |
| AC-37 | e2e-сценарий 3 (6.9) на карточке события и записи → зелёный | e2e-qa | e2e |
| AC-38 | e2e-сценарий 4 (6.9) на 1280 px и создание события на 360×740 → зелёный | e2e-qa | e2e |
| AC-39 | axe: `events:list`, `events:archive`, `events:detail` (обычное и отменённое), `blog:list`, `blog:detail`, `blog:tag`, главная × `sr`, `en` × 360/1280 × светлая/тёмная → нет `serious`/`critical`; пустые состояния `events-empty`, `events-archive-empty`, `posts-empty`, `home-events-empty` — тоже | e2e-qa | e2e |
| AC-40 | 360 px, все новые страницы → `scrollWidth ≤ 360`; меню открывается кнопкой и содержит 8 пунктов | e2e-qa | e2e |
| AC-41 | Формы `Event` и `Post` в админке → нет внешних запросов и внешних `<script src>`; в редактор вкладок `sr` и `en` вводится текст, жирный (Ctrl+B) → после сохранения `body_sr` содержит `<strong>`, `body_en` — свой текст | e2e-qa | e2e |
| AC-42 | `.ics` события и подписки → открываются в Apple Calendar (iPhone или Mac) и Outlook с верными датой, временем (в том числе событие 28.03.2027), названием и местом; отменённое — помечено или отклонено клиентом (что именно — записать) | владелец (ручная, шаги 8.2) | — |
| AC-43 | Google-ссылка → форма события Google Calendar с верными датой, временем (19:00–21:00 для пояса Белграда), названием, описанием и местом | владелец (ручная, шаги 8.2) | — |
| AC-44 | Спайк Unfold (решение 3) → отчёт `backend-dev` по 6 критериям ADR 0005 со скриншотами; решение владельца; ADR 0008 | тимлид, владелец (ручная) | — |
| AC-45 | `/check` → ruff, `ruff format --check`, mypy strict, `makemigrations --check`, pytest (все слои), e2e — зелёные; `/translations` → в `locale/sr` нет пустых `msgstr`, ни в `sr`, ни в `en` нет `fuzzy` (пустой `msgstr` в `en` — норма), `compilemessages` без ошибок | тимлид | все |
| AC-46 | Скриншоты 8.1 → нет сломанной вёрстки, кириллицы на `sr-latn`, сербского на `en` | тимлид (ручная: глазами) | — |

## 3. Решения
| # | Вопрос | Варианты | Рекомендация | Почему |
|---|---|---|---|---|
| 1 | Приложения | а) `events` + `blog`; б) одно `news` | **а** | Так в `ARCHITECTURE.md` §3; у них разный жизненный цикл (время, `.ics` / теги, RSS), раздельные миграции и тесты. Общее (санитайзер, обложки, SEO, даты) — в `apps/core/`. |
| 2 | Редактор текста (ADR 0007) | а) `django-prose-editor` (ProseMirror, статика в пакете) + `nh3`; б) CKEditor 5 (`django-ckeditor-5`); в) TinyMCE (`django-tinymce`); г) Markdown + `nh3`; д) `textarea` + `linebreaks`/`urlize` | **а**, запасной — **д** | б — GPL/коммерческая лицензия и ключ (F14); `django-ckeditor` (CKEditor 4) — без поддержки. в — TinyMCE 7 под GPL (F14). г — волонтёрам не нужен Markdown (`ARCHITECTURE.md` §2). а — кандидат §2, без CDN (как jQuery UI). Модель хранит HTML в обычном `TextField`, редактор — только виджет формы админки: смена редактора не трогает миграции. Санитизация своя (`apps.core.html.sanitize_html`, `nh3`, белый список 6.3.6): при сохранении (`clean`/`save`) **и** при выводе (фильтр `rich_text`), потому что `loaddata` и `QuerySet.update` обходят `save()` (F7). Набор кнопок = белый список: абзац, h2, h3, жирный, курсив, ссылка, списки, цитата, перенос строки. Изображений в тексте нет (только обложка): нет второй загрузки файлов и проверки `<img src>`. Если пакет не встаёт на Django 6.1 или ломается во вкладках — `backend-dev` останавливается и сообщает; владелец выбирает **д** (вопрос 1). |
| 3 | Оценка Unfold (ADR 0005 → ADR 0008) | А) спайк: ветка `spike/unfold` от коммита этапа 3, ≤ 0,5 дня `backend-dev`, отчёт по 6 критериям, не мержится; Б) закрыть без спайка: штатная тема на первую версию; В) подключить Unfold в этапе 3 | **А** | Критерии 3 (с телефона — событие и новость) и 6 (редактор во вкладках) проверяемы только на `Event`/`Post` с редактором — поэтому после основной работы. Честная априорная оценка: штатная админка адаптивна, волонтёров мало, Unfold добавляет зависимость, жёстко привязанную к версии Django, — скорее «не вводить»; спайк дешёвый и даёт данные для правления. Стоп-критерии (любой → «остаёмся на штатной»): не ставится на Django 6.1; ломаются вкладки modeltranslation или редактор; внешние запросы в админке; e2e админки требуют переписывания больше, чем смены селекторов. Переход при «да» — отдельная задача до этапа 7. |
| 4 | Время события | а) `starts_at` + `ends_at` (оба обязательны, UTC), без «весь день» и повторов; б) + флаг «весь день» (даты без времени); в) `ends_at` необязателен (в календари — +2 ч) | **а** | Курс — одна запись (первое занятие или открытие, расписание — в тексте); викенд и сусрети — интервал пт 18:00 – вс 14:00, клиенты календарей это показывают. б — второй формат в `.ics` (`VALUE=DATE`), Google и JSON-LD. в — придуманное окончание в чужих календарях. Неизвестное окончание при переносе — `content-editor` ставит +2 ч и пишет в README и вопросы (вопрос 4). Повторы — каждая дата отдельной записью (рекомендация задачи). |
| 5 | Публикация | Event: `status` = `draft` / `published` / `cancelled`; Post: `status` = `draft` / `published` + `published_at` (будущее — не видно) | **как слева**, по умолчанию `draft` | Отменённое событие должно остаться видимым («Отказано», `STATUS:CANCELLED` для подписчиков) — поэтому статус, а не флаг. Отложенная публикация нужна записям (анонсы), событиям — нет. Предпросмотра черновиков нет (вне границ). |
| 6 | Автор записи | а) `author_name` (переводимый текст); б) FK на `User` | **а** | Авторы — и гости, не только владельцы учётных записей; логины волонтёров не попадают на сайт. Переводимый — для латиницы имени на `/en/` (фолбэк — `sr`). |
| 7 | Слаги | а) один латинский слаг на все языки, автозаполнение в `save()` через `slugify_sr`; б) `prepopulated_fields` (JS); в) слаг на каждый язык | **а**; у события — с датой: `<slugify_sr(title_sr)[:100]>-<ГГГГ-ММ-ДД>` | б расходится с `slugify_sr` (ж→zh, F12). в — `translate_url` и `hreflang` усложняются без пользы (решение 10 этапа 2). Дата в слаге события: ежегодные «Београдски астрономски викенд» не превращаются в `…-2`, `-3`. Слаг после публикации не меняется сам. Зарезервировано: событие — `arhiva`. |
| 8 | URL | см. 6.6 | `dogadjaji/`, `dogadjaji/arhiva/`, `dogadjaji/<slug>/`, `dogadjaji/<slug>.ics`, `dogadjaji.ics`, `blog/`, `blog/<slug>/`, `blog/tag/<slug>/`, `blog/rss.xml` | `<slug>.ics` и `rss.xml` содержат точку — не пересекаются со слагами (в слаге точки нет), `arhiva` зарезервирован. Подписка — `/<lang>/dogadjaji.ics`, не `dogadjaji/kalendar.ics` (иначе конфликт со слагом). |
| 9 | Фильтр по типу | а) обычные ссылки `?type=<kind>`; б) HTMX (`hx-get` + `hx-push-url`) | **а** | Работает без JS, тестируется views-тестами, canonical и пагинация проще. HTMX (`ARCHITECTURE.md` §2 «фильтры») можно добавить поверх позже без смены URL. Неизвестный тип → `404`. |
| 10 | Время в `.ics` | а) UTC (`…Z`), без `VTIMEZONE`, `X-WR-TIMEZONE:Europe/Belgrade` в подписке; б) `TZID=Europe/Belgrade` + `VTIMEZONE` | **а** | Повторов нет — момент в UTC однозначен, клиенты показывают его в своём поясе; `VTIMEZONE` из `icalendar` зависит от версии (не проверено). Пояс Белграда — в показе на сайте, в `ctz` Google и `X-WR-TIMEZONE`. `METHOD:PUBLISH`, `DTSTAMP` = время генерации, `LAST-MODIFIED` = `updated_at`, `SEQUENCE` растёт при смене времени, места, статуса (RFC 5545). Как Outlook ведёт себя без `METHOD` — не проверено; ручная проверка AC-42. |
| 11 | UID | а) `<Event.uid (UUID4)>@adrb.org`; б) `event-<pk>@<host>` | **а** | Не меняется при смене слага, хоста (демо → adrb.org) и пересоздании БД; в фикстурах — явные UUID. |
| 12 | `sr-latn` вне HTML (`.ics`, RSS, Google-ссылка) | а) транслитерация при генерации (`cyr_to_lat` в сервисе по языку URL); б) нет латиницы: `/sr-latn/` отдаёт кириллицу | **а** (уточнение ADR 0003) | Middleware не трогает не-HTML (F3); пользователь с латинской страницы ждёт латиницу в календаре. Правило: сервис получает `language` (`sr`, `sr-latn`, `en`), поля читает под `override("sr")` для `sr-latn` и прогоняет итоговые строки через `cyr_to_lat`. |
| 13 | RSS | `Feed` Django; все типы записей; 20 последних видимых; `description` — `excerpt_text` (без HTML) | **как слева**, путь `/<lang>/blog/rss.xml` | Короткий анонс — без HTML внутри XML и без второй санитизации; полный текст — на сайте. Ссылка `rel=alternate` — в `<head>` всех страниц. |
| 14 | Абсолютные адреса (canonical, og, JSON-LD, sitemap, RSS, `webcal`) | а) от запроса до этапа 7; б) `SITE_URL` (необязательная env) с фолбэком на запрос — сейчас; в) `SITE_URL` обязательна | **б** | Одна функция `apps.core.seo.absolute_url(request, path)`; этап 7 — только значение в окружении. в ломает dev и тесты без настройки. `SITE_URL` — origin без `/` в конце; не `http(s)://…` → `ImproperlyConfigured`. |
| 15 | Индексация демо | а) `robots.txt` `Disallow: /`, пока `SITE_ALLOW_INDEXING` не `true`; б) разрешить всегда | **а** | Демо копирует тексты adrb.org — не конкурировать с ним в поиске и не путать посетителей; при переезде (этап 8) — `true`. |
| 16 | Open Graph | `og:type` `article` (запись) / `website`; `og:image` — только обложка; без `og:image:alt` и `article:tag` | **как слева** | OG-типа «event» в стандарте нет (по памяти). `og:image:alt` и `article:tag` middleware не транслитерирует (F3) — дали бы кириллицу на `/sr-latn/`; расширять белый список ради них не стоит. Картинки по умолчанию нет — нет логотипа. |
| 17 | JSON-LD | `Event`; `NewsArticle`/`BlogPosting` (подтипы `Article`); строит view через общий `apps.core.seo.jsonld_payload` (экранирование как у `site_jsonld`) → контекст `page_jsonld` | **как слева** | ADR 0003: только сериализация на бэкенде; на `/sr-latn/` строки транслитерирует middleware. Даты — ISO 8601 со смещением Белграда. |
| 18 | `sitemap.xml` | `django.contrib.sitemaps`, `i18n=True`, `alternates=True`, `x_default=True`; база `SiteUrlSitemap` учитывает `SITE_URL` | **как слева** | Штатно; `django.contrib.sites` не нужен (F12, проверяется AC-31). Теги и страницы пагинации не включаются. |
| 19 | Главная | а) inclusion tags `upcoming_events_block`, `latest_posts_block`; б) контекст `home` | **а** | Как единый источник этапа 2: `apps.core` не импортирует `events`/`blog`. По 3 карточки; из `#soon` убираются «Events», «Blog». |
| 20 | Меню | 8 пунктов: + «Догађаји» (`nav-events`), «Блог» (`nav-blog`) после «Почетна» | **как слева** | Основные новые разделы — ближе к началу; «Блог» включает вести (метка типа). Название «Вести» вместо «Блог» — вопрос 6. |
| 21 | Обложки | `ImageField` по ADR 0006: `cover`, `cover_width`, `cover_height`, `cover_alt` (переводимый, пусто → `alt=""`); помощники переносятся в `apps/core/images.py` | **как слева** | Один набор проверок, удаления EXIF и файлов для трёх моделей. Обложка часто афиша — `alt` задаёт волонтёр; пустой — декоративная. |
| 22 | Цена события | `price_rsd` (`null` = не указана, 0 = бесплатно) + `price_note` (переводимый) | **как слева** | Формат как у `PriceItem` (`format_rsd`); примечание — «чланови бесплатно». |
| 23 | Объём переноса | а) события за 24 мес., записи за 12 мес., не больше 20, полный перевод на английский; б) всё за 24 мес.; в) только события | **а** | `PLAN.md`: «последние 1–2 года». Перевод — главный расход `content-editor`; события короткие. Число записей станет известно после запроса 3 раздела 9 — при > 20 `content-editor` берёт 20 последних и пишет остаток в README. |

## 4. Изменения контрактов
Нет. Mars API на этапе не затрагивается.

## 5. ADR
После «ок» владельца пишет `architect`:
- **ADR 0007 «Текст статей: `django-prose-editor` + санитизация `nh3`»** (новые зависимости `django-prose-editor`, `nh3`). Контекст: F14, решение 2. Решение: HTML в `TextField`, редактор — виджет админки, белый список 6.3.6, санитизация при сохранении и при выводе, без изображений в тексте, без CDN. Последствия: смена редактора не меняет схему; запасной вариант — `textarea` + `linebreaks`; `|safe` для текста — только через фильтр `rich_text`.
- **ADR 0008 «Тема админки: итог оценки Unfold»** — после спайка (AC-44), заменяет 0005. Содержание зависит от отчёта.
- **Уточнение ADR 0003:** не-HTML ответы (`.ics`, RSS) и параметры Google-ссылки для `sr-latn` транслитерируются при генерации (`cyr_to_lat` в сервисе); `og:image:alt`/`article:tag` не выводятся.
- **Уточнение ADR 0006:** обложки `Event`/`Post` по тем же правилам (пути `events/`, `blog/`); общий модуль `apps/core/images.py`; `load_content` грузит модели `society`, `events`, `blog`, поля `photo`/`cover` в фикстурах пусты.

Правки `docs/ARCHITECTURE.md` (пишет `architect` после «ок»): §2 строки «Текст статей» (ADR 0007), «Календарь» (UTC, `METHOD:PUBLISH`); §3 — `apps/core/html.py`, `images.py`, `seo.py`, `dates.py`, `templatetags/core_tags.py`; §4 — `Event`, `Post`, `Tag` по 6.1 (уточнить «время в UTC, показ — Europe/Belgrade»); §5 — `sr-latn` для `.ics`/RSS; §8 — сценарии 2–4 по 6.9; §9 — `SITE_URL`, `SITE_ALLOW_INDEXING`; §10 — ADR 0007, 0008.

## 6. Модель данных и поток

### 6.1 Модели
Общее: `verbose_name`/`help_text` — `gettext_lazy`, msgid английские; переводимые (**П**) — через `translation.py`, `_sr` обязательно как исходное поле, `_en` — необязательно (фолбэк `sr`). Метки выборов — точки стыка. По одной миграции `0001_initial` на приложение, только схема.

**`apps.events.Event`** (`verbose_name = _("Event")`; приложение `verbose_name = _("Events")`)
| Поле | Тип | Примечание |
|---|---|---|
| `title` П | `CharField(200)` | |
| `slug` | `SlugField(120, unique=True, blank=True)` | автозаполнение 6.3.5 |
| `kind` | `CharField(20, choices=Kind)` | `COURSE="course" "Course"`, `LECTURE="lecture" "Lecture"`, `OBSERVATION="observation" "Observation"`, `WEEKEND="weekend" "Astronomy weekend"`, `ASSEMBLY="assembly" "General assembly"`, `OTHER="other" "Other"` |
| `status` | `CharField(20, choices=Status, default="draft")` | `DRAFT="draft" "Draft"`, `PUBLISHED="published" "Published"`, `CANCELLED="cancelled" "Cancelled"` |
| `starts_at`, `ends_at` | `DateTimeField` | обязательные, UTC в БД; ограничение `events_event_ends_after_starts`: `ends_at > starts_at` |
| `location` П | `CharField(200, blank=True)` | пусто → `SiteSettings.address` (6.3.4) |
| `price_rsd` | `PositiveIntegerField(null=True, blank=True)` | `None` — не показывать, 0 — «бесплатно» |
| `price_note` П | `CharField(200, blank=True)` | |
| `registration_url` | `URLField(blank=True)` | валидатор — схемы только `http`, `https` |
| `summary` П | `CharField(300, blank=True)` | анонс: карточка, `description`, `.ics`, Google |
| `description` П | `TextField(blank=True)` | HTML, санитизация 6.3.6 |
| `cover` | `ImageField(upload_to=event_cover_path, blank=True, width_field="cover_width", height_field="cover_height")` | валидаторы ADR 0006 |
| `cover_width`, `cover_height` | `PositiveIntegerField(null=True, editable=False)` | |
| `cover_alt` П | `CharField(200, blank=True)` | |
| `uid` | `UUIDField(default=uuid4, unique=True, editable=False)` | UID `.ics` |
| `sequence` | `PositiveIntegerField(default=0, editable=False)` | AC-13 |
| `created_at` / `updated_at` | `DateTimeField(auto_now_add)` / `(auto_now)` | |

`Meta.ordering = ["starts_at", "pk"]`; индекс `events_event_status_start_idx` (`status`, `starts_at`). `__str__` → `title`. `get_absolute_url()` → `events:detail`. Свойства: `when_label` (= `format_event_when`), `summary_text` (6.3.7), `is_upcoming` (`ends_at > timezone.now()`), `shows_calendar_links` (`status == published and is_upcoming`). `save()`: санитизация `description_*`, автослаг, `sequence`, обложка (как `Person.save`). `event_cover_path(instance, filename)` → `events/<uuid4 hex>.<ext>`. Сигнал `post_delete` удаляет обложку.

**`apps.blog.Tag`** — `name` П `CharField(60)`; `slug` `SlugField(60, unique=True, blank=True)` (6.3.5). `ordering = ["slug"]`; `__str__` → `name`; `get_absolute_url()` → `blog:tag`.

**`apps.blog.Post`** (`verbose_name = _("Post")`; приложение — `_("Blog")`)
| Поле | Тип | Примечание |
|---|---|---|
| `title` П | `CharField(200)` | |
| `slug` | `SlugField(120, unique=True, blank=True)` | 6.3.5 |
| `kind` | `CharField(10, choices=Kind, default="news")` | `NEWS="news" "News"`, `BLOG="blog" "Blog"` |
| `status` | `CharField(20, choices=Status, default="draft")` | `DRAFT`, `PUBLISHED` (значения и метки как у `Event`) |
| `published_at` | `DateTimeField(default=timezone.now)` | будущее — не видно |
| `author_name` П | `CharField(120, blank=True)` | |
| `excerpt` П | `CharField(300, blank=True)` | анонс |
| `body` П | `TextField` | HTML, 6.3.6; `body_sr` обязателен |
| `cover`, `cover_width`, `cover_height`, `cover_alt` П | как у `Event` | `post_cover_path` → `blog/<uuid4 hex>.<ext>` |
| `tags` | `ManyToManyField(Tag, blank=True, related_name="posts")` | |
| `created_at` / `updated_at` | как у `Event` | |

`Meta.ordering = ["-published_at", "-pk"]`; индекс `blog_post_status_pub_idx` (`status`, `published_at`). Свойства: `excerpt_text` (6.3.7), `is_visible` (6.3.1). `get_absolute_url()` → `blog:detail`.

**Общие модули `apps/core/`** (точки стыка): `html.py` — `ALLOWED_TAGS`, `ALLOWED_ATTRIBUTES`, `ALLOWED_URL_SCHEMES`, `sanitize_html(html: str) -> str`, `plain_text(html: str) -> str`; `images.py` — перенос из `apps/society/images.py` (`validate_photo_image`, `strip_image_metadata`, `sanitize_photo_upload`, `stored_photo_name`, `delete_file_after_commit`; `society` импортирует отсюда, поведение этапа 2 не меняется); `dates.py` — `format_long_date(day: date) -> str`, месяцы `pgettext_lazy("month", "January")` … `"December"`; `seo.py` — `absolute_url(request, path) -> str`, `canonical_path(request) -> str`, `jsonld_payload(data: dict) -> SafeString`; `templatetags/core_tags.py` — фильтр `rich_text` (`mark_safe(sanitize_html(value))`). Названия дней недели — метки `apps.society.models.Weekday` (переводы уже есть).

### 6.2 Админка (штатные классы, `TabbedTranslationAdmin`, без своих шаблонов)
| Модель | `list_display` | `list_filter` | `search_fields` | Прочее |
|---|---|---|---|---|
| `Event` | `title`, `kind`, `starts_at`, `status`, `has_cover` (boolean) | `kind`, `status` | `title_sr`, `title_en`, `slug` | `date_hierarchy="starts_at"`; `readonly_fields`: `uid`, `sequence`, `created_at`, `updated_at`; виджет редактора на `description_*` |
| `Post` | `title`, `kind`, `status`, `published_at`, `is_visible` (boolean), `author_name` | `kind`, `status`, `tags` | `title_sr`, `title_en`, `slug` | `date_hierarchy="published_at"`; `autocomplete_fields=["tags"]`; виджет редактора на `body_*` |
| `Tag` | `name`, `slug`, `post_count` | — | `name_sr`, `name_en` | |

Порядок полей `Event`: `title`, `slug`, `kind`, `status`, `starts_at`, `ends_at`, `location`, `price_rsd`, `price_note`, `registration_url`, `summary`, `description`, `cover`, `cover_alt`. `help_text` у `slug`: «оставьте пустым — заполнится из названия»; у `ends_at`: «если неизвестно — примерное окончание». Ввод `starts_at`/`ends_at` — местное время Белграда (`TIME_ZONE`), `#id_starts_at_0` (дата), `#id_starts_at_1` (время).

### 6.3 Правила предметной области
Сейчас — `timezone.now()`; показ — Europe/Belgrade; тире в интервалах времени — `–` (U+2013) без пробелов, между датами — ` – ` с пробелами.

**6.3.1 Видимость** (`apps.events.services.upcoming_events(now)`, `past_events(now)`; `apps.blog.services.visible_posts(now)`). Видимые события — `status in (published, cancelled)`; ближайшие — `ends_at > now`, по `starts_at`, `pk`; прошедшие — `ends_at ≤ now`, по `-starts_at`, `-pk`. Видимые записи — `status == published and published_at ≤ now`, по `-published_at`, `-pk`. `NOW` = 2026-11-20 12:00 (Белград):
| # | Модель | `status` | начало / `published_at` | конец | ближайшие | прошедшие / видна |
|---|---|---|---|---|---|---|
| E1 | Event | published | 11-20 19:00 | 11-20 21:00 | да (2-е) | нет |
| E2 | Event | published | 11-20 10:00 | 11-20 12:00 (= `NOW`) | нет | да (1-е) |
| E3 | Event | published | 11-20 10:00 | 11-20 12:01 | да (1-е, идёт) | нет |
| E4 | Event | published | 11-19 19:00 | 11-19 21:00 | нет | да (2-е) |
| E5 | Event | cancelled | 11-27 19:00 | 11-27 21:00 | да (3-е) | нет |
| E6 | Event | draft | 11-27 19:00 | 11-27 21:00 | нет | нет |
| P1 | Post | published | 11-20 12:00 (= `NOW`) | — | — | видна (1-я) |
| P2 | Post | published | 11-20 12:01 | — | — | нет |
| P3 | Post | published | 2026-01-01 10:00 | — | — | видна (2-я) |
| P4 | Post | draft | 2026-01-01 10:00 | — | — | нет |

**6.3.2 `format_event_when(starts_at, ends_at)`, `format_long_date(day)`** (`apps/events/formatting.py`, `apps/core/dates.py`). Один местный день → `«<День>, <дата>, ЧЧ:ММ–ЧЧ:ММ»` (день недели с заглавной); разные местные дни → `«<дата>, ЧЧ:ММ – <дата>, ЧЧ:ММ»`. Дата: `sr` «28. новембар 2026», `en` «28 November 2026» (год всегда).
| начало (Белград) | конец | `sr` | `en` |
|---|---|---|---|
| 2026-11-28 19:00 | 2026-11-28 21:00 | Субота, 28. новембар 2026, 19:00–21:00 | Saturday, 28 November 2026, 19:00–21:00 |
| 2026-11-27 18:00 | 2026-11-29 14:00 | 27. новембар 2026, 18:00 – 29. новембар 2026, 14:00 | 27 November 2026, 18:00 – 29 November 2026, 14:00 |
| 2026-10-24 22:00 | 2026-10-25 04:00 | 24. октобар 2026, 22:00 – 25. октобар 2026, 04:00 | 24 October 2026, 22:00 – 25 October 2026, 04:00 |
| 2027-03-28 19:00 | 2027-03-28 21:00 | Недеља, 28. март 2027, 19:00–21:00 | Sunday, 28 March 2027, 19:00–21:00 |
| `format_long_date(2026-11-20)` | | 20. новембар 2026 | 20 November 2026 |

msgid: `"%(day)s %(month)s %(year)s"` (`sr`: `"%(day)s. %(month)s %(year)s"`); месяцы `sr` в именительном падеже строчными (јануар … децембар).

**6.3.3 `ics_utc(dt) -> str`** (`apps/events/calendar.py`) — `ГГГГММДДTЧЧММССZ`:
| местное (Белград) | UTC | почему |
|---|---|---|
| 2026-03-28 19:00 | 20260328T180000Z | до перехода, UTC+1 |
| 2026-03-29 19:00 | 20260329T170000Z | летнее, UTC+2 |
| 2026-10-24 19:00 | 20261024T170000Z | ещё летнее |
| 2026-10-25 19:00 | 20261025T180000Z | зимнее |
| 2026-10-24 22:00 → 2026-10-25 04:00 | 20261024T200000Z → 20261025T030000Z | интервал через переход: 7 ч |
| 2027-03-27 19:00 | 20270327T180000Z | |
| 2027-03-28 19:00 | 20270328T170000Z | день перехода |
| 2027-10-30 19:00 | 20271030T170000Z | |
| 2027-10-31 19:00 | 20271031T180000Z | день перехода |
Ввод в админке `2026-03-29 02:30` (не существует) и `2026-10-25 02:30` (дважды) → ошибка формы (AC-16).

**6.3.4 Эталонное событие и Google-ссылка.** Событие: `title_sr` «Предавање: Марс», `title_en` «Lecture: Mars», `slug` `predavanje-mars-2027-03-28`, `kind=lecture`, `status=published`, 2027-03-28 19:00–21:00 Белград, `location_sr` «Опсерваторија, Калемегдан», `location_en` «Observatory, Kalemegdan», `summary_en` «Public lecture», `price_rsd=200`, `uid` фиксирован в тесте. Текст деталей (`event_details_text`): `summary_text` + `"\n\n"` + адрес страницы события; если `summary_text` пуст — только адрес. Место: `location` или `SiteSettings.address`.
`google_calendar_url(event, *, language, event_url) -> str`: база `https://calendar.google.com/calendar/render?`, параметры по порядку `action=TEMPLATE`, `text` (название; для `cancelled` ссылка не выводится), `dates=<ics_utc(начало)>/<ics_utc(конец)>`, `details`, `location`, `ctz=Europe/Belgrade`; кодирование `urlencode(params, quote_via=quote, safe="/")`. Эталон (`language="en"`, `event_url="http://testserver/en/dogadjaji/predavanje-mars-2027-03-28/"`):
`https://calendar.google.com/calendar/render?action=TEMPLATE&text=Lecture%3A%20Mars&dates=20270328T170000Z/20270328T190000Z&details=Public%20lecture%0A%0Ahttp%3A//testserver/en/dogadjaji/predavanje-mars-2027-03-28/&location=Observatory%2C%20Kalemegdan&ctz=Europe/Belgrade`
Формат параметров Google (`action=TEMPLATE`, `dates`, `ctz`) — по памяти, **не проверено**; подтверждается AC-43.

**6.3.5 Слаги** (`apps.core.transliteration.slugify_sr`; при пустом `slug` в `save()`; при занятости — суффикс `-2`, `-3`, …; основа обрезается до 100 символов без висящего `-`; пустая основа → `event` / `post` / `tag`):
| Модель | вход | занято | `slug` |
|---|---|---|---|
| Event | «Предавање: Марс», 2027-03-28 19:00 | — | `predavanje-mars-2027-03-28` |
| Event | то же | `predavanje-mars-2027-03-28` | `predavanje-mars-2027-03-28-2` |
| Event | «43. Београдски астрономски викенд», 2026-10-23 18:00 | — | `43-beogradski-astronomski-vikend-2026-10-23` |
| Event | «!!!», 2026-12-01 | — | `event-2026-12-01` |
| Event | вручную `arhiva` | — | ошибка формы `slug` (зарезервировано) |
| Post | «Ђачка школа» | — | `djacka-skola` |
| Post | «Ђачка школа» | `djacka-skola` | `djacka-skola-2` |
| Tag | «Марс» | — | `mars` |
Дата в слаге события — местная (Белград) дата начала: событие 2026-03-29 00:30 Белград (= 2026-03-28 23:30Z) → `…-2026-03-29`.

**6.3.6 `sanitize_html`** (`nh3`): теги `p`, `br`, `strong`, `em`, `a`, `ul`, `ol`, `li`, `h2`, `h3`, `blockquote`; атрибуты — только `a[href]`; схемы — `http`, `https`, `mailto`, `tel`, относительные адреса разрешены; `link_rel = "noopener noreferrer"`; содержимое `script`, `style` удаляется; запрещённый тег убирается, текст остаётся.
| вход | результат (по смыслу) |
|---|---|
| `<p>Текст <strong>јак</strong> и <em>нагнут</em></p>` | без изменений |
| `<script>alert(1)</script><p>x</p>` | `<p>x</p>` |
| `<style>p{}</style><p>x</p>` | `<p>x</p>` |
| `<p onclick="x()" style="color:red" class="c">a</p>` | `<p>a</p>` |
| `<a href="javascript:alert(1)">x</a>` | `<a>` без `href`, текст «x», `rel="noopener noreferrer"` |
| `<a href="https://example.org" target="_blank">x</a>` | `href` сохранён, `target` нет, `rel="noopener noreferrer"` |
| `<a href="mailto:adrb@adrb.org">m</a>`, `<a href="/sr/cene/">c</a>` | `href` сохранены, `rel` добавлен |
| `<img src="x" onerror="alert(1)">` | пусто |
| `<h1>Наслов</h1><h2>Део</h2>` | `Наслов<h2>Део</h2>` |
| `<iframe src="https://example.org"></iframe>` | пусто |
| `<ul><li>а</li></ul><blockquote>ц</blockquote>` | без изменений |
Точный порядок атрибутов в выходе `nh3` — **не проверено**: тесты сравнивают разбором.

**6.3.7 Текст без разметки**
| функция | вход | результат |
|---|---|---|
| `plain_text` | `<p>Први</p><p>Други &amp; трећи</p>` | `Први Други & трећи` |
| `plain_text` | `a\x0bb\x00c` | `abc` (управляющие символы, кроме `\n`, `\t`, удаляются; пробелы схлопываются) |
| `Post.excerpt_text` | `excerpt` «Кратко» | `Кратко` |
| `Post.excerpt_text` | `excerpt` пуст, `body` — 250 букв «а» в `<p>` | `Truncator(plain_text(body)).chars(200)` → 199 «а» + `…` |
| `Event.summary_text` | `summary` пуст, `description` `<p>Опис</p>` | `Опис` (тот же предел 200) |
`meta description` страниц событий и записей — `summary_text`/`excerpt_text`, обрезанные до 160 символов тем же способом.

### 6.4 `.ics` (`apps/events/calendar.py`)
`ics_calendar(events: Iterable[Event], *, language: str, event_url: Callable[[Event], str], calendar_name: str | None = None) -> bytes`, `ics_uid(event) -> str` (`f"{event.uid}@adrb.org"`, константа `ICS_UID_DOMAIN = "adrb.org"`). `VCALENDAR`: `VERSION:2.0`, `PRODID:-//ADRB//adrb-site//EN`, `CALSCALE:GREGORIAN`, `METHOD:PUBLISH`; при `calendar_name` — `X-WR-CALNAME`, `X-WR-TIMEZONE:Europe/Belgrade`. `VEVENT`: `UID`, `DTSTAMP` (сейчас, UTC), `DTSTART`, `DTEND` (UTC `Z`), `SUMMARY` (у `cancelled` — msgid `"Cancelled: %(title)s"`, `sr` «Отказано: %(title)s»), `LOCATION`, `DESCRIPTION` (`event_details_text`), `URL`, `STATUS` (`CONFIRMED`/`CANCELLED`), `SEQUENCE`, `LAST-MODIFIED` (`updated_at`). В однострочных полях (`SUMMARY`, `LOCATION`) CR, LF и управляющие символы → пробел; экранирование `,` `;` `\` и переносов — библиотека `icalendar`. Ответы: `Content-Type: text/calendar; charset=utf-8`; одно событие — `attachment; filename="<slug>.ics"`; подписка — `attachment; filename="adrb-events.ics"`, `calendar_name` = msgid `"ADRB events"` (`sr` «АДРБ — догађаји»), события 6.3.1 со `starts_at ≥ now − 365 дней`.

### 6.5 SEO
- Контекст-процессор `apps.core.context_processors.site` дополнительно отдаёт `canonical_url` (абсолютный адрес текущего пути; из query остаётся только `page` ≥ 2) и `alternate_links` (`[{code, url}]` для `sr`, `sr-latn`, `en`; `x-default` = `sr`; то же правило query). `site_jsonld` — через `jsonld_payload` и `absolute_url`.
- `base.html` (`frontend-dev`): `<link rel="canonical">`, `og:url` = `canonical_url`; блоки `og_type` (по умолчанию `website`), `og_image` (пусто); `hreflang` из `alternate_links`; `<link rel="alternate" type="application/rss+xml" title="…" href="{% url 'blog:rss' %}">` (абсолютный); `{% if page_jsonld %}<script type="application/ld+json">{{ page_jsonld }}</script>{% endif %}`; `og:image` — `og_image_url` + `og:image:width`/`height`.
- JSON-LD `Event`: `@context`, `@type: Event`, `name`, `description` (`summary_text`), `startDate`/`endDate` (ISO 8601 со смещением Белграда), `eventStatus`, `eventAttendanceMode: https://schema.org/OfflineEventAttendanceMode`, `location` `{"@type":"Place","name": <место>,"address": <место>}`, `organizer` `{"@type":"Organization","name": society_name,"url": <главная>}`, `offers` (6.3.4, AC-29), `isAccessibleForFree` при 0, `image` (абсолютный адрес обложки), `url`.
- JSON-LD записи: `@type`, `headline` (название), `description` (`excerpt_text`), `datePublished`, `dateModified`, `author`, `publisher` (`Organization` как выше), `inLanguage`, `image`, `url`, `mainEntityOfPage` = `url`.
- `robots.txt` — view `apps.core.views.robots_txt`, вне `i18n_patterns`, тексты AC-32. `sitemap.xml` — `django.contrib.sitemaps.views.sitemap`, вне `i18n_patterns`, разделы: `static` (URL-имена `home`, `society:*`, `events:list`, `events:archive`, `blog:list`), `events` (видимые), `posts` (видимые); `lastmod` — `updated_at`.
- Настройки (`config/settings/base.py`): `SITE_URL = env("SITE_URL", default="")`, `SITE_ALLOW_INDEXING = env.bool("SITE_ALLOW_INDEXING", default=False)`; `INSTALLED_APPS` + `django.contrib.sitemaps`, `apps.events`, `apps.blog`, пакет редактора.

### 6.6 URL, views, шаблоны, контекст
`apps/events/urls.py` (`app_name = "events"`), `apps/blog/urls.py` (`app_name = "blog"`); в `config/urls.py` — `include` внутри `i18n_patterns`; `path("robots.txt", …, name="robots_txt")`, `path("sitemap.xml", …, name="sitemap")` — вне.

| Путь (`<lang>`) | URL-имя | шаблон | контекст view | `<title>` (msgid) |
|---|---|---|---|---|
| `/<lang>/dogadjaji/` | `events:list` | `events/list.html` | `events`, `kinds`, `current_kind`, `calendar_feed_url`, `calendar_webcal_url` | `Events` |
| `/<lang>/dogadjaji/arhiva/` | `events:archive` | `events/archive.html` | `page_obj`, `events`, `kinds`, `current_kind` | `Past events` |
| `/<lang>/dogadjaji/<slug>/` | `events:detail` | `events/detail.html` | `event`, `event_location`, `google_calendar_url` (`""`, если не `shows_calendar_links`), `ics_url` (то же), `page_jsonld`, `og_image_url`, `meta_description` | название события |
| `/<lang>/dogadjaji/<slug>.ics` | `events:event_ics` | — | — | — |
| `/<lang>/dogadjaji.ics` | `events:calendar` | — | — | — |
| `/<lang>/blog/` | `blog:list` | `blog/list.html` | `page_obj`, `posts`, `tags` | `Blog` |
| `/<lang>/blog/tag/<slug>/` | `blog:tag` | `blog/tag.html` | `tag`, `page_obj`, `posts` | `Tag: %(name)s` |
| `/<lang>/blog/<slug>/` | `blog:detail` | `blog/detail.html` | `post`, `page_jsonld`, `og_image_url`, `meta_description` | название записи |
| `/<lang>/blog/rss.xml` | `blog:rss` | — (`Feed`) | — | — |

`<title>` — `«<страница> — {{ site_settings.society_name }}»`. `kinds` — список `{value, label, url, is_current}` (первый — «Сви» / «All», `value=""`). Пагинация: события-архив — 20, блог и тег — 10; `page` не число, < 1 или > числа страниц → `404`; пустой список — страница 1 существует. Partials: `events/_event_card.html` (контекст `event`), `blog/_post_card.html` (`post`), `components/pagination.html` (`page_obj`). `event_location` = `event.location` или `site_settings.address`; в карточках — `{{ event.location|default:site_settings.address }}`.

**Inclusion tags:** `apps/events/templatetags/events_tags.py` — `{% upcoming_events_block %}` → `events/_home_events.html`, контекст `events` (до 3), `events_url`, `archive_url`; `apps/blog/templatetags/blog_tags.py` — `{% latest_posts_block %}` → `blog/_home_posts.html`, контекст `posts` (до 3), `blog_url`.

**Меню** (`components/site_header.html`), по порядку: `home` «Home», `events:list` «Events», `blog:list` «Blog», `society:schedule`, `society:prices`, `society:telescopes`, `society:about`, `society:contact`.

**Пустые состояния (msgid):** `events-empty` — `"No upcoming events are scheduled yet."` + ссылка на архив; `events-archive-empty` — `"There are no past events yet."`; `posts-empty` — `"There are no posts yet."`; `home-events-empty` — как `events-empty`; `home-posts-empty` — `"There are no posts yet."`.

Метки: «Отказано»/«Cancelled» (`event-cancelled`); кнопки «Додај у Google календар» / «Add to Google Calendar», «Преузми за Apple и Outlook (.ics)» / «Download for Apple and Outlook (.ics)», «Претплатите се на календар» / «Subscribe to the calendar»; цена — `format_rsd` + `price_note`; «Пријава» / «Registration». Тексты — `frontend-dev` (msgid английские), перевод — `content-editor`.

### 6.7 `data-testid`
- шапка: `nav-events`, `nav-blog` (+ шесть существующих);
- корни: `page-events`, `page-events-archive`, `page-event`, `page-blog`, `page-tag`, `page-post`;
- события: `event-card` (атрибуты `data-kind`, `data-status`), `event-filter` (навигация), `event-filter-all`, `event-filter-<kind>`, `events-empty`, `events-archive-link`, `events-archive-empty`, `calendar-subscribe` (ссылка `webcal://`), `calendar-download` (ссылка `https://…/dogadjaji.ics`);
- карточка события: `event-when`, `event-location`, `event-price`, `event-registration`, `event-description`, `event-cancelled`, `event-google-link`, `event-ics-link`, `event-cover`;
- блог: `post-card` (`data-kind`), `post-date`, `posts-empty`, `tag-list`, `tag-link`, `rss-link`, `post-meta`, `post-body`, `post-tags`, `post-cover`;
- пагинация: `pagination`, `page-prev`, `page-next`;
- главная: `home-events`, `home-events-empty`, `home-posts`, `home-posts-empty`.
Существующие `data-testid` не меняются.

### 6.8 `load_content` и `content/`
`ALLOWED_MODELS` += `events.event`, `blog.post`, `blog.tag`; запрет непустого `cover` (как `photo`); `CONTENT_FIXTURES = ("founders", "telescopes", "prices", "schedule", "events", "blog")` — на БД с контентом этапа 2 запускать `load_content events blog`. `content/events.json` — `events.event`; `content/blog.json` — `blog.tag`, затем `blog.post` (`tags` — список pk). Явные `pk` с 1, переводимые поля тройкой (`title` = `title_sr`, `title_en`), явные `slug` (6.3.5), `uid` (UUID4 строкой), `created_at`, `updated_at`, `published_at`, `starts_at`, `ends_at` — ISO 8601 в UTC (`"2026-10-23T16:00:00Z"`); `sequence` 0; `cover` `""`; `status` — `published` или `cancelled`; HTML тел — только теги 6.3.6. `published_at` — `date_gmt` записи WordPress.

### 6.9 e2e-сценарии (текст для `ARCHITECTURE.md` §8)
- **2.** «Посетитель открывает событие → скачивает `.ics` и видит ссылку «Додај у Google календар».» Шаги: ORM-фикстура — опубликованное событие `title_sr` «Предавање: Марс», `title_en` «Lecture: Mars», начало — 19:00 по Белграду через 7 дней от реального сегодня (e2e время не фиксирует), конец — 21:00. `/sr/` → `home-events` → клик по карточке → `page-event`; `event-google-link` видна, `href` начинается с `https://calendar.google.com/calendar/render?action=TEMPLATE`, параметр `dates` = UTC начала/конца, вычисленные через `zoneinfo` (клик по ссылке не выполняется — тест без внешней сети); `event-ics-link` → `expect_download`: имя `<slug>.ics`, содержимое — `BEGIN:VCALENDAR`, `SUMMARY:Предавање: Марс`, тот же `DTSTART`. На `/en/` — `SUMMARY:Lecture: Mars`.
- **3.** «Переключение языка `sr` → `sr-latn` → `en` на одной и той же странице.» Дополнить существующие тесты (главная, «Телескопи») карточкой события и записи: адрес сохраняет слаг (`/sr-latn/dogadjaji/<slug>/`, `/en/…`), `lang` меняется, на `sr-latn` — «Predavanje: Mars» и нет кириллицы, на `en` — «Lecture: Mars».
- **4.** «Волонтёр в админке создаёт событие и новость → они появляются на сайте.» Вход суперпользователем (ORM). Событие: `title_sr`/`title_en` во вкладках, `kind` lecture, `status` published, `#id_starts_at_0/1`, `#id_ends_at_0/1` (через 7 дней, 19:00–21:00), текст в редакторе `description_sr`; сохранить → `/sr/dogadjaji/` и `/sr/` (`home-events`) содержат название, `/en/dogadjaji/` — английское. Новость: `kind` news, `status` published, `published_at` по умолчанию, текст с жирным (Ctrl+B) в `body_sr`, новый тег через автодополнение или заранее созданный ORM; сохранить → `/sr/blog/` `post-card` с названием, на карточке записи `post-body` содержит `<strong>`, `post-tags` — тег; `GET /sr/blog/rss.xml` (`page.request`) содержит название. Черновик (`status` draft) → на `/sr/blog/` его нет. Отдельный тест: создание события на 360×740.
Селектор поля редактора e2e-qa берёт из отчёта `backend-dev` (после подключения) — помощник `AdminChangeForm.fill_rich_text(field, language, text)`.

### 6.10 Поток
Волонтёр → админка → `Event`/`Post`/`Tag` (санитизация при сохранении) → сервисы `apps.events.services`/`apps.blog.services` → views и inclusion tags → страницы (санитизация при выводе), `.ics`, RSS, sitemap. Внешних источников, кэша и команд по расписанию нет; страницы не кэшируются. Начальные данные — `content/events.json`, `content/blog.json` → `load_content events blog`.

## 7. Задания ролям и общие имена
Порядок: «ок» владельца на спецификацию и раздел 9 → параллельно: `content-editor` (запросы к adrb.org, фикстуры), `designer`, `backend-dev` (шаг 0: `uv add nh3 icalendar django-prose-editor`, редактор во вкладках `sr`/`en` штатной админки, без внешних запросов; не вышло — стоп и отчёт тимлиду; вышло — сообщить селектор и класс виджета) + `qa-engineer` → `frontend-dev` (после макетов) + `e2e-qa` → `content-editor` (`/translations`) → `load_content events blog` на dev-БД → `/check` → `reviewer` + `security-reviewer` (публичная поверхность: пользовательский HTML, RSS, `.ics`, `robots.txt`, sitemap) → скриншоты → ручные проверки владельца (8.2) → коммит → спайк Unfold (ветка) → ADR 0008.

Параллельные прогоны pytest — разные `TEST_DB_NAME`: `backend-dev` — `test_adrb_backend`, `qa-engineer` — `test_adrb_qa`, `e2e-qa` — `test_adrb_e2e`, `/check` — по умолчанию.

| Роль | Задача | Файлы |
|---|---|---|
| designer | Макеты по 6.6–6.7: список событий (фильтр-ссылки, карточки с типом и «Отказано», блок подписки), архив (пагинация, пустое), карточка события (когда, где, цена, запись, две кнопки календаря; отменённое и прошедшее; с обложкой и без), блог (карточки с типом и датой, теги, RSS, пагинация, пустое; вариант страницы тега), запись (мета, типографика `h2`, `h3`, `p`, списки, цитата, ссылки; теги), главная (`home-events`, `home-posts`, пустые, `#soon` без событий и блога), меню из 8 пунктов. Светлая/тёмная, 360 px | `design/events.html`, `design/event.html`, `design/blog.html`, `design/post.html`, `design/home.html`, `design/README.md` |
| backend-dev | Приложения `events`, `blog` по 6.1–6.8: модели, миграции, `translation.py`, `admin.py`, `services.py`, `formatting.py`, `calendar.py`, `feeds.py`, `sitemaps.py`, `views.py`, `urls.py`, теги; `apps/core`: `html.py`, `images.py` (перенос из `society`), `dates.py`, `seo.py`, `templatetags/core_tags.py`, `context_processors.py` (`canonical_url`, `alternate_links`), `views.robots_txt`, `load_content`; `society` — импорт из `apps.core.images`; настройки, URL; зависимости `nh3`, `icalendar`, `django-prose-editor`; `.env.example`: `SITE_URL=`, `SITE_ALLOW_INDEXING=false`. Самопроверка — `TEST_DB_NAME=test_adrb_backend`. После коммита этапа — спайк Unfold в ветке `spike/unfold` (решение 3): отчёт по 6 критериям ADR 0005 со скриншотами 360/1280 форм `Event`, `Post`, списков; число упавших e2e админки | `apps/events/**`, `apps/blog/**`, `apps/core/html.py`, `apps/core/images.py`, `apps/core/dates.py`, `apps/core/seo.py`, `apps/core/templatetags/**`, `apps/core/context_processors.py`, `apps/core/views.py`, `apps/core/management/commands/load_content.py`, `apps/society/images.py`, `apps/society/models.py`, `config/settings/base.py`, `config/urls.py`, `pyproject.toml`, `uv.lock`, `.env.example` |
| qa-engineer | AC-1…AC-34: правила (unit), модели, админка, обложки, `load_content`, фикстуры `content/` (integration), страницы, `.ics`, RSS, SEO, sitemap, robots (views); фикстура `freeze_events_now`; фабрики. Разбор `.ics` — `icalendar`, RSS — `xml.etree`. Существующий тест меню (6 ссылок) — обновить до 8 | `tests/conftest.py`, `tests/events_factories.py`, `tests/blog_factories.py`, `tests/unit/test_html_sanitizer.py`, `tests/unit/test_event_rules.py`, `tests/unit/test_event_calendar.py`, `tests/integration/test_events_models.py`, `tests/integration/test_blog_models.py`, `tests/integration/test_events_blog_admin.py`, `tests/integration/test_load_content.py`, `tests/integration/test_content_fixtures.py`, `tests/views/test_events_pages.py`, `tests/views/test_events_calendar_views.py`, `tests/views/test_blog_pages.py`, `tests/views/test_blog_rss.py`, `tests/views/test_seo.py`, `tests/views/test_home.py`, `tests/views/test_society_pages.py` |
| frontend-dev | Шаблоны по 6.5–6.7 и макетам; `base.html` (canonical, og, `hreflang`, RSS, `page_jsonld`); меню; главная; CSS. Правила ADR 0003 (кнопки — `<button>`, без `|safe`; HTML текста — только `{{ …|rich_text }}`); `<time datetime>` со смещением; `<img>` обложки с `alt="{{ cover_alt }}"`, `width`/`height`, `loading="lazy"` | `templates/base.html`, `templates/home.html`, `templates/components/site_header.html`, `templates/components/pagination.html`, `templates/events/list.html`, `archive.html`, `detail.html`, `_event_card.html`, `_home_events.html`, `templates/blog/list.html`, `tag.html`, `detail.html`, `_post_card.html`, `_home_posts.html`, `static/css/main.css` |
| e2e-qa | AC-36…AC-41: сценарии 2, 3, 4 (6.9), axe, 360 px, админка без внешних запросов с редактором. Данные — ORM | `e2e/pages/events_pages.py`, `e2e/pages/blog_pages.py`, `e2e/pages/admin_pages.py`, `e2e/test_event_calendar.py`, `e2e/test_events_blog_admin_to_site.py`, `e2e/test_language_switch.py`, `e2e/test_accessibility.py`, `e2e/test_mobile_layout.py`, `e2e/test_admin_offline.py`, `e2e/conftest.py` |
| content-editor | (1) `/content-import events`, `blog` по разделу 9 и решению 23 → `content/events.json`, `content/blog.json` по 6.8, перевод в `_en`, README (AC-35); спорное и предположения (окончание +2 ч) — в вопросы. (2) `/translations`: строки этапа (типы, статусы, месяцы `msgctxt "month"`, кнопки, пустые состояния, `"%(day)s. %(month)s %(year)s"`, «Отказано: %(title)s», «АДРБ — догађаји») | `content/events.json`, `content/blog.json`, `content/README.md`, `locale/sr/LC_MESSAGES/django.po`/`.mo`, `locale/en/LC_MESSAGES/django.po`/`.mo` |
| tech-writer | README: `load_content events blog`, переменные `SITE_URL`, `SITE_ALLOW_INDEXING`, `.ics`/RSS-адреса | `README.md` |
| architect | После «ок»: ADR 0007, уточнения ADR 0003 и 0006, правки `ARCHITECTURE.md` (раздел 5); после спайка и решения владельца — ADR 0008, статус 0005 | `docs/adr/0003-*.md`, `docs/adr/0005-*.md`, `docs/adr/0006-*.md`, `docs/adr/0007-*.md`, `docs/adr/0008-*.md`, `docs/ARCHITECTURE.md` |
| тимлид | `PLAN.md` (отметки, журнал), `CONTENT.md` — вопросы к обществу из переноса; скилл `/content-import` — `load_content events blog`; AC-35, AC-44…AC-46; передать владельцу шаги 8.2 | `docs/PLAN.md`, `docs/CONTENT.md`, `.claude/skills/content-import/SKILL.md` |
| data-engineer, devops | не участвуют (внешних источников данных нет; Dockerfile и Caddy не меняются: зависимости ставит `uv sync`, `.ics` и RSS отдаёт Django) | — |

**Общие имена на стыке** (все — раздел 6):
- приложения `apps.events`, `apps.blog`; модели `Event`, `Post`, `Tag`; перечисления `Event.Kind`, `Event.Status`, `Post.Kind`, `Post.Status` и значения 6.1; поля 6.1; ограничение `events_event_ends_after_starts`; индексы `events_event_status_start_idx`, `blog_post_status_pub_idx`; `event_cover_path`, `post_cover_path`; свойства `when_label`, `summary_text`, `is_upcoming`, `shows_calendar_links`, `excerpt_text`, `is_visible`;
- `apps.events.services`: `upcoming_events(now)`, `past_events(now)`; `apps.events.formatting.format_event_when`; `apps.events.calendar`: `ics_utc`, `ics_uid`, `ICS_UID_DOMAIN`, `ics_calendar`, `google_calendar_url`, `event_details_text`; `apps.blog.services.visible_posts(now)`; `apps.blog.feeds.LatestPostsFeed`;
- `apps.core.html`: `sanitize_html`, `plain_text`, `ALLOWED_TAGS`, `ALLOWED_ATTRIBUTES`, `ALLOWED_URL_SCHEMES`; `apps.core.dates.format_long_date`; `apps.core.seo`: `absolute_url`, `canonical_path`, `jsonld_payload`; фильтр `rich_text` (`{% load core_tags %}`); `apps.core.images` (5 функций 6.1);
- URL-имена 6.6, `robots_txt`, `sitemap`; контекст 6.6 и `canonical_url`, `alternate_links`, `page_jsonld`, `og_image_url`, `meta_description`; теги `upcoming_events_block`, `latest_posts_block`; шаблоны 6.6;
- `data-testid` — 6.7; селекторы админки `#id_<поле>`, `#id_starts_at_0/1`; селектор редактора — из отчёта `backend-dev`;
- настройки `SITE_URL`, `SITE_ALLOW_INDEXING`; `load_content events blog`, `CONTENT_FIXTURES`, `ALLOWED_MODELS`; файлы `content/events.json`, `content/blog.json`; фикстура тестов `freeze_events_now`.

## 8. Проверка и бюджет
### 8.1 Сборка и глазами
- `/check` полностью; `/translations`.
- После `load_content events blog` на dev-БД — встроенный браузер (`http://localhost:8100`): восемь страниц (главная, события, архив, событие обычное, событие отменённое, блог, запись, тег) × `sr` светлая × 360/1280 — 16; × `sr-latn` и `en`, светлая, 1280 — 16; × `sr` тёмная 360 — 8; админка: формы `Event` и `Post` на 360 и 1280 — 4. Итого 44 (AC-46). Плюс открыть `/sr-latn/blog/rss.xml`, `/sr/dogadjaji.ics`, `/sitemap.xml`, `/robots.txt` — текстом.

### 8.2 Ручная проверка владельца (AC-42, AC-43)
Подготовка (тимлид): в dev-админке — событие A «Предавање: Марс» 2027-03-28 19:00–21:00 (день перехода на летнее), событие B 2026-12-05 19:00–21:00 с местом «Планетаријум, Калемегдан», событие C — как B, затем `status` → `cancelled`. Скачать `/sr/dogadjaji/<slug>.ics` для A, B, C, `/sr-latn/…` для B и `/sr/dogadjaji.ics`.
1. **Outlook** (Windows, классический или новый): открыть `.ics` A двойным щелчком → событие 28.03.2027 19:00–21:00 (пояс системы — Белград/CET), название и место верны; сохранить. То же для B. C → отметить, что показал клиент (отмена, предупреждение или обычное событие). Outlook на сайте (outlook.com): «Добавить календарь → Отправить из файла» → `dogadjaji.ics` → события на месте.
2. **Apple Calendar**: отправить `.ics` A и B себе письмом (вложение) → открыть на iPhone в «Почте» → «Добавить в календарь» → время 19:00–21:00 (телефон в поясе Белграда), латиница у файла `sr-latn`. На Mac, если есть, — открыть файл двойным щелчком. Подписка по `webcal://` с iPhone на dev-адрес невозможна (dev слушает `127.0.0.1`) — переносится на демо (этап 7).
3. **Google**: на карточке A нажать «Додај у Google календар» в браузере с входом в Google → форма нового события: 28.03.2027, 19:00–21:00 при поясе аккаунта «Центральноевропейское время» (или пересчёт в пояс аккаунта), название, описание со ссылкой, место; сохранить и проверить в календаре.
Результат — строкой в журнал этапа (`PLAN.md`): клиент, версия, что увидел.

### 8.3 Бюджет
`architect` — этот запуск (сопоставимо со спецификацией этапа 2: 152k токенов, +0–1% недельного лимита) и второй после «ок» (ADR 0007, уточнения 0003/0006, `ARCHITECTURE.md`; ~80k, ≤ 1%), третий — ADR 0008 после спайка (~30k). `data-engineer` не нужен. Основной расход этапа — `content-editor` (перевод записей; решение 23) и пары разработки. Оценки — не измерения; учёт — `/budget`.

## 9. Внешние запросы
Одно «ок» на весь список. Все — только чтение.

**adrb.org** (`content-editor` через `/content-import`; один поток, пауза ≥ 2 с; общий `User-Agent` `adrb-site-content-import`; исходники — во временной папке вне репозитория). `robots.txt` проверен 2026-11-21 (F10) — не запрашивается.
| # | Запрос | Сколько | Зачем |
|---|---|---|---|
| 1 | `GET https://adrb.org/wp-json/wp/v2/types?_fields=slug,name,rest_base` | 1 | есть ли тип записей для событий (плагин) |
| 2 | `GET https://adrb.org/wp-json/wp/v2/categories?per_page=100&_fields=id,name,slug,count` | 1 | категории «Вести», «Активности» |
| 3 | `GET https://adrb.org/wp-json/wp/v2/posts?per_page=100&after=2024-11-21T00:00:00&_fields=id,date,date_gmt,modified,slug,link,title,categories,tags` | 1 (+1 при `X-WP-TotalPages` = 2) | список записей за 24 мес. без текста — отбор по решению 23 |
| 4 | `GET https://adrb.org/wp-json/wp/v2/posts?include=<id,…>&per_page=100&_fields=id,date_gmt,modified,slug,link,title,excerpt,content,categories,tags` | 1–2 | тексты отобранных записей и событий |
| 5 | `GET https://adrb.org/wp-json/wp/v2/tags?include=<id,…>&_fields=id,name,slug` | 1 | имена тегов отобранных записей |
| 6 | если запрос 1 показал тип событий: `GET https://adrb.org/wp-json/wp/v2/<rest_base>?per_page=100&after=2024-11-21T00:00:00&_fields=…` | 0–2 | события плагина |
| 7 | `GET https://adrb.org/wp-json/wp/v2/pages?search=Активности&_fields=id,slug,link,title,content,modified` | 1 | страница «Активности» |
| 8 | `GET https://adrb.org/` (HTML) | 1 | блок событий на главной (виджеты в REST не видны) |
| 8а | если REST закрыт (`401`/`403`/`404`): HTML страниц «Вести», «Активности» и записей по ссылкам | вместо 1–7, до 10 | то же |
Итого — не больше 12. Изображения не запрашиваются (только список в README). Внешние ссылки из текстов не проверяются: список — на отдельное «ок».

**PyPI** (`backend-dev` в контейнере `web`): `uv add nh3 icalendar django-prose-editor` — индексы и колёса `pypi.org/simple/…`, `files.pythonhosted.org` для трёх пакетов и их зависимостей (по памяти: `django-js-asset` у редактора, `python-dateutil` и `tzdata` у `icalendar` — **не проверено**), 6–12 запросов; пересборка образа `docker compose -f docker-compose.dev.yml up -d --build` — ещё 3–6. Наличие колеса `nh3` для Python 3.13 / Linux и поддержка Django 6.1 редактором — **не проверено**: проверяет шаг 0.

**Спайк Unfold** (после коммита этапа, ветка `spike/unfold`): `uv add django-unfold` — 2–4 запроса к PyPI + пересборка 1–2.

**Документация:** по умолчанию не нужна — `backend-dev` читает README и исходники установленных пакетов в контейнере (`.venv/lib/python3.13/site-packages/…`). Если их не хватит — до 3 страниц `django-prose-editor.readthedocs.io` и до 3 страниц `unfoldadmin.com/docs` (настройка расширений редактора; интеграция Unfold с modeltranslation), с отчётом, какие открыты.

**Не нужны:** Mars API, GitHub (пуш — отдельное «ок»), сайты Google/Apple/Microsoft из кода и тестов (ручная проверка 8.2 — действия владельца).

## 10. Вопросы владельцу
1. **Редактор:** `django-prose-editor` + санитайзер `nh3`, без изображений в тексте, HTML в обычном `TextField` (ADR 0007). — Рекомендую да. Если редактор не встанет на Django 6.1 или во вкладки — запасной вариант: `textarea` + абзацы и автоссылки (без жирного, списков и заголовков); если хотите CKEditor 5 — лицензия GPL или коммерческая (F14), нужен отдельный разбор.
2. **Unfold:** спайк в отдельной ветке после коммита этапа (≤ 0,5 дня), отчёт по 6 критериям, итог — ADR 0008; при любом стоп-критерии — остаёмся на штатной теме. — Рекомендую да. Если «закрыть без спайка» — ADR 0008 «штатная тема на первую версию», запросов к PyPI для Unfold нет. Если «подключить сейчас» — +зависимость в этапе, e2e админки переписываются.
3. **Два приложения** `events` и `blog`. — Рекомендую да (как `ARCHITECTURE.md` §3). Если одно `news` — меняются имена в разделе 6, суть та же.
4. **Время события:** начало и конец обязательны, без «весь день» и повторов; многодневное — интервалом; неизвестное окончание при переносе — +2 ч с пометкой. — Рекомендую да. Если нужен «весь день» — флаг `is_all_day`, даты `VALUE=DATE` в `.ics` и Google, +AC. Если окончание необязательно — в календари уходит придуманная длительность.
5. **Статусы:** событие — черновик / опубликовано / отменено (отменённое видно с меткой); запись — черновик / опубликовано + дата публикации (будущая — скрыта). Предпросмотра черновиков нет. — Рекомендую да. Если нужен предпросмотр для вошедших волонтёров — +view-логика и `noindex`, +AC.
6. **Меню и адреса:** «Догађаји» (`/dogadjaji/`) и «Блог» (`/blog/`, вести и блог вместе с меткой типа), 8 пунктов. — Рекомендую да. Если пункт «Вести» (`/vesti/`) — меняются надпись и путь; если вести и блог раздельно — два списка и фильтр по типу.
7. **Типы событий:** курс, предавање, посматрање, астрономски викенд, скупштина, остало; «Сусрети» и «Школа» — `other` и `course`. — Рекомендую да. Если нужен отдельный тип «Сусрети» — одно значение выбора и перевод.
8. **`.ics`:** время в UTC без `VTIMEZONE`, `METHOD:PUBLISH`; подписка `/<lang>/dogadjaji.ics` за последние 365 дней и будущее. — Рекомендую да. Если нужен `TZID=Europe/Belgrade` в файле — `VTIMEZONE` от `icalendar`, проверка по версии библиотеки.
9. **Латиница вне HTML:** `.ics`, RSS и Google-ссылка на `/sr-latn/` — латиницей (уточнение ADR 0003). — Рекомендую да. Если нет — на `/sr-latn/` календарь и RSS будут на кириллице.
10. **SEO и индексация:** `SITE_URL` — необязательная переменная уже сейчас (иначе адрес из запроса); `robots.txt` запрещает индексацию, пока `SITE_ALLOW_INDEXING` не `true` (демо не конкурирует с adrb.org); `og:image` — только обложка. — Рекомендую да. Если индексацию демо разрешить — `robots.txt` открыт с первого дня, тексты дублируют adrb.org.
11. **Объём переноса:** события за 24 месяца, записи за 12 месяцев (не больше 20), полный перевод на английский. — Рекомендую да. Если записи за 24 месяца — больше перевода у `content-editor` (оценка — после запроса 3).
12. **Ручная проверка календарей** — вы, по шагам 8.2 (Outlook на Windows, iPhone через вложение письма, Google в браузере); подписка по URL — на демо (этап 7). — Рекомендую да. Если iPhone/Mac нет — Apple Calendar проверяется на демо или кем-то из общества; пункт «Готово, когда» остаётся открытым до проверки.
13. **Внешние запросы раздела 9** (до 12 к adrb.org, 9–18 к PyPI, до 6 страниц документации при необходимости, Unfold — 3–6 к PyPI) — одним «ок». — Если adrb.org не одобрен — `content/events.json`/`blog.json` из известных фактов `CONTENT.md` (5 событий без точных дат — их не будет), «перенос» не выполнен.
