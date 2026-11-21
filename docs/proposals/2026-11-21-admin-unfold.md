# Доработка вне этапа: внедрение темы админки Unfold — спецификация

Статус: одобрено владельцем 2026-11-21 («ок, по рекомендациям»: решения 1–20 и вопросы 1–8, внешние запросы раздела 9)
Автор: architect. База: `fccbecb` (код — как в `8712adf`; патч спайка `spike/unfold` — у тимлида). Issue: #15 (milestone этапа 3, метка `stage:3`).

## 0. Цель и границы
- **Цель:** волонтёр работает в админке в теме Unfold — на сербском, на телефоне, в светлой и тёмной теме; вкладки языков и редактор текста выглядят как часть темы; сайт не делает внешних запросов, а тесты админки не зависят от классов Tailwind.
- **Входит** (8 условий ADR 0008):
  - зависимость `django-unfold` 0.110.1 (как в `uv.lock` спайка), `"unfold"` в `INSTALLED_APPS`; базовые классы всех 10 `ModelAdmin` проекта — Unfold + `TabbedTranslationAdmin` через общий базовый класс (решение 1); `User` и `Group` — на классах Unfold (решение 10);
  - настройка `UNFOLD`: название админки на `sr`/`en`; тема — по системе с переключателем (решения 4, 5);
  - условие 1 — селекторы e2e и сообщение об успехе на устойчивых признаках; 3 integration-теста значков «да/нет» проверяют значение; `e2e/test_admin_offline.py` расширен на страницы Unfold;
  - условие 2 — перевод «Choose file to upload», плейсхолдеров «Date»/«Time» и прочих английских строк Unfold на `sr`-страницах через `locale/` проекта (решение 8);
  - условие 3 — CSS админки `static/css/admin.css`: вкладки modeltranslation (jQuery UI из `static/vendor/`) и `django-prose-editor` в стиле Unfold, светлая и тёмная тема;
  - условие 4 — нет горизонтальной прокрутки на 360 px: форма `Person` и остальные формы и списки 6.2, обе темы;
  - условие 5 — `next` на `/admin/login/` чинится (решение 9);
  - условие 6 — mypy override `unfold.*`; условие 7 — депрекации не глушатся, тест следит, что они только из `unfold`;
  - условие 8 — инвентарь того, что в админке мешает CSP (inline-скрипты, `eval` Alpine, importmap), — запись в `ARCHITECTURE.md` §9 как вход этапа 7; сама политика — нет.
- **Не входит:** свои шаблоны админки (только с новым ADR); CSP и заголовки безопасности (этап 7); дашборд, свои страницы, навигация боковой панели, фильтры и виджеты `unfold.contrib.*`; фирменные цвета и логотип (вопрос 2; логотипа нет — `design/README.md`); полный axe-аудит админки как блокирующая проверка (решение 15); обновление Unfold выше 0.110.1; инструкция для волонтёров (этап 8).
- **Готово, когда** (`docs/PLAN.md`, этап 3, пункт «Внедрение Unfold…», с уточнениями): выполнены 8 условий ADR 0008 — AC-1…AC-19 зелёные; `/check` полностью зелёный (AC-20); скриншоты админки просмотрены (AC-21); инвентарь CSP записан (AC-22).

## 1. Факты
| # | Факт | Источник |
|---|---|---|
| F1 | django-unfold 0.110.1 (релиз 2026-11-01), MIT, единственная зависимость `django>=5.2`, заявлены Django 5.2/6.0/6.1; `manage.py check` чисто на Django 6.1.3; шрифты Inter и Material Symbols — в пакете; админка без внешних запросов; тёмная тема есть. | ADR 0008 (спайк) |
| F2 | Патч спайка: 4 файла `admin.py` — 10 классов стали `(TabbedTranslationAdmin, ModelAdmin)` (импорт `from unfold.admin import ModelAdmin`); `"unfold"` — сразу после `"modeltranslation"`, перед `"django.contrib.admin"`; `pyproject.toml` — `"django-unfold>=0.110.1"`; `uv.lock` — пакет 0.110.1 с хешами sdist и wheel. Правок тестов в патче нет (4 строки `e2e/pages/admin_pages.py` спайка не сохранены). | `unfold-spike.patch` |
| F3 | Зарегистрировано 10 моделей: `core.SiteSettings`; `society.HistorySection`, `Person`, `Telescope`, `PriceItem`, `OpeningHours`, `Meeting`; `events.Event`; `blog.Post`, `Tag` — все на `TabbedTranslationAdmin`, своих шаблонов нет. `User`, `Group` — штатные `UserAdmin`/`GroupAdmin` Django. Колонки-значки: `PersonAdmin.has_photo`, `PriceItemAdmin.is_active_today`, `EventAdmin.has_cover`, `PostAdmin.is_visible` (`boolean=True`), поле `Telescope.is_public`. | `apps/*/admin.py` |
| F4 | Падают при Unfold 3 теста (ищут `<img>`, `alt="True"`, `icon-yes`): `tests/integration/test_events_blog_admin.py::test_event_changelist_has_cover_column_shows_icons`, `::test_post_changelist_is_visible_column_shows_icons`, `tests/integration/test_society_admin.py::test_priceitem_changelist_active_today_icon_true_for_current_false_for_expired`. Тест `test_tag_changelist_post_count_column_counts_posts_of_the_tag` ищет `td.field-post_count` и не падает → Unfold сохраняет классы ячеек `field-<имя>` (вывод из итога спайка). | тесты, ADR 0008 |
| F5 | Селекторы `e2e/pages/admin_pages.py`: вход — `goto("/admin/login/")`, `input[type=submit]`, ожидание `/admin/$`; сохранение — `input[name='_save']`; успех — `ul.messagelist li.success`; вкладки — `a[href='#tab_id_<поле>_<язык>']`; редактор — `contenteditable` внутри предка `textarea#id_…`; select2 — соседний `span.select2`. Тесты админки: `test_admin_offline.py`, `test_events_blog_admin_to_site.py`, `test_society_admin_to_site.py`. | `e2e/` |
| F6 | Язык админки: `/admin/` вне `i18n_patterns` → `LocaleMiddleware` берёт cookie, затем `Accept-Language`, затем `LANGUAGE_CODE = "sr"`. `admin_client` без заголовка → `sr`. В e2e локаль браузера не задана — по памяти, Playwright шлёт `en-US` → админка в e2e сейчас на `en` (**не проверено**). | `config/settings/base.py`, `e2e/conftest.py` |
| F7 | В настройках нет `LOGIN_REDIRECT_URL` (по умолчанию `/accounts/profile/`), нет `site_header`/`site_title`; `JQUERY_UI_URL = "vendor/jquery-ui/jquery-ui.min.js"`; `LOCALE_PATHS = [BASE_DIR / "locale"]`. Тестовые настройки и `pyproject.toml` не превращают предупреждения в ошибки (`filterwarnings` — только `ignore:No directory at:UserWarning`); `PYTHONWARNINGS` в Dockerfile и compose не задан. | `config/settings/*.py`, `pyproject.toml`, `Dockerfile` |
| F8 | mypy: `strict`, `disallow_subclassing_any = false`; overrides `ignore_missing_imports` — список модулей `environ.*`, `modeltranslation.*`, `django_prose_editor.*`, `js_asset.*`. У `unfold` нет `py.typed`. | `pyproject.toml`, ADR 0008 |
| F9 | `/translations` собирает строки `makemessages … --ignore=.venv` → строки из пакета `unfold` не извлекаются. По памяти: `makemessages` сливает `.po` через `msgmerge`, записи без источника становятся устаревшими (`#~`) и не компилируются → ручная запись «Choose file to upload» в `.po` пропадёт при следующем `/translations` (**не проверено** в репозитории, проверяет AC-6). | `.claude/skills/translations/SKILL.md` |
| F10 | В `locale/sr/…/django.po` есть `msgid "Time"` → «Време» (колонка `OpeningHoursAdmin.time_display`, `apps/society/admin.py:80`), нет `msgid "Date"`. Гипотеза: плейсхолдеры Unfold — `gettext("Date")`/`gettext("Time")`, и «Time» переведён по совпадению; переименование колонки сломало бы перевод (**не проверено**, шаг 0). | `locale/sr/LC_MESSAGES/django.po` |
| F11 | Django: каталоги `LOCALE_PATHS` имеют приоритет над каталогами приложений — `locale/` проекта переопределяет msgid любого пакета. Вход админки: без `next` в GET/POST `LoginView` ведёт на `LOGIN_REDIRECT_URL`; штатный шаблон всегда кладёт скрытое `next` = `admin:index`, шаблон Unfold (по спайку) — нет; `next` проверяется `url_has_allowed_host_and_scheme`. Сообщение об успехе — msgid `The {name} “{obj}” was added successfully.` (по памяти; проверяется AC-11, AC-14). | Django |
| F12 | Стили сайта — `static/css/main.css` (`--accent` #1d4f91 / тёмная #8db9f2, тема — `data-theme` + `prefers-color-scheme`); своего CSS админки нет. `static/admin/` не существует; префикс `admin/` — пространство статики Django admin, `STATICFILES_DIRS` перекрывают пакеты → свой файл туда класть нельзя. Статика собирается `collectstatic` при сборке образа, отдаёт WhiteNoise. | `static/`, `Dockerfile` |
| F13 | По памяти, **не проверено**: настройки Unfold — словарь `UNFOLD` (`SITE_TITLE`, `SITE_HEADER`, `SITE_SYMBOL`, `SITE_LOGO`, `THEME`, `COLORS`, `STYLES`, `SCRIPTS`, `SIDEBAR`, `ENVIRONMENT`, `DASHBOARD_CALLBACK`); тёмная тема — класс `dark` на `<html>`, ставит Alpine.js, выбор хранится в `localStorage`, по умолчанию — по системе; Alpine — стандартная сборка (выражения через `new Function` → под CSP нужен `'unsafe-eval'` или CSP-сборка); значки boolean — Material Symbols; документация Unfold рекомендует перерегистрировать `User`/`Group` с формами `unfold.forms` и порядок `class X(ModelAdmin, TabbedTranslationAdmin)` (спайк работал с обратным). | — |
| F14 | По памяти, **не проверено**: CSS `django-prose-editor` берёт цвета из CSS-переменных штатной админки (`--body-bg`, `--body-fg`, `--border-color`, …); Unfold их не задаёт → редактор остаётся светлым (симптом спайка). jQuery UI 1.13 tabs ставит `role="tablist"`/`"tab"`/`"tabpanel"` и `aria-selected`. | — |
| F15 | Причина ширины 472 px у формы `Person` в тёмной теме на 360 px — неизвестна (**не проверено**). | ADR 0008 |

## 2. Критерии приёмки
Общее: integration — `admin_client` (суперпользователь), язык по умолчанию `sr`, для `en` — `HTTP_ACCEPT_LANGUAGE="en"`; время фиксировано, где тест зависит от даты (как сейчас). HTML — разбором (`tests/html_helpers.py`). e2e: тема — помощник `use_admin_theme(page, "light"|"dark")` (6.4); язык админки в e2e задаётся явно (cookie `django_language` или локаль контекста — 6.4). Никаких селекторов по классам Tailwind (6.3).

| AC | Вход → результат | Кто проверяет | Слой |
|---|---|---|---|
| AC-1 | `GET /admin/`, список и форма добавления каждой из 10 моделей F3, `User`, `Group` → `200` (у `SiteSettings`: список → `302` на форму pk=1, форма изменения → `200`, добавление при существующей записи → `403` — как сейчас); шаблон `admin/change_form.html`/`change_list.html` взят из пакета `unfold` (`template.origin.name` содержит `/unfold/`); `admin.site._registry[M]` для 10 моделей — экземпляр и `unfold.admin.ModelAdmin`, и `TabbedTranslationAdmin`; для `User`/`Group` — `unfold.admin.ModelAdmin` | qa-engineer | integration |
| AC-2 | Форма каждой переводимой модели → вкладки `sr`/`en` как сейчас (классы `mt`, `mt-field-<поле>-sr`, `mt-default` у `_sr`); `_sr` обязателен (POST без `title_sr`/`name_sr` → ошибка формы); `media` формы содержит `vendor/jquery-ui/jquery-ui.min.js` и `modeltranslation/js/tabbed_translation_fields.js`, нет `ajax.googleapis.com`, `code.jquery.com`, `cdn` в адресах скриптов и стилей; отрисованные страницы `/admin/login/`, `/admin/`, форма `Event` и форма добавления `User` содержат `<link rel="stylesheet" href="/static/css/admin.css">` (через `UNFOLD["STYLES"]`, уточнение по шагу 0) | qa-engineer | integration |
| AC-3 | Значки «да/нет» (3 переписанных теста F4): для каждой строки `cl.result_list` значение колонки (`django.contrib.admin.utils.lookup_field(<колонка>, obj, cl.model_admin)`) = ожидаемому (`has_cover`: с обложкой `True`, без — `False`; `is_visible`: видимая `True`, будущая `False`; `is_active_today`: текущая `True`, истёкшая `False`); в HTML у каждой строки ровно одна `td.field-<колонка>`; разметка ячейки `True` ≠ разметке ячейки `False`. Без `img`, `alt`, `icon-yes` и имён значков темы | qa-engineer | integration |
| AC-4 | Форма `Event`, `Post` → у `description_sr/_en`, `body_sr/_en` по-прежнему маркер редактора `data-django-prose-editor-configurable`; POST с `body_sr="<p>a</p><script>x</script>"` → в БД `<p>a</p>` (как AC-16 этапа 3) | qa-engineer | integration |
| AC-5 | `sr`: форма добавления `Person` → в тексте или атрибутах `placeholder`/`title`/`aria-label` есть «Изаберите датотеку за отпремање», нет «Choose file to upload»; форма `Event` → `#id_starts_at_0[placeholder]` = «Датум», `#id_starts_at_1[placeholder]` = «Време». `en` → «Choose file to upload», «Date», «Time». Плюс каждая строка из списка 6.5 на своей странице — по-сербски на `sr` | qa-engineer | integration |
| AC-6 | Для каждого msgid из `apps/core/admin_strings.py` (`UNFOLD_STRINGS`) → `override("sr")`: `gettext(msgid) != msgid` и = переводу 6.5; в `locale/sr/LC_MESSAGES/django.po` у них нет `#~` и `fuzzy`; после `makemessages -l sr -l en --ignore=.venv --ignore=e2e --ignore=tests` записи остаются активными (проверка `content-editor` и `/check`) | qa-engineer (тест), content-editor (самопроверка) | unit |
| AC-7 | Название админки: `GET /admin/` на `sr` → `<title>` оканчивается на «Администрација АДРБ», в шапке тот же текст; на `en` — «ADRB administration»; нет «Django administration» / «Django site admin» | qa-engineer | integration |
| AC-8 | Вход: POST `/admin/login/` с верным паролем без `next` → `302`, `Location: /admin/`; с `next=/admin/blog/post/` → `/admin/blog/post/`; с `next=https://evil.example/` и `next=//evil.example/` → `/admin/`; неверный пароль → `200`, ошибка формы | qa-engineer | integration |
| AC-9 | Депрекации: рендер списка и формы `Event` и `Person` под `warnings.catch_warnings(record=True)` + `simplefilter("always")` → все `RemovedInDjango*Warning` и `DeprecationWarning` идут из файлов пакета `unfold` (`/unfold/` в `filename`), ни одного — из `apps/` или `config/` | qa-engineer | integration |
| AC-10 | Вход через страницу: `goto("/admin/login/")`, форма → URL `/admin/`; неавторизованный `goto("/admin/events/event/")` → страница входа → после входа URL `/admin/events/event/` | e2e-qa | e2e |
| AC-11 | Сценарии 4 и 5 (`test_events_blog_admin_to_site.py`, `test_society_admin_to_site.py`) и `test_admin_offline.py` зелёные на Unfold; `save()` подтверждает успех по URL списка и по тексту сообщения Django (6.3), не по классам; в `e2e/pages/admin_pages.py` нет селекторов по классам, кроме классов библиотек из 6.3 | e2e-qa (тест), reviewer (просмотр селекторов) | e2e |
| AC-12 | Без внешних запросов: вход, `/admin/`, список `Event`, формы `Person`, `Event`, `Post` — в светлой и тёмной теме → нет запросов к чужим хостам (шрифты, стили, скрипты), нет внешних `<script src>` и `<link href>` | e2e-qa | e2e |
| AC-13 | Вкладки и редактор, обе темы (форма `Event`, вкладка `description` `sr` → `en`): у активной вкладки (`role="tab"`, `aria-selected="true"`; если ролей нет — `li.ui-tabs-active`) и неактивной, панели вкладки, поля редактора (`contenteditable`) и его панели кнопок (селектор — 6.4) эффективный фон (первый непрозрачный у элемента или предков) по правилу 6.6: тёмная — яркость ≤ 0,2, светлая — ≥ 0,7; контраст текста к фону ≥ 4,5; стиль активной вкладки отличается от неактивной (фон, рамка или вес шрифта); `font-family` вкладок = `font-family` `body`. axe с правилом `color-contrast`, ограниченный контейнерами вкладок и редактора → нет нарушений | e2e-qa | e2e |
| AC-14 | Ввод в редактор во вкладках `sr` и `en` в тёмной теме, жирный (Ctrl+B), сохранение → `body_sr` содержит `<strong>`, `body_en` — свой текст (как AC-41 этапа 3) | e2e-qa | e2e |
| AC-15 | 360×740, страницы 6.2 × светлая/тёмная → `document.documentElement.scrollWidth ≤ 360`; в том числе форма `Person` (добавление и изменение с фото) | e2e-qa | e2e |
| AC-16 | Создание события на 360×740 в тёмной теме → событие сохранено, видно на `/sr/dogadjaji/` | e2e-qa | e2e |
| AC-17 | `User`: добавление пользователя (имя, пароль дважды) и смена пароля через форму админки → пользователь создан, новый пароль работает при входе | e2e-qa | e2e |
| AC-18 | `mypy .` зелёный; в `pyproject.toml` `unfold.*` добавлен в существующий список overrides; глобального `ignore_missing_imports` нет; новых `# type: ignore` без кода ошибки нет | reviewer (просмотр диффа) | — |
| AC-19 | Депрекации не заглушены глобально: в `pyproject.toml`, `config/settings/*`, `conftest.py` нет фильтров `ignore::DeprecationWarning` / `RemovedInDjango…` без модуля; если фильтр нужен — только с модулем `unfold` | reviewer (просмотр диффа) | — |
| AC-20 | `/check` → ruff, `ruff format --check`, mypy, `makemigrations --check` (новых миграций нет), `compilemessages`, pytest всех слоёв, e2e — зелёные; `/translations` → в `locale/sr` нет пустых `msgstr` и `fuzzy` | тимлид | все |
| AC-21 | Скриншоты 8.1 (опциональный e2e-тест 6.4) → вкладки и редактор не «чужие» в обеих темах, нет английских строк на `sr`, нет переполнения на 360 px | тимлид, владелец (ручная: глазами) | — |
| AC-22 | Инвентарь CSP админки (отчёт шага 0, п. 11) → записан в `ARCHITECTURE.md` §9 как вход этапа 7; пункт этапа 7 в `PLAN.md` ссылается на него | architect, тимлид (ручная) | — |

## 3. Решения
| # | Вопрос | Варианты | Рекомендация | Почему |
|---|---|---|---|---|
| 1 | Где сочетать Unfold и вкладки | а) общий класс `apps.core.admin_base.TranslatedModelAdmin(TabbedTranslationAdmin, unfold.admin.ModelAdmin)`, все 10 классов наследуют его; б) как в спайке — двойное наследование в каждом классе в каждом | **а** | Одно место для порядка базовых классов (CSS — через `UNFOLD["STYLES"]`, решение 6) и отката (ADR 0008: откат — обратные правки; с **а** — правка одного файла и `INSTALLED_APPS`). Тест AC-1 проверяет обе базы у каждого класса. |
| 2 | Порядок базовых классов | а) как в спайке: `TabbedTranslationAdmin` первым; б) как в документации Unfold (F13): `ModelAdmin` первым | **а**, если шаг 0 не найдёт дефекта | **а** доказан спайком: вкладки, обязательность `_sr`, редактор, 8 из 8 e2e. Шаг 0 сравнивает `media` и виджеты для обоих порядков; меняем только при найденном дефекте и сообщаем тимлиду. |
| 3 | Версия | а) `uv.lock` спайка — 0.110.1, `uv sync --locked`; б) `uv add django-unfold` (последняя на момент установки) | **а** | Проверена спайком; новая версия — непроверенная (ADR 0008: обновление — вместе с Django, с прогоном тестов админки). |
| 4 | Настройка `UNFOLD` | а) только `SITE_TITLE` и `SITE_HEADER` = `_("ADRB administration")` (`gettext_lazy`), остальное по умолчанию; б) + `COLORS` под `--accent` сайта и `SITE_SYMBOL`; в) ничего | **а** | Заголовок «Django administration» — первое, что видит правление на демо. Фирменные цвета требуют шкалы из 11 оттенков (формат — не проверено) и согласования с `designer` — вопрос 2. Логотипа нет. Дашборд, боковая навигация, `ENVIRONMENT` — не нужны: автоматический список приложений достаточен. |
| 5 | Тёмная тема | а) по системе + переключатель Unfold (по умолчанию, F13); б) всегда светлая; в) всегда тёмная | **а** | Как сайт (системная тема + выбор). Тесты включают тему через `prefers-color-scheme` в чистом контексте (6.4); если шаг 0 покажет, что Unfold по умолчанию не следует системе, — `e2e-qa` задаёт выбор через ключ `localStorage` из отчёта шага 0. |
| 6 | Как подключить CSS админки без своих шаблонов | а) `Media.css` общего класса (решение 1) → файл `static/css/admin.css`; б) `UNFOLD["STYLES"]` (F13, не проверено) — на всех страницах админки; в) свои шаблоны — запрещено ADR 0008 | **б** (уточнено тимлидом по шагу 0: стили нужны на всех страницах — мост CSS-переменных для вкладок и редактора, страница входа, `User`; `STYLES` выводит значение как `href` как есть → элемент — вызываемый объект `lambda request: static("css/admin.css")`; `Media` общего класса — без CSS) | Вкладки и редактор есть только на формах проекта; `Media` — штатный механизм Django, работает в Unfold (вкладки modeltranslation подключаются так же — спайк). Не класть в `static/admin/` (F12). |
| 7 | Как оформить вкладки и редактор | а) CSS поверх классов jQuery UI/modeltranslation (`ui-tabs`, `ui-tabs-nav`, `ui-tabs-tab`, `ui-tabs-active`, `ui-tabs-panel`, `mt`) и редактора (переменные F14 в области тёмной темы Unfold); цвета — из CSS-переменных Unfold, если шаг 0 их найдёт, иначе фиксированная палитра по скриншотам Unfold; б) заменить вкладки на вкладки Unfold — нужен свой шаблон | **а** | Без шаблонов и без JS. Селектор тёмной темы — механизм Unfold из шага 0 (по памяти — `html.dark`), не `prefers-color-scheme`: переключатель Unfold работает поверх системы. `!important` — только где его ставит сам Unfold или modeltranslation (`frontend-dev` пишет в отчёте, где и почему). |
| 8 | Перевод строк Unfold | а) `locale/` проекта + модуль-маркер `apps/core/admin_strings.py` (`UNFOLD_STRINGS = (gettext_noop("Choose file to upload"), gettext_noop("Date"), gettext_noop("Time"), …)`) — `makemessages` видит msgid и не делает их устаревшими; б) только записи в `.po` — пропадут при `/translations` (F9); в) отдельная папка `LOCALE_PATHS` для чужих строк — второй каталог вне `/translations`; г) настройка Unfold — такой нет (по памяти) | **а** | Приоритет `LOCALE_PATHS` (F11) переопределяет и строки пакета; маркер держит их в обычном цикле `/translations`, «Time» перестаёт зависеть от колонки `OpeningHoursAdmin` (F10). Если шаг 0 покажет msgid с контекстом (`pgettext`) — маркер через `pgettext_lazy` (не вычисляется). Модуль ничего не делает в рантайме; docstring объясняет зачем. |
| 9 | `next` на `/admin/login/` | а) починить: `LOGIN_REDIRECT_URL = "admin:index"`; б) принять ограничение (вход через `/admin/`); в) свой `AdminSite.login` | **а** | Одна строка, без шаблонов; волонтёры сохраняют в закладки именно страницу входа — 404 после входа выглядит как поломка. Других входов на сайте нет, глобальная настройка ничего не задевает. `next` из GET Unfold передаёт (спайк: вход через `/admin/` работает); чужой `next` отсекает Django (AC-8). Если шаг 0 покажет, что вход Unfold идёт не через `LoginView`, — стоп и отчёт. |
| 10 | `User` и `Group` | а) перерегистрировать на `unfold.admin.ModelAdmin` + штатные `UserAdmin`/`GroupAdmin` и формы `unfold.forms` (F13) в `apps/core/admin.py`; б) оставить штатными | **а** | Владелец заводит учётные записи волонтёров именно там; штатные виджеты в теме Unfold — по памяти, без стилей (шаг 0 подтверждает). Если шаг 0 покажет, что штатные формы выглядят нормально, — **б** с пометкой в отчёте. |
| 11 | Признак успешного сохранения в e2e | а) URL списка + текст сообщения Django из каталога (`gettext` в процессе теста под языком админки теста, 6.3); роль `status`/`alert`, если Unfold её ставит; б) классы Tailwind; в) только URL и БД | **а** | **б** запрещено ADR 0008. Текст сообщения — из переводов Django, а не из темы; язык админки в e2e задаётся явно (F6). БД проверяют сами сценарии. |
| 12 | Значки «да/нет» в integration | а) значение через `lookup_field` по `cl.result_list` + ячейка `field-<колонка>` + разметка «да» ≠ «нет»; б) имена значков Material Symbols; в) штатный `_boolean_icon` | **а** | Проверяет смысл и что колонка показана, не зависит от темы (F4). |
| 13 | Тема в e2e | а) `page.emulate_media(color_scheme=…)` в новом контексте (по умолчанию — по системе); б) клик по переключателю Unfold; в) ключ `localStorage` | **а**, запасной **в** | Не зависит от разметки переключателя. |
| 14 | Как проверить «редактор и вкладки не светлые в тёмной теме» | а) вычисленные стили (яркость, контраст, 6.6) + axe `color-contrast` на контейнерах; б) сравнение скриншотов попиксельно; в) только глазами | **а** + скриншоты глазами (AC-21) | Проверяемо и устойчиво к мелким правкам темы; «в стиле Unfold» целиком автоматически не проверить — это AC-21. |
| 15 | axe на формах админки | а) блокирующий полный axe на формах; б) только `color-contrast` на своих элементах (AC-13) + разовый полный прогон с отчётом без блокировки | **б** | Разметку Unfold без своих шаблонов не исправить — блокирующий axe держал бы задачу заложником пакета. Найденное — в отчёт `e2e-qa` и в доступность этапа 7. |
| 16 | Объём проверки 360 px | а) только `Person` (ADR); б) формы всех 10 моделей + `User` + списки `Person`, `PriceItem`, `Event` + вход и `/admin/` (6.2) | **б** | Недорого (параметризация), а переполнение `Person` найдено случайно; волонтёры работают с телефона. |
| 17 | Депрекация `unfold/admin.py:217` | а) не фильтровать (видна в сводке pytest как напоминание) + тест AC-9; б) точечный `ignore` для модуля `unfold` | **а** | Тесты не превращают предупреждения в ошибки (F7) — фильтр не нужен; AC-9 ловит депрекации в нашем коде. |
| 18 | `security-reviewer` | а) да, короткий проход; б) нет | **а** | Меняются вход (`LOGIN_REDIRECT_URL`, `next`), сторонние JS/CSS в админке, будущая CSP; админка опубликуется на демо (этап 7). Фокус: открытый редирект, внешние запросы, полнота инвентаря CSP, лицензия. |
| 19 | CSP | а) сейчас — только инвентарь (шаг 0) → `ARCHITECTURE.md` §9; политика — этап 7; б) политика сейчас | **а** | ADR 0008, условие 8; CSP этапа 7 охватывает весь сайт и Caddy. |
| 20 | Скриншоты админки | а) e2e-тест, выключенный по умолчанию, пишет PNG по `E2E_SCREENSHOTS_DIR` (6.4); б) владелец снимает сам | **а** | На этапе 3 админку не снимали (вход — только владелец); тест входит своим ORM-пользователем на тестовой БД. Нужен и для `tech-writer`/правления. |

## 4. Изменения контрактов
Нет. Mars API не затрагивается.

## 5. ADR
Новый ADR не нужен: всё — в рамках ADR 0008. После слияния `architect`: ADR 0008 — строка «Введено: <дата>, коммит», отметка выполненных условий 1–7; `ARCHITECTURE.md` §2 (строка «Админка» — без «вводится отдельной задачей»), §3 (`apps/core/admin_base.py`, `apps/core/admin_strings.py`, `static/css/admin.css`), §9 — подраздел «CSP админки — вход этапа 7» (инвентарь шага 0, AC-22).

Задача тимлида после слияния: `CLAUDE.md` «Стек» — «Django admin + тема Unfold»; `PLAN.md` — отметка пункта этапа 3, журнал, ссылка этапа 7 на инвентарь CSP.

## 6. Модель данных и поток

### 6.1 Модели и миграции
Моделей и миграций нет (`makemigrations --check` чисто). Новые модули и настройки — точки стыка:
- `apps/core/admin_base.py`: `TranslatedModelAdmin(TabbedTranslationAdmin, unfold.admin.ModelAdmin)` (порядок спайка — шаг 0 разницы не нашёл), без `Media.css`; 10 классов F3 наследуют его.
- `apps/core/admin.py`: `User`, `Group` — `admin.site.unregister` + регистрация `UserAdmin(django.contrib.auth.admin.UserAdmin, unfold.admin.ModelAdmin)` с `form`/`add_form`/`change_password_form` из `unfold.forms` и `GroupAdmin(… , unfold.admin.ModelAdmin)` (решение 10; имена форм — по отчёту шага 0).
- `apps/core/admin_strings.py`: `UNFOLD_STRINGS: tuple[str, ...]` — msgid таблицы 6.5.
- `config/settings/base.py`: `"unfold"` между `"modeltranslation"` и `"django.contrib.admin"`; `LOGIN_REDIRECT_URL = "admin:index"`; `UNFOLD = {"SITE_TITLE": _("ADRB administration"), "SITE_HEADER": _("ADRB administration"), "STYLES": [lambda request: static("css/admin.css")]}` (`gettext_lazy` — принимается, шаг 0; `SITE_TITLE` обязателен: без него `<title>` входа — «Пријава | None»; `THEME` не задаётся — по системе с переключателем).
- `UserAdmin`: `form = unfold.forms.UserChangeForm`, `add_form = unfold.forms.UserCreationForm`, `change_password_form = unfold.forms.AdminPasswordChangeForm` (шаг 0, п. 7: штатные формы без стилей).
- `pyproject.toml`: зависимость как в патче; `"unfold.*"` — в список overrides mypy.

### 6.2 Страницы для 360 px (AC-15)
`/admin/login/`, `/admin/`; формы добавления: `HistorySection`, `Person`, `Telescope`, `PriceItem`, `OpeningHours`, `Meeting`, `Event`, `Post`, `Tag`, `User`; изменение: `SiteSettings` (pk=1), `Person` с фото; списки: `Person`, `PriceItem`, `Event` (по 2 строки). URL — `reverse("admin:<app>_<model>_add" | "_change" | "_changelist")`. × светлая, тёмная.

### 6.3 Селекторы e2e (без своих шаблонов)
`data-testid` в разметку Unfold добавить нельзя — свои шаблоны запрещены. Разрешено:
| Что | Селектор | Откуда |
|---|---|---|
| поля | `#id_<поле>`, `#id_<поле>_0/_1` | Django |
| кнопка входа | `form#login-form [type=submit]` (это `<button>`; скрытого `next` нет — `action` = полный путь с `?next=`) | Django `LoginView`, шаблон Unfold |
| сохранить | `[name='_save']` без тега (`<button form="<model>_form">` вне `<form>`); в списке с `list_editable` — `[name='_save'][form='changelist-form']` | шаг 0 |
| сообщение об успехе | URL списка + `li` с текстом из каталога Django под языком теста (`gettext("The {name} “{obj}” was added successfully.")` / `…changed successfully.`; на `sr` кавычки и порядок — по каталогу; внутри `<a>` на объект — сравнивать `inner_text`). Роли `status`/`alert` у Unfold нет; ошибки формы — `p.errornote` | каталог Django, шаг 0 |
| вкладки | `a[href='#tab_id_<поле>_<язык>']`; активность — `aria-selected="true"` на **`li[role=tab]`** (не на `a`); панель — `div[role=tabpanel]` | modeltranslation, jQuery UI 1.13 |
| редактор | поле — `.prose-editor .ProseMirror[contenteditable='true']` у предка `textarea#id_…`; панель — `.prose-editor .prose-menubar`, кнопки `.prose-menubar__button` | django-prose-editor |
| значки «да/нет» (только integration) | `td.field-<колонка>` (сохраняются); `title` не использовать — он переводится (6.5) | шаг 0 |
| select2 | `span.select2`, `input.select2-search__field`, `role="option"` | select2 Django |

Классы библиотек (`ui-tabs*`, `mt*`, `select2*`) — допустимы; утилитарные классы Tailwind (`bg-*`, `text-*`, `flex`, …) — нет.

### 6.4 Помощники e2e (общие имена)
В `e2e/pages/admin_pages.py`: `use_admin_theme(page, theme: Literal["light", "dark"])`; `AdminLoginPage.log_in` (вход через `/admin/login/`, ожидание `/admin/$`); `AdminChangeForm.save()` (по 6.3); `admin_success_text(model, obj, *, added: bool) -> str`; `AdminChangeForm.tab(field, language)` → локатор вкладки. Язык админки в e2e — явно: cookie `django_language` (`sr` или `en`) через `context.add_cookies` до входа (шаг 0: без неё админка в e2e на `sr`, F6 не подтвердился; cookie — чтобы не зависеть от среды). Тема (шаг 0, `unfold/static/unfold/js/app.js`): по умолчанию по системе; признак тёмной — класс `dark` на `<html>` (явная светлая — `html.light` или без класса); `use_admin_theme` — `page.emulate_media(color_scheme=…)` до открытия страницы; запасной путь — `localStorage.setItem("adminTheme", '"dark"')` (значение — JSON-строка `"auto"|"light"|"dark"`) и перезагрузка. Скриншоты (AC-21): `e2e/test_admin_screens.py`, пропуск без `E2E_SCREENSHOTS_DIR`; страницы: вход, `/admin/`, список и форма `Event`, форма `Post`, форма `Person` × светлая/тёмная × 360/1280, язык `sr`.

### 6.5 Строки Unfold на `sr` (AC-5, AC-6)
| msgid | `sr` | где |
|---|---|---|
| `Choose file to upload` | Изаберите датотеку за отпремање | поле фото/обложки |
| `Date` | Датум | плейсхолдер даты |
| `Time` | Време | плейсхолдер времени (уже есть, F10) |
| `ADRB administration` | Администрација АДРБ | `SITE_TITLE`/`SITE_HEADER` |
| `Image preview` | перевод — `content-editor` | `alt` превью фото |
| `Click to download` | — | ссылка у только читаемого файла |
| `Welcome back to` | — | заголовок входа |
| `Return to site` | — | вход |
| `Light`, `Dark`, `System` | — | переключатель темы |
| `Type to search` | — | поиск в списке и командной панели |
| `Filters` | — | кнопка списка |
| `Select action to run`, `Select action`, `Run the selected action`, `Select record` | — | действия списка |
| `True`, `False` | Да, Не | `title` значков «да/нет» |
| `No results found`, `This page yielded into no results.`, `Reset filters` | — | пустой список |
| `Models in the %(name)s application` | — | `title` ссылок приложений |
| `Are you sure you want to delete the %(object_name)s "%(escaped_object)s"? All of the following related items will be deleted:` | — | подтверждение удаления (прямые кавычки — свой msgid Unfold) |
| `Deleting the %(object_name)s '%(escaped_object)s' would require deleting the following protected related objects:` и вариант «…but your account doesn't have permission…» (точный msgid — `delete_confirmation.html:16`) | — | удаление защищённых |
| `After you've created a user, you’ll be able to edit more user options.` | — | добавление `User` |
| `Toggle password visibility` | — | пароль в формах `unfold.forms` |
| `You have been successfully logged out from the administration` | — | после выхода |
| `Available shortcuts`, `Global shortcuts`, `Open command tool`, `Open shortcuts list`, `Toggle sidebar`, `Toggle dark/light mode`, `Changelist shortcuts`, `Toggle filter`, `Create new record`, `Command tool shortcuts`, `Navigate`, `Select`, `Open selection`, `Open selection in new tab` | — | окно горячих клавиш (в DOM, скрыто) |
| `Nothing matched your search`, `Recent searches` | — | командная панель |

Источник строк — отчёт шага 0 (файлы и строки в `unfold/templates/…`, `unfold/widgets.py:593–639`, `unfold/admin.py:46,222`, `unfold/forms.py:74`); контекстов (`pgettext`) нет — маркер через `gettext_noop`, точный msgid (кавычки, точки, переносы) `backend-dev` копирует из пакета. Переводы, кроме заданных в таблице, — `content-editor` по смыслу, в стиле Django-каталога `sr`.

**Вне задачи (известно, не переводим):** строка командной панели с числом результатов (`Found … result in … seconds`, plural — видна только после поиска в командной панели); кнопки панели `django-prose-editor` (`Heading 2/3`, `bold`, … — английский зашит в его JS, так было и до Unfold); названия прав `Can add …` в формах `User`/`Group` (строки `auth_permission` в БД). Записать в `docs/PLAN.md` как известное.

### 6.5.1 CSS админки (`static/css/admin.css`, по шагу 0)
- Тёмная тема — только селектор `html.dark` (Unfold не использует `prefers-color-scheme`).
- Мост переменных: Unfold не задаёт ни одной переменной штатной админки (`--body-bg`, `--body-fg`, `--border-color`, `--primary`, `--darkened-bg`, `--hairline-color`, `--body-quiet-color`, `--selected-row`, `--link-fg`, `--error-fg`). Задать их (и `--prose-editor-background/-foreground/-border-color/-active-color/-disabled-color`) для светлой (`:root`) и тёмной (`html.dark`) темы из переменных Unfold `--color-base-*`, `--color-primary-*`, `--color-font-*` (формат `oklch`; тёмная: фон `--color-base-900`, поверхности `--color-base-800`, рамки `--color-base-700`, текст `--color-font-default-dark`; светлая: фон `--color-base-50`, текст `--color-base-600`, рамки `--color-base-200`).
- Вкладки (`ui-tabs*`, `mt`) и редактор (`.prose-editor`, `.prose-menubar*`, `.ProseMirror`, `.prose-editor-dialog`) — под стиль Unfold (шрифт Inter, скругления, рамки).
- 360 px: `fieldset.module { min-width: 0; }` — причина 472 px у формы изменения `Person` с фото (обе темы; `min-content` от `input[disabled]` с URL фото).

### 6.6 Правило «тёмный / светлый» (AC-13)
Цвет `rgb(a)` → относительная яркость WCAG 2.x: `c = v/255`, `c ≤ 0,04045 ? c/12,92 : ((c+0,055)/1,055)^2,4`, `L = 0,2126 R + 0,7152 G + 0,0722 B`. Эффективный фон — первый у элемента и его предков с альфой > 0 (иначе `html`). Тёмная тема: `L_фон ≤ 0,2`; светлая: `L_фон ≥ 0,7`. Контраст `(L1+0,05)/(L2+0,05)` текста к эффективному фону ≥ 4,5. Примеры: #1f2937 → 0,019 (тёмный); #ffffff → 1; #808080 → 0,216 (не тёмный).

### 6.6а Инвентарь CSP админки (шаг 0, вход для AC-22 и этапа 7)
- Внешних хостов нет: все `<script src>`/`<link href>`, шрифты Inter и Material Symbols (`woff2`) — с того же хоста (`/static/unfold/…`, `/static/admin/…`, `/static/django_prose_editor/…`, `/static/vendor/jquery-ui/…`, `/static/modeltranslation/…`).
- Исполняемый inline-скрипт один: `<script type="importmap">` редактора на формах `Event`/`Post` → nonce или хеш в `script-src`; при `ManifestStaticFilesStorage` пути в importmap содержат хеши файлов → хеш CSP меняется при каждой сборке (считать при сборке образа или nonce). `<script id="formClasses" type="application/json">` — данные, не исполняются.
- `unsafe-eval`: Alpine в Unfold — стандартная сборка (`new Function`, 54–70 атрибутов `x-*` на странице), htmx — `new Function`/`eval` (`allowEval: true` по умолчанию, в Unfold не настраивается) → для `/admin/` нужен `'unsafe-eval'` в `script-src`.
- Inline-стили: `<style id="unfold-theme-colors">` (`skeleton.html:65`) и `<style>` `.htmx-indicator`, который вставляет htmx (отключить или дать nonce без своего шаблона нельзя) → nonce/хеш или `style-src 'unsafe-inline'` для `/admin/`. Атрибуты `style=`, `on*=`, `javascript:` в серверном HTML — 0.
- Консоль: «Permissions policy violation: unload» от jQuery штатной админки — не Unfold.

Дополнения security-ревью (2026-11-21):
- Фреймы: Unfold ставит `@xframe_options_sameorigin` на `changelist_view`/`changeform_view` (`unfold/admin.py:106,119`) и открывает «добавить связанный объект» (`a.related-widget-wrapper-link`, `a.related-lookup`) в `<iframe class="related-modal-frame">` (`unfold/static/unfold/js/app.js:75-120`) → на списках и формах админки `X-Frame-Options: SAMEORIGIN` вместо `DENY` из `prod.py`. Для этапа 7: на `/admin/` — `frame-src 'self'`, `frame-ancestors 'self'`; на остальном сайте — `frame-ancestors 'none'`; Caddy не ставит `X-Frame-Options` поверх ответа Django на `/admin/*`.
- `<style id="unfold-theme-colors">` зависит только от `UNFOLD`/версии — хеш стабилен между сборками (в отличие от importmap).
- Гипотеза (не проверено браузером): `UNFOLD["SCRIPTS"]` с файлом `htmx.config.includeIndicatorStyles=false; htmx.config.allowEval=false;` убирает `<style>` и `eval` htmx без своих шаблонов (стили `.htmx-indicator` — в `admin.css`); `'unsafe-eval'` для Alpine остаётся.
- Прочие директивы `/admin/`: `connect-src 'self'`, `font-src 'self'`, `img-src 'self'`, `form-action 'self'`, `script-src 'self' 'unsafe-eval'` + хеш/nonce importmap; включать сначала Report-Only.
- Известное поведение пакета: `/admin/search/` с нечисловым или выходящим за границы `page` → 500 (`unfold/sites.py:291-292`, только для вошедших); поиск кэширует результаты 5 минут на пользователя. В обзор уязвимостей этапа 7 — htmx 2.0.4, Alpine 3.16.1, Chart.js 4.4.0 (вендорены в Unfold).

### 6.7 Поток
Волонтёр → `/admin/login/` (→ `/admin/` или `next`) → формы Unfold с вкладками modeltranslation (jQuery UI из `static/vendor/`) и редактором → сохранение как раньше (санитизация, фото). Статика Unfold — из пакета через `collectstatic`/WhiteNoise. Внешних запросов нет.

## 7. Задания ролям и общие имена
Порядок: «ок» владельца на спецификацию и раздел 9 → `backend-dev` шаг 0 (≤ 0,5 дня, отчёт тимлиду) → тимлид дописывает 6.3–6.5 по отчёту → параллельно `backend-dev` + `qa-engineer`, `frontend-dev` + `e2e-qa`, `content-editor` (после модуля-маркера) → `/translations` → `/check` → `reviewer` + `security-reviewer` → скриншоты (AC-21) → `architect` (раздел 5) → коммит.

Параллельные прогоны pytest — `TEST_DB_NAME`: `test_adrb_backend`, `test_adrb_qa`, `test_adrb_e2e`.

**Шаг 0 `backend-dev`** — применить патч спайка (`git apply`), `uv sync --locked`, пересобрать образ, `manage.py check`; проверить и сообщить всё, что помечено «не проверено»:
1. порядок базовых классов (решение 2): `media` форм при обоих порядках, виджеты дат и файлов, вкладки, редактор;
2. разметка: кнопка входа и скрытое `next`; кнопки сохранения (`name`); сообщения (роль, атрибуты); ячейки boolean; `td.field-*`;
3. механизм темы: по умолчанию по системе или нет; где ставится признак тёмной темы (`html.dark`?); ключ `localStorage`;
4. ключи `UNFOLD` в 0.110.1: `SITE_TITLE`, `SITE_HEADER` (принимают ли ленивые строки), `STYLES`, `THEME`, `COLORS`;
5. msgid и контекст «Choose file to upload», «Date», «Time» (файл:строка в пакете; сервер или JS); список всех английских строк на `sr` на страницах: вход, `/admin/`, список с фильтрами, поиском, пагинацией и действиями, форма, история, подтверждение удаления, смена пароля, переключатель темы;
6. вход: через `LoginView` ли; класс `admin.site`; работает ли `LOGIN_REDIRECT_URL`;
7. `User`/`Group`: как выглядят штатные формы; имена форм `unfold.forms`; смена пароля;
8. CSS-переменные, которые читает `django-prose-editor`; CSS-переменные цветов Unfold (светлая/тёмная); селектор панели кнопок редактора;
9. роли jQuery UI на вкладках (`role="tab"`, `aria-selected`);
10. первичная причина 472 px у `Person` (диагноз и исправление — `frontend-dev`; если причина в Python — атрибуты виджета — исправляет `backend-dev`);
11. инвентарь CSP: число и назначение inline `<script>` на входе, `/admin/`, списке, форме; сборка Alpine (`eval`/`new Function`?); inline `style`; `<script type="importmap">` редактора; внешних нет;
12. предупреждения при рендеринге (модуль:строка); лицензия и зависимости по метаданным; работают ли `collapse` у `Event`, `list_editable`, `date_hierarchy`, `autocomplete_fields`.
Стоп-критерии (стоп и отчёт): `check` с ошибками; ломаются вкладки или редактор; внешние запросы; вход Unfold не через `LoginView`.

| Роль | Задача | Файлы |
|---|---|---|
| backend-dev | Шаг 0; общий класс, 10 классов на нём, `User`/`Group`; настройки 6.1; модуль-маркер 6.5; mypy override; при причине 472 px в Python — атрибуты виджета. Самопроверка: ruff, mypy, `check`, свои прогоны `TEST_DB_NAME=test_adrb_backend` | `apps/core/admin_base.py`, `apps/core/admin_strings.py`, `apps/core/admin.py`, `apps/society/admin.py`, `apps/events/admin.py`, `apps/blog/admin.py`, `config/settings/base.py`, `pyproject.toml`, `uv.lock` |
| frontend-dev | `static/css/admin.css` (решение 7): вкладки и редактор в светлой и тёмной теме, переполнение 360 px (6.2). Без JS, без своих шаблонов; цвета — по отчёту шага 0. Самопроверка — в браузере, обе темы, 360/1280 | `static/css/admin.css` |
| qa-engineer | AC-1…AC-9: переписать 3 теста значков (AC-3), новые тесты темы, вкладок, переводов, входа, депрекаций | `tests/integration/test_admin_theme.py` (новый: AC-1, AC-2, AC-7, AC-8, AC-9), `tests/integration/test_events_blog_admin.py`, `tests/integration/test_society_admin.py`, `tests/integration/test_admin_translations.py` (новый: AC-5), `tests/unit/test_admin_strings.py` (новый: AC-6) |
| e2e-qa | AC-10…AC-17, AC-21: селекторы 6.3, помощники 6.4, тема и язык явно; расширить `test_admin_offline.py`; новые тесты стилей вкладок/редактора, 360 px, входа, `User`, скриншоты; разовый полный axe форм `Event`, `Person` (обе темы) — список нарушений в отчёт, не в тест; `e2e/README.md` | `e2e/pages/admin_pages.py`, `e2e/conftest.py`, `e2e/test_admin_offline.py`, `e2e/test_events_blog_admin_to_site.py`, `e2e/test_society_admin_to_site.py`, `e2e/test_admin_theme.py` (новый: AC-13, AC-14), `e2e/test_admin_mobile.py` (новый: AC-15, AC-16), `e2e/test_admin_login.py` (новый: AC-10, AC-17), `e2e/test_admin_screens.py` (новый), `e2e/README.md` |
| content-editor | Переводы 6.5 и строк из шага 0 в `sr` (`en` — msgid); `/translations`; убедиться, что после `makemessages` записи активны (AC-6) | `locale/sr/LC_MESSAGES/django.po`/`.mo`, `locale/en/LC_MESSAGES/django.po`/`.mo` |
| tech-writer | README: одна строка в возможностях — админка в теме Unfold (светлая/тёмная, телефон), зависимость в списке; `docs/guide/` пока нет (этап 8) — не трогать | `README.md` |
| reviewer | Код и тесты; AC-11 (селекторы), AC-18, AC-19 | — |
| security-reviewer | Короткий проход (решение 18): `next` и `LOGIN_REDIRECT_URL`, внешние запросы, сторонний JS Unfold, полнота инвентаря CSP, лицензия | — |
| architect | После слияния — раздел 5 (ADR 0008, `ARCHITECTURE.md` §2, §3, §9) | `docs/adr/0008-admin-theme-unfold.md`, `docs/ARCHITECTURE.md` |
| тимлид | Issue; дописать 6.3–6.5 по шагу 0; `/translations`, `/check`, AC-20…AC-22; `CLAUDE.md` «Стек», `PLAN.md` | `CLAUDE.md`, `docs/PLAN.md` |
| designer, data-engineer, devops | не участвуют (макеты не нужны — образец стиля сам Unfold; источников нет; `Dockerfile` не меняется: `uv sync` и `collectstatic` уже есть) | — |

**Общие имена на стыке:** `apps.core.admin_base.TranslatedModelAdmin`; `apps.core.admin_strings.UNFOLD_STRINGS`; файл `static/css/admin.css` (подключается `UNFOLD["STYLES"]` как `static("css/admin.css")`); настройки `UNFOLD["SITE_TITLE"]`, `UNFOLD["SITE_HEADER"]`, `LOGIN_REDIRECT_URL = "admin:index"`; строки 6.5; URL-имена `admin:login`, `admin:index`, `admin:<app>_<model>_add|change|changelist`, `admin:auth_user_add`, `admin:auth_user_password_change`; маркер редактора `data-django-prose-editor-configurable`; селекторы 6.3; помощники 6.4; правило 6.6.

## 8. Проверка и бюджет
### 8.1 Сборка и глазами
`/check` полностью; `/translations`. Скриншоты — `E2E_SCREENSHOTS_DIR=… python -m pytest e2e/test_admin_screens.py` (24 PNG: 6 страниц × 2 темы × 2 ширины), просматривает тимлид, при сомнении — владелец: вкладки и редактор в стиле темы, нет светлых пятен в тёмной теме, нет английского на `sr`, нет переполнения. Владелец, по желанию, — вход на dev со своего телефона.

### 8.2 Откат
Обратные правки: `admin_base.py` (базы), `apps/core/admin.py` (`User`/`Group`), `INSTALLED_APPS`, `UNFOLD`, зависимость; `LOGIN_REDIRECT_URL`, CSS и переводы можно оставить. Миграций и шаблонов нет.

### 8.3 Бюджет
`architect` — этот запуск (~100k токенов, ≤ 1% недельного лимита) и правки после слияния (~30k). `data-engineer` не нужен. Основной расход — `backend-dev` (шаг 0), `e2e-qa` (новые тесты стилей и 360 px), `frontend-dev`. Оценки — не измерения; учёт — `/budget`.

## 9. Внешние запросы
Одно «ок» на весь список. Все — только чтение.
| # | Хост | Сколько | Кто, зачем |
|---|---|---|---|
| 1 | `pypi.org/simple/django-unfold/`, `files.pythonhosted.org` (wheel 0.110.1 по хешу `uv.lock`) | 2–4 | `backend-dev`, `uv sync --locked` в контейнере `web` |
| 2 | то же при пересборке образа `docker compose -f docker-compose.dev.yml up -d --build` | 1–2 (+0, если колесо в кэше uv) | `backend-dev`, шаг 0 |
| 3 | `unfoldadmin.com/docs` — только если исходников пакета в контейнере (`.venv/lib/python3.13/site-packages/unfold/`) не хватит: настройки `UNFOLD`, тёмная тема, modeltranslation, `User`/`Group` | 0–4 страницы | `backend-dev`, с отчётом, какие открыты |

**Не нужны:** CDN (jQuery UI уже в `static/vendor/`, шрифты Unfold — в пакете), Google Fonts, adrb.org, Mars API, GitHub (кроме issue тимлида и пуша по отдельному «ок»).

## 10. Вопросы владельцу
1. **Название админки** «Администрација АДРБ» / «ADRB administration» вместо «Django administration». — Рекомендую да. Иначе — другое название (одна строка перевода).
2. **Цвета:** палитра Unfold по умолчанию сейчас; фирменный синий сайта — позже отдельной мелкой задачей с `designer` (шкала из 11 оттенков). — Рекомендую так. Если нужен фирменный цвет сейчас — +`COLORS` в настройке и +работа `designer`, формат не проверен.
3. **Тема:** по системе с переключателем Unfold. — Рекомендую да. Если всегда светлая — проще CSS, но волонтёр с тёмной системой получит светлую админку.
4. **Вход:** чинить `next` (`LOGIN_REDIRECT_URL = "admin:index"`), а не принимать ограничение. — Рекомендую чинить. Если принять — в инструкцию волонтёров (этап 8): «входить через `/admin/`», AC-8 и AC-10 сокращаются.
5. **`User`/`Group` в стиле Unfold** (заведение волонтёров). — Рекомендую да, если шаг 0 покажет, что штатные формы без стилей. Если нет — экраны пользователей останутся в штатной вёрстке внутри темы.
6. **Доступность админки:** блокирующая проверка — только контраст вкладок и редактора; полный axe — разовый отчёт, исправления в теме — не в этой задаче. — Рекомендую так. Если нужен блокирующий полный axe — возможны нарушения в разметке Unfold, которые без своих шаблонов (нового ADR) не исправить.
7. **Скриншоты админки** — опциональный e2e-тест с тестовым пользователем на тестовой БД (вход в dev-админку остаётся только у вас). — Рекомендую да. Если нет — смотрите сами по списку 8.1.
8. **Внешние запросы раздела 9** (PyPI 3–6, документация Unfold до 4 страниц при необходимости) — одним «ок».
