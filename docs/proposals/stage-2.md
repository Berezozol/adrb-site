# Этап 2. Общество: основатели, телескопы, цены, расписание — спецификация

Статус: одобрено владельцем 2026-11-21 (все рекомендации раздела 10, включая внешние запросы раздела 9)
Автор: architect. База: `9ec2e2a`. Issue: #3.

## 0. Цель и границы
- **Цель:** посетитель находит часы работы, цены, телескопы, историю и контакты общества на трёх языках; волонтёр меняет цену или часы в админке, и изменение сразу видно везде, где они показаны.
- **Входит:**
  - приложение `apps/society`: модели `HistorySection`, `Person`, `Telescope`, `PriceItem`, `OpeningHours`, `Meeting` (раздел 6), переводы `sr`/`en`, админка на штатных классах;
  - сервис правил (сезон, «цена действует», форматы дней, времени, суммы) и inclusion tags — единый источник часов и цен для главной, подвала и страниц;
  - страницы «О друштву», «Телескопи», «Цене», «Распоред», «Контакт»; навигация в шапке; блок «Посетите нас» на главной; часы в подвале;
  - фото людей и телескопов (`ImageField` + Pillow; решение 7, ADR 0006) — поля и загрузка; самих фото со старого сайта нет;
  - команда `load_content` и перенос разделов `founders`, `telescopes`, `prices`, `schedule` с adrb.org в `content/*.json`; английский перевод контента;
  - строки интерфейса (`/translations`); e2e-сценарий 5, axe и 360 px на новых страницах;
  - минимальное SEO: свой `<title>` и `description` у каждой новой страницы.
- **Не входит:** тема Unfold (решение 8: оценка переносится на этап 3, ADR 0005); редактор форматированного текста (этап 3); миниатюры и обработка фото (этап 7, если покажет Lighthouse); Open Graph, JSON-LD, `sitemap.xml` (этап 3); группа прав «Волонтёры» (этап 8); форма обратной связи и встроенная карта (нет); «следующая встреча» с датой и `.ics` для `Meeting` (нет; события с датами — `Event`, этап 3); перенос изображений (только с разрешения общества); проверка внешних ссылок из перенесённых текстов (отдельный список на «ок», раздел 9).
- **Готово, когда** (из `docs/PLAN.md`, с уточнениями): волонтёр меняет цену или часы в админке — изменение видно на главной, в подвале каждой страницы и на страницах «Цене»/«Распоред» (AC-16, AC-17, AC-24); e2e-сценарий 5 в формулировке раздела 6.6 зелёный; данные со старого сайта перенесены — **всё, что на adrb.org есть**; отсутствующее и спорное записано вопросами к обществу (AC-22, AC-23, AC-28).

## 1. Факты
| # | Факт | Источник |
|---|---|---|
| F1 | `SiteSettings` — название, адрес, телефон, e-mail, реквизиты, Facebook/Instagram, координаты; **часов и цен нет**. Переводимые — `society_name`, `address`. Запись pk=1 создаёт миграция `core/0002`. | `apps/core/models.py`, `translation.py`, `migrations/0002_initial_site_settings.py` |
| F2 | Контакты сейчас: главная, блок `#visit` (адрес, телефон, e-mail из `site_settings`); подвал — те же поля и соцсети. Меню шапки: «Home», «Visit us» (`#visit`), «Coming soon» (`#soon`). Всё — из контекст-процессора `apps.core.context_processors.site`. | `templates/home.html`, `templates/components/site_footer.html`, `site_header.html` |
| F3 | `i18n_patterns(prefix_default_language=True)` содержит только `path("", home, name="home")` без пространства имён; `/admin/` и `/health` — вне. | `config/urls.py` |
| F4 | `MODELTRANSLATION_LANGUAGES = ("sr","en")`, запасной язык — `sr`: пустое `_en` на `/en/` показывает сербский текст. | `config/settings/base.py`, тест `test_site_settings_en_empty_falls_back_to_sr` |
| F5 | Media: `MEDIA_URL=/media/`, `MEDIA_ROOT=BASE_DIR/media`; `media/` в `.gitignore` и `.dockerignore`. Dev: репозиторий смонтирован в `/app`, **`config/urls.py` media не отдаёт** (нет `static(MEDIA_URL…)`). Prod: том `adrb_media` → `/app/media` в `web` и `scheduler`, Caddy отдаёт `/media/*` с этого тома (`handle_path`, `nosniff`); образ создаёт `/app/media` с владельцем `app`. Тесты: `InMemoryStorage`. Прочитано в файлах, **не запускалось** (загрузка и отдача файла не проверены). | `config/settings/*.py`, `docker-compose*.yml`, `infra/Caddyfile`, `Dockerfile` |
| F6 | Pillow в зависимостях нет; `ImageField` без него не работает. | `pyproject.toml` |
| F7 | `content/` нет; `.dockerignore` его не исключает — в prod-образ попадёт. | `ls`, `.dockerignore` |
| F8 | e2e: `live_server` чистит БД после теста, `conftest.py` заново создаёт `SiteSettings`; axe — только главная, `sr`/`en` × 360/1280 × светлая/тёмная; Page Object — `e2e/pages/home_page.py`, селекторы `get_by_test_id` и роли. | `e2e/conftest.py`, `e2e/test_accessibility.py`, `e2e/README.md` |
| F9 | msgid интерфейса — английские, `locale/sr` переводит на ћирилицу; `sr-latn` получается транслитерацией ответа. | `locale/sr/LC_MESSAGES/django.po`, ADR 0003 |
| F10 | Макеты: компоненты `price-table` (`<table>` с `caption`, `.table-wrap`) и `opening-hours` (`<dl>`, сезон в `.note`) — в `design/section.html` (раздел «Опсерваторија»: часы, цены, «Како доћи»); сумма в макете — «100 дин» без точки. Меню макета: «Опсерваторија, Планетаријум, Активности, Блог, Свемир, О друштву, Контакт» — **не совпадает со страницами этапа 2 в `PLAN.md`** (решение 12). | `design/README.md`, `design/home.html`, `design/section.html` |
| F11 | Известные факты (требуют подтверждения): наблюдения пт и сб 20:00–22:00 (главная adrb.org); на «О друштву» — зимой с 20:00, летом с 21:00; планетарий — суббота с 19:00, программа — школьный час; билеты 100 дин взрослые, 50 дин до 7 лет, группы от 30 человек — 200 дин; членство 1400 дин в год с «Васионой». Есть ли список телескопов на старом сайте — **не проверено**. | `docs/CONTENT.md` |
| F12 | `ARCHITECTURE.md` §6: окно наблюдений «20:00–23:00 (из `OpeningHours`)» — расходится с F11 (решение 14, расхождение Р1 в отчёте). | `docs/ARCHITECTURE.md` §6 |
| F13 | ADR 0004: Unfold оценивается на этапе 2 по пяти критериям; критерий 3 — «создание события и новости с телефона», критерий 1 — в том числе inline-формы. На этапе 2 нет ни `Event`/`Post`, ни inline-форм. | `docs/adr/0004-admin-theme.md` |
| F14 | Unfold (`django-unfold`), по памяти, **не проверено без сети**: лицензия MIT; есть документированная интеграция с `django-modeltranslation`; базовые классы admin меняются на `unfold.admin.ModelAdmin`; поддержка Django 6.1 и сербская локаль — неизвестны. | — |
| F15 | adrb.org — WordPress (аудит 2026-11-17). Открыт ли WP REST API (`/wp-json/wp/v2/pages`), — **не проверено**. Внешние ссылки в «О друштву» — подозрение на SEO-спам. | `docs/CONTENT.md` |
| F16 | Тест обратимости миграций уже есть для `core` (`test_core_migrations_reversible_and_forward_recreates_record`); известно, что он мешает параллельному прогону pytest на одной тестовой БД. | `tests/integration/test_site_settings_admin.py`, журнал этапа 0 |

## 2. Критерии приёмки
Общее для views/integration: время зафиксировано (`time-machine`) — по умолчанию `2026-07-15 12:00 Europe/Belgrade` (лето), где нужна зима — `2026-01-15`; данные тестов создаются в тестах, `content/` не используется (кроме AC-22, AC-23). Ожидаемые сербские строки — из раздела 6.4 (переводы делает `content-editor`; до них views-тесты на `/sr/` упадут — это порядок работ, раздел 7).

| AC | Вход → результат | Кто проверяет | Слой |
|---|---|---|---|
| AC-1 | `migrate society zero` → таблиц `society_*` нет; снова `migrate` → есть; `makemigrations --check` → новых миграций нет | qa-engineer | integration |
| AC-2 | `PriceItem(valid_from=2026-06-02, valid_until=2026-06-01).save()` / `OpeningHours(opens_at=22:00, closes_at=22:00)` / `Person(year_from=1946, year_to=1934)` → `IntegrityError` (ограничения раздела 6.1). Граница: `valid_from == valid_until`, `year_from == year_to` → сохраняется | qa-engineer | integration |
| AC-3 | `OpeningHours.full_clean()` при `weekdays` = `[]`, `[0]`, `[8]`, `[5, 5]` → `ValidationError` по полю `weekdays`; `[6, 5]` → сохраняется как `[5, 6]` | qa-engineer | integration |
| AC-4 | `season_for(day)` по таблице 6.3.1 → значения таблицы | qa-engineer | unit |
| AC-5 | `PriceItem.is_active_on(day)` по таблице 6.3.2 → значения таблицы | qa-engineer | unit |
| AC-6 | `format_weekdays`, `format_time_range`, `format_rsd`, `Person.years_label`, `Telescope.focal_ratio` по таблицам 6.3.3–6.3.6, под `translation.override("sr")` и `("en")` → строки таблиц | qa-engineer | unit |
| AC-7 | `hours_for_day(2026-07-15)` при записях обсерватории `all`, `winter`, `summer` и планетария `all` → строки обсерватории `all`+`summer`, затем планетария, порядок 6.3.7; `2026-01-15` → `all`+`winter`. `hours_by_venue(day)` → все записи, группы по объектам, `is_current` по 6.3.7 | qa-engineer | integration |
| AC-8 | `price_groups(day)` → группы в порядке `observatory, planetarium, groups, membership`, пустые категории пропущены, недействующие на `day` записи исключены; `price_groups(day, ["observatory"])` → только одна группа | qa-engineer | integration |
| AC-9 | `GET /<lang>/o-drustvu/`, `/teleskopi/`, `/cene/`, `/raspored/`, `/kontakt/` для `sr`, `sr-latn`, `en` → `200`; `<title>` начинается с названия страницы (раздел 6.4) и содержит `site_settings.society_name`; ровно один `<h1>`; корневой `data-testid` страницы (6.5) есть | qa-engineer | views |
| AC-10 | «О друштву»: две `HistorySection` (порядок 2, 1) → выводятся по `order`; `Person` трёх ролей → в `people-founders`, `people-presidents`, `people-board` с `years_label`; без людей роли — её секции нет; без `HistorySection` и людей → `about-empty` | qa-engineer | views |
| AC-11 | «Телескопи»: телескоп с `name_sr/_en`, `aperture_mm=102`, `focal_length_mm=1000` → `telescope-card` с именем, «102 mm», «1000 mm», «f/9,8» (1000/102 = 9,8 — исправлено тимлидом; в черновике ошибочно «f/10») (`/en/` — английское имя); `is_public=False` → нет метки «на јавним посматрањима» (без учёта регистра); без телескопов → `telescopes-empty` | qa-engineer | views |
| AC-12 | «Цене»: действующая цена 100 (`observatory`) и истёкшая 80 → в `price-table[data-category="observatory"]` есть «100 дин.» (`/en/`: «100 RSD»), «80 дин.» нет; цена 0 → «бесплатно» / «free»; без действующих цен → `prices-empty` с телефоном из `SiteSettings` | qa-engineer | views |
| AC-13 | «Распоред»: на `2026-07-15` летняя запись помечена текущей (`data-current="true"`), зимняя — нет; `Meeting` с `recurrence`, временем и местом → `meeting-item` с этими значениями; без часов → `hours-empty`; без встреч → `meetings-empty` | qa-engineer | views |
| AC-14 | «Контакт»: адрес, телефон (`tel:`), e-mail (`mailto:`) из `SiteSettings`; ссылка на OpenStreetMap с координатами `observatory_lat/lon` (формат 6.4); пустые реквизиты (`bank_account`, `pib`, `registration_number`) не выводятся, заполненные — выводятся; есть `opening-hours-summary` | qa-engineer | views |
| AC-15 | Шапка на всех шести страницах (главная + 5) → 6 ссылок `nav-*` (6.5) с адресами текущего языка (`/en/teleskopi/` на `/en/…`); на текущей странице `aria-current="page"`, на других — нет | qa-engineer | views |
| AC-16 | **Единый источник:** одна `OpeningHours` (`[5,6]`, 20:00–22:00, `all`) и одна `PriceItem` (`observatory`, 100) → «Петак и субота» и «20:00–22:00» есть в `opening-hours-summary` подвала всех шести страниц, в `home-visit` главной, в `opening-hours` «Распореда»; «100 дин.» — в `home-visit` и на «Цене». После `save()` с 20:30 и 150 → везде новые значения, старых нет (страницы не кэшируются) | qa-engineer | views |
| AC-17 | Админка (`admin_client`): списки шести моделей → `200`, колонки `list_display` (6.2); форма `OpeningHours` — 7 флажков `weekdays`, вкладки `sr`/`en`; POST с `closes_at ≤ opens_at` или без дней → ошибка формы, запись не изменена; POST смены `price_rsd` 100 → 150 через форму изменения → `/sr/cene/` и `/sr/` показывают «150 дин.» | qa-engineer | integration |
| AC-18 | `/sr-latn/` каждой новой страницы → в видимом тексте нет кириллицы; имя `Person` «Руђер» выводится как «Ruđer» | qa-engineer | views |
| AC-19 | `/en/` → значения `_en`; при пустом `_en` — значение `_sr` (поведение F4, фиксируется тестом) | qa-engineer | views |
| AC-20 | Загрузка фото через админку: PNG 10×8 px → файл `society/people/<32 hex>.png`, `photo_width=10`, `photo_height=8`; файл > 5 МБ, `.gif`, `.svg`, текст с расширением `.png` → ошибка формы | qa-engineer | integration |
| AC-20a | Загрузка JPEG с EXIF (GPS, модель камеры) через админку → в сохранённом файле EXIF нет; ориентация применена к пикселям (уточнение тимлида по ADR 0006: фото с телефона не должны раскрывать координаты) | qa-engineer | integration |
| AC-21 | `load_content` на пустых таблицах с тестовыми фикстурами во временном каталоге (`--path`) → загружены все объекты, `name_sr`/`name_en` равны фикстуре; если в любой таблице из фикстур есть записи → `CommandError`, ни одна таблица не изменена; отсутствующий файл → `CommandError`, ничего не загружено | qa-engineer | integration |
| AC-22 | Настоящие `content/founders.json`, `telescopes.json`, `prices.json`, `schedule.json` → `load_content` на пустой БД без ошибок; у каждого объекта непустые `_sr` и `_en` у обязательных переводимых полей (6.1); `photo` пуст у всех; нет ссылок на `wp-content` | qa-engineer (тест), content-editor (самопроверка) | integration |
| AC-23 | `content/README.md` → для каждого файла: страницы-источники (URL, дата запроса), число записей, что выброшено, спорные пункты со ссылкой на вопрос к обществу | тимлид (ручная) | — |
| AC-24 | e2e-сценарий 5 (раздел 6.6) → зелёный | e2e-qa | e2e |
| AC-25 | axe на главной и пяти новых страницах × `sr`, `en` × 360/1280 × светлая/тёмная → нет нарушений `serious`/`critical` | e2e-qa | e2e |
| AC-26 | 360 px, пять новых страниц → `document.documentElement.scrollWidth ≤ 360` (таблица цен прокручивается внутри `.table-wrap`); меню открывается кнопкой и содержит 6 пунктов | e2e-qa | e2e |
| AC-27 | «Телескопи»: переключение `sr → sr-latn → en` → адреса `/sr-latn/teleskopi/`, `/en/teleskopi/`, `lang` страницы меняется, на `sr-latn` нет кириллицы | e2e-qa | e2e |
| AC-28 | Вопросы к обществу из переноса (минимум: время 20:00/21:00, граница сезонов, список телескопов, встречи, фото, спам-ссылка) → в `docs/CONTENT.md` «Вопросы к обществу» | тимлид (ручная) | — |
| AC-29 | `/check` → ruff, `ruff format --check`, mypy strict, `makemigrations --check`, pytest, e2e — зелёные; `/translations` → в `locale/sr` нет пустых `msgstr`, ни в `sr`, ни в `en` нет `fuzzy` (msgid английские, пустой `msgstr` в `en` — норма с этапа 0; уточнение тимлида по ревью), `compilemessages` без ошибок | тимлид | все |
| AC-30 | Скриншоты по разделу 8 → нет сломанной вёрстки, кириллицы на `sr-latn`, сербского на `en` | тимлид (ручная: глазами) | — |

## 3. Решения
| # | Вопрос | Варианты | Рекомендация | Почему |
|---|---|---|---|---|
| 1 | Дни недели в `OpeningHours` | а) запись на каждый день; б) семь `BooleanField`; в) `ArrayField` ISO 1–7 + флажки в форме админки | **в** | а: смена времени пт/сб — две правки, легко разойтись. б: семь колонок, форматирование и выборка всё равно через отображение. в: одно поле, PostgreSQL — единственная БД проекта, проверка в `clean()`, хранение отсортированным; форма — `TypedMultipleChoiceField(coerce=int)` + `CheckboxSelectMultiple`. |
| 2 | Сезоны | а) свои даты у каждой записи; б) границы сезонов в настройках; в) `season` = `all`/`winter`/`summer`, лето = в Белграде действует летнее время (DST) | **в** | Ноль обслуживания; «зимой/летом» у общества, скорее всего, привязано к переводу часов — **не подтверждено**, вопрос к обществу. Если ответ другой — меняется одна функция `season_for` и её таблица (6.3.1), не модель. |
| 3 | Периодичность `Meeting` | а) свободный переводимый текст; б) структура (неделя/n-й день месяца) с расчётом даты | **а** + отдельное `starts_at` (время) | Есть ли встречи вообще — неизвестно (вопрос 3 к обществу); расчёт дат и `.ics` — задача `Event` (этап 3). Структура понадобится — миграцией добавить поля. |
| 4 | `PriceItem` | категории — enum; единица — переводимый текст; срок — `valid_from`/`valid_until` (оба необязательны, включительно); будущие цены не показываем | **как слева** | Категории фиксированы `ARCHITECTURE.md` §4 и группируют таблицы; единицы разнообразны («по особи», «група до 30»); срок позволяет заранее завести новую цену. Сумма — целые динары (`PositiveIntegerField`), 0 = «бесплатно». |
| 5 | `Person`: роль и годы | а) одна роль на запись, `year_from`/`year_to`; б) человек + роли через связь; в) годы свободным текстом | **а** | Основатель, ставший председником, — две записи (дубль биографии принимаем). Для `president`/`board` годы — мандат, для `founder` — годы жизни (подсказка в админке). Числа сортируются и форматируются правилом (6.3.5); текст пришлось бы переводить. |
| 6 | Где текст истории общества | а) шаблон с `blocktranslate`; б) поле `SiteSettings.history`; в) модель `HistorySection` (заголовок, текст, порядок) | **в** | а — волонтёры не правят. б — `loaddata` записи pk=1 перезапишет все поля `SiteSettings` (контакты из миграции `core/0002`); плюс смешение контактов и прозы. в — правится в админке, грузится фикстурой без конфликтов. Текст простой (абзацы через `linebreaks`), форматирование — после редактора этапа 3. |
| 7 | Фото | а) `ImageField` + Pillow сейчас; б) без фото до разрешения общества | **а** (ADR 0006) | Фото в §4; загрузка фото — критерий 2 оценки админки; поле позже — та же миграция, но волонтёрам демо без фото нечего показать. Правила: jpg/jpeg/png/webp, ≤ 5 МБ, имя файла `society/<people|telescopes>/<uuid4 hex>.<ext>` (латиница, без имени исходника), `width_field`/`height_field` — для `width`/`height` в `<img>`. Dev: отдача media при `DEBUG` (F5). Миниатюр нет. |
| 8 | Тема админки | А) Unfold сейчас; Б) спайк Unfold на этапе 2 (PyPI, отдельная ветка, отчёт по 5 критериям); В) штатная тема, оценка Unfold — на этапе 3 вместе с редактором текста | **В** (ADR 0005 заменяет 0004) | Критерий 3 (событие и новость с телефона) и inline-формы (критерий 1) на этапе 2 проверить не на чем (F13); на этапе 3 выбирается редактор — совместимость темы и редактора нужно проверять вместе, иначе оценка дважды. Поддержка Django 6.1 и сербская локаль Unfold не проверены (F14). Цена переноса: `admin.py` этапа 2 пишется только на `TabbedTranslationAdmin` без своих шаблонов админки — смена базового класса в 6 местах. |
| 9 | Механизм единого источника | а) контекст-процессор; б) сервис + inclusion tags; в) каждая view сама | **б** | Подвал нужен на каждой странице, но цены — нет; тег считает только там, где вставлен. Одна функция сервиса → один partial → все места; правила тестируются в unit без шаблонов. `SiteSettings` не меняется: часов и цен там нет (F1). |
| 10 | URL | а) один набор сербских латинских слагов для всех языков; б) английские слаги для всех; в) переводимые слаги через gettext | **а**: `o-drustvu`, `teleskopi`, `cene`, `raspored`, `kontakt` | Основная аудитория — сербская; `translate_url` переключателя языка работает без `.po`; в — адрес зависит от файла переводов (опечатка в `.po` ломает URL), для `sr-latn` нужна проверка отката каталога. Вопрос владельцу 3. |
| 11 | Views | функции / CBV | **функции** в `apps/society/views.py`, данные — из сервиса | Как `apps.core.views.home`; страницы без форм и пагинации. |
| 12 | Навигация | а) страницы `PLAN.md`; б) меню макета («Опсерваторија», «Планетаријум»…) | **а**: Почетна, Распоред, Цене, Телескопи, О друштву, Контакт | `PLAN.md` и сценарий 5 называют «Телескопи», «Цене», «Распоред». Пункты макета «Активности», «Блог», «Свемир» появятся на этапах 3–6. Вопрос владельцу 4. |
| 13 | Загрузка `content/` | а) `loaddata` руками; б) команда `load_content`; в) миграция данных | **б** | в: фикстуры меняются по ответам общества, а миграции застывают; данные попали бы в тестовую БД и сломали изоляцию тестов. а: повторный `loaddata` с теми же pk молча перезапишет правки волонтёров. б: грузит всё одной транзакцией и **отказывается, если таблицы не пусты** — правки волонтёров не теряются. Скилл `/content-import` (шаг «проверить загрузку») — поправить на `load_content` (тимлид). |
| 14 | Спорные часы (20:00 vs 21:00) до ответа общества | а) версия главной (пт/сб 20:00–22:00 круглый год); б) сезонная версия «О друштву» (зимой 20:00, летом 21:00) + видимое примечание «проверите телефоном»; в) обе | **б** | Более подробная версия, и именно она отвечает на вопрос «когда приходить» по сезону. Неизвестное время конца — `closes_at` пустое («од 21:00»). Примечание — в `note` записи (волонтёр стирает после подтверждения). Демо видит правление, не посетители — риск мал. Окно прогноза этапа 4 (`ARCHITECTURE.md` §6, 20:00–23:00) — взять из `OpeningHours` на этапе 4, §6 поправить (Р1). |
| 15 | Макеты | все 5 страниц / только новые компоненты | **3 файла**: `design/about.html`, `design/telescopes.html`, `design/schedule.html` + `design/README.md` | «Цене» и «Контакт» собираются из готовых `price-table`, `opening-hours`, `.card.contact-list` (`section.html`). Новое: карточки людей и телескопов, сезоны и текущий сезон, встречи, пустые состояния, 6 пунктов меню. |
| 16 | SEO | минимально сейчас / всё на этапе 3 | **минимально**: блоки `title`, `description`, `og_title`, `og_description` в `base.html` (уже есть) | Без своего `<title>` страницы неразличимы во вкладках и в axe-отчётах; OG-картинки, JSON-LD, `sitemap.xml` — общий пункт этапа 3. `hreflang` уже выводит `base.html`. |
| 17 | Карта на «Контакт» | iframe / ссылка на OpenStreetMap / нет | **ссылка** | Нет внешних запросов со страницы и проблем с CSP (этап 7); координаты уже в `SiteSettings`. |
| 18 | Формат суммы | «100 дин» (макет) / «100 дин.» / через `intcomma` | **«100 дин.»** / «100 RSD», без разделителя тысяч | Сокращение по правописанию — с точкой; все суммы < 10 000 (F11). Строка — gettext `"%(amount)s RSD"`, `sr`: `"%(amount)s дин."`. Макет отличается точкой — `designer` поправит. |

## 4. Изменения контрактов
Нет. Mars API на этапе не затрагивается.

## 5. ADR
После «ок» владельца пишет `architect`:
- **ADR 0005 «Тема админки: штатная до этапа 3, оценка Unfold вместе с редактором текста»** — заменяет 0004 (статус 0004 → «Заменено 0005»). Контекст: F13, F14. Решение 8В. Критерии 0004 сохраняются, добавляется шестой: совместимость с редактором этапа 3 (`django-prose-editor` или выбранным). Последствия: `admin.py` пишется на штатных классах без своих шаблонов админки; e2e админки — по штатной разметке и селекторам `#id_<поле>`; пункт оценки — в этап 3 `PLAN.md`.
- **ADR 0006 «Фото в моделях: `ImageField` + Pillow, файлы на томе media»** — новая зависимость и изменение развёртывания. Решение 7. Последствия: Pillow в образе; media в dev отдаёт Django при `DEBUG`, в prod — Caddy с тома `adrb_media`; том — в бэкапы (этап 7, `devops`); миниатюр нет — при Lighthouse < 90 из-за фото вернуться к вопросу (этап 7); загрузку проверяет `security-reviewer`.

Правки `docs/ARCHITECTURE.md` (пишет `architect` после «ок»): §2 строка «Админка» (ADR 0005); §3 — `apps/society/templatetags`, `content/` грузит `load_content`; §4 — модели раздела 6.1 (включая `HistorySection`, `Weekday`, сезоны); §6 — окно наблюдений берётся из `OpeningHours` (без «20:00–23:00»); §8 — сценарий 5 в формулировке 6.6; §10 — ADR 0005, 0006.

## 6. Модель данных и поток

### 6.1 Модели (`apps/society/models.py`, приложение `apps.society`, `verbose_name = _("Society")`)
Общее: у всех моделей `order = PositiveSmallIntegerField(_("Order"), default=0)`; `verbose_name`/`help_text` — `gettext_lazy`, msgid английские; переводимые поля (**П**) — через `apps/society/translation.py`; обязательность `_sr` — как у исходного поля, `_en` — необязательно (F4). Дополнительных индексов нет: таблицы — десятки строк. Одна миграция `0001_initial`, только схема (обратима автоматически). Перечисления — `TextChoices`/`IntegerChoices` внутри моделей; значения — точки стыка.

`Weekday(IntegerChoices)` (модуль): `MONDAY=1 "Monday"`, … `SUNDAY=7 "Sunday"` (ISO).

**`HistorySection`** — `title` П `CharField(200)`; `body` П `TextField` (простой текст, абзацы — пустой строкой). `ordering = ["order", "pk"]`; `__str__` → `title`.

**`Person`** — `name` П `CharField(200)`; `role` `CharField(20, choices=Role)`: `FOUNDER="founder" "Founder"`, `PRESIDENT="president" "President"`, `BOARD="board" "Board member"`; `year_from`, `year_to` — `PositiveSmallIntegerField(null=True, blank=True)`, валидаторы 1000–2100, `help_text`: «для основателя — годы жизни, для председника и управы — мандат»; `bio` П `TextField(blank=True)`; `photo` `ImageField(upload_to=…, blank=True, width_field="photo_width", height_field="photo_height")`; `photo_width`, `photo_height` — `PositiveIntegerField(null=True, editable=False)`. Ограничение `society_person_years_order`: `year_from IS NULL OR year_to IS NULL OR year_to >= year_from`. `ordering = ["order", "year_from", "pk"]`; `__str__` → `name`. Свойство `years_label` (6.3.5).

**`Telescope`** — `name` П `CharField(200)`; `kind` `CharField(20, choices=Kind, default="other")`: `REFRACTOR="refractor"`, `REFLECTOR="reflector"`, `CATADIOPTRIC="catadioptric"`, `OTHER="other"`; `aperture_mm` `PositiveSmallIntegerField(null, blank, ≥ 1)`; `focal_length_mm` `PositiveIntegerField(null, blank, ≥ 1)`; `mount` П `CharField(120, blank=True)`; `year` `PositiveSmallIntegerField(null, blank, 1600–2100)`, «година израде или набавке»; `location` `CharField(20, choices=Location, default="observatory")`: `OBSERVATORY="observatory"`, `PORTABLE="portable"`; `is_public` `BooleanField(default=True)` («користи се на јавним посматрањима»); `description` П `TextField(blank=True)`; `photo`, `photo_width`, `photo_height` — как у `Person`. `ordering = ["order", "pk"]`; `__str__` → `name`. Свойство `focal_ratio` (6.3.6).

**`PriceItem`** — `category` `CharField(20, choices=Category)`: `OBSERVATORY="observatory"`, `PLANETARIUM="planetarium"`, `GROUPS="groups"`, `MEMBERSHIP="membership"`; `name` П `CharField(200)`; `price_rsd` `PositiveIntegerField`; `unit` П `CharField(100, blank=True)`; `note` П `CharField(300, blank=True)`; `valid_from`, `valid_until` — `DateField(null, blank)`. Ограничение `society_priceitem_valid_range`: `valid_from IS NULL OR valid_until IS NULL OR valid_until >= valid_from`. `ordering = ["order", "pk"]`; `__str__` → `f"{name} ({category label})"`. Метод `is_active_on(day: date) -> bool` (6.3.2).

**`OpeningHours`** — `venue` `CharField(20, choices=Venue)`: `OBSERVATORY="observatory"`, `PLANETARIUM="planetarium"`; `weekdays` `ArrayField(PositiveSmallIntegerField(choices=Weekday.choices), size=7)`; `opens_at` `TimeField`; `closes_at` `TimeField(null, blank)`; `season` `CharField(10, choices=Season, default="all")`: `ALL_YEAR="all" "All year"`, `WINTER="winter" "Winter"`, `SUMMER="summer" "Summer"`; `note` П `CharField(300, blank=True)`. Ограничение `society_openinghours_closes_after_opens`: `closes_at IS NULL OR closes_at > opens_at`. `clean()`: `weekdays` непуст, значения 1–7, без повторов; `save()` сортирует `weekdays`. `ordering = ["order", "pk"]`; `__str__` → `f"{venue label}: {format_weekdays} {format_time_range}"`.

**`Meeting`** — `name` П `CharField(200)`; `recurrence` П `CharField(200)` (обяз., «сваког првог понедељка у месецу»); `starts_at` `TimeField(null, blank)`; `location` П `CharField(200, blank=True)`; `description` П `TextField(blank=True)`. `ordering = ["order", "pk"]`; `__str__` → `name`.

**Фото** (`Person`, `Telescope`): `upload_to` — функция `society_photo_path(instance, filename) -> str` → `society/people/<uuid4().hex>.<ext>` или `society/telescopes/…`, `ext` — расширение в нижнем регистре; валидаторы — `FileExtensionValidator(["jpg","jpeg","png","webp"])` и размер ≤ 5 МБ (`5 * 1024 * 1024` байт). `alt` в шаблоне — `name` записи.

**Не меняется:** `core.SiteSettings` и его миграции.

### 6.2 Админка (`apps/society/admin.py`, все — `TabbedTranslationAdmin`, без своих шаблонов)
| Модель | `list_display` | `list_filter` | `search_fields` | `list_editable` |
|---|---|---|---|---|
| `HistorySection` | `title`, `order` | — | `title_sr`, `title_en` | `order` |
| `Person` | `name`, `role`, `year_from`, `year_to`, `has_photo` (boolean), `order` | `role` | `name_sr`, `name_en` | `order` |
| `Telescope` | `name`, `kind`, `aperture_mm`, `focal_length_mm`, `location`, `is_public`, `order` | `kind`, `location`, `is_public` | `name_sr`, `name_en` | `order` |
| `PriceItem` | `name`, `category`, `price_rsd`, `unit`, `valid_from`, `valid_until`, `is_active_today` (boolean), `order` | `category` | `name_sr`, `name_en` | `price_rsd`, `order` |
| `OpeningHours` | `venue`, `weekdays_display`, `time_display`, `season`, `order` | `venue`, `season` | — | `order` |
| `Meeting` | `name`, `recurrence`, `starts_at`, `location`, `order` | — | `name_sr`, `name_en` | `order` |

Форма `OpeningHoursAdminForm` (`apps/society/forms.py`): `weekdays` — `TypedMultipleChoiceField(coerce=int, choices=Weekday.choices, widget=CheckboxSelectMultiple)`; поля в форме по id `id_weekdays_0` … `id_weekdays_6`. `weekdays_display`/`time_display` — через функции 6.3. `is_active_today` — `is_active_on(timezone.localdate())`.

### 6.3 Правила предметной области (`apps/society/services.py`)
Сегодня — `django.utils.timezone.localdate()` (Europe/Belgrade). Тире в диапазонах — `–` (U+2013) без пробелов.

**6.3.1 `season_for(day: date) -> str`** — `"summer"`, если `datetime.combine(day, time(12), ZoneInfo("Europe/Belgrade")).dst()` не ноль, иначе `"winter"`.
| `day` | результат |
|---|---|
| 2026-01-15 | winter |
| 2026-03-28 | winter |
| 2026-03-29 (переход на летнее) | summer |
| 2026-07-15 | summer |
| 2026-10-24 | summer |
| 2026-10-25 (переход на зимнее) | winter |

**6.3.2 `PriceItem.is_active_on(day)`** — `(valid_from is None or valid_from <= day) and (valid_until is None or day <= valid_until)`.
| `valid_from` | `valid_until` | `day` | результат |
|---|---|---|---|
| — | — | 2026-07-15 | True |
| 2026-01-01 | — | 2025-12-31 | False |
| 2026-01-01 | — | 2026-01-01 | True |
| — | 2026-12-31 | 2026-12-31 | True |
| — | 2026-12-31 | 2027-01-01 | False |
| 2026-06-01 | 2026-06-01 | 2026-06-01 | True |

**6.3.3 `format_weekdays(days) -> str`** — дни сортируются по ISO; 1 день → название; 2 дня → `"%(first)s and %(last)s"`; ≥ 3 подряд → `первый–последний`; ≥ 3 не подряд → через `", "`, последний — через `" and "` (тот же msgid `"%(first)s and %(last)s"`, где `first` — список через запятую). Названия — метки `Weekday` (`sr`: строчные, «понедељак»…); первая буква результата — заглавная (`capfirst`). Без переноса через неделю: `[7, 1]` → «Понедељак и недеља».
| `days` | `sr` | `en` |
|---|---|---|
| `[6]` | Субота | Saturday |
| `[5, 6]` | Петак и субота | Friday and Saturday |
| `[6, 5]` | Петак и субота | Friday and Saturday |
| `[1, 2, 3, 4, 5]` | Понедељак–петак | Monday–Friday |
| `[5, 6, 7]` | Петак–недеља | Friday–Sunday |
| `[1, 3, 5]` | Понедељак, среда и петак | Monday, Wednesday and Friday |
| `[7, 1]` | Понедељак и недеља | Monday and Sunday |

**6.3.4 `format_time_range(opens_at, closes_at) -> str`, `format_rsd(amount) -> str`** — время `HH:MM`, 24 ч в обоих языках.
| вход | `sr` | `en` |
|---|---|---|
| 20:00, 22:00 | 20:00–22:00 | 20:00–22:00 |
| 19:00, `None` | од 19:00 | from 19:00 |
| 09:05, 10:00 | 09:05–10:00 | 09:05–10:00 |
| `format_rsd(100)` | 100 дин. | 100 RSD |
| `format_rsd(1400)` | 1400 дин. | 1400 RSD |
| `format_rsd(0)` | бесплатно | free |

msgid: `"from %(time)s"`, `"%(amount)s RSD"`, `"free"`.

**6.3.5 `Person.years_label`**
| `year_from` | `year_to` | `sr` | `en` |
|---|---|---|---|
| 1934 | 1946 | 1934–1946 | 1934–1946 |
| 2020 | — | од 2020. | since 2020 |
| — | 1946 | до 1946. | until 1946 |
| — | — | (пусто) | (пусто) |

msgid: `"since %(year)s"`, `"until %(year)s"`.

**6.3.6 `Telescope.focal_ratio -> Decimal | None`** — `focal_length_mm / aperture_mm`, округление до 0.1 `ROUND_HALF_UP`; `None`, если одно из полей пусто. 1000/100 → `10.0`; 900/114 → `7.9`; 1200/150 → `8.0`; 1000/`None` → `None`. В шаблоне — `f/{{ focal_ratio|floatformat:"-1" }}` («f/10»; дробная часть — с десятичным разделителем языка, тестом не проверяется).

**6.3.7 Часы**
- `hours_for_day(day) -> list[HoursRow]`: записи с `season in ("all", season_for(day))`; порядок — объект (`observatory`, `planetarium`), затем `order`, `pk`.
- `hours_by_venue(day) -> list[VenueHours]`: все записи; объекты в том же порядке (объекты без записей пропускаются); внутри — сезон (`all`, `winter`, `summer`), затем `order`, `pk`; `is_current = season in ("all", season_for(day))`.
- `price_groups(day, categories: Sequence[str] | None = None) -> list[PriceGroup]`: только `is_active_on(day)`; группы в порядке `observatory`, `planetarium`, `groups`, `membership`; пустые пропускаются; внутри — `order`, `pk`.

Типы (frozen dataclass в `services.py`):
`HoursRow(venue, venue_label, season, season_label, days_label, time_label, note, is_current)`, `VenueHours(venue, venue_label, rows: tuple[HoursRow, ...])`, `PriceRow(name, unit, note, amount_label)`, `PriceGroup(category, label, rows: tuple[PriceRow, ...])`. Метки — уже переведённые строки активного языка.

### 6.4 URL, views, шаблоны, контекст
`apps/society/urls.py`, `app_name = "society"`; в `config/urls.py` — `path("", include("apps.society.urls"))` внутри `i18n_patterns`; при `DEBUG` — `static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)`.

| Путь (`<lang>` = `sr`, `sr-latn`, `en`) | URL-имя | view | шаблон | контекст view | `<title>` (msgid) |
|---|---|---|---|---|---|
| `/<lang>/o-drustvu/` | `society:about` | `about` | `society/about.html` | `history_sections`, `founders`, `presidents`, `board_members` | `About the society` |
| `/<lang>/teleskopi/` | `society:telescopes` | `telescopes` | `society/telescopes.html` | `telescopes` | `Telescopes` |
| `/<lang>/cene/` | `society:prices` | `prices` | `society/prices.html` | — (тег `price_list`) | `Prices` |
| `/<lang>/raspored/` | `society:schedule` | `schedule` | `society/schedule.html` | `meetings` | `Schedule` |
| `/<lang>/kontakt/` | `society:contact` | `contact` | `society/contact.html` | `map_url` | `Contact` |

`<title>` — `«<страница> — {{ site_settings.society_name }}»`; `description` — по одной строке gettext на страницу (текст — `frontend-dev`, перевод — `content-editor`). `map_url` = `https://www.openstreetmap.org/?mlat=<lat>&mlon=<lon>#map=17/<lat>/<lon>` (значения `observatory_lat/lon` как есть); при нулевых координатах — `""`, ссылки нет.

**Inclusion tags** — `apps/society/templatetags/society_tags.py`, `{% load society_tags %}`:
| Тег | Шаблон (`frontend-dev`) | Контекст шаблона | Где |
|---|---|---|---|
| `{% opening_hours_summary %}` | `society/_opening_hours_summary.html` | `hours_rows` (`hours_for_day(today)`) | главная (`home-visit`), подвал, «Контакт» |
| `{% opening_hours_full %}` | `society/_opening_hours_full.html` | `venues` (`hours_by_venue(today)`) | «Распоред» |
| `{% price_list %}` / `{% price_list "observatory,planetarium" %}` | `society/_price_list.html` | `price_groups`, `is_summary` (True, если категории заданы), `prices_url` | «Цене» (все); главная (билеты) |

Пустые состояния (msgid, текст выводит partial или страница):
- часы пусты → `hours-empty`: `"Opening hours are not published yet. Please call us."` + телефон из `SiteSettings` (во всех трёх местах);
- цены пусты: на «Цене» → `prices-empty`: `"Prices are not published yet. Please call us."` + телефон; на главной (`is_summary`) — ничего;
- `telescopes-empty`: `"The list of telescopes is being prepared."`;
- `meetings-empty`: `"There are no regular meetings in the schedule yet."`;
- `about-empty` (нет ни истории, ни людей): `"The history of the society is being prepared."`.

Главная: блок `#visit` (`data-testid="home-visit"`) — контакты (как сейчас) + `opening_hours_summary` + `price_list "observatory,planetarium"` + ссылки на «Распоред» и «Цене». Подвал: секция «Opening hours» (`f-hours`) с `opening_hours_summary`; цен в подвале нет (решение владельца 9).

Навигация (`components/site_header.html`), по порядку: `home` «Home», `society:schedule` «Schedule», `society:prices` «Prices», `society:telescopes` «Telescopes», `society:about` «About the society», `society:contact` «Contact». Пункты «Visit us»/«Coming soon» из меню убираются (блок `#soon` на главной остаётся). Текущий пункт — `aria-current="page"` (сравнение `request.path` с адресом пункта).

### 6.5 `data-testid`
- шапка: `nav-home`, `nav-schedule`, `nav-prices`, `nav-telescopes`, `nav-about`, `nav-contact`;
- корни страниц: `page-about`, `page-telescopes`, `page-prices`, `page-schedule`, `page-contact`;
- «О друштву»: `history-section` (каждая), `people-founders`, `people-presidents`, `people-board`, `person-card` (каждая; внутри годы — `person-years`), `about-empty`;
- «Телескопи»: `telescope-card` (каждая), `telescopes-empty`;
- цены: `price-table` (каждая таблица) с атрибутом `data-category="<category>"`, `prices-empty`;
- часы: `opening-hours` (полный блок «Распореда»; ряд с `data-current="true|false"`), `opening-hours-summary`, `hours-empty`;
- встречи: `meeting-list`, `meeting-item`, `meetings-empty`;
- главная: `home-visit`; «Контакт»: `contact-details`, `map-link`.
Существующие (`site-header`, `site-footer`, `language-switcher`, `lang-*`, `theme-toggle`, `home-hero`) не меняются.

### 6.6 e2e-сценарий 5 (текст для `ARCHITECTURE.md` §8)
«Волонтёр в админке меняет цену и часы работы и добавляет телескоп → изменения видны на главной, в подвале всех страниц и на страницах «Цене», «Распоред», «Телескопи».»

Шаги для `e2e-qa`: фикстура создаёт через ORM суперпользователя, `PriceItem(category="observatory", name_sr="Одрасли", name_en="Adults", price_rsd=100, unit_sr="по особи", unit_en="per person")` и `OpeningHours(venue="observatory", weekdays=[5,6], opens_at=20:00, closes_at=22:00, season="all")` (сезон `all` — тест не зависит от даты). В админке (селекторы `#id_<поле>`, вкладки языков — кликом): `price_rsd` → 150, сохранить; `opens_at` → 20:30, сохранить; добавить `Telescope` (`name_sr` «Добсон 300», `name_en` «Dobsonian 300», `kind` reflector, `aperture_mm` 300). Проверки: `/sr/cene/` — `price-table[data-category=observatory]` содержит «150 дин.», не содержит «100 дин.»; `/sr/` — `home-visit` содержит «150 дин.» и «20:30–22:00»; на `/sr/`, `/sr/o-drustvu/`, `/sr/teleskopi/`, `/sr/cene/`, `/sr/raspored/`, `/sr/kontakt/` подвал (`site-footer` → `opening-hours-summary`) содержит «20:30–22:00»; `/sr/raspored/` — `opening-hours` содержит «20:30–22:00»; `/sr/teleskopi/` — `telescope-card` «Добсон 300»; `/en/teleskopi/` — «Dobsonian 300»; `/en/cene/` — «150 RSD».

### 6.7 Команда `load_content`
`apps/core/management/commands/load_content.py` (общая для этапов 2 и 3). `python manage.py load_content [names …] [--path DIR]`; по умолчанию `names` = `CONTENT_FIXTURES = ("founders", "telescopes", "prices", "schedule")`, `DIR` = `BASE_DIR / "content"`. Поведение: читает `DIR/<name>.json` по порядку; модели — из ключей `"model"`; если файла нет или в любой из этих моделей есть записи → `CommandError` с именем файла/модели и числом записей, ничего не загружено; иначе всё — `loaddata` в одной `transaction.atomic`; вывод — число объектов по файлам. Удаления и `--force` нет (удаление данных — только с «ок» владельца).

### 6.8 Формат `content/` (`content-editor`)
`content/founders.json` — `society.historysection`, `society.person`; `content/telescopes.json` — `society.telescope`; `content/prices.json` — `society.priceitem`; `content/schedule.json` — `society.openinghours`, `society.meeting`; `content/README.md`. Формат — `loaddata` JSON с явными `pk` (с 1 в каждой модели). Переводимые поля — тройкой, как в миграции `core/0002`: `name` = `name_sr` (ћирилица), `name_en`. `weekdays` — список (`[5, 6]`), время — `"20:00:00"`, даты — `"2026-01-01"`. `photo` — `""`. Как `loaddata` взаимодействует с `modeltranslation` (порядок `name`/`name_sr`), — **не проверено**: проверяется AC-21/AC-22. Пустой раздел (нет данных на adrb.org) → файл с `[]` и пункт в `README.md`.

### 6.9 Поток
Волонтёр → Django admin → модели `society` → (`services` → inclusion tags / views) → страницы. Внешних источников и кэша нет; страницы не кэшируются. Начальные данные: `content/*.json` → `load_content` (вручную, один раз на чистой БД).

## 7. Задания ролям и общие имена
Порядок: «ок» владельца на спецификацию и раздел 9 → параллельно: `content-editor` (запросы к adrb.org и фикстуры), `designer` (макеты), `backend-dev` + `qa-engineer` → `frontend-dev` (после макетов; имена — из раздела 6) + `e2e-qa` → `content-editor` (`/translations`: строки интерфейса после backend и frontend) → `load_content` на dev-БД → `/check` → `reviewer` + `security-reviewer` (новые публичные страницы, загрузка файлов) → скриншоты.

| Роль | Задача | Файлы |
|---|---|---|
| designer | Макеты «О друштву» (история, карточки людей по ролям), «Телескопи» (карточки, метка «на јавним посматрањима», без фото и с фото), «Распоред» (часы по объектам и сезонам, текущий сезон, встречи); пустые состояния; меню из 6 пунктов (6.4); формат суммы «100 дин.»; `data-testid` из 6.5. Светлая/тёмная, 360 px. | `design/about.html`, `design/telescopes.html`, `design/schedule.html`, `design/README.md` |
| backend-dev | Приложение `apps.society` по 6.1–6.4, 6.7: модели, миграция `0001_initial`, `translation.py`, `admin.py`, `forms.py`, `services.py`, `views.py`, `urls.py`, `templatetags/society_tags.py`; `load_content`; `INSTALLED_APPS`; `include` в `i18n_patterns`, media при `DEBUG`; Pillow (`uv add pillow` в контейнере). Строки — gettext, msgid английские. mypy strict, ruff. | `apps/society/**`, `apps/core/management/__init__.py`, `apps/core/management/commands/__init__.py`, `apps/core/management/commands/load_content.py`, `config/settings/base.py`, `config/urls.py`, `pyproject.toml`, `uv.lock` |
| qa-engineer | AC-1…AC-22: правила (unit), модели, админка, загрузка фото (PNG генерировать Pillow в памяти), `load_content` на фикстурах во временном каталоге, проверка `content/*.json` (integration); страницы и единый источник (views). Тест обратимости `society` — с учётом F16. | `tests/unit/test_society_rules.py`, `tests/integration/test_society_models.py`, `tests/integration/test_society_admin.py`, `tests/integration/test_load_content.py`, `tests/integration/test_content_fixtures.py`, `tests/views/test_society_pages.py`, `tests/views/test_single_source.py` |
| frontend-dev | Шаблоны страниц и partials по 6.4–6.5 и макетам; меню; блок `home-visit`; часы в подвале; `<title>`/`description`; CSS новых компонентов. Правила шаблонов ADR 0003 (кнопки — `<button>`, без `|safe`); тексты из БД — `linebreaks`/автоэкранирование; `<img>` с `alt="{{ name }}"`, `width`/`height` из `photo_width/height`, `loading="lazy"`. | `templates/society/about.html`, `telescopes.html`, `prices.html`, `schedule.html`, `contact.html`, `_opening_hours_summary.html`, `_opening_hours_full.html`, `_price_list.html`; `templates/home.html`, `templates/components/site_header.html`, `site_footer.html`; `static/css/main.css` |
| e2e-qa | AC-24…AC-27: сценарий 5 (6.6), axe на 6 страницах, 360 px, язык на «Телескопи». Фикстура данных — ORM (как `site_settings` в `conftest.py`). | `e2e/pages/society_pages.py`, `e2e/pages/admin_pages.py`, `e2e/test_society_admin_to_site.py`, `e2e/test_accessibility.py`, `e2e/test_mobile_layout.py`, `e2e/test_language_switch.py`, `e2e/conftest.py` |
| content-editor | (1) `/content-import founders`, `telescopes`, `prices`, `schedule` по списку раздела 9 → `content/*.json` по 6.8, английский перевод в `_en`, `content/README.md`; спорное — решение 14 и список вопросов к обществу в отчёт. (2) `/translations`: новые строки `locale/sr`, `locale/en` (`sr`: названия дней строчными, «%(amount)s дин.», «од %(year)s.», «до %(year)s.»). | `content/founders.json`, `content/telescopes.json`, `content/prices.json`, `content/schedule.json`, `content/README.md`, `locale/sr/LC_MESSAGES/django.po`/`.mo`, `locale/en/LC_MESSAGES/django.po`/`.mo` |
| tech-writer | README: раздел «Initial content» (`load_content`, только на пустой БД), media в dev | `README.md` |
| architect | После «ок»: ADR 0005, 0006; правки `ARCHITECTURE.md` (раздел 5) | `docs/adr/0004-admin-theme.md` (статус), `docs/adr/0005-*.md`, `docs/adr/0006-*.md`, `docs/ARCHITECTURE.md` |
| тимлид | `PLAN.md`: в этап 3 — «тема админки: оценка Unfold вместе с редактором (ADR 0005)»; `CONTENT.md` — вопросы к обществу (AC-28); скилл `/content-import`, шаг 2 — `load_content` вместо `loaddata`; AC-23, AC-29, AC-30 | `docs/PLAN.md`, `docs/CONTENT.md`, `.claude/skills/content-import/SKILL.md` |
| data-engineer, devops | не участвуют (Dockerfile не меняется: Pillow ставится `uv sync`; бэкап тома media — этап 7) | — |

**Общие имена на стыке** (все — раздел 6):
- приложение `apps.society`; модели `HistorySection`, `Person`, `Telescope`, `PriceItem`, `OpeningHours`, `Meeting`; перечисления `Weekday`, `Person.Role`, `Telescope.Kind`, `Telescope.Location`, `PriceItem.Category`, `OpeningHours.Venue`, `OpeningHours.Season` и их значения (6.1); поля — 6.1; ограничения `society_person_years_order`, `society_priceitem_valid_range`, `society_openinghours_closes_after_opens`;
- `apps.society.services`: `season_for`, `format_weekdays`, `format_time_range`, `format_rsd`, `hours_for_day`, `hours_by_venue`, `price_groups`, `HoursRow`, `VenueHours`, `PriceRow`, `PriceGroup`; методы моделей `PriceItem.is_active_on`, `Person.years_label`, `Telescope.focal_ratio`; `society_photo_path`; форма `OpeningHoursAdminForm`;
- URL-имена `society:about|telescopes|prices|schedule|contact`, пути 6.4; контекст `history_sections`, `founders`, `presidents`, `board_members`, `telescopes`, `meetings`, `map_url`; теги `opening_hours_summary`, `opening_hours_full`, `price_list` и контекст `hours_rows`, `venues`, `price_groups`, `is_summary`, `prices_url`; шаблоны 6.4;
- `data-testid` — 6.5; селекторы админки в e2e — `#id_<поле>`, `#id_weekdays_<0–6>`;
- команда `load_content`, `CONTENT_FIXTURES`, `--path`; файлы `content/founders|telescopes|prices|schedule.json`.

## 8. Проверка и бюджет
- `/check` полностью (pytest все слои, e2e, ruff, mypy, `makemigrations --check`); `/translations`.
- После `load_content` на dev-БД — глазами, во встроенном браузере (`http://localhost:8100`):
  - шесть страниц (главная + 5) × `sr` светлая на 360 px и 1280 px — 12;
  - пять новых страниц × `sr-latn` и `en`, светлая, 1280 px — 10;
  - шесть страниц × `sr`, тёмная, 360 px — 6;
  - админка: формы `OpeningHours` и `PriceItem` на 1280 и 360 px — 4.
  Итого 32 скриншота; проверка — AC-30.
- Бюджет: `architect` — этот запуск (сопоставимо со спецификацией этапа 1: 129k токенов, +0–1% недельного лимита) и короткий второй после «ок» (ADR 0005, 0006, правки `ARCHITECTURE.md`; ~40k, ≤ 1%). `data-engineer` не нужен (внешних источников данных нет). Оценки — не измерения; учёт — `/budget`.

## 9. Внешние запросы
Одно «ок» на весь список. Все — только чтение.

**adrb.org** (выполняет `content-editor` через `/content-import`; один поток, пауза ≥ 2 с; общий `User-Agent` без имён и контактов; исходники — во временную папку вне репозитория):
| # | Запрос | Сколько | Зачем |
|---|---|---|---|
| 1 | `GET https://adrb.org/robots.txt` | 1 | правила для роботов; при запрете `/wp-json/` — сразу путь 4 |
| 2 | `GET https://adrb.org/wp-json/wp/v2/pages?per_page=100&_fields=id,slug,link,title,parent,modified` | 1 (+1, если `X-WP-TotalPages` = 2) | список страниц с id |
| 3 | `GET https://adrb.org/wp-json/wp/v2/pages/<id>?_fields=id,slug,link,title,content,modified` | до 8: «Историја друштва», «Председници Друштва», «О друштву», «Чланарина», «Опсерваторија», «Планетаријум», ещё до 2 найденных в списке (телескопы, контакт) | тексты разделов |
| 4 | `GET https://adrb.org/` (HTML) | 1 | часы на главной (виджеты темы в REST не видны) |
| 4а | если REST закрыт (`401`/`403`/`404`): HTML тех же страниц по ссылкам меню из запроса 4 | вместо 2–3, до 9 | тексты разделов |

Итого — не больше 12 запросов. Изображения не запрашиваются. Внешние ссылки из перенесённых текстов **не** проверяются в этом «ок»: `content-editor` выписывает их списком, тимлид приносит его на отдельное «ок».

**PyPI** (выполняет `backend-dev` в контейнере `web`): `uv add pillow` — индекс `pypi.org/simple/pillow/` и колесо с `files.pythonhosted.org` (2–4 запроса); пересборка образа `docker compose -f docker-compose.dev.yml up -d --build` скачивает колесо ещё раз (1–2). Версия Pillow с колёсами для Python 3.13 / Linux — **не проверено**, берётся последняя, которую выберет `uv`.

**Не нужны:** Mars API, GitHub (пуш — отдельное «ок»), PyPI для Unfold (решение 8В). Если владелец выберет 8Б — дополнительно `uv add django-unfold` (2–4 запроса к PyPI) и чтение документации Unfold (до 5 страниц `unfoldadmin.com`).

## 10. Вопросы владельцу
1. **Тема админки:** штатная до этапа 3, Unfold оценивается на этапе 3 вместе с редактором текста (ADR 0005 заменяет 0004). — Рекомендую да. Если оценивать сейчас (8Б) — `backend-dev` делает спайк в отдельной ветке, +PyPI-запросы, критерий 3 (с телефона — событие и новость) остаётся непроверенным до этапа 3.
2. **Фото:** `ImageField` + Pillow сейчас (ADR 0006), поля пустые до разрешения общества. — Рекомендую да. Если нет — без Pillow и media; поля фото добавятся миграцией позже, карточки этапа 2 без изображений.
3. **Адреса страниц:** сербские латинские слаги для всех языков (`/en/teleskopi/`). — Рекомендую да. Если английские (`/en/telescopes/`, `/sr/telescopes/`) — меняется только `urls.py`; если переводимые — URL зависят от `.po`, нужны тесты на все языки и откат `sr-latn`.
4. **Меню:** страницы `PLAN.md` (Распоред, Цене, Телескопи, О друштву, Контакт) вместо пунктов макета «Опсерваторија»/«Планетаријум». — Рекомендую да. Если по макету — страницы собираются по объектам (часы+цены+телескопы на «Опсерваторија»), сценарий 5 и `PLAN.md` переписываются.
5. **Спорное время до ответа общества:** сезонная версия (зимой с 20:00, летом с 21:00) с примечанием «проверите телефоном», граница сезонов — переход на летнее/зимнее время. — Рекомендую да. Если версия главной (пт/сб 20:00–22:00 круглый год) — одна запись `all`, сезоны пока не используются.
6. **История общества** — модель `HistorySection` (разделы прозы, правятся в админке). — Рекомендую да. Если шаблон с gettext — волонтёры не смогут её править, текст — в `.po`.
7. **Начальные данные** — команда `load_content` (только на пустые таблицы), не миграция данных. — Рекомендую да. Если миграция — данные общества попадают в тестовую БД, и изменение фикстур требует новых миграций.
8. **SEO:** на этапе 2 — только `<title>`/`description`; остальное — этап 3. — Рекомендую да.
9. **Где цены и часы:** главная — часы + билеты обсерватории и планетария; подвал — только часы; «Цене»/«Распоред» — полностью. — Рекомендую да. Если цены и в подвале — плюс `price_list` в подвале, проверка в AC-16.
10. **Внешние запросы раздела 9** (до 12 к adrb.org, 3–6 к PyPI) — одним «ок». Если adrb.org не одобрен — «данные перенесены» не выполняется; фикстуры заполняются только известными фактами из `CONTENT.md` с пометкой «не сверено».
