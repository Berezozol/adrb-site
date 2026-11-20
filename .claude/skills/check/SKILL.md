---
name: check
description: Прогнать все проверки сайта АДРБ в dev-контейнере — ruff, mypy, миграции, переводы, pytest по слоям, e2e Playwright — и коротко доложить результат с разбором падений по владельцам.
argument-hint: "[fast — без e2e]"
---

Проверки идут в контейнере `web` из `docker-compose.dev.yml`: на этой машине Windows Application Control блокирует бинарные модули Python из venv, поэтому нативный Python не используем. Аргументы: $ARGUMENTS

## 1. Окружение
- `docker compose -f docker-compose.dev.yml ps` — если `web` и `db` не запущены: `docker compose -f docker-compose.dev.yml up -d --build` и дождись `/health` (`curl -sf http://localhost:8000/health`).

## 2. Проверки
Префикс каждой команды: `docker compose -f docker-compose.dev.yml exec -T web`.
1. `ruff check .` и `ruff format --check .`
2. `mypy .`
3. `python manage.py makemigrations --check --dry-run`
4. `python manage.py compilemessages` (без ошибок; непереведённые строки en — посчитай `msgattrib --untranslated locale/en/LC_MESSAGES/django.po`, если `gettext` в образе)
5. `python -m pytest -q -m "not contract_live" tests` — запомни числа по слоям (`-m unit`, `integration`, `views`, `contract` при необходимости отдельно)
6. Если не `fast`: `python -m pytest -q e2e`

Запускай по порядку; упавший шаг не останавливает остальные — нужна полная картина.

## 3. Отчёт
Таблица: проверка → ок / число ошибок. Для каждого падения — одна строка: тест или файл, суть ошибки, чья зона (`backend-dev`, `frontend-dev`, `qa-engineer`, `e2e-qa`, `content-editor`, `devops`). Ничего не исправляй сам — это делает владелец зоны (в `/stage` — через тимлида).
