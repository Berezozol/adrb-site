# Доработка главной по критике 2026-12-14 (F1–F21) — спецификация

Статус: **одобрено владельцем 2026-12-14**. Ответы на вопросы §10 — все по рекомендации: 1 — да (Р-1, Б); 2 — **В** (зелёный «дом» в обеих темах, описание силуэта убрать из `DESIGN.md` и `design/README.md`); 3 — снять с публикации, не удалять; 4 — фото нет: рамку и подпись убрать, иллюстрацию оставить; 5 — шкала Р-8; 6 — тимлид правит `PRODUCT.md`; 7 — да; 8 — да; 9 — да. По макету (2026-12-14): шкала Р-8 на en выталкивала «Call us» из 360×800 на 20 px → владелец выбрал скрыть `visit-fact-place` планетария на ширине < 720 px (адрес остаётся в «Први пут»); подвал и полоса членства в тёмной теме остаются сливовыми; класс `.first-visit-art`; текст `forecast-session` — «Опсерваторија је отворена за јавност» без «вечерас». В пометке «устарело» — имена источников как в коде (`SourceFreshness.name`: «7Timer», «Open-Meteo»), как в соседних строках свежести; AC-29 исправлен (владелец, 2026-12-15). Первый экран 360×800 (владелец, 2026-12-15, по ревью): в нём обязательны `visit-fact-place` обсерватории и `visit-call` (AC-27, AC-39); строка «Најближе» и «Како доћи» уходят на один скролл ниже — прежний критерий «вся карточка-ответ в первом экране» заменён.
Автор: architect. База: `4994b58` + неотслеживаемые `design/redesign-2026-12/*`, `design/skyline-kalemegdan-*.png`. Issue: нет (доработка вне этапа; создать — тимлиду, если нужно).
Источник находок: `.impeccable/critique/2026-12-14T20-52-23Z__templates-home-html.md` (29/40, 21 находка). Объём — все 21 (владелец: «давай всё по замечаниям»).

## 0. Цель и границы
- **Цель:** главная ведёт посетителя по его пути — «когда и где» → «первый раз» → «смотрим ли в вечер посещения» → афиша → небо и Марс → общество → приглашение; движение можно остановить; ничего не выдумано.
- **Входит:** F1–F21 по таблице §1.1: шаблоны и стили главной, шапка (меню — на всех страницах), сервисы главной (прогноз на главной, кадры Марса, место планетария, `.ics` ближайшего вечера), одно новое поле `SiteSettings`, переводы, документы дизайна.
- **Не входит:** страница `/prognoza/` (кроме текста пометки «устарело», F15, — он общий), страницы `/mars/`, `/nebo/` (кроме меню), анализ яркости кадров Марса (вариант Б в Р-6), блок «Пре доласка» (F19 — только вопросы обществу), смена тона героя и силуэт (F8 — по ответу владельца), удаление данных (F4 — по ответу владельца), админка.
- **Готово, когда:** все `AC` §2 зелёные; `/check` зелёный; интерфейс глазами (§8); повторный `/impeccable critique` главной — нет P1, оценка ≥ 33/40, эвристика 8 ≥ 3.

## 1. Факты
1. Главная собирается тегами: `first_visit_block`, `forecast_block`, `upcoming_events_block`, `membership_block`, `sky_block`, `mars_block`, `latest_posts_block`, `home_telescopes_block` (`templates/home.html`). Вью `apps/core/views.py::home` контекста не даёт.
2. Блок прогноза на главной и `/prognoza/` — одна функция `forecast_overview` (`apps/sky/services.py:527`): три ночи подряд (`_nights_for`, `NIGHTS_SHOWN = 3`), вечера обсерватории — `_days_for` (`DAYS_SHOWN = 2`, пт/сб с окном). Это **решение владельца 2026-12-07 «все 3 ночи»: страница и блок на главной** (`docs/PLAN.md:113`). F1 его меняет для главной — вопрос 1 §10.
3. Карточка-ответ: `apps/core/visit.py::build_visit_answer` (ближайшее открытие из `OpeningHours`, вердикт его вечера, факты `visit_facts`, ближайшее событие). Ближайшее событие — `Event`, у него есть `location` (пусто → адрес общества: `apps/events/calendar.py::event_location`).
4. Адреса: обсерватория — `SiteSettings.address` (переводимое). **У планетария адреса в данных нет** (ни поля, ни строки `OpeningHours`). В `content/events.json` (pk 1, текст курса 2025 г. со старого сайта): «у Планетаријуму (Булевар војводе Бојовића 5, Доњи град Београдске тврђаве)», en «Bulevar vojvode Bojovića 5, Lower Town of the Belgrade Fortress»; `location` событий — «Београдски планетаријум, Калемегдан (Доњи град)». Актуальность адреса в 2026 не подтверждена (на старом сайте фото `planetarijum-new*.jpg`) — вопрос 7 §10.
5. Часы планетария — сб с 19:00, заметка «Пројекција траје око сат времена.» (`content/schedule.json`). Других фактов о визите (длительность наблюдения, дети, оплата, облачность, ступени) в `content/` и `docs/CONTENT.md` нет.
6. «Тест Б» — событие `r3-test-b` в dev-БД, созданное на Р3 для проверки календарей вместе с `r3-test-a-mars` (28.03.2027) и `r3-test-c-otkazano` (отменено) (`docs/PLAN.md:111`). В `content/` их нет. Шаблоном это не чинится.
7. Фото обсерватории: разрешения общества нет (вопрос 4 / К4 `docs/CONTENT.md`). `figure.slot` — «единственная рамка-заглушка системы», оставлена по просьбе владельца (`design/README.md:366`, `:461`); вариант B (без рамки) ждёт владельца (`:422`).
8. Силуэт Калемегдана: владелец 2026-12-13 отклонил перерисовку («Больше похоже на Стамбул»), решение — «пока просто прямоугольник со звёздным небом»; силуэт удалён из кода (`docs/archive/PLAN-2026.md:154`; e2e `test_no_skyline_silhouette…`). При этом `DESIGN.md:174`, `:237` и `design/README.md:222–224`, `:447` всё ещё описывают `svg.skyline` — документы отстали от решения.
9. Шрифты: владелец 2026-12-13 выбрал Unbounded + Alegreya Sans (`docs/archive/PLAN-2026.md:151`); `DESIGN.md:214–215` и сайт согласны; `PRODUCT.md:56`, `:72`, `:97` всё ещё называют Source Serif 4 / Source Sans 3, а `PRODUCT.md:64` — «без звёздных фонов» (против принципа 3 того же файла).
10. Размеры заголовков: `main.css:36` body 1,15 rem (18,4 px); `:40` h1 `clamp(1.4rem,6vw,2.6rem)`; `:41` h2 `clamp(1.2rem,4.8vw,1.7rem)`, h3 1,05 rem (16,8 px); `:104` h1 героя `clamp(1.25rem,5.6vw,2.7rem)` (на 390 px — 21,8 px) против `DESIGN.md:218` `clamp(1.4rem,6.2vw,2.7rem)`; `:631`, `:645` h2 «Први пут» и прогноза — 1,75 rem.
11. Движение (ADR 0016): `static/js/sky.js` (`data-sky-state` running | paused | static | off), `static/js/models.js` (один цикл rAF, `mq` reduced-motion, `resets`), CSS-анимации `.iss`, марсохода в `static/css/home.css` (блок reduced-motion — `:110`). Тема хранится в `localStorage['adrb-theme']`, начальное значение ставит `static/js/theme-init.js` в `<head>`.
12. Мелкий текст: `.orbit text` 10,5 px (`home.css:45`), `.iss text` 9 px (`home.css:98`), подписи `.credit` — 0,85 rem (критика: 13,6 px).
13. Кадры Марса на главной: `select_display` → `select_home` (`apps/mars/selection.py`): свежайший кадр каждой группы камер, 2 на ровер, добор до 4. Анализа яркости нет по решению (`design/README.md:326`: тёмные кадры скрывает волонтёр флагом `is_hidden`). У `MarsPhoto` есть `camera_code`, `preview_width`, `preview_height`. Коды в фикстурах: `MCZ_*`, `MAST_*`, `FHAZ_*_B`, `NAV_*_B`, `RHAZ_*_B`, `SUPERCAM_RMI`, `CHEMCAM_RMI`, `SKYCAM`, `MARDI`.
14. Телескопы: `Telescope.is_public` («Used at public observations»): Цајс 110/2030 и ТАЛ 200 K — да, Отвеј 100/1600 — нет (`content/telescopes.json`). Тип ТАЛ 200 K под вопросом (вопрос 2 `docs/CONTENT.md`).
15. `.ics` есть только у событий (`events:event_ics`, `events:calendar`); у регулярного вечера из `OpeningHours` файла нет.
16. Меню — 11 пунктов, один `_nav_items.html` для `details.nav-mobile` и `nav.nav-desktop` (`tid` = `nav-mobile-` / `nav-`).
17. Цена членства в данных: имя «Годишња чланарина», единица «годишње» (`content/prices.json`); `load_content` грузит только в пустые таблицы — правка файла не меняет существующую БД.
18. Термины: тип события `observation` и бейдж записи блога — один msgid `"Observation"` («Посматрање»); вид разный: у события `.badge-kind`, у записи `.badge-observation` с `#i-moon` (`templates/events/_event_card.html:6`, `templates/blog/_post_card.html:4`).

### 1.1. Решение по каждой находке
| F | Решение | Кратко | AC |
|---|---|---|---|
| F1 | **Делаем после ответа владельца** (вопрос 1; рекомендация — да) | На главной — только вечера обсерватории (2 ближайших), закрытые ночи — одна строка-ссылка; `/prognoza/` без изменений | 1–5 |
| F2 | Делаем | Новый порядок, «Небо и Марс» в одной секции, телескопы → «Први пут», финал `next-visit` | 6–7 |
| F3 | Делаем | Новое поле `SiteSettings.planetarium_address`; место в фактах, у планетария и в «Најближе»; время в «Најближе» | 8–11 |
| F4 | **Вопрос владельцу** (вопрос 3; рекомендация — снять с публикации, не удалять) | Данные dev-БД, не код | 12 (ручн.) |
| F5 | Делаем | Шаги: проверить вечер → прийти → посмотреть в телескоп; планетарий — отдельной строкой вне шагов | 13 |
| F6 | **Делаем по ответу владельца** (вопрос 4; рекомендация — убрать рамку и подпись, оставить иллюстрацию) | Фото нет — рамки «фото» нет | 14 |
| F7 | Делаем | Кнопка «Заустави кретање» в герое, `localStorage['adrb-motion']`, reduced-motion сильнее | 15–20 |
| F8 | **Вопрос владельцу** (вопрос 2) | Тон тёмного героя и документы про силуэт | 21 (по ответу) |
| F9 | Делаем частично | Размеры подписей и меток — да; свежесть в `details` — нет: противоречит «источники и свежесть видны всегда» (`PRODUCT.md`, принцип 2) | 22 |
| F10 | Делаем | Пояснение сола на главной, «Потпуни мрак» вместо «Крај астрономског сумрака», телескопы с типом в шаге 3; камеры SHERLOC уходят с главной через F11 | 23 |
| F11 | Делаем (вариант А, Р-6) | Отбор по камере и размеру превью, без анализа яркости | 24–25 |
| F12 | Делаем | Один вид бейджа `badge-observation` и один термин | 26 |
| F13 | Делаем | Адрес обсерватории в карточке-ответе (через F3); лид на телефоне остаётся скрытым | 8, 27 |
| F14 | Делаем; имя цены — **после «ок»** на правку данных (вопрос 8) | «Најближе · дата, время» без двоеточий подряд; «Чланарина: 1400 дин. годишње» | 10, 28 |
| F15 | Делаем | Пометка называет устаревший источник; `verdict-stale` у карточек дней | 29–30 |
| F16 | Делаем | `.ics` ближайшего вечера обсерватории | 31–33 |
| F17 | Делаем | Три видимые группы без выпадающих меню и JS | 34–35 |
| F18 | Делаем | МКС летит в правой верхней трети героя, метка ≥ 12 px | 36 |
| F19 | **Не делаем без ответов общества** | Вопросы — в `docs/CONTENT.md` (тимлид), блока и модели нет | — |
| F20 | Делаем | Номер телефона в `main` — один раз | 37 |
| F21 | Делаем | Шкала с шагом ≥ 1,25 на 390 px, h3 не мельче текста; первый экран на 360×800 сохраняется | 38–39 |

## 2. Критерии приёмки
Время в views/unit — замороженное; даты: 2026-12-14 — понедельник, 18 и 19 декабря — пт и сб. Часы обсерватории в тестах — пт и сб с 20:00 без закрытия (окно 20:00–23:00), если не сказано иное.

| AC | Вход → результат | Кто | Слой |
|---|---|---|---|
| AC-1 | Пн 2026-12-14 12:00 (Белград), снимки обоих источников покрывают пн–ср → в `forecast-verdict` на `/sr/` ровно 2 `li[data-testid=forecast-day]`, оба `data-session="true"`, `data-date` 2026-12-18 и 2026-12-19, оба `forecast-day--no-data` с `data-reason="not_yet"` и текстом «Прогноза стиже два дана раније (среда, 16. децембар).» / «(четвртак, 17. децембар)»; `forecast-closed` нет; есть `p[data-testid=forecast-other-nights]` со ссылкой на `/sr/prognoza/` и текстом «Прогноза за вечери када је опсерваторија затворена» | qa-engineer | views |
| AC-2 | Чт 2026-12-17 12:00, снимки покрывают чт–сб → 2 карточки (18 и 19 дек.) со значком вердикта `verdict-badge`; `forecast-other-nights` есть (четверг закрыт) | qa-engineer | views |
| AC-3 | Пт 2026-12-18 12:00, снимки покрывают пт–вс → 2 карточки (18, 19), у первой вердикт; ночей с `data-session="false"` нет | qa-engineer | views |
| AC-4 | Регрессия: Пн 2026-12-14 12:00 → `/sr/prognoza/` по-прежнему 3 ночи 14–16 дек. с `forecast-closed` и `forecast-next-session` | qa-engineer | views |
| AC-5 | Правило `forecast_home` (§6.3, таблица): сб 2026-12-19 23:30 → дни 2026-12-25, 2026-12-26, `closed_nights = 3`; сб 2026-12-19 22:59 → 2026-12-19, 2026-12-25; нет часов обсерватории → результат равен `forecast_overview(now)` | qa-engineer | integration (`tests/integration/test_forecast_home.py`, нужна БД) |
| AC-6 | `/sr/` с полными данными → `data-testid` секций в `main` по порядку: `home-hero`, `home-first-visit`, `forecast-verdict`, `home-events`, `home-sky-mars` (внутри по порядку `sky-tonight`, `mars-strip`), `home-posts`, `home-membership`, `next-visit`; `home-telescopes` нет; у `home-sky-mars` `h2` «Небо и Марс», у `sky-tonight` и `mars-strip` заголовки — `h3` | qa-engineer | views |
| AC-7 | `/sr/` → последняя секция `main` — `next-visit` с `h2` «Дођите на посматрање» и `next-visit-when`; без часов обсерватории секции нет | qa-engineer | views |
| AC-8 | `SiteSettings.address` = «Горњи град 16, Калемегдан», `planetarium_address` = «Булевар војводе Бојовића 5, Доњи град Београдске тврђаве» → в `visit-facts` строка `div[data-venue=observatory]` содержит `span[data-testid=visit-fact-place]` с адресом обсерватории, `div[data-venue=planetarium]` — с адресом планетария; пустой `planetarium_address` → у строки планетария `visit-fact-place` нет | qa-engineer | views |
| AC-9 | Часы планетария есть → `p[data-testid=first-visit-planetarium]` вне `ol.steps` содержит «Планетаријум», «сб», «19:00», адрес планетария и заметку часов; нет часов планетария → элемента нет | qa-engineer | views |
| AC-10 | Ближайшее событие начинается 2026-12-18 17:00 UTC, `location` «Београдски планетаријум, Калемегдан (Доњи град)» → `visit-nearest` содержит `span.nearest-when` «Најближе · 18. децембар, 18:00», `span.nearest-title` с названием, `span.nearest-place` с местом; событие без `location` → `nearest-place` = адрес общества; идущее событие → «Најближе · у току, крај: 4. децембар» (прежний смысл, новый формат); `en` — «Nearest · 18 December, 18:00» | qa-engineer | views |
| AC-11 | Миграции `core`: вперёд — пустому `planetarium_address` (sr и en) записываются значения §6.1; заполненное не перезаписывается; назад — значения §6.1 стираются, чужие остаются; схема откатывается | qa-engineer | integration |
| AC-12 | После «ок» владельца: `r3-test-*` не видны на `/sr/`, `/sr/dogadjaji/`, в `/sr/dogadjaji.ics` | тимлид | ручная (данные dev-БД) |
| AC-13 | `/sr/` → в `ol.steps` 3 `first-visit-step` с заголовками `b` по порядку «Проверите вече», «Дођите у Горњи град 16, Калемегдан», «Погледајте кроз телескоп»; шаг 3 перечисляет `span[data-testid=first-visit-telescope]` только телескопов с `is_public=True` в порядке страницы телескопов, с типом в скобках («Цајс 110/2030 (рефрактор)»; тип `other` — без скобок) и ссылкой «Телескопи»; нет публичных телескопов → 2 шага | qa-engineer | views |
| AC-14 | Вариант по вопросу 4. Рекомендуемый: на `/sr/` нет `first-visit-photo-slot` и текста «Фотографија по одобрењу Друштва»; есть `figure[data-testid=first-visit-art]` с `scope-aim` и `model-note` «Илустрација, није у размери.»; штриховой рамки у фигуры нет (computed `border-style` ≠ `dashed`, e2e) | qa-engineer, e2e-qa | views, e2e |
| AC-15 | `/sr/` → `button[data-testid=motion-toggle]` — первый фокусируемый элемент внутри `home-hero`, в разметке `hidden`, `aria-pressed="false"`, `span.label-off` «Заустави кретање», `span.label-on[hidden]` «Покрени кретање»; `js/motion.js` подключён только на главной; на `/sr/nebo/` кнопки нет | qa-engineer | views |
| AC-16 | e2e, обычный режим: кнопка видна, ≥ 44×44; нажатие → `html[data-motion=off]`, `aria-pressed="true"`, видна «Покрени кретање», `localStorage['adrb-motion'] === 'off'`; видимый `canvas.sky` — `data-sky-state="static"`; `.iss` — `display: none`; у марсохода и Луны нет идущих анимаций (`document.getAnimations()` без `playState === 'running'` у `.rover`, `.wheel`, `.iss`) | e2e-qa | e2e |
| AC-17 | e2e: после AC-16 перезагрузка → `html[data-motion=off]` уже на `DOMContentLoaded`, `data-sky-state="static"` с первого кадра, `aria-pressed="true"`; второе нажатие → атрибута `data-motion` нет, ключ `adrb-motion` удалён, небо `running` | e2e-qa | e2e |
| AC-18 | e2e, `reduced_motion="reduce"`: кнопка остаётся `hidden`; ключ `adrb-motion` не пишется; поведение — как ADR 0016 (static, МКС скрыта) | e2e-qa | e2e |
| AC-19 | e2e, движение выключено: Луна по нажатию идёт шагами по четвертям, `orbit-speed` скрыта, `scope-aim` и марсоход меняют состояние без перехода — как при reduced-motion (таблица `design/README.md:148–154`) | e2e-qa | e2e |
| AC-20 | e2e: `localStorage['adrb-motion'] = 'off'` и переход на `/sr/nebo/` и обратно → состояние сохраняется; значение отличное от `'off'` (`'on'`, мусор) → движение включено | e2e-qa | e2e |
| AC-21 | По ответу на вопрос 2. Рекомендуемый (В): `/sr/` тёмная тема → у `home-hero` виден `canvas.sky--hero` (`data-sky-state` ≠ `off`) с зелёным градиентом героя, текст героя ≥ 5,8:1 (расчёт designer); светлая тема без изменений | e2e-qa | e2e |
| AC-22 | e2e `/sr/` 360 и 1280, обе темы: computed `font-size` у `.credit`, `.model-note`, `.note`, `.when-sub`, `figcaption`, `.rover-hint`, `.mars-freshness li` в `main` ≥ 14,4 px; у `.orbit text` и `.iss text` отрисованный размер (`fontSize × getScreenCTM().a`) ≥ 12 px | e2e-qa | e2e |
| AC-23 | `/sr/` → в `mars-strip` есть `p[data-testid=mars-sol-note]` «Сол је дан на Марсу; солови се броје од слетања ровера.»; в `sky-tonight` `dt` перед `sky-tonight-darkness` — «Потпуни мрак» (en «Full darkness»); текста «Крај астрономског сумрака» на главной нет | qa-engineer | views |
| AC-24 | Правило `select_home` (§6.4, таблица): коды и размеры превью → выбор и порядок, включая граничные значения (длинная сторона 599/600, отношение сторон 2,0/2,01, нечётное число, ни одного подходящего → прежнее правило) | qa-engineer | unit |
| AC-25 | БД: у Perseverance свежайшие `SKYCAM`, `CACHECAM`, `MCZ_LEFT`, `NAVCAM_LEFT`; у Curiosity `CHEMCAM_RMI`, `MAST_LEFT`, `FHAZ_LEFT_B` (у всех превью 800×600) → на `/sr/` 4 кадра: MCZ, NAVCAM, MAST, FHAZ (в этом порядке); на `/sr/mars/` по-прежнему все 7; `credit` у каждого кадра | qa-engineer | views |
| AC-26 | `/en/` с событием типа `observation` и записью с `observed_night` → у обоих `li.badge.badge-observation` с `#i-moon` и текстом «Observation»; `/sr/` — «Посматрање»; у прочих типов событий — `badge-kind` | qa-engineer | views |
| AC-27 | e2e 360×800, `sr`, светлая и тёмная: `visit-fact-place` обсерватории и `visit-call` целиком в первом экране без прокрутки | e2e-qa | e2e |
| AC-28 | Цена членства с именем «Чланарина», 1400, единица «годишње» → `membership-price` «Чланарина: 1400 дин. годишње»; `membership-ask` — `tel:`-ссылка с текстом «Питајте нас о чланарини» (en «Ask us about membership»), номера в тексте нет | qa-engineer | views |
| AC-29 | Устарел только 7Timer → `forecast-stale` (главная и `/prognoza/`): «Застарели подаци: 7Timer; приказани су последњи примљени подаци.»; устарели оба → «Застарели подаци: 7Timer, Open-Meteo; …»; en «Out of date: 7Timer; the latest received data is shown.» | qa-engineer | views |
| AC-30 | Устарел источник, у ночи есть вердикт → в карточке дня `verdict-stale` «по застарелим подацима» сразу после `verdict-badge` (главная и `/prognoza/`); свежие данные → `verdict-stale` нет | qa-engineer | views |
| AC-31 | Есть ближайшее открытие → в `visit-answer` после `.btn-row` ссылка `a[data-testid=visit-ics]` «Додајте у календар» (en «Add to calendar») на `/sr/posmatranje.ics`; это не `.btn`; нет открытия → ссылки нет | qa-engineer | views |
| AC-32 | Пн 2026-12-14 12:00, `GET /sr/posmatranje.ics` → 200, `text/calendar; charset=utf-8`, `attachment; filename="posmatranje-2026-12-18.ics"`; один `VEVENT`: `DTSTART:20261218T190000Z`, `DTEND:20261218T220000Z` (нет закрытия → +3 ч), `SUMMARY` «Јавно посматрање у опсерваторији», `LOCATION` = `SiteSettings.address`, `UID:observing-20261218@adrb.org`, в `DESCRIPTION` заметка часов и адрес главной; `/en/…` — en-тексты | qa-engineer | views |
| AC-33 | Нет часов обсерватории в горизонте → `GET /sr/posmatranje.ics` = 404 | qa-engineer | views |
| AC-34 | Любая страница → `_nav_items`: сначала `home`, затем три `li.nav-group` (`data-testid` `{{tid}}group-visit`, `-sky`, `-society`) с подписью `span.nav-group-label` и вложенным `ul[aria-labelledby]`: «Посетите нас» — schedule, prices, events, contact; «Небо и Марс» — forecast, sky, mars; «Друштво» — about, telescopes, blog; все 11 прежних `data-testid` ссылок на месте, `aria-current` как раньше | qa-engineer | views |
| AC-35 | e2e: 1280 — все 11 ссылок видны без раскрытия чего-либо; 360 — после раскрытия `nav-mobile` видны три подписи групп и все ссылки; горизонтальной прокрутки нет; цели ≥ 44 px; порядок Tab = порядок §6.6 | e2e-qa | e2e |
| AC-36 | e2e 360 и 1280: выборка анимации `.iss` (через Web Animations API, шаг 2 % цикла) — пока `opacity > 0`, прямоугольник `.iss` не пересекает `#hero-title` и его центр правее 2/3 ширины героя | e2e-qa | e2e |
| AC-37 | `/sr/` с прогнозом и телефоном в `SiteSettings` → строка «303-2133» встречается в тексте `main` ровно 1 раз (`visit-call`); строка «Време и цене проверите телефоном пре доласка» — 1 раз; при недоступном прогнозе добавляется `phone-check` (прежнее правило) | qa-engineer | views |
| AC-38 | e2e 390×844 `/sr/`: computed `font-size` h1 ≥ 1,25 × max(h2 в `main`); каждый h2 секции ≥ 1,25 × каждого h3 в `main`; каждый h3 ≥ `font-size` body (18,4 px) | e2e-qa | e2e |
| AC-39 | e2e 360×800 `sr`/`en`, обе темы: `visit-call` целиком в первом экране (то же, что AC-27, для `en`) | e2e-qa | e2e |
| AC-40 | e2e: axe WCAG 2.2 A/AA — 0 нарушений на `/sr/`, `/en/`, `/sr-latn/` в обеих темах, с движением и без; 0 нарушений CSP; внешних запросов нет | e2e-qa | e2e |
| AC-41 | `/sr-latn/` → «Zaustavi kretanje», «Nebo i Mars», «Posetite nas», «Dodajte u kalendar»; новых строк без перевода в `sr` нет (`compilemessages` без ошибок, `msgfmt --statistics` без untranslated) | qa-engineer | views |

## 3. Решения
| # | Вопрос | Варианты | Рекомендация | Почему |
|---|---|---|---|---|
| Р-1 | F1: что показывать в блоке прогноза на главной | А — как сейчас: три ночи подряд; Б — только 2 ближайших вечера обсерватории (карточки-состояния, если прогноз ещё не пришёл), закрытые ночи — одна строка-ссылка на `/prognoza/`; В — вечера обсерватории + закрытые ночи свёрнутыми в `details` с вердиктами | **Б** (после «ок» на вопрос 1) | Главная отвечает посетителю «смотрим ли, когда открыто»; любителю со своим телескопом — страница прогноза (там три ночи остаются, решение 2026-12-07 для страницы не трогается). В тащит те же 9 разнородных кусков обратно |
| Р-2 | F2: порядок секций | А — критика: герой → Први пут (с телескопами) → прогноза → догађаји → Небо и Марс → блог → членство → приглашение; Б — членство сразу после событий (как сейчас) | **А** | Путь посетителя сначала, «бонус» и общество потом, конец — приглашение (вопрос критики 3). Членство перед приглашением: две разные цели подряд, но разного вида (зелёная полоса и линия 3 px) |
| Р-3 | F2: название общей секции неба и Марса | «Вечерас» (критика); «Небо и Марс»; без общего заголовка (только общая полоса) | **«Небо и Марс»** (en «Sky and Mars») | Снимки Марса — не «вечерас»; без заголовка вложенные секции остались бы h2 и порядок заголовков не сократился |
| Р-4 | F7: где переключатель движения | А — в герое главной, первым элементом `.wrap`; Б — в шапке рядом с темой (на всех страницах); В — в подвале | **А** | Движение есть только на главной (ADR 0016); кнопка рядом с тем, что движется, и первой в порядке Tab после меню. Б показала бы кнопку, которая ничего не делает на 10 страницах. Когда небо придёт на другие страницы — перенести в шапку |
| Р-5 | F7: хранение и умолчание | ключ `adrb-motion`; значения `'off'`/нет ключа; reduced-motion — сильнее выбора или выбор сильнее | **`localStorage['adrb-motion'] = 'off'`, иначе ключа нет; reduced-motion всегда сильнее, кнопка при нём скрыта** | Тот же приём, что `adrb-theme`; включить движение вопреки системной настройке нельзя — безопасно для вестибулярных нарушений; кнопка без действия не показывается (как `orbit-speed`) |
| Р-6 | F11: как убрать тёмные и неполные кадры с главной | А — белый список камер с приоритетом + фильтр размера и пропорций превью; Б — средняя яркость при создании превью (`Pillow`, новое поле, миграция, пересчёт старых); В — только ручной `is_hidden` | **А** | Без миграции и новых вычислений; правило проверяемо чистой функцией. Б противоречит решению «анализ яркости не делается» (`design/README.md:326`) — отдельно, если А не хватит |
| Р-7 | F17: группировка меню без JS | А — три видимые группы с подписями (мобильное — колонками, десктоп — группами в ряд); Б — три `<details>`-выпадашки на десктопе; В — оставить 11 подряд | **А** | Все пункты видны (узнавание, а не вспоминание), без JS и без незакрывающихся `<details>`; прежние `data-testid` ссылок сохраняются |
| Р-8 | F21: шкала заголовков на 390 px | А — глобально: body 1,15 rem; h3 1,15 rem; h2 1,45 rem; h1 и h1 героя `clamp(1.85rem, 7.6vw, …)`; с 720 px — значения designer при том же шаге; Б — то же только на главной; В — уменьшить body на телефоне | **А** | Иерархия одна на сайте; шаг 1,26 и 1,28. Б делает h2 главной и `/nebo/` разными. В меняет чтение всего сайта. Условие — первый экран (AC-39); не держится — designer останавливается и сообщает |
| Р-9 | F21: h1 героя — `DESIGN.md:218` или `main.css:104` | взять одно из двух; заменить оба новой шкалой Р-8 | **Заменить оба** (вопрос 5) | Оба значения дают 21–24 px на 390 px — меньше шага 1,25 от h2 |
| Р-10 | F3: где хранить адрес планетария | А — `SiteSettings.planetarium_address` (переводимое); Б — поле `place` у `OpeningHours` (повтор по сезонам); В — строка в gettext | **А** | Рядом с `address`, волонтёр правит в одном месте; В нарушает «волонтёр владеет контентом» |
| Р-11 | F16: что кладём в `.ics` | А — файл ближайшего вечера из `OpeningHours`; Б — `.ics` события, если на ту дату есть опубликованное событие `observation`, иначе ничего | **А** | Вечер обсерватории есть всегда, событие — редко; UID по дате — повторное добавление обновляет запись, а не дублирует |
| Р-12 | F20: сколько раз телефон | убрать номер из `membership-ask`; убрать `p.sub`; убрать заметку шага 1 | **Номер только в `visit-call`**; `p.sub` и заметка шага 1 (данные волонтёра) остаются | Заметку пишет волонтёр — шаблон её не режет; `tel:`-ссылка членства остаётся, без номера в тексте |
| Р-13 | F13: имя и адрес на телефоне | показать лид до 720 px; адрес в фактах карточки | **Адрес в фактах (F3)**, лид скрыт | Первый экран дороже; «Калемегдан» входит в адрес |
| Р-14 | F9: свежесть в `details` | свернуть; оставить | **Оставить видимой** | Принцип 2 `PRODUCT.md`, правило «источники видны всегда»; размер текста поднимаем |

## 4. Изменения контрактов
Нет. `docs/MARS-API.md` не меняется: отбор F11 использует уже описанные `camera.code` и размеры превью, которые сайт считает сам.

## 5. ADR
Новых нет. После «ок» architect дописывает в ADR 0016 раздел «Дополнение 2026-12-14: переключатель движения» (Р-4, Р-5, таблица §6.5) и правит `docs/ARCHITECTURE.md`: §4 «Настройки» (`planetarium_address`), §6 «Прогноз» (главная — вечера обсерватории, страница — три ночи), §2/§9 (`js/motion.js` на главной).

## 6. Модель данных и поток

### 6.1. `SiteSettings.planetarium_address`
- `CharField(_("Planetarium address"), max_length=300, blank=True)`, **переводимое** (`apps/core/translation.py`: `fields = ("society_name", "address", "directions", "planetarium_address")`); `help_text`: «Shown on the home page next to the planetarium hours. Empty: not shown.»
- Админка: в наборе полей рядом с `address`.
- Миграция схемы `core/0007_sitesettings_planetarium_address` + данные `core/0008_planetarium_address_data`: пустым полям — sr «Булевар војводе Бојовића 5, Доњи град Београдске тврђаве», en «Bulevar vojvode Bojovića 5, Lower Town of the Belgrade Fortress» (источник — факт 4); назад — стирает только эти значения. Обе обратимы.

### 6.2. Контекст и сервисы (точные имена)
- `apps/society/services.py`: `VisitFact.place: str = ""` (обсерватория — `SiteSettings.address`, планетарий — `planetarium_address`). `first_visit_block` отдаёт дополнительно `planetarium_address: str`, `public_telescopes: list[Telescope]` (`is_public=True`, порядок `Telescope.Meta.ordering`), `telescopes_url`.
- `apps/core/visit.py`: `VisitAnswer.nearest_place: str = ""` (`event_location(nearest)`, пусто без события). Время и дата «Најближе» форматирует шаблон (`starts_at|date:"j F"`, `|time:"H:i"` в `Europe/Belgrade`).
- `apps/core/templatetags/core_tags.py::visit_answer`: + `visit_ics_url` (= `reverse("society:visit_ics")`, только при `answer.opening`).
- `apps/sky/services.py`: `ForecastOverview` + `closed_nights: int = 0`, `stale_names: tuple[str, ...] = ()` (имена из `SourceFreshness.name` со `state == "stale"`, в порядке `sources`; заполняется и в `forecast_overview`; на главной `has_stale`/`stale_names` заполняются, только если у хотя бы одного показанного дня `state != "no_data"`, иначе `False`/`()` — решение владельца 2026-12-14, см. `docs/ARCHITECTURE.md` §6). Новая `forecast_home(now) -> ForecastOverview` (§6.3). `sky_tags.forecast_block` вызывает `forecast_home`.
- `apps/society/views.py::visit_ics`, URL `society:visit_ics`, путь `posmatranje.ics` (под языковым префиксом). Тексты: `SUMMARY` — gettext «Public observing at the observatory» (sr «Јавно посматрање у опсерваторији»), `DESCRIPTION` — заметка часов + абсолютный адрес главной; `UID` — `observing-<YYYYMMDD>@` + `ICS_UID_DOMAIN`; `DTEND` — закрытие или открытие + `DEFAULT_WINDOW_HOURS`; сборка — через `icalendar`, как `apps/events/calendar.py` (общие помощники можно вынести, решает backend-dev).
- `apps/society/templatetags/society_tags.py::home_telescopes_block` и `templates/society/_home_telescopes.html` — удалить (больше нигде не используются; проверить Grep).

### 6.3. Правило `forecast_home(now)`
`hours` — часы обсерватории. `S` = дни из `_days_for(hours, now)` с окном (`_window_from` не `None`), не больше `DAYS_SHOWN = 2`. `N` = `_nights_for(hours, now)`.

| Условие | `days` | `closed_nights` | прочее |
|---|---|---|---|
| кэш прогноза пуст | `()` | 0 | `is_empty=True` (как сейчас) |
| `S` пусто (нет часов) | как `forecast_overview(now)` | 0 | без изменений |
| иначе | `_day_forecast(d, окно d, …, is_session=True)` для `d` в `S`, по дате | число `d` в `N`, которых нет в `S` | `next_session_note = ""`; `has_*`, `all_unavailable`, `unavailable_session_label` — по показанным `days` |

Строка `forecast-other-nights` выводится при `closed_nights > 0`. Причина «нет прогноза» — прежнее правило 6.2.1 (`not_yet` при `D ≥ T + 3`).

### 6.4. Правило `select_home` (F11)
`HOME_CAMERA_PREFIXES = ("MCZ", "MAST", "NAV", "FRONT_HAZCAM", "FHAZ")` — ранг по порядку; `HOME_MIN_LONG_SIDE = 600`; `HOME_MAX_ASPECT = 2.0`. Кадр **годен для главной**, если `camera_code` начинается с одного из префиксов, `preview_width` и `preview_height` заданы, `max(w, h) ≥ 600` и `max/min ≤ 2.0`. `PhotoLike` получает `preview_width`, `preview_height`.

| Шаг | Правило |
|---|---|
| 1 | из `select_display` (по роверу) берутся годные; порядок — ранг префикса, затем свежесть (`sol`, `taken_at`, `api_id`) по убыванию |
| 2 | 2 на ровер, добор до `HOME_TOTAL = 4` из оставшихся годных другого ровера (как сейчас) |
| 3 | итог 3 → 2 (убирается последний кадр ровера, у которого их больше; при равенстве — последнего в `ROVERS`) |
| 4 | годных нет ни у одного ровера → прежнее правило по всем кадрам |

Граничные: 600×300 — годен (2,0); 599×400 — нет; 800×397 — нет (2,015). `/mars/` правило не меняет.

### 6.5. Движение (F7), таблица состояний
| Условие | `html[data-motion]` | кнопка `motion-toggle` | небо | модели и CSS-анимации |
|---|---|---|---|---|
| reduced-motion | любое | `hidden` | `static` | как ADR 0016 |
| нет ключа | нет | видна, `aria-pressed="false"`, «Заустави кретање» | `running`/`paused` | идут |
| `adrb-motion = 'off'` | `off` (ставит `theme-init.js` до CSS) | видна, `aria-pressed="true"`, «Покрени кретање» | `static` | как при reduced-motion |
| JS выключен | — | `hidden` | холстов нет | CSS-анимации идут; останавливает только reduced-motion (ограничение, принято) |

Нажатие: переключает атрибут, пишет `'off'` или удаляет ключ, шлёт `document` событие `adrb:motion`; `sky.js` и `models.js` считают «стоп» как `mq.matches || html.dataset.motion === 'off'` и на `adrb:motion` ведут себя как на смену `mq`. CSS: правила блока reduced-motion `home.css:110` повторяются для `html[data-motion="off"]`. Строк в JS нет (обе подписи в разметке).

### 6.6. Меню (F17)
`_nav_items.html`: `li` «Почетна», затем `li.nav-group` × 3 — `span.nav-group-label#{{tid}}g-<key>` + `ul[aria-labelledby]`. Группы и порядок: `visit` «Посетите нас» (en «Visit us»): Распоред, Цене, Догађаји, Контакт; `sky` «Небо и Марс» (en «Sky and Mars»): Прогноза, Небо, Марс; `society` «Друштво» (en «The society»): О друштву, Телескопи, Блог. Подписи групп — не ссылки.

## 7. Задания ролям и общие имена
Порядок: designer (макет, 1 день) → frontend-dev + e2e-qa; параллельно сразу — backend-dev + qa-engineer, content-editor. Файлы пар не пересекаются.

| Роль | Задача | Файлы |
|---|---|---|
| designer | Макет главной `design/critique-2026-12-14/home.html` (360, 1280; две темы): порядок Р-2, секция «Небо и Марс», шаги F5 + строка планетария, `visit-fact-place`, «Најближе» в три строки, кнопка движения (место и значок `#i-pause`/`#i-play`), шапка с группами (360 и 1280), шкала Р-8 с проверкой первого экрана 360×800, путь МКС F18, фигура без рамки F6, вариант F8 по ответу; правка `design/README.md` и `DESIGN.md` (порядок, шкала, меню, движение, F6, силуэт — по ответу на вопрос 2) | `design/`, `DESIGN.md` |
| backend-dev | §6.1–§6.4: поле и миграции, `forecast_home`, `closed_nights`, `stale_names`, `VisitFact.place`, `nearest_place`, `visit_ics_url`, вью и URL `.ics`, отбор Марса, контекст `first_visit_block`, удаление `home_telescopes_block` | `apps/core/{models,translation,admin,visit}.py`, `apps/core/migrations/`, `apps/core/templatetags/core_tags.py`, `apps/sky/{services.py,templatetags/sky_tags.py}`, `apps/society/{services,views,urls}.py`, `apps/society/templatetags/society_tags.py`, `apps/mars/selection.py`, `apps/mars/services.py` |
| frontend-dev | По макету: `home.html` (порядок, обёртка `home-sky-mars`, `next_visit_invite` в конце, кнопка движения, `js/motion.js`), карточка-ответ (`visit-fact-place`, `nearest-*`, `visit-ics`), шаги и `first-visit-planetarium`, `first-visit-art`, `forecast-other-nights`, `forecast-stale` с источниками, `verdict-stale` в карточках, `mars-sol-note`, «Потпуни мрак», h3 в секциях неба и Марса, бейдж события, меню, шкала, размеры подписей, МКС, `data-motion` в JS и CSS; удалить `_home_telescopes.html` | `templates/` (`home.html`, `components/{visit_answer,_nav_items,site_header,_icons}.html`, `society/_home_first_visit.html`, `society/_home_membership.html`, `sky/{_home_forecast,_forecast_days,_home_sky}.html`, `sky/forecast.html`, `mars/_home_mars.html`, `events/_event_card.html`), `static/css/{main,home}.css`, `static/js/{sky,models,theme-init}.js`, новый `static/js/motion.js` |
| content-editor | sr/en всех новых msgid (§7, тексты); имя цены членства «Чланарина» / «Membership» в `content/prices.json` (после «ок» на вопрос 8) | `locale/`, `content/prices.json` |
| qa-engineer | AC-1…AC-11, AC-13…AC-15, AC-23…AC-26, AC-28…AC-34, AC-37, AC-41; переписать затронутые тесты (`tests/views/test_home*.py`, `test_design_pass.py`, `test_forecast_*`, `test_klub_ziv.py`, `tests/unit/test_sky_formatting.py`) по документу, не по реализации | `tests/` |
| e2e-qa | AC-14 (рамка), AC-16…AC-22, AC-27, AC-35, AC-36, AC-38…AC-40; поправить `e2e/test_home_sections.py`, `test_design_system.py`, `test_klub_ziv_models.py`, `test_forecast_truth.py`, `e2e/pages/*` | `e2e/` |
| tech-writer | Инструкция волонтёров: поле «Адрес планетария» в настройках; какие кадры Марса попадают на главную и что `is_hidden` по-прежнему работает | `docs/guide/` |
| тимлид | Вопросы F19 — в `docs/CONTENT.md` (К-блок); правка `PRODUCT.md` по вопросу 6; данные dev-БД по вопросам 3 и 8 после «ок»; AC-12 | `docs/CONTENT.md`, `PRODUCT.md` |
| architect | После «ок»: ADR 0016 (дополнение), `docs/ARCHITECTURE.md` §4, §6 | `docs/adr/`, `docs/ARCHITECTURE.md` |

**Общие имена (стык).**
- `data-testid`: `home-sky-mars`, `forecast-other-nights`, `visit-fact-place`, `visit-ics`, `first-visit-planetarium`, `first-visit-telescope`, `first-visit-art` (заменяет `first-visit-photo-slot` при рекомендуемом ответе), `motion-toggle`, `mars-sol-note` (на главной), `nav-group-visit` / `nav-group-sky` / `nav-group-society` с префиксом `tid`. Сохраняются: все прежние, кроме `home-telescopes`, `home-telescope`.
- Классы: `.home-sky-mars`, `.nav-group`, `.nav-group-label`, `.motion-toggle`, `.fact-place`, `.nearest-when`, `.nearest-title`, `.nearest-place`, `.first-visit-planetarium`.
- Контекст: `planetarium_address`, `public_telescopes`, `telescopes_url` (`first_visit_block`); `visit_ics_url` (`visit_answer`); `forecast.closed_nights`, `forecast.stale_names`; `fact.place`; `answer.nearest_place`.
- URL: `society:visit_ics` → `/<lang>/posmatranje.ics`.
- Хранилище: `localStorage['adrb-motion']` (`'off'` или нет ключа); `html[data-motion="off"]`; событие `adrb:motion`.
- Функции: `apps.sky.services.forecast_home`; `apps.mars.selection.select_home` (новое правило), `HOME_CAMERA_PREFIXES`, `HOME_MIN_LONG_SIDE`, `HOME_MAX_ASPECT`.
- Тексты (msgid → sr): «Stop the motion» → «Заустави кретање»; «Start the motion» → «Покрени кретање»; «Sky and Mars» → «Небо и Марс»; «Visit us» → «Посетите нас»; «The society» → «Друштво»; «Look through the telescope» → «Погледајте кроз телескоп»; «Planetarium» (есть); «Forecast for the evenings when the observatory is closed» → «Прогноза за вечери када је опсерваторија затворена»; «Out of date: %(sources)s; the latest received data is shown.» → «Застарели подаци: %(sources)s; приказани су последњи примљени подаци.»; «Add to calendar» → «Додајте у календар»; «Public observing at the observatory» → «Јавно посматрање у опсерваторији»; «Ask us about membership» → «Питајте нас о чланарини»; «Full darkness» → «Потпуни мрак»; «Nearest · %(date)s, %(time)s» → «Најближе · %(date)s, %(time)s»; «Nearest · ongoing, ends %(date)s» → «Најближе · у току, крај: %(date)s»; «Planetarium address» → «Адреса планетаријума». Прежние «Nearest: …», «Our telescopes», «Photo with the society's permission», «Ask us: %(phone)s», «End of astronomical twilight» (на главной) уходят — content-editor помечает устаревшие.

## 8. Проверка и бюджет
- `/check` (ruff, format, mypy, migrations, compilemessages, pytest, e2e); ревью — `reviewer`; `security-reviewer` — новый публичный URL `.ics` и `localStorage`.
- Глазами: `/sr/`, `/sr-latn/`, `/en/` × светлая/тёмная × 360, 1280 (плюс 390 для шкалы); шапка на `/sr/nebo/` и `/sr/dogadjaji/` (меню и шкала глобальны); движение вкл/выкл; затем повторный `/impeccable critique` главной.
- Расход: этот запуск architect — около 2 % недельного лимита; data-engineer не нужен.

## 9. Внешние запросы
Нет.

## 10. Вопросы владельцу
1. **F1: блок прогноза на главной** — только вечера обсерватории, закрытые ночи одной строкой (меняет ваше решение 2026-12-07 «все 3 ночи» для главной; страница прогноза остаётся с тремя ночами)? Рекомендация — да (Р-1, Б). Если нет — F1 не делаем, AC-1…AC-5 снимаются.
2. **F8: тёмный герой.** А — силуэт Калемегдана и тёплая ночь по `DESIGN.md` (вы отклонили перерисовку 2026-12-13, нужен новый рисунок); Б — оставить как есть и убрать описание силуэта из `DESIGN.md` и `design/README.md`; В — зелёный «дом» и в тёмной теме: в герое тот же зелёный звёздный градиент, что в светлой, и тоже убрать описание силуэта. Рекомендация — **В**: «дом» узнаётся в обеих темах, правка только CSS; силуэт вернётся, когда будет рисунок или фото. При А — отдельная задача designer, AC-21 переписывается.
3. **F4: тестовые события** `r3-test-a-mars`, `r3-test-b`, `r3-test-c-otkazano` в dev-БД — снять с публикации (статус «черновик») или удалить? Рекомендация — снять с публикации: история `SEQUENCE` для проверки календарей сохраняется, данные не удаляются. Удаление — только с вашего «ок».
4. **F6: фото обсерватории.** Есть ли разрешённое фото? Если нет — убрать штриховую рамку и подпись «Фотографија по одобрењу Друштва», оставить иллюстрацию купола с кнопкой телескопа (рекомендация). Если фото есть — нужен файл, автор и согласие (К4), тогда `figure` с фото и `alt`.
5. **h1 героя: `DESIGN.md:218` `clamp(1.4rem, 6.2vw, 2.7rem)` против `main.css:104` `clamp(1.25rem, 5.6vw, 2.7rem)`.** Рекомендация — заменить оба шкалой Р-8 (`clamp(1.85rem, 7.6vw, 2.7rem)`), designer правит `DESIGN.md`. Если хотите оставить одно из прежних — AC-38 не выполнится для h1.
6. **Шрифты и «без звёздных фонов» в `PRODUCT.md`** (`:56`, `:64`, `:72`, `:97` — Source Serif 4 / Source Sans 3) против `DESIGN.md` и сайта (Unbounded / Alegreya Sans, ваше решение 2026-12-13). Рекомендация — тимлид приводит `PRODUCT.md` к решению 2026-12-13. Иначе Impeccable продолжит советовать по устаревшим правилам.
7. **Адрес планетария** «Булевар војводе Бојовића 5, Доњи град Београдске тврђаве» взят из текста курса 2025 г. на старом сайте. Публиковать как данные (волонтёр поправит в админке)? Рекомендация — да; если нет — поле остаётся пустым и строки места у планетария нет.
8. **F14: имя цены членства** «Годишња чланарина» → «Чланарина» (en «Membership») в `content/prices.json` и в dev-БД через админку. Рекомендация — да. Если нет — шаблон не меняет имя, повтор «годишња… годишње» остаётся.
9. **F19: «Пре доласка».** Добавить обществу вопросы (длительность посещения, можно ли с детьми и с какого возраста, оплата — наличные или карта, что при облачности, ступени и доступность для колясок) в `docs/CONTENT.md`? Рекомендация — да; блок на главной — отдельной доработкой после ответов, сейчас ни модели, ни шаблона.
