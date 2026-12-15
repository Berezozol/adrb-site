# Сайт АДРБ

Новый сайт Астрономского друштва «Руђер Бошковић» (Белград, с 1934 г.) — с живым небом и Марсом внутри. Пишется как собственный проект и приходит в АДРБ готовым демо. Django-монолит: страницы, Django admin для волонтёров, фоновые обновления данных. Снимки Марса — из отдельного сервиса автора, Mars API (`Berezozol/mars-rover-api`); сайт — его первый реальный клиент.

В папке проекта лежит посторонний `tasteshift/` — отдельный репозиторий, не часть АДРБ (исключён из git, линтеров и образа); не трогать.

## Документы — источник правды
- `docs/PLAN.md` — этапы, критерии готовности, журнал.
- `docs/ARCHITECTURE.md` — принципы, стек, структура кода, модель данных, языки, внешние данные, тесты.
- `docs/DATA-SOURCES.md` — 7Timer, Open-Meteo, Skyfield: запросы, поля, причуды, правила вердикта «смотрим или нет».
- `docs/MARS-API.md` — что сайт использует из Mars API; по нему пишутся контрактные тесты. Менять — только с моего подтверждения.
- `docs/CONTENT.md` — разделы старого adrb.org, известные факты, вопросы к обществу.
- `docs/adr/` — архитектурные решения.

Перед работой прочитай раздел, который касается задачи. Документ и код расходятся — сообщи, сам не выбирай. Документ больше 30 КБ (ARCHITECTURE, PLAN, `design/README.md`, спецификации этапов) не читается целиком: `node .claude/tools/doc_index.js <файл>` даёт заголовки с номерами строк, дальше Read с `offset`/`limit` или Grep; хук `big_doc_guard.js` отклоняет чтение такого `.md` без `limit`. Закрытые этапы и старый журнал — в `docs/archive/PLAN-2026.md`.

## Стек
Python 3.13, Django 6.1, PostgreSQL 17, Django admin + тема Unfold (`django-unfold`, ADR 0008), `django-modeltranslation`, Django templates + HTMX, чистый CSS. Фоновые обновления — management-команды в контейнере `scheduler` (supercronic). `httpx` + `tenacity`, Skyfield, `icalendar`. Тесты: pytest, pytest-django, respx, Playwright (`pytest-playwright`), axe-core. Инструменты: uv, ruff, mypy. Docker Compose: `web`, `db`, `scheduler`, `caddy`.

## Команды
Python запускается **только в контейнере**: на этой машине Windows Application Control блокирует бинарные модули из venv (psycopg, mypy) и Python, скачанный uv. Префикс — `docker compose -f docker-compose.dev.yml exec web`. Python на хосте не падает, а виснет на часы вместе с вызвавшим его агентом, поэтому хук `.claude/hooks/host_python_guard.js` (Node) отклоняет в Bash и PowerShell `python`, `py`, `pip`, `uv run`, `pytest`, `mypy` без `docker`.
- поднять: `docker compose -f docker-compose.dev.yml --profile scheduler up -d --build` (без `--profile scheduler` не стартует `scheduler`, и прогноз через три дня устаревает; у сервисов `restart: unless-stopped`, после перезагрузки поднимаются сами) → сайт `http://localhost:8100/sr/`, админка `http://localhost:8100/admin/`. **Порт 8000 на этой машине занят production-сервером Mars API (его публикует Tailscale Funnel) — ADRB никогда не слушает 8000.**
- миграции: `… exec web python manage.py migrate`; новая — `makemigrations <app>`
- все проверки: скилл `/check`
- тесты: `… exec web python -m pytest -q tests` (слои: `-m unit`, `integration`, `views`, `contract`); e2e — `… exec web python -m pytest -q e2e`. Вывод краткий (`addopts` в `pyproject.toml`): только падения и ошибки, `--tb=short`, без предупреждений; `-q` — один раз, `-qq` теряет строку «N passed»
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
- `/stage <N>` — провести этап из `docs/PLAN.md`: спецификация (`/spec`) → моё «ок» → пары ролей параллельно → `/check` → `reviewer` (+ `security-reviewer`) → интерфейс глазами → итог, расход по ролям и сообщение коммита.
- Роли: `@agent-architect` (спецификация этапа, модель данных, правила, ADR — до разработки), `@agent-backend-dev`, `@agent-frontend-dev`, `@agent-designer` (HTML-макеты), `@agent-qa-engineer` (pytest: unit, integration, views, contract; фикстуры), `@agent-e2e-qa` (Playwright, доступность), `@agent-data-engineer` (проверка источников и эталонов), `@agent-content-editor` (перенос с adrb.org, переводы), `@agent-tech-writer` (README, инструкция для волонтёров, тексты для правления), `@agent-devops` (Docker, CI, демо-выкладка, дежурство), `@agent-reviewer`, `@agent-security-reviewer`. Модели: opus — у тех, кто планирует и принимает (`architect`, `reviewer`, `security-reviewer`), sonnet — у исполнителей; у `tech-writer` и `content-editor` — sonnet с `effort: medium`.
- Скиллы проекта: `/spec <задача>` (спецификация с критериями `AC-N` по `docs/proposals/_TEMPLATE.md`), `/check` (все проверки), `/commit-msg` (сообщение коммита), `/record-fixtures <источник>`, `/mars-contract` (контракт с Mars API), `/content-import <раздел>` (перенос с adrb.org), `/translations`, `/budget before|after`, `/usage-by-role` (расход токенов субагентов по ролям). `/release` появится на этапе 7.

Общие правила ролей:
1. Одна роль — одна зона файлов; параллельные роли не пересекаются.
2. Тесты пишет не тот, кто пишет код; QA работает по документам, а не по реализации.
3. Приёмку не отдают тому, кто писал: план и ревью — opus, код и тесты — sonnet.
4. Субагенты не видят разговор: тимлид передаёт задачу целиком — этап, критерии `AC-N`, файлы, разделы документов, точные имена на стыке.
5. Нечего придумывать: требование неясно — остановиться и спросить; документ и код расходятся — сообщить, сторону не выбирать.
6. Перед отчётом — самопроверка своей зоны (линтер, типы, свои тесты, просмотр результата).
7. Отчёт роли: что сделано и список файлов; решения, принятые самостоятельно, и почему; отступления от документов и вопросы; как проверить вручную.

Связь с главным чатом (тимлид следит за субагентами):
- Запуская субагента, тимлид ставит таймер на час — фоновую команду тимлида `sleep 3600` (роли сами в фоне ничего не запускают). Сработал, а отчёта нет — в главный чат идёт состояние агента: сколько работает, какие файлы его зоны изменены, что запущено в контейнере, нет ли зависшего процесса; дальше — ждать, спросить агента (`SendMessage`) или остановить — решает тимлид и говорит, что выбрал.
- Агент закончил — его итог сразу идёт в главный чат: что сделано, проверки, сомнения. Тимлид сначала сверяет отчёт с изменениями, потом пересказывает.
- Работают несколько: закончил один — тимлид оценивает остальных (по их ходу или спросив агента о прогнозе). Остальные закончат меньше чем за 10 минут — ждать и дать в главный чат один общий итог. Дольше — на усмотрение тимлида: ждать или сразу вывести промежуточный итог по закончившим, а остальных докладывать по мере окончания.
- Внешние скиллы, которые пригодятся: `engineering:architecture` (ADR), `engineering:testing-strategy` (план тестов этапа), `security-review` и `code-review` (дополнительное ревью), `engineering:deploy-checklist` (перед выкладкой демо), `dataviz` (графики прогноза).
- Impeccable (`pbakaus/impeccable`, ставится на этапе Д): `designer` — `init`, `document`, `shape`, `critique`, `audit`; `frontend-dev` — `polish`, `typeset`, `layout`, `adapt`, `harden`; `reviewer` — `critique` и `audit`, только чтение. Ограничения дизайна — в `PRODUCT.md` и `design/README.md`; правила этого файла сильнее советов Impeccable. Live-режим и хук Impeccable не используем.

Цикл разработки (этап или отдельная доработка):
1. Спецификация — `/spec`: цель, границы, критерии `AC-N`, задания ролям, внешние запросы, вопросы; мелкое пишет тимлид, нетривиальное — `architect`; стоп до моего «ок». `data-engineer` — для источников (каждый запуск — внутри `/budget before` и `/budget after`); `/record-fixtures`, `/content-import` — до разработки; все внешние запросы этапа — одним списком на моё «ок».
2. Разработка — пары `backend-dev` + `qa-engineer`, `frontend-dev` + `e2e-qa`; `designer` до `frontend-dev`; `content-editor` параллельно; `tech-writer`, если меняется то, что видят волонтёры или читатели README.
3. Сборка — `/check`; ревью — `reviewer`, плюс `security-reviewer` при изменении публичной поверхности.
4. Живая проверка — `/mars-contract`, если этап касается Mars API; интерфейс глазами — скриншоты изменённых страниц (три языка, две темы, 360 px) во встроенном браузере.
5. Итог — журнал этапа в `docs/PLAN.md`, `/usage-by-role`; коммит — `/commit-msg` и моё «ок»; пуш — отдельное «ок».

Владение файлами, чтобы параллельная работа не конфликтовала:
- `backend-dev` — `config/`, `apps/`, миграции, `pyproject.toml`, `uv.lock`, `.env.example`;
- `frontend-dev` — `templates/`, `static/`;
- `designer` — `design/`, `DESIGN.md` (сводка для Impeccable; расходится с `design/README.md` — прав `design/README.md`), `docs/reports/design-*.md`;
- `qa-engineer` — `tests/`, `scripts/record_fixtures.py`;
- `e2e-qa` — `e2e/`;
- `data-engineer` — `docs/DATA-SOURCES.md`, `docs/reports/` (кроме `design-*.md`), `scripts/` (кроме `record_fixtures.py` и `test-report*`);
- `content-editor` — `content/`, `locale/`;
- `devops` — `Dockerfile`, `.dockerignore`, `docker-compose*.yml`, `infra/`, `.github/`, `deploy/`, `scripts/test-report*`;
- `architect` — `docs/ARCHITECTURE.md`, `docs/adr/`, `docs/proposals/`;
- `tech-writer` — `README.md`, `docs/guide/` (инструкции для волонтёров), `docs/presentation/` (материалы для правления);
- тимлид (основная сессия) — остальное в `docs/`, `CLAUDE.md`, `.claude/`, `PRODUCT.md`, `.impeccable/`;
- `reviewer` и `security-reviewer` — ничего не меняют;
- агенты не запускают команды в фоне (`run_in_background`).
- Зоны зашиты в `.claude/hooks/zone_guard.py` (хук отклоняет запись роли вне её зоны; проверяет только Edit/Write, поэтому файлы пишутся только через них, не через Bash); при смене владения править и его.

## Автономия architect и data-engineer
- Тимлид запускает `architect` и `data-engineer` сам, без моего «ок» на запуск. Мои «ок» на контракты, внешние запросы, коммиты и удаление данных остаются в силе.
- Бюджет: один запуск — не больше 5% недельного лимита токенов; учёт — `/budget`. Очевидно больше — только после моего «ок».

## Внешние системы
- **Mars API** — отдельный репозиторий и отдельный сервер (ноутбук, проект compose `mars`). Из этой сессии в его репозиторий не пишем и его стек не трогаем: нужна ручка — готовим текст задачи (`/mars-contract`).
- **adrb.org** — только чтение, только одобренные запросы (`/content-import`).
- **GitHub** — приватный репозиторий `Berezozol/adrb-site`; у каждого этапа — issue с меткой `stage:<N>` в milestone этапа. Источник правды — `docs/PLAN.md`.

## Git
Не коммитить и не пушить без моего «ок». В конце этапа предложи сообщение коммита (`/commit-msg`).
