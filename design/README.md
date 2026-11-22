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

## Этап 3: события и блог

Макеты: `events.html` (список, `page-events`), `events-archive.html` (архив, `page-events-archive`), `event.html` (карточка, `page-event`), `blog.html` (список + вариант страницы тега `page-tag` в блоке `mock-only`), `post.html` (запись, `page-post`), `home.html` (обновлена). Состояния, которых нет в основной странице, показаны в `<aside class="mock-only">` в конце (переносить не нужно). Проверено в Chromium (Playwright): 360 и 1280 px, светлая и тёмная, горизонтальной прокрутки нет, меню из 8 пунктов на 960 px помещается в одну строку.

### Меню (8 пунктов, спецификация 6.6)
Почетна, Догађаји (`nav-events`), Блог (`nav-blog`), Распоред, Цене, Телескопи, О друштву, Контакт. До 960 px — кнопка «Мени» и вертикальный список 8 × 44 px; с 960 px — в строку; между 960 и 1100 px отступ ссылок уменьшен (`--s2`), с 1100 — `--s3`. Макеты этапа 1–2 (`about`, `schedule`, `telescopes`, `section`) оставлены с 6 пунктами (не в зоне задачи); эталон меню — новые файлы.

### Компоненты и классы
| Компонент | Классы / data-testid | Примечание |
|---|---|---|
| event-filter | `nav.event-filter` `event-filter`; ссылки `event-filter-all`, `event-filter-<kind>` | `ul` из ссылок-«таблеток» (44 px), текущая — `aria-current="page"`, заливка акцентом; `aria-label` «Врста догађаја» |
| event-card (partial `events/_event_card.html`) | `article.card.event-card` `event-card`, `data-kind`, `data-status` | внутри `.cover` (только если есть обложка, `<img class="cover">`) и `.body`: `ul.badges` (`.badge.badge-kind` + `.badge.badge-cancelled` `event-cancelled`), `h3 > a`, `p.when > time[datetime]` (начало, со смещением), `p.where`, `p.summary` (необязателен). Одна ссылка на карточку: `h3 a::after` растягивается на всю карточку; фокус показывается на карточке (`:has(a:focus-visible)`). Отменённое: дата серая и зачёркнута, метка «✕ Отказано» (иконка + текст + цвет). Ставится в `ul.event-list` (1 колонка; 2 с 720 px; на главной 3 с 960 px) |
| post-card (`blog/_post_card.html`) | `article.card.post-card` `post-card`, `data-kind` (`news`/`blog`) | `.badge-kind` «Вест»/«Блог», `h3 > a`, `p.meta > time[datetime] data-testid="post-date"` («20. новембар 2026», золотой), `p.excerpt`; опциональная `.cover`. Список `ul.post-list` |
| calendar-subscribe | `section.card.calendar-subscribe`; `calendar-subscribe` (`<a href="webcal://…">`, `.btn`), `calendar-download` (`<a href="https://…/dogadjaji.ics">`, `.btn.secondary`) | `.btn-row`: на 360 кнопки в столбец, с 720 в ряд |
| events-archive-link, events-empty | `a` в `p.link-row`; `.empty-state` | пустое: текст + ссылка на архив |
| pagination (`components/pagination.html`) | `nav.pagination` `pagination`; `a.prev[rel=prev]` `page-prev`, `a.next[rel=next]` `page-next`, `span.status[aria-current=page]` «Страна N од M» | недоступные «Претходна/Следећа» — `span.disabled[aria-hidden]` без `data-testid` (то есть `page-prev` на первой странице и `page-next` на последней в DOM нет); на 360 строка статуса сверху, кнопки внизу в ряд |
| tag-list | `ul.tag-list` `tag-list`; `a` `tag-link` | в блоге — внутри `.blog-tools` с ссылкой `rss-link` (`<a>` «RSS: пратите нове записе»); на записи — `post-tags` |
| event-detail | `article.event-detail[data-kind][data-status]`; `figure.cover-figure` `event-cover`; `dl.card.event-facts` (ряды `.row`: Када `event-when`, Где `event-location`, Цена `event-price`); `.event-actions`; `.rich-text.event-description` `event-description` | цена: «200 дин.» + `span.note`, или «бесплатно»; ряд не выводится, если значения нет; «Пријава» — `a.btn` `event-registration` (primary); кнопки календаря — `a.btn.secondary` `event-google-link` и `event-ics-link` в `.btn-row` под заголовком «Додај у календар» (`h2`); у отменённого и прошедшего кнопок календаря нет |
| rich-text | `.rich-text` | типографика для санитизированного HTML (`p, br, strong, em, a, ul, ol, li, h2, h3, blockquote`), ширина 42em, line-height 1.7, цитата — серифная курсивная с полосой акцента слева. Заголовки внутри текста — только `h2`/`h3` (`h1` на странице один) |
| post-detail | `article.post-detail`; `figure.cover-figure` `post-cover`; `p.post-meta` `post-meta` (бейдж типа, `time`, «Аутор: …»); `.rich-text` `post-body`; `section.post-tags` | автор и теги — необязательны |
| home-events / home-posts | `section.home-events` `home-events`, `section.home-posts` `home-posts`; `.section-head` (h2 + ссылка «Сви догађаји»/«Сви записи») | до 3 карточек; в `home-events` ниже ссылка на архив; пустые: `.empty-state` `home-events-empty` (текст + ссылка на архив), `home-posts-empty`. Блоки остаются на главной и при пустом списке |
| Общее новое | `.page-head`, `.section-head`, `.link-row`, `.breadcrumbs ol`, `.back-link`, `.cover`, `.btn-row` | `.cover-placeholder` — только макет (штриховка); в шаблоне `<img class="cover" alt="{{ cover_alt }}" width height loading="lazy">`, 16:9, `object-fit: cover` |

### Решения по вёрстке
- Формат даты — по 6.3.2: «Субота, 28. новембар 2026, 19:00–21:00» и «27. новембар 2026, 18:00 – 29. новембар 2026, 14:00». `<time datetime>` — начало со смещением (+01:00 / +02:00).
- В карточках цена не показывается (только в карточке события), обложка — по желанию.
- Блок `#soon` в `home.html` отсутствовал (в макете главной после этапа 1 его уже нет, только блок событий-заглушек): заменён на `home-events` и `home-posts`; порядок на главной: вердикт, «Када и колико кошта», события, записи, небо, Марс.
- Все кнопки — `<a>`; тексты длинные, кнопка переносит строку (`line-height 1.3`), на 360 кнопки полной ширины.
- Контраст — токены этапа 1; новых цветов нет (метка «Отказано» — `--no`, даты — `--gold`).

### Тексты, которых нет в спецификации 6.6 (frontend-dev выносит в gettext, content-editor переводит)
«Календар догађаја» + абзац блока подписки; «Преузми календар (.ics)» (`calendar-download`); «Архива прошлих догађаја»; «Прошли догађаји»; «Ознаке»; «RSS: пратите нове записе»; «Страна N од M», «Претходна», «Следећа»; «Када», «Где», «Цена», «Додај у календар»; «Аутор»; «Сви догађаји», «Сви записи», «Новости и блог», «Најближи догађаји»; «← Сви догађаји», «Ознака: %(name)s»; хлебные крошки «Путања»; описания видов («Курс», «Предавање», «Посматрање», «Астрономски викенд», «Скупштина», «Остало»; «Сви»).

### Открытые вопросы (этап 3)
1. «Пријава» у отменённого и прошедшего события: в макете скрыта (спецификация говорит только о кнопках календаря). Подтвердить.
2. У отменённого события нет отдельной плашки-объяснения, только метка рядом с типом; нужна ли фраза «Овај догађај је отказан»?
3. Страница тега без видимых записей: в макете — то же `posts-empty` со ссылкой на блог; непубликуемый/несуществующий тег — 404.
4. Фильтр событий по типу и архив: «Остало» и пустые типы показываются всегда (ссылки без проверки наличия событий); пустой результат — `events-empty`.
5. Подписка по `webcal://` не работает в веб-версиях Google/Outlook (нужен публичный URL, этап 7) — в тексте блока это не оговорено.
6. Обложки списка: в карточках события обложка сверху на всю ширину (16:9); при отсутствии — карточка без картинки, заглушек нет (как у телескопов).

## Этап 4: прогноз для наблюдений

Макеты: `forecast.html` (`page-forecast`, новый), `home.html` (обновлена: блок `forecast-verdict` после hero, меню из 9 пунктов). Состояния — в `<aside class="mock-only">` (переносить не нужно). Проверено в Chromium (Playwright): 360, 960 и 1280 px, светлая и тёмная; горизонтальной прокрутки страницы нет (таблицы — внутри `.table-wrap`); внешних запросов нет; меню из 9 пунктов на 960 px — в одну строку. Данные Калемегдана условные (S1 из спецификации: пятница 27 и суббота 28.11.2026).

### Меню (9 пунктов)
Почетна, **Прогноза (`nav-forecast`, второй)**, Догађаји, Блог, Распоред, Цене, Телескопи, О друштву, Контакт. С 960 px отступ ссылок `--s2` (до 1100 px), дальше `--s3`; до 960 — «Мени» и столбец 9 × 44 px. Эталон — `home.html` и `forecast.html`; остальные макеты этапов 1–3 оставлены со старым меню.

### Компоненты и классы
| Компонент | Классы / data-testid | Примечание |
|---|---|---|
| forecast-verdict (виджет, `sky/_home_forecast.html`) | `section.forecast-verdict` `forecast-verdict`; `h2` «Да ли посматрамо?»; `ul.forecast-days`; `a` `forecast-link` в `p.forecast-more`; затем `forecast-sources` | сразу после hero; не в `#soon` |
| forecast-day (partial `_forecast_days.html`, общий для главной и страницы) | `li.card.forecast-day` `forecast-day`, `data-date`, `data-verdict` (`go`/`maybe`/`no_go`/`no_data`/`no_session`) | внутри: `.day-head` (`h3.forecast-day-name` `forecast-day-name` + `span.verdict-badge` `verdict-badge`), `p.forecast-window` `forecast-window` (нет окна — элемент не выводится), `ul.verdict-reasons` `verdict-reasons` > `li` `verdict-reason` `data-reason`; на странице ещё `.forecast-tables`. Левая полоса 6 px в цвете вердикта (на `no_data`/`no_session` — пунктир) |
| verdict-badge | `.verdict-badge` + `.verdict-ok` / `.verdict-maybe` / `.verdict-no` / `.verdict-neutral` | иконка в `<span aria-hidden>` + текст: `go` ✓ Посматрамо; `maybe` ? Под знаком питања; `no_go` ✕ Не посматрамо; `no_data` … Још нема прогнозе; `no_session` – Нема јавног посматрања. `neutral` — `--muted` и пунктирная рамка. Цвет не единственный признак |
| forecast-tables | `.forecast-tables` > `.table-wrap[role=region][tabindex=0][aria-labelledby=caption-id]` > `table.forecast-table` | у `.table-wrap` фокус виден (прокрутка клавиатурой); первый столбец (`th scope=row`) липкий; `min-width: 36rem` → на 360 px прокрутка внутри обёртки; `p.scroll-hint` «Табела се помера удесно.» только < 720 px. Показываются только при `go`/`maybe`/`no_go` |
| таблица Open-Meteo | `forecast-hours-open-meteo`; строки `tr` `forecast-hour` (`data-time` ISO UTC), `th scope=row` > `time[datetime со смещением]` | столбцы: Време, Укупно (`td.cloud-cell` `cloud-cell` `data-level`), Ниски / Средњи / Високи (`td.cloud-cell` с `data-layer="low|mid|high"` и `data-level`, без testid), Ветар m/s и Падавине mm (`td.num`, на `sr` запятая) |
| таблица 7Timer | `forecast-points-7timer`; строки `tr` `forecast-point` (`data-time`) | столбцы: Време, Облачност (`cloud-cell`), Seeing «3 · добар», Прозрачност «3 · добра», Ветар m/s, Падавине («нема»…). Под таблицей `p.scale-note` — подписи шкал (1 — лучше) |
| cloud-cell (полоска) | `td.cloud-cell[data-level="0".."10"]` | число + полоска 6 px: `td::after` с `linear-gradient`, ширина — `--fill` из селектора по `data-level` (11 правил). Без JS и без `style=` |
| forecast-sources (partial `_sources.html`) | `.card.forecast-sources` `forecast-sources` | порядок: `p.forecast-stale` `forecast-stale` (только если есть `stale`), `ul.source-updates` > `li` `source-updated` (`data-source`, `data-state` `fresh`/`stale`/`missing`; иконка ✓ / ⚠ / – — в CSS `::before`, текст по 6.3.5 без иконки), `p.sources-label` «Извори прогнозе:», `ul.source-links` (`source-link-7timer`, `source-link-open-meteo`, `source-license-open-meteo`), `p.forecast-disclaimer` `forecast-disclaimer`. На странице дополнительно `p.note` «Подаци Open-Meteo.com су под лиценцом CC BY 4.0.» |
| forecast-empty | `.empty-state` `forecast-empty` | «Прогноза тренутно није доступна.»; ниже всегда `forecast-sources` (`missing` ×2) со ссылками и оговоркой |

На странице: `h1` «Прогноза за посматрање» + `.lead`; `section.block` с `h2` «Најближа посматрања» (дни), `section.block` с `h2` «Извори и ажурност» (источники). На главной — без `h2` у источников. Название дня — `h3` и там и там.

### Состояния (в `mock-only` `forecast.html` и `home.html`)
Пять состояний дня; два источника — свежие; «один источник» (7Timer `missing` → `maybe` + `single_source`); устарело (`forecast-stale`, 7Timer `stale`, вердикты и таблицы остаются); кеш пуст. «Источник недоступен» для посетителя выглядит как `stale` (спец. решение 26: текст ошибки не показывается). Длинный случай: `maybe` с четырьмя причинами.

### Решения по вёрстке
- Полоски облачности — серо-синий `--muted` по треку `--surface-2` с контуром; число всегда рядом (контраст текста — токены этапа 1).
- Классы вердикта на бейдже оставлены из этапа 1 (`.verdict-no`, не `-no_go`); `data-verdict` на карточке — состояние (`no_go`). Старые `.forecast-verdict ul/li/.day/.why` удалены; причина — `.verdict-reasons li`.
- Новых цветовых токенов нет.
- Все стили этапа 4 — в блоке «Stage 4 additions» `<style>` обоих макетов (переносить в `main.css`).
- Дни с одним и тем же `data-date` в `mock-only` повторяются: это только макет.

### Тексты вне 6.6 (в gettext, content-editor переводит)
«Најближа посматрања» (h2 дней), «Извори и ажурност» (h2 источников), «Табела се помера удесно.», «Подаци Open-Meteo.com су под лиценцом CC BY 4.0.», лид страницы («Да ли ће небо бити ведро у петак и суботу? Процена за јавно посматрање у опсерваторији на Калемегдану: облаци, ветар, seeing и прозрачност.»), заголовки столбцов «Ветар, m/s» в таблице 7Timer, подпись шкал («Скала: 1 је најбоље, 8 најлошије. Seeing: … Прозрачност: … Време је локално (Београд); тачка 7Timer важи за ±1,5 сат.»), «CC BY 4.0» (текст ссылки), `aria-label` «Само за макет» не переносить.

### Отступления от спецификации и вопросы (этап 4)
1. **Ветер в таблице 7Timer** — по заданию есть столбец «Ветар, m/s» (нижняя граница кода), но `PointRow` в 6.6 поля `wind_speed` не содержит. Нужно добавить поле или убрать столбец.
2. Для строк таблицы 7Timer введён `data-testid="forecast-point"` (в 6.7 не назван); слои облачности — `data-layer`, без testid.
3. `.table-wrap` получил `role="region"`, `tabindex="0"`, `aria-labelledby` (прокручиваемая область должна быть доступна с клавиатуры; axe).
4. Ссылка 7Timer в макете — `http://www.7timer.info/` (зависит от итога проверки HTTPS data-engineer).
5. «Прогноза за 20:00–23:00» — окно прогноза, не часы работы; подтвердить владельцу вместе с вопросом 5 спецификации (3 часа по умолчанию).
6. Неразрывный пробел в `timesince` (F13) на вёрстку не влияет.

## Этап 5: Марс сегодня

Макеты: `mars.html` (`page-mars`, новый), `home.html` (обновлена: блок `mars-strip` переделан, меню из 10 пунктов). Состояния — в `<aside class="mock-only">` (переносить не нужно). Проверено в Chromium (Playwright): 360, 960, 1280 px, светлая и тёмная; горизонтальной прокрутки нет, внешних запросов нет, цели касания >= 44 px (кроме растянутых ссылок карточек событий этапа 3). Снимки — inline-SVG-заглушки (data URI), в шаблоне — `<img>` с превью из `/media/mars/…`. Солы, даты, камеры и `credit` — условный пример (набор M1 из спецификации). В `#soon` Марса в макете нет (блока `#soon` в макете нет с этапа 3).

### Меню (10 пунктов)
Почетна, Прогноза, **Марс (`nav-mars`, третий)**, Догађаји, Блог, Распоред, Цене, Телескопи, О друштву, Контакт. Измерено на 960 px (отступ ссылок `--s2`): правый край последней ссылки 826 px из 944 (запас ~110 px), одна строка; на сербской латинице — 748, на английском — 726. На 1280 px — одна строка. **CSS менять не нужно**, порог 1100 px и сокращение подписей не требуются. Запас хватает на 11-й пункт («Небо», этап 6) только впритык — см. вопрос 1.

### Компоненты и классы
| Компонент | Классы / data-testid | Примечание |
|---|---|---|
| mars-photo (partial `mars/_photo.html`) | `figure.card.mars-photo` `mars-photo` (`data-api-id`, `data-rover`, `data-camera`); `img.mars-photo-img` `mars-photo-img`; в `figcaption`: `p.mars-photo-title` (`mars-photo-rover` · `mars-photo-sol`), `time.mars-photo-date` `mars-photo-date`, `p` `mars-photo-camera`, `p.credit` `mars-photo-credit`, `p.mars-photo-links` > `a` `mars-photo-link` и `a` `mars-photo-nasa-link` | `credit` всегда виден, текст «Аутор снимка: …». Ссылка NASA — только если есть. `<img>`: `width`/`height` из превью, `alt` «Ровер Персеверанс, сол 2032, MEDA Skycam», `loading="lazy"` (первый кадр страницы — без lazy, `fetchpriority="high"`), `decoding="async"` |
| вариант `compact` | `figure.mars-photo--compact` | главная: без времени (только дата) и без ссылки NASA; `img` 4:3 с `object-fit: cover`, подпись мельче |
| mars-photos | `ul.mars-photos` | страница: 1 / 2 (с 720) / 3 (с 960) колонки, `align-items: start`; главная: 2 колонки на 360, 4 с 720 |
| mars-rover (страница) | `section.mars-rover` `mars-rover` `data-rover`, `h2` = название ровера (`aria-labelledby`) | порядок: Персеверанс, Кјуриосити; пустой — `.empty-state` `mars-rover-empty` («Још нема снимака овог ровера.») |
| mars-freshness (partial `_freshness.html`) | `div.mars-freshness` > `p.mars-stale` `mars-stale` (только если есть `stale`) + `ul.mars-updates` > `li` `mars-updated` (`data-rover`, `data-state` `fresh`/`stale`/`missing`) | иконка ✓ / ⚠ / – в CSS `::before`, текст без иконки; на странице — под лидом, на главной — под снимками; при `stale` ⚠ + полужирный + рамка `mars-stale` (не только цвет) |
| mars-strip (главная) | `section.block.mars-strip` `mars-strip`; `.section-head` (`h2` «Марс данас» + `a.mars-link` `mars-link` «Сви снимци са Марса»); `ul.mars-photos`; `mars-freshness` | ссылка `mars-link` и редакция свежести остаются и при пустом блоке |
| mars-empty | `.empty-state` `mars-empty` «Снимци са Марса тренутно нису доступни.» | страница: вместо разделов роверов (`h1`, `mars-about` и строки `missing` остаются); главная: в блоке, остальное остаётся |
| mars-about | `p.lead.mars-about` `mars-about` | вводный текст страницы |

Корень страницы: `<main id="main" data-testid="page-mars">`; один `<h1>` «Марс данас»; разделы роверов — `<h2>`; у кадров заголовков нет (подпись в `figcaption`).

### Решения по вёрстке
- **Пропорции (закрывает расхождение 6 раздела 11 спецификации):** главная — сетка 4:3, `object-fit: cover` (кадры обрезаются по краям, это обзорная полоса); страница — естественные пропорции по `width`/`height` превью (научные кадры не обрезаем, сдвига вёрстки нет). Ширина контейнера одна, высоты карточек в строке разные (`align-items: start`).
- Дата кадра — золотой токен `--gold` (как даты событий); название камеры — полное имя `camera.name` без перевода.
- Ссылка «Снимак у Mars API» всегда, «На сајту NASA» только на странице и только при `source_link`; обе — обычные ссылки в строке `.mars-photo-links`, цель касания 44 px; картинка не ссылка.
- Свежесть — строкой на каждый ровер (как у прогноза), а не одной общей: видно, какой именно ровер отстаёт.
- Новых цветовых токенов нет; контраст — токены этапа 1. Все стили этапа — в блоке «Stage 5 additions» `<style>` обоих макетов (переносить в `main.css`; старые `.mars-strip .thumb/figure/figcaption/ul` удалены, заглушка `.thumb` и токен `--thumb` больше не нужны).
- Названия роверов — «Персеверанс», «Кјуриосити» (решение 7 спецификации); `alt` — «Ровер <имя>, сол N, <камера>».

### Тексты вне 6.6.3
Нет: все строки макета есть в таблице 6.6.3. Заголовок страницы и блока — «Марс данас» (есть). Пометка «Само за макет» не переносится.

### Открытые вопросы (этап 5)
1. Меню из 10 пунктов помещается на 960 px с запасом ~110 px; 11-й пункт («Небо», этап 6) ещё влезет по ширине на латинице, но на сербской кириллице будет впритык — группировку «Прогноза / Марс / Небо» решать на этапе 6.
2. Один блок свежести на странице стоит под лидом, до снимков; если владельцу нужна строка внутри каждого раздела ровера — это перенос `mars-updated` в начало `section.mars-rover` без смены классов.
3. Карточки на странице разной высоты (кадры 1:1 и 4:3 в одной строке) — осознанно; выровнять по высоте можно только обрезкой, чего для страницы не предлагаю.
