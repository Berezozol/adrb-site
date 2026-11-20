# Сайт АДРБ

Новый сайт Астрономского друштва «Руђер Бошковић» (Белград, с 1934 г.) — с живым небом и Марсом внутри. Пишется как собственный проект и приходит в АДРБ готовым демо. Django-монолит: страницы, Django admin для волонтёров, фоновые обновления данных. Снимки Марса — из отдельного сервиса автора, Mars API (`Berezozol/mars-rover-api`); сайт — его первый реальный клиент.

> **Состояние:** в `backend/` и `frontend/` лежит каркас прошлой архитектуры (Wagtail + Next.js, 2026-11-17). Этап 0 переводит его на монолит из `docs/ARCHITECTURE.md`. До закрытия этапа 0 команды ниже описывают целевое состояние.

## Документы — источник правды
- `docs/PLAN.md` — этапы, критерии готовности, журнал.
- `docs/ARCHITECTURE.md` — принципы, стек, структура кода, модель данных, языки, внешние данные, тесты.
- `docs/DATA-SOURCES.md` — 7Timer, Open-Meteo, Skyfield: запросы, поля, причуды, правила вердикта «смотрим или нет».
- `docs/MARS-API.md` — что сайт использует из Mars API; по нему пишутся контрактные тесты. Менять — только с моего подтверждения.
- `docs/CONTENT.md` — разделы старого adrb.org, известные факты, вопросы к обществу.
- `docs/adr/` — архитектурные решения.

Перед работой прочитай раздел, который касается задачи. Документ и код расходятся — сообщи, сам не выбирай.

## Стек
Python 3.13, Django 6.1, PostgreSQL 17, Django admin, `django-modeltranslation`, Django templates + HTMX, чистый CSS. Фоновые обновления — management-команды в контейнере `scheduler` (supercronic). `httpx` + `tenacity`, Skyfield, `icalendar`. Тесты: pytest, pytest-django, respx, Playwright (`pytest-playwright`), axe-core. Инструменты: uv, ruff, mypy. Docker Compose: `web`, `db`, `scheduler`, `caddy`.

## Команды
Python запускается **только в контейнере**: на этой машине Windows Application Control блокирует бинарные модули из venv (psycopg, mypy) и Python, скачанный uv. Префикс — `docker compose -f docker-compose.dev.yml exec web`.
- поднять: `docker compose -f docker-compose.dev.yml up -d --build` → сайт `http://localhost:8000/sr/`, админка `/admin/`
- миграции: `… exec web python manage.py migrate`; новая — `makemigrations <app>`
- все проверки: скилл `/check`
- тесты: `… exec web python -m pytest -q tests` (слои: `-m unit`, `integration`, `views`, `contract`); e2e — `… exec web python -m pytest -q e2e`
- линтер: `… exec web ruff check .` и `ruff format .`; типы — `mypy .`
- переводы: скилл `/translations`
- обновить данные вручную: `… exec web python manage.py refresh_<7timer|openmeteo|mars|sky>`

Работаем на Windows: в командах — `docker compose …`, `git …`, `gh …`; без make.

## Правила кода
- Слои: view → сервис → модель/клиент источника. Формат чужого API знает только `apps/<app>/sources/`.
- Страницы никогда не ходят во внешние API: данные обновляют команды `refresh_*`, страница читает БД. Ошибка источника не стирает кэш; успех и ошибка — в `SourceStatus`.
- Настройки — только через переменные окружения. Никаких секретов и URL с ключами в коде.
- Время хранится в UTC, показывается в Europe/Belgrade.
- Тексты интерфейса — через gettext; переводимые поля моделей — через `modeltranslation`; `sr-latn` не хранится и не переводится — его даёт транслитерация ответа; слаги латиницей.
- Пользовательский HTML — только санитизированный.
- Каждая миграция обратима.
- Язык: код, комментарии, docstring, сообщения коммитов и README — на английском. Документы в `docs/`, роли и скиллы — на русском. Интерфейс сайта — сербский (ћирилица) и английский.
- Авторство снимков Марса (`credit`) и ссылки на источники прогноза видны всегда. Никаких логотипов NASA/JPL.

## Правила тестов
- Тесты — витрина проекта: проверяют суть (значения, тексты, порядок), а не только статус.
- Обычные тесты не ходят в сеть: источники мокаются `respx` на записанных фикстурах из `tests/fixtures/upstream/`. Живой Mars API — только маркер `contract_live` через `/mars-contract`.
- БД — настоящий PostgreSQL; каждый тест изолирован; время зафиксировано.
- Маркеры: `unit`, `integration`, `views`, `contract`, `contract_live`; e2e — отдельная папка `e2e/`.
- Падающий тест не ослабляют: сначала выясняют, кто не прав — код, тест или документ.

## Команда ролей
- `/stage <N>` — провести этап из `docs/PLAN.md`: план → моё «ок» → пары ролей параллельно → `/check` → `reviewer` (+ `security-reviewer`) → итог и сообщение коммита.
- Роли: `@agent-architect` (план этапа, модель данных, правила, ADR — до разработки), `@agent-backend-dev`, `@agent-frontend-dev`, `@agent-designer` (HTML-макеты), `@agent-qa-engineer` (pytest: unit, integration, views, contract; фикстуры), `@agent-e2e-qa` (Playwright, доступность), `@agent-data-engineer` (проверка источников и эталонов), `@agent-content-editor` (перенос с adrb.org, переводы), `@agent-devops` (Docker, CI, демо-выкладка), `@agent-reviewer`, `@agent-security-reviewer`.
- Скиллы проекта: `/check` (все проверки), `/commit-msg` (сообщение коммита), `/record-fixtures <источник>`, `/mars-contract` (контракт с Mars API), `/content-import <раздел>` (перенос с adrb.org), `/translations`, `/budget before|after`. `/release` появится на этапе 7.
- Внешние скиллы, которые пригодятся: `engineering:architecture` (ADR), `engineering:testing-strategy` (план тестов этапа), `security-review` и `code-review` (дополнительное ревью), `engineering:deploy-checklist` (перед выкладкой демо), `dataviz` (графики прогноза).

Цикл разработки (этап или отдельная доработка):
1. План — `architect` для модели и правил, `data-engineer` для источников (каждый запуск — внутри `/budget before` и `/budget after`); `/record-fixtures`, `/content-import` — до разработки; все внешние запросы этапа — одним списком на моё «ок».
2. Разработка — пары `backend-dev` + `qa-engineer`, `frontend-dev` + `e2e-qa`; `designer` до `frontend-dev`; `content-editor` параллельно.
3. Сборка — `/check`; ревью — `reviewer`, плюс `security-reviewer` при изменении публичной поверхности.
4. Mars API — `/mars-contract`, если этап его касается.
5. Коммит — `/commit-msg` и моё «ок»; пуш — отдельное «ок».

Владение файлами, чтобы параллельная работа не конфликтовала:
- `backend-dev` — `config/`, `apps/`, миграции, `pyproject.toml`, `uv.lock`, `.env.example`;
- `frontend-dev` — `templates/`, `static/`;
- `designer` — `design/`;
- `qa-engineer` — `tests/`, `scripts/record_fixtures.py`;
- `e2e-qa` — `e2e/`;
- `data-engineer` — `docs/DATA-SOURCES.md`, `docs/reports/`, `scripts/` (кроме `record_fixtures.py`);
- `content-editor` — `content/`, `locale/`;
- `devops` — `Dockerfile`, `.dockerignore`, `docker-compose*.yml`, `infra/`, `.github/`, `deploy/`;
- `architect` — `docs/ARCHITECTURE.md`, `docs/adr/`, `docs/proposals/`;
- тимлид (основная сессия) — остальное в `docs/`, `CLAUDE.md`, `README.md`, `.claude/`;
- `reviewer` и `security-reviewer` — ничего не меняют;
- агенты не запускают команды в фоне (`run_in_background`).

## Автономия architect и data-engineer
- Тимлид запускает `architect` и `data-engineer` сам, без моего «ок» на запуск. Мои «ок» на контракты, внешние запросы, коммиты и удаление данных остаются в силе.
- Бюджет: один запуск — не больше 5% недельного лимита токенов; учёт — `/budget`. Очевидно больше — только после моего «ок».

## Внешние системы
- **Mars API** — отдельный репозиторий и отдельный сервер (ноутбук, проект compose `mars`). Из этой сессии в его репозиторий не пишем и его стек не трогаем: нужна ручка — готовим текст задачи (`/mars-contract`).
- **adrb.org** — только чтение, только одобренные запросы (`/content-import`).
- **GitHub** — приватный репозиторий `Berezozol/adrb-site`; у каждого этапа — issue с меткой `stage:<N>` в milestone этапа. Источник правды — `docs/PLAN.md`.

## Git
Не коммитить и не пушить без моего «ок». В конце этапа предложи сообщение коммита (`/commit-msg`).
