# Сборка шрифтов «Клуб уживо» (сочетание A)

Собрано 2026-12-13 (designer). Готовые файлы для `static/fonts/` (их копирует frontend-dev): пять `woff2` и два `OFL-*.txt` из этой папки. `static/` дизайнер не пишет.

## Источник
Скачан тимлидом 2026-12-13 с github.com/google/fonts, ветка `main`, каталоги `ofl/unbounded` и `ofl/alegreyasans` (ответ владельца на вопрос 9). Исходные TTF лежат вне репозитория (scratchpad тимлида, `fonts-dl/`).

| Исходник | sha256 исходника | Версия из `name` (ID 5) |
|---|---|---|
| `unbounded_Unboundedwght.ttf` (ось `wght` 200–900) | `323b511be380c8d474ef030686b71aedde501f8d9cd46da558b7c40454372c3f` | Version 1.701;gftools[0.9.28.dev5+ged2979d] |
| `alegreyasans_AlegreyaSans-Regular.ttf` | `8fab634196007afca839f1e5a6fb300976daff55d8528b590ef032f01b14ea10` | Version 2.004; ttfautohint (v1.6) |
| `alegreyasans_AlegreyaSans-Medium.ttf` | `4b89fe7804fd1485ec2757795a53ffdb66e1206dd56f844c2d72b3c944815b43` | то же |
| `alegreyasans_AlegreyaSans-Bold.ttf` | `a3055a1893759bdbd7504bb22abc583769e7974c49353176eac0b03792c9fb8e` | то же |
| `alegreyasans_AlegreyaSans-Italic.ttf` | `f49f6f2bdd84df850b25b0f8185d8a051e1d1eb2dd08e2f91b8c7b86d9a9e1a6` | то же |

Лицензия: SIL OFL 1.1 у обоих. Первая строка обоих файлов — только copyright; Reserved Font Name не объявлен, переименование подмножеств не требуется (имена семейств в `name` остаются «Unbounded» и «Alegreya Sans»). `OFL-*.txt` побайтно совпадают с `unbounded_OFL.txt` и `alegreyasans_OFL.txt` из скачанного.

## Результат
| Файл | Байт | sha256 | Ось / вес |
|---|---|---|---|
| `unbounded.woff2` | 75 716 | `6a88cb953a881ccbe816fbdbce4a39168c22c07f49bbec0028c7bf7a0917661f` | `wght` 500–600 (переменный) |
| `alegreya-sans-regular.woff2` | 31 976 | `c495e308c0e630300a45d3781ffdf62481257169a34bc2df87cb77ca03a13b77` | статичный 400 |
| `alegreya-sans-medium.woff2` | 32 048 | `22265853fc15ed431250188aa09c17d29b2cd49e8b2ec0023b6eb2db093ce2ee` | статичный 500 |
| `alegreya-sans-bold.woff2` | 32 032 | `2b49b503d56c1f8c8ed05ee90fae20bd3d4190499bea71751798de4a24efb36a` | статичный 700 |
| `alegreya-sans-italic.woff2` | 33 480 | `561ca41b124b389a92358ac65d70840c3e609e303d07b1db9a4c8407ee9ce1b1` | статичный курсив 400 (`OS/2 usWeightClass` 400) |
| **Всего** | **205 252** | | |

AC-5: сумма 205 252 B <= 250 КБ (250 000 или 256 000 — укладывается в оба); `unbounded.woff2` 75 716 B < 117 132 B. На обычной странице грузятся не все: курсив и 500/700 Alegreya — по требованию.

## Проверки (fontTools, контейнер)
- **Покрытие `unicode-range` проекта** (тот же диапазон, что в `@font-face` `main.css`): вся кириллица U+0400–045F есть в пяти файлах; есть – — ‘ ’ „ “ … № → − ° · × € и U+00A0. Нет в диапазоне (рисует системный шрифт из стека):
  - во всех пяти: U+2011 (неразрывный дефис), U+202F (узкий неразрывный пробел), U+2016–2017, U+201B, U+201F, U+2023, U+2027–206F (служебные и редкие знаки), U+FEFF, U+FFFD; у Alegreya ещё U+0149, U+017F;
  - только у Unbounded: U+00B5, U+2010, U+2012, U+2015 (дефис U+2010 и цифровое тире не нужны — сайт пишет U+002D и U+2013); U+2024–2025, U+2032–2033.
  - В `templates/`, `content/`, `locale/`, `apps/` ни U+2010–2012, U+2015, U+202F нет (проверено grep). Важно: если `/content-import` принесёт U+202F или U+2011, они отрисуются запасным шрифтом.
- **`locl`**: в GSUB обоих семейств есть `cyrl` / язык `SRB `, подстановка `б` → сербская форма (Unbounded `glyph00392`, Alegreya `glyph00534` во всех четырёх начертаниях). **В `locl` SRB только `б`**; в Alegreya Italic формы г д п т отдельной `locl`-подстановки не имеют. Для AC-6: тест «бгдпт» курсивом различит `lang="sr"` и `lang="ru"` по `б`; этого достаточно, но сербских форм г д п т в этом курсиве не будет (надо показать владельцу на `fonts-A.png`-подобном образце, вопрос в отчёте).
- **`lnum`**: есть у Alegreya (все четыре), подставляется на все десять цифр. Умолчание Alegreya — **старостильные пропорциональные** цифры, поэтому `font-variant-numeric: lining-nums tabular-nums` на `body` обязателен (он уже есть). У Unbounded `lnum` нет, цифры по умолчанию линейные: `lining-nums` на нём ничего не ломает.
- **`tnum`**: у Alegreya Regular/Medium/Bold все цифры одной ширины (475 ед.); у Italic ширина 474–479 (почти табличные; курсив нужен только для цитат). У Unbounded `tnum` есть: все цифры 780 ед. (без него — 495–909, пропорциональные; на `body` `tabular-nums` наследуется).
- **Оси**: у `unbounded.woff2` одна ось `wght` 500–600; у Alegreya осей нет. Версии `wght`-оси ниже 500 нет: заголовки не должны быть светлее 500, вес 700 у Unbounded не поддерживается (браузер синтезировать не должен: `font-synthesis` не трогать; не использовать `<strong>` внутри заголовков без `font-weight: 600`).

## Команды (в блоке ниже без `SOURCE_DATE_EPOCH`; рабочая команда — в конце файла)
Только в контейнере (`adrb-dev-web`), хост-Python не используется. Каталоги: `$F` — исходные TTF, `$T` — `tools/` отсюда, `$O` — выходная папка (эта).
```
MSYS_NO_PATHCONV=1 docker run --rm -v "$T:/t:ro" -v "$F:/f:ro" -v "$O:/o" adrb-dev-web sh -c \
  "pip install -q --target /tmp/ft fonttools==4.69.1 brotli==1.2.1; PYTHONPATH=/tmp/ft python /t/build_fonts.py && PYTHONPATH=/tmp/ft python /t/check_fonts.py"
```
- `tools/font_range.py` — общий для скриптов `unicode-range` проекта (`UR`, набор кодов `CP`); импортируется соседними скриптами, сам ничего не печатает и не пишет.
- `tools/build_fonts.py` — `varLib.instancer` `wght=500:600` для Unbounded; затем `fontTools.subset` по `unicode-range` проекта (`layout_features=*`, без хинтинга, `flavor=woff2`); Alegreya — только subset. Между instancer и subset файл пересохраняется в память: иначе subset падает на ленивой таблице `gvar` (`KeyError: 'uni00AD'`).
- `tools/check_fonts.py` — размер, sha256, `name`, ось, GSUB-признаки, покрытие.
- `tools/missing_glyphs.py` — список знаков диапазона, которых нет в файле; ширины цифр.
- `tools/locl_tnum.py` — подстановки `locl` SRB и ширины цифр при `tnum`/`lnum`.
- `tools/contrast_ac28.py` — расчёт таблицы контраста AC-28 (`design/README.md`).
Внешний запрос один: `pip install fonttools==4.69.1 brotli==1.2.1` (PyPI), одобрен в §9 спецификации.

## Версии инструментов и воспроизводимость
Закреплены `fonttools==4.69.1`, `brotli==1.2.1`; образ `adrb-dev-web` (только как носитель Python, зависимости ставятся в `/tmp/ft`). Сборка **побайтно воспроизводима** (проверено 2026-12-13: два разных одноразовых контейнера, пять sha256 совпали).

Причина прежнего расхождения: fontTools при каждом `save` записывает в `head.modified` текущее время (`recalcTimestamp=True`). Устранено двумя закреплениями:
- в `tools/build_fonts.py` каждый `TTFont(...)` открывается с `recalcTimestamp=False`;
- в контейнер передаётся `-e SOURCE_DATE_EPOCH=1765584000` (2025-12-13 00:00 UTC; страховка для любых мест, где fontTools берёт «сейчас»).

Точная команда сборки (ничего больше не нужно; `$T` = `tools/`, `$F` = каталог исходных TTF, `$O` = выходная папка):
```
MSYS_NO_PATHCONV=1 docker run --rm -e SOURCE_DATE_EPOCH=1765584000 -v "$T:/t:ro" -v "$F:/f:ro" -v "$O:/o" adrb-dev-web sh -c \
  "pip install -q --target /tmp/ft fonttools==4.69.1 brotli==1.2.1; PYTHONPATH=/tmp/ft python /t/build_fonts.py"
```
Проверки: тот же вызов с `check_fonts.py`, `locl_tnum.py`, `missing_glyphs.py`. Эталон: sha256 в таблице «Результат». Файлы в `static/fonts/` до копирования frontend-dev содержат прежнюю (невоспроизводимую) сборку; после копирования должны совпасть с таблицей.
