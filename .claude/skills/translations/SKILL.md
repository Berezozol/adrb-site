---
name: translations
description: Синхронизировать переводы интерфейса сайта АДРБ — собрать строки (makemessages), найти непереведённые и fuzzy в en, поручить перевод content-editor, скомпилировать и проверить три языка.
argument-hint: ""
---

Строки интерфейса — `gettext` в шаблонах и коде; переводы — `locale/sr` и `locale/en` (зона `content-editor`). Латиница (`sr-latn`) не переводится: она получается транслитерацией ответа.

## 1. Сбор
`docker compose -f docker-compose.dev.yml exec -T web python manage.py makemessages -l sr -l en --ignore=.venv --ignore=e2e --ignore=tests`

## 2. Что не переведено
Посчитай в `locale/sr/LC_MESSAGES/django.po` пустые `msgstr` и в обоих языках — записи `#, fuzzy`. В `locale/en` msgid английские, пустой `msgstr` — норма (подставляется msgid); переводи `en` только там, где msgid не годится как английский текст. Покажи список строк.

## 3. Перевод
Поручи `content-editor`: перевести, убрать `fuzzy`, сохранить плейсхолдеры (`%(name)s`, `{count}`) и HTML как есть.

## 4. Проверка
- `python manage.py compilemessages` без ошибок.
- Открыть главную на `/sr/`, `/sr-latn/`, `/en/` (`curl` или браузер): нет английских строк в `sr`, нет кириллицы в `sr-latn`, нет сербских строк в `en`.

## 5. Итог
Сколько строк добавлено и переведено, что осталось. Коммит — через `/commit-msg`.
