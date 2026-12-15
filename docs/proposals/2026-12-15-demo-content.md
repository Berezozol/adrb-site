# Доработка «Демо-наполнение»: фото, люди, лунный месяц — спецификация

Статус: одобрено владельцем 2026-12-15 (вопросы 1–7 §10 и внешние запросы §9 — по рекомендациям)
Автор: architect. База: `f8b2836` (+ незакоммиченные правки главной). Issue: нет (завести с меткой доработки, если владелец захочет).

## 0. Цель и границы
- **Цель:** правление АДРБ видит не болванку, а экземпляр «как будет»: фото людей, телескопов, обложки записей и снимки наблюдений на своих местах с автором и лицензией; биографии с проверяемыми фактами; Луна на 30 ночей вперёд с формой на каждый день и датами четырёх главных фаз.
- **Входит:**
  1. Поля авторства фото (автор, лицензия, источник) у `Person`, `Telescope`, обложек `Post` и `Event`, у `ObservationPhoto` (у него уже есть `credit`) и показ строки авторства везде, где показано фото.
  7. Обложки 6 демо-событий (`content/demo/events.json`, pk 101–106) — вопрос 3, одобрено.
  2. Демо-набор медиа: манифест `content/demo/media.json` (в git) + файлы `content/demo/media/…` (не в git, не в образе) + команда `load_demo_media` (загрузить / снять), включается только переменной `DEMO_CONTENT_ENABLED`.
  3. Сбор фото: собственные снимки общества с adrb.org и свободные файлы Wikimedia Commons — по списку §9 после «ок».
  4. Биографии 12 человек: проверяемые факты из adrb.org и Википедии, источник каждого факта записан; применение к существующей БД — `load_content --update`.
  5. «Месечеве мене»: на странице неба `/nebo/` — шкала 30 ночей, у каждой форма Луны по реальной освещённости, отмечены главные фазы с датой и временем, выбор дня показывает большую Луну этого дня; на главной — компактная строка «ближайшие четыре фазы» со ссылкой на шкалу.
  6. Портреты в списке председников (сейчас список `roll` фото не показывает).
- **Не входит:** обложки настоящих (не демо) событий и плакаты событий с adrb.org (плакат прошлого события на демо-событии выдавал бы себя за его афишу — Р8); миниатюры и `srcset` для фото общества (ADR 0006 — без миниатюр); журнал «Васиона»; объединение двух записей одного человека в одну (вопрос 2); перенос фото на боевой adrb.org (только после ответа клуба на К4).
- **Готово, когда:** все AC §2 зелёные; `/check` чистый; на dev после `load_content`, `load_content --demo`, `load_demo_media`, `refresh_sky` страницы `/sr/`, `/sr/o-drustvu/`, `/sr/teleskopi/`, `/sr/blog/`, `/sr/dogadjaji/`, запись наблюдения и `/sr/nebo/` показывают фото с авторством и лунный месяц (скриншоты: три языка, две темы, 360 px); `load_demo_media --remove` возвращает сайт к виду без демо-фото.

## 1. Факты
- **Дубли людей — не ошибка загрузки, а модель.** `Person.role` — одно значение на запись (`apps/society/models.py:96`). Николич и Димитриевич — и основатели, и председники, поэтому в `content/founders.json` по две записи: pk 1/3 и 2/4 (роли `founder`/`president`, у основателя `year_from`/`year_to` — годы жизни, у председника — срок; `help_text` поля `year_from`). Это записано в `content/README.md` («They also appear as presidents, so each has two records»). Страница «О друштву» (`apps/society/views.py:25-26`) показывает их в двух секциях. **Расхождение с задачей:** тимлид считает это дублем — сообщаю, сторону не выбираю (вопрос 2).
- **Фото на старом сайте — только с разрешения.** `docs/CONTENT.md`, «Правила переноса»: «Изображения — только с разрешения общества»; вопрос К4 не закрыт. План владельца (а) — брать собственные снимки общества с adrb.org. **Расхождение документа и плана** — вопрос 1. Известные файлы: `content/README.md`, разделы «Images (permission needed)» (≈ 17 файлов: обсерватория, планетарий, плакаты событий; рисунки статьи о Zeiss — исторические, права авторов/архивов). Снимок планетария `1280px-Belgrade_Planetarium_closeup…` — по имени с Wikimedia.
- **Поля фото сейчас.** `Person.photo`, `Telescope.photo` (+ `photo_width/height`) — без автора и лицензии. `Post.cover` + `cover_alt` (переводимое) — без автора. `Event.cover` (`apps/events/models.py:115`) + `cover_width`/`cover_height` + `cover_alt` (переводимое, `apps/events/translation.py`) — без автора; показ — `templates/events/_event_card.html` (список, архив) и `events/detail.html` (`event-cover`). Миграции `events`: только `0001`. Демо-событий 6 — pk 101–106, у всех `cover` пуст. `ObservationPhoto`: `image`, `caption`, `alt`, `credit` (обязательное, все три переводимые, `apps/blog/translation.py`) — без лицензии и источника. Все `save()` очищают метаданные (`sanitize_photo_upload`), предел 5 МБ и 50 Мп (`apps/core/images.py`). Миграции: `society/0001`, `blog/0002`.
- **Загрузка демо.** `load_content --demo` грузит `content/demo/{events,blog,observations}.json` рядом с основным контентом, проверяя занятые pk/slug; `_read_objects` запрещает непустые `photo`/`cover` и модели вне `ALLOWED_MODELS` (`ObservationPhoto` там нет) — фото через `loaddata` не загружаются. Записей: `Post` 6 (pk 1 — настоящая «Почетак лета 2026», pk 101–104 — демо, 105 — демо-наблюдение 2026-11-28), `Telescope` 3, `Person` 14, `ObservationPhoto` 0.
- **Луна уже считается и хранится.** `SkyTonight` на каждую ночь (12:00–12:00 Белград): `moon_phase` (8 кодов `MoonPhase`), `moon_phase_at` (момент главной фазы, если она в эту ночь), `moon_illumination` (целый % в 00:00 Белграда после вечера даты). Главная фаза в ночи → её код; иначе — сектор по элонгации (`apps/sky/night.py:103`), т. е. `new_moon`/`full_moon`/`first_quarter`/`last_quarter` бывают **только** при непустом `moon_phase_at`. `refresh_sky` держит ночи до `сегодня + SKY_DAYS_AHEAD + 1` = 61 вперёд (`config/settings/base.py:178`, `apps/sky/tonight.py:478`). **Новых вычислений и полей для лунного месяца не нужно.**
- **Движение.** ADR 0016: модели только на главной (`models.js`, `sky.js`), состояние в `data-*`, тексты только в разметке, без JS страница полна, `html[data-motion]` и `prefers-reduced-motion` гасят движение. CSP публичного сайта `script-src 'self'`, без `style=` в разметке. Главная уже рисует Луну этой ночи (`_home_sky.html`, `moon-model`, цикл по нажатию).
- **Медиа.** `.gitignore` и `.dockerignore` исключают `media/` (корень), но не `content/demo/media/`. Репозиторий готовится к открытию (этап 10, коммит `4994b58`) — всё, что попадёт в историю git, станет публичным.
- Не проверено: есть ли на Commons портреты конкретных председников и снимки Народной обсерватории под свободной лицензией; какие из снимков adrb.org изображают людей и наблюдения (список медиа WordPress не читался).

## 2. Критерии приёмки
Общие имена — §7. «Модель» = `full_clean()`; правила — §6.2, §6.4.

| AC | Вход → результат | Кто проверяет | Слой теста |
|---|---|---|---|
| AC-1 | `migrate` вперёд → у `Person`, `Telescope` есть `photo_credit`, `photo_license`, `photo_source_url`; у `Post` — `cover_credit`, `cover_license`, `cover_source_url`; у `ObservationPhoto` — `license`, `source_url`; `migrate society 0001` и `migrate blog 0002` проходят без ошибок | qa-engineer | integration |
| AC-2 | `Person` с `photo` и пустым `photo_credit` → `ValidationError` на `photo_credit`, код `photo_credit_required`; то же у `Telescope`, у `Post` (`cover` → `cover_credit`) | qa-engineer | integration |
| AC-3 | таблица §6.2: каждая строка (лицензия × автор × источник) → ошибка с указанным кодом или успех; `http://…` в источнике → `photo_source_https` | qa-engineer | unit |
| AC-4 | `GET /sr/o-drustvu/`, у основателя фото, автор «Jane Doe», `cc-by-sa-4.0`, источник `https://commons.wikimedia.org/wiki/File:X.jpg` → под фото `photo-credit` с текстом «Jane Doe», ссылкой «CC BY-SA 4.0» на `https://creativecommons.org/licenses/by-sa/4.0/` и ссылкой на источник; `data-license="cc-by-sa-4.0"` | qa-engineer | views |
| AC-5 | `GET /sr/o-drustvu/`, у председника фото → в `people-roll` у его `person-card` есть `person-photo` с `width`/`height` и `photo-credit`; без фото — ни того, ни другого | qa-engineer | views |
| AC-6 | `GET /sr/teleskopi/`, `GET /sr/blog/`, `GET /sr/blog/<slug>/` с фото/обложкой → `photo-credit` рядом с каждым показанным фото (карточка записи — короткая форма, §6.2); у `ObservationPhoto` с лицензией — ссылка лицензии в `observation-photo-credit` | qa-engineer | views |
| AC-7 | лицензия `adrb` (любой непустой `credit`) → в полной форме строка «Фото: АДРБ» (en «Photo: ADRB», gettext, не `credit`) и ссылка на страницу adrb.org из `source_url`, без ссылки на Creative Commons (уточнение 2026-12-15, §6.2) | qa-engineer | views |
| AC-8 | `load_demo_media` без `DEMO_CONTENT_ENABLED=true` → `CommandError` «demo content is disabled», БД и хранилище не изменены | qa-engineer | integration |
| AC-9 | `DEMO_CONTENT_ENABLED=true`, манифест из 4 записей (Person, Telescope, Post, ObservationPhoto) и файлы-картинки во временной папке → фото и поля авторства записаны, 1 `ObservationPhoto` создан; вывод `media: 4 set, 0 skipped`; в сохранённом файле нет EXIF | qa-engineer | integration |
| AC-10 | то же, но (а) у одного файла неверный `sha256`, (б) файла нет, (в) нет записи с `pk`, (г) у цели уже есть фото не из манифеста, (д) запись манифеста нарушает §6.2 → `CommandError` с именем записи; ни одно поле не изменено, новых файлов в хранилище нет | qa-engineer | integration |
| AC-11 | повторный `load_demo_media` → `media: 0 set, 4 skipped`, `ObservationPhoto` не задвоены | qa-engineer | integration |
| AC-12 | `load_demo_media --remove` → у целей из манифеста фото и поля авторства пусты, созданные `ObservationPhoto` удалены (файлы — после коммита); фото, загруженное волонтёром (источник не из манифеста), не тронуто; вывод `media: 4 removed` | qa-engineer | integration |
| AC-13 | `content/demo/media.json` из репозитория → проходит схему §6.3 и правила §6.2 без файлов (проверка `--check-manifest`, выход 0); у каждой записи непустые `alt_sr`/`alt_en` (для Person/Telescope — не требуется) | qa-engineer | integration |
| AC-14 | `load_content --update founders` на загруженной БД, в файле изменён `bio_en` у pk 5 → у pk 5 новый `bio_en`, `photo` и `photo_*` не тронуты; вывод `founders: 18 objects updated`; pk из файла нет в БД → `CommandError`, ничего не изменено; без `--update` поведение прежнее (таблица не пуста → отказ) | qa-engineer | integration |
| AC-15 | `moon_lit_path(освещённость, растёт)` → строки таблицы §6.4.1 буква в букву | qa-engineer | unit |
| AC-16 | `moon_waxing(фаза, момент_фазы, дата)` → таблица §6.4.2, включая новолуние/полнолуние до и после полуночи | qa-engineer | unit |
| AC-17 | 30 строк `SkyTonight` с 2026-12-15, главные фазы в ночах 12-17, 12-23, 12-31, 01-07 (одна — в 02:14 следующего утра) → `moon_month(2026-12-15)`: 30 `days` по возрастанию даты, у четырёх `is_principal`, `phases` — четыре по времени; метка фазы в 02:14 — дата следующего дня (правило §6.4.3) | qa-engineer | integration |
| AC-18 | строк меньше 30 (пропуски) → только существующие дни, без ошибок; строк нет → `None` | qa-engineer | integration |
| AC-19 | `GET /sr/nebo/` (время зафиксировано, строки как в AC-17) → `moon-month` с 30 `moon-day` (`data-date`, `data-phase`, `data-illumination`, `data-waxing`), `d` у `moon-day-path` = `moon_lit_path` дня; 4 `moon-phase-item` с названием фазы и `<time datetime>` в Europe/Belgrade; `moon-month-big` показывает первый день; `GET /sr/nebo/?datum=2027-01-01` → шкала от 2027-01-01 | qa-engineer | views |
| AC-20 | `GET /en/nebo/` → английские подписи («Full Moon», «First quarter»); `GET /sr-latn/nebo/` → латиница, кириллицы в блоке нет | qa-engineer | views |
| AC-21 | `GET /sr/` → `moon-next-phases` с 4 `moon-next-phase` (первые четыре главные фазы с `principal_at >= now`, по времени, дата и время; правило §6.4.3, уточнение 2026-12-15), `moon-month-link` → `/sr/nebo/#moon-month`; строк нет → блока нет, страница 200 | qa-engineer | views |
| AC-22 | число запросов к БД на `/sr/nebo/` и `/sr/` растёт не больше чем на 1 от блока Луны | qa-engineer | views |
| AC-23 | `/sr/nebo/`: нажатие на `moon-day` 2026-12-23 → у `moon-month-big` `data-date="2026-12-23"`, `d` пути = `d` этого дня, `moon-month-caption` — фаза и % этого дня, у нажатого `aria-pressed="true"`, у прежнего `false`; стрелки ← → двигают выбор | e2e-qa | e2e |
| AC-24 | движение включено → после выбора `data-moon-month-state` = `animating`, через ≤ 800 мс (`page.clock`) — `idle`; «Заустави кретање» (`html[data-motion="off"]`) или `reduced_motion="reduce"` → состояние сразу `idle`, `animating` не появляется | e2e-qa | e2e |
| AC-25 | JS выключен → 30 дней с датами и формами видны, `moon-month-big` — первый день, кнопок выбора без JS нет (или они `hidden`) | e2e-qa | e2e |
| AC-26 | `/sr/nebo/` и `/sr/` при 360 px: нет горизонтальной прокрутки страницы (шкала прокручивается внутри себя); axe — 0 нарушений уровня `serious`/`critical` в светлой и тёмной теме (правило проекта; уточнение 2026-12-15); нарушений CSP в консоли нет | e2e-qa | e2e |
| AC-27 | после `load_demo_media` на страницах §0 браузер не обращается к хостам кроме своего (фото из `/media/`) | e2e-qa | e2e |
| AC-28 | у каждого из 12 человек биография содержит только факты из `content/people-sources.md` (факт → URL → дата чтения); фразы Википедии не скопированы (пересказ) | reviewer | ручная (сверка текста с источниками автоматизировать нельзя) |
| AC-29 | на фото демо-набора нет логотипов NASA/JPL; фото людей и телескопов изображают именно этого человека / этот телескоп (§6.2, правило «без заместителей») | тимлид | ручная (просмотр снимков) |
| AC-30 | образ `web` не содержит `content/demo/media/` (`docker compose … exec web ls content/demo/media` в prod-образе → нет такого каталога) | devops | ручная |
| AC-31 | `migrate` вперёд → у `Event` есть `cover_credit`, `cover_license`, `cover_source_url`; `migrate events 0001` проходит без ошибок | qa-engineer | integration |
| AC-32 | `Event` с `cover` и пустым `cover_credit` → `ValidationError` на `cover_credit`, код `photo_credit_required`; `cover_source_url="http://…"` → `photo_source_https` на `cover_source_url` | qa-engineer | integration |
| AC-33 | `GET /sr/dogadjaji/` (карточка, короткая форма §6.2) и `GET /sr/dogadjaji/<slug>/` (`event-cover`, полная форма) у события с обложкой, автор «Jane Doe», `cc-by-4.0`, источник Commons → `photo-credit` с «Jane Doe» и `data-license="cc-by-4.0"`; на детальной — ссылка «CC BY 4.0» на `https://creativecommons.org/licenses/by/4.0/` и ссылка на источник; без обложки — `photo-credit` нет | qa-engineer | views |
| AC-34 | манифест AC-9 + запись `events.event` (pk события, `alt_sr`/`alt_en`) → обложка, `cover_alt_sr`/`cover_alt_en` и поля авторства записаны; вывод `media: 5 set, 0 skipped`; `--remove` → обложка и поля пусты, `media: 5 removed` | qa-engineer | integration |

## 3. Решения
| Вопрос | Варианты | Рекомендация | Почему |
|---|---|---|---|
| Р1. Где хранить авторство фото | (а) три поля у каждой модели; (б) общая модель `core.ImageCredit` с `GenericForeignKey`; (в) только в манифесте демо | **(а)** | Просто в админке (поля рядом с фото), без generic-связей; волонтёр заполняет то же для своих фото; (в) не работает для фото, загруженных волонтёром |
| Р2. Переводимость полей авторства | переводимые / нет | **нет** у новых полей (`*_credit` — имя автора; sr-latn даёт транслитерация); у `ObservationPhoto.credit` остаётся переводимым | Имена авторов не переводятся; менять существующее поле — лишняя миграция данных |
| Р3. Лицензия — свободный текст или список | текст / `TextChoices` | **`PhotoLicense` (§6.1)** | Проверяемые правила и правильная ссылка на текст лицензии; новый вид лицензии — одна строка кода |
| Р4. Автор обязателен при фото | да / нет | **да** (`*_credit` при непустом фото) | CLAUDE.md: авторство видно всегда. Сейчас фото нет ни у кого — существующие записи не ломаются |
| Р5. Как демо-фото попадают в БД | (а) расширить `load_content --demo`; (б) отдельная команда `load_demo_media` по манифесту; (в) фикстура с путями к файлам | **(б)** | `load_content` намеренно запрещает фото (`_read_objects`); фото надо пропустить через `save()` (очистка метаданных, проверки), уметь снять и не трогать фото волонтёров |
| Р6. Как демо не попадает на боевой сайт | флаг в БД у каждого фото / переменная окружения + файлы вне образа / ничего | **`DEMO_CONTENT_ENABLED` (по умолчанию `false`) + `content/demo/media/` в `.gitignore` и `.dockerignore`**; опознание демо-фото — по `source_url` из манифеста | Две независимые преграды; лишних полей «демо» в моделях нет; снятие — `--remove` |
| Р7. Медиа в git | (а) в git (~8 МБ); (б) Git LFS; (в) не в git: манифест с `download_url` и `sha256` в git, файлы скачивает скрипт data-engineer | **(в)** | Репозиторий откроется (этап 10): снимки adrb.org без разрешения клуба нельзя навсегда вписать в публичную историю; LFS — новая зависимость ради временного набора. Цена: на демо-сервер папку копирует devops (`docker compose cp`), повторное скачивание — новый внешний запрос |
| Р8. Заместители | «похожий телескоп» с Commons для карточки телескопа / только снимок именно этого объекта | **только этот объект**; нет снимка — нет фото | Честность: карточка называет конкретный инструмент и человека. Обложки записей и снимки демо-наблюдения могут быть иллюстрацией — у демо-наблюдения подпись начинается с «Пример» и не утверждает, что снято в ту ночь |
| Р9. Дубли людей | (а) оставить две записи, манифест даёт одно фото обеим; (б) одна запись + модель ролей `PersonRole`; (в) удалить запись-основателя | **(а)** в этой доработке; (б) — отдельно, если владелец захочет | (б) меняет модель, админку, страницу и фикстуры ради двух человек; (в) теряет годы жизни/биографию основателя |
| Р10. Биографии в существующую БД | (а) `load_content --update <имена>`: обновляет только поля из файла у существующих pk, фото не трогает; (б) вручную в админке; (в) в манифест демо | **(а)** | Биографии — настоящий контент, их место `content/founders.json`; (б) рассинхронизирует файл и БД; (в) смешивает факты с демо |
| Р11. Источники фактов биографии на сайте | показывать «Извори» под биографией / только файл `content/people-sources.md` | **только файл** | Факты не охраняются авторским правом; текст — пересказ, не копия Википедии (иначе CC BY-SA требует атрибуции). Список источников нужен для проверки, не посетителю |
| Р12. Где лунный месяц | (а) полная шкала на главной; (б) полная шкала на `/nebo/` + на главной строка «ближайшие 4 фазы» со ссылкой; (в) только `/nebo/` | **(б)** | Главная после двух критик плотная, 30 дней на 360 px — горизонтальная лента; правление увидит фазы на главной и полный месяц в один клик. Модель Луны на главной остаётся |
| Р13. Форма Луны — где считать | сервер: путь SVG `d` в разметке; браузер: JS по % | **сервер** (`moon_lit_path`, §6.4.1); JS только переключает выбор и анимирует | Работает без JS, проверяется unit-тестом буква в букву, CSP не затрагивается |
| Р14. Шкала от какой даты | всегда от сегодня / от выбранной ночи `?datum=` | **от выбранной ночи** (по умолчанию — сегодняшняя) | Страница неба уже выбирает ночь; шкала продолжает её. Дальше 61 ночи строк нет — показываются существующие (AC-18) |
| Р15. JS лунного месяца | расширить `models.js` / новый `static/js/moon-month.js` на `/nebo/` | **новый файл**, подключается только в `sky/tonight.html` | ADR 0016 разрешал модели только на главной — нужно дополнение ADR 0016 (§5) |

## 4. Изменения контрактов
Нет (Mars API не затрагивается).

## 5. ADR
- **0017 «Авторство фото и демо-набор медиа»** (`docs/adr/0017-photo-credit-and-demo-media.md`, принят): Р1–Р7 — поля авторства (в том числе обложки `Event`) и `PhotoLicense`, манифест в git и файлы вне git/образа, `load_demo_media`, `DEMO_CONTENT_ENABLED`, снятие по `source_url`. Последствия: волонтёр обязан указать автора фото; демо-сервер получает папку медиа копированием.
- **0016, дополнение:** модель «Месечеве мене» на `/nebo/` (`moon-month.js`), состояние `data-moon-month-state`; правила движения те же.
- 0006 — без изменений (миниатюр нет).

## 6. Модель данных и поток

### 6.1 Модели (миграции `society/0002_photo_credit`, `blog/0003_photo_credit`, `events/0002_cover_credit`, обратимые, только `AddField`)
`apps/core/licenses.py`:
- `PhotoLicense(TextChoices)`: `cc0` «CC0», `pd` «Public domain» (gettext), `cc-by-2.0`, `cc-by-3.0`, `cc-by-4.0`, `cc-by-sa-2.0`, `cc-by-sa-3.0`, `cc-by-sa-4.0` (метки «CC BY 4.0», «CC BY-SA 4.0» и т. д. — не переводятся), `adrb` «© АДРБ» / «© ADRB» (gettext).
- `LICENSE_URLS`: `cc0` → `https://creativecommons.org/publicdomain/zero/1.0/`, `cc-by-X` → `https://creativecommons.org/licenses/by/X/`, `cc-by-sa-X` → `…/by-sa/X/`; `pd`, `adrb` — без ссылки.
- `photo_attribution(credit, license, source_url) -> PhotoAttribution | None`: dataclass `credit`, `license`, `license_label`, `license_url`, `source_url` (только `https://`, иначе `""`); `None`, если `credit` пуст.
- `validate_photo_credit(photo_set: bool, credit, license, source_url, *, prefix) -> dict[str, ValidationError]` — правила §6.2, ключи полей с префиксом (`photo_`, `cover_` или ``).

| Модель | Поле | Тип | Переводимое |
|---|---|---|---|
| `society.Person`, `society.Telescope` | `photo_credit` | `CharField(200, blank=True)` | нет |
| | `photo_license` | `CharField(20, blank=True, choices=PhotoLicense)` | нет |
| | `photo_source_url` | `URLField(500, blank=True)` | нет |
| `blog.Post`, `events.Event` | `cover_credit`, `cover_license`, `cover_source_url` | те же типы | нет |
| `blog.ObservationPhoto` | `license`, `source_url` | те же типы (`credit` — уже есть, обязательный, переводимый) | нет |

Индексов и ограничений БД не добавляется (правила — в `clean()`). Свойства `photo_attribution` (Person, Telescope), `cover_attribution` (Post, Event), `attribution` (ObservationPhoto) → `PhotoAttribution | None`.

Админка: поля авторства — сразу под полем фото (в той же группе/вкладке Unfold); `list_display` не меняется; у `Person` и `Telescope` фильтр «есть фото» — не добавляется. `help_text` (gettext): «Кто снял. Обязательно, если есть фото.», «Лицензия файла с Wikimedia Commons; для снимков Друштва — „© АДРБ“.», «Страница файла (https://…).»

### 6.2 Правила авторства (одни и те же в `clean()`, в манифесте и в показе)
`F` = фото/обложка непусты. Лицензия CC = любое `cc-by*`; свободная = CC, `cc0`, `pd`.

| `F` | `credit` | `license` | `source_url` | Результат |
|---|---|---|---|---|
| нет | любое | любое | любое | ок (на сайте ничего не показывается) |
| да | пусто | любое | любое | ошибка `photo_credit_required` на поле автора |
| да | есть | пусто | любое | ок (своё фото волонтёра) |
| да | есть | CC | пусто | ошибка `photo_source_required` на поле источника |
| да | есть | `cc0`/`pd` | пусто | ошибка `photo_source_required` |
| да | есть | `adrb` | пусто | ок |
| любое | любое | любое | не `https://…` и не пусто | ошибка `photo_source_https` |
| да | есть | любое | `https://…` | ок |

Показ (`components/photo_credit.html`, `data-testid="photo-credit"`, `data-license`): «Фото: {credit}» (gettext `Photo: %(credit)s`); если `license_url` — « · » + ссылка `{license_label}` (`rel="license"`); иначе если лицензия есть — « · {license_label}»; если `source_url` — « · » + ссылка «извор» (gettext `source`). Строка видна всегда, когда видно фото (не по наведению).

*Уточнение 2026-12-15 (решения при реализации):*
- **`adrb`:** сайт показывает gettext «Фото: АДРБ» / «Photo: ADRB», а не значение `credit` (поле `credit` по-прежнему обязательно по §6.2); пометка «илустрација» для иллюстраций — в `alt`, не в строке авторства.
- **Формы.** Короткая (без ссылки «извор») — карточки записей (`blog/_post_card.html`), карточки событий (`events/_event_card.html`) и список председников (`people-roll`). Полная — под фото на детальных страницах (запись, событие), в карточках основателей и у телескопов. AC-7 проверяется на полной форме.
- **Снимки наблюдения** (`ObservationPhoto`, `observation-photo-credit`) сохраняют прежнюю строку «Photo by %(credit)s» (ADR 0012); лицензия и источник добавляются к ней по тем же правилам.

### 6.3 Демо-набор и команды
**Файлы:** `content/demo/media.json` (git), `content/demo/media/{people,telescopes,posts,events,observations}/<slug>.jpg|webp` (не в git, не в образе). Имена латиницей.

**Схема записи манифеста** (JSON-список):
`target` (`"society.person"` | `"society.telescope"` | `"blog.post"` | `"events.event"` | `"blog.observationphoto"`), `pk` (для первых четырёх — pk цели; для `observationphoto` — `post` pk), `file` (путь от `content/demo/media/`), `sha256`, `credit`, `license` (код `PhotoLicense`), `source_url`, `download_url` (для скрипта скачивания; командой не используется), для `blog.post` и `events.event`: `alt_sr`, `alt_en` (→ `cover_alt_*`); для `observationphoto`: `alt_sr`, `alt_en`, `caption_sr`, `caption_en`, `sort_order`. Лишние ключи — ошибка. Одна запись = одно фото; две записи Person (1 и 3) могут ссылаться на один файл; обложка демо-события может ссылаться на тот же файл, что обложка записи или снимок демо-наблюдения. Цели `events.event` — только демо-события pk 101–106 (`content/demo/events.json`); обложка — иллюстрация к теме (Р8), не плакат и не снимок «этого вечера».

**Папка событий:** `content/demo/media/events/<slug>.jpg|webp`.

**`python manage.py load_demo_media [--path DIR] [--remove] [--check-manifest]`** (`apps/core/management/commands/load_demo_media.py`, логика — `apps/core/demo_media.py`):
1. `settings.DEMO_CONTENT_ENABLED` ложно → `CommandError("demo content is disabled (DEMO_CONTENT_ENABLED)")`. `--check-manifest` работает и без флага и без файлов: только схема и §6.2.
2. Проверка всего до записи: схема, §6.2, файл есть, `sha256` совпадает, цель существует, у цели фото пусто **или** её `*_source_url` равен `source_url` записи (тогда — «skipped»). Любая ошибка → `CommandError` с `target pk file`, ничего не записано. *Уточнение 2026-12-15:* в манифесте `source_url` обязателен у **каждой** записи, включая `adrb` (адрес файла на adrb.org), — по нему загрузчик опознаёт свои фото; в `clean()` модели правило §6.2 (`adrb` без источника — ок) не меняется. Пустой `source_url` в записи → ошибка схемы (и в `--check-manifest`).
3. В одной транзакции: `field.save(имя, File)` + поля авторства + `full_clean()` + `save()` (очистка метаданных — штатная); `ObservationPhoto` создаётся, если у `post` нет фото с тем же `source_url`. Ошибка — откат; файлы, уже записанные в хранилище, удаляются (`delete_file_after_commit` не годится — удалять сразу при откате, через `transaction.on_rollback`-аналог: собрать имена и удалить в `except`).
4. Вывод: `media: N set, M skipped`. `--remove`: у целей, где `*_source_url` совпадает с записью, — фото и поля авторства в `""` (файл удаляет штатный `save()`), `ObservationPhoto` с этим `post` и `source_url` — удалить; вывод `media: N removed`.

**`load_content --update <имена>`**: та же проверка `_read_objects`; все pk из файла должны существовать (иначе отказ целиком); обновляются только ключи из `fields` (переводимые тройки — как в файле); `photo*` в файлах и так запрещены; вывод `<name>: N objects updated`. С `--demo` не сочетается (`CommandError`).

**Настройка:** `DEMO_CONTENT_ENABLED` — env, булева, по умолчанию `false`; `.env.example` — с комментарием; на демо-сервере `true`, на adrb.org (этап 8) — `false`.

**Поток:** data-engineer (`scripts/fetch_demo_media.py`, внешние запросы §9) → файлы в `content/demo/media/` + `sha256` и лицензии в отчёте → content-editor пишет `content/demo/media.json` → `load_demo_media` → `save()` моделей → `/media/…` → шаблоны со строкой авторства.

### 6.4 Лунный месяц (`apps/sky/moon_month.py`; страница не считает Skyfield)

**6.4.1 `moon_lit_path(illumination: int, waxing: bool) -> str`** — путь освещённой части для `viewBox="0 0 100 100"`, центр (50, 50), r = 44. `k = illumination / 100`; `rx = 44 · |1 − 2k|`, число — `f"{x:.2f}"` без хвостовых нулей и точки. Растущая — свет справа: внешняя дуга сверху вниз `A44 44 0 0 1 50 94`; убывающая — слева: `A44 44 0 0 0 50 94`. Терминатор снизу вверх: серп (k < 0,5) — флаг развёртки `0` у растущей / `1` у убывающей; горб (k > 0,5) — `1` / `0`.

| illumination | waxing | результат |
|---|---|---|
| 0 | любое | `""` |
| 100 | любое | `M50 6A44 44 0 0 1 50 94A44 44 0 0 1 50 6Z` |
| 50 | true | `M50 6A44 44 0 0 1 50 94Z` |
| 50 | false | `M50 6A44 44 0 0 0 50 94Z` |
| 25 | true | `M50 6A44 44 0 0 1 50 94A22 44 0 0 0 50 6Z` |
| 25 | false | `M50 6A44 44 0 0 0 50 94A22 44 0 0 1 50 6Z` |
| 75 | true | `M50 6A44 44 0 0 1 50 94A22 44 0 0 1 50 6Z` |
| 75 | false | `M50 6A44 44 0 0 0 50 94A22 44 0 0 0 50 6Z` |
| 3 | true | `M50 6A44 44 0 0 1 50 94A41.36 44 0 0 0 50 6Z` |

(Совпадает по смыслу со спрайтом `_moon_sprite.html`.) Вне 0…100 → `ValueError`.

**6.4.2 `moon_waxing(phase, phase_at, night_date) -> bool`**; полночь `M` = 00:00 Europe/Belgrade даты `night_date + 1` (момент освещённости).

| `phase` | условие | результат |
|---|---|---|
| `waxing_crescent`, `first_quarter`, `waxing_gibbous` | — | `True` |
| `waning_gibbous`, `last_quarter`, `waning_crescent` | — | `False` |
| `new_moon` | `phase_at ≤ M` | `True` (новолуние уже было) |
| `new_moon` | `phase_at > M` | `False` |
| `full_moon` | `phase_at ≤ M` | `False` |
| `full_moon` | `phase_at > M` | `True` |
| `new_moon`/`full_moon` | `phase_at` пуст (не бывает, §1) | `True` |

**6.4.3 `moon_month(start: date) -> MoonMonthView | None`** — одна выборка `SkyTonight` с `date` в `[start, start + 29]`, по дате; нет строк → `None`.
- `MoonDay`: `date`, `date_label` (короткая дата, «23. дец», en «23 Dec»), `weekday_label`, `phase`, `phase_label`, `illumination`, `illumination_label`, `waxing`, `lit_path`, `is_principal` (`moon_phase_at` непуст), `principal_at` (локальное время или `None`), `principal_label` (gettext `%(phase)s: %(date)s at %(time)s`, дата — **локальная дата момента**, а не дата ночи: фаза в 02:14 24.12 в ночи 23.12 → «24. дец у 02:14»), `aria_label` (gettext `%(date)s: %(phase)s, %(percent)s%% lit`).
- `MoonMonthView`: `start`, `days: tuple[MoonDay, ...]`, `phases: tuple[MoonDay, ...]` (только `is_principal`, по `principal_at`).
- `next_phases(now) -> tuple[MoonDay, ...]` — для главной: первые 4 главные фазы среди ночей от сегодняшней (`night_of(now)`) в пределах 30 ночей; пусто → `()`.

*Уточнение 2026-12-15 (решения при реализации):*
- **Принадлежность фазы.** Главная фаза относится к ночи D, если её момент в окне [12:00 D, 12:00 D+1) по Белграду (как `moon_phase_at` в `SkyTonight`); подпись — по **локальной дате момента** (правило выше не меняется).
- **`next_phases(now)`** берёт ночи начиная с `night_date(now) − 1` (днём до 12:00 фаза прошедшей ночи могла ещё не наступить) и оставляет только `principal_at >= now`; первые 4 по времени. Старт шкалы `/nebo/` по умолчанию остаётся `night_date(now)`.
- **`MoonDay.principal_when_label`** — gettext `%(date)s at %(time)s` (локальные дата и время момента), `""` без главной фазы; используется там, где название фазы уже выведено отдельно. Момент главной фазы входит в `aria_label` дня: при главной фазе — gettext `%(date)s: %(moment)s, %(percent)s%% lit`, где `moment` = `principal_label`; иначе — прежний `%(date)s: %(phase)s, %(percent)s%% lit`. Момент округляется до минуты.

**Контекст:** `sky:tonight` — переменная `moon_month` (`MoonMonthView | None`, старт = `sky.date`); главная — inclusion-тег блока неба добавляет `moon_next` (tuple). Шаблоны: новый `templates/sky/_sky_moon_month.html` (после `_sky_moon.html`, `id="moon-month"`), в `_home_sky.html` — строка `moon-next-phases` под строкой Луны.

**Поведение JS (`static/js/moon-month.js`, только `/nebo/`)**: дни становятся кнопками (`aria-pressed`), выбор — клик, Enter/Space, ← → по шкале; большая Луна берёт `d`, `data-date`, подпись из выбранного дня (тексты — из разметки дня, в JS строк нет). Анимация: плавный переход освещённости (кадры по `moonPath`-логике) ≤ 600 мс, `data-moon-month-state="animating"` → `idle`; при `html[data-motion="off"]` или `prefers-reduced-motion: reduce` — мгновенно, всегда `idle`. Без JS: список 30 дней с формами и подписями, большая Луна — первый день.

## 7. Задания ролям и общие имена
Порядок: data-engineer (внешние запросы, отдельное «ок» §9) и designer — сразу; backend-dev + qa-engineer — сразу (не зависят от фото); content-editor — после отчёта data-engineer; frontend-dev — после макета; e2e-qa — с frontend-dev.

| Роль | Задача | Файлы |
|---|---|---|
| data-engineer | Внешние запросы §9 (внутри `/budget before/after`); отбор фото по Р8 и §6.2; лицензия и автор — из `extmetadata` Commons + глазами; уменьшение до 1600 px по большей стороне, ≤ 1 МБ; `sha256`; отчёт-кандидаты (файл, что на нём, автор, лицензия, источник, `download_url`, для какой цели) | `scripts/fetch_demo_media.py`, `docs/reports/demo-media-2026-12.md`; файлы в `content/demo/media/` пишет скрипт (не Edit/Write) |
| content-editor | Манифест по отчёту; `alt`/подписи sr/en (у демо-наблюдения подпись начинается с «Пример»); биографии 12 человек — факты adrb.org + sr/en Википедии, пересказ, в `content/founders.json`; таблица источников; при нехватке — вторая демо-запись наблюдения pk 106 в `content/demo/observations.json`; записи `events.event` для pk 101–106 с `alt_sr`/`alt_en` (обложка — иллюстрация темы, §6.3); переводы новых строк (`/translations`); `content/README.md` — раздел демо-медиа | `content/demo/media.json`, `content/founders.json`, `content/people-sources.md`, `content/demo/observations.json`, `content/README.md`, `locale/` |
| designer | Макет: «Месечеве мене» на `/nebo/` (шкала 30 дней, отметки главных фаз, большая Луна, подпись, 360 и 1280 px, две темы, состояние без JS) и строка `moon-next-phases` на главной; вид строки `photo-credit` (полная/короткая) и портрета в списке председников | `design/moon-month/`, `design/README.md` (раздел) |
| backend-dev | §6.1–6.4: `apps/core/licenses.py`, поля и `clean()`, миграции, админка, `apps/core/demo_media.py` + `load_demo_media`, `load_content --update`, `DEMO_CONTENT_ENABLED`, `apps/sky/moon_month.py`, контекст `moon_month` и `moon_next`; `Event`: поля `cover_*`, `clean()`, миграция `events/0002_cover_credit`, админка (поля под `cover`), цель `events.event` в `load_demo_media` | `apps/core/`, `apps/society/`, `apps/blog/`, `apps/events/`, `apps/sky/`, `config/settings/base.py`, `.env.example` |
| frontend-dev | `components/photo_credit.html` и включения (`person_list.html` — в т. ч. портрет в `roll`, `society/telescopes.html`, `blog/detail.html`, `blog/_post_card.html`, `events/detail.html` — полная форма под `event-cover`, `events/_event_card.html` — короткая); `sky/_sky_moon_month.html`, `sky/tonight.html` (подключение JS), `sky/_home_sky.html`; `static/js/moon-month.js`; CSS | `templates/`, `static/` |
| qa-engineer | AC-1…AC-22, AC-31…AC-34: тестовые картинки — Pillow во временной папке (с EXIF для AC-9), манифест — в тесте; строки `SkyTonight` — фабрикой с явными значениями | `tests/unit/`, `tests/integration/`, `tests/views/` |
| e2e-qa | AC-23…AC-27; данные — ORM-строки `SkyTonight` (как AC-17), фото — `page.route` на `/media/**` | `e2e/` |
| devops | `content/demo/media` в `.dockerignore`; `DEMO_CONTENT_ENABLED` в compose dev (`true`) и в чек-листе демо; инструкция копирования папки на демо-сервер (`docker compose cp`); AC-30 | `.dockerignore`, `docker-compose.dev.yml`, `deploy/` |
| tech-writer | Инструкция волонтёру: поля «Аутор фотографије / Лиценца / Извор», что писать для своих фото и для Commons | `docs/guide/` |
| тимлид | `.gitignore`: `content/demo/media/`; `docs/CONTENT.md` — пометка о решении по вопросу 1; AC-29 | `.gitignore`, `docs/CONTENT.md` |
| architect (сделано 2026-12-15) | ADR 0017, дополнение ADR 0016, `docs/ARCHITECTURE.md` §4 (поля), §3 (команды) | `docs/adr/`, `docs/ARCHITECTURE.md` |

**Общие имена:** поля §6.1; `PhotoLicense`, `LICENSE_URLS`, `PhotoAttribution`, `photo_attribution`; свойства `photo_attribution`/`cover_attribution`/`attribution`; коды ошибок `photo_credit_required`, `photo_source_required`, `photo_source_https`; команда `load_demo_media` (`--path`, `--remove`, `--check-manifest`), `load_content --update`; настройка `DEMO_CONTENT_ENABLED`; `moon_lit_path`, `moon_waxing`, `moon_month`, `next_phases`, `MoonDay`, `MoonMonthView`; контекст `moon_month` (`/nebo/`), `moon_next` (главная); URL `sky:tonight` + якорь `#moon-month`.
`data-testid`: `photo-credit` (`data-license`), `person-photo`, `moon-month`, `moon-day` (`data-date`, `data-phase`, `data-illumination`, `data-waxing="1|0"`, `data-principal="1"`), `moon-day-path`, `moon-month-big` (`data-date`, атрибут `data-moon-month-state` — на `moon-month`), `moon-month-caption`, `moon-phase-item` (`data-phase`), `moon-next-phases`, `moon-next-phase` (`data-phase`), `moon-month-link`. Существующие (`observation-photo-credit`, `post-cover`, `event-cover`, `person-card`, `people-roll`, `moon-model`) не переименовываются.

## 8. Проверка и бюджет
- `/check`; затем на dev: `load_content` (чистая БД), `load_content --demo`, `load_demo_media`, `refresh_sky`.
- Глазами: `/sr/`, `/sr/o-drustvu/`, `/sr/teleskopi/`, `/sr/blog/`, `/sr/blog/primer-posmatranje-meseca-28-novembra/`, `/sr/dogadjaji/`, `/sr/dogadjaji/primer-predavanje-mars-pred-opoziciju-2027-2027-01-15/`, `/sr/nebo/` × sr / sr-latn / en × светлая / тёмная × 360 / 1280 px; затем `load_demo_media --remove` — те же страницы без фото без «дыр».
- Расход: architect — этот запуск; data-engineer — один запуск ≈ 2–3 % недельного лимита (поиск и отбор ~40 файлов, отчёт), в рамках `/budget`.

## 9. Внешние запросы (одобряются разом)
Общие условия: один поток, пауза ≥ 3 с (adrb.org) / ≥ 1 с (Wikimedia), `User-Agent: adrb-site-demo-media/1.0` (без личных данных — вопрос 6), без повторов при ошибке, сырые ответы — вне репозитория. Скачанные файлы — в `content/demo/media/…` (не в git), лицензия — из `extmetadata` (`LicenseShortName`, `Artist`, `LicenseUrl`) + проверка глазами страницы файла; итог — в отчёте data-engineer и в манифесте.

| # | Хост | Что | Запросов | Кто | Зачем |
|---|---|---|---|---|---|
| 1 | `adrb.org` | `GET /wp-json/wp/v2/media?media_type=image&per_page=100&page=N` | ≤ 4 | data-engineer | список собственных снимков общества (названия, даты, размеры) |
| 2 | `adrb.org` | скачивание выбранных `/wp-content/uploads/…` (размер ≤ 1280 px, если есть) — люди, телескопы, обсерватория, наблюдения; обложка «Почетак лета 2026» (`2026/06/leto2026-1-1024x768.jpg`) | ≤ 25, ≤ 15 МБ | data-engineer | фото Person/Telescope/Post/ObservationPhoto |
| 3 | `adrb.org` | `/predsednici-drustva/`, `/istorija-drustva/` через WP REST (по id 6405, 6583 — `content/README.md`) | 2 | content-editor (`/content-import`) | перечитать биографии |
| 4 | `commons.wikimedia.org` | API `list=search` (namespace 6) по 12 людям (латиница и кириллица в одном запросе: Ђорђе Николић, Слободанка Димитријевић, Војин Ђуричић, Радован Данић, Бранислав Шеварлић, Перо Ђурковић, Ненад Ђ. Јанковић, Божидар Поповић, Зоран Кнежевић, Милан С. Димитријевић, Јелена Милоградов-Турин, Миодраг Дачић) | ≤ 12 | data-engineer | портреты |
| 5 | `commons.wikimedia.org` | API `list=categorymembers` / `search`: Belgrade Observatory, Народна опсерваторија / Kalemegdan observatory, Belgrade Planetarium, Astronomical Society Ruđer Bošković, Moon phases (любительские снимки), Geminids, Mars/Jupiter/Saturn amateur astrophotography, winter solstice sunrise | ≤ 15 | data-engineer | обложки 5 записей и 6 демо-событий, 6–10 снимков демо-наблюдения, фото объектов общества |
| 6 | `commons.wikimedia.org` | API `prop=imageinfo&iiprop=url|extmetadata&iiurlwidth=1280` пакетами по 50 названий | ≤ 3 | data-engineer | автор, лицензия, адрес уменьшенной копии |
| 7 | `upload.wikimedia.org` | скачивание уменьшенных копий (1280 px) отобранных файлов | ≤ 30, ≤ 10 МБ | data-engineer | файлы набора |
| 8 | `sr.wikipedia.org`, `en.wikipedia.org` | статьи о 12 людях и об обществе (REST `page/html` или `action=parse`) | ≤ 26 | content-editor | факты для биографий |

Итого: adrb.org ≤ 31 запрос (≤ 15 МБ), Wikimedia ≤ 86 (≤ 10 МБ); ожидаемо 30–40 файлов в наборе, ≈ 8 МБ после уменьшения. NASA/JPL-материалы не берутся (даже PD — правило «без логотипов NASA/JPL» и единообразие).

Обложки 6 демо-событий (вопрос 3) — **в пределах тех же лимитов**: темы событий (Геминиды и Сатурн, зимнее небо, Луна, Марс, Луна–Юпитер–Марс, курс для начинающих — обсерватория/телескоп) уже покрыты поиском #5, файлы можно переиспользовать с обложек записей и снимков наблюдения (§6.3). Плакаты событий с adrb.org не скачиваются (§0). Не хватает файлов в лимитах — стоп и вопрос владельцу, лимиты сами не расширяются.

## 10. Вопросы владельцу
1. **Снимки adrb.org до ответа клуба (К4).** `docs/CONTENT.md`: «изображения — только с разрешения общества». Рекомендация: разрешить в демо-наборе (закрытый демо-сайт, `robots.txt Disallow`, подпись «Фото: АДРБ», снимается `--remove`), в git не класть (Р7). Если нет — набор только из Commons: у телескопов и большинства людей фото не будет.
2. **«Дубли» Николича и Димитриевич** — по замыслу (одна роль на запись, §1). Рекомендация: оставить две записи, одно фото на обе (Р9). Если нужна одна запись — отдельная доработка с моделью ролей (миграция данных, админка, страница).
3. **Обложки событий (`Event`)** тоже в демо? *Одобрено: да — §0 п. 7, §6.1, §6.3, AC-31…AC-34.* Рекомендация: да, отдельной строкой той же доработки (+3 поля, `events` в манифесте, 6 демо-событий) — правление увидит афишу с картинками. Если нет — только записи блога.
4. **Медиа вне git** (Р7). Рекомендация: да. Если в git — ~8 МБ в истории и запрет на снимки adrb.org до К4.
5. **Место лунного месяца** (Р12). Рекомендация: полная шкала на `/nebo/`, на главной — 4 ближайшие фазы со ссылкой. Если полностью на главной — дизайнер ужимает шкалу, главная становится длиннее.
6. **User-Agent для Wikimedia.** Их правила просят контакт в User-Agent. Рекомендация: общий `adrb-site-demo-media/1.0` без личных данных (риск — отказ 403; тогда стоп и вопрос). Если дадите адрес проекта или почту для UA — впишем. **Решение владельца 2026-12-15 (после 429 с обезличенным UA):** контакт — `https://solindex.net`, UA `ADRB-demo-media/1.0 (https://solindex.net)`; пауза ≥ 5,5 с.
7. **Биографии через `load_content --update`** (Р10). Рекомендация: да. Если нет — content-editor правит файл, а БД — вручную в админке.
