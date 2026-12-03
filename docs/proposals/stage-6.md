# Этап 6. Небо над Белградом (фича 5) — спецификация

Статус: одобрено владельцем 2026-11-30 (все рекомендации раздела 10, включая вопросы 1 и 14 в новой редакции, и внешние запросы раздела 9)
Автор: architect. База: `8ac810d`. Issue: — (тимлид заводит, метка `stage:6`).

## 0. Цель и границы
- **Цель:** посетитель на главной и на странице «Небо вечерас» видит, что можно увидеть ночью над Калемегданом: когда темнеет (три вида сумерек вечером и утром), Месец (фаза, освещённость, восход, заход, кульминация) и планеты (видны ли, когда, на какой высоте и в какой стороне), а также может выбрать другую дату. В прогнозе этапа 4 у дней наблюдений появляется пометка о Месеце и время полной темноты.
- **Входит:**
  - зависимость `skyfield` (+ `numpy`, транзитивно `jplephem`, `sgp4`); выдержка эфемерид JPL DE440s в репозитории `apps/sky/data/` (решение 3, ADR 0011); настройка `SKYFIELD_EPHEMERIS_PATH`;
  - модели `sky.SkyTonight`, `sky.SkyPlanet` (кэш расчёта на дату), админка — только просмотр;
  - модули `apps/sky/astronomy.py` (единственное место, где импортируется Skyfield), `apps/sky/night.py` (чистые правила 6.3), `apps/sky/tonight.py` (расчёт ночей, запись, данные страниц); команда `refresh_sky`; `SourceStatus("sky")`;
  - страница `/<lang>/nebo/` (`sky:tonight`) с выбором даты (`?datum=YYYY-MM-DD`), блок на главной вместо `#soon`, пункт меню «Небо», sitemap;
  - прогноз этапа 4: пометка о Месеце и строка «Потпуни мрак од …» у дней наблюдений — **без изменения вердикта** (решение 14, вопрос 3);
  - эталоны: JPL Horizons (решение владельца 2026-11-30: USNO с этой сети недоступен — см. 6.4.3а) → `tests/fixtures/sky/` (`data-engineer`), unit-тесты расчётов против них;
  - e2e-сценарии 9 и 10, axe, 360 px; ADR 0011.
  - архив прогноза (малая правка этапа 4, решение 24 владельца): модель `ForecastRecord` — итог прогноза каждой ночи наблюдений (пт/сб), не чистится (6.10);
  - прошлые ночи (решение владельца 2026-11-30): строки `SkyTonight` не удаляются, на странице можно выбрать любую ночь с 2025-01-01 до +60 ночей; недостающие прошлые ночи досчитывает `refresh_sky` (6.5);
  - строка `refresh_sky` в `infra/crontab` и комментарий в `Dockerfile` (строка 39) — точный текст в 6.5 и разделе 12, делает `backend-dev`.
- **Не входит:** другие правки `Dockerfile`, `docker-compose*.yml`, `.github/`; `.env.example` (правит тимлид, строка — раздел 12). «Запись о наблюдении» в блоге с привязкой к ночи и карточкой неба и прогноза — отдельная доработка после этапов 6 и Д (данные для неё готовят `SkyTonight` за прошлые ночи и `ForecastRecord`). Уран и Нептун, звёзды, созвездия, МКС, затмения, карта неба (вопрос 6). Изменение правил вердикта этапа 4 (только по ответу на вопрос 3, вариант Б). Свой горизонт обсерватории (здания, крепость) — расчёт для математического горизонта.
- **Готово, когда** (из `docs/PLAN.md`, с уточнениями): расчёты совпадают с эталоном в пределах минуты по времени (|Δ| ≤ 60 с) и градуса по высоте и азимуту (|Δ| ≤ 1,0°), освещённость Месеца — в пределах 1 процентного пункта (AC-4…AC-10); блок связан с прогнозом этапа 4 — Месец учитывается в вердикте пометкой (AC-35…AC-37; понижение вердикта — только при варианте Б вопроса 3).

## 1. Факты
- **F1. Координаты.** `core.SiteSettings.observatory_lat` / `observatory_lon` — `Decimal(9, 6)`, по умолчанию `44.8233` / `20.4503` (`apps/core/models.py`); их читает `refresh_source` прогноза (`apps/sky/services.py`). Поля высоты над уровнем моря нет. Open-Meteo возвращает высоту ячейки сетки 123 м — это не высота обсерватории (`DATA-SOURCES.md`, Open-Meteo).
- **F2. Прогноз этапа 4.** `observing_window(day)` строит окно из `OpeningHours` обсерватории; `forecast_overview(now)` → `DayForecast` (поля `date`, `name_label`, `window`, `window_label`, `state`, `state_label`, `reasons`, `open_meteo_hours`, `seventimer_points`); `evaluate` — чистая функция по точкам прогноза (`apps/sky/verdict.py`). Одобренный ответ на вопрос 12 этапа 4: «Луна и сумерки — в вердикте с этапа 6». Как именно — не решено.
- **F3. Образ и CI.** `Dockerfile` (dev и prod) делает `COPY . .`; `.dockerignore` не исключает `apps/`; строка 39 — комментарий «Skyfield ephemeris (de440s.bsp) is downloaded in stage 6, not here.». Dev-compose монтирует `.:/app` в `web` и `scheduler`. CI (`.github/workflows/ci.yml`) ставит зависимости `uv sync --frozen` и гоняет тесты из checkout git — файла, которого нет в git, в CI нет.
- **F4. Меню — 10 пунктов** (`templates/components/site_header.html`: home, forecast, mars, events, blog, schedule, prices, telescopes, about, contact). В задании на спецификацию сказано «9» — это до этапа 5.
- **F5. Главная.** В `templates/home.html` последний блок — `#soon` с единственным пунктом «Sky over Belgrade tonight». В `design/README.md` есть компонент `sky-tonight` (`<dl>`: Месец — фаза и освещённость, видимые планеты, конец астрономического сумрака) и порядок главной «…, записи, небо, Марс»; макет — `design/home.html`, строки 541–550.
- **F6. Документы.** `ARCHITECTURE.md` §4: `sky.SkyTonight` — «расчёт на дату: сумерки, Луна (фаза, восход/заход), планеты (видимость, высота, направление)». §6: Skyfield — «раз в сутки + по запросу на дату». ADR 0002: команда `refresh_sky`, раз в сутки. `DATA-SOURCES.md`, Skyfield: «эфемериды скачиваются при сборке образа», «высота и азимут планет в окне наблюдений».
- **F7. Зависимостей нет:** в `pyproject.toml` нет `skyfield`, `numpy`, `jplephem`.
- **F8. Астрономия Белграда** (вычислено, не по источнику). Минимальная высота Солнца в полночь летнего солнцестояния: −(90° − 44,82° − 23,44°) ≈ −21,7° < −18° — астрономическая ночь есть круглый год, все восемь событий Солнца (6.3.2) наступают каждую ночь. Промежуток между восходами Месеца в среднем 24 ч 50 мин; на широте 45° меньше 24 ч, по-видимому, не бывает — поэтому в 24-часовом окне не больше одного восхода и одного захода Месеца. **Не проверено** — проверяет AC-11 на двух годах.
- **F9. Определения USNO** (по памяти, **не проверено**, подтверждает `data-engineer`): восход и заход Солнца — верхний край на горизонте, рефракция 34′, полудиаметр 16′ (центр на −0°50′); Месец — верхний край, рефракция 34′, топоцентрически; сумерки — центр Солнца на −6°, −12°, −18° без рефракции; горизонт — уровень моря (высота наблюдателя не учитывается); времена округлены до минуты.
- **F10. Skyfield** (по памяти, **не проверено**, подтверждает `data-engineer` по документации): `skyfield.api.load_file(path)` открывает `.bsp` без сети; `load.timescale(builtin=True)` — встроенные таблицы ΔT и високосных секунд, без сети; `almanac.find_risings`, `find_settings`, `find_transits` (с версии 1.47), `almanac.dark_twilight_day`, `almanac.moon_phase`, `almanac.moon_phases`, `fraction_illuminated`. `python -m jplephem excerpt <начало> <конец> <URL или файл> <выход>` делает выдержку по датам и умеет читать по URL только нужные диапазоны байтов (раздел документации Skyfield про выдержки из эфемерид).
- **F11. DE440s** (по памяти, **не проверено**): охват 1849–2150, ≈ 32 МБ; адрес, которым пользуется загрузчик Skyfield, — `https://ssd.jpl.nasa.gov/ftp/eph/planets/bsp/de440s.bsp`, копия NAIF — `https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/de440s.bsp`. Сегменты: барицентры планет 1–9, Солнце 10, Месец 301, Земля 399, Меркурий 199, Венера 299; центров Марса, Юпитера, Сатурна (499, 599, 699) нет — берутся барицентры. Условия использования и распространения файла — **не проверено** (вопрос к `data-engineer`, запрос 3 раздела 9). Выдержка за 26 лет — оценка ≈ 3 МБ (пропорция 32 МБ / 300 лет), измеряет `backend-dev`.
- **F12. Переходы времени** (по календарю): 2026-03-29 (01:00 UTC, 02:00 → 03:00), 2026-10-25 (01:00 UTC, 03:00 → 02:00), 2027-03-28. Ночь 2026-03-28 длится 23 ч (12:00 CET → 12:00 CEST), ночь 2026-10-24 — 25 ч.
- **F13. SEO.** `apps.core.seo.canonical_path` отбрасывает запрос, кроме `page ≥ 2` → у `/sr/nebo/?datum=…` канонический адрес `/sr/nebo/`. `aria-current` в меню сравнивает `request.path` — запрос не мешает.
- **F14. Рабочее дерево.** `docs/ARCHITECTURE.md`, `docs/PLAN.md`, `.env.example` изменены и не закоммичены (параллельные сессии) — эта спецификация их не трогает.

## 2. Критерии приёмки
Время в тестах зафиксировано (`time-machine`), кроме e2e. «Эталон» — `tests/fixtures/sky/references.json` (6.4.3). Допуски: время — |Δ| ≤ 60 с; высота и азимут — |Δ| ≤ 1,0° (азимут — по кратчайшей дуге); освещённость — |Δ| ≤ 1 п. п.

| AC | Вход → результат | Кто проверяет | Слой теста |
|---|---|---|---|
| AC-1 | `load_ephemeris()` при запрещённой сети (фикстура `no_network`: любое `socket.connect` → ошибка) → открывает файл `settings.SKYFIELD_EPHEMERIS_PATH`; sha256 файла `apps/sky/data/de440s-excerpt.bsp` равен значению в `apps/sky/data/README.md`; `load.timescale` — `builtin=True` (тот же запрет сети) | qa-engineer | unit |
| AC-2 | путь к несуществующему файлу → `EphemerisUnavailable`, в сообщении путь; момент вне охвата выдержки (2024-12-31 12:00Z, 2051-01-01 12:00Z) → `EphemerisUnavailable` | qa-engineer | unit |
| AC-3 | файла нет → `manage.py check` выводит предупреждение `sky.W001` с путём, код выхода 0; файл есть → предупреждения нет | qa-engineer | integration |
| AC-4 | для каждой эталонной даты: `sun_events` → `sunrise`, `sunset` совпадают с эталоном JPL Horizons (6.4.3) в допуске | qa-engineer | unit |
| AC-5 | то же для `civil_dusk`, `nautical_dusk`, `astronomical_dusk`, `astronomical_dawn`, `nautical_dawn`, `civil_dawn` | qa-engineer | unit |
| AC-6 | `moon_events` за интервал эталона JPL Horizons → `moonrise`, `moonset`, `moon_transit` в допуске; эталонные интервалы без восхода (без захода) → события этого вида нет | qa-engineer | unit |
| AC-7 | `moon_phase_events` за 2026 год → 4 вида главных фаз, каждая совпадает с эталоном JPL Horizons в допуске; число событий = числу в эталоне | qa-engineer | unit |
| AC-8 | `moon_illumination(t)` в эталонные моменты → в допуске 1 п. п. от эталона JPL Horizons (illuminated fraction) | qa-engineer | unit |
| AC-9 | `altaz(observer, body, [t…])` для 5 планет в эталонные моменты → высота и азимут в допуске 1° от JPL Horizons (без рефракции); `planet_transit` — в допуске 60 с | qa-engineer | unit |
| AC-10 | `compute_night` для ночей R2 (2026-03-28) и R4 (2026-10-24) → события Солнца совпадают с эталоном JPL Horizons; вечерние события — до 01:00Z перехода, утренние — после; длина окна ночи 23 ч и 25 ч | qa-engineer | unit |
| AC-11 | все ночи 2026-01-01 … 2027-12-31 (один вызов поиска на два года): в каждом окне ночи ≤ 1 восход и ≤ 1 заход Месеца; для ночей эталона порядок `sunset < civil_dusk < nautical_dusk < astronomical_dusk < astronomical_dawn < nautical_dawn < civil_dawn < sunrise` | qa-engineer | unit |
| AC-12 | `night_window`, `night_date` — таблицы 6.3.1 | qa-engineer | unit |
| AC-13 | `round_to_minute` и подписи времени — таблица 6.3.2 | qa-engineer | unit |
| AC-14 | `phase_name`, `illumination_percent` — таблицы 6.3.3 | qa-engineer | unit |
| AC-15 | `visibility_intervals`, `choose_interval`, `planet_period` — таблицы 6.3.4 | qa-engineer | unit |
| AC-16 | `compass_point` — таблица 6.3.5 | qa-engineer | unit |
| AC-17 | `moon_up_intervals`, `overlap_minutes`, `moon_note` — таблицы 6.3.6 | qa-engineer | unit |
| AC-18 | `parse_night_date` — таблица 6.3.7 | qa-engineer | unit |
| AC-19 | ограничения БД: второй `SkyTonight` на ту же дату → `IntegrityError`; `moon_illumination = 101` → `IntegrityError`; `moon_phase = "half"` → `IntegrityError`; второй `SkyPlanet` того же `body` в ночи → `IntegrityError`; видимая планета без `visible_from` → `IntegrityError`; невидимая с `best_altitude` → `IntegrityError`; миграция обратима (`migrate sky 0001` и обратно) | qa-engineer | integration |
| AC-20 | `refresh_sky` при now = 2026-11-30 10:00Z, `SKY_DAYS_AHEAD = 2`, `SKY_BACKFILL_PER_RUN = 0` → строки `SkyTonight` на 2026-11-30 … 2026-12-03 (4), у каждой 5 `SkyPlanet` в порядке `PLANETS`; `latitude`/`longitude` = `SiteSettings`; `SourceStatus("sky")`: успех, `expected_interval` = 1 сутки; stdout — строка 6.5; код 0 | qa-engineer | integration |
| AC-21 | настройки AC-20; повторный `refresh_sky` в те же сутки → строк столько же, у будущих ночей `computed_at` обновлён, значения те же; заранее созданные строки прошлых ночей (2025-01-01, 2026-11-01, 2026-11-29) **не удалены и не изменены** (`computed_at` прежний); ни одна команда не удаляет `SkyTonight` | qa-engineer | integration |
| AC-22 | файла эфемерид нет → `CommandError`, `SourceStatus("sky")`: `consecutive_failures` + 1, `last_error` начинается с `"EphemerisUnavailable: "`; существующие строки не изменились | qa-engineer | integration |
| AC-23 | исключение посреди расчёта (подмена `compute_night`: на 3-й ночи `RuntimeError`) → ни одна строка не записана и не изменена (одна транзакция), `SourceStatus` — ошибка | qa-engineer | integration |
| AC-24 | смена координат в `SiteSettings` → после `refresh_sky` у пересчитанных строк новые `latitude`/`longitude` и другие времена | qa-engineer | integration |
| AC-25 | админка: список `SkyTonight` (поля 6.2) открывается, строки нельзя добавить, изменить, удалить; на странице строки — пять планет только для чтения | qa-engineer | integration |
| AC-26 | `GET /sr/nebo/` при now = 2026-12-04 15:00Z и наборе N1 (6.3.8) → `200`, `page-sky`; заголовок «Небо изнад Београда вечерас», дата «Петак, 4. децембар 2026»; 8 `sky-event` с временами N1 по Белграду; `moon-phase[data-phase="waxing_gibbous"]` «Растући Месец», `moon-illumination` «78%»; планеты: видимые по `visible_from` (Венера, Сатурн, Јупитер), затем невидимые (Меркур, Марс); у Венеры `planet-direction` «југозапад», `planet-altitude` «18°» | qa-engineer | views |
| AC-27 | `?datum=2026-12-10` → ночь 10.12, `<title>` «Небо изнад Београда: Четвртак, 10. децембар 2026»; `sky-prev` → `?datum=2026-12-09`, `sky-next` → `?datum=2026-12-11`, `sky-tonight-link` → `/sr/nebo/`; на `?datum=2026-12-04` нет `sky-tonight-link`, `sky-prev` → `?datum=2026-12-03`; прошлая ночь `?datum=2026-11-01` (строка есть) → `200`, её данные, `sky-prev` → `?datum=2026-10-31`, `sky-next` → `?datum=2026-11-02`, `sky-tonight-link` есть; на `?datum=2025-01-01` (минимум) нет `sky-prev`; на `?datum=2027-02-02` (максимум) нет `sky-next`; у `sky-date-input` `min="2025-01-01"`, `max="2027-02-02"` | qa-engineer | views |
| AC-28 | каждое значение «неверно» из 6.3.7 → `200`, ночь по умолчанию, `sky-date-invalid` с границами «1. јануар 2025» и «2. фебруар 2027»; сырое значение `datum` (`<script>alert(1)</script>`, `2026-02-30`) в ответе не встречается | qa-engineer | views |
| AC-29 | строки на дату нет → `/sr/nebo/?datum=…` `200` с `sky-empty`, форма даты видна; на главной без строк → `sky-tonight-empty` и `sky-link` | qa-engineer | views |
| AC-30 | `/en/nebo/` → «Sky over Belgrade tonight», «Waxing gibbous», «south-west»; `/sr-latn/nebo/` → «Rastući Mesec», в HTML нет кириллицы | qa-engineer | views |
| AC-31 | SEO: `<meta name="description">` — текст 6.6; `canonical` у `/sr/nebo/?datum=2026-12-10` → `…/sr/nebo/`; `sitemap.xml` содержит `/sr/nebo/` (и языковые версии — как у других страниц `StaticSitemap`) | qa-engineer | views |
| AC-32 | меню — 11 пунктов, `nav-sky` «Небо» третьим (после `nav-forecast`); на `/sr/nebo/?datum=2026-12-10` у `nav-sky` `aria-current="page"` | qa-engineer | views |
| AC-33 | главная (N1): `sky-tonight` между `home-posts` и `mars-strip`; `sky-tonight-moon` «Растући Месец, 78%»; `sky-tonight-planets` «Венера, Сатурн, Јупитер»; `sky-tonight-darkness` «18:23»; `sky-link` → `/sr/nebo/`; блока `#soon` и текстов «Coming soon» / «Sky over Belgrade tonight» в `#soon` нет | qa-engineer | views |
| AC-34 | страницы не считают: при подмене `apps.sky.astronomy.compute_night` и `load_ephemeris` на функции, бросающие исключение, `/sr/`, `/sr/nebo/`, `/sr/prognoza/` отвечают `200`; в отдельном процессе `import apps.sky.views, apps.sky.templatetags.sky_tags` не добавляет `skyfield` и `numpy` в `sys.modules`; число запросов `/sr/nebo/` одинаково для ночи с 0 и с 5 видимыми планетами | qa-engineer | views |
| AC-35 | прогноз (набор S1 этапа 4 + N2 6.3.8): пятница `go` → `verdict-moon[data-moon="moon_bright"]` «Месец је на небу у време посматрања (осветљен 80%): …»; `data-verdict` остаётся `go`, причины те же (`clear`); суббота `no_go` → `verdict-moon` нет; на главной в виджете — то же | qa-engineer | views |
| AC-36 | прогноз: у дня с окном и строкой `SkyTonight` — `forecast-darkness` «Потпуни мрак од 18:23»; у `no_session` — нет | qa-engineer | views |
| AC-37 | прогноз без строк `SkyTonight` → ни `verdict-moon`, ни `forecast-darkness`; все тесты этапа 4 зелёные без правок ожиданий; к `sky_skytonight` — ровно один SQL-запрос на страницу (`CaptureQueriesContext`) | qa-engineer | views |
| AC-38 | сценарий 9 (6.8): главная → блок неба → «Небо вечерас» → выбор даты формой → следующая ночь → пустая ночь; `/en/nebo/` | e2e-qa | e2e |
| AC-39 | сценарий 10 (6.8): пометка о Месеце и строка темноты в виджете и на `/sr/prognoza/` | e2e-qa | e2e |
| AC-40 | axe без нарушений уровней `serious`/`critical` на `/sr/nebo/` и `/en/nebo/` в обеих темах; 360 px — нет горизонтальной прокрутки на `/sr/nebo/` и главной; цели касания формы ≥ 44 px; браузер не обращается к чужим хостам | e2e-qa | e2e |
| AC-41 | `/check` зелёный: ruff, `ruff format --check`, mypy (с `skyfield`), `makemigrations --check`, все тесты, `compilemessages` | тимлид | сборка |
| AC-42 | `tests/fixtures/sky/README.md` и `references.json`: ≥ 8 ночей R1–R8 (6.4.4), у каждого значения — источник (JPL Horizons) и адрес запроса; в README и `DATA-SOURCES.md` указано: эталон — Horizons, не USNO (USNO с этой сети недоступен, TLS-сброс), Horizons и Skyfield опираются на эфемериды JPL — независимой сверки с USNO нет; `DATA-SOURCES.md`, раздел Skyfield — по 6.3–6.4 | тимлид | ручная (документ) |
| AC-43 | ежедневный `refresh_sky` (62 будущие + до 14 прошлых ночей) в dev-контейнере — ≤ 120 с; время `refresh_sky --from 2025-01-01` на пустой БД (≈ 700 ночей) — записано в отчёт `backend-dev` | тимлид | ручная |
| AC-44 | ревью: `reviewer` (весь этап), `security-reviewer` (параметр `datum`, бинарный файл в репозитории, новые зависимости) — без открытых CRITICAL/HIGH | reviewer, security-reviewer | ревью |
| AC-45 | скриншоты 8.1 приняты владельцем | тимлид | ручная |
| AC-46 | досчёт прошлого в ежедневном запуске: now = 2026-11-30 10:00Z, `SKY_DAYS_AHEAD = 2`, `SKY_BACKFILL_PER_RUN = 3`, в БД есть строки 2026-11-01 и 2026-11-28 → кроме 4 будущих созданы 2026-11-29, 2026-11-27, 2026-11-26 (недостающие, от новых к старым), строки 2026-11-01 и 2026-11-28 не изменены; следующий запуск досчитывает 2026-11-25, 2026-11-24, 2026-11-23; stdout — строка 6.5 с `3 backfilled` | qa-engineer | integration |
| AC-47 | `refresh_sky --from 2026-11-20` (now как в AC-46, в БД строка 2026-11-22) → созданы все недостающие 2026-11-20 … 2026-11-29 (9), 2026-11-22 не изменена; `--from 2026-11-20 --recompute` → пересчитаны все 10 (у 2026-11-22 новый `computed_at`); `--from 2024-12-31` и `--from 2026-12-01` (не прошлое) и `--from 2026-13-01` → `CommandError`, БД не изменена; ошибка в пачке (БД без прошлых строк, `SKY_BATCH_NIGHTS = 5`, подмена `compute_night`: `RuntimeError` на 2026-11-27; пачки — по списку недостающих дат от старых к новым) → записаны 2026-11-20 … 2026-11-24, ночей 2026-11-25 … 2026-11-29 нет, `SourceStatus("sky")` — ошибка, ненулевой код | qa-engineer | integration |
| AC-48 | `window_summary` (6.10.2) на базе таблицы 6.3.4 этапа 4: строка 1 → `cloud_open_meteo` 10, `cloud_seventimer` 13, `seeing` 3, `transparency` 3, `wind_max` 3.0, `precipitation` False; строка 12 → `precipitation` True; строка 26 (7Timer нет) → `cloud_seventimer`, `seeing`, `transparency` = `None`; строка 29 (ОМ не покрывает) → `cloud_open_meteo` = `None`; строка 30 (seeing 21:00 = `None`) → `seeing` 3; строка 24 (seeing `[5, 6]`) → 6; строка 37 (точки вне окна) → как строка 1; `evaluate` на тех же входах даёт прежние результаты | qa-engineer | unit |
| AC-49 | `refresh_openmeteo` (respx) при наборе S1 этапа 4 и N2, now = `FORECAST_NOW` 2026-11-26 11:00Z → `ForecastRecord` на 2026-11-27: `verdict` `go`, `reasons` `[{"code": "clear", "cloud": 15, "wind": null, "source": null}]`, `cloud_open_meteo` 15, `cloud_seventimer` 13, `seeing` 4, `transparency` 3, `wind_max` 3.5, `precipitation` False, `moon_note` `moon_bright`, окно 19:00Z–22:00Z, `computed_at` = now, `open_meteo_fetched_at`/`seventimer_fetched_at` = `fetched_at` последних снимков; на 2026-11-28: `no_go`, `[{"code": "cloudy", "cloud": 85, "wind": null, "source": "Open-Meteo"}]`, 85, 75, 5, 5, 5.0, `moon_note` `""` (при `no_go` пометки нет) | qa-engineer | integration |
| AC-50 | обновление и заморозка: второй refresh в 2026-11-27 18:59Z с другой облачностью → запись 2026-11-27 та же (одна строка), значения и `computed_at` новые; refresh в 2026-11-27 19:00Z (= начало окна) и позже → запись 2026-11-27 не меняется, запись 2026-11-28 обновляется; так же для `refresh_7timer` | qa-engineer | integration |
| AC-51 | вердикт `no_data` (оба источника не покрывают окно) → записи нет; существующая запись при последующем `no_data` не меняется и не удаляется; день без окна (`no_session`) → записи нет; очистка `ForecastSnapshot` старше 7 дней не удаляет `ForecastRecord`; ограничения 6.10.1 (`verdict = "no_data"`, `window_end ≤ window_start`, `computed_at ≥ window_start`, облачность 101, seeing 9, вторая запись на ту же `night`) → `IntegrityError`; миграция `0003_forecastrecord` обратима | qa-engineer | integration |
| AC-52 | ошибка записи архива (подмена `record_forecasts` → `RuntimeError`) → снимок источника сохранён, `SourceStatus` источника — успех, предупреждение в логе, `CommandError` (ненулевой код) | qa-engineer | integration |
| AC-53 | админка `ForecastRecord`: список (поля 6.10.3) открывается, фильтр `verdict`; добавить, изменить, удалить нельзя | qa-engineer | integration |

## 3. Решения
| # | Вопрос | Варианты | Рекомендация | Почему |
|---|---|---|---|---|
| 1 | Кэш или расчёт на лету | А) таблица `SkyTonight` на дату, пишет только `refresh_sky` раз в сутки, страница читает БД; Б) расчёт при запросе + кэш Django; В) расчёт при запросе и запись в таблицу, если строки нет | А | Тот же принцип, что у прогноза и Марса (`ARCHITECTURE.md` §1, ADR 0002/0009/0010): страница не считает и не пишет. Холодный расчёт ночи — загрузка `numpy`, эфемерид, шкалы времени, поиск событий — сотни миллисекунд и десятки МБ памяти на воркер; В даёт запись в БД на публичный GET (рост таблицы по чужим запросам). Минус А — даты только из диапазона (решение 2) |
| 2 | Диапазон дат | **решение владельца 2026-11-30:** прошлые ночи нужны (будущие записи блога о наблюдениях) | `date_min` = `SKY_FIRST_NIGHT` (2025-01-01, начало выдержки), `date_max` = `min(night_date(now) + SKY_DAYS_AHEAD, SKY_LAST_NIGHT)` (60; `SKY_LAST_NIGHT` = 2050-12-30 — окно последней ночи внутри выдержки). Строки не удаляются. `refresh_sky` каждый день: будущие `night_date(now)` … `+ SKY_DAYS_AHEAD + 1` (62, пересчёт) + до `SKY_BACKFILL_PER_RUN` = 14 **недостающих** прошлых ночей, от новых к старым; прошлые строки ежедневный запуск не пересчитывает. Разовый досчёт всего архива — `refresh_sky --from 2025-01-01` (только недостающие; `--recompute` — пересчитать все в диапазоне) | Страница по-прежнему не считает. 62 + 14 ночей держат ежедневный запуск в 120 с (AC-43); без ручного шага архив с 2025 года заполнится сам за ≈ 50 дней, `--from` — за один запуск. Прошлые строки замораживаются: по ним будут ссылаться записи блога; пересчёт — только явный (`--recompute`, например после исправления кода). Объём — ≈ 365 строк и 1 825 планет в год |
| 3 | Где эфемериды | А) выдержка `de440s` 2025-01-01 … 2051-01-01 в git `apps/sky/data/de440s-excerpt.bsp` (≈ 3 МБ, оценка); Б) полный `de440s.bsp` (32 МБ) скачивается в `Dockerfile` с проверкой sha256, в CI — шаг загрузки с кэшем; В) том с файлом | А | Те же коэффициенты DE440s, та же точность; файл есть в dev (монтирование), в образе (`COPY . .`) и в CI (checkout) без правок `Dockerfile` (кроме комментария, 6.5), compose и CI. Б — 32 МБ в образе и сеть при каждой сборке и в CI; В — ручной шаг на каждом сервере. Ограничение А — 2050 год (тест AC-2). Лицензия на распространение — проверка `data-engineer` (вопрос 2) |
| 4 | Координаты и высота | `SiteSettings.observatory_lat/lon`; высота: 0 м (горизонт уровня моря) или реальная | `SiteSettings`, высота 0 м, поле высоты не добавляется | Эталон USNO считает горизонт уровня моря (F9); 100–150 м высоты дают сдвиг ≈ 1 мин в другую сторону и ломают сверку; реальный горизонт Калемегдана всё равно закрыт зданиями |
| 5 | Определения восхода/захода и сумерек | — | Солнце: центр на −0,8333° (34′ рефракции + 16′); Месец: верхний край, 34′ рефракции, топоцентрически, полудиаметр по расстоянию; сумерки: центр Солнца на −6°, −12°, −18° без рефракции; кульминация — верхняя | Как у USNO (F9) — тогда эталон и расчёт совпадают в пределах минуты. Если умолчания `find_risings` Skyfield отличаются — `backend-dev` задаёт горизонт явно (6.4.1) |
| 6 | Что такое «ночь даты D» | а) [12:00 D, 12:00 D+1) по Белграду; б) гражданские сутки D | а | Вечерние события — D, утренние — D+1, Месец, заходящий после полуночи, — в той же ночи; при переходе времени окно 23/25 ч (F12). Гражданские сутки — только в тестах против эталона (`moon_events` принимает любой интервал) |
| 7 | Ночь по умолчанию | смена в полночь; в 06:00; в полдень | в 06:00 по Белграду (`NIGHT_ROLLOVER_HOUR = 6`) | В 02:00 субботы «вечерас» — ещё ночь пятницы; в 09:00 — уже предстоящий вечер |
| 8 | Фаза Месеца | 4 главные фазы как моменты + 4 промежуточные; 8 равных секторов по 45° | главная фаза, если её момент в окне ночи; иначе сектор по элонгации в 00:00 D+1 (6.3.3) | Так называют фазы календари и USNO: «Пун Месец» — только в ночь полнолуния; сверяется с моментами фаз USNO (AC-7) |
| 9 | Планеты | 5 классических; + Уран и Нептун | 5 (Меркур, Венера, Марс, Јупитер, Сатурн) | Уран и Нептун в городе глазом не видны, нужен поиск по карте; можно добавить позже без смены модели |
| 10 | «Видна ли планета» | высота ≥ X° в окне наблюдений из `OpeningHours`; высота ≥ X° при Солнце ≤ Y° всю ночь | высота ≥ 10° при Солнце ниже −6° (между `civil_dusk` и `civil_dawn`), шаг 1 мин, самый длинный интервал (6.3.4) | Страница — для любой даты, часы работы есть только у пт/сб. 10° — над городской застройкой; −6° — первые планеты видны после конца гражданского сумрака. Окно наблюдений учитывает прогноз (решение 14) |
| 11 | Направление | 8 или 16 румбов | 8 (6.3.5) | Для посетителя «на југозападу» понятнее «ЈЈЗ»; точность 45° достаточна, чтобы найти яркую планету |
| 12 | Высота | с рефракцией или без | видимая топоцентрическая без рефракции, показ — целые градусы | Сверяется с Horizons `APPARENT=AIRLESS`; при 10° рефракция ≈ 5′ — меньше допуска |
| 13 | Состояние источника | `SourceStatus("sky")` с интервалом 1 сутки; без него | с ним; посетителю свежесть не показывается | Ошибка расчёта (нет файла, сбой) видна волонтёру в админке, как у других источников; данные детерминированы — «устаревших» для посетителя нет |
| 14 | Месец в вердикте | А) пометка у дня (`moon_bright`, `moon_up`, `moon_absent`), вердикт не меняется; Б) `go` → `maybe` с причиной `moon_bright`, если Месец ≥ 50 % на небе ≥ 30 мин окна | А (вопрос 3) | Публичное наблюдение в центре города: Месец — главный объект для посетителей, а не помеха; одобренные правила этапа 4 не меняются. Б — изменение одобренного вердикта, только по явному решению владельца |
| 15 | Сумерки в вердикте | окно наблюдений до конца астрономического сумрака; строка «Потпуни мрак од HH:MM» | строка, окно не меняется | Окно этапа 4 одобрено и привязано к часам работы; летом наблюдение в 21:00 начинается в сумерках — посетителю полезно знать, когда темно |
| 16 | URL и выбор даты | `/<lang>/nebo/?datum=YYYY-MM-DD`; дата в пути `/nebo/2026-12-10/`; HTMX | `/<lang>/nebo/`, `sky:tonight`, параметр `datum`, обычная форма GET + ссылки «претходна/следећа ноћ», без HTMX | Работает без JS, адрес можно переслать; канонический адрес один (F13), в sitemap — одна страница |
| 17 | Меню | «Небо» третьим (11 пунктов); группа «Прогноза / Небо / Марс» | «Небо» третьим, 11 пунктов (вопрос 8) | Группа — новый компонент меню с JS-раскрытием и доступностью; лучше на этапе Д |
| 18 | Блок на главной | вместо `#soon` между записями и Марсом | так (F5, `design/README.md`) | `#soon` после этапа пустеет — удаляется целиком |
| 19 | Где живёт Skyfield | во всём `apps/sky`; в одном модуле | только `apps/sky/astronomy.py`, импорт — лениво внутри `refresh_sky` | Как формат чужих API только в `sources/`; веб-воркеры не грузят `numpy` (AC-34) |
| 20 | Зависимости | `skyfield` + явный `numpy`; только `skyfield` | `skyfield` и `numpy` (используется напрямую) — последние стабильные на дату установки, нижняя граница = установленная; `jplephem`, `sgp4` — транзитивно в `uv.lock`; mypy — `ignore_missing_imports` для `skyfield.*`, `jplephem.*`, если у них нет типов | Явная зависимость от того, что импортируем. Размер образа растёт на `numpy` (десятки МБ, не измерено) — замер этапа 7 |
| 21 | Установка в dev | пересборка образа; `exec web uv add` | `docker compose -f docker-compose.dev.yml exec web uv add skyfield numpy` (пишет `pyproject.toml`, `uv.lock`), затем `docker compose -f docker-compose.dev.yml up -d --build` | Уточнение тимлида 2026-11-30: этап 7 на паузе, пересборка ни с кем не конфликтует; образ с новым `uv.lock` нужен, чтобы `/check` и e2e шли на чистом окружении |
| 22 | Кто пишет эталоны | `qa-engineer` через `/record-fixtures`; `data-engineer` | `data-engineer` пишет `tests/fixtures/sky/` — исключение из зон на этот этап (вопрос 10); `qa-engineer` этот каталог только читает | Подбор дат и сверка определений — работа `data-engineer`; таблицы USNO и Horizons — не ответы API сайта, `record_fixtures.py` для них не нужен |
| 23 | Показ времени | отбрасывать секунды; округлять | округлять до ближайшей минуты (≥ 30 с — вверх), как USNO | Совпадение с опубликованными таблицами на экране |
| 24 | Архив прогноза (решение владельца 2026-11-30, малая правка этапа 4): что и когда сохранять | а) последний прогноз **до начала окна**: запись обновляется при каждом успешном refresh, пока `now < window.start`, потом заморожена; б) каждый расчёт отдельной строкой (история); в) отдельная команда по расписанию в фиксированный час (например, 16:00) | а; пишут `refresh_openmeteo` и `refresh_7timer` после успешной записи снимка (`record_forecasts(now)`), отдельной транзакцией; `no_data` и дни без окна не пишутся | «Что обещал прогноз» — то, что посетитель видел, когда решал идти: последний вердикт перед началом наблюдения. После начала окна прогноз — уже «сейчас-каст», сравнивать с ним нечестно. Б — 24–30 строк на ночь без пользы для блога; в — новая строка `crontab` и угаданный «час решения» (вопрос 23 к обществу ещё открыт). Отдельная транзакция: сбой архива не откатывает свежий прогноз (AC-52). Вердикт и правила этапа 4 не меняются: сводка окна — новая чистая функция рядом с `evaluate` (AC-48) |

## 4. Изменения контрактов
Нет. Mars API этап не затрагивает, `docs/MARS-API.md` не меняется.

## 5. ADR
- **0011. Небо над Белградом: расчёт Skyfield по расписанию, кэш на дату, выдержка эфемерид в репозитории** — `docs/adr/0011-sky-tonight-cache.md`, статус «Предложено» (решения 1–3, 13, 19–21, 24; прошлые ночи и архив прогноза — по решению владельца 2026-11-30). После «ок» `architect` переводит в «Принято» с учётом ответов.
- **0002** — уточнение после «ок»: расписание `refresh_sky` (`17 1 * * *` UTC), команда без сети, досчёт прошлых ночей; запись в `infra/crontab` — этот этап (`backend-dev`, 6.5).
- **0009** — уточнение после «ок»: архив `ForecastRecord` (решение 24) не чистится, пишется командами прогноза отдельной транзакцией.

## 6. Модель данных и поток

### 6.1 Модели (`apps/sky/models.py`; переводимых полей нет)
**`SkyTonight`** — расчёт одной ночи D (`verbose_name` «Sky tonight», мн. «Sky tonight»).
| Поле | Тип | Примечание |
|---|---|---|
| `date` | `DateField(unique=True)` | дата D по Белграду; ночь = [12:00 D, 12:00 D+1) |
| `latitude`, `longitude` | `DecimalField(9, 6)` | координаты расчёта (из `SiteSettings`) |
| `computed_at` | `DateTimeField` | момент записи, UTC |
| `sunset`, `civil_dusk`, `nautical_dusk`, `astronomical_dusk` | `DateTimeField(null=True, blank=True)` | вечер D, UTC, без округления (секунды, микросекунды = 0) |
| `astronomical_dawn`, `nautical_dawn`, `civil_dawn`, `sunrise` | `DateTimeField(null=True, blank=True)` | утро D+1, UTC |
| `moonrise`, `moonset`, `moon_transit` | `DateTimeField(null=True, blank=True)` | события Месеца в окне ночи; `NULL` — нет в этой ночи |
| `moon_up_at_start` | `BooleanField` | Месец над горизонтом (определение 6.3.6) в 12:00 D |
| `moon_phase` | `CharField(20)`, choices `MoonPhase` | `new_moon`, `waxing_crescent`, `first_quarter`, `waxing_gibbous`, `full_moon`, `waning_gibbous`, `last_quarter`, `waning_crescent`; метки — gettext (6.6.4) |
| `moon_phase_at` | `DateTimeField(null=True, blank=True)` | момент главной фазы, если он в окне ночи |
| `moon_illumination` | `PositiveSmallIntegerField` | %, 0–100, в 00:00 D+1 по Белграду |

`ordering = ["date"]`; ограничения `sky_tonight_illumination_range` (`moon_illumination <= 100`), `sky_tonight_moon_phase_valid` (`moon_phase in MoonPhase.values`). Отдельный индекс не нужен (уникальность `date`).

**`SkyPlanet`** — планета в ночи (`verbose_name` «Planet»).
| Поле | Тип | Примечание |
|---|---|---|
| `night` | `ForeignKey(SkyTonight, CASCADE, related_name="planets")` | |
| `body` | `CharField(10)`, choices `Planet` | `mercury`, `venus`, `mars`, `jupiter`, `saturn`; метки — gettext |
| `sort_order` | `PositiveSmallIntegerField` | 1–5 по `PLANETS` |
| `is_visible` | `BooleanField` | правило 6.3.4 |
| `visible_from`, `visible_until`, `best_time` | `DateTimeField(null=True, blank=True)` | UTC |
| `best_altitude` | `DecimalField(4, 1, null=True, blank=True)` | градусы, 10.0–90.0 |
| `best_azimuth` | `DecimalField(4, 1, null=True, blank=True)` | градусы, 0.0 ≤ x < 360.0, от севера через восток |

`ordering = ["night", "sort_order"]`; ограничения `sky_planet_unique_body` (`night`, `body`), `sky_planet_body_valid`, `sky_planet_visible_fields` (`is_visible` ⇔ все пять полей `visible_from`, `visible_until`, `best_time`, `best_altitude`, `best_azimuth` не `NULL`), `sky_planet_altitude_range` (`best_altitude` между 10 и 90 или `NULL`), `sky_planet_azimuth_range` (0 ≤ `best_azimuth` < 360 или `NULL`). Направление (румб) не хранится — считается при показе (6.3.5).

### 6.2 Админка (Unfold `ModelAdmin`, без своих шаблонов, всё только для чтения)
`SkyTonight`: `list_display` — `date`, `sunset`, `astronomical_dusk`, `moon_phase`, `moon_illumination`, «видимые планеты» (число), `computed_at`; `list_filter` — `moon_phase`; `date_hierarchy = "date"`; поиска нет; инлайн `SkyPlanet` (табличный, только чтение: `body`, `is_visible`, `visible_from`, `visible_until`, `best_altitude`, `best_azimuth`); `has_add/change/delete_permission` → `False` (и у инлайна). `SourceStatus` — существующая админка, новая строка `sky`.

### 6.3 Правила предметной области (`apps/sky/night.py` — чистые функции, без Skyfield и БД)
Время — aware UTC на входе и выходе; Белград — `apps.core.dates.BELGRADE`. «Округление» — половина вверх.

Константы: `NIGHT_START = time(12, 0)`, `NIGHT_ROLLOVER_HOUR = 6`, `PLANETS = ("mercury", "venus", "mars", "jupiter", "saturn")`, `PLANET_MIN_ALTITUDE = 10.0`, `SUN_MAX_ALTITUDE = -6.0` (справочно: окно планет — от `civil_dusk` до `civil_dawn`), `SAMPLE_STEP = timedelta(minutes=1)`, `MOON_MIN_OVERLAP_MINUTES = 30`, `MOON_BRIGHT_MIN = 50`, `COMPASS_POINTS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")`, `SKY_FIRST_NIGHT = date(2025, 1, 1)`, `SKY_LAST_NIGHT = date(2050, 12, 30)` (границы выдержки 6.4.2). Настройки `SKY_DAYS_AHEAD = 60`, `SKY_BACKFILL_PER_RUN = 14`, `SKY_BATCH_NIGHTS = 31` — в `config/settings/base.py` (константы, не env; тесты переопределяют).

**6.3.1 Ночь.** `night_window(day: date) -> Window` (тип `Window` из `apps/sky/windows.py`): `start` = `day` 12:00 Белград, `end` = `day + 1` 12:00 Белград, оба в UTC. `night_date(now: datetime) -> date`: `local = now` по Белграду; `local.hour < NIGHT_ROLLOVER_HOUR` → `local.date() − 1 день`, иначе `local.date()`.
| D | `start` (UTC) | `end` (UTC) | длина |
|---|---|---|---|
| 2026-12-04 | 2026-12-04 11:00 | 2026-12-05 11:00 | 24 ч |
| 2026-07-17 | 2026-07-17 10:00 | 2026-07-18 10:00 | 24 ч |
| 2026-03-28 | 2026-03-28 11:00 | 2026-03-29 10:00 | 23 ч |
| 2026-10-24 | 2026-10-24 10:00 | 2026-10-25 11:00 | 25 ч |

| `now` (UTC) | по Белграду | `night_date` |
|---|---|---|
| 2026-12-05 04:59 | 05:59 CET | 2026-12-04 |
| 2026-12-05 05:00 | 06:00 CET | 2026-12-05 |
| 2026-12-04 22:30 | 23:30 CET | 2026-12-04 |
| 2026-12-04 23:30 | 00:30 CET 5.12 | 2026-12-04 |
| 2026-07-18 03:59 | 05:59 CEST | 2026-07-17 |
| 2026-07-18 04:00 | 06:00 CEST | 2026-07-18 |
| 2026-03-29 03:59 | 05:59 CEST | 2026-03-28 |
| 2026-03-29 04:00 | 06:00 CEST | 2026-03-29 |

**6.3.2 События и время.** В окне ночи D ищутся: Солнце — `sunset` (заход, 6.4.1), `civil_dusk`, `nautical_dusk`, `astronomical_dusk` (центр опускается через −6°, −12°, −18°), `astronomical_dawn`, `nautical_dawn`, `civil_dawn` (поднимается через −18°, −12°, −6°), `sunrise`; Месец — `moonrise`, `moonset`, `moon_transit` (верхняя кульминация). Каждое — первое событие своего вида в окне или `None`. Хранится без округления до секунды. Показ: `round_to_minute(dt)` — до ближайшей минуты (≥ 30 с — вверх), затем Белград, формат `H:i` (`16:58`).
| UTC | показ (`sr`) |
|---|---|
| 2026-12-04 15:58:29 | 16:58 |
| 2026-12-04 15:58:30 | 16:59 |
| 2026-12-04 22:59:30 | 00:00 |
| 2026-07-17 19:04:59 | 21:05 (CEST) |
| `None` | см. тексты «нет события» 6.6.4 |
События Месеца с местной датой D+1 показываются с пометкой «(сутрадан)» / «(next day)»; утренние события Солнца — в группе «Јутро» без пометки.

**6.3.3 Фаза и освещённость.** `t_ref` = 00:00 D+1 по Белграду. `phase_name(principal: str | None, elongation: float) -> str`: `principal` — код главной фазы (`new_moon`, `first_quarter`, `full_moon`, `last_quarter`), если её момент в окне ночи (двух в одном окне не бывает — фазы через ≈ 7,4 сут), иначе `None`; `elongation` — `almanac.moon_phase` в `t_ref`, градусы [0, 360). Есть `principal` → он; иначе [0, 90) → `waxing_crescent`, [90, 180) → `waxing_gibbous`, [180, 270) → `waning_gibbous`, [270, 360) → `waning_crescent`.
| `principal` | `elongation` | результат |
|---|---|---|
| `full_moon` | 178.0 | `full_moon` |
| `new_moon` | 359.5 | `new_moon` |
| `first_quarter` | 91.0 | `first_quarter` |
| `last_quarter` | 268.0 | `last_quarter` |
| `None` | 0.0 | `waxing_crescent` |
| `None` | 89.99 | `waxing_crescent` |
| `None` | 90.0 | `waxing_gibbous` |
| `None` | 179.99 | `waxing_gibbous` |
| `None` | 180.0 | `waning_gibbous` |
| `None` | 270.0 | `waning_crescent` |
| `None` | 359.99 | `waning_crescent` |

`illumination_percent(fraction: float) -> int` = округление `100 × fraction`: 0.004 → 0; 0.49494 → 49; 0.495 → 50 (49,5 → 50); 0.99499 → 99; 0.995 → 100; 1.0 → 100. Хранится `illumination_percent(fraction_illuminated(t_ref))`.

**6.3.4 Видимость планет.** Отсчёты `t_k = civil_dusk + k · SAMPLE_STEP`, `k = 0, 1, …`, пока `t_k ≤ civil_dawn` (нет `civil_dusk` или `civil_dawn` → отсчётов нет). `a_k` — видимая топоцентрическая высота центра без рефракции. `visibility_intervals(times, altitudes, min_altitude=10.0)` → максимальные серии подряд идущих отсчётов с `a_k ≥ 10.0`, интервал = (первый, последний отсчёт серии). `choose_interval` — самый длинный по числу отсчётов, при равенстве — ранний. Видна ⇔ интервал есть: `visible_from`, `visible_until` — его концы; `best_altitude` — максимум `a_k` в нём (при равенстве — ранний отсчёт), `best_time` — этот отсчёт, `best_azimuth` — азимут в `best_time`; высота и азимут хранятся с округлением до 0,1°. Не видна → эти поля `NULL`.
| # | `a_k` (k = 0, 1, …) | результат |
|---|---|---|
| 1 | 12, 11, 10.0, 9.99, 5 | видна, k0–k2, лучшая k0 (12) |
| 2 | 9.99, 9.99, 9.0 | не видна |
| 3 | 5, 10, 15, 10, 5 | k1–k3, лучшая k2 (15) |
| 4 | 10, 12, 9, 9, 11, 11, 11 | серии k0–k1 (2) и k4–k6 (3) → k4–k6, лучшая k4 (11) |
| 5 | 11, 11, 9, 11, 11 | серии по 2 → ранняя k0–k1 |
| 6 | 10, 10, 10 | k0–k2, лучшая k0 |
| 7 | (нет отсчётов) | не видна |

`planet_period(visible_from, day) -> str`: местная дата `visible_from` = D → `evening`, иначе → `morning`.
| `visible_from` (Белград) | период |
|---|---|
| D 17:30 | `evening` |
| D 23:59 | `evening` |
| D+1 00:00 | `morning` |
| D+1 04:10 | `morning` |

Порядок вывода: видимые — по `visible_from` (равенство — по `PLANETS`), затем невидимые — по `PLANETS`. «От сумерек» / «до рассвета»: `visible_from == civil_dusk` → подпись «од сумрака»; `visible_until` — последний отсчёт не позже `civil_dawn` и отстоит от него меньше чем на `SAMPLE_STEP` → «до свитања».

**6.3.5 Румбы.** `compass_point(azimuth: float) -> str`: `COMPASS_POINTS[int(((azimuth + 22.5) % 360) // 45)]`.
| азимут | румб | азимут | румб |
|---|---|---|---|
| 0.0 | N | 180.0 | S |
| 22.49 | N | 202.5 | SW |
| 22.5 | NE | 247.49 | SW |
| 67.49 | NE | 247.5 | W |
| 67.5 | E | 337.49 | NW |
| 112.5 | SE | 337.5 | N |
| 157.49 | SE | 359.99 | N |

**6.3.6 Месец над горизонтом и пометка в прогнозе.** «Над горизонтом» — между восходом и заходом по определению 6.4.1 (верхний край выше горизонта с рефракцией 34′); `moon_up_at_start` — то же условие в 12:00 D. `moon_up_intervals(night: Window, up_at_start, rise, set) -> tuple[Window, ...]`: состояние = `up_at_start`; события `rise`, `set` (что есть) по времени; восход при «над» и заход при «под» пропускаются; итог обрезан окном ночи.
| `up_at_start` | `rise` | `set` | интервалы |
|---|---|---|---|
| False | 18:00 | — | [18:00, end) |
| True | — | 02:00 | [start, 02:00) |
| True | 23:00 | 13:30 | [start, 13:30), [23:00, end) |
| False | 14:00 | 02:00 | [14:00, 02:00) |
| False | — | — | () |
| True | — | — | [start, end) |
| False | — | 13:00 | () (заход «под» пропущен) |

`overlap_minutes(window, intervals) -> int` = суммарное пересечение в секундах `// 60`. `moon_note(window, night) -> MoonNote | None` (`MoonNote(code, illumination)`): `night is None` → `None`; `overlap ≥ MOON_MIN_OVERLAP_MINUTES` и `illumination ≥ MOON_BRIGHT_MIN` → `moon_bright`; `overlap ≥ 30`, `illumination < 50` → `moon_up`; иначе → `moon_absent`. Окно — 2026-12-04 19:00Z–22:00Z:
| интервалы Месеца (UTC) | освещ. | пересечение | пометка |
|---|---|---|---|
| [18:00, 23:00) | 90 | 180 | `moon_bright(90)` |
| [18:00, 23:00) | 50 | 180 | `moon_bright(50)` |
| [18:00, 23:00) | 49 | 180 | `moon_up(49)` |
| [21:30, end) | 90 | 30 | `moon_bright(90)` |
| [21:31, end) | 90 | 29 | `moon_absent` |
| [start, 19:30) | 90 | 30 | `moon_bright(90)` |
| [start, 19:29:59) | 90 | 29 (1799 с) | `moon_absent` |
| [start, 19:10), [21:40, end) | 80 | 10 + 20 = 30 | `moon_bright(80)` |
| () | 100 | 0 | `moon_absent` |
| строки нет | — | — | `None` |

В прогнозе (`DayForecast`) пометка показывается при `state` ∈ {`go`, `maybe`, `no_data`}; при `no_go` и `no_session` — нет. Вердикт и причины **не меняются** (вариант А). Если владелец выберет Б (вопрос 3): при `go` и `moon_bright` → `maybe`, причина `moon_bright` в конец списка причин; `maybe` остаётся `maybe` с добавленной причиной; строки 6.3.4 этапа 4 получают новые ожидания там, где есть строка `SkyTonight`. Строка темноты: у дня с окном и строкой `SkyTonight` его даты → `darkness_label` = «Потпуни мрак од HH:MM» по `astronomical_dusk`; иначе `""`.

**6.3.7 Параметр даты.** `parse_night_date(raw: str | None, default: date, min_date: date, max_date: date) -> tuple[date, bool]` (дата, «неверно»). `min_date` = `SKY_FIRST_NIGHT`, `max_date` = `min(default + SKY_DAYS_AHEAD, SKY_LAST_NIGHT)`. `None` или `""` → `(default, False)`; строка, полностью совпадающая с `^[0-9]{4}-[0-9]{2}-[0-9]{2}$` (только ASCII-цифры), реальная дата календаря и `min_date ≤ d ≤ max_date` → `(d, False)` — прошлое допустимо; иначе → `(default, True)`. Несколько `datum` — берётся последний (`QueryDict.get`). `prev_date` = `d − 1`, если `d > min_date`, иначе `None`; `next_date` = `d + 1`, если `d < max_date`, иначе `None`. Пример: `default` = 2026-12-04, `min_date` = 2025-01-01, `max_date` = 2027-02-02 (+60).
| `raw` | результат |
|---|---|
| нет / `""` | 2026-12-04, верно |
| `2026-12-10` | 2026-12-10, верно |
| `2026-12-04` | 2026-12-04, верно |
| `2027-02-02` | 2027-02-02, верно |
| `2027-02-03` | 2026-12-04, неверно |
| `2026-12-03` | 2026-12-03, верно (прошлое) |
| `2025-01-01` | 2025-01-01, верно (минимум) |
| `2024-12-31` | 2026-12-04, неверно |
| `2026-2-10`, `2026-02-30`, `abc`, ` 2026-12-10`, `2026-12-10T00`, `２０２６-12-10`, строка из 1000 символов | 2026-12-04, неверно |

**6.3.8 Наборы для тестов** (`tests/sky_factories.py`, `make_night(day, **overrides)` создаёт `SkyTonight` + 5 `SkyPlanet`).
- **N1** — ночь 2026-12-04 (UTC): `sunset` 15:58:10, `civil_dusk` 16:30:40, `nautical_dusk` 17:06:20, `astronomical_dusk` 17:22:40 (показ «18:23»); `astronomical_dawn` 2026-12-05 04:58:00, `nautical_dawn` 05:30:00, `civil_dawn` 06:06:00, `sunrise` 06:38:00; `moonrise` 2026-12-04 13:40:00, `moonset` 2026-12-05 03:10:00, `moon_transit` 20:25:00, `moon_up_at_start` = False; `moon_phase` = `waxing_gibbous`, `moon_phase_at` = `None`, `moon_illumination` = 78. Планеты: Венера видна `civil_dusk` – 17:40:00, лучшая 16:30:40, 18.0°, азимут 225.0 (SW); Сатурн видна 16:45:00 – 21:50:00, лучшая 17:55:00, 32.4°, 180.4 (S); Јупитер видна 19:30:00 – `civil_dawn`, лучшая 02:10:00, 64.0°, 181.0 (S); Меркур, Марс не видны. Значения синтетические — проверяют показ, не астрономию.
- **N1-empty** — строк нет. **N1-range** — строки на 2025-01-01, 2026-11-01, 2026-12-04 … 2026-12-11 и на 2027-02-02 (копии N1 со сдвигом даты).
- **N2** — к набору S1 этапа 4 (пт 2026-11-27, сб 2026-11-28, окно 19:00Z–22:00Z): `make_night` на обе даты с `moonrise` 15:00Z, `moonset` следующего дня 04:00Z, `moon_up_at_start` = False, `moon_illumination` = 80, `astronomical_dusk` 17:22:40 (→ «18:23»).

### 6.4 Skyfield и эфемериды
**6.4.1 `apps/sky/astronomy.py`** — единственный модуль, импортирующий `skyfield` и `numpy`; импортируется только из `refresh_sky` (лениво) и из тестов.
- `class EphemerisUnavailable(Exception)`; `@dataclass(frozen=True) Observer(latitude: float, longitude: float)` — высота 0 м (решение 4).
- `load_ephemeris()` — кэш на процесс (`functools.cache`): `load_file(settings.SKYFIELD_EPHEMERIS_PATH)`; нет файла или не читается → `EphemerisUnavailable(f"ephemeris not found: {path}")`. `timescale()` — `load.timescale(builtin=True)`. **Нигде** не используется `skyfield.api.load(...)` / `Loader` с загрузкой.
- Тела: `sun`, `moon`, `earth`, `mercury` (199), `venus` (299), `mars barycenter`, `jupiter barycenter`, `saturn barycenter`.
- `sun_events(observer, start, end) -> list[SkyEvent]`, `moon_events(observer, start, end) -> list[SkyEvent]`, `moon_phase_events(start, end) -> list[SkyEvent]`, `planet_transit(observer, body, start, end) -> datetime | None`, `moon_illumination(moment) -> float` (проценты, без округления), `moon_elongation(moment) -> float`, `altaz(observer, body, moments) -> list[tuple[float, float]]` (высота, азимут), `compute_night(observer, day) -> NightSky`. `SkyEvent(kind: str, time: datetime)`; виды — 6.3.2 и `new_moon`, `first_quarter`, `full_moon`, `last_quarter`. `NightSky` — поля `SkyTonight` (кроме `computed_at`) + `planets: tuple[PlanetSky, ...]` (поля `SkyPlanet`). Момент вне охвата эфемерид → `EphemerisUnavailable`.
- Горизонты (решение 5): Солнце — центр на −0,8333°; Месец — `−(34′ + видимый полудиаметр)` для центра, полудиаметр по топоцентрическому расстоянию; сумерки — −6°, −12°, −18°. Если умолчания `find_risings`/`find_settings` дают то же — можно ими; иначе горизонт задаётся явно. Подтверждение — AC-4…AC-6.
- `compute_night`: события — в `night_window(day)`; фаза и освещённость — 6.3.3; планеты — отсчёты 6.3.4 (≈ 900 моментов на планету, векторно); `moon_up_at_start` — 6.3.6.

**6.4.2 Файл и настройка.** `apps/sky/data/de440s-excerpt.bsp` — выдержка `python -m jplephem excerpt 2025/1/1 2051/1/1 https://ssd.jpl.nasa.gov/ftp/eph/planets/bsp/de440s.bsp apps/sky/data/de440s-excerpt.bsp` (запрос 2 раздела 9; если чтение по диапазонам не работает — тот же файл целиком во временный каталог вне репозитория и выдержка из него). `apps/sky/data/README.md`: источник и URL, команда, охват, размер, sha256, дата получения, условия использования (по отчёту `data-engineer`). Настройка `SKYFIELD_EPHEMERIS_PATH = env.str("SKYFIELD_EPHEMERIS_PATH", default=str(BASE_DIR / "apps" / "sky" / "data" / "de440s-excerpt.bsp"))`. Проверка Django `sky.W001` (`apps/sky/checks.py`, регистрируется в `SkyConfig.ready`): файла нет → `Warning("Skyfield ephemeris file not found", hint=<путь>, id="sky.W001")`, без импорта Skyfield.

**6.4.3 Формат эталонов** `tests/fixtures/sky/references.json` (пишет `data-engineer`, читает `qa-engineer`):
```json
{
  "observer": {"latitude": 44.8233, "longitude": 20.4503, "elevation_m": 0},
  "sources": {
    "<id>": {"title": "…", "url": "<точный запрос>", "retrieved": "YYYY-MM-DD", "raw": "raw/<файл>", "notes": "определение, часовой пояс, округление"}
  },
  "events": [
    {"night": "R1", "kind": "sunset", "interval": ["2026-03-20T00:00Z", "2026-03-21T00:00Z"], "utc": "2026-03-20T16:58Z", "source": "<id>"}
  ],
  "absent": [
    {"kind": "moonrise", "interval": ["…Z", "…Z"], "source": "<id>"}
  ],
  "moon_phases": [{"kind": "full_moon", "utc": "…Z", "source": "<id>"}],
  "moon_illumination": [{"utc": "…Z", "percent": 78.0, "source": "<id>"}],
  "positions": [{"body": "venus", "utc": "…Z", "altitude": 18.42, "azimuth": 225.07, "source": "<id>"}],
  "transits": [{"body": "jupiter", "interval": ["…Z", "…Z"], "utc": "…Z", "source": "<id>"}]
}
```
`kind` событий — 6.3.2; `interval` — интервал, за который в источнике дано событие (сутки UT или местные — как в таблице), тест вызывает функцию ровно на нём; `utc` — время из таблицы, переведённое в UTC без округления сверх источника. Сырые ответы — `tests/fixtures/sky/raw/`.

**6.4.3а Источник эталона (изменение 2026-11-30, решение владельца — вариант «в»).** USNO (`aa.usno.navy.mil`) с сети разработки недоступен: TLS-сброс, 7 попыток (`docs/reports/stage-6-sky.md`). Все эталоны — JPL Horizons API: события Солнца и сумерек, восход/заход/кульминация Месеца, фазы и освещённость Месеца, положения и кульминации планет (10–15 дополнительных запросов к Horizons вместо запросов 5–8 раздела 9). Определения подбираются так, чтобы совпадать с решением 5; флаги Horizons и остаточная погрешность — в `tests/fixtures/sky/README.md`. Допуски прежние. **Ограничение:** Horizons и Skyfield опираются на эфемериды JPL — сверка проверяет определения, горизонт, часовой пояс и код, но не независима от JPL; независимой сверки с USNO нет. Упоминания «USNO» в F9, решениях 4, 5, 8, 23 и 6.4.4 — как источник определений, не как источник эталонных чисел.

**6.4.4 Эталонные ночи** (минимум; точные даты R6–R8 выбирает `data-engineer`; числа эталона — JPL Horizons, 6.4.3а): R1 2026-03-20 (равноденствие), R2 2026-03-28 (переход на летнее время), R3 2026-06-21 (солнцестояние, самая короткая ночь), R4 2026-10-24 (переход на зимнее время), R5 2026-12-21 (солнцестояние), R6 ночь полнолуния, R7 ночь новолуния, R8 сутки без восхода Месеца и сутки без захода. Величины: все 8 событий Солнца для R1–R5; восход, заход, кульминация Месеца для R1–R8; моменты главных фаз 2026; освещённость в 00:00 местного (или UT — как в таблице) для R1–R8; высота и азимут каждой из 5 планет в 3 моментах (≥ одна ночь, где планета видна по 6.3.4, — для Меркурия около наибольшей элонгации) и время кульминации. Все даты — в 2026 году (один год таблиц).

### 6.5 Команда, расписание, хранение
`apps/sky/management/commands/refresh_sky.py` (аргументы `--from YYYY-MM-DD`, `--recompute`) → `apps.sky.tonight.refresh_sky(now, from_date: date | None = None, recompute: bool = False) -> SkyRefreshResult(first, last, created, updated, backfilled)`. Строки `SkyTonight` **никогда не удаляются** (решение 2).
- **Ежедневный запуск (без аргументов).** `now = timezone.now()` → `SiteSettings.load()` → `Observer` → импорт `astronomy` → (1) будущие ночи `night_date(now)` … `night_date(now) + SKY_DAYS_AHEAD + 1` (не дальше `SKY_LAST_NIGHT`) — `compute_night` в памяти, одна транзакция: upsert по `date` (с заменой всех 5 `SkyPlanet`); (2) досчёт прошлого: даты `SKY_FIRST_NIGHT` … `night_date(now) − 1`, для которых строки нет, от новых к старым, не больше `SKY_BACKFILL_PER_RUN` (14) — в памяти, вторая транзакция, только создание; существующие прошлые строки не трогаются. Затем `SourceStatus.record_success("sky", timedelta(days=1), now)`.
- **`--from D`** (D — реальная дата, `SKY_FIRST_NIGHT ≤ D < night_date(now)`, иначе `CommandError` до любых записей): прошлые ночи D … `night_date(now) − 1`, которых нет в таблице (с `--recompute` — все в диапазоне, upsert); пачками по `SKY_BATCH_NIGHTS` (31), транзакция на пачку, от старых к новым; будущие ночи — как в ежедневном запуске. Ошибка в пачке → её транзакция откатывается, предыдущие остаются (они верны), дальше не идём. `--recompute` без `--from` — `CommandError`.
- Любое исключение → `record_failure("sky", …, f"{type(exc).__name__}: {exc}")` вне транзакций, `CommandError`. Сети нет.
- stdout (одна строка, английский): `sky: 62 nights 2026-11-30..2027-01-30, 0 new, 62 updated, 14 backfilled`.
- Время: ежедневный запуск — 62 + 14 ночей, ≤ 120 с (AC-43); `--from 2025-01-01` — ≈ 700 ночей, разово, вручную (README).

Расписание — `infra/crontab` (UTC), правит `backend-dev` в этом этапе: строку `# Later stages add: refresh_sky (stage 6).` заменить на
```
# Sky over Belgrade: local Skyfield calculation, no network (ADR 0011).
17 1 * * *    python /app/manage.py refresh_sky
```
Минута 17 не совпадает с 7, 23, 41; 02:17/03:17 по Белграду — до смены ночи по умолчанию в 06:00. `Dockerfile`, строку 39 (`# Skyfield ephemeris (de440s.bsp) is downloaded in stage 6, not here.`) заменить на
```
# Skyfield ephemeris: an excerpt of JPL DE440s ships in apps/sky/data (ADR 0011);
# nothing is downloaded at build time or at runtime.
```
Других правок `Dockerfile`, compose и `.github/` нет.

### 6.6 URL, views, шаблоны, контекст
**6.6.1 Страница.** `apps/sky/urls.py`: `path("nebo/", views.tonight, name="tonight")` → `/<lang>/nebo/`, шаблон `sky/tonight.html`, контекст `sky` (`SkyOverview`), `meta_description`. `sky:tonight` добавляется в `StaticSitemap.names` после `sky:forecast`. `<title>`: ночь по умолчанию — `Sky over Belgrade tonight`; иначе — `Sky over Belgrade: %(date)s` (`date` = `date_label`). `meta_description` msgid: `What can be seen tonight from the observatory in Belgrade: the Moon and its phase, the planets with their height and direction, and twilight times.`
`views.tonight` → `apps.sky.tonight.sky_overview(timezone.now(), request.GET.get("datum"))` — только чтение БД (1 выборка `SkyTonight` + `prefetch_related("planets")`).

**6.6.2 Данные (`apps/sky/tonight.py`, `@dataclass(frozen=True, slots=True)`):**
- `SkyOverview`: `date`, `date_label` («Петак, 4. децембар 2026», `format_long_date` + день недели, как `_name_label` этапа 4), `is_tonight` (`date == night_date(now)`), `is_past` (`date < night_date(now)`), `date_min` (`SKY_FIRST_NIGHT`), `date_max`, `prev_date` (`None` на `date_min`), `next_date` (`None` на `date_max`), `date_invalid: bool`, `night: NightView | None` (6.3.7). У прошлой ночи без строки — то же пустое состояние `sky-empty`: страница не считает.
- `NightView`: `evening: tuple[EventRow, ...]` (`sunset`, `civil_dusk`, `nautical_dusk`, `astronomical_dusk`), `morning: tuple[EventRow, ...]` (`astronomical_dawn`, `nautical_dawn`, `civil_dawn`, `sunrise`), `darkness: EventRow` (`astronomical_dusk`), `moon: MoonView`, `planets: tuple[PlanetView, ...]` (порядок 6.3.4), `visible_planets: tuple[PlanetView, ...]`.
- `EventRow`: `kind`, `label`, `time` (aware Белград, округлено до минуты, или `None`), `time_label` (`16:58`, `03:10 (сутрадан)` или текст «нет события»).
- `MoonView`: `phase`, `phase_label`, `illumination` (int), `phase_at_label` («Пун Месец у 02:28» или `""`), `events: tuple[EventRow, ...]` (`moonrise`, `moonset`, `moon_transit` — всегда три, по времени; отсутствующие — в конце).
- `PlanetView`: `body`, `name`, `is_visible`, `period` (`evening`, `morning`, `""`), `period_label`, `from_label`, `until_label`, `when_label` («16:30–17:40», «од сумрака до 18:40», «20:30 – до свитања»), `altitude` (int, округлено), `best_time_label`, `direction` (код румба), `direction_label`, `visible_from`/`visible_until`/`best_time` (aware Белград).
- `sky_home(now) -> SkyOverview` — ночь по умолчанию (для главной).

**6.6.3 Главная и прогноз.** `{% sky_block %}` в `apps/sky/templatetags/sky_tags.py` → `sky/_home_sky.html`, контекст `sky` (`sky_home(now)`), `sky_url` (`reverse("sky:tonight")`). В `templates/home.html` — после `{% latest_posts_block %}`, перед `{% mars_block %}`; `#soon` удаляется. `DayForecast` получает поля (в конце, со значениями по умолчанию) `moon_note: MoonNoteView | None = None` (`code`, `illumination`, `text`) и `darkness_label: str = ""`; `forecast_overview` читает `SkyTonight` дней одной выборкой (`date__in`). Шаблон `sky/_forecast_days.html` выводит их у дня.

**6.6.4 Тексты** (msgid — английские; `sr` — предложение для `content-editor`, смысл не менять; `%%` — знак процента).
| Ключ | msgid | `sr` |
|---|---|---|
| меню | `Sky` | Небо |
| заголовок | `Sky over Belgrade tonight` | Небо изнад Београда вечерас |
| заголовок с датой | `Sky over Belgrade: %(date)s` | Небо изнад Београда: %(date)s |
| форма | `Date`, `Show`, `Previous night`, `Next night`, `Tonight` | Датум, Прикажи, Претходна ноћ, Следећа ноћ, Вечерас |
| неверная дата | `The selected date is not available, so tonight's sky is shown. You can choose a date from %(min)s to %(max)s.` | Изабрани датум није доступан, па је приказано вечерашње небо. Може се изабрати датум од %(min)s до %(max)s. |
| пусто | `Sky data for this date is not available right now.` | Подаци о небу за овај датум тренутно нису доступни. |
| разделы | `Sun and twilight`, `Evening` и `Morning` (контекст `sky section`), `The Moon`, `Planets`, `Not visible this night` (изменение тимлида 2026-11-30: страница показывает любую ночь) | Сунце и сумрак, Вече, Јутро, Месец, Планете, Ове ноћи се не виде |
| события Солнца | `Sunset`, `End of civil twilight`, `End of nautical twilight`, `End of astronomical twilight`, `Start of astronomical twilight`, `Start of nautical twilight`, `Start of civil twilight`, `Sunrise` | Залазак Сунца, Крај грађанског сумрака, Крај наутичког сумрака, Крај астрономског сумрака, Почетак астрономског сумрака, Почетак наутичког сумрака, Почетак грађанског сумрака, Излазак Сунца |
| события Месеца | `Moonrise`, `Moonset`, `Highest in the sky` | Излазак Месеца, Залазак Месеца, Највиши положај |
| нет события | `Does not rise tonight`, `Does not set tonight`, `Not at its highest tonight`, `—` (Солнце) | Ове ноћи не излази, Ове ноћи не залази, Ове ноћи не достиже највиши положај, — |
| сутрадан | `%(time)s (next day)` | %(time)s (сутрадан) |
| фазы (`MoonPhase`) | `New Moon`, `Waxing crescent`, `First quarter`, `Waxing gibbous`, `Full Moon`, `Waning gibbous`, `Last quarter`, `Waning crescent` | Млад Месец, Растући срп, Прва четврт, Растући Месец, Пун Месец, Опадајући Месец, Последња четврт, Опадајући срп |
| фаза в момент | `%(phase)s at %(time)s` | %(phase)s у %(time)s |
| освещённость | `Phase`, `Illuminated`, `%(percent)s%%` | Фаза, Осветљеност, %(percent)s%% |
| планеты (`Planet`) | `Mercury`, `Venus`, `Mars`, `Jupiter`, `Saturn` | Меркур, Венера, Марс, Јупитер, Сатурн |
| столбцы | `Planet`, `When`, `Highest`, `Direction` | Планета, Када, Највише, Правац |
| интервал | `%(from)s–%(until)s` (оба конца — времена), `from dusk until %(time)s`, `from %(time)s until dawn`, `from dusk until dawn`, `%(altitude)s° at %(time)s` (изменение тимлида 2026-11-30) | %(from)s–%(until)s, од сумрака до %(time)s, од %(time)s до свитања, од сумрака до свитања, %(altitude)s° у %(time)s |
| период | `Evening`, `Before dawn` — `pgettext("sky period", …)` | Увече, Пред зору |
| румбы | `north`, `north-east`, `east`, `south-east`, `south`, `south-west`, `west`, `north-west` | север, североисток, исток, југоисток, југ, југозапад, запад, северозапад |
| пояснение | `Times are local (Belgrade) for the observatory at Kalemegdan, for a flat horizon. A planet counts as visible when it is at least 10° above the horizon after the end of civil twilight.` | Времена су локална (Београд), за опсерваторију на Калемегдану и раван хоризонт. Планета се сматра видљивом када је бар 10° изнад хоризонта после краја грађанског сумрака. |
| источник | `Calculated with` + ссылка `Skyfield` (→ `https://rhodesmill.org/skyfield/`) + `using the JPL DE440s ephemeris.` — две строки вокруг ссылки, без `|safe` (изменение тимлида 2026-11-30) | «Прорачун:» + Skyfield + «(ефемериде JPL DE440s).» |
| главная | `Sky over Belgrade tonight`, `Moon`, `Visible planets`, `End of astronomical twilight`, `No planets are visible tonight.`, `More about tonight's sky` | Небо изнад Београда вечерас, Месец, Видљиве планете, Крај астрономског сумрака, Вечерас се не виде планете., Више о вечерашњем небу |
| главная, Месец | `%(phase)s, %(percent)s%%` | %(phase)s, %(percent)s%% |
| `moon_bright` | `The Moon is up during observing (%(illumination)s%% lit): a fine telescope target, but faint objects are harder to see.` | Месец је на небу у време посматрања (осветљен %(illumination)s%%): леп циљ за телескоп, али се слабији објекти теже виде. |
| `moon_up` | `The Moon is up during observing (%(illumination)s%% lit).` | Месец је на небу у време посматрања (осветљен %(illumination)s%%). |
| `moon_absent` | `The Moon is not up during observing.` | Месец није на небу у време посматрања. |
| темнота | `Full darkness from %(time)s.` | Потпуни мрак од %(time)s. |

Названия румбов — именительный падеж в столбце «Правац» (без склонения). Метки моделей и админки: `Sky tonight`, `Planet`, `Night of`, `Moon phase`, `Moon illumination, %`, `Visible`, `Visible from`, `Visible until`, `Highest at`, `Highest altitude`, `Azimuth`, `Computed at`, `Visible planets`.

**6.6.5 Шаблоны** (`frontend-dev`): `sky/tonight.html`; partials `sky/_sky_date_form.html` (форма GET: `<label>` + `<input type="date" name="datum" min max value required>` + `<button>`; ссылки «претходна/следећа ноћ», «вечерас»), `sky/_sky_twilight.html` (две группы `<dl>` или `<table>` с `caption`/`scope`), `sky/_sky_moon.html`, `sky/_sky_planets.html` (таблица в `.table-wrap`), `sky/_home_sky.html`; правки `sky/_forecast_days.html`, `home.html`, `components/site_header.html`, `static/css/main.css`. Все времена — `<time datetime>` со смещением Белграда. Без `|safe`, без `style=`, без JS (кроме существующего меню и темы). Внешняя ссылка на Skyfield — `rel="noopener noreferrer"`, без `target`.

### 6.7 `data-testid`
- меню: `nav-sky`;
- страница: `page-sky`, `sky-date-label`, `sky-date-form`, `sky-date-input`, `sky-date-submit`, `sky-prev`, `sky-next`, `sky-tonight-link`, `sky-date-invalid`, `sky-empty`, `sky-twilight`, `sky-event` (`data-kind`, `data-time` — ISO UTC или атрибута нет), `sky-moon`, `moon-phase` (`data-phase`), `moon-illumination` (`data-value`), `sky-planets`, `sky-planet` (`data-body`, `data-visible` = `true`/`false`, `data-period`, `data-direction`), `planet-when`, `planet-altitude`, `planet-direction`, `sky-note`, `sky-source-link`;
- главная: `sky-tonight` (секция), `sky-tonight-moon`, `sky-tonight-planets`, `sky-tonight-darkness`, `sky-link`, `sky-tonight-empty`;
- прогноз: `verdict-moon` (`data-moon` = код пометки), `forecast-darkness`.
Существующие `data-testid` не меняются.

### 6.8 e2e-сценарии (текст для `ARCHITECTURE.md` §8)
- **9.** «Посетитель смотрит, что видно вечерас, и выбирает другую ночь.» ORM: `make_night` (как N1, времена сдвинуты на дату) для ночей `D0 = night_date(сейчас)`, `D0 + 1`, `D0 + 2`; `D0 + 3` строки нет. Время не фиксируется; ожидаемые подписи времени тест считает через `zoneinfo`. `/sr/` → `sky-tonight` виден, `sky-tonight-moon` содержит «Растући Месец» и «78%», `sky-tonight-planets` — «Венера»; клик `sky-link` → `/sr/nebo/`, `page-sky`, 8 `sky-event`, `sky-planet[data-body="venus"][data-visible="true"]` с `planet-direction` «југозапад». Ввод в `sky-date-input` даты `D0 + 1`, клик `sky-date-submit` → адрес содержит `?datum=<D0+1>`, `sky-date-label` — её дата; клик `sky-next` → `D0 + 2`; ещё `sky-next` → `D0 + 3`: `sky-empty`, ответ `200`. Прошлое: строка `make_night` для `D0 − 30`; `/sr/nebo/?datum=<D0−30>` → её данные, клик `sky-prev` → `D0 − 31`: `sky-empty`, `200`. `/sr/nebo/?datum=garbage` → `sky-date-invalid`. `/en/nebo/` → «Waxing gibbous».
- **10.** «Прогноз показывает Месец и темноту у дня наблюдений.» Данные сценария 1 + `make_night` для его пятницы и субботы: Месец над горизонтом всё окно, освещённость 80 %. `/sr/` и `/sr/prognoza/` → у пятницы `verdict-moon[data-moon="moon_bright"]` содержит «80%», `data-verdict="go"` (вариант А), `forecast-darkness` виден; у субботы (`no_go`) `verdict-moon` нет.

### 6.9 Поток
`scheduler` → `refresh_sky` (раз в сутки, без сети) → `SiteSettings` → `astronomy.compute_night` × 62 (Skyfield, выдержка DE440s из `apps/sky/data/`) → транзакция: upsert будущих `SkyTonight` + `SkyPlanet`; вторая транзакция: до 14 недостающих прошлых ночей; `SourceStatus("sky")`; строки не удаляются; ошибка → `record_failure`, кэш не тронут, ненулевой код. Разовый досчёт архива — `refresh_sky --from 2025-01-01` (пачки по 31). Прогноз: `refresh_openmeteo` / `refresh_7timer` → снимок (как в этапе 4) → отдельная транзакция `record_forecasts(now)` → `ForecastRecord` дней, окно которых ещё не началось (6.10). Страница `/nebo/`, блок главной → `sky_overview` / `sky_home` → одна выборка с планетами → шаблоны. Прогноз → `forecast_overview` → + одна выборка `SkyTonight` дней → `moon_note`, `darkness_label`. Skyfield при запросе страницы не загружается.

### 6.10 Архив прогноза (малая правка этапа 4, решение 24)
Цель — сохранить «что обещал прогноз» для каждой ночи наблюдений, чтобы позже (отдельная доработка) запись блога о наблюдении показывала прогноз рядом с небом. Одобренные правила вердикта этапа 4 (`evaluate`, 6.3 этапа 4) не меняются; `ForecastSnapshot` по-прежнему чистится через 7 дней.

**6.10.1 Модель `sky.ForecastRecord`** (`verbose_name` «Forecast record»; переводимых полей нет).
| Поле | Тип | Примечание |
|---|---|---|
| `night` | `DateField(unique=True)` | день наблюдения (пт/сб) по Белграду |
| `window_start`, `window_end` | `DateTimeField` | окно наблюдений этапа 4, UTC |
| `verdict` | `CharField(10)`, choices `go`, `maybe`, `no_go` | метки — существующие `verdict_label` |
| `reasons` | `JSONField` | список причин по порядку `evaluate`: `[{"code": str, "cloud": int|null, "wind": int|null, "source": str|null}]`, все четыре ключа всегда есть |
| `cloud_open_meteo`, `cloud_seventimer` | `PositiveSmallIntegerField(null=True)` | округлённое среднее облачности в окне, %; `NULL` — источник не покрывает окно |
| `seeing`, `transparency` | `PositiveSmallIntegerField(null=True)` | округлённые средние кодов 7Timer (1–8) в окне; `NULL` — 7Timer не покрывает (у `seeing` — нет известных значений) |
| `wind_max` | `DecimalField(4, 1, null=True)` | максимум ветра в окне по покрывающим источникам, м/с |
| `precipitation` | `BooleanField` | осадки по правилу этапа 4 у любого покрывающего источника |
| `moon_note` | `CharField(12, blank=True)` | код пометки 6.3.6 (`moon_bright`, `moon_up`, `moon_absent`) или `""` (нет строки `SkyTonight` или `verdict = no_go`) |
| `open_meteo_fetched_at`, `seventimer_fetched_at` | `DateTimeField(null=True)` | `fetched_at` снимков, по которым считали |
| `computed_at` | `DateTimeField` | последнее обновление записи |

`ordering = ["-night"]`; ограничения `sky_forecastrecord_verdict_valid` (`verdict in ("go", "maybe", "no_go")`), `sky_forecastrecord_window_order` (`window_end > window_start`), `sky_forecastrecord_computed_before_window` (`computed_at < window_start`), `sky_forecastrecord_cloud_range` (оба поля 0–100 или `NULL`), `sky_forecastrecord_seeing_range`, `sky_forecastrecord_transparency_range` (1–8 или `NULL`). Миграция `apps/sky/migrations/0003_forecastrecord.py`, обратима. Записи не удаляются ни одной командой.

**6.10.2 Сводка окна** — `apps.sky.verdict.window_summary(window, open_meteo_points, seventimer_points) -> WindowSummary` (чистая функция рядом с `evaluate`, на тех же `_summarize_*`, поведение `evaluate` не меняется): `WindowSummary(cloud_open_meteo, cloud_seventimer, seeing, transparency, wind_max, precipitation)`; покрытие, округление, ожидаемые точки — как в 6.3.2–6.3.3 этапа 4; `seeing` — округлённое среднее известных `seeing` ожидаемых точек 7Timer, если 7Timer покрывает окно и хоть одно известно.

**6.10.3 Запись.** `apps.sky.services.record_forecasts(now) -> int` (число записанных). Для каждого дня `observing_days(now)` с окном и `now < window.start`: вердикт и сводка — по последним снимкам обоих источников (как `forecast_overview`); `verdict = no_data` → пропуск (существующая запись не меняется); иначе upsert по `night` (`computed_at = now`). Дни, окно которых началось, не трогаются — запись заморожена на последнем прогнозе до начала окна. Вызов — в `refresh_source` после успешной транзакции снимка, в **своей** транзакции; исключение → предупреждение в лог, `SourceStatus` источника остаётся успешным, команда завершается `CommandError` (ненулевой код), снимок сохранён (AC-52). Админка (Unfold, только чтение, `has_add/change/delete_permission` → `False`): `list_display` — `night`, `verdict`, `cloud_open_meteo`, `cloud_seventimer`, `transparency`, `wind_max`, `moon_note`, `computed_at`; `list_filter` — `verdict`; `date_hierarchy = "night"`. На сайте архив в этом этапе не показывается.

## 7. Задания ролям и общие имена
Порядок: «ок» владельца на спецификацию и раздел 9 → **параллельно:** `data-engineer` (внутри `/budget`: запросы 3–9 → эталоны и проверка F9–F11); `backend-dev` (зависимости и выдержка — запросы 1–2; модели, `night.py`, `astronomy.py`, команда, страницы); `qa-engineer` (тесты 6.3, 6.10 и AC-12…AC-37, AC-46…AC-53 по спецификации и наборам N1/N2/S1 — сразу; AC-4…AC-11 — после эталонов); `designer` → **после эталонов:** расхождение больше допуска — стоп `backend-dev`/`qa-engineer`, тимлид разбирает, кто не прав (определение горизонта, эталон или код) → `frontend-dev` (после макета) + `e2e-qa` → `content-editor` (`/translations`) → `tech-writer` → `/check` → `reviewer` + `security-reviewer` → скриншоты → тимлид кладёт пункты раздела 12 в задачи этапа 7 → коммит.

Параллельные прогоны pytest — разные `TEST_DB_NAME`: `backend-dev` — `test_adrb_backend`, `qa-engineer` — `test_adrb_qa`, `e2e-qa` — `test_adrb_e2e`, `/check` — по умолчанию.

| Роль | Задача | Файлы |
|---|---|---|
| data-engineer | Внутри `/budget before data-engineer этап 6` … `after`. (1) Запросы 3–9: подтвердить или опровергнуть F9 (определения USNO), F10 (функции и умолчания горизонтов Skyfield, `builtin=True`, `jplephem excerpt` по URL), F11 (сегменты DE440s, условия JPL/NAIF на распространение файла — можно ли держать выдержку в git и открыть код на этапе 9). (2) Выбрать R6–R8, записать эталоны по 6.4.3–6.4.4: сырые ответы в `raw/`, `references.json`, `README.md` (источник, запрос, дата, определения, часовой пояс, округление). (3) `DATA-SOURCES.md`, раздел Skyfield — по 6.3–6.4 (определения, правила видимости, фазы, пометка о Месеце; «скачиваются при сборке образа» → выдержка в репозитории). (4) Отчёт `docs/reports/stage-6-sky.md`: что подтверждено, что нет, расхождения со спецификацией. Сеть — только запросы 3–9 | `tests/fixtures/sky/**` (исключение на этап, вопрос 10), `docs/DATA-SOURCES.md`, `docs/reports/stage-6-sky.md` |
| backend-dev | (1) `exec web uv add skyfield numpy`, затем `up -d --build` (решения 20–21), mypy-override при необходимости. (2) Выдержка 6.4.2 (запрос 2) + `apps/sky/data/README.md` (sha256, размер; условия — из отчёта `data-engineer`). (3) Настройки `SKYFIELD_EPHEMERIS_PATH`, `SKY_DAYS_AHEAD`, `SKY_BACKFILL_PER_RUN`, `SKY_BATCH_NIGHTS`; проверка `sky.W001`. (4) `night.py` (6.3), `astronomy.py` (6.4.1), модели 6.1 + миграция `0002_skytonight_skyplanet`, админка 6.2, `tonight.py` (6.5–6.6), `formatting.py` (тексты 6.6.4), `views.tonight`, `urls.py`, `{% sky_block %}`, правки `services.py` (`DayForecast.moon_note`, `darkness_label`), `StaticSitemap`, команда `refresh_sky` с `--from`/`--recompute`, без удаления строк. (5) Архив прогноза 6.10: `ForecastRecord` + миграция `0003_forecastrecord`, `verdict.window_summary`, `services.record_forecasts`, вызов из `refresh_source`, админка. (6) `infra/crontab` и комментарий `Dockerfile`, строка 39 — точный текст 6.5 (исключение из зон по решению тимлида; других правок `Dockerfile`, compose, `.github/` нет). (7) Замер AC-43 (ежедневный запуск и `--from 2025-01-01`). `.env.example` не трогать (раздел 12) | `pyproject.toml`, `uv.lock`, `config/settings/base.py`, `config/settings/test.py`, `apps/sky/**`, `apps/core/sitemaps.py`, `infra/crontab`, `Dockerfile` (только строка 39) |
| qa-engineer | AC-1…AC-37, AC-46…AC-53: unit — правила 6.3 (таблицы), `window_summary`, расчёты против `references.json` (после эталонов), `no_network`; integration — модели, миграции, `refresh_sky` (будущее, досчёт прошлого, `--from`, `--recompute`, пачки, строки не удаляются), `ForecastRecord` (запись, обновление до окна, заморозка, `no_data`, ограничения, изоляция сбоя), админки, `sky.W001`; views — страница (в том числе прошлые ночи и границы), главная, прогноз, SEO, меню (10 → 11), `#soon` убран, число запросов, «страница не считает». Фабрики `make_night`, наборы N1, N1-empty, N1-range, N2. Ожидания этапа 4 не менять (AC-37, AC-48) | `tests/sky_factories.py`, `tests/conftest.py`, `tests/unit/test_sky_rules.py`, `tests/unit/test_sky_astronomy.py`, `tests/unit/test_sky_formatting.py`, `tests/unit/test_forecast_window_summary.py`, `tests/integration/test_sky_models.py`, `tests/integration/test_refresh_sky.py`, `tests/integration/test_forecast_records.py`, `tests/integration/test_sky_admin.py`, `tests/integration/test_sky_checks.py`, `tests/views/test_sky_page.py`, `tests/views/test_home.py`, `tests/views/test_forecast_page.py`, `tests/views/test_seo.py`, `tests/views/test_society_pages.py` (меню) |
| designer | Макет `design/sky.html`: форма даты (поле, кнопка, ссылки соседних ночей; 44 px), сумерки (вечер/утро), Месец (фаза текстом и числом, без картинки-«луны» с внешних хостов; допустим простой SVG-силуэт фазы — на решение `designer`, без цвета как единственного носителя), планеты (видимые/невидимые, период, высота, направление словом), пояснение и источник, пустое состояние, сообщение «неверная дата». Правка `design/home.html` (блок `sky-tonight` по 6.6.3, между записями и Марсом, без `#soon`) и `design/forecast.html` (`verdict-moon`, `forecast-darkness`; пометка не похожа на причину вердикта). Меню из 11 пунктов на 960 px. Светлая/тёмная, 360 px, контраст ≥ 5,8:1, без звёздных фонов и градиентов. Раздел «Этап 6» в `design/README.md` | `design/sky.html`, `design/home.html`, `design/forecast.html`, `design/README.md`, `DESIGN.md` (если меняются компоненты) |
| frontend-dev | Шаблоны 6.6.5 по макетам, `data-testid` 6.7, меню, главная, прогноз, CSS. Правила `ARCHITECTURE.md` §5 (`<button>`, текст в `<option>`, без `|safe`) | `templates/sky/tonight.html`, `_sky_date_form.html`, `_sky_twilight.html`, `_sky_moon.html`, `_sky_planets.html`, `_home_sky.html`, `_forecast_days.html`, `templates/home.html`, `templates/components/site_header.html`, `static/css/main.css` |
| e2e-qa | AC-38…AC-40: сценарии 9 и 10 (6.8), axe, 360 px, без внешних запросов; данные — ORM | `e2e/pages/sky_pages.py`, `e2e/test_sky.py`, `e2e/scenario_data/sky.py`, `e2e/test_accessibility.py`, `e2e/test_mobile_layout.py`, `e2e/conftest.py`, `e2e/README.md` |
| content-editor | `/translations`: строки 6.6.4 и метки моделей; сербские термины сумерек и фаз проверить по сербским астрономическим изданиям, смысл не менять | `locale/sr/LC_MESSAGES/django.po`/`.mo`, `locale/en/LC_MESSAGES/django.po`/`.mo` |
| tech-writer | README: страница «Небо вечерас», `refresh_sky` (без сети, ручной запуск, разовый `--from 2025-01-01` для архива, `--recompute`), архив прогноза `ForecastRecord` (что хранит, где смотреть в админке), выдержка эфемерид и `SKYFIELD_EPHEMERIS_PATH`, как обновить выдержку после 2050 | `README.md` |
| architect | После «ок»: ADR 0011 → «Принято» с ответами; уточнение ADR 0002; `ARCHITECTURE.md` §2 (стек: Skyfield + выдержка, без Astropy), §3 (`astronomy.py`, `night.py`, `tonight.py`, `data/`, `checks.py`), §4 (`SkyTonight`, `SkyPlanet`, `ForecastRecord`), §6 (строка таблицы, поток, пометка о Месеце, архив прогноза), §8 (сценарии 9, 10); уточнение ADR 0009 (архив) | `docs/adr/0011-*.md`, `docs/adr/0002-*.md`, `docs/adr/0009-*.md`, `docs/ARCHITECTURE.md` |
| тимлид | `PLAN.md` (отметки, журнал; пункт «запись о наблюдении в блоге» — отдельная доработка после 6 и Д); `.env.example` (строка раздела 12); пункты раздела 12 — в задачи этапа 7; AC-41…AC-43, AC-45 | `docs/PLAN.md`, `.env.example` |
| reviewer | Ревью всего этапа, AC-44 | — |
| security-reviewer | Нужен: публичная страница с параметром `datum` (разбор, отражение в HTML, границы, кэширование не по параметру), бинарный файл в репозитории (происхождение, sha256), новые зависимости (`numpy`, `skyfield`, `jplephem`, `sgp4`), отсутствие загрузок Skyfield во время работы | — |
| devops | В этом этапе ничего (строку `crontab` и комментарий `Dockerfile` делает `backend-dev`); остальное — этап 7 по разделу 12 | — |

**Общие имена на стыке:**
- модели `SkyTonight` (поля 6.1, `MoonPhase`), `SkyPlanet` (`Planet`), ограничения `sky_tonight_illumination_range`, `sky_tonight_moon_phase_valid`, `sky_planet_unique_body`, `sky_planet_body_valid`, `sky_planet_visible_fields`, `sky_planet_altitude_range`, `sky_planet_azimuth_range`; миграция `apps/sky/migrations/0002_skytonight_skyplanet.py`;
- `apps.sky.night`: `night_window`, `night_date`, `round_to_minute`, `phase_name`, `illumination_percent`, `visibility_intervals`, `choose_interval`, `planet_period`, `compass_point`, `moon_up_intervals`, `overlap_minutes`, `moon_note`, `MoonNote`, `parse_night_date` и константы 6.3; коды пометок `moon_bright`, `moon_up`, `moon_absent`;
- `apps.sky.astronomy`: `EphemerisUnavailable`, `Observer`, `SkyEvent`, `NightSky`, `PlanetSky`, `load_ephemeris`, `timescale`, `sun_events`, `moon_events`, `moon_phase_events`, `planet_transit`, `moon_illumination`, `moon_elongation`, `altaz`, `compute_night`;
- `apps.sky.tonight`: `refresh_sky`, `SkyRefreshResult`, `sky_overview`, `sky_home`, `SkyOverview`, `NightView`, `EventRow`, `MoonView`, `PlanetView`, `MoonNoteView`; `SKY_SOURCE = "sky"`;
- архив: модель `ForecastRecord` (поля и ограничения 6.10.1), миграция `apps/sky/migrations/0003_forecastrecord.py`, `apps.sky.verdict.window_summary`, `WindowSummary`, `apps.sky.services.record_forecasts`;
- константы `SKY_FIRST_NIGHT`, `SKY_LAST_NIGHT`; настройки `SKYFIELD_EPHEMERIS_PATH`, `SKY_DAYS_AHEAD`, `SKY_BACKFILL_PER_RUN`, `SKY_BATCH_NIGHTS`; проверка `sky.W001`; команда `refresh_sky` (`--from`, `--recompute`); файл `apps/sky/data/de440s-excerpt.bsp`;
- URL `sky:tonight` (`/<lang>/nebo/`, параметр `datum`); контекст `sky`, `sky_url`, `meta_description`; тег `{% sky_block %}`; поля `DayForecast.moon_note`, `DayForecast.darkness_label`; `data-testid` 6.7;
- тесты: `make_night`, N1, N1-empty, N1-range, N2, `no_network`; `tests/fixtures/sky/references.json` (6.4.3).

## 8. Проверка и бюджет
### 8.1 Сборка и глазами
- `/check` полностью; `/translations`; ручной `exec web python manage.py refresh_sky` (без сети) в dev.
- Встроенный браузер (`http://localhost:8100`): `/sr/nebo/` и главная × `sr` светлая × 360/1280 — 4; × `sr-latn` и `en`, светлая, 1280 — 4; × `sr` тёмная 360 — 2; `/sr/prognoza/` с пометкой о Месеце, 1280 — 1; админка: список `SkyTonight` и строка с планетами, 1280 — 1. Итого 12 (AC-45).

### 8.2 Ручная проверка владельца
Решения 2, 9–11, 14 (вопросы 1, 3, 5–7). Сверка с небом — по желанию: ближайшая ясная пятница, «Небо вечерас» против того, что видно с Калемегдана.

### 8.3 Бюджет
- `architect`: этот запуск ~150k токенов (≈ 1–2 % недельного лимита); второй после «ок» — ADR 0011, 0002, `ARCHITECTURE.md`, ~60k (≤ 1 %).
- `data-engineer`: до 8 страниц документации (≈ 40k), таблицы USNO (5 годовых таблиц по ~10k) и ответы Horizons (≈ 15k), сборка `references.json`, правка `DATA-SOURCES.md`, отчёт — оценка 120–160k токенов, **2–3 %** недельного лимита, внутри `/budget before|after`. Если таблицы окажутся больше — остановиться и спросить тимлида.
- Основной расход — `backend-dev` + `qa-engineer` (≈ 45 AC, 7 таблиц правил). Оценки — не измерения; учёт — `/budget`.

## 9. Внешние запросы
Одно «ок» на весь список. Только чтение, без ключей и личных данных (`User-Agent` — `adrb-site/fixtures`), один поток, пауза ≥ 2 с.

| # | Кто | Запрос | Сколько | Зачем |
|---|---|---|---|---|
| 1 | backend-dev | PyPI (`pypi.org`, `files.pythonhosted.org`): `uv add skyfield numpy` → `skyfield`, `numpy`, `jplephem`, `sgp4` (`certifi` уже есть) | ≈ 4–8 загрузок | зависимости; то же при пересборке dev-образа (решение 21) и в CI |
| 2 | backend-dev | `https://ssd.jpl.nasa.gov/ftp/eph/planets/bsp/de440s.bsp` через `jplephem excerpt` (запросы по диапазонам байтов, ≈ 3 МБ); запасной — один полный GET 32 МБ во временный каталог вне репозитория | 1 файл (до ~20 HTTP-запросов по диапазонам) | выдержка 6.4.2 |
| 3 | data-engineer | условия использования эфемерид JPL SSD / NAIF (страница со ссылки на `https://ssd.jpl.nasa.gov/` и `https://naif.jpl.nasa.gov/`) | 1–2 страницы | можно ли хранить и распространять выдержку |
| 4 | data-engineer | документация Skyfield `https://rhodesmill.org/skyfield/`: `almanac.html`, `planets.html` (выдержки), `time.html`, журнал изменений | 3–4 страницы | F10, горизонты `find_risings`, версии |
| 5 | data-engineer | USNO: `https://aa.usno.navy.mil/data/api` и страница определений восхода/захода и сумерек | 2 страницы | F9 |
| 6 | data-engineer | USNO «Sun or Moon Rise/Set Table for One Year», 2026, 44.8233 N, 20.4503 E, пояс 0: восход/заход Солнца, Месеца, гражданские, навигационные, астрономические сумерки | 5 | эталоны R1–R8 |
| 7 | data-engineer | USNO API `rstt/oneday` (`coords=44.8233,20.4503`, `tz=0`) для R1–R8 и двух суток R8 | ≤ 10 | кульминация Месеца, проверка годовых таблиц |
| 8 | data-engineer | USNO: фазы Месеца 2026 (`api/moon/phases/year?year=2026`) и таблица освещённости 2026 | 2 | AC-7, AC-8 |
| 9 | data-engineer | JPL Horizons API (`https://ssd.jpl.nasa.gov/api/horizons.api`): 5 планет, `CENTER='coord@399'`, `SITE_COORD='20.4503,44.8233,0'`, `QUANTITIES='4'`, `APPARENT=AIRLESS`, `TLIST` эталонных моментов; кульминации | ≤ 10 (+ резерв 2) | AC-9 |

Итого: PyPI — до 8 загрузок; JPL — 1 файл (+ до 14 запросов Horizons); USNO — до 19; документация — до 8 страниц. **Не нужны:** Mars API, 7Timer, Open-Meteo, adrb.org, timeanddate (условия запрещают автоматический сбор — **не проверено**, поэтому не используется), GitHub (пуш — отдельное «ок»). После этапа сайт не делает сетевых запросов ради неба: `refresh_sky` работает без сети.

## 10. Вопросы владельцу
1. **Кэш и диапазон дат** (решения 1–2, ADR 0011). *Решено владельцем 2026-11-30:* прошлые ночи нужны, строки не удаляются, выбор — с 2025-01-01 до +60 ночей. Остаётся подтвердить способ досчёта: ежедневно `refresh_sky` пересчитывает 62 будущие ночи и досчитывает до 14 недостающих прошлых (архив заполнится сам за ≈ 50 дней), плюс разовый ручной `refresh_sky --from 2025-01-01`; прошлые строки после записи не пересчитываются (только `--recompute`). — Рекомендую да. Если досчитывать всё прошлое каждый день — ежедневный запуск выходит за 120 с, пока архив не заполнен; если только вручную — прошлые ночи, пропущенные из-за сбоя, остаются пустыми, пока кто-нибудь не запустит `--from`.
2. **Выдержка эфемерид 2025–2050 в git** (≈ 3 МБ) вместо полного файла 32 МБ в образе (решение 3). — Рекомендую да, если `data-engineer` подтвердит, что условия JPL это позволяют. Если нет — вариант Б: загрузка в `Dockerfile` и CI (текст — раздел 12.4) — это правки `Dockerfile` и `.github/` сверх разрешённых этапу 6, нужно отдельное «ок»; в dev файл кладётся вручную в каталог вне git. Нижняя граница выбора дат (2025-01-01) следует за началом выдержки.
3. **Месец в вердикте** (решение 14): пометка у дня — «Месец је на небу у време посматрања (осветљен 80%): леп циљ за телескоп…», вердикт не меняется. — Рекомендую А: в центре города Месец — главный объект для посетителей. Если Б (яркий Месец понижает «Посматрамо» до «Под знаком питања») — меняются одобренные правила этапа 4, новая причина `moon_bright`, правки таблицы 6.3.4 этапа 4 и `DATA-SOURCES.md`.
4. **Сумерки в прогнозе** (решение 15): строка «Потпуни мрак од 18:23», окно наблюдений не меняется. — Рекомендую да. Если окно должно начинаться не раньше конца астрономического сумрака — меняется одобренное окно этапа 4 (таблицы 6.3.1–6.3.2 этапа 4).
5. **Порог видимости планет:** ≥ 10° над горизонтом после конца гражданского сумрака (Солнце ниже −6°). — Рекомендую да. Если 5° — больше «видимых» Меркуриев и Венер у самого горизонта, которые с Калемегдана за зданиями не видны; если по окну наблюдений обсерватории — страница теряет смысл для дней без наблюдений.
6. **Планеты:** Меркур, Венера, Марс, Јупитер, Сатурн, без Урана и Нептуна. — Рекомендую да. Если с ними — +2 строки, порог видимости для них бессмыслен без телескопа (нужна пометка «само телескопом»).
7. **Направление — 8 сторон света** («југозапад»). — Рекомендую да. Если 16 — точнее, но «југ-југозапад» длиннее на 360 px.
8. **Меню:** «Небо» третьим, всего 11 пунктов. — Рекомендую да; группировку «Прогноза / Небо / Марс» — на этапе Д. Если не в меню — только блок на главной и ссылка из него, тест меню остаётся на 10.
9. **«Вечерас» до 06:00:** ночью страница показывает текущую ночь, с 06:00 — предстоящую. — Рекомендую да. Если смена в полночь — после 00:00 «вечерас» внезапно становится следующей ночью.
10. **Исключение из зон:** `data-engineer` пишет эталоны в `tests/fixtures/sky/` (это зона `qa-engineer`), `qa-engineer` их только читает. — Рекомендую да. Если нет — `qa-engineer` переносит файлы из отчёта `data-engineer`, лишний шаг.
11. **Горизонт уровня моря** (высота 0 м, как у USNO), без поля высоты в настройках. — Рекомендую да: так сверяется с эталоном; реальный горизонт всё равно закрыт городом.
12. *Снят (уточнение тимлида 2026-11-30):* этап 7 на паузе, пересборка dev-образа ни с кем не конфликтует — `uv add`, затем `up -d --build` (решение 21).
13. **Внешние запросы раздела 9** — одним «ок». — Если запросы к USNO/Horizons не одобрены, сверки с эталоном нет, AC-4…AC-10 не выполнены и «Готово, когда» не закрывается; если не одобрена загрузка эфемерид — этап не начинается.
14. **Архив прогноза** (решение 24, 6.10): сохраняется последний прогноз **до начала окна** наблюдения (запись обновляется при каждом обновлении прогноза, пока окно не началось, потом заморожена); пишут команды прогноза; ночи без данных (`no_data`) и без наблюдений не сохраняются; на сайте архив пока не показывается. — Рекомендую да. Если нужна вся история за три дня до ночи — отдельная строка на каждое обновление (≈ 24–30 строк на ночь), модель и AC-49…AC-51 меняются; если «прогноз на момент решения» в фиксированный час — ждём ответа общества (вопрос 23 в `CONTENT.md`) и добавляем строку `crontab`.

## 11. Расхождения документов и кода (сторону не выбираю)
Отметки о закрытии — architect, 2026-11-30, после «ок» и написания кода.
1. Задание на спецификацию: «меню сейчас из 9 пунктов»; в коде — 10 (F4). Спецификация считает от 10. — **Закрыто** (меню — 11 пунктов, `nav-sky`).
2. `DATA-SOURCES.md` (Skyfield): «эфемериды скачиваются при сборке образа»; `Dockerfile`, строка 39: «downloaded in stage 6»; `PLAN.md`: «DE440s в образе». Рекомендация 3 — выдержка в репозитории (в образ попадает через `COPY . .`); при «ок» тексты меняют `data-engineer` (`DATA-SOURCES.md`), `backend-dev` (комментарий `Dockerfile`, 6.5), тимлид (`PLAN.md`, если нужно). — **Закрыто** для `DATA-SOURCES.md` (выдержка, «больше не так»), `Dockerfile` (новый комментарий), `ARCHITECTURE.md` §2. **Открыто:** `PLAN.md`, этап 6, пункт 1 — «эфемериды DE440s в образе (не качаются во время запроса)» — по смыслу верно (выдержка попадает в образ через `COPY . .`), формулировку решает тимлид.
3. `ARCHITECTURE.md` §6: Skyfield — «раз в сутки + **по запросу на дату**»; рекомендация 1 — страница не считает, дата — только из таблицы. — **Закрыто** (§6, строка таблицы и поток «Небо»).
4. `ARCHITECTURE.md` §2: «при необходимости Astropy» — не нужен. — **Закрыто** (§2).
5. `DATA-SOURCES.md`: «высоту и азимут планет **в окне наблюдений**»; рекомендация 10 — вся тёмная часть ночи (окно наблюдений — только в пометке прогноза). — **Закрыто** (`DATA-SOURCES.md`, раздел Skyfield, переписан `data-engineer`).
6. `DESIGN.md`, расхождение 3 (`#soon` в шаблоне) — закрывается этим этапом. — **Закрыто в коде** (`templates/home.html` без `#soon`); сам текст расхождения в `DESIGN.md` остаётся до правки `designer` (этап Д).
7. `ARCHITECTURE.md`, `PLAN.md`, `.env.example` изменены в рабочем дереве и не закоммичены — не трогаю; правки `ARCHITECTURE.md` — после «ок» и после коммита этих изменений. — **Закрыто:** `ARCHITECTURE.md` поправлен поверх незакоммиченной правки тимлида (§7, адрес Mars API — сохранён) по заданию тимлида; §2, §3, §4, §6, §8, §9, §10.

## 12. Инфраструктура: что делает этап 6, тимлид и этап 7
Уточнение тимлида 2026-11-30: этап 7 на паузе, проект только локальный.

**12.1 Этап 6, `backend-dev`** (точный текст — 6.5): строка `refresh_sky` в `infra/crontab` и комментарий вместо строки 39 `Dockerfile`. Других правок `Dockerfile`, `docker-compose*.yml`, `.github/` нет; CI (`.github/workflows/ci.yml`) не меняется — выдержка есть в checkout.

**12.2 Тимлид — `.env.example`**, строка:
```
# SKYFIELD_EPHEMERIS_PATH=/app/apps/sky/data/de440s-excerpt.bsp  # default; override only for a full ephemeris file
```

**12.3 Этап 7 (задачи, когда он продолжится).**
- `.dockerignore` — `apps/sky/data` не исключать (сейчас не исключён; проверить после правок этапа 7).
- Развёртывание демо — после `migrate` один раз `python manage.py refresh_sky --from 2025-01-01` (будущее + весь архив прошлых ночей), иначе «Небо вечерас» пусто до 01:17 UTC; в чек-лист демо.
- Замер размера образа до и после `numpy`/`skyfield`.

**12.4 Только при варианте Б вопроса 2 (полный файл в образе) — отдельное «ок» владельца.** Вместо комментария 6.5 в `Dockerfile`:
```dockerfile
# Skyfield ephemeris: JPL DE440s, verified by sha256 (ADR 0011).
FROM python:3.13-slim AS ephemeris
ARG DE440S_SHA256=<sha256 from apps/sky/data/README.md>
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL -o /de440s.bsp https://ssd.jpl.nasa.gov/ftp/eph/planets/bsp/de440s.bsp \
    && echo "${DE440S_SHA256}  /de440s.bsp" | sha256sum -c -
```
в стадии `base`: `COPY --from=ephemeris /de440s.bsp /opt/skyfield/de440s.bsp` и `ENV SKYFIELD_EPHEMERIS_PATH=/opt/skyfield/de440s.bsp`; в CI — шаг загрузки с той же проверкой и `actions/cache` по sha256, `SKYFIELD_EPHEMERIS_PATH` в `env` задания `tests`; в dev — файл в каталоге вне git и переменная в compose.
