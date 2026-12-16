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
| Админка | **Django admin** + тема **Unfold 0.110.x** (`django-unfold>=0.110.1,<0.111`, точная версия — в `uv.lock`; обновляется вместе с Django, с повторным инвентарём CSP §9); тема по системе с переключателем Unfold (светлая/тёмная); без своих шаблонов админки; переводимые модели — общий класс `TranslatedModelAdmin` (Unfold + `TabbedTranslationAdmin`), `User`/`Group` — на классах и формах Unfold; название «Администрација АДРБ» (`UNFOLD["SITE_TITLE"]`), свой CSS — через `UNFOLD["STYLES"]` (ADR 0008); группы прав волонтёров задаются кодом (`apps/core/groups.py`, синхронизация на `post_migrate` и `setup_groups`) — правки групп в админке откатываются при `migrate`; учётки волонтёров — `create_volunteer`, пароль не печатается (ввод через `getpass` или файл в `.local/`, исключённый из git и образа) | Готовая админка для волонтёров, мобильная вёрстка, тёмная тема |
| Изображения | `ImageField` + Pillow, файлы на томе media, без миниатюр (ADR 0006) | Фото людей и телескопов, обложки событий и записей |
| Переводы контента | `django-modeltranslation` | Поля `title_sr` / `title_en` с вкладками в админке |
| Текст статей | `django-prose-editor` (виджет формы админки, статика из пакета, без CDN) + санитайзер `nh3` (`apps.core.html.sanitize_html`, белый список); HTML в `TextField`, санитизация при сохранении и при выводе (фильтр `rich_text`); без изображений в тексте (ADR 0007) | Волонтёрам не нужен Markdown |
| Шаблоны | Django templates + **HTMX** (подгрузка виджетов). Фильтры списков — обычные ссылки с параметром (`?type=<kind>` у событий), работают без JS; HTMX можно добавить поверх позже без смены URL | Без сборки JS и без Node |
| Стили | Чистый CSS с custom properties, светлая и тёмная тема | Без сборщика; Tailwind — только через ADR |
| Фоновые обновления | management-команды по расписанию в контейнере `scheduler` (supercronic); в dev — только с профилем compose `scheduler` (ADR 0002, уточнение этапа 4) | Без Celery и Redis |
| Кэш | Внешние данные — таблицы в БД (`sky.ForecastSnapshot`/`ForecastPoint`, `core.SourceStatus`; ADR 0009). Кэша страниц нет: вердикт прогноза считается при запросе страницы; `CACHES` — LocMem | Страница читает только БД, вердикт не устаревает |
| HTTP-клиент | `httpx` + `tenacity`: таймауты, до 3 попыток на 500/502/503/504 и сетевые сбои, без редиректов, TLS проверяется всегда; у источников прогноза — предел тела 2 МБ (ADR 0009) | Таймауты, ретраи |
| Астрономия | **Skyfield** + `numpy` (этап 6, ADR 0011); эфемериды — выдержка JPL DE440s 2025-01-01 … 2051-01-01 в репозитории (`apps/sky/data/de440s-excerpt.bsp`, ≈ 2,9 МБ; путь — `SKYFIELD_EPHEMERIS_PATH`), ничего не скачивается ни при сборке, ни при работе; шкала времени — встроенная (`builtin=True`). Astropy не нужен | Луна, планеты, сумерки над Белградом |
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
  core/              SiteSettings, SourceStatus (состояние внешних
                     источников, ADR 0002/0009), UserProfile (роль
                     автора записей, Р4, ADR 0012), транслитерация,
                     middleware sr-latn,
                     команды load_content (режим --demo — примеры
                     из content/demo/; --update <имена> — обновить
                     поля из файла у существующих pk, фото не трогает,
                     с --demo не сочетается), load_demo_media
                     (демо-фото по манифесту content/demo/media.json:
                     --path, --remove, --check-manifest; работает
                     только при DEMO_CONTENT_ENABLED; логика —
                     demo_media.py; ADR 0017), setup_groups,
                     create_volunteer; licenses.py (PhotoLicense,
                     LICENSE_URLS, photo_attribution,
                     validate_photo_credit — ADR 0017);
                     groups.py (VOLUNTEER_GROUPS — группы прав
                     волонтёров «Уредник садржаја», «Управа»;
                     sync_volunteer_groups на post_migrate),
                     robots.txt (views.py);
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
                     (SiteSettings, User/Group на Unfold, инлайн
                     UserProfile в UserAdmin; SourceStatus —
                     только просмотр),
                     templatetags/core_tags.py (фильтр rich_text)     → backend-dev
  society/           история, люди, телескопы, цены, расписание;
                     services.py, templatetags/ (часы и цены),
                     views.py, urls.py (страницы раздела; в том числе society:visit_ics →
                     /<lang>/posmatranje.ics — .ics ближайшего вечера) → backend-dev
  events/            Event; services.py (ближайшие, архив),
                     formatting.py (format_event_when), calendar.py
                     (.ics, ссылка «в Google Календарь»), views.py,
                     urls.py, sitemaps.py,
                     templatetags/events_tags.py (блок на главной)   → backend-dev
  blog/              Post, Tag, ObservationPhoto (Р4, ADR 0012);
                     services.py (видимые записи, записи о наблюдениях
                     observation_posts / observation_posts_for_night,
                     post_author), feeds.py (RSS), views.py, urls.py
                     (blog:observations → /<lang>/blog/posmatranja/),
                     sitemaps.py, templatetags/blog_tags.py (блок на
                     главной, {% post_author %})                     → backend-dev
  sky/               прогноз для наблюдений (этап 4, ADR 0009), небо
                     над Белградом (этап 6, ADR 0011): models.py
                     (ForecastSnapshot, ForecastPoint, ForecastRecord,
                     SkyTonight, SkyPlanet, MoonPhase, Planet), admin.py
                     (всё — только просмотр),
                     sources/ (__init__.py — адреса сайтов источников и
                     лицензии; types.py — SourceForecast, NormalizedPoint;
                     http.py — общий HTTP-слой и ошибки Source*;
                     seventimer.py, open_meteo.py — единственное место,
                     где известен формат 7Timer и Open-Meteo),
                     verdict.py (evaluate, window_summary — чистые
                     функции), windows.py (Window, expected_hours,
                     expected_points), services.py (окно и дни
                     наблюдений, свежесть, store_snapshot, refresh_source,
                     forecast_overview, forecast_home — главная,
                     record_forecasts — архив),
                     astronomy.py (единственное место, где импортируются
                     Skyfield и numpy: load_ephemeris, sun_events,
                     moon_events, altaz, compute_night…; импортируется
                     лениво только из refresh_sky и тестов), night.py
                     (чистые правила неба: ночь, фаза, видимость, румбы,
                     пометка о Месеце, parse_night_date), tonight.py
                     (refresh_sky, запись ночей, sky_overview, sky_home,
                     night_view — данные страницы), archive.py
                     (night_archive — карточка ночи для записи о
                     наблюдении: небо и архив прогноза, только БД;
                     Р4, ADR 0012), moon_month.py (moon_lit_path,
                     moon_waxing, moon_month, next_phases — лунный
                     месяц из SkyTonight, без Skyfield; ADR 0016,
                     дополнение 2026-12-15), checks.py (sky.W001 — нет файла
                     эфемерид), data/ (de440s-excerpt.bsp, README.md —
                     происхождение, sha256, условия NAIF), formatting.py
                     (тексты причин, метки шкал, тексты неба), views.py,
                     urls.py (sky:forecast → /<lang>/prognoza/,
                     sky:tonight → /<lang>/nebo/),
                     templatetags/sky_tags.py ({% forecast_block %},
                     {% sky_block %} на главной),
                     management/commands/_refresh.py (общий код
                     команд), refresh_7timer.py, refresh_openmeteo.py,
                     refresh_sky.py                                  → backend-dev
  mars/              снимки марсоходов (этап 5, ADR 0010): models.py
                     (MarsPhoto, Rover), admin.py (только просмотр +
                     is_hidden), sources/ (mars_api.py — MarsApiClient,
                     photo_page_url, предел ответа, этап 1; images.py —
                     ImageDownloader, MarsImageError: скачивание с
                     MARS_IMAGE_HOSTS — единственное место, где известен
                     формат Mars API и хост картинок), selection.py
                     (camera_group, select_display, select_home,
                     download_candidates — чистые функции), previews.py
                     (make_preview — WebP ≤ 800 и ≤ 400 px без
                     метаданных; make_small_preview — WebP ≤ 400 px
                     из локального превью),
                     services.py (accept_photos, store_rover_photos,
                     refresh_mars, build_missing_small_previews,
                     rover_freshness, mars_overview,
                     mars_home), views.py, urls.py (mars:today →
                     /<lang>/mars/), templatetags/mars_tags.py
                     ({% mars_block %} на главной),
                     management/commands/refresh_mars.py             → backend-dev
templates/           все шаблоны                                     → frontend-dev
static/              CSS, JS (HTMX), иконки; css/admin.css — стили
                     админки поверх Unfold (вкладки modeltranslation,
                     редактор, тёмная тема html.dark, 360 px),
                     подключается UNFOLD["STYLES"]; не в static/admin/  → frontend-dev
locale/              переводы интерфейса (.po)                       → content-editor
content/             начальные данные с adrb.org (fixtures; грузит
                     load_content, только в пустые таблицы);
                     content/demo/ — демо-примеры «(пример)»,
                     load_content --demo: проверка занятых pk и slug
                     вместо пустых таблиц; content/demo/media.json —
                     манифест демо-фото, в git; content/demo/media/ —
                     файлы, не в git и не в образе, ADR 0017)        → content-editor
tests/               unit, integration, views, contract              → qa-engineer
e2e/                 Playwright: сквозные сценарии и доступность     → e2e-qa
design/              HTML-макеты                                     → designer
scripts/             утилиты (record_fixtures.py — qa-engineer)      → data-engineer
infra/, compose, .github/, Dockerfile                                → devops
docs/, CLAUDE.md, .claude/                                           → тимлид
```

Слои кода: view → сервис → модель/клиент. Формат чужих API знает только модуль-клиент источника (`apps/<app>/sources/`).

Демо-наполнение (ADR 0017, `docs/proposals/2026-12-15-demo-content.md` §6.3): настройка `DEMO_CONTENT_ENABLED` — env, булева, по умолчанию `false` (`config/settings/base.py`, `.env.example` с комментарием); dev-compose и демо-сервер — `true`, adrb.org (этап 8) — `false`. При `false` `load_demo_media` отказывает (`CommandError`), кроме `--check-manifest`. Порядок на демо: `load_content` → `load_content --demo` → `load_demo_media` → `refresh_sky`; снять демо-фото — `load_demo_media --remove`. Биографии в уже загруженную БД — `load_content --update founders`.

## 4. Модель данных

**Общество** (`society`). Поля, ограничения, админка и правила — `docs/proposals/stage-2.md` §6. У всех моделей — `order` (порядок вывода).
- `HistorySection` — история общества разделами: заголовок, текст (простой, абзацы), порядок. Правится в админке.
- `Person` — основатели, председники, руководство: имя, роль (`founder`, `president`, `board`; одна роль на запись), `year_from`/`year_to` (у основателя — годы жизни, у председника и управы — мандат), биография, фото.
- `Telescope` — название, тип (`refractor`, `reflector`, `catadioptric`, `other`), апертура и фокус (мм; светосила вычисляется), монтировка, год, где стоит (`observatory`, `portable`), доступен ли на публичных наблюдениях, описание, фото.
- `PriceItem` — тарифы: категория (`observatory`, `planetarium`, `groups`, `membership`), название, цена (целые RSD, 0 — бесплатно), единица («по особи», «група до 30»), примечание, действует с/по (включительно, оба необязательны; показываются только действующие на сегодня).
- `OpeningHours` — часы работы: объект (`observatory`, `planetarium`), дни недели (массив ISO 1–7, `Weekday`), открытие, закрытие (может быть пустым — «од 19:00»), сезон (`all`, `winter`, `summer`; лето — когда в Белграде действует летнее время), примечание.
- `Meeting` — регулярные встречи общества: название, периодичность (свободный переводимый текст), время, место, описание. Даты и `.ics` — не здесь, а у `Event`.

Часы и цены — единый источник: сервис `apps/society/services.py` и inclusion tags выводят одни и те же записи на главной, в подвале и на страницах «Цене», «Распоред», «Контакт».

Фото (`Person`, `Telescope`) — `ImageField`, ADR 0006. ICC-профиль загруженного фото сохраняется, только если ≤ 1 МиБ (`PHOTO_ICC_MAX_BYTES`) и заголовок корректен (`size`, `acsp`); иначе выбрасывается с WARNING, фото принимается (`apps/core/images.py::_safe_icc_profile`, этап 9, `stage-9-rest.md` Р6.1).

**Авторство фото** (ADR 0017, `docs/proposals/2026-12-15-demo-content.md` §6.1–6.2; миграции `society/0002_photo_credit`, `blog/0003_photo_credit`, `events/0002_cover_credit` — только `AddField`, обратимы). Поля не переводимые, все `blank=True`, ограничений и индексов БД нет — правила в `clean()` через `apps/core/licenses.py::validate_photo_credit`:
- `Person`, `Telescope`: `photo_credit` (`CharField(200)`), `photo_license` (`CharField(20)`, choices `PhotoLicense`: `cc0`, `pd`, `cc-by-2.0/3.0/4.0`, `cc-by-sa-2.0/3.0/4.0`, `adrb`), `photo_source_url` (`URLField(500)`); свойство `photo_attribution` → `PhotoAttribution | None`.
- `blog.Post`, `events.Event`: `cover_credit`, `cover_license`, `cover_source_url` (те же типы); свойство `cover_attribution`.
- `blog.ObservationPhoto`: `license`, `source_url` (`credit` — прежний, обязательный, переводимый); свойство `attribution`.
- Правила: фото есть → автор обязателен (`photo_credit_required`); CC/`cc0`/`pd` → нужен источник (`photo_source_required`); источник — только `https://` (`photo_source_https`); `adrb` и пустая лицензия — без источника. Строка авторства `components/photo_credit.html` (`data-testid="photo-credit"`, `data-license`) видна всегда, когда видно фото. Уточнение 2026-12-15: для `adrb` — gettext «Фото: АДРБ» / «Photo: ADRB» вместо `credit`; короткая форма (без «извор») — карточки записей и событий, `people-roll`; полная — детальные страницы, основатели, телескопы; `ObservationPhoto` — прежняя «Photo by %(credit)s».
- Админка: поля авторства сразу под фото, в той же группе/вкладке; `list_display` и фильтры не меняются.
Демо-фото отдельного признака в БД не имеют: `load_demo_media` опознаёт свои фото по совпадению `*_source_url` с манифестом (§3); поэтому в манифесте `source_url` обязателен у каждой записи, включая `adrb` (уточнение 2026-12-15).

**События и блог** (`events`, `blog`). Поля, ограничения, индексы, админка и правила — `docs/proposals/stage-3.md` §6.
- `events.Event` — название, слаг (латиница, из названия и даты начала: `<slugify_sr(title_sr)>-<ГГГГ-ММ-ДД>`), тип (`course`, `lecture`, `observation`, `weekend`, `assembly`, `other`), статус (`draft`, `published`, `cancelled`; отменённое видно с меткой), начало и конец (`starts_at`, `ends_at` — обязательны, `ends_at > starts_at`; хранятся в UTC, показываются и вводятся в админке по Europe/Belgrade; без «весь день» и повторов), место (пусто — адрес из `SiteSettings`), цена (`price_rsd`: пусто — не указана, 0 — бесплатно) и примечание к ней, ссылка на запись (`http`/`https`), анонс, описание (HTML, ADR 0007), обложка (ADR 0006), `uid` (UUID для `.ics`), `sequence` (растёт при смене времени, места, статуса). Выдаёт `.ics` и ссылку Google Calendar. Порядок — по `starts_at`.
- `blog.Post` — блог и новости: заголовок, слаг, тип (`news`, `blog`), статус (`draft`, `published`), дата публикации `published_at` (будущая — запись не видна до наступления), автор — `author` (FK на `User`, `SET_NULL`, `related_name="blog_posts"`; с этапа Р4, ADR 0012) или гостевой автор `author_name` (текст, для авторов без учётки; одновременно с `author` — ошибка `author_conflict`), ночь наблюдения `observed_night` (`DateField`, nullable, индекс `blog_post_observed_night_idx`; непустая — запись о наблюдении; 1900-01-01 … сегодня по Белграду; Р4), анонс, текст (HTML, ADR 0007), обложка (ADR 0006), теги. Слаг `posmatranja` зарезервирован (`RESERVED_POST_SLUGS`). Порядок — по убыванию `published_at`. Показ автора — «Име Презиме (роль)» по правилу `docs/proposals/stage-r4.md` §6.6 (логин не выводится никогда; в `en` имя латиницей).
- `blog.Tag` — название, слаг.
- `blog.ObservationPhoto` — фото записи о наблюдении (Р4, ADR 0012; поля — `docs/proposals/stage-r4.md` §6.2): `post` (FK `CASCADE`, `related_name="observation_photos"`), `image` (ADR 0006, `blog/observations/<uuid4>.<ext>`, без миниатюр) + `image_width`/`image_height`, `caption`, `alt` (обязательно), `credit` (обязательно в `sr`, показывается всегда), `sort_order`. `ordering = ["sort_order", "pk"]`; индекс `blog_obsphoto_post_order_idx`. Не больше `OBSERVATION_PHOTOS_MAX = 12` на запись (инлайн в админке `Post`); фото без `observed_night` — ошибка `photos_need_night`. Файл удаляется после коммита при замене и удалении.
- `core.UserProfile` — профиль учётки (Р4, ADR 0012): `user` (OneToOne `CASCADE`, `related_name="profile"`), `role` (`CharField(60)`, переводимое, необязательное). Создаётся лениво; задаёт суперпользователь (инлайн в `UserAdmin`, `create_volunteer --first-name --last-name --role-sr --role-en`); групповых прав `auth.*` нет.

Переводимые поля: `Event` — `title`, `location`, `price_note`, `summary`, `description`, `cover_alt`; `Post` — `title`, `author_name`, `excerpt`, `body`, `cover_alt`; `ObservationPhoto` — `caption`, `alt`, `credit`; `UserProfile` — `role`; `Tag` — `name`. Слаг — один на все языки. Предпросмотра черновиков нет.

Правила вывода (решения тимлида по ходу этапа 3):
- ссылка на запись (`event-registration`) выводится только у опубликованного ближайшего события (`shows_calendar_links`); у отменённого и прошедшего её нет. Адрес берётся из `Event.safe_registration_url` — пусто, если схема не `http`/`https`;
- `meta description` события или записи — `summary_text`/`excerpt_text`, обрезанный до 160 символов; если текста нет — описание страницы списка (событий или блога).

**Настройки** (`core.SiteSettings`, одна запись): название, адрес, адрес планетария, телефон, e-mail, реквизиты, соцсети, координаты обсерватории.
- `directions` — «Како доћи» (`TextField`, `blank=True`, переводимое: `directions_sr`, `directions_en`; миграция `core.0006_sitesettings_directions`, обратимая; правка Э2, `docs/proposals/2026-12-10-critique-fixes.md` §5, §6.1). Редактирует группа «Управа» (админка, блок «Контакты»). Простой текст: выводится только через `linebreaks` с автоэкранированием, на странице «Контакт» в `section#directions`. Пока поле пусто, кнопки ведут на «Контакт» и называются «Адреса и контакт»; непустое — ведут на `#directions` и называются «Како доћи».
- `planetarium_address` — адрес планетария (`CharField(_("Planetarium address"), max_length=300, blank=True)`, переводимое: `apps/core/translation.py` — `fields = ("society_name", "address", "directions", "planetarium_address")`; `help_text` «Shown on the home page next to the planetarium hours. Empty: not shown.»). В админке — в наборе полей рядом с `address`. Миграции: схема `core.0007_sitesettings_planetarium_address` и данные `core.0008_planetarium_address_data` (пустым полям — sr «Булевар војводе Бојовића 5, Доњи град Београдске тврђаве», en «Bulevar vojvode Bojovića 5, Lower Town of the Belgrade Fortress»; назад стирает только эти значения); обе обратимы. Выводится на главной: в карточке-ответе (`fact.place` у факта планетария) и в шаге «Први пут» (`first-visit-planetarium`); пусто — не выводится. Адрес обсерватории — по-прежнему `address`. Доработка главной 2026-12-14, `docs/proposals/2026-12-14-home-critique-fixes.md` Р-10, §6.1.

**Кэш внешних данных** (пишут только команды по расписанию; в админке — только просмотр, кроме `MarsPhoto.is_hidden`). Прогноз и `SourceStatus` — ADR 0009, `docs/proposals/stage-4.md` §6.1–6.2; снимки Марса — ADR 0010, `docs/proposals/stage-5.md` §6.1–6.2; переводимых полей нет.
- `sky.ForecastSnapshot` — один успешный ответ источника. `source` (`CharField(20)`, choices `Source`: `"7timer"` «7Timer», `"open-meteo"` «Open-Meteo» — метки не переводятся), `fetched_at` (время получения или подтверждения по хешу, UTC), `issued_at` (`init` 7Timer; у Open-Meteo пусто), `content_hash` (`CharField(64)`, sha256 от `{issued_at, points}`), `raw` (`JSONField`, тело ответа без изменений). `ordering = ["-fetched_at", "-pk"]`; индекс `sky_snapshot_source_fetched_ix` (`source`, `-fetched_at`). Хранится 7 дней по `fetched_at`; очистка — только после успешного обновления своего источника. Админка: `source`, `fetched_at`, `issued_at`, число точек; фильтр `source`; `date_hierarchy = "fetched_at"`.
- `sky.ForecastPoint` — нормализованная точка снимка (`snapshot` FK `CASCADE`, `related_name="points"`), время `time` в UTC: `cloud_cover`, `cloud_low`, `cloud_mid`, `cloud_high` (%, 0–100, у 7Timer — только `cloud_cover`, код → середина интервала), `precipitation_mm` (`Decimal(5, 1)`, Open-Meteo), `precipitation_type` (`none`, `rain`, `snow`, `frzr`, `icep` или пусто; 7Timer), `wind_speed` (м/с, `Decimal(4, 1)`; у 7Timer — нижняя граница кода), `seeing`, `transparency` (коды 7Timer 1–8, 1 — лучше). Числовые значения необязательны (`NULL` — нет данных), тип осадков без данных — пустая строка. `ordering = ["time"]`; ограничения `sky_forecastpoint_unique_time` (`snapshot`, `time`), `sky_forecastpoint_cloud_range`, `sky_forecastpoint_seeing_range`, `sky_forecastpoint_transparency_range`. В админке не показывается.
- `sky.SkyTonight` — расчёт одной ночи D = [12:00 D, 12:00 D+1) по Белграду (ADR 0011, `docs/proposals/stage-6.md` §6.1, §6.3). `date` (уникальна), `latitude`/`longitude` (`Decimal(9, 6)`, координаты расчёта из `SiteSettings`), `computed_at`; `sunset`, `civil_dusk`, `nautical_dusk`, `astronomical_dusk` (вечер D), `astronomical_dawn`, `nautical_dawn`, `civil_dawn`, `sunrise` (утро D+1); `moonrise`, `moonset`, `moon_transit` (в окне ночи, `NULL` — нет события); `moon_up_at_start`; `moon_phase` (`CharField(20)`, choices `MoonPhase`: 8 фаз), `moon_phase_at` (момент главной фазы в окне или `NULL`), `moon_illumination` (0–100, в 00:00 D+1). Все времена — UTC, без округления (показ — до минуты, Белград). `ordering = ["date"]`; ограничения `sky_tonight_illumination_range`, `sky_tonight_moon_phase_valid`. Строки **не удаляются** (прошлые ночи нужны для будущих записей блога). Админка: `date`, `sunset`, `astronomical_dusk`, `moon_phase`, `moon_illumination`, число видимых планет, `computed_at`; фильтр `moon_phase`; `date_hierarchy = "date"`; инлайн планет; только просмотр.
- `sky.SkyPlanet` — планета в ночи (`night` FK `CASCADE`, `related_name="planets"`): `body` (choices `Planet`: `mercury`, `venus`, `mars`, `jupiter`, `saturn`), `sort_order` (1–5), `is_visible`, `visible_from`, `visible_until`, `best_time` (UTC), `best_altitude` (`Decimal(4, 1)`, 10–90°), `best_azimuth` (`Decimal(4, 1)`, 0 ≤ x < 360). Видна — ≥ 10° между концом гражданского сумрака и началом гражданского свитания (шаг 1 мин, самый длинный интервал); румб (8 сторон) не хранится. `ordering = ["night", "sort_order"]`; ограничения `sky_planet_unique_body`, `sky_planet_body_valid`, `sky_planet_visible_fields`, `sky_planet_altitude_range`, `sky_planet_azimuth_range`.
- `sky.ForecastRecord` — архив «что обещал прогноз» (малая правка этапа 4 на этапе 6; ADR 0009, уточнение; `docs/proposals/stage-6.md` §6.10): одна строка на ночь наблюдений — `night` (уникальна), `window_start`/`window_end`, `verdict` (`go`, `maybe`, `no_go`), `reasons` (JSON-список `{code, cloud, wind, source}`), `cloud_open_meteo`, `cloud_seventimer`, `seeing`, `transparency`, `wind_max`, `precipitation`, `moon_note` (код пометки или `""`), `open_meteo_fetched_at`, `seventimer_fetched_at`, `computed_at`. `ordering = ["-night"]`; ограничения `sky_forecastrecord_verdict_valid`, `sky_forecastrecord_window_order`, `sky_forecastrecord_computed_before_window`, `sky_forecastrecord_cloud_range`, `sky_forecastrecord_seeing_range`, `sky_forecastrecord_transparency_range`. Не удаляется (сырые снимки — по-прежнему 7 дней). Админка: `night`, `verdict`, облачность обоих источников, `transparency`, `wind_max`, `moon_note`, `computed_at`; фильтр `verdict`; `date_hierarchy = "night"`; только просмотр. С этапа Р4 показывается на странице записи о наблюдении как «что обещал прогноз» (`apps/sky/archive.py::night_archive`, ADR 0012): ночь не пт/сб — `not_observing_day`, пт/сб без записи — `missing`; неизвестный код причины пропускается с предупреждением в логе.
- `mars.MarsPhoto` — кадр Mars API из набора последнего непустого ответа на марсоход (≤ 50 на марсоход, ≤ 100 строк). `api_id` (`PositiveIntegerField`, уникален — `id` Mars API), `rover` (`CharField(20)`, choices `Rover`: `"perseverance"` «Perseverance», `"curiosity"` «Curiosity» — метки через gettext), `sol`, `earth_date` (как в ответе, посетителю не показывается), `taken_at` (UTC; показ — Europe/Belgrade), `camera_code` (`CharField(40)`), `camera_name` (`CharField(200)`), `credit` (`CharField(300)`, без пробелов по краям, непустой), `image_url` (`URLField(1000)`, `https://` — источник превью: `images.medium` → `images.large` → `img_src`), `full_image_url` (`URLField(1000)`, `img_src`, для админки), `source_link` (`URLField(1000, blank=True)`, только `http(s)`, иначе `""`), `preview` (`ImageField`, `blank=True`, WebP до 800 px по большей стороне, путь `mars/<rover>/<api_id>.webp` (`mars_preview_path`), `""` — не скачано; у строк, скачанных до доработки P2 2026-12-12, — прежний JPEG `mars/<rover>/<api_id>.jpg` до смены кадра), `preview_width`/`preview_height` (`PositiveSmallIntegerField`, `null=True` — размер файла `preview`), `preview_small` (`ImageField`, `blank=True`, WebP до 400 px по большей стороне, путь `mars/<rover>/<api_id>-400.webp` (`mars_preview_small_path`), `""` — нет; размеров в строке нет — ширина считается из `preview_width`/`preview_height`; `docs/proposals/2026-12-12-audit-p2.md`, Р1–Р3), `is_hidden` (`BooleanField(default=False)` — волонтёр: не показывать и не скачивать), `fetched_at` (последний успешный ответ, где был кадр). `ordering = ["rover", "-sol", "-taken_at", "-api_id"]`; индекс `mars_photo_rover_order_ix` (`rover`, `-sol`, `-taken_at`, `-api_id`); ограничения `mars_photo_credit_nonempty`, `mars_photo_rover_valid`, `mars_photo_preview_dims` (превью и оба размера заданы вместе или пусты вместе), `mars_photo_small_needs_preview` (`preview_small` непуст только при непустом `preview`). Свойства `has_preview`, `nasa_url` (`source_link` только `http(s)`). Удаление строки, в том числе `QuerySet.delete` в команде, и смена кадра (`image_url` изменился) удаляют оба файла — `preview` и `preview_small` — после коммита (`apps.core.images.delete_file_after_commit`). `cleanup_media` видит `preview_small` автоматически, как любое `FileField`. Пишет только `refresh_mars` (upsert по `api_id`, ADR 0010). Админка: превью 80 px, `api_id`, `rover`, `camera_name`, `sol`, `taken_at`, «есть превью», `is_hidden`, `fetched_at`; фильтры `rover`, `is_hidden`; поиск — `camera_code`, `camera_name`, `=api_id`; добавлять и удалять нельзя, редактируется только `is_hidden`.
- `core.SourceStatus` — одна запись на источник (`source` уникален: `7timer`, `open-meteo`, с этапа 5 — `mars` (Mars API) и `mars-images` (хост картинок превью), ADR 0010; с этапа 6 — `sky` (расчёт Skyfield, интервал 1 сутки), ADR 0011): `expected_interval`, `last_attempt_at`, `last_success_at`, `last_error_at`, `last_error` (`"<ИмяКласса>: <сообщение>"`, до 500 символов), `consecutive_failures`. Методы `record_success`, `record_failure`, `is_stale(now)` (успеха нет или он старше `STALE_FACTOR = 3` интервалов) — ADR 0002, уточнение этапа 4. `ordering = ["source"]`. Админка: `source`, `last_success_at`, `last_error_at`, `consecutive_failures`, «Stale»; текст ошибки — только в админке, посетителю не показывается.

Вердикт прогноза не хранится для показа: страница считает его при запросе (ADR 0009); `ForecastRecord` — только архив последнего прогноза до начала окна (показывается в записях о наблюдениях, ADR 0012). Небо страница не считает — читает `SkyTonight` (ADR 0011; карточка ночи записи о наблюдении — тот же `night_view`). Отбор снимков Марса к показу (один кадр на группу камер) тоже не хранится — считается при запросе страницы по набору `MarsPhoto` (ADR 0010).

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
| Облачность, seeing, прозрачность, ветер, тип осадков на 72 ч (точки каждые 3 ч UTC) | 7Timer ASTRO | каждые 3 ч (`refresh_7timer`, `23 */3 * * *` UTC) | `sky` |
| Облачность по слоям (общая, низкая, средняя, высокая), осадки, ветер — по часам на 3 дня | Open-Meteo (бесплатно для некоммерческого; CC BY 4.0, указание источника обязательно) | каждый час (`refresh_openmeteo`, `7 * * * *` UTC) | `sky` |
| Луна, планеты, сумерки (ночи с 2025-01-01 до +60 вперёд) | Skyfield, локальный расчёт по выдержке DE440s в репозитории, без сети (ADR 0011) | раз в сутки (`refresh_sky`, `17 1 * * *` UTC): 62 будущие ночи + до 14 недостающих прошлых; разово — `refresh_sky --from 2025-01-01`; **страница не считает** — читает `SkyTonight` | `sky`; `SourceStatus("sky")` |
| Снимки марсоходов | Mars API v2 (`docs/MARS-API.md`) | каждые 3 ч (`refresh_mars`, `41 */3 * * *` UTC; 16 запросов в сутки) | `mars`; `SourceStatus("mars")` |
| Превью снимков марсоходов (≤ 800 px, хранятся у нас) | хост картинок NASA `mars.nasa.gov` (`MARS_IMAGE_HOSTS`), адреса — из ответа Mars API | там же, до 24 скачиваний за запуск, без повторов | `mars-images` |

Поток: `scheduler` (supercronic, `infra/crontab`) → `python manage.py refresh_<источник>` → клиент источника (`httpx`, таймаут, ретраи, предел размера) → нормализация (в `apps/<app>/sources/`, время — UTC) → в одной транзакции: запись в БД, очистка устаревшего, `SourceStatus.record_success`. Ошибка (любая, в том числе неожиданная) → `SourceStatus.record_failure`, ненулевой код, кэш не меняется. Исключение — `refresh_mars`: транзакция на марсоход, `SourceStatus` пишется после обоих марсоходов вне их транзакций (ниже; ADR 0002, уточнение этапа 5). Страница читает только БД.

Все `httpx`-клиенты источников (`BaseSourceClient`, `MarsApiClient`, `ImageDownloader`) создаются одной фабрикой `apps.core.outbound.make_source_http_client` (ADR 0013): `trust_env=False` (прокси, CA и `.netrc` из окружения не действуют), без редиректов, `Accept-Encoding: identity`; ответ с `Content-Encoding` ≠ `identity` отклоняется до чтения тела как ошибка формата, без повтора; соединение — только с публичными адресами (проверка всех адресов имени на уровне соединения, каждый шаг редиректа картинок), отказ — `blocked_address` без повтора. Исключение — Mars API при `MARS_API_ALLOW_PRIVATE_ADDRESS` (§9). Своих `httpx.Client(...)` в `apps/*/sources/` нет.

Прогноз (ADR 0009): `refresh_7timer` / `refresh_openmeteo` → `SevenTimerClient` / `OpenMeteoClient` → `parse_astro` / `parse_forecast` → `ForecastSnapshot` + `ForecastPoint` или подтверждение последнего снимка по `content_hash` (новых строк нет, обновляется `fetched_at`) → удаление снимков источника старше 7 дней. Open-Meteo запрашивается в UTC (без `timezone`, ветер в м/с). Страница → `forecast_overview(now)`, виджет главной (`{% forecast_block %}`) → `forecast_home(now)` (доработка главной 2026-12-14, Р-1) → последние снимки обоих источников + `OpeningHours` → дни и окно → `evaluate` → шаблоны; внешних запросов со страниц нет. `ForecastOverview` несёт также `closed_nights: int = 0` (число ночей страницы без часов обсерватории, не показанных на главной; заполняет только `forecast_home`) и `stale_names: tuple[str, ...] = ()` (имена `SourceFreshness.name` со `state == "stale"` в порядке `sources`; заполняют обе функции, на главной — только при вердикте показанного дня, уточнение ниже) — для строк `forecast-other-nights` и `forecast-stale`.

**Деградация.** Свежесть источника — по `fetched_at` его последнего снимка: старше трёх интервалов (7Timer > 9 ч, Open-Meteo > 3 ч) — `stale`, снимка нет — `missing`. Устаревшие данные показываются и участвуют в вердикте (если покрывают окно), с пометкой «ажурирано пре …» по источнику и общим предупреждением. Данных нет — пустое состояние «Прогноза тренутно није доступна.», страница отвечает `200`. Ссылки на 7Timer и Open-Meteo (с лицензией CC BY 4.0) видны во всех состояниях. Текст ошибки источника посетителю не показывается — он есть только в админке (`SourceStatus`).

Снимки Марса (ADR 0010): `refresh_mars` → `MarsApiClient.recent_full_photos` по марсоходу (`perseverance`, затем `curiosity`; после `429` второй не запрашивается) → `accept_photos` (чужой `rover` или `sample_type` — нарушение контракта всего ответа; без `credit`, не `https://` или вне пределов полей — кадр отброшен, правила — §7) → если не пусто, **в транзакции марсохода**: upsert `MarsPhoto` по `api_id` (`is_hidden` и превью сохраняются), удаление строк марсохода, которых нет в новом наборе (файлы — после коммита). Ошибка одного марсохода откатывает только его транзакцию; другой записывается. → `SourceStatus("mars")`: успех, только если оба марсохода ответили по контракту (пусто — тоже успех), иначе ошибка с сообщениями обоих. → `download_candidates` (до 24) → `ImageDownloader` (только `https`, хосты `MARS_IMAGE_HOSTS`, ≤ 10 МБ, дедлайн 30 с на картинку, без повторов) → `make_preview` (WebP ≤ 800 и ≤ 400 px по большей стороне, без метаданных, не увеличивает) → файлы `mars/<rover>/<api_id>.webp` и `mars/<rover>/<api_id>-400.webp` в медиа, `preview`, `preview_small` и размеры `preview` в строке → `SourceStatus("mars-images")`. Затем шаг без сети `build_missing_small_previews`: для строк с `preview` и пустым `preview_small` (в том числе старых JPEG) строит `preview_small` из локального файла `preview` (`make_small_preview`); строка отчёта — `previews_small: N built, M failed`, сбой — в лог, команду не делает аварийной и в `SourceStatus` не пишется, следующий прогон пробует снова (`docs/proposals/2026-12-12-audit-p2.md`, Р2, Р2а). Любая ошибка Mars API или картинок → ненулевой код. Страница и блок главной → `mars_overview(now)` / `mars_home(now)` → одна выборка `MarsPhoto` → `select_display` / `select_home` (главная: только кадры, годные по камере и превью, — правило ниже) → `PhotoView` (`image_url`, `width`/`height` — от `preview`; `image_small_url` и `image_small_width` — от `preview_small`, `""` без него; ширина — настоящая ширина файла: `round(width × min(1, 400 / max(width, height)))`) → шаблоны: `<img>` с `src` = `preview` и `srcset` «`<small> <ширина small>w, <preview> <ширина>w`» + `sizes`; без `preview_small` — без `srcset` → браузер грузит `/media/mars/…` с нашего хоста.

**Деградация Марса.** Свежесть — по марсоходу, по данным, а не по `SourceStatus`: `max(fetched_at)` его строк; старше 3 × 3 ч = 9 ч (строго больше) — `stale`, строк нет — `missing`. Пустой ответ и ошибка `fetched_at` не обновляют — через 9 ч честно «устарело». Устаревшие снимки показываются с пометкой «ажурирано пре …» по марсоходу и общим предупреждением; нет ни одного кадра к показу — пустое состояние «Снимци са Марса тренутно нису доступни.», у марсохода без кадров — своя пометка; ответ всегда `200`. Превью нового кадра не скачалось — показывается прежний кадр той же группы камер, пока он в наборе. Текст ошибок (`429`, `503`, имена классов) посетителю не показывается — только в админке `SourceStatus`.

**Кадры главной** (`apps.mars.selection.select_home`, доработка главной 2026-12-14, Р-6, `docs/proposals/2026-12-14-home-critique-fixes.md` §6.4). Константы: `HOME_CAMERA_PREFIXES = ("MCZ", "MAST", "NAV", "FRONT_HAZCAM", "FHAZ")` (ранг — по порядку), `HOME_MIN_LONG_SIDE = 600`, `HOME_MAX_ASPECT = 2.0`, `HOME_TOTAL = 4`; `PhotoLike` несёт `preview_width`, `preview_height`. Кадр годен для главной, если `camera_code` начинается с одного из префиксов, оба размера превью заданы, `max(w, h) ≥ 600` и `max/min ≤ 2.0` (600×300 — годен; 599×400 и 800×397 — нет). Отбор: (1) из `select_display` по марсоходу — годные, порядок — ранг префикса, затем свежесть (`sol`, `taken_at`, `api_id`) по убыванию; (2) по 2 на марсоход, добор до 4 из оставшихся годных другого; (3) итог 3 → 2 (убирается последний кадр марсохода, у которого их больше; при равенстве — последнего в `ROVERS`); (4) годных нет ни у одного марсохода — прежнее правило по всем кадрам. Яркость кадров не анализируется; `is_hidden` действует как прежде. `/mars/` правило не меняет; контракт Mars API не меняется.

Архив прогноза (ADR 0009, уточнение этапа 6): после успешной транзакции снимка `refresh_source` в **отдельной** транзакции вызывает `record_forecasts(now)` → для ближайших дней наблюдений с окном и `now < window.start` → `evaluate` + `window_summary` по последним снимкам + пометка о Месеце → upsert `ForecastRecord` по `night`; `no_data` и дни без окна не пишутся; после начала окна запись заморожена. Сбой архива снимок не откатывает и `SourceStatus` источника не портит, но команда завершается ненулевым кодом (`ArchiveError`).

Небо (ADR 0011): `refresh_sky` → `SiteSettings` → лениво `apps.sky.astronomy` (Skyfield, выдержка DE440s, `load.timescale(builtin=True)`; сети нет; ночь вне 2025-01-01 … 2050-12-30 — `EphemerisUnavailable`) → `compute_night` для 62 будущих ночей в памяти → транзакция: upsert `SkyTonight` + замена пяти `SkyPlanet` → до 14 недостающих прошлых ночей (от новых к старым) — вторая транзакция, только создание → `SourceStatus("sky")`. `--from D` — недостающие прошлые ночи с D пачками по 31 (транзакция на пачку; ошибка откатывает только свою пачку), `--recompute` — пересчитать диапазон. Строки не удаляются. Ошибка → `record_failure`, ненулевой код. Страница `/<lang>/nebo/?datum=YYYY-MM-DD` и блок главной → `sky_overview(now, datum)` / `sky_home(now)` → одна выборка `SkyTonight` с планетами → шаблоны; дата вне диапазона — сообщение и ночь по умолчанию, ночи нет в таблице — пустое состояние, ответ всегда `200`. Skyfield и `numpy` в веб-процессе не загружаются. Файла эфемерид нет — предупреждение `sky.W001` в `manage.py check`. Свежесть неба посетителю не показывается (расчёт детерминирован), сбой виден в админке `SourceStatus`.

**Главная: данные блоков** (доработка 2026-12-14, `docs/proposals/2026-12-14-home-critique-fixes.md` §6.2; всё — из БД, без внешних запросов):
- карточка-ответ `{% visit_answer %}` (`apps/core/templatetags/core_tags.py`, сервис `apps/core/visit.py`): `VisitFact.place: str = ""` (обсерватория — `SiteSettings.address`, планетарий — `SiteSettings.planetarium_address`) → `fact.place`; `VisitAnswer.nearest_place: str = ""` (`event_location(nearest)`, пусто без события) → `answer.nearest_place`; дату и время «Најближе» форматирует шаблон в Europe/Belgrade; `visit_ics_url` = `reverse("society:visit_ics")` — только при `answer.opening`;
- «Први пут» `first_visit_block` (`apps/society/templatetags/society_tags.py`, `apps/society/services.py`): дополнительно `planetarium_address`, `public_telescopes` (`Telescope` с `is_public=True`, порядок `Telescope.Meta.ordering`), `telescopes_url`; отдельный блок телескопов главной (`home_telescopes_block`, `templates/society/_home_telescopes.html`) удалён;
- прогноз — `forecast_home(now)` (правило — «Прогноз „смотрим или нет“» ниже), Марс — `select_home` (выше);
- `.ics` ближайшего вечера: вью `apps/society/views.py::visit_ics`, URL `society:visit_ics` → `/<lang>/posmatranje.ics` (под языковым префиксом). Вечер — ближайшее открытие обсерватории из `OpeningHours` (Р-11, А; не `Event`). `SUMMARY` — gettext «Public observing at the observatory» (sr «Јавно посматрање у опсерваторији»), `DESCRIPTION` — заметка часов и абсолютный адрес главной, `UID` — `observing-<YYYYMMDD>@` + `ICS_UID_DOMAIN` (повторное добавление обновляет запись, а не дублирует), `DTEND` — закрытие или открытие + `DEFAULT_WINDOW_HOURS`; сборка — `icalendar`, как `apps/events/calendar.py`.

Детали источников, запросы, шкалы, поля и причуды — `docs/DATA-SOURCES.md` (прогноз, Skyfield) и `docs/MARS-API.md` (Mars API).

### Прогноз «смотрим или нет»
Для ближайших пятницы и субботы, окно которых ещё не кончилось (страница `/<lang>/prognoza/` и виджет на главной). Окно наблюдений — из `OpeningHours` обсерватории на эту дату с учётом сезона: начало — самое раннее открытие, конец — самое позднее закрытие или открытие + 3 ч, если закрытия нет. Входы: облачность (7Timer + Open-Meteo по слоям), осадки и ветер (оба источника), прозрачность (7Timer). Seeing (7Timer) только показывается в таблице и на вердикт не влияет (решение владельца 2026-11-22). Пятница получает вердикт со среды, суббота — с четверга; раньше — «Још нема прогнозе». Итог — «Посматрамо», «Под знаком питања», «Не посматрамо» (плюс «Још нема прогнозе», «Нема јавног посматрања») — с причинами. «Посматрамо» — только если оба источника покрывают окно; «не посматрамо» — достаточно одного. Вердикт считается при запросе страницы чистой функцией (`apps.sky.verdict.evaluate`), не хранится. Правила оценки — `docs/DATA-SOURCES.md`, «Правила оценки» (одобренный текст — спецификация этапа 4, 6.3), покрыты unit-тестами граничных случаев. Месец и сумерки (этап 6, решение владельца 2026-11-30) **вердикт не меняют**: у дня с окном и строкой `SkyTonight` — пометка о Месеце (`moon_bright` — освещённость ≥ 50 % и на небе ≥ 30 мин окна, `moon_up`, `moon_absent`; при `go`, `maybe`, `no_data`) и строка «Потпуни мрак од HH:MM» (конец астрономического сумрака); правила — `docs/proposals/stage-6.md` §6.3.6.

**Главная и страница показывают разное** (доработка главной 2026-12-14, Р-1 Б, `docs/proposals/2026-12-14-home-critique-fixes.md` §6.3). Страница `/prognoza/` — `forecast_overview(now)`, три ночи подряд (решение 2026-12-07, не меняется). Главная — `forecast_home(now)`: только вечера обсерватории. `S` — дни из `_days_for(hours, now)` с окном (`_window_from` не `None`), не больше `DAYS_SHOWN = 2`; `N` — `_nights_for(hours, now)`.

| Условие | `days` | `closed_nights` | прочее |
|---|---|---|---|
| кэш прогноза пуст | `()` | 0 | `is_empty=True` |
| `S` пусто (нет часов) | как `forecast_overview(now)` | 0 | без изменений |
| иначе | `_day_forecast(d, окно d, …, is_session=True)` для `d` в `S`, по дате | число ночей из `N`, которых нет в `S` | `next_session_note = ""`; `has_*`, `all_unavailable`, `unavailable_session_label` — по показанным `days` |

Строка «Прогноза за вечери када је опсерваторија затворена» (`forecast-other-nights`, ссылка на `/prognoza/`) — при `closed_nights > 0`. Причина «нет прогноза» — прежнее правило (`not_yet` при `D ≥ T + 3`). Устаревшие источники (`stale_names`) называются в строке `forecast-stale` и на главной, и на странице.

Уточнения по реализации (сверено с `apps/sky/services.py::forecast_home`, 2026-12-15):
- предел `DAYS_SHOWN = 2` применяется **после** отбора дней с окном (`_days_for(hours, now, only_with_window=True)`): суббота без часов не занимает одно из двух мест;
- на главной `has_stale` и `stale_names` заполняются, только если хотя бы у одного показанного дня есть вердикт (`state != "no_data"`); иначе `has_stale = False`, `stale_names = ()` — строки `forecast-stale` нет. На странице `/prognoza/` — прежнее правило: любой источник со `state == "stale"`.

Поля `ForecastOverview` (доработка 2026-12-15, `docs/proposals/2026-12-15-home-polish-3.md`; сверено с `apps/sky/services.py`):

| Поле | Тип | Значение |
|---|---|---|
| `has_forecast` | `bool` | хотя бы у одного показанного дня есть вердикт (`state != "no_data"`) |
| `pending_note` | `str` | только главная (`forecast_home`, обе ветки: с вечерами и без часов): ни у одного показанного дня нет вердикта **и** первый день `pending == "not_yet"` → «Прогноза за <день в вин. п.> стиже у <день в вин. п.>, <дата в родительном>.», где второй день — `forecast_available_from(первый день)` (`D − 2`), например «Прогноза за петак стиже у среду, 16. децембра.»; иначе `""`. Кэш пуст (`is_empty`) или `days` пусто — `""`. `forecast_overview` поле не заполняет |
| `updated_at` | `datetime \| None` | самый старый `fetched_at` среди `sources` (UTC); источник без снимка не учитывается; нет ни одного — `None` (и при `is_empty`) |
| `updated_label` | `str` | `updated_at` в Europe/Belgrade: «13. децембра, 22:00» — дата через `apps/core/dates.py::format_day_month_genitive` (месяц — `pgettext` «month, genitive»), время `HH:MM`, склейка gettext «%(date)s, %(time)s»; без `updated_at` — `""` |

`updated_at` и `updated_label` заполняются и для страницы, но шаблон страницы их не читает.

Главная без вердиктов (`has_forecast = False`, кэш не пуст):
- `pending_note` не пуст → строка `forecast-pending` (иконка часов + текст) **вместо** карточек дней (`sky/_forecast_days.html` не выводится); иначе (первый день `unavailable`) — карточки как раньше;
- в блоке источников (`sky/_sources.html`, `compact=True`) при непустом `updated_label` — одна строка `forecast-updated` «Подаци од <updated_label>.» **вместо** списка свежести `source-updated`; ссылки на источники, лицензия и оговорка остаются;
- `forecast-stale` нет (правило выше).
С вердиктом хотя бы у одного дня — карточки и список свежести, как раньше. Страница `/prognoza/` (`compact=False`) без изменений: список свежести всегда, `forecast-pending` и `forecast-updated` нет.

## 7. Mars API

Отдельный сервис (`https://solindex.net`, FastAPI, свой репозиторий). Базовый URL — только переменная окружения `MARS_API_BASE_URL`, в коде значения нет (пустая — `ImproperlyConfigured`). Сайт использует только то, что перечислено в `docs/MARS-API.md`. Правила:
- ручка — `GET /api/v2/rovers/{rover}/photos?sample_type=full&per_page=50`, по запросу на марсоход (`perseverance`, `curiosity`); не `photos/latest`: она отдаёт только `max_sol`, и без полных кадров в нём блок замирает. Что показать из 50 кадров, решает сайт: один кадр на группу камер (левая и правая камеры прибора — одна группа), самый свежий по `(sol, taken_at, id)`; правила — `docs/proposals/stage-5.md` §6.3, ADR 0010;
- формат ответа Mars API знает только клиент `apps/mars/sources/mars_api.py` (`MarsApiClient`); тело больше 2 000 000 байт (`MAX_RESPONSE_BYTES`, по `Content-Length` и по факту) — нарушение контракта, без повтора; кадр с чужим `rover` или `sample_type` не `full` — нарушение контракта всего ответа марсохода;
- ссылка для посетителя «снимок в Mars API» — `photo_page_url(адрес, id)` → `{адрес}/photos/{id}`; адрес — `MARS_API_PUBLIC_URL`, если пуста — `MARS_API_BASE_URL`, но только `https://`; иначе ссылки нет, кадр показан. `MARS_API_PUBLIC_URL` нужна, когда `refresh_mars` ходит во внутренний адрес (демо, этап 7). Сайт в эту ссылку не ходит;
- картинки — не Mars API: адреса из ответа (`images.medium` → `images.large` → `img_src`) скачивает только `refresh_mars` с хостов `MARS_IMAGE_HOSTS` и хранит превью ≤ 800 px в медиа; браузер посетителя к `mars.nasa.gov` не обращается, полных кадров с нашего сервера нет (ADR 0010);
- запросы — только из команды `refresh_mars`, записи фикстур и живых контрактных тестов, не из страниц;
- лимит Mars API — 60 запросов в минуту и 2000 в час с IP; бюджет запуска `refresh_mars` — 2 запроса, с повторами не больше 6; 8 запусков в сутки — 16 запросов;
- дедлайн — 60 с на одну попытку (инжектируемые часы, таймаут запроса не больше остатка, как у источников этапа 4); превышение — `MarsApiUnavailable`, повтор по общим правилам. Поведение сайта, не контракт;
- приём кадра (`accept_photos`, ADR 0010): кадр отбрасывается, если `credit` пуст, из пробелов или длиннее 300 после `strip()` (не обрезается), `camera_code` длиннее 40, `api_id` или `sol` больше 2 147 483 647, URL картинки не `https://`, длиннее 1000 или с логином/паролем; `camera_name` длиннее 200 — обрезается; `source.link` не `http(s)` или длиннее 1000 — `""`;
- ошибки — по классам: `500`, `502`, `503`, `504`, таймаут, обрыв — до 3 попыток; прочие `5xx` — недоступность без повтора; `429` — без повтора, запросы прекращаются до следующего запуска; прочие `4xx`/`3xx` — без повтора; `1xx`/`2xx` кроме `200` и ответ не по контракту — нарушение контракта, без повтора. Ошибка не стирает кэш. Таблица — `docs/MARS-API.md`, «Ошибки и поведение сайта»;
- авторство снимков (`credit`) показывается всегда, под каждым снимком; снимок с `null`, пустым или из одних пробелов `credit` на сайт не попадает; `title`, `width`, `height` из ответа не используются (`alt` строит сайт, размеры — у превью);
- контрактные тесты (`tests/contract/`) проверяют клиент сайта против `docs/MARS-API.md`: на записанных фикстурах в CI и на живом сервисе — скиллом `/mars-contract` (раздел 8).

Если сайту нужна новая ручка — задача уходит в репозиторий Mars API (там свой `/contract-change`), а сюда — обновление `docs/MARS-API.md`.

## 8. Тесты

| Слой | Где | Что |
|---|---|---|
| unit | `tests/unit/` | транслитерация, санитайзер HTML, форматирование дат, генерация `.ics` и ссылки Google, оценка «смотрим или нет», расчёты неба (правила `night.py`; Skyfield против эталонов JPL Horizons в `tests/fixtures/sky/`), нормализация источников, отбор снимков Марса, превью и загрузчик картинок |
| integration | `tests/integration/` | модели, админка, `load_content`, команды обновления на тестовой БД (источники мокаются `respx`) |
| views | `tests/views/` | страницы через Django test client: статусы, контент на трёх языках, SEO (`<head>`, JSON-LD), `.ics`, RSS, `sitemap.xml`, `robots.txt`, деградация при пустом кэше |
| contract | `tests/contract/` | клиент Mars API против `docs/MARS-API.md` на фикстурах (маркер `contract`, без сети) |
| contract_live | `tests/contract/` | тот же контракт на живом Mars API (маркер `contract_live`) |
| e2e | `e2e/` | Playwright: ключевые сценарии в браузере + axe-core |

Живой слой включается только переменной окружения `MARS_API_LIVE_BASE_URL` (адрес Mars API); без неё тесты `contract_live` — SKIPPED, сетевых запросов нет. `MARS_API_BASE_URL` в тестах зашит (`config/settings/test.py`) и для этого не используется. CI запускает `-m "not contract_live"`. Фикстуры Mars API (`tests/fixtures/upstream/mars_api/`) записывает `scripts/record_fixtures.py mars-api` (скилл `/record-fixtures`) с тем же `MARS_API_LIVE_BASE_URL`.

Ключевые e2e-сценарии:
1. Посетитель открывает главную → видит прогноз на пятницу/субботу и вердикт.
   ORM: `OpeningHours` обсерватории `[5, 6]`, 20:00, `closes_at` пуст, `all`; снимки обоих источников с `fetched_at` = сейчас − 30 мин, точки на 9 суток от начала сегодняшних суток UTC (Open-Meteo — каждый час, 7Timer — каждые 3 ч UTC): в пятницу по Белграду — облачность 10 / код 2, seeing 3, прозрачность 3, ветер 3.0 / код 2, без осадков; в субботу — облачность 85 / код 7; в остальные дни — 50 / код 5. e2e время не фиксирует: какие два дня покажет сайт, тест не вычисляет, а проверяет по `data-date` каждого `forecast-day`. `/sr/` → `forecast-verdict` виден; ровно 2 `forecast-day`; пятница → `data-verdict="go"`, `verdict-badge` «Посматрамо», `verdict-reason[data-reason="clear"]`; суббота → `no_go`, «Не посматрамо», `verdict-reason[data-reason="cloudy"]` содержит «85%» и «Open-Meteo»; `source-link-7timer`, `source-link-open-meteo` видны с `href` по спецификации этапа 4, 6.4.2. Клик `forecast-link` → `/sr/prognoza/`, `page-forecast`, у пятницы `forecast-hours-open-meteo` — 4 строки `forecast-hour`, `forecast-points-7timer` — не пусто. `/en/prognoza/` → «Observing», «Not observing».
2. Посетитель открывает событие → скачивает `.ics` и видит ссылку «Додај у Google календар».
   ORM-фикстура: опубликованное событие «Предавање: Марс» / «Lecture: Mars», 19:00–21:00 по Белграду через 7 дней от реального сегодня (e2e время не фиксирует). `/sr/` → `home-events` → клик по карточке → `page-event`; `event-google-link` видна, `href` начинается с `https://calendar.google.com/calendar/render?action=TEMPLATE`, `dates` = UTC начала и конца, вычисленные через `zoneinfo` (по ссылке не переходим — тест без внешней сети); `event-ics-link` → скачивание `<slug>.ics` с `BEGIN:VCALENDAR`, `SUMMARY:Предавање: Марс` и тем же `DTSTART`. На `/en/` — `SUMMARY:Lecture: Mars`.
3. Переключение языка `sr` → `sr-latn` → `en` на одной и той же странице.
   Главная, «Телескопи», карточка события и карточка записи: адрес сохраняет слаг (`/sr-latn/dogadjaji/<slug>/`, `/en/…`), меняется `lang`; на `sr-latn` — «Predavanje: Mars» и нет кириллицы, на `en` — «Lecture: Mars».
4. Волонтёр в админке создаёт событие и новость → они появляются на сайте.
   Вход суперпользователем (ORM). Событие: названия во вкладках `sr`/`en`, тип `lecture`, статус `published`, дата и время начала и конца (через 7 дней, 19:00–21:00), текст в редакторе `description_sr` → после сохранения название есть на `/sr/dogadjaji/` и на `/sr/` (`home-events`), английское — на `/en/dogadjaji/`. Новость: тип `news`, статус `published`, `published_at` по умолчанию, жирный (Ctrl+B) в `body_sr`, тег → `post-card` на `/sr/blog/`, `post-body` записи содержит `<strong>`, `post-tags` — тег, `/sr/blog/rss.xml` содержит название. Черновик на `/sr/blog/` не виден. Отдельно — создание события на 360×740. Поле редактора заполняет помощник `AdminChangeForm.fill_rich_text(field, language, text)`.
5. Волонтёр в админке меняет цену и часы работы и добавляет телескоп → изменения видны на главной, в подвале всех страниц и на страницах «Цене», «Распоред», «Телескопи».
6. Источник прогноза недоступен → сайт показывает последние данные с пометкой, без ошибки.
   Вариант А: данные сценария 1, но снимок 7Timer с `fetched_at` = сейчас − 10 ч и `SourceStatus("7timer")` с `last_error_at` = сейчас − 5 мин, `last_error` = `"SourceUnavailable: 7Timer returned HTTP 503"`, `consecutive_failures` = 3. `/sr/` и `/sr/prognoza/` → ответ `200`, нет `pageerror`; вердикты дней как в сценарии 1; `source-updated[data-source="7timer"]` — `data-state="stale"`, текст содержит «10»; `forecast-stale` виден; текста «503» и «SourceUnavailable» на страницах нет. Вариант Б: снимков нет → на главной и `/sr/prognoza/` `forecast-empty`, ссылки на источники видны, `200`. Отказ самой команды (`refresh_7timer` при `503`) проверяют integration-тесты (AC-18 этапа 4), не e2e.
7. Посетитель открывает главную → видит свежие снимки Марса → открывает «Марс данас».
   Картинки в e2e (для сценариев 7 и 8): строки `MarsPhoto` создаются ORM с `preview="mars/<rover>/<api_id>.webp"` и размерами 800×600 (и `preview_small="mars/<rover>/<api_id>-400.webp"`, где сценарий проверяет `srcset`, AC-A8, AC-A9 доработки `docs/proposals/2026-12-12-audit-p2.md`); запросы браузера к `**/media/mars/**` тест отвечает через `page.route` маленькой картинкой (в тестах `InMemoryStorage`, `live_server` медиа не отдаёт). Время не фиксируется: `fetched_at` — от реального «сейчас». ORM: набор M1 спецификации этапа 5 (§6.3.4) без кадра 106, `fetched_at` = сейчас − 30 мин. `/sr/` → `mars-strip` виден, 4 `mars-photo` с `data-api-id` 101, 103, 201, 203; у каждого видны `mars-photo-credit` и `mars-photo-sol`; `mars-photo-img` загружен (`naturalWidth > 0`). Клик `mars-link` → `/sr/mars/`, `page-mars`, два `mars-rover`, у Perseverance 3 кадра, у Curiosity 5; `mars-photo-link` первого кадра — `href` оканчивается на `/photos/101` (по ссылке не переходим). `/en/mars/` → «Mars today», «Perseverance rover, sol 2032, MEDA Skycam» в `alt`.
8. Mars API недоступен → сайт показывает последние снимки с пометкой, без ошибки.
   Вариант А: M1, но `fetched_at` всех = сейчас − 12 ч; `SourceStatus("mars")`: `last_error_at` = сейчас − 5 мин, `last_error` = `"MarsApiUnavailable: perseverance: Mars API returned HTTP 503 (db_unavailable)"`, `consecutive_failures` = 4. `/sr/` и `/sr/mars/` → `200`, нет `pageerror`; кадры как в сценарии 7; `mars-updated[data-rover="perseverance"]` — `data-state="stale"`, текст содержит «12»; `mars-stale` виден; текстов «503», «MarsApi» на страницах нет. Вариант Б: строк нет → `mars-empty` на главной и `/sr/mars/`, `200`. Отказ самой команды (`503`, `429`) проверяют integration-тесты (AC-13, AC-14 этапа 5), не e2e.
9. Посетитель смотрит, что видно вечерас, и выбирает другую ночь (`e2e/test_sky.py`).
   ORM: `make_night` (набор N1 спецификации этапа 6, §6.3.8, времена сдвинуты на дату) для ночей `D0 = night_date(сейчас)`, `D0 + 1`, `D0 + 2` и прошлой `D0 − 30`; у `D0 + 3` и `D0 − 31` строк нет. Время не фиксируется; подписи времени тест считает через `zoneinfo`. `/sr/` → `sky-tonight`, `sky-tonight-moon` — «Растући Месец» и «78%», `sky-tonight-planets` — «Венера»; клик `sky-link` → `/sr/nebo/`, `page-sky`, 8 `sky-event`, Венера видна, `planet-direction` «југозапад». Ввод в `sky-date-input` даты `D0 + 1` и `sky-date-submit` → `?datum=<D0+1>`; `sky-next` → `D0 + 2` → `D0 + 3`: `sky-empty`, `200`. `?datum=<D0−30>` → её данные, `sky-prev` → `sky-empty`. Границы поля даты — 2025-01-01 и `D0 + 60`; на первой ночи нет `sky-prev`, на последней — `sky-next`. `?datum=garbage` → `sky-date-invalid`, ночь по умолчанию. `/en/nebo/` → «Waxing gibbous».
10. Прогноз показывает Месец и темноту у дня наблюдений (`e2e/test_sky.py`).
   Данные сценария 1 + `make_night` для его пятницы и субботы: Месец над горизонтом всё окно, освещённость 80 %. `/sr/` и `/sr/prognoza/` → у пятницы `verdict-moon[data-moon="moon_bright"]` содержит «80%», `data-verdict="go"` (вердикт не меняется), `forecast-darkness` виден; у субботы (`no_go`) `verdict-moon` нет.

Админка в теме Unfold (`e2e/test_admin_*.py`, ADR 0008): вход и `next`, `User`; без внешних запросов в светлой и тёмной теме; вкладки и редактор — по вычисленным цветам и axe `color-contrast` только на них; 360 px без горизонтальной прокрутки; селекторы — без классов Tailwind; скриншоты (`test_admin_screens.py`) — только при `E2E_SCREENSHOTS_DIR`. Язык админки задаёт cookie `django_language`, тему — `emulate_media(color_scheme=…)`. Страж CSP админки — `e2e/test_admin_csp.py` (§9, «CSP админки»).

Доступность (axe-core, этап 9):
- Публичные страницы: фикстура `assert_no_wcag_violations` (`e2e/conftest.py`) — axe с `runOnly` по тегам `WCAG_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]` (WCAG 2.2 A/AA), блокирует нарушение **любой** серьёзности. Правила `best-practice` (например, `region`) не входят: они вне стандарта. Сценарии — `e2e/test_accessibility.py` (страницы × `sr`/`sr-latn`/`en` × 360/1280 × светлая/тёмная, пустые состояния). Старая `assert_no_serious_a11y_violations` (только `serious`/`critical`) остаётся там, где проверка ограничена намеренно.
- Админка: разметку Unfold без своих шаблонов не исправить (ADR 0008), поэтому `e2e/test_admin_a11y_known.py` гоняет полный axe (без `runOnly`) на `/admin/login/`, `/admin/`, списках и формах добавления `Event` и `Person`, в обеих темах, `sr`, и требует, чтобы множество `id` нарушений входило в allowlist `KNOWN_ADMIN_AXE_RULES` (`nested-interactive`, `label-title-only`, `region`, `landmark-one-main`, `aria-input-field-name`; у каждого — комментарий с источником). Новое правило → падение с `id` и `target`. Расширять allowlist — только после разбора, что нарушение действительно от Unfold или редактора, а не от наших настроек или `static/css/admin.css`.
- Открыто (2026-12-13): `test_admin_login_has_only_known_axe_findings[chromium-dark]` красный — `color-contrast` 4,31:1 на `/admin/login/` в тёмной теме. Решение (исправить цвет или признать известной находкой) — за владельцем; в allowlist правило не добавлено.

Lighthouse (ADR 0014): job CI `lighthouse` поднимает prod-подобный стек `web` + `db` + `caddy` **без `scheduler`** (сеть к источникам запрещена), загружает `load_content`, `load_content --demo`, `refresh_sky` и запускает `@lhci/cli` (версия закреплена в `infra/lighthouse/`; Node — только на раннере CI, в образах проекта его нет). Конфиг `infra/lighthouse/lighthouserc.json`: 15 адресов от `http://localhost:8180`, мобильные настройки по умолчанию, 3 прогона, медиана каждой из четырёх категорий (`performance`, `accessibility`, `best-practices`, `seo`) ≥ 0,9, иначе job падает; результаты — `upload.target: filesystem` в `reports/lighthouse/`, `temporary-public-storage` не используется. `SITE_ALLOW_INDEXING=true` — только в `.env` этого job (иначе `robots.txt` `Disallow: /` проваливает SEO). Главная, `/prognoza/` и `/mars/` измеряются в пустом состоянии прогноза и Марса.

Отчёт тестов (ADR 0014):
- Покрытие: `pytest-cov` — dev-зависимость (`uv.lock`); `[tool.coverage.*]` в `pyproject.toml`: `source = apps, config`, `branch = true`, миграции исключены. Порог `fail_under` = целая часть первого зелёного прогона CI минус 1: прогон `49246008497` (2026-12-14) дал 96 %, порог — **95**.
- Сводка: `scripts/test-report-html.py` (stdlib) собирает из JUnit XML, `coverage.json` и `manifest.json` Lighthouse одну HTML-страницу: слои, e2e по сценариям (модуль `e2e.test_*`), покрытие таблицей процентов по файлам, таблица оценок Lighthouse, свои SVG-бейджи (`--badges`). Локально — `scripts/test-report.sh` (без Lighthouse: Node нет).
- Полный отчёт — приватные артефакты CI, 30 дней: `test-report` (сводка, HTML `coverage.py`, `coverage.xml`, `coverage.json`, JUnit), `e2e-report` (JUnit, `trace.zip` и `failure.png` упавших тестов), `lighthouse-report` (HTML и JSON Lighthouse).
- Публичный отчёт — job `report` собирает `reports/public/` (артефакт `public-report`) через `--public`: `index.html`, `badges/`. **Не попадают** в публичную часть: исходный код и трейсы (HTML покрытия, `coverage.xml`, `*.py`, `trace.zip`, ссылки на `coverage/` и `e2e-failures/` — job проверяет `find` и падает); трейсбеки падений (в них строки исходников) — из падения показываются только имя теста и первая строка JUnit `message`, не длиннее 200 символов; HTML-отчёты Lighthouse (в них скриншоты страниц с текстами общества, К8 `docs/CONTENT.md`) — только таблица оценок.
- Публикация: job `pages` публикует только `public-report`, запускается при push в `main`, `vars.PUBLISH_TEST_REPORT == 'true'` и успехе `report` (явные `needs`); права `pages: write`, `id-token: write` — только у него. Переменная не задана, пока нет «ок» владельца.
- Job `secrets`: gitleaks (образ по digest) по коммитам push/PR; ложные находки — в `.gitleaksignore` с комментарием. На PR изменение `.gitleaksignore` проходит только с меткой `secrets-ignore-approved` (её ставит владелец).

## 9. Развёртывание

- Разработка: на машине разработки порт 8000 занят production-сервером Mars API (его публикует Tailscale Funnel), поэтому dev-сайт ADRB слушает `127.0.0.1:8100` и никогда не 8000. Демо-стек поднимается отдельным проектом compose `adrb` (`-p adrb`), чтобы не пересекаться с контейнерами Mars API.
- Демо: домашний ноутбук рядом с Mars API (Docker Desktop + Tailscale Funnel), отдельное имя хоста. Детали — этап 7, решение `devops`.
- Production — после согласия правления АДРБ: VPS или хостинг общества, домен adrb.org, перенос контента и 301-редиректы.
- Адрес сайта и индексация (переменные окружения, `config/settings/base.py`):
  - `SITE_URL` — необязательная: строго `scheme://hostname[:port]` (схема `http` или `https`, без пути, query, фрагмента и `/` в конце). Проверяется при загрузке настроек: другой формат → `ImproperlyConfigured`, сайт не стартует. Из неё строятся абсолютные адреса (canonical, `og:url`, `og:image`, JSON-LD, `sitemap.xml`, RSS, ссылка `webcal://`) — функция `apps.core.seo.absolute_url`; пустая — адрес берётся из запроса (dev, тесты). На демо (этап 7) задаётся значением в окружении, код не меняется.
  - `SITE_ALLOW_INDEXING` — по умолчанию `false`: `robots.txt` отдаёт `Disallow: /` (демо копирует тексты adrb.org и не конкурирует с ним в поиске); `true` — `Disallow: /admin/` и ссылка на `sitemap.xml`. Включается при переезде на adrb.org (этап 8).
- Источники прогноза (переменные окружения, `config/settings/base.py`; в `.env.example` — закомментированы; в `config/settings/test.py` — те же значения явно; ADR 0009):
  - `SEVENTIMER_BASE_URL` — базовый адрес 7Timer, по умолчанию `https://www.7timer.info` (HTTPS с валидным сертификатом подтверждён 2026-11-22, `tests/fixtures/upstream/7timer/https_probe.md`). `http://www.7timer.info` — запасной вариант значением env, если сертификат сломается (код не меняется); допустим только потому, что запрос делает сервер (`scheduler`), а не браузер. Проверка TLS не отключается никогда. Ссылка на сайт 7Timer на странице (`SEVENTIMER_SITE_URL`) пока `http://www.7timer.info/` — главная по HTTPS не проверялась.
  - `OPEN_METEO_BASE_URL` — по умолчанию `https://api.open-meteo.com`.
  - Ключей у источников нет. Адреса сайтов источников и лицензии для ссылок на странице — константы в `apps/sky/sources/__init__.py`, не настройки.
- Снимки Марса (переменные окружения, `config/settings/base.py`; в `.env.example` — закомментированы с пояснением; в `config/settings/test.py` — явно; ADR 0010):
  - `MARS_API_BASE_URL` — адрес, по которому ходит `refresh_mars`. При загрузке настроек — та же проверка, что у `MARS_API_PUBLIC_URL` (пусто или `http(s)://…` без логина, пароля, query и fragment, иначе `ImproperlyConfigured` — сайт не стартует); пустая — ошибка только для команды (`ImproperlyConfigured` в `refresh_mars`, §7). На демо может быть внутренним (`http://host.docker.internal:8000`) — тогда ссылки посетителю от него не строятся (только `https://`).
  - `MARS_API_PUBLIC_URL` — необязательная: публичный адрес Mars API для ссылок посетителя «снимок в Mars API»; проверка при загрузке — как выше. Пустая — ссылки строятся от `MARS_API_BASE_URL`, если он `https://`. На демо задаётся, если `MARS_API_BASE_URL` внутренний (чек-лист демо, этап 7).
  - `MARS_IMAGE_HOSTS` — список хостов картинок через запятую, по умолчанию `mars.nasa.gov`; точное совпадение, без поддоменов. Проверяется при загрузке настроек: список не пуст, каждое значение — имя хоста (буквы, цифры, `-`, `.`; без схемы, порта, `*`), иначе `ImproperlyConfigured`. Сменит NASA хост — меняется значение, не код.
  - `MARS_API_ALLOW_PRIVATE_ADDRESS` — по умолчанию `false`: `refresh_mars` соединяется только с публичными адресами (ADR 0013), внутренний `MARS_API_BASE_URL` даёт отказ `blocked_address`. `true` — только когда `MARS_API_BASE_URL` внутренний на демо (`host.docker.internal`), и только вместе с сетевой изоляцией `scheduler` (этап 7). На 7Timer, Open-Meteo и картинки не действует. В `config/settings/test.py` — явно `False`.
- Prod-настройки (`config/settings/prod.py`; сайт не стартует, `ImproperlyConfigured` с именем настройки):
  - `DJANGO_SECRET_KEY` — обязательна, ≥ 50 символов, ≥ 5 уникальных и не заглушка из `.env.example` / `base.py`.
  - `config/settings/validation.py::validate_production_settings` (вызывается последней строкой `prod.py`, при `DEBUG=False`): `SITE_URL` — `https://`; `ALLOWED_HOSTS` не пуст, без `*` и без ведущей `.`; хост `SITE_URL` есть в `ALLOWED_HOSTS`; каждый `CSRF_TRUSTED_ORIGINS` — `https://` без `*`.
  - `DJANGO_READ_ENV_FILE` — по умолчанию `true`; `false` — `base.py` не читает локальный `.env` при любом `DJANGO_SETTINGS_MODULE` (тестовые настройки `.env` не читают никогда). Нужна проверкам prod-настроек в dev-контейнере и CI.
  - `manage.py check --deploy --settings config.settings.prod` с корректным env — допустимо только `security.W004` (HSTS), пока HSTS не включён на хосте (`DJANGO_HSTS_SECONDS`, этап 7). С `--fail-level WARNING` это значит: вывод — ровно `W004` и **ненулевой** код выхода (страж — AC-29 этапа 9). «Чисто» (код 0) — только с HSTS на демо, этап 7.
  - Сборка образа: `collectstatic` в `Dockerfile` загружает prod-настройки, поэтому шаг `RUN` получает фиктивные `SITE_URL=https://build.invalid`, `DJANGO_ALLOWED_HOSTS=build.invalid`, `DJANGO_CSRF_TRUSTED_ORIGINS=https://build.invalid` (вместе с ключом и БД) — только внутри этого `RUN`, в образ как `ENV` не попадают. Новая обязательная prod-настройка → добавить фиктивное значение туда же, иначе job `docker` красный.
- Заголовки безопасности:
  - `Permissions-Policy` — Django, `apps.core.middleware.PermissionsPolicyMiddleware` из `PERMISSIONS_POLICY` (`config/settings/base.py`): 15 функций, все запрещены (`=()`); заголовок, поставленный view, не перезаписывается.
  - CSP публичного сайта — **блокирующая** (этап 9, `stage-9-rest.md`): встроенный CSP Django 6.1 (`SECURE_CSP`, `SECURE_CSP_REPORT_ONLY = {}`) через `apps.core.middleware.SiteContentSecurityPolicyMiddleware` (подкласс `ContentSecurityPolicyMiddleware`); все источники `'self'`, `object-src`/`base-uri` `'none'`, `frame-ancestors 'none'`; без `report-uri`. Откат к Report-Only — обмен двух настроек. Следствия для шаблонов и статики: без inline-стилей и скриптов, `data:`-URI и внешних хостов (правило — `stage-9-rest.md` §7.2); страж — `e2e/test_csp_site.py`.
  - `/admin/` — своя **блокирующая** политика `ADMIN_CSP` с nonce (этап 9, ADR 0015) — подраздел «CSP админки» ниже.
  - `X-Frame-Options`: `DENY` из `prod.py`, `SAMEORIGIN` от Unfold на списках и формах админки. При наличии `frame-ancestors` браузеры игнорируют `X-Frame-Options`, поэтому фактическая защита от фреймов — `frame-ancestors` (`'none'` на сайте, `'self'` в админке, включая `/admin/login/`, где заголовок остаётся `DENY`); XFO — только для старых браузеров.
  - `/media/*` — блокирующая `default-src 'none'; sandbox` (`MEDIA_CSP`) + `X-Content-Type-Options: nosniff`: в dev — тот же middleware Django, на демо — Caddy (`infra/Caddyfile`, `handle_path /media/*`).
  - Caddy ставит только `nosniff` и убирает `Server`; `Permissions-Policy`, `Referrer-Policy` (`SecurityMiddleware`) и CSP страниц — от Django, Caddy их не ставит и не перезаписывает.
  - Inline-скриптов в публичных шаблонах нет (кроме данных `application/ld+json`): тема — блокирующий `static/js/theme-init.js`. htmx на страницах по умолчанию не грузится (доработка P2 2026-12-12, Р4): подключение — partial `templates/components/_htmx.html` (`<meta name="htmx-config">` с `includeIndicatorStyles`, `allowEval`, `allowScriptTags` — `false`, и `<script src="…vendor/htmx.min.js" defer>`), шаблон, которому нужен htmx, включает его в блок `{% block head_scripts %}` `base.html`; сейчас таких шаблонов нет. Файл `static/vendor/htmx.min.js` остаётся.
  - Декоративное движение (ADR 0016): только на главной, свои `static/js/sky.js`, `static/js/models.js` и `static/js/motion.js` (`defer`, без библиотек и CDN, CSP не ослабляется); `prefers-reduced-motion` — статичный кадр, пауза в скрытой вкладке и вне экрана, DPR ≤ 2; состояние для тестов — `data-sky-state`, `data-meteor-count`, `data-moon-f`; строки — в разметке через gettext; без JS страница полна по смыслу. Переключатель движения (дополнение ADR 0016, 2026-12-14): кнопка `motion-toggle` в герое главной, `localStorage['adrb-motion'] = 'off'` (иначе ключа нет), `theme-init.js` ставит `html[data-motion="off"]` до CSS, нажатие шлёт `document` событие `adrb:motion`; reduced-motion сильнее выбора, кнопка при нём скрыта.
  - Значок сайта — `static/img/favicon.svg` (`<link rel="icon" type="image/svg+xml">` в `base.html`). `/favicon.ico` (вне `i18n_patterns`, URL-имя `favicon`) — 301 на нехешированный `STATIC_URL + "img/favicon.svg"` (WhiteNoise отдаёт и его): адрес с хешем манифеста после смены значка исчез бы, а 301 кешируется надолго (Р5).
- Небо (ADR 0011): `SKYFIELD_EPHEMERIS_PATH` — путь к файлу эфемерид, по умолчанию выдержка в репозитории `apps/sky/data/de440s-excerpt.bsp` (менять — только для полного файла DE440s); нет файла — `sky.W001` в `manage.py check` и ошибка `refresh_sky`. Константы (не env): `SKY_DAYS_AHEAD = 60`, `SKY_BACKFILL_PER_RUN = 14`, `SKY_BATCH_NIGHTS = 31` (`config/settings/base.py`), границы `SKY_FIRST_NIGHT` = 2025-01-01, `SKY_LAST_NIGHT` = 2050-12-30 (`apps/sky/night.py`). `refresh_sky` в сеть не ходит; после первого развёртывания — один раз `refresh_sky --from 2025-01-01`.
- Исходящие запросы сервера (`scheduler`; браузер посетителя ходит только на свой хост): 7Timer, Open-Meteo, Mars API, с этапа 5 — `https://mars.nasa.gov` (только HTTPS, порт 443, до 24 скачиваний превью за запуск раз в 3 ч, без повторов). Ограничения исходящего трафика на демо (этап 7) должны пропускать эти хосты.
- Медиа: `scheduler` пишет превью снимков Марса в `MEDIA_ROOT` (`/app/media`), `web` и Caddy их отдают — `scheduler` и `web` обязаны видеть один `/app/media`. На демо (`docker-compose.yml`) — именованный том `adrb_media` у `web` и `scheduler`, у Caddy — только чтение (`/srv/media`); в dev (`docker-compose.dev.yml`) — общий bind-mount каталога проекта (`.:/app`) у обоих сервисов. Проверка — AC-41 этапа 5.
- Ресурсы (`docker-compose.yml`): `mem_limit` — `web` 1536m (gunicorn `--workers 3`; загрузка фото 49 Мп — до ~450 МБ на воркер), `scheduler` 1g (превью PNG до 50 Мп ~650 МБ), `db` 512m, `caddy` 128m. Меняется число воркеров — пересчитать `web`. Тело запроса (Caddy `request_body`): `/admin/*` — 70MB (обложка + 12 фото записи по 5 МиБ одним POST), остальное — 1MB (публичных POST нет). Меняется `PHOTO_MAX_BYTES` или `OBSERVATION_PHOTOS_MAX` — пересчитать (страж `tests/unit/test_infra_pins.py`).
- Образы: `FROM`, `COPY --from=` и `image:` в `Dockerfile`/`docker-compose.yml` — `тег@sha256:<digest индекса>`; обновление — Dependabot (`.github/dependabot.yml`, раз в месяц) или вручную перед `/release`; `docker-compose.dev.yml` не закрепляется (этап 9, `stage-9-rest.md` В3, В4).
- Фоновые обновления в dev: `scheduler` в `docker-compose.dev.yml` — в профиле compose `scheduler` и не стартует по `up` (иначе каждый запуск — живые запросы к 7Timer, Open-Meteo, Mars API и `mars.nasa.gov`). Включить: `docker compose -f docker-compose.dev.yml --profile scheduler up -d`. На демо (`docker-compose.yml`) `scheduler` работает всегда (ADR 0002, уточнения этапов 4 и 5). Расписание (`infra/crontab`, UTC): `refresh_openmeteo` — `7 * * * *`, `refresh_7timer` — `23 */3 * * *`, `refresh_mars` — `41 */3 * * *`, `refresh_sky` — `17 1 * * *`, `cleanup_media` — `53 2 * * *` (удаляет файлы медиа без ссылок из БД старше 24 ч; первый запуск на демо — вручную с `--dry-run` и просмотром вывода), `check_sources` — `29 * * * *`: тревога по `SourceStatus` (ADR 0018). Источник из `MONITORED_SOURCES` без строки, устаревший (`is_stale`) или с `consecutive_failures ≥ 3` → строка `ALERT …` в stderr и код 1 (видно в `docker compose logs scheduler`); та же тревога — красная плашка Unfold `ENVIRONMENT` в шапке админки для тех, у кого есть `core.view_sourcestatus`. Новый источник добавляется в `apps/core/monitoring.py::MONITORED_SOURCES`.
- Уязвимости зависимостей: `pip-audit` — dev-зависимость (`pyproject.toml`), в CI — job `audit` (по `uv export --no-dev`, с хешами).

### CSP админки

Включена на этапе 9 (ADR 0015, спецификация `docs/proposals/2026-12-13-stage9-showcase.md` §2.3): шаг А (Report-Only) пройден, действует шаг Б — **блокирующая** политика.

**Политика** (`config/settings/base.py`): `ADMIN_CSP` — блокирующая, `ADMIN_CSP_REPORT_ONLY = {}`. Директивы по порядку:

```
default-src 'self'; script-src 'self' 'unsafe-eval' 'nonce-<n>'; style-src 'self' 'unsafe-inline';
img-src 'self'; font-src 'self'; connect-src 'self'; frame-src 'self'; frame-ancestors 'self';
form-action 'self'; object-src 'none'; base-uri 'none'
```

`report-uri` нет. Откат к шагу А — обмен значений двух настроек; выключить совсем — обе `{}`.

**Как работает:**
- `apps.core.middleware.SiteContentSecurityPolicyMiddleware.process_response`: путь под `reverse("admin:index")` (с учётом script prefix) получает `build_policy(ADMIN_CSP, nonce)` и `build_policy(ADMIN_CSP_REPORT_ONLY, nonce)`; пустой dict — заголовка нет; заголовок, уже поставленный view, не перезаписывается; декораторы `csp_override` / `csp_report_only_override` у view имеют приоритет над настройками (та же семантика, что у родителя Django).
- Nonce вычисляется **принудительно** на каждом ответе админки: `LazyNonce` Django 6.1 до первого обращения ложен, и без этого на страницах без inline-скриптов (например, `/admin/login/`) `'nonce-…'` выпал бы из политики.
- Importmap редактора: Unfold рисует `{{ media }}` без nonce, поэтому `apps.core.admin_base.CSPNonceMediaMixin.render_change_form` (база `TranslatedModelAdmin`) заменяет `context["media"]` на `js_asset.media.Media.from_media(media, nonce=get_nonce(request))`. Своих шаблонов админки нет (условие ADR 0008).
- Публичный сайт и `/media/*` этим не затронуты (`SECURE_CSP_REPORT_ONLY`, `MEDIA_CSP`).
- `X-Frame-Options` не менялся: `/admin/login/` — `DENY`, списки и формы — `SAMEORIGIN` (Unfold). Фактически действует `frame-ancestors 'self'` (браузеры игнорируют XFO при `frame-ancestors`) — §9, «Заголовки безопасности».

**Проверки:**
- views (`tests/views/test_admin_csp.py`, `tests/views/admin_csp_urls.py`): директивы и порядок, nonce разный на каждый ответ и ≥ 22 символов, ровно один `<script type="importmap" nonce>` с nonce заголовка на формах `Event`/`Post`, без importmap на `Person`; заголовок view не перезаписывается; `csp_override` уважается; публичный сайт и `/media/` без изменений; `X-Frame-Options`.
- e2e: `e2e/test_admin_csp.py` — сборщик `securitypolicyviolation` (`COLLECTOR`, `e2e/conftest.py`) на практически всех страницах админки (вход, `/admin/`, списки, формы `Event`/`Post` с вводом в редактор во вкладках `sr`/`en` и сохранением, `Person` с загрузкой фото, модальное окно связанного объекта, командная панель), обе темы, `sr`/`en` → 0 нарушений, `disposition == "enforce"`. Плюс все остальные `e2e/test_admin_*.py` и сценарии «админка → сайт» зелёные под блокирующей политикой.
- **Правило обновления:** при обновлении Unfold, `django-prose-editor`, `django-js-asset` или Django инвентарь ниже проходится заново и обязательно прогоняются views-тест nonce importmap (AC-20 этапа 9) и e2e-страж (AC-25/AC-27 этапа 9). Красный страж — обновление не принимается, политика не ослабляется без нового решения.

**Следствие `'unsafe-eval'` для санитайзера:** в админке исполняются выражения Alpine (`x-*`) и htmx (`hx-*`) из разметки. Поэтому санитайзер `apps/core/html.py` **никогда** не пропускает атрибуты `x-*`, `hx-*`, `on*` и `style` — иначе текст статьи, показанный в админке (превью, редактор), стал бы исполняемым кодом. Страж — `tests/unit/test_html_sanitizer.py` (`test_sanitize_html_strips_alpine_htmx_and_inline_attributes`). Расширять `ALLOWED_ATTRIBUTES` — только с проверкой этого правила.

**Ужесточение позже:** если Unfold даст CSP-сборку Alpine (без `new Function`) — пересмотреть `'unsafe-eval'` (и гипотезу про `htmx.config.allowEval = false` ниже). `style-src 'unsafe-inline'` остаётся, пока Alpine и редактор ставят атрибут `style`.

**Инвентарь** Unfold 0.110.1 + `django-prose-editor` + modeltranslation (задача #15, шаг 0 и security-ревью, 2026-11-21; спецификация `docs/proposals/2026-11-21-admin-unfold.md` §6.6а; ADR 0008, условие 8; уточнён 2026-12-13). На нём основана политика выше.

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
- **Гипотеза (не проверена в браузере):** файл в `UNFOLD["SCRIPTS"]` с `htmx.config.includeIndicatorStyles = false; htmx.config.allowEval = false;` (стили `.htmx-indicator` — в `static/css/admin.css`) убирает `<style>` и `eval` htmx без своих шаблонов; `'unsafe-eval'` для Alpine остаётся. На этапе 9 не проверялась: принятая политика её не требует (`'unsafe-eval'` и `style-src 'unsafe-inline'` всё равно нужны Alpine и редактору). Вернуться к ней вместе с CSP-сборкой Alpine.
- **Фреймы.** Unfold ставит `@xframe_options_sameorigin` на `changelist_view`/`changeform_view` (`unfold/admin.py:106,119`) и открывает «добавить связанный объект» (`a.related-widget-wrapper-link`, `a.related-lookup`) в `<iframe class="related-modal-frame">` (`unfold/static/unfold/js/app.js:75-120`) → на списках и формах `X-Frame-Options: SAMEORIGIN` вместо `DENY` из `prod.py`. Политика: на `/admin/` — `frame-src 'self'`, `frame-ancestors 'self'`; на остальном сайте — `frame-ancestors 'none'`. Caddy не ставит `X-Frame-Options` поверх ответа Django на `/admin/*` (иначе модальные окна связанных объектов сломаются).
- **Прочие директивы для `/admin/`:** `script-src 'self' 'unsafe-eval'` + хеш/nonce importmap, `style-src` — по пункту об inline-стилях, `connect-src 'self'`, `font-src 'self'`, `img-src 'self'`, `form-action 'self'`, `frame-src 'self'`, `frame-ancestors 'self'`. Политика для `/admin/` отдельная от публичного сайта.
- **Порядок включения:** сначала `Content-Security-Policy-Report-Only` (вход, `/admin/`, списки, формы `Event`/`Post`/`Person`, `User`, обе темы, модальное окно связанного объекта), затем — блокирующая. Выполнено на этапе 9 (шаги А и Б, 2026-12-13).
- **Известное поведение пакета (не CSP, в обзор этапа 7):** `/admin/search/` с нечисловым или выходящим за границы `page` → 500 (`unfold/sites.py:291-292`, только для вошедших); поиск кэширует результаты 5 минут на пользователя. Консоль: «Permissions policy violation: unload» — от jQuery штатной админки, не Unfold.
- **Вендоренный JS для обзора уязвимостей этапа 7:** htmx 2.0.4, Alpine.js 3.16.1, Chart.js 4.4.0 (в пакете Unfold); jQuery штатной админки и jQuery UI из `static/vendor/`.

## 10. Решения (ADR)

Решения, которые трудно откатить, — в `docs/adr/NNNN-название.md`:
- [0001](adr/0001-django-monolith.md) — Django-монолит (шаблоны + HTMX + Django admin) вместо Wagtail headless + Next.js (2026-11-20, решение владельца).
- [0002](adr/0002-scheduled-commands.md) — фоновые обновления командами `refresh_*` по расписанию (supercronic), без Celery и Redis (уточнено на этапе 4: dev-`scheduler` в профиле compose, поля `core.SourceStatus`, идемпотентность прогноза через `content_hash`; на этапе 5: upsert снимков Марса по `api_id` с заменой набора марсохода, транзакция на марсоход у `refresh_mars`, ключи `mars` и `mars-images`, расписание `41 */3 * * *`; на этапе 6: `refresh_sky` без сети, `17 1 * * *`, досчёт прошлого и `--from`, строки неба не удаляются, команды прогноза пишут архив `ForecastRecord`).
- [0003](adr/0003-latin-by-transliteration.md) — латиница `/sr-latn/` генерируется транслитерацией ответа, не хранится; `.ics`, RSS и Google-ссылка транслитерируются при генерации (уточнено на этапе 3).
- [0004](adr/0004-admin-theme.md) — штатный Django admin на этапе 0, тема Unfold — оценка на этапе 2. Заменён 0005.
- [0005](adr/0005-admin-theme-evaluation-stage-3.md) — штатная тема админки до этапа 3; Unfold оценивается на этапе 3 вместе с редактором текста (2026-11-21, решение владельца). Заменён 0008.
- [0006](adr/0006-photos-imagefield-media.md) — фото в моделях: `ImageField` + Pillow, файлы на томе media, без миниатюр (2026-11-21, решение владельца; уточнено на этапе 3: обложки `Event`/`Post`, общий `apps/core/images.py`).
- [0007](adr/0007-rich-text-prose-editor-nh3.md) — текст статей: `django-prose-editor` в админке + санитизация `nh3` при сохранении и при выводе, HTML в `TextField`, без изображений в тексте (2026-11-21, решение владельца).
- [0008](adr/0008-admin-theme-unfold.md) — тема админки Unfold по итогам спайка этапа 3; вводится отдельной задачей до этапа 7 с условиями внедрения (тесты, переводы, тёмная тема вкладок и редактора, 360 px, `next` на логине, mypy, CSP этапа 7) (2026-11-21, решение владельца). Введено 2026-11-21 (задача #15): условия 1–7 выполнены, инвентарь CSP — §9.
- [0009](adr/0009-forecast-cache.md) — прогноз для наблюдений: кэш 7Timer и Open-Meteo в БД (`ForecastSnapshot` с сырым ответом и `content_hash`, `ForecastPoint` в UTC, `core.SourceStatus`), хранение 7 дней с очисткой только после успеха, вердикт при запросе страницы без кэша, деградация «ажурирано пре …», 7Timer по HTTPS (HTTP — запасной, только с сервера), Open-Meteo в UTC с указанием CC BY 4.0, dev-`scheduler` по профилю (2026-11-22, решение владельца; этап 4). Уточнение этапа 6: архив `ForecastRecord` — последний прогноз до начала окна, не чистится.
- [0010](adr/0010-mars-photo-cache.md) — снимки Марса: кэш кадров `MarsPhoto` (набор последнего непустого ответа, upsert по `api_id`), отбор «один кадр на группу камер» при запросе страницы, локальные превью ≤ 800 px — скачивает `refresh_mars` только с `MARS_IMAGE_HOSTS` (HTTPS, ≤ 10 МБ, ≤ 50 Мп, перекодирование в JPEG без метаданных), браузер ходит только на свой хост; `SourceStatus` `mars` и `mars-images`; предел ответа Mars API 2 МБ; ссылки от `MARS_API_PUBLIC_URL` (2026-11-22, решение владельца; этап 5).
- [0011](adr/0011-sky-tonight-cache.md) — небо над Белградом: `refresh_sky` раз в сутки считает ночи в `SkyTonight` + `SkyPlanet` (62 вперёд + досчёт прошлого с 2025-01-01), строки не удаляются, страница не считает; выдержка DE440s 2025–2050 в репозитории, без сети; определения горизонта как у USNO, эталоны — JPL Horizons; Месец и сумерки — пометка у дня прогноза, вердикт не меняется; архив прогноза `ForecastRecord` (2026-11-30, решение владельца; этап 6).
- [0012](adr/0012-observation-posts-and-post-author.md) — записи о наблюдениях и автор записи блога: признак `Post.observed_night`, фото `ObservationPhoto` (ADR 0006, до 12 на запись, `credit` обязателен), карточка ночи из `SkyTonight` и архива `ForecastRecord` только из БД (уточнение 0009/0011: архив прогноза показывается на сайте), отбор `/blog/posmatranja/`; автор — `Post.author` → `User` (`SET_NULL`) + `core.UserProfile.role`, гостевой `author_name`, имя и роль задаёт суперпользователь, прав `auth.*` у групп нет (2026-12-03, решение владельца; этап Р4).
- [0013](adr/0013-outbound-public-address-guard.md) — исходящие запросы источников: одна фабрика `make_source_http_client`, проверка публичного адреса на уровне соединения (свой `httpcore` network backend, без окна DNS rebinding), `trust_env=False`, `Accept-Encoding: identity` и отказ от сжатых ответов; внутренний адрес — только Mars API по `MARS_API_ALLOW_PRIVATE_ADDRESS`; `httpx>=0.28,<0.29` (2026-12-12, решение владельца; этап 9).
- [0014](adr/0014-test-report-showcase.md) — отчёт тестов: полный (приватные артефакты CI) и публичный (`reports/public/`: сводка без исходников, трейсбеков и HTML Lighthouse, таблица покрытия и оценок Lighthouse, свои SVG-бейджи), публикация на GitHub Pages только через переменную `PUBLISH_TEST_REPORT` после «ок» владельца, без внешних сервисов покрытия и бейджей; `pytest-cov` в `uv.lock`, покрытие с ветвями; Lighthouse CI (`@lhci/cli` из lock-файла) на стеке `web` + `db` + `caddy` без `scheduler`, четыре категории ≥ 0,9 на мобильном (2026-12-13, решение владельца; этап 9).
- [0015](adr/0015-admin-csp.md) — CSP админки: своя блокирующая политика `ADMIN_CSP` в том же middleware Django, nonce importmap редактора из `render_change_form` (`js_asset.Media.from_media`) без своих шаблонов, `'unsafe-eval'` и `style-src 'unsafe-inline'` только для `/admin/`, `frame-ancestors 'self'`; санитайзер никогда не пропускает `x-*`, `hx-*`, `on*`, `style`; e2e-страж и повторный инвентарь при обновлении Unfold, редактора, `django-js-asset`, Django (2026-12-13, решение владельца; этап 9).
- [0016](adr/0016-decorative-motion.md) — декоративное движение: canvas-небо и SVG-модели только на главной, свои статические `sky.js`/`models.js` без библиотек под CSP `'self'`, reduced-motion — статичный кадр, пауза вне экрана, DPR ≤ 2, состояние в `data-*`, модели декоративные или с пометкой «илустрација», текст Луны — данные ночи (2026-12-13, решение владельца; доработка «Клуб уживо»); дополнение 2026-12-14 — переключатель движения на главной (`localStorage['adrb-motion']`, `html[data-motion="off"]`, событие `adrb:motion`, reduced-motion сильнее выбора); дополнение 2026-12-15 — «Месечеве мене» на `/nebo/` (`moon-month.js`, форма Луны с сервера `moon_lit_path`, `data-moon-month-state`, те же правила движения).
- [0017](adr/0017-photo-credit-and-demo-media.md) — авторство фото: поля `*_credit`/`*_license`/`*_source_url` у `Person`, `Telescope`, `Post`, `Event` (и `license`/`source_url` у `ObservationPhoto`), список `PhotoLicense`, автор обязателен при фото, строка авторства всегда видна; демо-набор медиа — манифест `content/demo/media.json` в git, файлы вне git и образа, команда `load_demo_media` только при `DEMO_CONTENT_ENABLED`, снятие `--remove` по `source_url`, без заместителей и без NASA/JPL (2026-12-15, решение владельца; доработка «Демо-наполнение»).
- [0018](adr/0018-source-monitoring.md) — тревога по источникам без внешних сервисов: команда `check_sources` ежечасно в `scheduler` (stderr `ALERT …`, код 1) и красная плашка Unfold `ENVIRONMENT` в админке; причины `missing`/`stale`/`failures` (`ALERT_FAILURES = 3`) по фиксированному `MONITORED_SOURCES` со стражем; почта и внешняя проверка — этап 7 (2026-12-15, решение владельца; этап 9, `stage-9-rest.md`).
