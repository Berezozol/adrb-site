# Дизайн АДРБ

Макеты: `home.html` (главная), `section.html` (раздел «Опсерваторија», остался как образец `price-table` и `opening-hours`; в меню его больше нет), этап 2: `about.html`, `telescopes.html`, `schedule.html`. Один файл, CSS внутри, без CDN. В каждом макете вверху плашка `.mock-banner` «данные зашиты, не подключено к сайту» (в шаблон не переносить); имена, часы, сезоны и характеристики — пример. Mobile-first (360 px), контейнер до 1100 px. Открывать прямо в браузере.

Настроение: доверие, наука, спокойствие. Бумажный тёплый фон и синий акцент (светлая), глубокий сине-графитовый (тёмная); золото — только для дат и «Од 1934». Без звёздных фонов и градиентов-«космоса».

## Темы
Токены — CSS custom properties на `:root`. Порядок: светлая по умолчанию; `prefers-color-scheme: dark` включает тёмную, если на `<html>` нет `data-theme="light"`; `data-theme="dark"` включает тёмную принудительно. Переключатель пишет выбор в `localStorage['adrb-theme']`, инлайн-скрипт в `<head>` ставит `data-theme` до отрисовки (без мигания).

### Цвета (контраст WCAG, посчитан)
| Токен | Светлая | Тёмная | Роль / контраст |
|---|---|---|---|
| `--bg` | #f6f4ef | #0f1520 | фон страницы |
| `--surface` | #ffffff | #18212f | карточки, шапка, подвал |
| `--surface-2` | #ece9e1 | #202b3c | заголовки таблиц, hover |
| `--hero-bg` | #e4e9f1 | #141d2c | фон home-hero |
| `--text` | #1b2230 | #e8ecf3 | основной: 14.5 на bg / 13.7 на surface (тёмная 15.4) |
| `--muted` | #4a5466 | #a9b4c6 | второстепенный: 6.9 на bg (тёмная 8.7 на bg, 7.7 на surface) |
| `--accent` | #1d4f91 | #8db9f2 | ссылки, кнопки, фокус: 7.4 на bg, 8.1 на surface (тёмная 9.0 / 8.0) |
| `--on-accent` | #ffffff | #0f1520 | текст на акценте: 8.1 / 9.0 |
| `--gold` | #7a5a14 | #e3bf6e | даты, «Од 1934»: 5.8 на bg (тёмная 10.4) |
| `--ok` | #1b6a3b | #7fd69b | «смотрим»: 6.6 / 9.2 на surface |
| `--maybe` | #9a5400 | #f0b35c | «под вопросом»: 5.8 / 8.7 |
| `--no` | #a3322a | #ff9a92 | «не смотрим»: 6.9 / 7.9 |
| `--border` | #cfcabd | #33415a | границы (декор, не несёт информации) |
| `--focus` | = accent | = accent | контур фокуса 3 px, offset 2 px |

Все текстовые пары >= 5.8:1 (AA требует 4.5). Вердикт никогда не передаётся одним цветом: всегда иконка (✓ ? ✕) и текст.

### Типографика
- Текст: `system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif`, 16 px / 1.6.
- Заголовки: `Georgia, "Times New Roman", "Noto Serif", serif` (научно-журнальный тон; кириллица есть в системных).
- Размеры: h1 1.75 rem (>=720 px: 2.4; hero 1.9 / 2.8), h2 1.4 (1.7), h3 1.1, мелкий 0.8-0.9.
- Длинные слова: `overflow-wrap: break-word` на body, `anywhere` на заголовках, `hyphens: auto` (нужен корректный `lang` на `<html>`; для `sr` браузеры переносят ограниченно, поэтому запас в вёрстке, а не расчёт на переносы).
- Вариант веб-шрифта (не включён): Source Serif 4 для заголовков и Inter/Source Sans 3 для текста, оба с кириллицей и открытой лицензией (OFL); хостить самим в `static/fonts`, `font-display: swap`, только woff2 subset cyrillic+latin. Для сербской кириллицы проверить курсивные формы (б, г, д, п, т).

### Отступы, радиусы, размеры
- Шкала: `--s1..s8` = 4, 8, 12, 16, 24, 32, 48, 64 px.
- Радиусы: sm 6, md 10, lg 16 px.
- Контейнер 1100 px, боковой отступ 16 px. Цель касания `--tap` 44 px (кнопки, ссылки навигации, языки, ссылки подвала).
- Брейкпоинты: 720 px (сетки 2-3 колонки, mars-strip 4 в ряд), 960 px (меню в строку, без бургера).

## Компоненты (имена = BEM-подобные классы и шаблонные partial'ы)
| Компонент | Классы / data-testid | Примечание |
|---|---|---|
| site-header | `.site-header` `site-header` | лого-текст «АДРБ», главная навигация, языки, тема; <960 px меню сворачивается (кнопка `.menu-toggle`, без JS остаётся раскрытым) |
| language-switcher | `.language-switcher` `language-switcher`, `lang-sr`, `lang-sr-latn`, `lang-en` | три ссылки (не кнопки) на ту же страницу в другом языке; текущая `aria-current="true"`; `lang`/`hreflang` на ссылках |
| theme-toggle | `.theme-toggle` `theme-toggle` | кнопка, переключает `data-theme` и пишет в localStorage |
| home-hero | `.home-hero` `home-hero` | h1 — название общества; CTA «Посетите нас» ведёт к блоку часов и цен |
| forecast-verdict | `.forecast-verdict` `forecast-verdict` | список дней; модификаторы `.verdict-ok/-maybe/-no`; причина `.why`; строка `.updated` («Ажурирано пре …») при устаревших данных |
| event-card | `.event-card` `event-card` | `<article>`, `<time datetime>`, заголовок h3, ссылка «Детаљније» |
| mars-strip | `.mars-strip` `mars-strip` | 4 `<figure>`; подпись «Сол · камера» + `.credit` «NASA/JPL-Caltech» обязательна под каждым снимком; в макете серые заглушки; в шаблоне `<img>` с `alt` на двух языках, `loading="lazy"`, заданные width/height (aspect 4:3) |
| sky-tonight | `.sky-tonight` `sky-tonight` | `<dl>`: Месец (фаза, освещённость), видимые планеты, конец астрономических сумерек |
| price-table | `.price-table` `price-table` | настоящая `<table>` с `caption`, `scope`; суммы справа, `white-space: nowrap`; на узких экранах обёртка `.table-wrap` с горизонтальной прокруткой |
| opening-hours | `.opening-hours` `opening-hours` | `<dl>` с рядами `.row`; зимняя/летняя пометка в `.note` |
| site-footer | `.site-footer` `site-footer` | название, адрес (`<address>`), тел/e-mail ссылками, часы, соцсети, «Од 1934.» |
| Общее | `.card`, `.btn`, `.btn.secondary`, `.eyebrow`, `.note`, `.breadcrumbs`, `.skip` | |

## Этап 2: страницы и компоненты

### Меню (6 пунктов, спецификация 6.4) — во всех макетах
Почетна (`nav-home`), Распоред (`nav-schedule`), Цене (`nav-prices`), Телескопи (`nav-telescopes`), О друштву (`nav-about`), Контакт (`nav-contact`). Текущий — `aria-current="page"`. Меню 7 пунктов макета этапа 1 заменено.

### Формат суммы
«100 дин.» (с точкой, без разделителя тысяч): исправлено в `home.html` и `section.html`.

### Блок «Само за макет» (пустые состояния)
Блок `mock-only` (`<aside class="mock-only">`, пунктирная рамка) в конце страниц показывает пустые состояния; это не часть страницы. `data-testid` внутри него описывают реальную разметку пустого состояния, переносить сам блок не нужно.

### about.html — «О друштву» (`page-about`)
- `.history-section` (`history-section`): `<section aria-labelledby>`, `<h2>` = `title`, абзацы `<p>` (`linebreaks`), ширина 42em. Порядок — по `order`.
- `.people-list` (`<ul>`) внутри `<section data-testid="people-founders|people-presidents|people-board">` с `<h2>`: Оснивачи, Председници друштва, Управни одбор. Секция роли без людей не выводится.
- `.person-card` (`person-card`) = `.card` + `<article>`: `h3` имя, `.person-years` (`person-years`, золотой, `years_label`; пустой — элемент не выводится), `.bio`. С фото: `<img class="photo" alt="{{ name }}" width height loading="lazy">` слева (72 px, с 720 px — 96 px). Без фото: класс `.no-photo`, колонки нет, заглушек и инициалов нет.
- `about-empty`: `.empty-state`.

### telescopes.html — «Телескопи» (`page-telescopes`)
- `.telescope-list` (`<ul>`; 1 / 2 / 3 колонки на 360 / 720 / 960 px), в `<li>` — `.telescope-card` (`telescope-card`): `.card` без внутреннего padding, `<img class="photo">` (4:3, только если есть фото; `alt` = имя), `.body`: `h3`, `.badges` (список `.badge`), `dl.specs`, `.desc`.
- Метка «На јавним посматрањима»: `.badge.badge-public` с иконкой ✓ и текстом (не только цвет); при `is_public=False` не выводится. Рядом `.badge` с местом: «У опсерваторији» / «Преносни».
- `dl.specs`: Тип, Отвор (`102 mm`), Жижна даљина, Жижни однос (`f/10`), Монтажа, Година. Пустые поля — пара `dt/dd` не выводится; карточка может состоять из одного названия.
- `telescopes-empty`: `.empty-state`.

### schedule.html — «Распоред» (`page-schedule`)
- `.opening-hours` (`opening-hours`) — `.card`; внутри по объекту `<section class="venue" aria-labelledby>` с `h3` и `<dl>` рядов. Ряд `.row[data-current="true|false"]`: `dt` — дни (`days_label`), `.season` (подпись сезона), для текущего `.badge.badge-now` «Тренутно важи»; `dd` — время (`time_label`) и `.note` (примечание записи, например «Тачно време проверите телефоном»). Текущий ряд: полоса слева 4 px в акценте + фон `--surface-2` + бейдж (не только цвет); неактуальный — `--muted`.
- `.meeting-list` (`meeting-list`) → `li` → `.card.meeting-item` (`meeting-item`): `h3` название, `.when` (`recurrence` и время через запятую, золотой), `.where` (место), `.desc`. Пустые поля не выводятся.
- `hours-empty`, `meetings-empty`: `.empty-state` (+ телефон ссылкой `tel:` из `SiteSettings`).

### Новые общие классы
`.empty-state`, `.badge` (`.badge-public`, `.badge-now`), `.badges`, `.lead`, `.hours-summary` (`<ul>` в подвале: `<strong>Опсерваторија:</strong> Петак и субота, од 21:00`; testid `opening-hours-summary`), `.mock-banner`/`.mock-only` (только макет). CSS новых компонентов — в `<style>` макетов `about/telescopes/schedule`, блок «Stage 2 additions».

### Подвал и главная
- Подвал (все страницы): секция `f-hours` «Радно време» — `ul.hours-summary` с `data-testid="opening-hours-summary"`; цен в подвале нет.
- `home.html`: секция `#posetite` — `data-testid="home-visit"`: часы в виде `dl` `opening-hours-summary` + «Улазнице» с суммами «100 дин.» + ссылки на Распоред, Цене, Контакт.

### «Цене» и «Контакт» — собираются из готового (отдельных макетов нет)
- **Цене** (`page-prices`): `h1`, затем по группе `PriceGroup` — `h2` (категория) и `price-table` из `section.html` (`<table class="price-table" data-category="…">`, `caption`, `th scope="col"/"row"`, `.amount` справа «100 дин.», `.table-wrap`); `unit`/`note` — вторая строка в ячейке названия (`.note`). Нулевая цена — «бесплатно». Пусто — `.empty-state` `prices-empty` с телефоном. На главной та же разметка в кратком виде (`price_list` с `is_summary`) — суммы в карточке «Улазнице».
- **Контакт** (`page-contact`): `h1`; `.card.contact-list` (`contact-details`): `<address>`, телефон `tel:`, e-mail `mailto:`, реквизиты (`bank_account`, `pib`, `registration_number`) — `<dl>`, только заполненные; ссылка `.btn.secondary` на OpenStreetMap (`map-link`, `target` не менять, текст «Отвори на карти»); затем `opening-hours-summary` (как в `home.html`) и ссылка на «Распоред». Класс `.contact-list` в макетах пока не определён: стилизуется как `.card` с `dl` (по образцу `.opening-hours`) — frontend-dev добавляет в `main.css`.

## Заметки для frontend-dev
- Страницы начинаются со ссылки `.skip` «Пређи на садржај» на `#main`. Один `<h1>` на страницу; блоки — `<section aria-labelledby>`.
- Текущий пункт меню — `aria-current="page"`. Языковые ссылки в шапке остаются `<nav aria-label="Језик / Language">`.
- В макетах подписи и тексты — на сербской кириллице; для `/sr-latn/` транслитерирует middleware (ARCHITECTURE §5). Атрибут `lang` страницы: `sr`, `sr-Latn`, `en`. Заголовки навигации и «Тема»/«Мени» вынести в gettext.
- Тексты в `forecast-verdict`, `sky-tonight`, времена и даты событий в макете — примеры; реальные данные — из БД.
- Инлайн-скрипт темы в `<head>` нужен до CSS-отрисовки; если CSP запретит inline — вынести в файл с `nonce` или обычный `<script src>` без `defer`.
- Картинки только с разрешения общества (CONTENT.md, вопрос 4); пока у макета их нет, hero без фото.
- Фокус не отключать: `:focus-visible` с контуром 3 px во всех интерактивных элементах.
- Таблица цен и часы — из `PriceItem` / `OpeningHours`; зима/лето различаются (CONTENT.md, вопрос 1).

## Нужно подтвердить владельцу
1. Тон и палитра: тёплый бумажный фон + синий акцент + золото для дат.
2. Лого: пока текстовое «АДРБ»; нужен ли знак (например портрет/символ Бошковича) и есть ли у общества векторный логотип.
3. Время зимой/летом (20:00 / 21:00) и «петак и субота 20:00–22:00» в подвале и hero — вопрос 1 к обществу.
4. Соцсети в подвале (Facebook, Instagram, YouTube) — реальные аккаунты неизвестны, ссылки-заглушки.
5. Даты событий («Јесен», «Пролеће») и примеры вердиктов — условные; календарь придёт на этапе 3.
6. Веб-шрифт или системный стек (производительность против фирменного вида).
7. Порядок меню: «Свемир» (внешние данные: небо, Марс) стоит между «Блог» и «О друштву», как в задании.
