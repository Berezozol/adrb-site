---
name: Сайт АДРБ
description: Тёплое общество людей, которое открывает телескоп для всех: тёмно-зелёный «дом», кремовая бумага, оранжевая кнопка; ночью — сливово-коричневый вечер на террасе. Научная строгость — в серифе и честных пометках.
colors:
  bg: "#FBF4E6"
  surface: "#FFFAF0"
  surface-2: "#F3E8D2"
  text: "#2A1F17"
  muted: "#5C4B3D"
  pri: "#1E4D3B"
  hero: "#1E4D3B"
  on-hero: "#FBF4E6"
  hero-muted: "#E3D9C0"
  act: "#F0A04B"
  on-act: "#2A1608"
  act-edge: "#8F4A08"
  date: "#7A3B1D"
  ok: "#1B6B3E"
  maybe: "#8A4B00"
  no: "#A3281F"
  border: "#C9B79A"
  focus: "#1E4D3B"
  bg-dark: "#221A1C"
  surface-dark: "#2E2326"
  surface-2-dark: "#3A2D31"
  text-dark: "#F7ECDD"
  muted-dark: "#D0BFAE"
  pri-dark: "#A7D6B4"
  hero-dark: "#36232C"
  on-hero-dark: "#F7ECDD"
  hero-muted-dark: "#D9C7B6"
  act-dark: "#F2A65E"
  on-act-dark: "#251508"
  act-edge-dark: "#F2A65E"
  date-dark: "#F2B88C"
  ok-dark: "#8FD9A8"
  maybe-dark: "#F4BC6A"
  no-dark: "#FFA39A"
  border-dark: "#6B555A"
  focus-dark: "#A7D6B4"
typography:
  display:
    fontFamily: "\"Source Serif 4\", Georgia, \"Noto Serif\", \"Times New Roman\", serif"
    fontSize: "3.2rem"
    fontWeight: 700
    lineHeight: 1.15
  headline:
    fontFamily: "\"Source Serif 4\", Georgia, \"Noto Serif\", \"Times New Roman\", serif"
    fontSize: "2.8rem"
    fontWeight: 700
    lineHeight: 1.15
  title:
    fontFamily: "\"Source Serif 4\", Georgia, \"Noto Serif\", \"Times New Roman\", serif"
    fontSize: "1.5rem"
    fontWeight: 700
    lineHeight: 1.15
  subtitle:
    fontFamily: "\"Source Serif 4\", Georgia, \"Noto Serif\", \"Times New Roman\", serif"
    fontSize: "1.15rem"
    fontWeight: 700
    lineHeight: 1.15
  body:
    fontFamily: "\"Source Sans 3\", \"Segoe UI\", system-ui, -apple-system, Roboto, \"Helvetica Neue\", Arial, sans-serif"
    fontSize: "1.0625rem"
    fontWeight: 400
    lineHeight: 1.55
  label:
    fontFamily: "\"Source Sans 3\", \"Segoe UI\", system-ui, -apple-system, Roboto, \"Helvetica Neue\", Arial, sans-serif"
    fontSize: "0.9rem"
    fontWeight: 600
    lineHeight: 1.4
rounded:
  sm: "8px"
  md: "16px"
  lg: "24px"
  pill: "999px"
spacing:
  s1: "4px"
  s2: "8px"
  s3: "12px"
  s4: "16px"
  s5: "24px"
  s6: "32px"
  s7: "48px"
  s8: "64px"
components:
  button-primary:
    backgroundColor: "{colors.act}"
    textColor: "{colors.on-act}"
    rounded: "{rounded.pill}"
    padding: "8px 24px"
    height: "44px"
  button-secondary:
    backgroundColor: "transparent"
    textColor: "{colors.pri}"
    rounded: "{rounded.pill}"
    padding: "8px 24px"
    height: "44px"
  card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.md}"
    padding: "16px"
  answer:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.md}"
    padding: "16px"
  home-hero:
    backgroundColor: "{colors.hero}"
    textColor: "{colors.on-hero}"
    padding: "24px 0 0"
  site-footer:
    backgroundColor: "{colors.hero}"
    textColor: "{colors.on-hero}"
    padding: "32px 0"
  badge:
    backgroundColor: "transparent"
    textColor: "{colors.text}"
    rounded: "{rounded.pill}"
    padding: "0 12px"
    height: "28px"
  badge-kind:
    backgroundColor: "{colors.surface-2}"
    textColor: "{colors.text}"
    rounded: "{rounded.pill}"
    padding: "0 12px"
    height: "28px"
  verdict-badge-ok:
    textColor: "{colors.ok}"
    rounded: "{rounded.pill}"
    padding: "0 12px"
    height: "34px"
  verdict-badge-maybe:
    textColor: "{colors.maybe}"
    rounded: "{rounded.pill}"
    padding: "0 12px"
    height: "34px"
  verdict-badge-no:
    textColor: "{colors.no}"
    rounded: "{rounded.pill}"
    padding: "0 12px"
    height: "34px"
  filter-pill:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.pill}"
    padding: "0 16px"
    height: "44px"
  filter-pill-current:
    backgroundColor: "{colors.pri}"
    textColor: "{colors.bg}"
    rounded: "{rounded.pill}"
    padding: "0 16px"
    height: "44px"
  site-header:
    backgroundColor: "{colors.bg}"
    textColor: "{colors.text}"
    padding: "8px 16px"
  empty-state:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.md}"
    padding: "24px 16px"
---

# Design System: Сайт АДРБ — «Клуб»

Сводка направления 04 «Клуб» для Impeccable (этап Д3, 2026-12-01; направление выбрано владельцем, смена настроения одобрена). Значения токенов — во frontmatter (светлая тема — без суффикса, тёмная — `-dark`). **Источник правды — `design/README.md`**: если эта сводка с ним расходится, права она. Эталон вида — `design/concepts/04-klub/`. Ограничения проекта (внешние хосты, языки, контраст, 360 px) — `PRODUCT.md`.

## Overview

**Creative North Star: «Дом на Калемегдану»** (рабочее имя для Impeccable; владелец имя не утверждал). Сайт приглашает, а не информирует: «Дођите у петак — отворићемо вам телескоп». Тёмно-зелёный «дом» с силуэтом купола на горизонте, кремовая бумага, оранжевая кнопка-действие. Ночью — «вечер на террасе»: тёплый сливово-коричневый, не синий. Научная строгость держится на серифе в заголовках, цифрах и честных пометках («пример», «није потврђено», «ажурирано пре 5 сати»); источники и `credit` видны всегда.

Плотность — средняя: контейнер до 1120 px, шкала отступов кратна 4, один столбец на 360 px, 2–4 колонки карточек шире. Mobile-first: правила без медиазапросов — это 360 px. Первый экран главной отвечает на три вопроса: «смотрим сегодня?», «когда и сколько?», «что ближайшее?».

**Key Characteristics:**
- Две темы на одних токенах; светлая по умолчанию, тёмная — по `prefers-color-scheme` или переключателем.
- Плоский вид: глубина — оттенком поверхности и рамкой 1 px; тени для иерархии нет.
- Информация никогда не передаётся одним цветом: значок, текст, рамка.
- Цели касания >= 44 px; фокус — контур 3 px, offset 3 px.
- Состояния данных (свежие, устаревшие, нет, пусто) — часть системы.

## Colors

Палитра тёплая: кремовые поверхности, один зелёный (дом, ссылки), один оранжевый (кнопка-действие), коричневый для дат, три семантических цвета вердикта.

### Primary
- **Зелёный** (`pri`; тёмная — светлая мята `pri-dark`): ссылки, текущий язык и фильтр (заливка с текстом `bg`), значок логотипа, `focus`.
- **Дом** (`hero`): фон героя главной, шапки события и подвала; на нём текст — `on-hero`, лид — `hero-muted`, фокус — `on-hero`. В светлой теме `hero` = `pri`: `pri` и `text` на `hero` невидимы.

### Secondary
- **Оранжевая кнопка** (`act` + `on-act`, рамка 2 px `act-edge`): единственное главное действие на экране. В светлой теме `act-edge` обязателен (кнопка на кремовом — 1,95:1); в тёмной `act-edge` = `act`. `act-edge` же — полоса текущего пункта меню и обод Луны; `act` — освещённая часть Луны.
- **Дата** (`date`): даты событий, записей, встреч, годы жизни, дата кадра Марса. Не для кнопок и ссылок.

### Tertiary (вердикт и состояние)
- **`ok`** «смотрим»/«свежо»; **`maybe`** «под вопросом»/«устарело»; **`no`** «не смотрим»/«отказано». Только на `bg` и `surface`; на `surface-2` не использовать.

### Neutral
- `bg` (страница, шапка), `surface` (карточки, поля, карточка-ответ), `surface-2` (плиты, заголовки таблиц, hover, подложка бейджа типа), `text`, `muted` (подписи, `.note`, прошедшее; рамка поля ввода и штриховых состояний), `border` (декоративные границы, информации не несёт).

### Named Rules
**The Never-Colour-Alone Rule.** Вердикт, свежесть, текущий пункт — всегда значок и текст, рамка или полоса вторым признаком.

**The One-Orange Rule.** Оранжевая заливка — только `.btn` (главное действие) и Луна. Ссылки — зелёные, даты — коричневые.

**The Verdict-On-Light-Surfaces Rule.** Цвета вердикта ставятся только на `bg` и `surface` (светлая: `ok` на `bg` 5,96:1 — минимум системы).

Контраст текстовых пар >= 5,8:1 в обеих темах (таблица — `design/README.md`); не текстовые границы, несущие смысл, >= 3:1.

## Typography

**Заголовки:** Source Serif 4 (700, переменный), стек `"Source Serif 4", Georgia, "Noto Serif", "Times New Roman", serif` (`--font-head`).
**Текст:** Source Sans 3 (400 / 600 / 700, переменный), стек `"Source Sans 3", "Segoe UI", system-ui, -apple-system, Roboto, "Helvetica Neue", Arial, sans-serif` (`--font`).
Свои WOFF2 из `static/fonts/` (OFL, Reserved Font Name «Source»: файлы не менять, не урезать, не переименовывать), `font-display: swap`. Внешних хостов нет.

### Hierarchy
- **Display** (700, `clamp(1.8rem, 8.4vw, 3.2rem)`, 1,15): только `h1` героя главной.
- **Headline** (700, `clamp(1.7rem, 7.6vw, 2.8rem)`, 1,15): `h1` страниц.
- **Title** (700, 1,5 rem): `h2` блоков. **Subtitle** (700, 1,15 rem): `h3` карточек.
- **Body** (400, 1,0625 rem, с 720 px 1,125 rem, 1,55); `.lead` до 42em; `.rich-text` — line-height 1,7, до 42em, цитата — серифный курсив.
- **Label** (600, 0,85–0,95 rem): `.note`, подписи, `.badge`.
- Цифры: `lining-nums tabular-nums` на `body`. Заголовки `text-wrap: balance`, абзацы `pretty`, `overflow-wrap: anywhere` на заголовках, `break-word` на `body`; `hyphens` не включать.

### Named Rules
**The Serbian-Italic Rule.** При `lang="sr"` курсив кириллицы — сербские формы б г д п т. `lang` стоит на `<html>`; `locl` не отключать, `font-feature-settings` вслепую не задавать. Проверка — глазами (строка «бгдпт»).

**The Long-Word Rule.** Сербские и английские строки разной длины не ломают сетку: без фиксированной ширины под текст, кнопки переносят строку (`line-height: 1,25`).

## Layout

`.container` / `.wrap`: максимум 1120 px, боковой отступ 16 px. Блоки — `section.block` с верхним отступом 32–48 px; подвал — внешний отступ 64 px. Шкала `--s1…--s8` = 4, 8, 12, 16, 24, 32, 48, 64 px; других значений нет.

Брейкпоинты (min-width): **720** (2 колонки, body крупнее, лид героя виден, 4 снимка Марса в ряд); **960** (3 колонки телескопов и карточек); **1000** (меню `<nav>` вместо `<details>`, герой в две колонки, дни прогноза в две). Меню из 11 пунктов в одну строку не обязано помещаться: перенос допустим, прокрутки нет.

Герой главной: слева `h1` (+ лид с 720), справа карточка-ответ и строка «Најближе»; внизу силуэт-горизонт (inline-SVG, заливка `bg`, 46 px, с 1000 — 110 px). Шапка `hero` только у главной и страницы события; остальные страницы — `.page-head` на `bg`.

Горизонтальной прокрутки на 360 px нет; широкие таблицы (`.table-wrap`, `.forecast-tables`) прокручиваются внутри обёртки с `tabindex="0"` и видимым фокусом.

## Elevation & Depth

Плоско. Глубина — `bg` → `surface` → `surface-2` и рамка 1 px `border`; `hero` отделяется тоном. `box-shadow` — только inset-полоса текущего пункта меню (3 px `act-edge`) и разделитель липкой колонки таблицы.

### Named Rules
**The Flat-By-Default Rule.** Состояние (hover, текущий, устарело) показывается заливкой, рамкой или полосой, не тенью. Анимаций нет (hover кнопки — `brightness(1.06)`); `prefers-reduced-motion` отключает всё.

## Shapes

Радиусы: 8 (`sm`: фокус, переключатель темы, поля), 16 (`md`: карточки, плиты, рамки состояний), 24 (`lg`: резерв), 999 (`pill`: кнопки, бейджи, фильтры, теги, вердикт). Границы: 1 px `border` — карточки и таблицы; 2 px цветом вердикта — карточка дня прогноза; штриховые 2 px `muted` — пустое состояние, «нет данных»; 2 px `muted` сплошная — блок «Одржано»; 2 px `currentColor` — вердикт-бейдж и бейджи-признаки.

Фото и обложки: обложки 16:9, телескопы 4:3, кадры Марса — естественные пропорции на странице и 4:3 `cover` на главной. Рамок-заглушек под фото нет.

## Components

Имена совпадают с классами и `data-testid` (`design/README.md`).

### Buttons
- **Primary `.btn`:** `act`, текст `on-act`, рамка 2 px `act-edge`, пилюля, 700, >= 44 px, `padding 8 × 24`. Все кнопки — ссылки `<a>`; на 360 px — на всю ширину, с 720 — в ряд (`.btn-row`).
- **Secondary `.btn.secondary`:** прозрачный фон, текст и рамка 2 px `pri` (на `hero` — `on-hero`).
- **`.link`:** `pri`, 700, >= 44 px, справа стрелка.

### Header и меню
`.site-header` на `bg`: `.brand` (значок купола + «АДРБ» серифом, «од 1934.» с 720), `.language-switcher` (текущая — заливка `pri`), `.theme-toggle` (44 × 44). Меню: `nav.nav-desktop` (>= 1000 px, текущий — жирный + полоса `act-edge`), `details.nav-mobile` (< 1000 px, 2–3 колонки). Без JS (кроме темы).

### Hero и answer
`.home-hero` на `hero`; `.answer` — карточка на `surface` с рамкой 1 px: `p.today` (сегодня), `p.next-line` (`.verdict-badge` + «за петак»), `dl.facts` (время и цена по обсерватории и планетариуму), `p.sub` (ссылка `tel:`: «Време и цене проверите телефоном пре доласка: 011 303-2133»), `a.btn`. Под ней `a.nearest` («Најближе: …»). Ответ не зависит от прогноза: нет данных — «Прогноза за петак још није стигла …».

### Verdict и badges
- **`.verdict-badge`** `.verdict-ok|-maybe|-no|-neutral`: пилюля 34 px, рамка 2 px, значок SVG (✓ ? ✕) + текст.
- **`.badge`:** пометка 28 px; `.badge-kind` (`surface-2`), `.badge-public`, `.badge-now`, `.badge-cancelled`.

### Cards (`.card`)
`surface`, рамка 1 px, радиус 16, padding 16. `event-card`, `post-card`, `telescope-card`, `mars-photo` — без внутреннего отступа, `.body` 16 px; одна ссылка растянута на карточку (`h3 a::after`), фокус на карточке. Даты — `date`, 700; отменённое — `muted` с зачёркиванием и «✕ Отказано».

### Forecast-day
Рамка 2 px цвета вердикта (`no_data`/`no_session` — штриховая `muted`); `.day-head` — `h3` + `.verdict-badge` в каждой карточке; причины, `.forecast-sky` (плита `surface-2`), таблицы. Будни без прогноза: **одна строка** `.empty` вместо пустых карточек. Источники — компактная строка + ссылки >= 44 px (7Timer!, Open-Meteo.com, CC BY 4.0), всегда.

### Event «Одржано»
`.event-detail.is-held`: блок `.state` (`data-testid="event-held"`) — рамка 2 px `muted`, значок часов, «Одржано. Овај догађај је одржан.» и ссылки на предстоящие и календарь; дата и заголовок `muted`; кнопок календаря и «Пријава» нет. Страница события — шапка `.event-head` на `hero` со крошками и силуэтом.

### Sky
Страница `/nebo/`: `h1` без даты («Небо изнад Београда» / «… вечерас»), дата один раз под ним (`p.sky-date`); форма даты (`input[type=date]` 44 px, рамка 2 px `muted`); `dl.sky-events` (название слева, время справа); «(сутрадан)» внутри `<time>`, в том числе у момента фазы Луны и кульминации планеты. Глиф Луны `.moon-glyph`: освещённое `act`, тёмное `surface-2`, обод `act-edge`; процент и фаза — текстом. Блок на главной `sky-tonight`.

### Mars-photo
`figure.card.mars-photo`: кадр, подпись (ровер · сол `text` 700, дата `date`, камера `muted`), **`.credit` «Аутор снимка: …» всегда**, ссылки >= 44 px. Вариант `--compact` на главной: 4:3 `cover`. Свежесть `mars-freshness`: ✓ ⚠ – + текст; `stale` — рамка 2 px `maybe`. Логотипов NASA/JPL нет.

### Главная: новые разделы (Д3.2)
Порядок: герой с `.answer` → «Први пут» → прогноза → догађаји → «Постаните део друштва» → небо → Марс → вести → «Наши телескопи» → подвал.
- **`.home-first-visit`** (`home-first-visit`): `ol.steps` (`li.step`, `first-visit-step`; круг-номер 38 px `pri` с текстом `bg`, заголовок шага серифом) из данных часов и цен; рядом `figure.slot` (`first-visit-photo-slot`): штриховая рамка 2 px `muted`, фон `surface-2`, линейный рисунок купола, подпись «Фотографија — по одобрењу Друштва»; **скрыта на телефоне** (< 720 px). Нет часов обсерватории — раздела нет; шаг без данных не рисуется; шаг «Планетаријум» — только при наличии часов планетария.
- **`.home-membership`** (`home-membership`): панель `.member` на `surface-2`: цена членства `membership-price`, её заметка, «Износ и садржај чланарине нису потврђени.» (`membership-unconfirmed`), `.btn` «Питајте нас: телефон · e-mail» (`membership-ask`), ссылка «Све цене». Списка «для членов» нет. Нет цены — раздела нет. Рамка `.btn` на `surface-2`: `act-edge` 5,49:1 (светлая).
- **`.home-telescopes`** (`home-telescopes`): `.section-head` + `ul.scopes` (`home-telescope`): линейный значок `i-scope` 40 px `pri` + название. Нет телескопов — раздела нет.

### Footer
`.site-footer` на `hero`: название общества, «Од 1934.», `<address>`, часы, строка про `credit` и источники прогноза; ссылки `on-hero`, >= 44 px. Контакты на главной — только здесь.

### Tables, empty/stale states
`price-table`, `forecast-table`: настоящие `<table>`, заголовки `surface-2`; полоска облачности 6 px (`.cloud-cell`). `.empty-state`: штриховая 2 px `muted`. `mars-stale`, `forecast-stale`: рамка 2 px `maybe` + значок + текст.

## Do's and Don'ts

### Do:
- **Do** брать цвета, отступы, радиусы только из токенов; новые токены — после «ок» владельца и правки `design/README.md`.
- **Do** давать каждому состоянию и вердикту значок и текст, не только цвет.
- **Do** показывать `credit` под каждым снимком Марса и ссылки на источники прогноза всегда.
- **Do** держать цель касания >= 44 px и фокус 3 px с offset 3 px; на `hero` и в подвале фокус — `on-hero`.
- **Do** проверять правку на `sr`, `sr-latn`, `en`, в обеих темах, на 360 px; запас по длине строк — в вёрстке.
- **Do** оставлять датам `date`, кнопке — `act`, ссылкам — `pri`.

### Don't:
- **Don't** вводить звёздные фоны, «космические» градиенты, неон, стекло, рамки-заглушки под фото (единственное исключение — честная рамка `first-visit-photo-slot`, скрыта на телефоне).
- **Don't** подключать внешние шрифты, CDN, иконки и скрипты с чужих хостов; шрифты — только свои woff2.
- **Don't** ставить `ok/maybe/no` на `surface-2`, `pri` и `text` на `hero` (светлая).
- **Don't** передавать вердикт или предупреждение только цветом; **don't** вводить логотипы NASA/JPL, JS-фреймворки и сборщики.
- **Don't** использовать тени для иерархии, убирать `:focus-visible` и `prefers-reduced-motion`.
- **Don't** отключать `locl` и не подменять сербский курсив через CSS.

## Расхождения и пробелы (на 2026-12-02)

1. `design/*.html` (этапы 1–6) сохраняют старый синий/золотой вид; эталон нового вида — `design/concepts/04-klub/` и `design/README.md`. Макеты не перерисовываются в Д3.
2. Расхождения с наброском 04 сознательные и перечислены в `design/README.md` («Сознательные расхождения»): `.verdict-badge` вместо `.badge.v-*`, значок вердикта в каждой карточке дня, `p.sub` вне `dl`, имена `home-hero`/`nav-desktop`/`nav-mobile`/`btn.secondary`.
3. Разделы наброска «Први пут», «Постаните део друштва», «Наши телескопи» перенесены в Д3.2 (решение владельца 2026-12-02) — только из данных сайта; тексты не выдумываются, пустой раздел не рисуется.
4. Шрифты: файлы целиком (~1,1 МБ) — решение владельца 2026-12-02; subset не делаем.
5. `--r-lg` (24 px) объявлен как резерв; ни одно правило его пока не использует.
6. Логотип — набросок значка купола и текст «АДРБ»; векторный логотип общества — вопрос владельцу.
