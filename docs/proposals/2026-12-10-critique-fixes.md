# Доработка по итогам дизайн-критики 2026-12-10 — спецификация

Статус: одобрено владельцем 2026-12-10 (запуск Э1 — "ок, запускай первый этап"; Э2–Э3 — по поручению "запусти все исправления")
Автор: architect. База: `df4addc` + незакоммиченная работа Р3 в рабочем дереве (решение владельца 2026-12-07 «все 3 ночи»: `forecast_nights`, `night_forecast`, `_evening_window`, `DayForecast.is_session`, `ForecastOverview.has_forecast`, `next_session_note`). Issue: нет (создаст тимлид).
Вход: `/impeccable critique` 2026-12-10, оценка 26/40, находки F1–F36 (передал тимлид).

## 0. Цель и границы
- **Цель:** посетитель с телефона получает правдивый ответ «смотрим ли и что делать дальше» на каждой странице: прогноз не противоречит сам себе, у пустых и устаревших состояний есть следующий шаг (позвонить, посмотреть другое), событие-наблюдение говорит цену, телефон и прогноз своей ночи; интерфейс становится тише (меньше рамок, ровнее типографика) без смены направления «Клуб».
- **Входит:** все 36 находок, разложенные на три этапа, идущие один за другим (§0.1); внутри этапа — пачки ролей с непересекающимися файлами (§7).
- **Не входит:**
  - отмена вердикта у обычных ночей (решение владельца Р3 «все 3 ночи») — только вопрос 1 (§10);
  - удаление или перезагрузка данных dev-БД (`r3-test-*`, демо-события) — вопрос 5;
  - текст маршрута «как дойти» — его даёт общество (вопрос 11 `docs/CONTENT.md`); здесь — только поле и место под текст;
  - смена токена `--hero` тёмной темы, удаление рамки `first-visit-photo-slot`, удаление/объединение секций главной — вопросы 2–4;
  - Lighthouse (внешняя загрузка из npm, этап Р5), анализ яркости снимков Марса (вопрос 6).
- **Готово, когда:** все AC этапа зелёные; `/check`, e2e (axe, 360 px, без внешних запросов) зелёные; `reviewer` — APPROVE (Э2 — ещё `security-reviewer`: новое поле `SiteSettings` выводится на публичной странице, новые страницы ошибок); скриншоты изменённых страниц (3 языка × 2 темы × 360 px) приняты владельцем; `design/README.md` и `DESIGN.md` не расходятся с вёрсткой.

### 0.1. Этапы и пачки (сводка)
| Этап | Находки | Пачки (роли) | AC |
|---|---|---|---|
| **Э1 «Правда прогноза»** | F1 (мягкий), F2, F3, F4, F13, F17, F25, F31, F34, F36 (прогноз) | 1A `backend-dev`+`qa-engineer` · 1B `frontend-dev`+`e2e-qa` · 1C `content-editor` (после 1A/1B) · 1D `designer`, `data-engineer` (документы) | AC-1…AC-27 |
| **Э2 «Путь посетителя»** | F6, F7, F8, F9, F10, F11, F12, F27, F28, F35 | 2A `backend-dev`+`qa-engineer` · 2B `frontend-dev`+`e2e-qa` · 2C `content-editor` · 2D `designer`, `tech-writer` | AC-28…AC-44 |
| **Э3 «Вид и полировка»** | F5 (вопрос), F14 (мягкий), F15, F16, F18, F19, F20 (мягкий), F21, F22, F23, F24, F26 (мягкий), F29 (мягкий), F30, F32, F33, F36 (остальное) | 3A `backend-dev`+`qa-engineer` · 3B `frontend-dev`+`e2e-qa` · 3C `content-editor` · 3D `designer`, `tech-writer` | AC-45…AC-68 |

Перекладка относительно предложения тимлида: нет. F13 и F31 остаются в Э1, хотя трогают `mars/_freshness.html` и `sky/tonight.html` (зоны Э3): этапы последовательны, а общий компонент «устарело» нужен прогнозу сразу; в Э3 эти файлы правятся уже поверх него.

### 0.2. Таблица «находка → этап → пачка → роль → AC»
| F | Решение | Этап | Пачка → роли | AC |
|---|---|---|---|---|
| F1 | мягкий вариант: заголовок «Наредне три ноћи», строка «затворена» у обычной ночи, рамка вечера опсерватории заметнее; вердикт остаётся | Э1 | 1B (+1C тексты) | AC-1, AC-2, AC-3 |
| F2 | в работу: «рано» и «нет данных» различаются; телефон | Э1 | 1A, 1B | AC-4…AC-10, AC-24 |
| F3 | в работу: причина называет оба источника при расхождении полос | Э1 | 1A (+1D `data-engineer`) | AC-11…AC-14 |
| F4 | в работу: «устарело» — строка без рамки, `#i-clock` | Э1 | 1B | AC-15, AC-16 |
| F5 | отложено до ответа владельца (вопрос 2); по умолчанию без изменений | — | — | — |
| F6 | в работу: «Улаз» из `PriceItem`, телефон, ссылка на контакт | Э2 | 2A, 2B | AC-28, AC-29 |
| F7 | в работу: прогноз ночи события | Э2 | 2A, 2B | AC-30, AC-31 |
| F8 | в работу частично: поле `SiteSettings.directions` и честное имя кнопки; текст — общество | Э2 | 2A, 2B, 2D | AC-35, AC-36 |
| F9 | в работу: блок «Отказано» | Э2 | 2B | AC-32 |
| F10 | в работу: кнопка «Позовите» + вторичная | Э2 | 2A, 2B | AC-33, AC-34 |
| F11 | в работу: компонент `next_visit` в конце страниц прогноза, неба, Марса | Э2 | 2A, 2B | AC-41, AC-42 |
| F12 | в работу: полное название с 720 px | Э2 | 2B | AC-38 |
| F13 | в работу: один компонент `stale-note`; `sky-notice` — SVG-значок | Э1 | 1B | AC-16, AC-17, AC-18 |
| F14 | мягкий вариант (телескопы одной строкой); структура — вопрос 3 | Э3 | 3B | AC-45 |
| F15 | в работу: `tel:` и `mailto:` раздельно, панель в две колонки | Э3 | 3B | AC-46, AC-47 |
| F16 | в работу: общая примечание одной плашкой, `max-width`, «Услуга» | Э3 | 3A, 3B, 3C | AC-48…AC-50 |
| F17 | в работу: «Мирноћа ваздуха (seeing)», слово перед цифрой | Э1 | 1B, 1C | AC-19 |
| F18 | в работу: итог «Потпуни мрак од … до …», таблица в `<details>` | Э3 | 3A, 3B | AC-51 |
| F19 | в работу: «Подаци о снимку у Mars API», пояснение сола | Э3 | 3B, 3C | AC-52 |
| F20 | мягкий вариант: сетка без дыр; тёмные кадры скрывает волонтёр (вопрос 6) | Э3 | 3B | AC-53 |
| F21 | в работу: `404.html`, `500.html` | Э3 | 3B | AC-55…AC-57 |
| F22 | в работу: один стиль пилюль, RSS после списка | Э3 | 3B | AC-58 |
| F23 | в работу: без дубля h1/h2, председники компактно | Э3 | 3B | AC-59 |
| F24 | в работу: текущий пункт меню без смены начертания | Э3 | 3B | AC-60 |
| F25 | в работу: следующий шаг в пустых состояниях | Э1 | 1A, 1B | AC-20, AC-21 |
| F26 | мягкий вариант: контур силуэта в тёмной теме; тон — вопрос 4 | Э3 | 3B, 3D | AC-61 |
| F27 | в работу: «·» и цена неразрывно | Э2 | 2B | AC-37 |
| F28 | в работу: на < 720 px крошка — только родитель | Э2 | 2B | AC-39 |
| F29 | мягкий вариант: краткое описание демо-событий без повтора «пример»; dev-БД и `r3-test-*` — вопрос 5 | Э3 | 3C | AC-66 |
| F30 | в работу: убрать значок Сатурна | Э3 | 3B | AC-62 |
| F31 | в работу: «застарело» словом, значки SVG | Э1 | 1B | AC-15, AC-17 |
| F32 | в работу: компактная подпись без камеры на < 720 px | Э3 | 3B | AC-54 |
| F33 | в работу: форма даты после содержимого | Э3 | 3B | AC-63 |
| F34 | в работу: мера текста в карточке дня | Э1 | 1B | AC-22 |
| F35 | в работу: `h2` перед карточками событий | Э2 | 2B | AC-40 |
| F36 | в работу: строки gettext без «—» внутри фраз (прогноз — Э1, остальное — Э3) | Э1, Э3 | 1B/1C, 3B/3C | AC-23, AC-64, AC-65 |

## 1. Факты
1. Страница и блок прогноза — `templates/sky/forecast.html`, `_home_forecast.html`, общий `_forecast_days.html`. Заголовок секции на странице — msgid «Nearest observing evenings» (sr «Најближа вечерња посматрања»), лид — `apps/sky/views.py::META_DESCRIPTION` («…наредне три ноћи?…»). На главной — `h2` «Да ли посматрамо?».
2. Ночи — `services._nights_for`: три подряд с сегодняшней, пока её вечер (`_evening_window`) не кончился. Обычная ночь берёт часы вечеров опсерватории своего сезона; вечер опсерватории — `DayForecast.is_session=True`, строка msgid «The observatory is open to the public this evening» (`forecast-session`), класс `forecast-day-session` (CSS для него не задан, кроме `.forecast-session{font-weight:700}`).
3. Ночи без данных (`state == "no_data"`) карточкой не рисуются; вместо них одна строка `.empty` (`forecast-no-data`) msgid «No forecast yet — it appears about three days ahead.» — для любой причины. `FORECAST_LEAD_DAYS = NIGHTS_SHOWN − 1 = 2`; `next_session_note` говорит «два дана раније». Тексты «около трёх дней» и «за два дня» расходятся.
4. Ответ на главной (`components/visit_answer.html`) при отсутствии вердикта всегда пишет msgid «The forecast for {{ day }} has not arrived yet — it appears about three days ahead»; `apps/core/visit.py` берёт `night_forecast(opening.date)` (None — только если нет ни одного снимка).
5. Вердикт (`apps/sky/verdict.py::evaluate`): облачность — максимум из покрывающих источников, причина `partly_cloudy`/`cloudy` называет только источник максимума (`Reason.cloud`, `Reason.source`); при равенстве — Open-Meteo. Правило «облачность ≤ 30 % у обоих» для «посматрамо» — `docs/DATA-SOURCES.md`, «Правила оценки». Расхождение 7Timer и Open-Meteo на фронте задокументировано (там же, «Причуды»).
6. Причины архива `ForecastRecord.reasons` — JSON `[{code, cloud, wind, source}]`; `apps/sky/archive.py::_reasons` читает ключи через `.get`, неизвестный код пропускает.
7. «Устарело» в прогнозе — `p.forecast-stale` (рамка 2 px `--maybe`, значок `#i-maybe` — тот же, что у вердикта «под знаком питања»); у Марса — `p.mars-stale` (рамка 2 px, символ ⚠ из CSS `::before`); у списков свежести `.source-updates li::before`/`.mars-updates li::before` — символы ✓ ⚠ – с пустым альтернативным текстом (`content: "…" / ""`), то есть состояние «устарело» скринридеру не сообщается. `.sky-notice` (неверная дата неба) — тоже ⚠ из CSS. В спрайте есть `i-ok i-maybe i-no i-dash i-clock i-moon i-theme i-menu i-arrow i-dome i-scope i-saturn`.
8. Таблица 7Timer: заголовок msgid «Seeing» (sr «Seeing»), ячейка `{{ row.seeing }} · {{ row.seeing_label }}`; sr-метки seeing мужского рода («одличан … лош»), прозрачности — женского («одлична … лоша»).
9. Пустой кэш прогноза — `forecast-empty` «Прогноза тренутно није доступна.» без следующего шага; у Марса — `mars-empty` «Снимци са Марса тренутно нису доступни.»-подобный текст без ссылки. Блок прогноза на главной — inclusion tag `forecast_block()` **без** контекста (нет `site_settings`).
10. Событие (`templates/events/detail.html`, `apps/events/views.py::event_detail`): строка «Цена» только при `Event.price_rsd is not None`; нет телефона, ссылки на контакт, прогноза; отменённое — значок «Отказано» и зачёркнутая дата, блока состояния нет (у прошедшего есть `.state` `event-held`).
11. Цены: `PriceItem.note` в `content/prices.json` у 4 строк — «Цена није потврђена — проверите телефоном.» (данные, не gettext). Первая колонка таблицы — msgid «Item» (sr «Ставка»). Ширина `table.price-table{width:100%}`.
12. Членство (`society/_home_membership.html`): одна ссылка `tel:` с текстом «Питајте нас: телефон · e-mail» (так задано `design/README.md`, AC-17 Д3.2); почта не кликается.
13. Шапка: видно «АДРБ» и «од 1934.» (с 720 px), полное `society_name` — `visually-hidden`.
14. «Как дойти»: кнопка карточки-ответа ведёт на «Контакт», где есть адрес, телефон, почта, «Отвори на карти» (если задан `map_url`), но нет маршрута. В `SiteSettings` поля под маршрут нет. Вопрос 11 `docs/CONTENT.md` («Маршруты проезда… переносить на „Контакт“?») открыт.
15. Страницы ошибок `templates/404.html`, `500.html` отсутствуют; пункт «ошибки 404/500 в стиле „Клуба“» стоит в Р5 плана.
16. «О друштву»: первая `HistorySection` в `content/founders.json` называется «О друштву» / «About the society» = `h1` страницы; Николић и Димитријевић — отдельные записи `Person` с ролями `founder` и `president` (одна роль на запись, `ARCHITECTURE.md` §4), поэтому видны дважды.
17. Демо-события (`content/demo/events.json`): заголовок с «(пример)», `summary` начинается «Пример за демонстрацију сајта: датум и програм нису потврђени.»; события `r3-test-*` есть только в dev-БД (журнал Р3), нужны для ручной проверки календарей Р3, которая ещё не проведена (чек-бокс Р3 не отмечен).
18. Решения, которые критика задела и которые остаются: «все 3 ночи» (Р3, 2026-12-07); «(пример)» и слаги `primer-` (2026-12-03); рамка `first-visit-photo-slot` — единственное одобренное исключение (`design/README.md`, «Запрещено», и раздел «Први пут»); тёмная тема: «граница героя с `--bg` держится тоном (1,16:1) и силуэтом, это не носитель информации» (`design/README.md`, «Сознательные расхождения», п. 7); строка «Време и цене проверите телефоном пре доласка» — постоянная (решение 2026-12-02); порядок секций главной — `design/README.md` «Порядок секций главной».
19. **Не проверено:** почему на момент критики под заголовком была единственная карточка (четверг), а пятница и суббота — без данных. Источники покрывают ~3 суток (`DATA-SOURCES.md`), значит снимки в dev-БД, вероятно, были устаревшими (в `_sources.html` критика видела «устарело»). Тимлиду — посмотреть `SourceStatus` в dev перед живой проверкой.

## 2. Критерии приёмки
Общие условия, если не сказано иное:
- **Часы H:** одна запись `OpeningHours` обсерватории: `weekdays=[5, 6]`, `opens_at=20:00`, `closes_at=None`, `season="all"` → окно любой ночи 20:00–23:00 Белград (19:00–22:00 UTC зимой).
- **Настройки S:** `SiteSettings.phone="011 303-2133"` (`phone_href = "tel:+381113032133"`), `email="adrb@adrb.org"`, `address="Горњи град 16, Калемегдан"`.
- **Моменты:** `t1 = 2026-12-10T15:00:00Z` (четверг 16:00; ночи 10, 11, 12 декабря); `t2 = 2026-12-10T22:30:00Z` (четверг 23:30, вечер кончился; ночи 11, 12, 13); `t3 = 2026-12-07T09:00:00Z` (понедельник 10:00; ближайший вечер опсерватории — пятница 11).
- «Покрывают ночь D» — снимки обоих источников со всеми точками окна D (как в существующих фикстурах `tests/views/test_forecast_page.py`).
- Тексты — sr (ћирилица) и en ровно как в таблицах §6; `sr-latn` — транслитерация, отдельно не проверяется, кроме e2e «три языка».

### Э1 «Правда прогноза»
| AC | Вход → результат | Кто | Слой |
|---|---|---|---|
| AC-1 | `GET /sr/prognoza/` при H, S, `t1`, данные покрывают 3 ночи → `h2#days-title` = «Наредне три ноћи» (en «The next three nights»); лид не меняется | qa-engineer | views |
| AC-2 | то же → карточка `data-date="2026-12-10"` имеет `data-session="false"`, содержит `p[data-testid="forecast-closed"]` «Опсерваторија је ове вечери затворена за јавност; процена важи само за небо.» (en «The observatory is closed to the public this evening; the estimate is for the sky only.») и не содержит `forecast-session`; карточка `2026-12-11` содержит `forecast-session` и не содержит `forecast-closed`; вердикт обычной ночи по-прежнему выводится (`verdict-badge` есть) | qa-engineer | views |
| AC-3 | то же, 1280 px, светлая и тёмная → у карточки вечера опсерватории рамка 2 px цвета вердикта; у обычной ночи рамка 1 px цвета `--border`; `forecast-session` — первый элемент после `.day-head` и содержит `use[href="#i-dome"]`; `forecast-closed` содержит `use[href="#i-dash"]`; оба значка `aria-hidden="true"` | e2e-qa | e2e |
| AC-4 | `forecast_pending(day, today)` при `today=2026-12-10`: `day` 10, 11, 12 → `"unavailable"`; 13, 14 → `"not_yet"`; `forecast_available_from(date(2026,12,13)) == date(2026,12,11)` | qa-engineer | unit |
| AC-5 | `/sr/prognoza/` при `t1`, снимки обоих источников есть, но ни одна ночь не покрыта (снимки от 2026-12-06 с точками только 6–9 декабря) → ровно один `p[data-testid="forecast-no-data"]` с `data-reason="unavailable"` «Прогноза тренутно није доступна.» (en «The forecast is not available right now.»), за ним `p[data-testid="phone-check"]` «Да ли посматрамо, питајте телефоном: 011 303-2133» со ссылкой `href="tel:+381113032133"` (en «Ask by phone whether we are observing: 011 303-2133»); на странице нет подстроки «три дана унапред» / «three days ahead» | qa-engineer | views |
| AC-6 | `/sr/prognoza/` при `t2`, данные покрывают 11 и 12, не 13 → две карточки и одна строка `forecast-no-data` `data-date="2026-12-13"` `data-reason="not_yet"`: «Недеља, 13. децембар 2026: прогноза стиже два дана раније (петак, 11. децембар).» (en «Sunday, 13 December 2026: the forecast arrives two days earlier (Friday, 11 December).»); `phone-check` нет | qa-engineer | views |
| AC-7 | `/sr/prognoza/` при `t1`, данные покрывают только 10-е → карточка 10-го и две строки `forecast-no-data` (`data-reason="unavailable"`, `data-date` 11 и 12): «Петак, 11. децембар 2026: прогноза тренутно није доступна.» (en «Friday, 11 December 2026: the forecast is not available right now.»), затем один `phone-check` | qa-engineer | views |
| AC-8 | `GET /sr/` при `t1`, снимков нет совсем → `visit-verdict` = «Прогноза за петак тренутно није доступна.» (en «The forecast for Friday is not available right now.»); значка вердикта нет | qa-engineer | views |
| AC-9 | `GET /sr/` при `t3`, данные покрывают 7–9 декабря → `visit-verdict` = «Прогноза за петак стиже два дана раније (среда, 9. децембар).» (en «The forecast for Friday arrives two days earlier (Wednesday, 9 December).») | qa-engineer | views |
| AC-10 | `GET /sr/` при `2026-12-11T15:00:00Z` (пятница 16:00), снимков нет → `visit-verdict` = «Прогноза за вечерас тренутно није доступна.» (en «The forecast for tonight is not available right now.») | qa-engineer | views |
| AC-11 | `evaluate` (таблица 6.2.2): облачность по окну M (источник максимума) и O (второй источник), оба покрывают, прочее «сухо, тихо, прозрачно»: (51, 5) → `partly_cloudy`, `other_cloud=5`, `other_source` = второй источник; (31, 30) → `partly_cloudy` с `other_cloud=30`; (31, 31) → `partly_cloudy`, `other_cloud=None`; (69, 31) → `other_cloud=None`; (70, 69) → `cloudy`, `other_cloud=69`; (70, 31) → `cloudy`, `other_cloud=31`; (88, 0) → `cloudy`, `other_cloud=0`; (30, 0) → `go` (причины облачности нет); покрывает один источник → `other_cloud=None`; код вердикта во всех строках — как до доработки | qa-engineer | unit |
| AC-12 | `reason_text(Reason("partly_cloudy", cloud=51, source="7Timer", other_cloud=5, other_source="Open-Meteo"))` в sr = «Делимично облачно: 51% неба (7Timer), 5% (Open-Meteo). Извори се не слажу; рачуна се већа вредност.», в en = «Partly cloudy: 51% cloud cover (7Timer), 5% (Open-Meteo). The sources disagree; the higher value counts.»; то же для `cloudy` — «Облачно: …» / «Overcast: …»; без `other_cloud` — прежние тексты; `NOT_YET` — «За ово вече још нема прогнозе.» / «There is no forecast for this evening yet.» | qa-engineer | unit |
| AC-13 | `record_forecasts` при расхождении полос пишет в `reasons` элемент с ключами `other_cloud`, `other_source`; `night_archive` показывает текст AC-12; запись без этих ключей (как до доработки) показывает прежний текст без ошибки | qa-engineer | integration |
| AC-14 | `/sr/prognoza/` при `t1`, на 11-е 7Timer даёт по окну 51 %, Open-Meteo 5 % → `li[data-reason="partly_cloudy"]` = текст AC-12 | qa-engineer | views |
| AC-15 | `/sr/prognoza/` при `t1`, снимок 7Timer получен 10 ч назад (устарел), Open-Meteo свежий → `p[data-testid="forecast-stale"]` имеет класс `stale-note`, содержит `use[href="#i-clock"]` и текст «Део прогнозе није ажуран; приказани су последњи примљени подаци.»; `li[data-testid="source-updated"][data-state="stale"]` содержит «(застарело)» (en «(out of date)»), свежий — не содержит; в блоке источников нет `#i-maybe` | qa-engineer | views |
| AC-16 | то же, 360 и 1280 px, обе темы → у `forecast-stale` и `mars-stale` `border-top-width` = 0; у `.source-updates li` и `.mars-updates li` псевдоэлемент `::before` имеет `content: none`; значки — `svg` внутри `li` | e2e-qa | e2e |
| AC-17 | `/sr/mars/` при устаревшем снимке марсохода → `p[data-testid="mars-stale"]` имеет класс `stale-note`, `use[href="#i-clock"]`, текст прежний («Снимци се већ неко време нису ажурирали.»); `li[data-testid="mars-updated"][data-state="stale"]` содержит «(застарело)» | qa-engineer | views |
| AC-18 | `/sr/nebo/?datum=1999-01-01` → `p[data-testid="sky-date-invalid"]` содержит `svg[aria-hidden="true"] use[href="#i-maybe"]`; e2e: у `.sky-notice::before` `content: none` | qa-engineer, e2e-qa | views, e2e |
| AC-19 | `/sr/prognoza/`, точка 7Timer seeing 6, прозрачность 3 → заголовок третьей колонки «Мирноћа ваздуха (seeing)» (en «Seeing»), ячейки «лоша (6)» и «добра (3)» (en «poor (6)», «good (3)»); `caption` sr «Мирноћа ваздуха (seeing) и прозрачност, на свака 3 сата (7Timer)»; sr-метки seeing: «одлична», «добра», «просечна», «лоша» | qa-engineer | views |
| AC-20 | `/sr/prognoza/` и `/sr/` без единого снимка → в `forecast-empty` есть `phone-check` из AC-5; при пустом `SiteSettings.phone` вместо него ссылка `phone-check` «Питајте нас да ли посматрамо» (en «Ask us whether we are observing») на `/sr/kontakt/` | qa-engineer | views |
| AC-21 | `/sr/mars/` и `/sr/` без снимков Марса → в `mars-empty` ссылка `a[data-testid="mars-empty-next"]` «Погледајте небо над Београдом вечерас» (en «See tonight's sky over Belgrade») на `/sr/nebo/` | qa-engineer | views |
| AC-22 | `/sr/prognoza/`, 1280 px → ширина `.verdict-reasons`, `.forecast-sky`, `forecast-session`, `forecast-closed`, `forecast-window` в карточке не больше ширины `.page-head .lead` (+1 px); таблицы — во всю карточку, как раньше | e2e-qa | e2e |
| AC-23 | `/sr/prognoza/` и блок `forecast-verdict` на `/sr/` и `/en/` в состояниях AC-1, AC-5, AC-6 → видимый текст вне `td`/`th` таблиц не содержит « — » (пробел, U+2014, пробел) | e2e-qa | e2e |
| AC-24 | `forecast_overview(t1)` при данных AC-7: `days[0].pending == ""`, `days[1].pending == days[2].pending == "unavailable"`, `pending_label` — тексты AC-7; `all_unavailable is False`; при данных AC-5 — `all_unavailable is True` | qa-engineer | unit (БД — integration) |
| AC-25 | `/sr/prognoza/` при `t3`, часы H, но `weekdays=[6]` (следующий вечер опсерватории — суббота 12-го — вне показанных ночей 7–9) → `forecast-next-session` = «Следеће јавно посматрање на опсерваторији: субота, 12. децембар 2026. Прогноза за њега стиже два дана раније (четвртак, 10. децембар).» (en «Next public observing at the observatory: Saturday, 12 December 2026. Its forecast arrives two days earlier (Thursday, 10 December).») | qa-engineer | views |
| AC-26 | состояния AC-1, AC-5, AC-6, AC-15 на `/prognoza/` и `/`: axe без нарушений, 360 px без горизонтальной прокрутки, 3 языка × 2 темы | e2e-qa | e2e |
| AC-27 | e2e «без внешних запросов» на `/prognoza/`, `/`, `/mars/`, `/nebo/` зелёные | e2e-qa | e2e |

### Э2 «Путь посетителя»
| AC | Вход → результат | Кто | Слой |
|---|---|---|---|
| AC-28 | опубликованное событие `kind="observation"`, начало 2026-12-11 19:00Z, `price_rsd=None`; цены: `observatory` 400 «по особи» с примечанием «Цена није потврђена — проверите телефоном.», `observatory` 0 → `GET` карточки при `t1`: строка `dt` «Улаз» (en «Admission»), `dd[data-testid="event-price"][data-source="price-list"]` = «400 дин.» + `span.note` с примечанием; при `price_rsd=0` — прежняя строка «Цена» «бесплатно» (`data-source="event"`); событие другого типа с `price_rsd=None` — строки нет; JSON-LD `offers` — только из `Event.price_rsd` (как сейчас) | qa-engineer | views |
| AC-29 | то же событие → строка `dt` «Телефон» с `a[data-testid="event-phone"]` `href="tel:+381113032133"` «011 303-2133»; `a[data-testid="event-directions"]` «Адреса и контакт» (en «Address and contact») на `/sr/kontakt/`; при заполненном `SiteSettings.directions` — «Како доћи» на `/sr/kontakt/#directions`; у прошедшего и отменённого события-наблюдения обеих строк нет | qa-engineer | views |
| AC-30 | событие AC-28 при `t1`, данные покрывают 11-е → `section[data-testid="event-forecast"]` с `h2` «Прогноза за ово вече» (en «Forecast for this evening»), `verdict-badge` с тем же `state`, что карточка 2026-12-11 на `/sr/prognoza/`, `forecast-window` и причины; ссылка `event-forecast-link` «Детаљна прогноза» на `/sr/prognoza/` | qa-engineer | views |
| AC-31 | наблюдение 2026-12-19 при `t1` → в `event-forecast` нет значка, `p[data-testid="event-forecast-note"]` = «Прогноза за суботу стиже два дана раније (четвртак, 17. децембар).»; событие AC-28 без снимков → «Прогноза за петак тренутно није доступна.»; у событий другого типа, прошедших и отменённых — `event-forecast` нет | qa-engineer | views |
| AC-32 | отменённое событие (будущее и прошедшее) → `div.state[data-testid="event-cancelled-state"]` со значком `#i-no` и текстом «Отказано. Овај догађај је отказан. Погледајте предстојеће догађаје.» (ссылка на `/sr/dogadjaji/`; en «Cancelled. This event has been cancelled. See the upcoming events.»); `event-held` нет; кнопок календаря и «Пријава» нет (как раньше) | qa-engineer | views |
| AC-33 | `GET /sr/` при S → в `visit-answer`: `p.sub` = «Време и цене проверите телефоном пре доласка» без ссылки внутри; `div.btn-row` с `a.btn[data-testid="visit-call"]` `href="tel:+381113032133"` «Позовите: 011 303-2133» (en «Call us: 011 303-2133») и `a.btn.secondary[data-testid="visit-directions"]` «Адреса и контакт» → `/sr/kontakt/`; при `directions` — «Како доћи» → `/sr/kontakt/#directions`; при пустом телефоне `visit-call` нет, `visit-directions` — `a.btn` без `secondary` | qa-engineer | views |
| AC-34 | `/sr/`, 360 px → `visit-call` и `visit-directions` во всю ширину карточки, высота ≥ 44 px; в `p.sub` нет элементов с `min-height` 44 px | e2e-qa | e2e |
| AC-35 | миграция `core.0006_sitesettings_directions` обратима (вперёд → назад → вперёд); поля `directions_sr`, `directions_en` в форме `SiteSettings` админки (вкладки языков) | qa-engineer | integration |
| AC-36 | `/sr/kontakt/` при `directions_sr="Аутобус 31 до Калемегдана.\n\n<b>Улаз</b> из парка."` → `section#directions[data-testid="contact-directions"]` с `h2` «Како доћи» и двумя абзацами; `<b>` выведен текстом (экранирование); при пустом поле секции нет | qa-engineer | views |
| AC-37 | `/sr/` при цене обсерватории 400 → `dd` факта обсерватории содержит `span.fact-price` с текстом, начинающимся с U+00A0, «· 400 дин.»; e2e 360 px: высота `span.fact-price` — одна строка | qa-engineer, e2e-qa | views, e2e |
| AC-38 | шапка: при 720, 1000, 1280 px `span[data-testid="brand-name"]` с `society_name` видим; при 360 — не видим, но доступное имя `a.brand` содержит `society_name`; при 720 px на `sr`, `sr-latn`, `en` нет горизонтальной прокрутки и шапка не переносит инструменты ниже бренда | e2e-qa | e2e |
| AC-39 | страница события и архива, 360 px → `li[aria-current="page"]` крошек не видим, видна ссылка «Догађаји»; при 720 px и шире — оба пункта видимы | e2e-qa | e2e |
| AC-40 | `/sr/dogadjaji/` с событиями → перед `ul.event-list` видимый `h2` «Предстојећи догађаји»; `/sr/dogadjaji/arhiva/` → перед списком `h2.visually-hidden` «Списак догађаја» (en «List of events»); e2e: axe `heading-order` без нарушений на обеих | qa-engineer, e2e-qa | views, e2e |
| AC-41 | `/sr/prognoza/`, `/sr/nebo/`, `/sr/mars/` при H, S, `t1` → последняя `section` внутри `main` — `section[data-testid="next-visit"]` с `h2` «Дођите на посматрање» (en «Come observing»), `p[data-testid="next-visit-when"]` «Следеће јавно посматрање: петак, 11. децембар, од 20:00» (en «Next public observing: Friday, 11 December, from 20:00»; при вечере сегодня — «Вечерас посматрамо од 20:00»), `p[data-testid="next-visit-verdict"]` (значок + «за петак» или текст AC-8/AC-9), `a.btn[data-testid="next-visit-directions"]` (правило AC-33); ссылка `next-visit-forecast` «Детаљна прогноза» — на `/nebo/` и `/mars/`, на `/prognoza/` её нет; без часов обсерватории секции нет; на главной секции нет | qa-engineer | views |
| AC-42 | AC-41 и AC-28…AC-33 в браузере: axe, 360 px, 3 языка × 2 темы, кнопки ≥ 44 px | e2e-qa | e2e |
| AC-43 | волонтёр «Управа» заполняет «Како доћи» в настройках сайта (админка, вкладка SR) → на `/sr/kontakt/` секция `contact-directions`, кнопка главной — «Како доћи» | e2e-qa | e2e |
| AC-44 | `security-reviewer`: `directions` выводится только через автоэкранирование и `linebreaks`; `404`/`500` не раскрывают трассировку | security-reviewer | ревью |

### Э3 «Вид и полировка»
| AC | Вход → результат | Кто | Слой |
|---|---|---|---|
| AC-45 | `/sr/` с тремя `Telescope` → `home-telescopes` содержит один `p.scopes-line`: имена в `span[data-testid="home-telescope"]` через «, » в порядке страницы телескопов; `use[href="#i-scope"]` в секции не больше одного; ссылка «Телескопи» осталась | qa-engineer | views |
| AC-46 | `/sr/` при S и цене `membership` → `a.btn[data-testid="membership-ask"]` `href="tel:+381113032133"` «Питајте нас: 011 303-2133»; отдельная `a[data-testid="membership-email"]` `href="mailto:adrb@adrb.org"` «Пишите нам: adrb@adrb.org» (en «Write to us: adrb@adrb.org»); в тексте `membership-ask` нет `@`; без почты — `membership-email` нет | qa-engineer | views |
| AC-47 | `/sr/`, 1280 px → в `.member` действия (`membership-ask`, `membership-email`, «Све цене») стоят справа от цены и примечаний (две колонки); 360 px — одна колонка, кнопка во всю ширину | e2e-qa | e2e |
| AC-48 | `split_common_notes(groups)`: примечание (после `strip`), встречающееся у ≥ 2 строк среди всех групп, выносится в общий список (в порядке первого появления) и убирается из строк; единичные примечания остаются в строках; пустые не учитываются; групп нет → `([], ())` | qa-engineer | unit |
| AC-49 | `/sr/cene/` с `content/prices.json` → над первой таблицей ровно один `div[data-testid="prices-common-note"]` с «Цена није потврђена — проверите телефоном.»; ни одна строка таблиц этого примечания не содержит; примечание планетария про резервации осталось в своей строке; заголовок первой колонки «Услуга» (en «Item»); после правки в админке, когда примечание осталось у одной строки, плашки нет, а примечание — в строке | qa-engineer | views |
| AC-50 | `/sr/cene/`, 1280 px → ширина `table.price-table` ≤ 46rem (828 px при 18 px) | e2e-qa | e2e |
| AC-51 | `/sr/nebo/?datum=2026-12-10` при `SkyTonight` с `astronomical_dusk=2026-12-10T16:12Z`, `astronomical_dawn=2026-12-11T04:43Z` → в `sky-twilight` первым идёт `p[data-testid="sky-darkness-summary"]` «Потпуни мрак од 17:12 до 05:43.» (en «Full darkness from 17:12 to 05:43.»); таблицы вечера и утра — внутри `details[data-testid="sky-twilight-details"]` (закрыт по умолчанию) с `summary` «Сви тренуци сумрака» (en «All twilight times»); без `astronomical_dusk` или `astronomical_dawn` — «Ове ноћи нема потпуног мрака.» (en «There is no full darkness this night.») | qa-engineer | views |
| AC-52 | `/sr/mars/` → ссылка `mars-photo-link` «Подаци о снимку у Mars API» (en «Photo details in Mars API»); под лидом `p.note[data-testid="mars-sol-note"]` «Сол је дан на Марсу; солови се броје од слетања ровера.» (en «A sol is a day on Mars; sols are counted from the rover's landing.») | qa-engineer | views |
| AC-53 | `/sr/mars/`, 1280 px: марсоход с 4 кадрами → 2 колонки (2 + 2); с 1 кадром → одна колонка шириной ≤ 48rem; с 3, 6 … — 3 колонки; `ul.mars-photos` имеет `data-count`; `credit` видим у каждого кадра | e2e-qa | e2e |
| AC-54 | `/sr/`, 360 px → в `mars-strip` у компактных кадров видны ровер · сол, дата и `mars-photo-credit`; `mars-photo-camera` скрыт; с 720 px — виден | e2e-qa | e2e |
| AC-55 | `GET /sr/nema-takve-stranice/` (DEBUG=False) → 404, `div[data-testid="page-404"]`, `h1` «Страница није пронађена» (en «Page not found»), абзац «Адреса је можда промењена или страница више не постоји.» (en «The address may have changed or the page no longer exists.»), ссылки `not-found-home` («Почетна»), `not-found-events` («Догађаји»), `not-found-forecast` («Прогноза за посматрање»); шапка и подвал сайта есть | qa-engineer | views |
| AC-56 | `django.views.defaults.server_error` под `translation.override("sr")` и `("en")` → 500, `main[data-testid="page-500"]`, `h1` «Грешка на сајту» (en «Something went wrong on the site»), «Покушајте поново за неколико минута.» (en «Please try again in a few minutes.»), ссылка на `/` «Почетна»/«Home»; ноль запросов к БД при рендере | qa-engineer | views |
| AC-57 | 404 на трёх языках, обе темы, 360 px: axe без нарушений, без горизонтальной прокрутки | e2e-qa | e2e |
| AC-58 | `/sr/blog/` с тегами → вычисленные `font-weight`, `color`, `border` ссылок `.tag-list a` и `.blog-filter a` (не текущей) совпадают; `rss-link` в DOM идёт после `ul.post-list` и пагинации | e2e-qa | e2e |
| AC-59 | `/sr/o-drustvu/` с `content/founders.json` → ни один `h2` не равен «О друштву»; `history-section` по-прежнему 4, первая — с `aria-label` «О друштву»; в `people-presidents` карточки `person-card` с классом `person-card--compact`, биография — внутри `details[data-testid="person-bio-details"]` («Биографија» / «Biography»); у основателей биография видна сразу | qa-engineer | views |
| AC-60 | 1280 px: координаты `x` и ширины всех пунктов `nav-desktop` на `/sr/` и `/sr/prognoza/` совпадают (±0,5 px); у текущего пункта `font-weight` равен остальным, полоса `inset 0 -3px 0` есть | e2e-qa | e2e |
| AC-61 | `/sr/` в тёмной теме → у `svg.skyline path.skyline-edge` вычисленный `stroke` = цвет `--border` тёмной темы (`rgb(107, 85, 90)`); в светлой — `display: none` | e2e-qa | e2e |
| AC-62 | `/sr/` → в `sky-tonight` нет `svg.sky-icon` и `#i-saturn` | qa-engineer | views |
| AC-63 | `/sr/nebo/` с ночью → `sky-date-form` в DOM после `sky-planets` и до `sky-note`; без ночи — после `sky-empty`; `sky-date-invalid` — по-прежнему над содержимым | qa-engineer | views |
| AC-64 | `/sr/` при ближайшем событии → `visit-nearest` = «Најближе: <название> (4. децембар)» / при идущем «Најближе: <название> (у току, крај: 4. децембар)» (en «Nearest: <title> (4 December)», «Nearest: <title> (ongoing, ends 4 December)»); подпись `first-visit-photo-slot` «Фотографија по одобрењу Друштва» (en «Photo with the society's permission») | qa-engineer | views |
| AC-65 | `/sr/`, `/en/`, `/sr/prognoza/` → видимый текст вне `td`/`th` не содержит « — », кроме текстов из данных (названия, примечания цен и часов, тексты событий) | e2e-qa | e2e |
| AC-66 | `content/demo/events.json`: у каждого события `title_sr` содержит «(пример)», `summary_sr` начинается «Датум и програм нису потврђени.» и не содержит «Пример за демонстрацију», `summary_en` — «The date and programme are not confirmed.»; `description_*` не меняются | qa-engineer | unit |
| AC-67 | все изменённые страницы Э3: axe, 360 px, 3 языка × 2 темы, «без внешних запросов» | e2e-qa | e2e |
| AC-68 | `design/README.md` и `DESIGN.md` описывают вёрстку Э1–Э3 (§7, пачки D) и не расходятся между собой | reviewer | ревью |

## 3. Решения
| # | Вопрос | Варианты | Рекомендация | Почему |
|---|---|---|---|---|
| Р-1 | F1: как согласовать «три ночи», «Данас нема посматрања» и вердикт четверга | А — заголовок «Наредне три ноћи», у обычной ночи строка «затворена», рамка обычной ночи 1 px `--border`, у вечера опсерватории 2 px цвета вердикта и значок купола; Б — то же + другие подписи вердикта у обычной ночи; В — убрать вердикт у обычных ночей | **А** (Б — вопрос 1, В — против решения владельца Р3) | укладывается в «все 3 ночи»: оценка остаётся, но не выглядит обещанием наблюдения |
| Р-2 | F2: как отличить «рано» от «нет данных» | по свежести `SourceStatus`; по горизонту снимков; по календарю `D ≤ today + FORECAST_LEAD_DAYS` | **по календарю** (6.2.1) | детерминировано, не зависит от причуд горизонта (7Timer от `init`, Open-Meteo по суткам UTC), согласовано с `next_session_note`; летнее окно за 23:00 UTC третьих суток честно даёт «недоступна» |
| Р-3 | F3: как объяснить расхождение | новая причина; поля в существующей причине; только сноска | **поля `other_cloud`, `other_source` в `Reason`** (коды не меняются) | архив и тесты кодов не ломаются; JSON без миграции; вердикт не меняется |
| Р-4 | F4/F13/F31: вид «устарело» | рамка `--maybe` + `#i-maybe` (сейчас); строка без рамки + `#i-clock` + слово | **строка `.stale-note` + `#i-clock` + «(застарело)»** | `#i-maybe` занят вердиктом; рамка третья подряд; слово озвучивается |
| Р-5 | F7: окно прогноза ночи события | окно события; вечернее окно опсерватории (как на странице прогноза) | **окно страницы прогноза** (`night_forecast`) | один вердикт на ночь во всех местах; события-наблюдения идут в часы опсерватории |
| Р-6 | F8: «как дойти» | кнопка без изменений; новое поле `SiteSettings.directions` (переводимое) и честное имя кнопки | **поле + «Адреса и контакт», пока поле пусто** | текст даёт общество (вопрос 11 `CONTENT.md`); волонтёр «Управы» вносит его без разработчика |
| Р-7 | F10: телефон в карточке-ответе | только < 720 px; на всех ширинах | **кнопка на всех ширинах**, строка-напоминание остаётся текстом | одна разметка, без медиазапросов для содержимого; решение 2026-12-02 о постоянной строке сохраняется |
| Р-8 | F16: «Цена није потврђена» ×4 | поле `PriceItem.is_confirmed` (миграция); правка данных; вынос повторяющегося примечания | **вынос примечания, встречающегося ≥ 2 раз** | без миграции и правки данных; волонтёр убирает примечание из строк — плашка исчезает сама |
| Р-9 | F23: дубль h1/h2 и председники | переименовать раздел в данных; скрыть `h2`, равный `h1`; председники компактно | **скрыть `h2` = `h1` (с `aria-label`) + председники компактно с биографией в `<details>`** | без выдуманных заголовков и правки данных; переносы лиц по ролям — модель этапа 2 |
| Р-10 | F14: длина главной | убрать телескопы; объединить небо и Марс; приглашение в конце; телескопы одной строкой | **телескопы одной строкой**; остальное — вопрос 3 | состав и порядок главной зафиксированы `design/README.md` с «ок» владельца |
| Р-11 | F26: герой в тёмной теме | поднять тон `--hero`; контур силуэта `--border` | **контур** (тон — вопрос 4) | не трогает записанное решение п. 7; граница видна (2,49:1 против 1,16:1) |
| Р-12 | F20: тёмные кадры | анализ яркости при скачивании (поле, миграция); скрытие волонтёром (`is_hidden`, есть) | **скрытие волонтёром** + сетка без дыр | инструкция §10 уже описывает «сасвим црн» кадр; анализ — вопрос 6 |
| Р-13 | F21: 500 без БД | `500.html` наследует `base.html`; отдельный файл без контекст-процессоров | **отдельный файл** | при 500 БД может быть недоступна; `server_error` рендерит без контекста |
| Р-14 | F36: какие тире менять | все «—» на страницах; только строки gettext | **только строки gettext** (6.8); данные и «—» как «нет значения» в таблицах остаются | данные — зона общества и волонтёров |
| Р-15 | F17: термин | «Seeing»; «Мирноћа ваздуха (seeing)» | **«Мирноћа ваздуха (seeing)»**, метки seeing в sr — женского рода | так предложила критика; термин — вопрос 9 к обществу |
| Р-16 | F28: крошки на 360 | скрыть целиком; только родитель | **только родитель** | путь назад остаётся, дубль `h1` исчезает |
| Р-17 | Нужен ли макет `designer` | макет до вёрстки; только синхронизация документов | **только документы** (параллельно с вёрсткой) | новых компонентов направления нет; классы, тексты и размеры заданы здесь |

## 4. Изменения контрактов
Нет (`docs/MARS-API.md` не меняется).

## 5. ADR
Не нужны. Единственная правка модели — добавочное необязательное переводимое поле `SiteSettings.directions` с обратимой миграцией: откат — одна миграция, архитектуру и развёртывание не меняет. Новых зависимостей, сервисов, внешних запросов нет. После «ок» architect обновит `ARCHITECTURE.md` §4 («Настройки») — поле `directions`.

## 6. Модель данных, правила и поток
### 6.1. Модель (Э2)
`core.SiteSettings.directions` — `TextField(_("How to get there"), blank=True, help_text=_("Directions to the observatory: plain text; separate paragraphs with an empty line."))`; переводимое (`apps/core/translation.py`: `fields = ("society_name", "address", "directions")`) → `directions_sr`, `directions_en`; миграция `apps/core/migrations/0006_sitesettings_directions.py` (обратима, `AddField` ×3). Админка `SiteSettings` — поле в той же группе, что адрес. Вывод — только `{{ site_settings.directions|linebreaks }}` (автоэкранирование). Права групп не меняются (`sitesettings.change` у «Управы» уже есть).

Других изменений моделей и миграций нет. `ForecastRecord.reasons` (JSON) получает необязательные ключи `other_cloud`, `other_source` — без миграции.

### 6.2. Правила прогноза (Э1)
**6.2.1. Ночь без прогноза.** `T` — дата `now` в Белграде, `D` — ночь, `LEAD = FORECAST_LEAD_DAYS = 2`.
| Условие (для ночи с `state == "no_data"` или без снимков) | `pending` | Текст (6.8) |
|---|---|---|
| `D − LEAD > T` (то есть `D ≥ T + 3`) | `not_yet` | P1 / P3 |
| `D ≤ T + LEAD` | `unavailable` | P2 / P4 / P5 |
Граничные: `D = T+2` → `unavailable`; `D = T+3` → `not_yet`, «первый день» = `D − 2`. Для ночи с вердиктом `pending = ""`.

Вывод на `/prognoza/` и в блоке главной (`_forecast_days.html`): карточки — для ночей с вердиктом (как сейчас); если **все** показанные ночи `unavailable` (`ForecastOverview.all_unavailable`) — одна строка «Прогноза тренутно није доступна.» + `phone-check`; иначе — по строке `forecast-no-data` на каждую ночь без прогноза в порядке дат (`pending_label`), и один `phone-check` после строк, если среди них есть `unavailable`. Порядок: карточки, строки, `phone-check`, `forecast-next-session`.

Ответ на главной (`VisitAnswer`): при отсутствии вердикта на `opening.date` — `forecast_note`: `opening.is_today` → P5; иначе `pending == "not_yet"` → P3, `unavailable` → P4 (`day` — винительный падеж дня недели, как «за петак»).

**6.2.2. Расхождение источников (F3).** Полосы облачности: `clear` ≤ 30; `partly` 31–69; `cloudy` ≥ 70 (по `GO_CLOUD_MAX = 30`, `CLOUDY_MIN = 70`). Если окно покрывают оба источника, M — источник максимума (при равенстве — Open-Meteo, как сейчас), O — второй, и `band(O.cloud) ≠ band(M.cloud)`, то причина облачности (`cloudy` или `partly_cloudy`) получает `other_cloud = O.cloud`, `other_source = O.name`. Код вердикта, состав и порядок причин не меняются. Таблица — AC-11.

**6.2.3. Обычная ночь (F1).** Вердикт считается как сейчас (Р3). Отличия вывода: `forecast-closed` вместо `forecast-session`; рамка карточки 1 px `--border` вместо 2 px цвета вердикта.

### 6.3. Событие-наблюдение (Э2)
Только `kind == "observation"`, `status == "published"`, `now < ends_at`:
- **Цена:** если `price_rsd is None` — `observation_price(day)` = первая по `order, pk` действующая на `day` (`is_active_on`) `PriceItem` категории `observatory` с `price_rsd > 0`; строка «Улаз», сумма `format_rsd`, примечание — `note`. Нет такой цены — строки нет. `price_rsd` задан — прежняя строка «Цена».
- **Телефон и путь:** строка «Телефон» (`tel:`), если `SiteSettings.phone`; ссылка `event-directions` (правило Р-6).
- **Прогноз:** `D` — дата `starts_at` в Белграде; `day = night_forecast(D, now)`; вердикт есть → значок, окно, причины, ссылка; иначе — `note` по 6.2.1 (P3/P4 с винительным днём `D`).
Отменённое (`status == "cancelled"`, любое время) — блок `event-cancelled-state`; прошедшее неотменённое — прежний `event-held`.

### 6.4. Цены (Э3)
`split_common_notes` — AC-48; применяется только в теге `price_list` (страница «Цене»); главная, «Први пут», членство не меняются.

### 6.5. Поток данных
Всё — чтение БД при запросе; новых команд, источников и запросов наружу нет. Время — параметр `now` (`timezone.now()` только во view и тегах).

### 6.6. Общие имена (стык ролей)
**Python (backend-dev ↔ qa-engineer):**
| Где | Имя | Что |
|---|---|---|
| `apps/sky/services.py` | `PENDING_NOT_YET = "not_yet"`, `PENDING_UNAVAILABLE = "unavailable"`; `forecast_pending(day: date, today: date) -> str`; `forecast_available_from(day: date) -> date` | 6.2.1 |
| | `DayForecast.pending: str = ""`, `DayForecast.pending_label: str = ""` | для `no_data` |
| | `ForecastOverview.all_unavailable: bool = False` | 6.2.1 |
| | `night_forecast(day: date, now: datetime) -> DayForecast \| None` | новый обязательный `now`; `pending` заполнен; None — только без снимков |
| | `_next_session_note` — текст N1 | |
| | `_reason_data` пишет `other_cloud`, `other_source` | |
| `apps/sky/verdict.py` | `Reason.other_cloud: int \| None = None`, `Reason.other_source: str \| None = None`; `cloud_band(cloud: int) -> str` (`"clear"`, `"partly"`, `"cloudy"`) | 6.2.2 |
| `apps/sky/formatting.py` | `pending_night_text(night: date, pending: str) -> str` (P1/P2); `pending_for_text(day_for: str, pending: str, first: date \| None) -> str` (P3/P4); `pending_tonight_text() -> str` (P5); тексты причин R1/R2, `NOT_YET` | |
| `apps/sky/archive.py` | `_reasons` читает `other_cloud`, `other_source` через `.get` | |
| `apps/sky/templatetags/sky_tags.py` | `forecast_block` — `takes_context=True`, отдаёт `site_settings` | для `phone-check` |
| `apps/society/services.py` | `weekday_accusative(day: date) -> str` (публичная обёртка `_WEEKDAY_ACCUSATIVE`) (Э1); `observation_price(day: date) -> PriceRow \| None` (Э2); `split_common_notes(groups: Sequence[PriceGroup]) -> tuple[list[PriceGroup], tuple[str, ...]]` (Э3) | |
| `apps/core/visit.py` | `VisitAnswer.forecast_note: str = ""`, `VisitAnswer.forecast_pending: str = ""` (Э1); `EventForecast(day: DayForecast \| None, note: str)`, `event_forecast(event: Event, now: datetime) -> EventForecast \| None` (Э2) | |
| `apps/core/templatetags/core_tags.py` | `visit_answer` отдаёт ещё `directions_url`, `has_directions` (Э2); новый тег `next_visit_invite(context, show_forecast_link: bool = True)` → `components/next_visit.html`, контекст: `answer`, `phone`, `phone_href`, `contact_url`, `directions_url`, `has_directions`, `forecast_url`, `show_forecast_link` (Э2) | `directions_url = contact_url + "#directions"` при непустом `directions`, иначе `contact_url` |
| `apps/events/views.py` | контекст `event_detail`: `observation_price`, `event_forecast`, `contact_url`, `directions_url`, `has_directions` (Э2) | |
| `apps/society/templatetags/society_tags.py` | `price_list` отдаёт `price_groups` (уже без общих примечаний) и `price_common_notes` (Э3) | |
| `apps/sky/tonight.py` | `NightView.darkness_summary: str = ""` (Э3) | AC-51 |
| `apps/core/models.py` | `SiteSettings.directions` (Э2) | 6.1 |

**Шаблоны и CSS (frontend-dev ↔ e2e-qa):** новые компоненты `templates/components/stale_note.html` (параметры `text`, `testid`), `templates/components/phone_check.html` (читает `site_settings`, ссылка на `society:contact`), `templates/components/next_visit.html`; новые страницы `templates/404.html`, `templates/500.html`. Классы: `.stale-note`, `.phone-check`, `.forecast-closed`, `.forecast-day-session` (рамка 2 px), `.fact-price`, `.brand-name`, `.next-visit`, `.event-forecast`, `.scopes-line`, `.price-notice`, `.person-card--compact`, `.skyline-edge`, `.state-word`. `data-testid` новые: `forecast-closed`, `phone-check`, `mars-empty-next`, `event-phone`, `event-directions`, `event-forecast`, `event-forecast-link`, `event-forecast-note`, `event-cancelled-state`, `visit-call`, `visit-directions`, `contact-directions`, `brand-name`, `next-visit`, `next-visit-when`, `next-visit-verdict`, `next-visit-directions`, `next-visit-forecast`, `membership-email`, `prices-common-note`, `sky-darkness-summary`, `sky-twilight-details`, `mars-sol-note`, `person-bio-details`, `page-404`, `not-found-home`, `not-found-events`, `not-found-forecast`, `page-500`. Атрибуты: `forecast-no-data[data-date][data-reason]`, `event-price[data-source="event"|"price-list"]`, `ul.mars-photos[data-count]`. Прежние testid сохраняются (`forecast-stale`, `mars-stale`, `forecast-no-data`, `membership-ask`, `home-telescope`, `rss-link` …).

### 6.7. Вёрстка (обязательные детали)
- **Э1.** `.stale-note`: `display:flex; gap: var(--s2); align-items:flex-start; margin:0 0 var(--s3); font-weight:700`, без рамки и фона; значок `#i-clock` цвета `--maybe` (на `--bg`/`--surface`). Списки свежести: `li` = `svg.i` (`#i-ok` fresh / `#i-clock` stale / `#i-dash` missing, `aria-hidden`) + текст + у stale `span.state-word` «(застарело)»; правила `li::before` удаляются. `.sky-notice` — рамка остаётся, ⚠ из CSS заменён на `svg` `#i-maybe`. Карточка дня: `.forecast-day` — рамка 1 px `--border`; `.forecast-day-session` — 2 px цвета вердикта (`data-verdict`); `no_session` — как сейчас. `forecast-session` — первым после `.day-head`, `svg #i-dome` + текст 700; `forecast-closed` — `svg #i-dash` + текст `--muted` 400. Мера: `.verdict-reasons, .forecast-sky, .forecast-session, .forecast-closed, .forecast-window { max-width: 42em }` — не шире лида (AC-22). Таблица 7Timer: ячейка «{{ label }} ({{ code }})».
- **Э2.** Карточка-ответ: `p.today`, `p.next-line`, `dl.facts`, `p.sub` (текст 0,9 rem, без ссылки), `div.btn-row` (`visit-call` `.btn`, `visit-directions` `.btn.secondary`; на 360 px — колонкой во всю ширину). `dd` фактов: `{{ days }}, {{ time }}<span class="fact-price">&nbsp;· {{ price }}</span>`, `.fact-price{white-space:nowrap}`. Шапка: `span.brand-name` — `visually-hidden` до 720 px; с 720 px — блок справа от «АДРБ» (имя 0,85 rem `--text` над «од 1934.»). Крошки: до 720 px `li[aria-current="page"]{display:none}`. События: `h2` перед списком; блок `event-forecast` — `.card` с рамкой 1 px, внутри `verdict_badge`; `event-cancelled-state` — как `event-held`, значок `#i-no`. `next-visit` — `section.block`, `.card` с `h2`, строками и кнопкой; не на главной.
- **Э3.** Телескопы — одна строка `p.scopes-line` (значок `#i-scope` один, перед строкой). `.member` с 720 px — `grid-template-columns: 1fr auto`; почта — `a.link`. `.price-notice` — плашка без значка (`#i-maybe` занят вердиктом), рамка 2 px штриховая `--muted`, фон `--surface`, текст `--text` (как `.empty`), по абзацу на примечание; `table.price-table{max-width:46rem}`. Мера `.page-head .lead` не меняется. Небо: итог над `details`; форма даты — в конце (до `.sky-about`). Марс: `ul.mars-photos[data-count="4"]` → 2 колонки с 960 px, `[data-count="1"]` → 1 колонка `max-width:48rem`; `.mars-photo--compact .mars-photo-camera{display:none}` до 720 px. Блог: `.tag-list a` — те же правила, что `.event-filter a`; RSS после списка в `p.link-row`. Меню: `.nav-desktop a[aria-current="page"]{font-weight:inherit;color:var(--pri)}` + прежняя полоса. Силуэт: в `components/_skyline.html` второй путь `path.skyline-edge` — тот же контур без нижних отрезков, `fill:none`; в тёмной теме `stroke: var(--border); stroke-width:1px; vector-effect: non-scaling-stroke`, в светлой `display:none`. Главная: `svg.sky-icon` удалён (и правило CSS). 404 — `base.html`, `.page-head` + `ul.link-row` (ссылки ≥ 44 px). 500 — самостоятельный HTML: `{% load static i18n %}`, `<html lang="{{ LANGUAGE_CODE }}">` через `get_current_language`, `main.css`, без шапки, подвала, `site_settings`, `{% url %}`; ссылка `href="/"`.

### 6.8. Тексты (msgid en → sr)
Новые и изменённые строки gettext. «Удалить» — msgid больше не используется (`makemessages` пометит устаревшим).
| Код | en (msgid) | sr | Этап |
|---|---|---|---|
| H1 | The next three nights | Наредне три ноћи | Э1 (вместо «Nearest observing evenings») |
| C1 | The observatory is closed to the public this evening; the estimate is for the sky only. | Опсерваторија је ове вечери затворена за јавност; процена важи само за небо. | Э1 |
| P1 | %(night)s: the forecast arrives two days earlier (%(first)s). | %(night)s: прогноза стиже два дана раније (%(first)s). | Э1 |
| P2 | %(night)s: the forecast is not available right now. | %(night)s: прогноза тренутно није доступна. | Э1 |
| P3 | The forecast for %(day)s arrives two days earlier (%(first)s). | Прогноза за %(day)s стиже два дана раније (%(first)s). | Э1 |
| P4 | The forecast for %(day)s is not available right now. | Прогноза за %(day)s тренутно није доступна. | Э1 |
| P5 | The forecast for tonight is not available right now. | Прогноза за вечерас тренутно није доступна. | Э1 |
| — | The forecast is not available right now. | Прогноза тренутно није доступна. | есть |
| N1 | Next public observing at the observatory: %(day)s. Its forecast arrives two days earlier (%(first)s). | Следеће јавно посматрање на опсерваторији: %(day)s. Прогноза за њега стиже два дана раније (%(first)s). | Э1 (вместо прежнего с «—») |
| PH1 | Ask by phone whether we are observing: <a href="%(href)s">%(phone)s</a> (blocktranslate) | Да ли посматрамо, питајте телефоном: <a …>%(phone)s</a> | Э1 |
| PH2 | Ask us whether we are observing | Питајте нас да ли посматрамо | Э1 |
| R1 | Partly cloudy: %(cloud)s%% cloud cover (%(source)s), %(other_cloud)s%% (%(other_source)s). The sources disagree; the higher value counts. | Делимично облачно: %(cloud)s%% неба (%(source)s), %(other_cloud)s%% (%(other_source)s). Извори се не слажу; рачуна се већа вредност. | Э1 |
| R2 | Overcast: %(cloud)s%% cloud cover (%(source)s), %(other_cloud)s%% (%(other_source)s). The sources disagree; the higher value counts. | Облачно: %(cloud)s%% неба (%(source)s), %(other_cloud)s%% (%(other_source)s). Извори се не слажу; рачуна се већа вредност. | Э1 |
| R3 | There is no forecast for this evening yet. | За ово вече још нема прогнозе. | Э1 (вместо «…about three days ahead.») |
| S1 | out of date (pgettext «freshness») | застарело | Э1 |
| M1 | See tonight's sky over Belgrade | Погледајте небо над Београдом вечерас | Э1 |
| T1 | Seeing (msgid прежний) | Мирноћа ваздуха (seeing) | Э1 (msgstr) |
| T2 | Seeing and transparency, every 3 hours (7Timer) (прежний) | Мирноћа ваздуха (seeing) и прозрачност, на свака 3 сата (7Timer) | Э1 (msgstr) |
| T3 | Seeing: 1–2 excellent, 3–4 good, 5 average, 6–8 poor. (прежний) | Мирноћа ваздуха: 1–2 одлична, 3–4 добра, 5 просечна, 6–8 лоша. | Э1 (msgstr) |
| T4 | pgettext «seeing»: excellent / good / average / poor (прежние) | одлична / добра / просечна / лоша | Э1 (msgstr) |
| удалить | No forecast yet — it appears about three days ahead.; The forecast for {{ day }} has not arrived yet — it appears about three days ahead; Nearest observing evenings | — | Э1 |
| E1 | Admission | Улаз | Э2 |
| E2 | Address and contact | Адреса и контакт | Э2 |
| E3 | Forecast for this evening | Прогноза за ово вече | Э2 |
| E4 | <b>Cancelled.</b> This event has been cancelled. <a href="…">See the upcoming events</a>. | <b>Отказано.</b> Овај догађај је отказан. <a …>Погледајте предстојеће догађаје</a>. | Э2 |
| E5 | List of events | Списак догађаја | Э2 |
| V1 | Call us: %(phone)s | Позовите: %(phone)s | Э2 |
| V2 | Come observing | Дођите на посматрање | Э2 |
| V3 | Next public observing: %(day)s, %(date)s, from %(time)s | Следеће јавно посматрање: %(day)s, %(date)s, од %(time)s | Э2 |
| D1 | How to get there (verbose_name; есть) / Directions to the observatory: plain text; separate paragraphs with an empty line. | Како доћи / Упутство како доћи до опсерваторије: обичан текст; пасусе одвојите празним редом. | Э2 |
| — | Check the time and prices by phone before you come; Tonight: from %(time)s; Upcoming events; Detailed forecast; Phone; How to get there | (есть) | Э2 |
| B1 | Write to us: %(email)s | Пишите нам: %(email)s | Э3 |
| — | Ask us: {{ phone }} (есть); удалить: Ask us: {{ phone }} · {{ email }} | | Э3 |
| K1 | Item (прежний msgid) | Услуга | Э3 (msgstr) |
| K2 | Full darkness from %(start)s to %(end)s. | Потпуни мрак од %(start)s до %(end)s. | Э3 |
| K3 | There is no full darkness this night. | Ове ноћи нема потпуног мрака. | Э3 |
| K4 | All twilight times | Сви тренуци сумрака | Э3 |
| K5 | Photo details in Mars API (вместо «Photo in Mars API») | Подаци о снимку у Mars API | Э3 |
| K6 | A sol is a day on Mars; sols are counted from the rover's landing. | Сол је дан на Марсу; солови се броје од слетања ровера. | Э3 |
| K7 | Biography | Биографија | Э3 |
| K8 | Page not found | Страница није пронађена | Э3 |
| K9 | The address may have changed or the page no longer exists. | Адреса је можда промењена или страница више не постоји. | Э3 |
| K10 | Something went wrong on the site | Грешка на сајту | Э3 |
| K11 | Please try again in a few minutes. | Покушајте поново за неколико минута. | Э3 |
| K12 | Nearest: %(title)s (%(date)s) | Најближе: %(title)s (%(date)s) | Э3 (вместо «… — …») |
| K13 | Nearest: %(title)s (ongoing, ends %(date)s) | Најближе: %(title)s (у току, крај: %(date)s) | Э3 (вместо «… — ongoing, until …») |
| K14 | Photo with the society's permission | Фотографија по одобрењу Друштва | Э3 (вместо «Photo — …») |

Аргументы: `%(night)s` — `day_label(D)` («Недеља, 13. децембар 2026»); `%(first)s` — «%(weekday)s, %(date)s» со строчным днём недели и `format_day_month` («петак, 11. децембар»; en «Friday, 11 December»); `%(day)s` в P3/P4 — `weekday_accusative` («петак», «суботу»; en «Friday»). В новых и изменённых строках длинное тире внутри фразы не используется.

## 7. Задания ролям
Порядок внутри этапа: пачки A, B, D стартуют вместе; C (`content-editor`, `/translations`) — после того как A и B внесли msgid; затем `/check`, `reviewer` (Э2 — плюс `security-reviewer`), скриншоты. Следующий этап стартует после «ок» владельца на скриншоты предыдущего. QA и e2e пишут тесты по этому документу, не по коду; ожидаемые sr-строки — из §6.8.

### Э1 «Правда прогноза»
| Пачка | Роль | Задача | Файлы | AC |
|---|---|---|---|---|
| 1A | backend-dev | 6.2.1–6.2.2: `forecast_pending`, `forecast_available_from`, поля `DayForecast`/`ForecastOverview`, `night_forecast(day, now)`, `VisitAnswer.forecast_note/forecast_pending`, `Reason.other_*`, `cloud_band`, тексты причин и ожидания, `_reason_data`, архив, `next_session_note`, `forecast_block` с контекстом, `weekday_accusative` | `apps/sky/services.py`, `verdict.py`, `formatting.py`, `archive.py`, `templatetags/sky_tags.py`, `apps/core/visit.py`, `apps/society/services.py` | AC-4, AC-8…AC-14, AC-24, AC-25 |
| 1A | qa-engineer | тесты AC; переписать изменившиеся ожидания (список ниже) | `tests/` | AC-1…AC-15, AC-17…AC-21, AC-24, AC-25 |
| 1B | frontend-dev | `_forecast_days.html` (H1 на странице, `forecast-closed`, строки `pending`, `phone-check`), `forecast.html`, `_home_forecast.html`, `_sources.html` (`stale-note`, значки и «(застарело)»), `_points_7timer.html`, `visit_answer.html` (только `visit-verdict`: `forecast_note`), `stale_note.html`, `phone_check.html`, `mars/_freshness.html`, `mars/today.html`, `mars/_home_mars.html` (`mars-empty-next`), `sky/tonight.html` (`sky-notice`), CSS 6.7 Э1 | `templates/`, `static/css/main.css` | AC-1…AC-3, AC-15…AC-23 |
| 1B | e2e-qa | AC e2e; обновить `e2e/pages/forecast_pages.py`, `mars_pages.py`, `sky_pages.py` | `e2e/` | AC-3, AC-16, AC-18, AC-22, AC-23, AC-26, AC-27 |
| 1C | content-editor | `/translations`: §6.8 строки Э1 (sr и en), удалить устаревшие, `sr` без пустых и fuzzy | `locale/` | AC-1, AC-5…AC-12, AC-19 |
| 1D | designer | `design/README.md` и `DESIGN.md`: карточка дня (6.2.3, 6.7), «Будни без прогноза» (правило 6.2.1 вместо «у всех показанных дней»), «Устарело» (`stale-note`), Марс-свежесть (SVG, не символы CSS), `phone-check`, сетка дней (три ночи) | `design/README.md`, `DESIGN.md` | AC-68 |
| 1D | data-engineer | `docs/DATA-SOURCES.md`, «Правила оценки»: «Дни и окно» — три ночи подряд (Р3, сейчас там «пятница и суббота»); правило расхождения 6.2.2; правило 6.2.1; архив — для каждой ночи с 2026-12-07. Без запросов наружу | `docs/DATA-SOURCES.md` | — |

Существующие тесты, которые меняют ожидания (переписать по спецификации, не ослаблять): `tests/views/test_forecast_page.py` (заголовок, `forecast-no-data`, «три дана», `forecast-stale`, `source-updated`, ячейки seeing, `next_session_note`), `tests/unit/test_forecast_formatting.py` (`NOT_YET`, метки seeing — msgid прежние, sr-формы новые), `tests/unit/test_forecast_verdict.py` (сравнения `Reason` в случаях расхождения полос получают `other_*`), `tests/integration/test_forecast_records.py` и `test_night_archive.py` (ключи `reasons`), `tests/views/test_home.py` (`visit-verdict`), `tests/views/test_mars_page.py` (`mars-stale`), `tests/views/test_sky_page.py` (`sky-date-invalid`), все вызовы `night_forecast(day)` → `night_forecast(day, now)`; e2e — `e2e/test_forecast.py`, `test_accessibility.py`, `test_design_system.py` (`forecast-no-data`, `visit-verdict`), `pages/forecast_pages.py`, `pages/mars_pages.py`.

### Э2 «Путь посетителя»
| Пачка | Роль | Задача | Файлы | AC |
|---|---|---|---|---|
| 2A | backend-dev | `SiteSettings.directions` + перевод + миграция `0006` + админка; `observation_price`; `event_forecast`; контекст `event_detail`; `visit_answer` (+ `directions_url`, `has_directions`); тег `next_visit_invite` | `apps/core/models.py`, `translation.py`, `admin.py`, `migrations/0006_sitesettings_directions.py`, `apps/core/visit.py`, `apps/core/templatetags/core_tags.py`, `apps/events/views.py`, `apps/society/services.py` | AC-28…AC-31, AC-33, AC-35, AC-41 |
| 2A | qa-engineer | тесты AC; изменившиеся ожидания (ниже) | `tests/` | AC-28…AC-33, AC-35…AC-37, AC-40, AC-41 |
| 2B | frontend-dev | `events/detail.html` (цена, телефон, путь, `event-forecast`, `event-cancelled-state`), `events/list.html`, `events/archive.html` (`h2`), `components/visit_answer.html` (`p.sub`, `btn-row`, `fact-price`), `components/next_visit.html`, `components/site_header.html`, `society/contact.html` (`#directions`), вставка `{% next_visit_invite %}` в `sky/forecast.html` (`show_forecast_link=False`), `sky/tonight.html`, `mars/today.html`; CSS 6.7 Э2 | `templates/`, `static/css/main.css` | AC-29, AC-30, AC-32…AC-34, AC-36…AC-41 |
| 2B | e2e-qa | AC e2e, сценарий волонтёра «Управа» (AC-43) | `e2e/` | AC-34, AC-37…AC-40, AC-42, AC-43 |
| 2C | content-editor | §6.8 строки Э2 | `locale/` | AC-28…AC-33, AC-36, AC-40, AC-41 |
| 2D | designer | карточка-ответ (состав 1–5 заменить: `p.sub` без ссылки, `btn-row`), «Најближе» без изменений до Э3, шапка с 720 px, крошки, событие (наблюдение, отменённое), `next-visit` | `design/README.md`, `DESIGN.md` | AC-68 |
| 2D | tech-writer | инструкция волонтёров: «Подешавања сајта → Како доћи» (кто правит — «Управа», обычный текст, абзацы — пустой строкой, где видно); §12 «где что видно» — строка про событие-наблюдение (цена из «Цене», если у события пусто) | `docs/guide/uputstvo-za-volontere.md` | — |

Изменившиеся ожидания: `tests/views/test_home.py` (ссылка `tel:` в `p.sub` → `visit-call`), `tests/views/test_events_pages.py` (строка цены у наблюдений без цены, отменённое), `tests/views/test_seo.py` (JSON-LD не меняется — проверить, что тест не ловит новую строку), `e2e/test_design_system.py:180` (`visit-answer a.btn` теперь две кнопки — уточнить локатор `visit-directions`/`visit-call`), `e2e/test_home_sections.py` (карточка-ответ), `e2e/test_mobile_layout.py` (шапка 720 px).

### Э3 «Вид и полировка»
| Пачка | Роль | Задача | Файлы | AC |
|---|---|---|---|---|
| 3A | backend-dev | `split_common_notes` и тег `price_list`; `NightView.darkness_summary` | `apps/society/services.py`, `apps/society/templatetags/society_tags.py`, `apps/sky/tonight.py`, `apps/sky/formatting.py` | AC-48, AC-49, AC-51 |
| 3A | qa-engineer | тесты AC; изменившиеся ожидания | `tests/` | AC-45, AC-46, AC-48, AC-49, AC-51, AC-52, AC-55, AC-56, AC-59, AC-62…AC-64, AC-66 |
| 3B | frontend-dev | `society/_home_telescopes.html`, `_home_membership.html`, `_price_list.html`, `about.html`, `components/person_list.html` (`compact`), `sky/_sky_twilight.html`, `sky/_home_sky.html`, `sky/tonight.html` (порядок), `mars/_photo.html`, `mars/today.html` (`data-count`, `mars-sol-note`), `blog/list.html` (RSS), `components/_skyline.html` (`skyline-edge`), `components/visit_answer.html` (K12/K13), `society/_home_first_visit.html` (K14), `404.html`, `500.html`; CSS 6.7 Э3 | `templates/`, `static/css/main.css` | AC-45…AC-47, AC-49…AC-65 |
| 3B | e2e-qa | AC e2e; обновить `e2e/test_home_sections.py` (`membership-ask`, `home-telescope`, подпись рамки), `pages/sky_pages.py`, `pages/society_pages.py` | `e2e/` | AC-47, AC-50, AC-53, AC-54, AC-57, AC-58, AC-60, AC-61, AC-65, AC-67 |
| 3C | content-editor | §6.8 строки Э3; `content/demo/events.json`: в `summary`/`summary_sr` и `summary_en` «Пример за демонстрацију сајта: датум и програм нису потврђени.» → «Датум и програм нису потврђени.» / «Demo example: the date and programme are not confirmed.» → «The date and programme are not confirmed.»; заголовки и `description` не трогать; dev-БД не трогать (вопрос 5) | `locale/`, `content/demo/events.json` | AC-46, AC-49, AC-51, AC-52, AC-55, AC-56, AC-59, AC-64, AC-66 |
| 3D | designer | телескопы строкой, членство (две ссылки, две колонки), плашка цен, меню без смены начертания, силуэт в тёмной теме (п. 7 «Сознательных расхождений» дополнить контуром), Марс (сетка, компактная подпись), небо (итог, `<details>`, форма в конце, без значка Сатурна), блог (пилюли, RSS), «О друштву», 404/500, «Најближе» K12/K13, подпись рамки K14 | `design/README.md`, `DESIGN.md` | AC-68 |
| 3D | tech-writer | инструкция §6 «Цена»: одинаковое примечание у двух и более цен показывается один раз над таблицами; убрать его у строки — плашка исчезает | `docs/guide/uputstvo-za-volontere.md` | — |

Изменившиеся ожидания: `tests/views/test_home_blocks.py` и `e2e/test_home_sections.py` (`membership-ask` без почты, `home-telescope` — `span`), `tests/views/test_society_pages.py` (`price-table` без общего примечания в строках, заголовок «Услуга», `history-section` без `h2`, `person-card` председников), `tests/views/test_single_source.py` (единый источник цен: примечание — в плашке), `tests/views/test_mars_page.py` (K5), `tests/views/test_sky_page.py` и `e2e/pages/sky_pages.py` (порядок формы, `details`), `tests/views/test_home.py` (`visit-nearest`).

## 8. Проверка и бюджет
- После каждого этапа: `/check` (ruff, format, mypy, `makemigrations --check`, `compilemessages`, pytest всех слоёв, e2e); Э2 — дополнительно `migrate core 0005` → `migrate` (обратимость).
- Глазами (встроенный браузер, `http://localhost:8100`): Э1 — `/prognoza/`, `/` (блок прогноза и ответ), `/mars/`, `/nebo/?datum=1999-01-01`; Э2 — карточка события-наблюдения (будущее, отменённое), `/dogadjaji/`, `/kontakt/`, `/`, страницы с `next-visit`; Э3 — `/`, `/cene/`, `/o-drustvu/`, `/nebo/`, `/mars/`, `/blog/`, 404. Каждая — `sr`, `sr-latn`, `en` × светлая/тёмная × 360 px (+1280 для сеток, меню, шапки).
- Состояния прогноза для живой проверки создаёт тимлид в dev (остановить планировщик → устаревшие снимки; см. факт 19); данные dev-БД не удаляются.
- Бюджет architect на эту спецификацию — один запуск (учёт — `/budget`). `data-engineer` в Э1 — только правка документа, без сети: ≈ 1 % недельного лимита.

## 9. Внешние запросы
Нет. (Опционально, только по ответу на вопрос 8: 1 запрос к `adrb.org` через `/content-import` — страница с маршрутом проезда.)

## 10. Вопросы владельцу
Работа ни по одному из них не блокируется: «по умолчанию» — что делаем без ответа.
1. **F1, подписи вердикта у обычной ночи.** На закрытую ночь сейчас пишется «Посматрамо» — звучит как обещание. Рекомендация: у обычной ночи подписи «Погодно за посматрање» / «Под знаком питања» / «Непогодно за посматрање» (en «Good for observing» / «Uncertain» / «Poor for observing»), значки и правила те же. По умолчанию — Р-1 А (подписи прежние + строка «затворена»). Если «да» — правка в Э1 (1A `formatting`, 1C, AC-2 дополняется).
2. **F5, рамка-заглушка фото** на главной. Рекомендация: оставить до ответа общества на вопрос 4 `CONTENT.md` (ваше решение 2026-12-02). По умолчанию — без изменений. Если убрать — Э3, 3B (+ `design/README.md`, тест `e2e/test_home_sections.py`).
3. **F14, состав главной** (9 секций, 6949 px на 360). Рекомендация: только мягкий вариант Р-10; секции не убирать и не объединять, приглашение в конце не добавлять (герой уже приглашение). Варианты на выбор: убрать «Наши телескопи» с главной; объединить «Небо» и «Марс» в одну секцию; добавить `next-visit` в конец главной. По умолчанию — мягкий вариант.
4. **F26, тон героя в тёмной теме.** Рекомендация: контур силуэта (Р-11), тон `--hero` #36232C не менять. Альтернатива — светлее (`designer` пересчитает контраст пар `on-hero`, `hero-muted`, `act/hero`). По умолчанию — контур.
5. **F29, данные dev-БД.** (а) Обновить краткие описания демо-событий в dev-БД (через админку, тимлид) после правки `content/demo/events.json`? Рекомендация: да. (б) События `r3-test-*` удалить? Рекомендация: оставить до ручной проверки календарей Р3 (они для неё и созданы), затем удалить с вашего «ок». По умолчанию — dev-БД не трогаем.
6. **F20, тёмные кадры Марса.** Рекомендация: скрывает волонтёр (`is_hidden`, инструкция §10 уже это описывает); автоматический анализ яркости — не делать (поле, миграция, правило отбора — отдельная доработка). По умолчанию — так.
7. **F7, окно прогноза события.** Рекомендация: окно страницы прогноза (Р-5). Альтернатива — время самого события (новая функция, вердикт может отличаться от страницы прогноза). По умолчанию — Р-5.
8. **F8, текст маршрута.** Рекомендация: попросить у общества (вопрос 11 `CONTENT.md`; тимлиду — дополнить его: «текст для поля „Како доћи“ на странице „Контакт“»). Альтернатива — перенести с adrb.org (1 запрос, `/content-import`, ваше «ок»). По умолчанию — поле пустое, кнопка «Адреса и контакт».
9. **Термин «Мирноћа ваздуха (seeing)»** (F17) — вопрос к обществу (тимлиду — в `CONTENT.md`). По умолчанию — используем его.

## 11. Расхождения документов и кода (замечены при подготовке; сторону не выбираю)
1. `docs/DATA-SOURCES.md`, «Правила оценки → Дни и окно»: «ближайшие пятница и суббота»; архив — «для каждой ночи наблюдений». Код после Р3: три ночи подряд (`_nights_for`), архив — каждая ночь с окном. Синхронизация — 1D `data-engineer`.
2. `design/README.md`, «Прогноз → Будни без прогноза (AC-15)»: правило «у всех показанных дней `no_data`… про второй» написано для двух дней; текст «око три дана унапред» расходится с `FORECAST_LEAD_DAYS = 2` и `next_session_note` («два дана раније»). Синхронизация — 1D `designer` по 6.2.1.
3. `design/README.md`, «Прогноз»: «Сетка: 1 колонка, с 1000 px — 2» — при трёх ночах на главной получается 2 + 1. Не находка критики; если владелец сочтёт дырой — вопрос в Э3.
4. `design/README.md`, «Постаните део друштва»: `a.btn` «Питајте нас: телефон · e-mail» с `tel:` — сам документ задаёт некликабельную почту (журнал Д3.2: «мелочи на потом»). F15 меняет — 3D `designer`.
5. `design/README.md`, «Марс»: «Свежесть: ✓ / ⚠ / – в CSS `::before`» — это и есть причина F31. Синхронизация — 1D.
6. Журнал Р3 называет вечер опсерватории строкой «Опсерваторија је вечерас отворена за јавност»; для обычной ночи пары нет — Р-1 её вводит (C1).
7. `apps/society/services.py::price_groups(categories)` — параметр не используется (журнал Д3.2); Э3 его не трогает.

## 12. Дополнение 2026-12-11: N1 и N2 повторной критики (одобрено владельцем 2026-12-11: «Да, N1 и N2»)
Мелкая доработка, пишет тимлид. Моделей, миграций, внешних запросов нет.

**N1 — пометка «застарело» рядом с вердиктом.** Сейчас `forecast-stale` стоит в блоке источников, на два экрана ниже вердикта, посчитанного по этим данным.
- **AC-69** (frontend; views, e2e). При `forecast.has_stale` пометка `[data-testid="forecast-stale"]` (компонент `components/stale_note.html`, текст прежний) стоит внутри секции вердикта перед списком `[data-testid="forecast-days"]` — на главной (`section[data-testid="forecast-verdict"]`) и на `/prognoza/`. На странице она одна; внутри `[data-testid="forecast-sources"]` её больше нет. Слова «(застарело)» у строк источников остаются. Без устаревших данных пометки нет.
- **AC-70** (backend; unit/integration). `VisitAnswer.forecast_stale: bool` и `EventForecast.is_stale: bool` — `True`, когда показанный вердикт посчитан при устаревшем источнике прогноза (то же правило, что `ForecastOverview.has_stale`); без вердикта — `False`. Новых запросов нет: потолок главной 19 и «лента без запросов к прогнозу» остаются.
- **AC-71** (frontend; views, e2e). Сразу после значка вердикта выводится `<span class="verdict-stale" data-testid="verdict-stale">` с текстом msgid `based on out-of-date data` (sr «по застарелим подацима») — в карточке-ответе `visit-answer` (внутри `visit-verdict`), в блоке `event-forecast` страницы события и в блоке `next-visit`, когда там показан вердикт. Без устаревших данных элемента нет. Цвет — `--muted`/токен предупреждения из системы, не новая заливка; контраст ≥ 5,8:1 в обеих темах; на 360 px без горизонтальной прокрутки.

**N2 — «Контакт» как конечная точка «как дойти».** Четыре кнопки ведут на страницу, которая начинается с реквизитов.
- **AC-72** (frontend; views, e2e). Порядок секций `/kontakt/` под `h1`: (1) `section#directions[data-testid="contact-where"]`, `h2` msgid `Where we are` (sr «Где смо»): `<address>` из `SiteSettings.address`, кнопка `[data-testid="map-link"]` «Open on the map» (как сейчас, только при координатах; единственная заливка секции), и при `has_directions` — `h3` «How to get there» + `[data-testid="contact-directions"]` с текстом (`linebreaks`, автоэкранирование); (2) часы — `section[data-testid="contact-hours"]` (как сейчас); (3) `[data-testid="contact-details"]` — телефон (`tel:`) и e-mail (`mailto:`), цели касания ≥ 44 px; (4) `section[data-testid="contact-legal"]`, `h2` msgid `Society details` (sr «Подаци о друштву») — матични број, ПИБ, рачун; секции нет, если все три пусты. Секция `#directions` есть всегда, когда есть адрес; без текста маршрута в ней только адрес и карта — ничего не выдумываем.
- **AC-73** (backend; views). Все ссылки «как дойти» (`visit-directions`, `event-directions` и остальные, где используется `directions_url`) ведут на `<contact>#directions`. Подписи («Адреса и контакт» / «Како доћи») не меняются.
- **AC-74** (designer). `design/README.md` и `DESIGN.md`: место пометки `forecast-stale`, элемент `verdict-stale`, порядок секций «Контакт».
- **AC-75** (content-editor). Три новых msgid переведены в `locale/sr` и `locale/en`; sr — 0 пустых и 0 fuzzy.
- **Уточнение AC-72 после ревью (2026-12-11).** Секция `#directions` выводится, когда есть хотя бы одно из трёх: адрес, текст маршрута, координаты для карты; `<address>` — только при адресе. Так якорь из AC-73 не повисает, а кнопка карты и текст маршрута не зависят от адреса. Размер `verdict-stale` — 0,95 rem (`design/README.md`).
