# Этап 9, AC-34: аудит зависимостей (pip-audit)

Дата: 2026-12-12. Спецификация: `docs/proposals/2026-12-11-stage9-hardening.md`, §8.

## Команда

В контейнере `web`:

1. `uv export --frozen --no-dev --format requirements-txt` — список прод-зависимостей с хешами;
2. `python -m pip_audit --disable-pip --require-hashes -r <файл> --progress-spinner off`.

## Результат до

7 уязвимостей в `django 6.1.3`: CVE-2026-132092, CVE-2026-132809, CVE-2026-115868, CVE-2026-127929, CVE-2026-124827, CVE-2026-119642, CVE-2026-125673. Исправление во всех — в 6.1.4. Описания — в выводе pip-audit и базе PyPI (здесь не приводятся).

## Решение

Обновить: `uv lock --upgrade-package django` (патч-релиз 6.1.3 -> 6.1.4, без смены минорной версии).

## Результат после

`No known vulnerabilities found`.

## Побочное

После обновления mypy потребовал правки типов в `apps/blog/services.py`; тесты зелёные.

## Дальше

Job `audit` в CI запускает эту проверку на каждом прогоне.
