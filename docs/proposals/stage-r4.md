# Этап Р4. Записи о наблюдениях (и автор записи блога) — спецификация

Статус: одобрено владельцем 2026-12-03 (все 7 вопросов — по рекомендациям; передано из основной сессии)
Автор: architect. База: `0cbc34d`. Issue: нет (создаст тимлид).

## 0. Цель и границы
- **Цель:** член общества публикует в блоге запись о наблюдении — фотографии с подписью, описанием и автором снимка и «ночь наблюдения»; под текстом посетитель видит небо той ночи (сумерки, Месец, планеты) и что обещал прогноз (вердикт значком и текстом, причины) с честными состояниями «нет данных». У каждой записи блога автор — учётная запись волонтёра: «Име Презиме (улога)».
- **Входит:**
  - поле `blog.Post.observed_night` (признак записи о наблюдении) и модель `blog.ObservationPhoto` (несколько фото, инлайн в админке записи);
  - сервис `apps/sky/archive.py` — данные карточки ночи из `SkyTonight`/`SkyPlanet`/`ForecastRecord` (только БД);
  - карточка ночи и галерея на странице записи; отбор `/<lang>/blog/posmatranja/` (`blog:observations`); пометка «посматрање» в карточке записи; ссылка со страницы «Небо» (`/<lang>/nebo/?datum=…`) на записи этой ночи;
  - автор записи: `blog.Post.author` (FK на `User`), профиль `core.UserProfile` с переводимой ролью; показ на странице записи, в карточке, JSON-LD, RSS (требование владельца, передано тимлидом 2026-12-03; касается **всех** записей);
  - права групп на новую модель фото; инструкция волонтёров; демо-запись о наблюдении «(пример)» без фото;
  - макет карточки и галереи (`designer`), шаблоны и CSS, тесты всех слоёв, e2e с axe.
- **Не входит:**
  - миниатюры/превью фото, лайтбокс, JS-галерея (ADR 0006: без миниатюр; полноразмерные `<img loading="lazy">`);
  - блок записей о наблюдениях на главной (решение 4 — не нужен до показа клубу; можно в Р6 по отзыву клуба);
  - собственная страница профиля волонтёра в админке (решение 9 — вопрос 1 владельцу);
  - лимит размера тела запроса в Caddy для загрузки многих фото — вход этапа 7 (локальный показ, `devops`; см. §8);
  - фактическая погода прошлых ночей (архива наблюдённой облачности нет; показываем только **прогноз**).
- **Готово, когда:** (`docs/PLAN.md`, Р4, с уточнениями) волонтёр группы «Уредник садржаја» создаёт в админке запись с ночью наблюдения и фото — на странице записи видны фото с `credit`, карточка неба и архивного прогноза той ночи во всех состояниях раздела 6.4; запись видна в отборе блога и по ссылке со страницы «Небо»; автор показан по правилам 6.6; AC-1…AC-46 зелёные; `/check`, e2e, axe, «без внешних запросов» зелёные; скриншоты (3 языка × 2 темы × 360 px) приняты владельцем.

## 1. Факты
1. `Post` — одна обложка `cover` (+ `cover_width/height`, `cover_alt` переводимое), тип `kind` ∈ `news|blog`, автор — текстовое переводимое `author_name` (`apps/blog/models.py`). JSON-LD: `@type` по `kind`, `image` — обложка, `author` — `Person(author_name)` или организация (`apps/blog/views.py::_post_jsonld`). RSS: `item_author_name` = `author_name` (`apps/blog/feeds.py`).
2. Маршруты блога: `blog/`, `blog/rss.xml`, `blog/tag/<slug>/`, `blog/<slug>/` (`apps/blog/urls.py`). Путь `blog/posmatranja/` без защиты перекрыл бы запись со слагом `posmatranja`; слаг генерируется из заголовка, «Посматрања» → `posmatranja` вполне вероятен.
3. Фото: `apps/core/images.py` — `FileExtensionValidator(PHOTO_EXTENSIONS)`, `validate_photo_size` (5 МБ), `validate_photo_image` (формат = расширение, ≤ 50 Мп, целостность), `sanitize_photo_upload` (перекодирование без EXIF, поворот по ориентации), `stored_photo_name` + `delete_file_after_commit` (удаление старого файла после коммита), `random_image_path` (`<folder>/<uuid4>.<ext>`). ADR 0006: без миниатюр, том media.
4. `load_content` запрещает поля `photo`/`cover` в фикстурах контента (`_read_objects`) и проверяет конфликты pk/слагов демо (`_demo_conflicts`); `DEMO_FIXTURES = ("schedule", "events", "blog")`, имена файлов можно передать аргументами. Демо уже загружено в dev-БД (журнал Р2) — повторная загрузка `blog.json` упадёт на конфликте по замыслу.
5. `SkyTonight.date` — дата вечера; строки не удаляются; диапазон эфемерид `SKY_FIRST_NIGHT = 2025-01-01` … `SKY_LAST_NIGHT = 2050-12-30` (`apps/sky/night.py`); прошлые ночи досчитываются по 14 за запуск (`refresh_sky`), значит в диапазоне ночь может временно отсутствовать.
6. `sky_overview` строит `NightView` приватной `_night_view(row)` (`apps/sky/tonight.py`); партиалы `sky/_sky_twilight|_sky_moon|_sky_planets.html` — полноразмерные секции с `h2` и фиксированными `id` (`sky-tw-title` …).
7. `ForecastRecord` пишется только `record_forecasts` для дней из `_days_for` — **только пт/сб** (`OBSERVING_WEEKDAYS = (5, 6)`), только при наличии окна `OpeningHours`, не для `no_data`; до начала окна обновляется, после — заморожен (`apps/sky/services.py`). Архив существует с этапа 6 (2026-11-30): более ранние пт/сб записей не имеют. `reasons` — JSON `[{code, cloud, wind, source}]`; текст — `formatting.reason_text(Reason)`, неизвестный код → `ValueError` (на странице было бы 500). `moon_note` — код или `""`, текст — `tonight.moon_note_view(code, illumination)` (освещённость — из `SkyTonight`).
8. Значок вердикта `components/verdict_badge.html` читает `day.state` и `day.state_label`; состояния `go|maybe|no_go|no_data|no_session`, `neutral` — пунктир (`design/README.md`, verdict-badge). Подписи — `formatting.verdict_label`.
9. Группы (`apps/core/groups.py`): «Уредник садржаја» — 14 прав (events.event ×4, blog.post ×4, blog.tag ×4, mars.marsphoto change+view), «Управа» — 41 (редактор + society ×24 + sitesettings ×2 + view_sourcestatus); прав `auth.*` нет ни у одной группы. `User` — стандартный (`AUTH_USER_MODEL` не задан), `UserAdmin` в `apps/core/admin.py`; учётки — `create_volunteer`.
10. `MODELTRANSLATION_FALLBACK_LANGUAGES = {"default": ("sr",)}` (`config/settings/base.py`); `apps/core/transliteration.cyr_to_lat` есть.
11. Реальный контент `content/blog.json` содержит запись с `author_name` «Бранко Миловановић» / «Branko Milovanović» — внешний (гостевой) автор без учётки. Демо-записи (`content/demo/blog.json`) — `author_name` пустой.
12. Инструкция волонтёров §5, строка про «Аутор»: «[проверити: питање 20 — да ли се приказује име или „Друштво“]» — требование владельца этого этапа отвечает на вопрос 20 `docs/CONTENT.md` (тимлиду — отметить).
13. `ARCHITECTURE.md` §4 о `ForecastRecord`: «На сайте пока не показывается» — этап это меняет (обновит architect после «ок»).
14. Внешних данных этап не требует: всё — из БД; фото загружаются волонтёром.

## 2. Критерии приёмки
Время в тестах зафиксировано: `now = 2026-12-05T21:00:00Z` (суббота, 22:00 Белград), если не сказано иначе. Тексты — msgid из 6.7 (в `sr` — после перевода `content-editor`).

### Модель, миграции, админка, права
| AC | Вход → результат | Кто проверяет | Слой теста |
|---|---|---|---|
| AC-1 | `migrate blog 0001` после `0002_observations_and_author`, затем снова `migrate` → без ошибок; таблица `blog_observationphoto` и колонки `observed_night`, `author_id` исчезают и появляются; то же для `core 0005_userprofile` ↔ `0004` | qa-engineer | integration |
| AC-2 | `Post(observed_night=<сегодня по Белграду>)`.full_clean() → ок; `<завтра>` → `ValidationError` на `observed_night`, code `observed_night_future`; `1900-01-01` → ок; `1899-12-31` → code `observed_night_too_early`; `None` → ок (обычная запись) | qa-engineer | unit |
| AC-3 | граница суток: `now = 2026-12-05T22:59:59Z` (23:59:59 Белград) → `2026-12-05` ок, `2026-12-06` — ошибка; `now = 2026-12-05T23:00:00Z` → `2026-12-06` ок | qa-engineer | unit |
| AC-4 | `ObservationPhoto` с PNG 1×1, `alt_sr`, `credit_sr` → сохраняется в `blog/observations/<32 hex>.png`, `image_width/height` заполнены; JPEG с EXIF (GPS, ориентация 6) → в сохранённом файле EXIF нет, изображение повёрнуто | qa-engineer | integration |
| AC-5 | загрузка через инлайн админки: файл 5 МБ + 1 байт → ошибка «larger than 5 MB»; `.jpg` с PNG внутри → «does not match»; обрезанный JPEG → «not a valid image»; запись и фото не сохранены, ответ 200 с ошибкой формы | qa-engineer | views |
| AC-6 | `alt_sr` пустой или `credit_sr` пустой → ошибка поля; `caption` пустой → ок | qa-engineer | unit |
| AC-7 | админка: запись без `observed_night` + 1 фото в инлайне → ошибка формсета code `photos_need_night`, ничего не сохранено; у сохранённой записи с фото очистить `observed_night` → та же ошибка | qa-engineer | views |
| AC-8 | админка: 12 форм фото (`OBSERVATION_PHOTOS_MAX = 12`) → сохраняется; POST с 13 заполненными формами (подделанный `TOTAL_FORMS`) → ошибка формсета, ничего не сохранено | qa-engineer | views |
| AC-9 | замена файла фото → старый файл удалён после коммита, новый на месте; удаление фото → файл удалён; удаление записи с 3 фото → все 3 файла удалены; откат транзакции → файлы не удалены | qa-engineer | integration |
| AC-10 | `sync_volunteer_groups()` → «Уредник садржаја» 18 прав (+ `blog.{add,change,delete,view}_observationphoto`), «Управа» 45; ни у одной группы нет `auth.*` и `core.*_userprofile` | qa-engineer | integration |
| AC-11 | учётка группы editor: `GET /admin/blog/post/add/` → 200, есть инлайн фото (`#observation_photos-group` или эквивалент Unfold) и поле `observed_night`; список записей: колонка `observed_night`, фильтр «Посматрање: да/не» (`observation`) отбирает верно | qa-engineer | views |
| AC-12 | `Post` со слагом `posmatranja`: автогенерация из заголовка «Посматрања» → слаг `posmatranja-2` (зарезервированный пропускается); ручной ввод `posmatranja` → ошибка поля code `slug_reserved` | qa-engineer | unit |

### Автор записи (все записи)
| AC | Вход → результат | Кто проверяет | Слой теста |
|---|---|---|---|
| AC-13 | `post_author(post)` (таблица 6.6): `author` с `first_name="Петар"`, `last_name="Петровић"`, `profile.role_sr="члан друштва"` → в `sr` `label == "Петар Петровић (члан друштва)"`, `name == "Петар Петровић"`, `role == "члан друштва"` | qa-engineer | unit |
| AC-14 | тот же автор в `en`, `role_en="society member"` → `"Petar Petrović (society member)"`; `role_en` пустой → `"Petar Petrović"` (без скобок); имя введено латиницей → в `en` без изменений | qa-engineer | unit |
| AC-15 | `author` без профиля или с пустой ролью → `"Петар Петровић"`; `first_name` пустой или `last_name` пустой/пробелы → `post_author` = `None` (логин не выводится нигде на странице — проверка: `username` отсутствует в HTML) | qa-engineer | unit + views |
| AC-16 | `author=None`, `author_name_sr="Бранко Миловановић"` → `label == "Бранко Миловановић"`, `role == ""`; `author=None`, `author_name` пуст → `None` | qa-engineer | unit |
| AC-17 | `full_clean()` с `author` и непустым `author_name_sr` (или `_en`) → ошибка code `author_conflict` | qa-engineer | unit |
| AC-18 | `GET /sr/blog/<slug>/` автора из AC-13 → `[data-testid=post-author]` содержит «Петар Петровић (члан друштва)»; `/sr-latn/…` → «Petar Petrović (član društva)»; `/en/…` → «Petar Petrović (society member)»; карточка в `/sr/blog/` → `[data-testid=post-card-author]` с тем же текстом | qa-engineer | views |
| AC-19 | JSON-LD записи: `author == {"@type": "Person", "name": "Петар Петровић", "jobTitle": "члан друштва"}`; без роли — без `jobTitle`; `post_author` = `None` → `author` = организация (как сейчас) | qa-engineer | views |
| AC-20 | RSS: `<author>`/`dc:creator` элемента = «Петар Петровић» (без роли); `None` → элемента автора нет | qa-engineer | views |
| AC-21 | админка: `GET /admin/blog/post/add/` под учёткой `urednik-test` → поле `author` предзаполнено этой учёткой; варианты — только активные `is_staff`-пользователи; у существующей записи предзаполнения нет (значение из БД) | qa-engineer | views |
| AC-22 | удаление пользователя-автора → запись остаётся, `author_id` = NULL, на странице автора нет | qa-engineer | integration |
| AC-23 | `create_volunteer petar --group editor --first-name Петар --last-name Петровић --role-sr "члан друштва" --role-en "society member"` → у пользователя имя, фамилия, `profile.role_sr/role_en`; повторный запуск с другим `--role-sr` обновляет роль; без флагов — поведение Р2 не меняется | qa-engineer | integration |
| AC-24 | `/admin/auth/user/<id>/change/` под суперпользователем → инлайн «Профил» с вкладками SR/EN поля `role`; под editor/board → 403 (прав `auth.*` нет) | qa-engineer | views |
| AC-25 | список `/sr/blog/` с 10 записями разных авторов → число SQL-запросов не зависит от числа записей (`select_related("author__profile")`) | qa-engineer | views |

### Страница записи о наблюдении
| AC | Вход → результат | Кто проверяет | Слой теста |
|---|---|---|---|
| AC-26 | запись с `observed_night=2026-11-28` → `[data-testid=post-observed-night]` с `<time datetime="2026-11-28">` и текстом «Ноћ посматрања: 28. новембар 2026.» (en: «Observing night: 28 November 2026») | qa-engineer | views |
| AC-27 | 3 фото с `sort_order` 2, 0, 1 → в `[data-testid=observation-gallery]` три `[data-testid=observation-photo]` в порядке 0, 1, 2; у каждого `img[alt]` = `alt` языка, `[data-testid=observation-photo-caption]` (если подпись есть), `[data-testid=observation-photo-credit]` с «Фото: <credit>» всегда; `width`/`height` у `img` заданы | qa-engineer | views |
| AC-28 | порядок блоков в `<article>`: `post-body` → `observation-gallery` → `observation-night` → `post-tags` | qa-engineer | views |
| AC-29 | запись без `observed_night` → нет `observation-night`, `observation-gallery`, `post-observed-night`; разметка как до этапа (регресс) | qa-engineer | views |
| AC-30 | **небо есть** (`SkyTonight` 2026-11-28 + 5 `SkyPlanet`) → `[data-testid=observation-sky][data-state=available]`: 4 строки `[data-testid=observation-sky-event]` с `data-kind` `sunset`, `astronomical_dusk`, `astronomical_dawn`, `sunrise` и временем HH:MM по Белграду; `[data-testid=observation-moon][data-phase=…]` с фазой и «NN %»; видимые планеты — `[data-testid=observation-planet][data-body=…]` с `when_label`, порядок как на странице «Небо»; ни одной видимой — `[data-testid=observation-planets-none]`; пометка «расчёт, а не наблюдение» и ссылка Skyfield `[data-testid=observation-sky-source]`; ссылка `[data-testid=observation-sky-link]` на `/sr/nebo/?datum=2026-11-28` | qa-engineer | views |
| AC-31 | **ночь вне диапазона** (`observed_night=2024-12-31`; и `2050-12-31` недостижима из-за AC-2 — проверяется unit-тестом сервиса с `now` в 2051 г.) → `observation-sky[data-state=out_of_range]`, `[data-testid=observation-sky-message]` «Небо се рачуна за ноћи у периоду 1. јануар 2025 – 30. децембар 2050.» (en: «The sky is calculated for nights from 1 January 2025 to 30 December 2050.»; *правка тимлида после одобрения, 2026-12-03: даты — общим `format_long_date` в именительном падеже, как на странице «Небо»; пробелы — какие даёт `format_long_date`*), нет `observation-sky-link`; ни одного запроса к `SkyTonight` | qa-engineer | views + unit |
| AC-32 | **неба в БД нет** (ночь 2026-11-28 в диапазоне, строки нет) → `data-state=missing`, сообщение «Небо ове ноћи још није израчунато.», ссылка `observation-sky-link` есть | qa-engineer | views |
| AC-33 | **прогноз есть, окончательный** (`ForecastRecord(night=2026-11-28, verdict=no_go, reasons=[{"code":"cloudy","cloud":85,"source":"Open-Meteo"}], window 18:00–21:00 Белград, computed_at 2026-11-28T16:40Z)`, `now` после окна) → `[data-testid=observation-forecast][data-state=available][data-final=true]`: `verdict-badge` с классом `verdict-no`, значком `#i-no` и текстом «Не посматрамо»; `[data-testid=observation-reason][data-code=cloudy]` «Облачно: 85 % облачности (Open-Meteo).» (sr-перевод msgid); `[data-testid=observation-forecast-window]` «Прогноза за 18:00–21:00»; `[data-testid=observation-forecast-computed]` «Последња прогноза пре посматрања: 28. новембар у 17:40»; ссылки источников `[data-testid=observation-forecast-source]` 7Timer и Open-Meteo (+ лицензия CC BY 4.0), только у источников с `*_fetched_at` не NULL | qa-engineer | views |
| AC-34 | `verdict=go` → `verdict-ok`, «Посматрамо»; `maybe` → `verdict-maybe`, «Под знаком питања»; `moon_note="moon_bright"` при `SkyTonight.moon_illumination=78` → `[data-testid=observation-moon-note][data-code=moon_bright]` с текстом `moon_note_text`; `moon_note` при отсутствии `SkyTonight` → пометки нет, ошибки нет | qa-engineer | views |
| AC-35 | **прогноз ещё не окончательный**: `observed_night=2026-12-05`, запись с `window_start=2026-12-05T17:00Z`, `now=2026-12-05T15:00Z` → `data-final=false`, `observation-forecast-computed` «Прогноза се може променити до почетка посматрања у 18:00.» | qa-engineer | views |
| AC-36 | **ночь не пт/сб** (`observed_night=2026-11-26`, четверг, записи нет) → `observation-forecast[data-state=not_observing_day]`, значок `verdict-neutral` «Нема јавног посматрања», сообщение «Прогноза се чува само за петак и суботу, када је опсерваторија отворена.»; нет ссылок источников | qa-engineer | views |
| AC-37 | **прогноз не сохранён** (пт/сб `2026-11-21`, записи нет) → `data-state=missing`, значка нет, `[data-testid=observation-forecast-message]` «Прогноза за ову ноћ није сачувана.» | qa-engineer | views |
| AC-38 | `reasons` с неизвестным кодом или элементом не-словарём → такие причины пропущены, остальные показаны, ответ 200, предупреждение в лог `apps.sky.archive` | qa-engineer | unit |
| AC-39 | `night_archive(day, now)` (6.4) — таблица состояний 6.4 целиком, включая `SKY_LAST_NIGHT` и `SKY_FIRST_NIGHT` (границы включительно), без БД-запросов для `out_of_range`; страница записи — не более N+6 запросов, без сетевых вызовов (`respx` в режиме «запрещено всё») | qa-engineer | unit + views |

### Отбор, небо, SEO, контент
| AC | Вход → результат | Кто проверяет | Слой теста |
|---|---|---|---|
| AC-40 | `GET /sr/blog/posmatranja/` → только видимые записи с `observed_night` (черновик и будущая — нет), порядок `-observed_night, -published_at, -pk`, по 10 на страницу; в карточке `[data-testid=post-card-observed-night]`; пусто → `[data-testid=blog-observations-empty]`; навигация `[data-testid=blog-filter]` со ссылками `blog-filter-all` и `blog-filter-observations`, у активной `aria-current="page"`; на `/sr/blog/` активна `blog-filter-all` | qa-engineer | views |
| AC-41 | `GET /sr/nebo/?datum=2026-11-28` при двух видимых записях этой ночи и одной — черновике → `[data-testid=sky-observations]` с двумя `[data-testid=sky-observation-link]` (порядок `-published_at`); ночи без записей → блока нет; неверный `datum` → блок для ночи по умолчанию; *(правка тимлида после одобрения, 2026-12-03)* ночь с записями, но без строки `SkyTonight` → блок есть рядом с `sky-empty` | qa-engineer | views |
| AC-42 | og:image и JSON-LD `image`: есть `cover` → обложка; нет обложки, есть фото → первое по `sort_order` (+ `og:image:width/height` фото); нет ни того, ни другого → нет. RSS и sitemap записей — без изменений; `blog:observations` есть в sitemap статических страниц | qa-engineer | views |
| AC-43 | `load_content --demo observations` → запись `primer-posmatranje-…` с «(пример)» в `title_sr/en`, `observed_night` задан, без фото и без автора; повторный запуск → ошибка конфликта (как у прочих демо); `load_content --demo` без имён грузит и её | qa-engineer | integration |

### Интерфейс (e2e)
| AC | Вход → результат | Кто проверяет | Слой теста |
|---|---|---|---|
| AC-44 | под `urednik-test`: создать запись, ночь 2026-11-28, два фото (фикстуры `e2e/`), alt/credit, опубликовать → на `/sr/blog/<slug>/` два фото с `credit`, карточка ночи; запись есть в `/sr/blog/posmatranja/` и по ссылке с `/sr/nebo/?datum=2026-11-28`; автор «Име Презиме» учётки показан | e2e-qa | e2e |
| AC-45 | страница записи во всех состояниях 6.4 (небо: 3, прогноз: available/final, available/not final, not_observing_day, missing), `/sr/blog/posmatranja/`: axe без нарушений в светлой и тёмной теме; 360 px без горизонтальной прокрутки; цели касания ≥ 44 px; ни одного запроса не к `localhost:8100` | e2e-qa | e2e |
| AC-46 | вердикт в карточке различим без цвета: у каждого из `go/maybe/no_go/no_session` свой значок `#i-*` и текст; контраст текстовых пар карточки ≥ 5,8:1 в обеих темах (axe color-contrast + проверка токенов в макете) | e2e-qa (+ designer в макете) | e2e |

## 3. Решения
| # | Вопрос | Варианты | Рекомендация | Почему |
|---|---|---|---|---|
| 1 | Признак записи о наблюдении | а) новый `Post.Kind.OBSERVATION`; б) `observed_night` (nullable) как признак; в) оба | **б** | Ночь всё равно обязательна для карточки; один источник правды вместо двух согласуемых полей; новость тоже может быть наблюдением (затмение) — `kind` остаётся «новость/блог», схема JSON-LD (`NewsArticle`/`BlogPosting`) не меняется. Миграция — одно nullable поле. |
| 2 | Модель фото и обложка | а) `ObservationPhoto` (FK) + обложка остаётся; б) обложка = первое фото, `cover` скрыть у наблюдений; в) общая модель фото для всех записей | **а** | Не трогаем существующую обложку и её тесты; волонтёр может дать обложкой иллюстрацию, а снимки — галереей. Без обложки og:image/JSON-LD берут первое фото (AC-42). Общая галерея для всех записей — вне Р4. |
| 3 | `credit` фото | а) непереводимое; б) переводимое (sr/en) | **б**, обязательно в `sr` | Как `author_name` и роль автора: в `en` имя латиницей; `sr-latn` — транслитерация. Пустой `credit_en` → запасной `sr` (настройка проекта). |
| 4 | Отбор и главная | а) `/<lang>/blog/posmatranja/` (`blog:observations`) + зарезервированный слаг; б) `?vrsta=posmatranja`; в) автотег | **а**; на главной — ничего | Чистый адрес для sitemap и ссылок клуба; путь объявляется до `blog/<slug>/`, слаг `posmatranja` резервируется (AC-12). Параметр смешивается с пагинацией и не попадает в sitemap; автотег ломает модель тегов. Главная и так перегружена (10 пунктов меню); вернуться после Р6. |
| 5 | Ссылка со страницы «Небо» | а) блок «Записи о посматрању ове ноћи» на `/nebo/?datum=D`; б) нет | **а** | Связь в обе стороны — главная идея фичи; одна выборка по индексу `observed_night`; показ только при наличии записей. |
| 6 | Состав карточки неба | а) переиспользовать партиалы `sky/_sky_*` целиком; б) свой компактный партиал на тех же данных `NightView` | **б** | Партиалы — полноразмерные секции с `h2` и фиксированными `id`, на странице записи нарушат иерархию заголовков (h2 внутри h2-секции) и займут 2–3 экрана на 360 px. Данные — те же (`NightView`), поэтому числа совпадают со страницей «Небо»; полная картина — по ссылке `observation-sky-link`. |
| 7 | Формулировка архивного прогноза | а) «Шта је обећавала прогноза» + окно + время расчёта; б) вердикт без контекста | **а**; при `now < window_start` — пометка «може се променити» | Честно: это прогноз, а не наблюдённая погода; видно, когда он был сделан. Запись на сегодняшнюю ночь до окна — ещё живой прогноз (AC-35). |
| 8 | Различение «нет прогноза» | а) одно состояние; б) `not_observing_day` (не пт/сб) vs `missing`; в) + по текущему `OpeningHours` | **б** | Правило архива — `OBSERVING_WEEKDAYS` (константа кода, стабильна во времени). Текущие часы работы ретроспективно неверны (сезоны, изменения), поэтому в) отвергнуто; пт/сб без окна, до 2026-11-30 или при неработавшем планировщике — честное «не сачувана». |
| 9 | Кто задаёт имя и роль автора | а) суперпользователь (владелец) — `UserAdmin` + инлайн профиля и флаги `create_volunteer`; б) группа «Управа» с `auth.change_user`; в) сам волонтёр — своя страница «Мој профил» в админке | **а** (в — отложить, вопрос 1) | б) опасно: `change_user` в стандартном `UserAdmin` даёт менять группы, права и `is_superuser` — эскалация. в) — новая публичная поверхность админки (форма, URL, права, ревью безопасности) ради редкой операции; роль («члан друштва», «асистент») — решение общества, а не самого волонтёра. |
| 10 | Профиль пользователя | а) свой `AUTH_USER_MODEL`; б) `core.UserProfile` (OneToOne) с переводимой `role`; в) роль в `Group` | **б** | Смена модели пользователя на живом проекте — тяжёлая миграция; группа — это права, а не должность. Профиль создаётся лениво; нет профиля — нет роли. |
| 11 | Существующий `Post.author_name` | а) миграция данных в пользователей; б) оставить как «гостевой автор» (запасной вариант при пустом `author`); в) удалить | **б**, без миграции данных | В реальном контенте есть внешний автор без учётки (факт 11), фикстуры контента не могут ссылаться на пользователей (pk учёток разные на машинах); удаление потеряло бы данные. Правило «одно из двух» (AC-17) исключает двусмысленность. |
| 12 | `on_delete` автора | `SET_NULL` / `PROTECT` / `CASCADE` | **`SET_NULL`** | Удаление учётки не должно удалять или блокировать записи; в инструкции — «увольняя волонтёра, снимите галочку „Активан“, а не удаляйте». |
| 13 | Автоподстановка автора | а) нет; б) начальное значение формы = текущий пользователь (редактируемо); в) принудительно в `save_model` | **б** | Видно и исправимо (пишет за другого члана — выбирает его); в) скрыто и мешает гостевому `author_name`. |
| 14 | Имя автора в `en` | а) как введено; б) `cyr_to_lat` для `en` | **б** | Сербские имена в английском тексте пишутся латиницей; `sr-latn` уже транслитерируется ответом. Роль в `en` — только `role_en`, без запасного `sr` (кириллическое слово в английской фразе хуже, чем его отсутствие). |
| 15 | JSON-LD/RSS автора | — | JSON-LD `Person{name, jobTitle?}`; RSS — только имя | `jobTitle` — штатное свойство schema.org; в RSS роль в скобках выглядела бы частью имени. |
| 16 | Макет до frontend | нужен / не нужен | **нужен** (`designer`) | Новые паттерны: галерея из нескольких фото с подписью и `credit` на 360 px, компактная карточка с двумя независимыми состояниями, фильтр блога. Без макета frontend будет придумывать. |
| 17 | Лимиты загрузки | количество, размер | 12 фото на запись (`max_num` + `validate_max`), 5 МБ / 50 Мп на фото — существующие валидаторы | 12 × 5 МБ = 60 МБ на запрос — терпимо локально; лимит тела запроса в Caddy — задача `devops` к этапу 7 (§8). |
| 18 | Демо-запись | в `blog.json` / отдельный файл | **`content/demo/observations.json`**, добавить в `DEMO_FIXTURES` | Демо уже в dev-БД: новый файл грузится отдельно `load_content --demo observations` без конфликтов (факт 4). |

## 4. Изменения контрактов
Нет (Mars API этап не затрагивает).

## 5. ADR
- **ADR 0012 «Записи о наблюдениях и автор записи блога»** (пишет architect после «ок» владельца): `observed_night` как признак, `ObservationPhoto` (ADR 0006 без миниатюр, лимит 12), карточка ночи из `SkyTonight`/`ForecastRecord` (уточнение ADR 0009/0011: архив прогноза показывается на сайте), `Post.author` → `User` (`SET_NULL`) + `core.UserProfile.role`, гостевой `author_name`, права (суперпользователь задаёт имя/роль, групповых прав `auth.*` нет). После «ок» — правки `ARCHITECTURE.md` §3 (модули), §4 (модели), §10 (список ADR).

## 6. Модель данных и поток

### 6.1. `blog.Post` — новые поля
| Поле | Тип | Ограничения | Перевод |
|---|---|---|---|
| `observed_night` | `DateField(_("Observing night"), null=True, blank=True)` | `help_text`: «Датум вечери посматрања; ноћ се завршава следећег јутра.»; `clean()`: `OBSERVED_NIGHT_MIN = date(1900, 1, 1)` ≤ значение ≤ сегодня по Белграду (`timezone.now().astimezone(BELGRADE).date()`); коды `observed_night_too_early`, `observed_night_future`; индекс `blog_post_observed_night_idx` | нет |
| `author` | `ForeignKey(settings.AUTH_USER_MODEL, on_delete=SET_NULL, null=True, blank=True, related_name="blog_posts", verbose_name=_("Author"))` | `clean()`: `author` и любой непустой `author_name_*` одновременно → `author_conflict` | нет |
| `author_name` | без изменений (переводимое) | `verbose_name` → `_("Guest author")`, `help_text`: «Само за аутора без налога на сајту.» | да (как было) |

Зарезервированные слаги: `RESERVED_POST_SLUGS = frozenset({"posmatranja"})` в `apps/blog/models.py`; автогенерация пропускает (`…-2`), ручной ввод → `slug_reserved` (AC-12).

### 6.2. `blog.ObservationPhoto` (новая)
| Поле | Тип | Перевод |
|---|---|---|
| `post` | `ForeignKey(Post, on_delete=CASCADE, related_name="observation_photos")` | — |
| `image` | `ImageField(_("Photo"), upload_to=observation_photo_path → random_image_path("blog/observations", …), width_field="image_width", height_field="image_height", validators=[FileExtensionValidator(PHOTO_EXTENSIONS), validate_photo_size, validate_photo_image], help_text=_("JPG, PNG or WebP, up to 5 MB."))` | — |
| `image_width`, `image_height` | `PositiveIntegerField(null=True, editable=False)` | — |
| `caption` | `CharField(_("Caption"), max_length=300, blank=True)` | **да** |
| `alt` | `CharField(_("Description for screen readers"), max_length=200)` — обязательно (`alt_sr` в форме) | **да** |
| `credit` | `CharField(_("Photo by"), max_length=120)` — обязательно в `sr` | **да** |
| `sort_order` | `PositiveSmallIntegerField(_("Order"), default=0)` | — |

`Meta`: `ordering = ["sort_order", "pk"]`, `verbose_name = _("Observation photo")`, `verbose_name_plural = _("Observation photos")`, индекс `blog_obsphoto_post_order_idx` (`post`, `sort_order`). `save()`: `stored_photo_name` → `sanitize_photo_upload(self, "image")` → `super().save` → удалить старый файл при замене. `post_delete` → `delete_file_after_commit` (срабатывает и при каскаде от `Post`). Константа `OBSERVATION_PHOTOS_MAX = 12`.

### 6.3. `core.UserProfile` (новая)
`user` — `OneToOneField(settings.AUTH_USER_MODEL, on_delete=CASCADE, related_name="profile")`; `role` — `CharField(_("Role"), max_length=60, blank=True, help_text=_("Shown in brackets after the name, e.g. “society member”."))`, **переводимое** (`apps/core/translation.py`). `verbose_name = _("Profile")`. Админка: `StackedInline` в `apps/core/admin.py::UserAdmin` (вкладки SR/EN). Правам групп не выдаётся. `create_volunteer`: флаги `--first-name`, `--last-name`, `--role-sr`, `--role-en` (необязательные; `update_or_create` профиля).

Миграции: `apps/blog/migrations/0002_observations_and_author.py` (AddField ×2 + индекс, AlterField `author_name*` verbose, CreateModel `ObservationPhoto` с полями переводов `caption_sr/_en`, `alt_sr/_en`, `credit_sr/_en`); `apps/core/migrations/0005_userprofile.py`. Обе — только схемные операции (обратимы автоматически), без `RunPython`.

### 6.4. Карточка ночи — `apps/sky/archive.py`
`night_archive(day: date, now: datetime) -> NightArchive` — читает только БД: одна выборка `SkyTonight` с `prefetch_related("planets")` (если в диапазоне) и одна `ForecastRecord`. `NightView` строится той же функцией, что на странице «Небо» (сделать `_night_view` публичной: `tonight.night_view`).

Константы (в `apps/sky/archive.py`):
```
SKY_AVAILABLE = "available"; SKY_OUT_OF_RANGE = "out_of_range"; SKY_MISSING = "missing"
FORECAST_AVAILABLE = "available"; FORECAST_NOT_OBSERVING_DAY = "not_observing_day"; FORECAST_MISSING = "missing"
```

Состояние неба:
| Условие | `sky_state` | `night` | `sky_url` |
|---|---|---|---|
| `day < SKY_FIRST_NIGHT` или `day > SKY_LAST_NIGHT` | `out_of_range` (запроса к БД нет) | `None` | `""` |
| в диапазоне, строки `SkyTonight` нет | `missing` | `None` | `/<lang>/nebo/?datum=D` |
| строка есть | `available` | `NightView` | `/<lang>/nebo/?datum=D` |

Состояние прогноза (проверяется по порядку):
| # | Условие | `forecast_state` | `badge` (`state`, `state_label`) | Прочее |
|---|---|---|---|---|
| 1 | есть `ForecastRecord(night=D)` | `available` | (`verdict`, `verdict_label(verdict)`) | `reasons`, `window_label`, `is_final = now >= window_start`, `computed_label`, `moon_note` (если код не пуст **и** есть `SkyTonight`), `sources` |
| 2 | записи нет, `D.isoweekday() not in OBSERVING_WEEKDAYS` | `not_observing_day` | (`no_session`, `verdict_label("no_session")`) | `message` |
| 3 | записи нет, пт или сб | `missing` | `None` | `message` |

Датаклассы (frozen, slots): `ArchiveSource(name, site_url, license_url)`; `ForecastArchiveView(state, badge: BadgeView | None, reasons: tuple[ReasonView, ...], window_label, computed_label, is_final, moon_note: MoonNoteView | None, sources: tuple[ArchiveSource, ...], message)`; `BadgeView(state, state_label)`; `NightArchive(date, date_label, sky_state, sky_message, night: NightView | None, sky_url, forecast: ForecastArchiveView)`. Причины: каждый элемент `reasons` → `Reason(code, cloud, wind, source)` → `reason_text`; не-словарь или неизвестный код → пропуск + `logger.warning` (AC-38). `sources`: 7Timer, если `seventimer_fetched_at` не NULL; Open-Meteo (+ `OPEN_METEO_LICENSE_URL`), если `open_meteo_fetched_at` не NULL; ссылки — константы `apps.sky.sources`.

### 6.5. Блог и небо — сервисы, URL, контекст
- `apps/blog/services.py`: `observation_posts(now) -> QuerySet[Post]` — `visible_posts(now).filter(observed_night__isnull=False).order_by("-observed_night", "-published_at", "-pk")`; `observation_posts_for_night(day, now)` — видимые с `observed_night=day`, `-published_at, -pk`; `post_author(post) -> PostAuthor | None` (`PostAuthor(name, role, label)`, frozen); `visible_posts` дополняется `select_related("author__profile")`.
- URL (`apps/blog/urls.py`, **до** `blog/<slug>/`): `path("blog/posmatranja/", views.observation_list, name="observations")`.
- Контекст:
  - `blog/list.html` — `post_list`: + `active_filter = "all"`; `observation_list`: `page_obj`, `posts`, `tags`, `active_filter = "observations"` (тот же шаблон; заголовок `h1` — «Записи о посматрању»).
  - `blog/detail.html`: + `author` (`PostAuthor | None`), `observation` (`NightArchive | None`; `None`, если `observed_night` пуст), `photos` (список `ObservationPhoto`, пустой, если нет).
  - `blog/_post_card.html`: автор — через шаблонный тег `{% post_author post as author %}` в `apps/blog/templatetags/blog_tags.py` (без доп. запросов благодаря `select_related`).
  - `sky/tonight.html` — `tonight`: + `sky_observations` (список `Post` для `overview.date`).
- og:image/JSON-LD: `primary_image = cover or first photo` (AC-42); `og_image_width/height` из соответствующего поля.
- Sitemap: `"blog:observations"` в статический список `apps/core/sitemaps.py`.
- Админка `PostAdmin`: `fieldsets` — основное; «Аутор» (`author`, `author_name`); «Посматрање» (`observed_night`); `inlines = (ObservationPhotoInline,)` (Unfold `StackedInline` + вкладки перевода; `extra=1`, `max_num=OBSERVATION_PHOTOS_MAX`, `validate_max=True`, формсет `ObservationPhotoFormSet.clean` → `photos_need_night`); `list_display` + `observed_night`, `author`; `list_filter` + `ObservationFilter` (параметр `observation`, значения `yes`/`no`); `get_changeform_initial_data` → `author=request.user.pk`; `formfield_for_foreignkey("author")` → `User.objects.filter(is_active=True, is_staff=True)` + текущий автор записи, подпись — «Име Презиме» или логин, если имени нет (админка внутренняя).
- Права: `apps/core/groups.py` `_EDITOR_PERMS` + `*_perms("blog", "observationphoto")`.

### 6.6. Правило показа автора (`post_author`)
| `author` | имя (`first_name`, `last_name` после strip) | `author_name` (активного языка) | Результат `label` |
|---|---|---|---|
| задан | оба непусты, роль языка непуста | (пуст — AC-17) | `"Име Презиме (роль)"` |
| задан | оба непусты, роли нет / профиля нет | — | `"Име Презиме"` |
| задан | хотя бы одно пусто | — | `None` (логин не выводится никогда) |
| нет | — | непуст | `author_name` (`role = ""`) |
| нет | — | пуст | `None` |

Язык: `sr` — имя как введено, роль `role_sr`; `sr-latn` — как `sr` (ответ транслитерируется целиком); `en` — имя `cyr_to_lat(...)`, роль только `role_en` (пусто → без скобок). Формат роли — `"%(name)s (%(role)s)"` через gettext.

### 6.7. Тексты интерфейса (msgid, переводит `content-editor`)
«Observing night: %(date)s», «Observations», «All posts» (есть), «Observing records», «No observing records yet.», «Photo by %(credit)s», «The sky that night», «What the forecast promised», «Forecast for %(start)s–%(end)s» (есть), «Last forecast before the observing: %(date)s at %(time)s», «The forecast may still change until the observing starts at %(time)s.», «The forecast is kept only for Friday and Saturday, when the observatory is open to the public.», «No forecast was saved for this night.», «The sky is calculated for nights from %(min)s to %(max)s.», «The sky of this night has not been calculated yet.», «See the whole sky of that night», «No planet was visible.», «Records of observing on this night», «%(name)s (%(role)s)», «Guest author», «Only for an author without an account on the site.», «Role», «Profile», ошибки валидации (`observed_night_future`: «The observing night cannot be in the future.», `observed_night_too_early`, `photos_need_night`: «Observation photos need an observing night.», `author_conflict`: «Choose an author with an account or enter a guest author, not both.», `slug_reserved`). Существующие: «This is a calculation for a past night; it does not show whether the sky was actually clear.», подписи вердиктов, причин и пометок о Месеце.

### 6.8. Поток
Волонтёр → админка `Post` (+ инлайн фото) → валидация (`images.py`, 6.1, формсет) → БД + media. Посетитель → `blog:detail` → `visible_posts` → `post_author`, `observation_photos`, `night_archive(observed_night, now)` (только БД) → шаблон. `sky:tonight` → `sky_overview` + `observation_posts_for_night`. Внешних вызовов нет; `refresh_*` не меняются.

## 7. Задания ролям и общие имена
| Роль | Задача | Файлы |
|---|---|---|
| designer | Макет страницы записи о наблюдении: галерея 1/2/5 фото (книжные и альбомные), подпись + «Фото: …», карточка ночи во всех состояниях 6.4 (в `<aside class="mock-only">`), автор «Име Презиме (улога)», фильтр блога, блок на «Небо»; обе темы, 360/960/1280 px, контраст ≥ 5,8:1; без внешних запросов; раздел в `design/README.md` | `design/post-observation.html`, `design/README.md`, `DESIGN.md` |
| backend-dev | 6.1–6.6: модели, миграции, `clean`, `archive.py` (+ публичная `night_view`), сервисы, URL, вьюхи, контекст, JSON-LD/og/RSS, sitemap, админка (инлайн, фильтр, начальный автор, `UserProfile` в `UserAdmin`), права групп, `create_volunteer` флаги, `DEMO_FIXTURES += ("observations",)`, шаблонный тег `post_author` | `apps/blog/*`, `apps/sky/archive.py`, `apps/sky/tonight.py`, `apps/sky/views.py`, `apps/core/{models,admin,translation,groups,sitemaps}.py`, `apps/core/management/commands/{create_volunteer,load_content}.py`, миграции |
| qa-engineer | AC-1…AC-43 по документу (не по реализации); фабрики `SkyTonight`/`SkyPlanet`/`ForecastRecord`/фото (PNG/JPEG с EXIF генерируются в тесте, без сети) | `tests/` |
| frontend-dev | По макету: `blog/detail.html` (автор, ночь, галерея, карточка), новый `blog/_observation_night.html`, `blog/_post_card.html`, `blog/list.html` (фильтр, `active_filter`), `sky/tonight.html` (`sky_observations`), CSS; значок вердикта — `{% include "components/verdict_badge.html" with day=observation.forecast.badge %}` | `templates/`, `static/css/` |
| e2e-qa | AC-44…AC-46; данные неба/прогноза — ORM-фикстурой в `e2e/conftest.py`, без `refresh_*` и сети; тестовые изображения — свои, в `e2e/` | `e2e/` |
| content-editor | Переводы 6.7 (`sr`, `en`; `sr-latn` не переводится); `content/demo/observations.json`: одна запись `pk` 105, слаг `primer-posmatranje-meseca-28-novembra` (или иной `primer-…`), `kind=blog`, `observed_night=2026-11-28`, `published_at=2026-11-29T09:00:00Z`, заголовок/анонс/текст с «(пример)», нейтральный текст без фактов о погоде и о том, что было видно (небо и прогноз даёт карточка), без фото и без автора | `content/demo/`, `locale/` |
| tech-writer | Инструкция: §5 — поля «Аутор» (учётка, предзаполнено) и «Гостујући аутор», «Ноћ посматрања», фото (до 12, ≤ 5 МБ, обязательны опис и аутор снимка, порядок), правило «фото только с ночью», что видно на сайте и состояния карточки; §2/§1 — имя и роль задаёт владелец; §11 — «не брисати налог, искључити „Активан“»; снять пометку вопроса 20 после решения | `docs/guide/uputstvo-za-volontere.md` |
| architect | После «ок»: ADR 0012, `ARCHITECTURE.md` §3/§4/§10 | `docs/adr/`, `docs/ARCHITECTURE.md` |

Порядок: designer → frontend-dev; backend-dev ∥ qa-engineer ∥ designer ∥ content-editor; затем frontend-dev ∥ e2e-qa; tech-writer — после backend (точные подписи полей админки).

**Общие имена:**
- Модели/поля: `blog.Post.observed_night`, `blog.Post.author`, `blog.Post.author_name`; `blog.ObservationPhoto` (`post`, `image`, `image_width`, `image_height`, `caption`, `alt`, `credit`, `sort_order`), `related_name="observation_photos"`; `core.UserProfile` (`user`, `role`), `related_name="profile"`; `related_name="blog_posts"`.
- Константы: `OBSERVATION_PHOTOS_MAX = 12`, `OBSERVED_NIGHT_MIN`, `RESERVED_POST_SLUGS`; `SKY_AVAILABLE|SKY_OUT_OF_RANGE|SKY_MISSING`, `FORECAST_AVAILABLE|FORECAST_NOT_OBSERVING_DAY|FORECAST_MISSING` (`apps.sky.archive`).
- Коды ошибок: `observed_night_future`, `observed_night_too_early`, `photos_need_night`, `author_conflict`, `slug_reserved`.
- Миграции: `apps/blog/migrations/0002_observations_and_author.py`, `apps/core/migrations/0005_userprofile.py`.
- Функции: `apps.sky.archive.night_archive(day, now)`, `apps.sky.tonight.night_view(row)`, `apps.blog.services.{observation_posts, observation_posts_for_night, post_author}`; шаблонный тег `post_author`.
- URL: `blog:observations` (`/<lang>/blog/posmatranja/`), `sky:tonight` с `?datum=YYYY-MM-DD`; фильтр админки `?observation=yes|no`.
- Контекст: `author`, `observation`, `photos`, `active_filter`, `sky_observations`.
- `data-testid`: `post-author`, `post-card-author`, `post-observed-night`, `post-card-observed-night`, `observation-gallery`, `observation-photo`, `observation-photo-caption`, `observation-photo-credit`, `observation-night`, `observation-sky` (`data-state`), `observation-sky-message`, `observation-sky-event` (`data-kind`), `observation-moon` (`data-phase`), `observation-planet` (`data-body`), `observation-planets-none`, `observation-sky-source`, `observation-sky-link`, `observation-forecast` (`data-state`, `data-final`), `observation-forecast-window`, `observation-forecast-computed`, `observation-forecast-message`, `observation-reason` (`data-code`), `observation-moon-note` (`data-code`), `observation-forecast-source`, `verdict-badge` (есть), `blog-filter`, `blog-filter-all`, `blog-filter-observations`, `blog-observations-empty`, `sky-observations`, `sky-observation-link`.
- Шаблоны: `blog/_observation_night.html` (новый), `design/post-observation.html` (макет).
- Демо: `content/demo/observations.json`, имя набора `observations`.

## 8. Проверка и бюджет
- `/check` (ruff, format, mypy, `makemigrations --check`, pytest всех слоёв, e2e); отдельно — `migrate blog 0001` / `core 0004` и обратно (AC-1).
- Глазами: `/sr|sr-latn|en/blog/<демо-наблюдение>/`, та же запись с 3 фото (локально загруженными своими), `/…/blog/posmatranja/`, `/…/nebo/?datum=2026-11-28`, карточка записи в `/…/blog/`; светлая/тёмная; 360 и 1280 px; состояния 6.4 — на тестовых записях.
- `security-reviewer`: да — новая загрузка файлов (несколько на запрос), выбор пользователей в форме записи (видны имена/логины сотрудников редакторам), `UserProfile` в `UserAdmin`, зарезервированные слаги. Заметка для этапа 7 (`devops`, не Р4): `request_body max_size` в Caddy для `/admin/` ≥ 64 МБ и < бесконечности; сейчас лимита нет.
- Бюджет: architect — этот запуск (≈ 2–3 % недельного лимита) + ADR/ARCHITECTURE после «ок» (≈ 1 %); data-engineer не нужен (новых источников нет).

## 9. Внешние запросы
Нет. Страницы и тесты читают только БД; фото загружаются вручную; e2e проверяет отсутствие внешних запросов.

## 10. Вопросы владельцу
1. **Кто задаёт имя и роль автора?** — Рекомендация: вы (суперпользователь) — в админке «Корисници» (инлайн «Профил») или `create_volunteer --first-name … --role-sr …`; группам прав на пользователей не даём. Если хотите, чтобы волонтёр правил сам — отдельная страница «Мој профил» (только своё имя, фамилия, роль) — +1 модуль, +ревью безопасности; предлагаю в Р5 или после показа.
2. **`author_name` оставить как «гостевой автор»?** — Рекомендация: да, без миграции данных (реальная запись Бранка Миловановића — внешний автор без учётки); одновременно с учёткой — запрещено. Если убрать — нужна учётка на каждого внешнего автора и потеря поля в контенте.
3. **Имя в `en` — латиницей (транслитерация)?** — Рекомендация: да; роль в `en` — только если заполнена по-английски. Иначе в английской версии будут кириллические имена.
4. **Лимиты фото:** 12 на запись, 5 МБ каждое; описание (alt) и автор снимка обязательны, подпись — нет. — Рекомендация: так. Если нужно больше фото — поднимем `OBSERVATION_PHOTOS_MAX`, но тогда раньше нужен лимит в Caddy.
5. **Отбор `/blog/posmatranja/`, без блока на главной** — Рекомендация: так; блок на главной — после отзыва клуба (Р6).
6. **Запись о сегодняшней ночи до начала наблюдения** показывает живой прогноз с пометкой «може се променити». — Рекомендация: так; альтернатива — до начала окна прогноз не показывать (тогда состояние «прогноз ещё не окончательный» заменится сообщением).
7. **Демо-запись** на ночь 2026-11-28 (суббота), без фото и без автора, с «(пример)»; карточка покажет то, что есть в dev-БД (вероятно, «прогноз не сохранён» — архив начат 2026-11-30). — Рекомендация: так; если к показу нужна ночь с сохранённым прогнозом — сменить дату на первую пт/сб после 2026-12-04, когда архив уже точно пишется.
