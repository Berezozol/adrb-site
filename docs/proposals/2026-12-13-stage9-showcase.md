# Этап 9. Витрина тестов, доступность и Lighthouse, CSP админки, подготовка к открытию кода — спецификация

Статус: одобрено владельцем 2026-12-13 («Да, по рекомендациям» — все 13 вопросов §10 по рекомендациям; внешние запросы §9 п. 1–7 одобрены, п. 8–9 — отдельно)
Автор: architect. База: `b4ccc32`. Issue: #? (метка `stage:9`; номер не проверялся).

## 0. Цель и границы
- **Цель:** у владельца появляется витрина проекта: зелёный CI с бейджем, отчёт о тестах по ссылке (покрытие, e2e, Lighthouse), доступность публичных страниц по WCAG 2.2 AA, Lighthouse ≥ 90 на мобильном, CSP у админки и всё, что нужно сделать до открытия кода, кроме самого открытия.
- **Входит** (остаток этапа 9 в `docs/PLAN.md`, строки 220–223):
  1. **Витрина тестов.** CI на `main` зелёный. `pytest-cov` становится dev-зависимостью с порогом. Отчёт делится на полный (артефакт CI) и публичный (без исходного кода). Сводка e2e группируется по сценариям. Бейджи и раздел о тестах в README. Job публикации на GitHub Pages готовится, но включается только после «ок» (Р3, вопрос 3).
  2. **Доступность и Lighthouse.** На публичных страницах axe проверяет правила WCAG 2.0/2.1/2.2 A и AA при любой серьёзности нарушения. Для админки известные находки Unfold записываются в allowlist: тест падает только на новых. Job CI `lighthouse` гоняет prod-подобный стек (`web`, `db`, `caddy`) с порогом ≥ 0,9 по четырём категориям на мобильном.
  3. **CSP админки.** Своя политика для `/admin/` с nonce у importmap редактора, `'unsafe-eval'` для Alpine/htmx и `frame-ancestors 'self'`. Шаг А — Report-Only со стражем в e2e, шаг Б — блокирующая (Р7, вопрос 7).
  4. **Открытие кода: только подготовка.** Поиск секретов по всей истории git (gitleaks), инвентарь того, что станет публичным, LICENSE, README. Варианты открытия — для решения владельца.
- **Не входит:**
  - Само открытие репозитория и публикация отчёта: внешние действия, нужны «ок» владельца и ответ общества на К8 (`docs/CONTENT.md`). Пункт 4 этапа 9 остаётся открытым.
  - Блокирующий CSP публичного сайта. Журнал 2026-12-12 «Этапу 7» относит его к этапу 7, здесь он не меняется.
  - Исправление находок axe в админке Unfold: фиксируются как известные (`docs/PLAN.md`, строка 222).
  - Пункты, которым нужен демо-хост (HSTS, заголовки на демо, Caddy вживую): этап 7, см. «Готово, когда».
  - Прочие пункты этапа 9 из журнала: мониторинг `SourceStatus`, лимит входа и 2FA, ICC-профиль, readonly `URLField`, digest базовых образов. Они остаются отдельными задачами.
- **Готово, когда** (уточнение строки 225 `docs/PLAN.md`, вопрос 10):

  | Условие из PLAN.md | Сейчас (эта спецификация) | Остаётся до этапа 7 |
  |---|---|---|
  | `check --deploy --fail-level WARNING` чистый | Под `config.settings.prod` с корректным env выдаётся ровно `security.W004` (уже так, журнал 2026-12-12), регрессия ловится AC-29. С `--fail-level WARNING` код выхода при этом **ненулевой**: «чистой» проверка в этом этапе не бывает | `W004` уходит, когда на хосте включён HSTS (`DJANGO_HSTS_SECONDS`), после этого проверка чистая (код 0) |
  | заголовки проверены на демо | Заголовки сайта, `/media/*` и `/admin/` проверены views-тестами и e2e на `live_server` | Проверка через Caddy и Funnel на демо-хосте |
  | отчёт тестов открывается по ссылке из README | Отчёт собирается в CI (полный — артефакт, публичный — `reports/public/`). README ссылается на workflow. Job Pages готов и выключен | Не этап 7. Публикация — после «ок» владельца (вопросы 2, 3) |
  | решение об открытии кода принято и выполнено | Подготовка: gitleaks, инвентарь, LICENSE, README, варианты | Не этап 7. Открытие — после ответа общества на К8 и решения владельца (вопрос 9) |

  Эта часть закрыта, когда все AC §2 зелёные (шаг Б CSP — если владелец его выбрал), `/check` зелёный, CI на `main` зелёный, reviewer и security-reviewer дали APPROVE.

## 1. Факты
Проверено чтением файлов и в контейнере `web` 2026-12-13, если не сказано иное.

**CI и отчёты**
1. **CI на `main` красный в четырёх последних завершённых прогонах** (`gh run list --limit 5`, 2026-12-13): коммиты `6e64d87`, `0ae1070`, `c55aabb` и предыдущий — `failure`, прогон для `b4ccc32` ещё шёл. Какой job падает — **не проверено** (логи не читались). С красным CI бейдж бессмыслен, поэтому первая задача — `devops` (AC-1).
2. `.github/workflows/ci.yml`, jobs: `lint`, `tests`, `e2e`, `audit`, `docker` (dev, prod). Actions закреплены по SHA. `permissions: contents: read`.
3. Покрытие в CI уже считается: `uv run --with pytest-cov … --cov=apps --cov=config --cov-report=term:skip-covered --cov-report=html:reports/coverage --cov-report=xml:reports/coverage.xml`. `pytest-cov` не входит в `pyproject.toml`: `--with` берёт версию, которую резолвит uv в момент прогона, она не закреплена в `uv.lock`. Порога нет, branch coverage нет, миграции входят в знаменатель.
4. Последнее локальное измерение — `reports/coverage.xml` от 2026-11-30, `coverage.py` 7.18.0: строк 4040, покрыто 3602, line-rate 0,8916, branch не измерялся. Цифра устарела: с тех пор прибавилось ~1400 тестов.
5. `scripts/test-report-html.py` (stdlib) собирает из JUnit XML `reports/index.html`: слои, падения, самые медленные тесты, ссылки. `scripts/test-report.sh` повторяет CI локально (`--no-e2e`, `--no-cov`, `--audit`). Артефакты CI — `test-report`, `e2e-report`, хранятся 30 дней.
6. `e2e/conftest.py` пишет трейс каждого теста (`context.tracing.start(screenshots=True, snapshots=True, sources=True)`) и сохраняет `test-results/<id>/trace.zip` и `failure.png` только для упавших тестов. CI копирует их в `reports/e2e-failures/`. HTML-репортёра у `pytest-playwright` нет, «отчёт Playwright» — это сводка JUnit плюс трейсы. В трейсе с `sources=True` лежат исходники тестов, а в HTML-отчёте `coverage.py` — исходный код `apps/` и `config/`. Пока репозиторий приватный, публиковать то и другое нельзя.
7. Объём: pytest ~4650 тестов за ~11 мин, e2e ~1570 за ~27 мин локально (данные тимлида). В CI прогоны длились 14–21 мин (`gh run list`).
8. README (зона `tech-writer`): бейджей нет, раздел «Tests» есть. Раздел «Status» устарел: перечислены этапы 0–5, небо (этап 6) стоит в «Planned». **Расхождение с `docs/PLAN.md`.**
9. Репозиторий `Berezozol/adrb-site` приватный (`CLAUDE.md`). Тариф GitHub владельца **не проверен**. По документации GitHub (здесь не проверено): Pages для приватного репозитория — только на платных тарифах, и такой сайт публичен. Бейдж статуса workflow приватного репозитория видят только пользователи с доступом.

**Доступность и Lighthouse**
10. axe-core 4.12.1 (из `axe_playwright_python/axe.min.js`). `assert_no_serious_a11y_violations` (`e2e/conftest.py`) блокирует только `serious` и `critical`, фильтра по тегам WCAG нет. `test_accessibility.py` проходит все публичные страницы в `sr`, `sr-latn`, `en` × 360/1280 × светлая/тёмная, плюс пустые состояния. Админка: полный axe не блокирует, проверяются только `color-contrast` вкладок и редактора (`ARCHITECTURE.md` §8).
11. Lighthouse ни разу не запускался (журнал Д2, 2026-12-01). Node в контейнере `web` нет (`node: not found`). Chromium Playwright в dev-образе лежит в `/ms-playwright` (`Dockerfile`, `PLAYWRIGHT_BROWSERS_PATH`). Что на `ubuntu-latest` предустановлены Node и Chrome — по документации runner-images, **не проверено** в этом репозитории.
12. Dev-стек — `runserver` с `DEBUG` (`docker-compose.dev.yml:21`), сжатия HTML нет. Prod-подобный стек: `gunicorn` за Caddy с `encode zstd gzip` и WhiteNoise (`docker-compose.yml`, `infra/Caddyfile`), порт `127.0.0.1:${ADRB_HTTP_PORT:-8180}`. Сервис `scheduler` в `docker-compose.yml` работает всегда и ходит в 7Timer, Open-Meteo, Mars API и `mars.nasa.gov`. Для Lighthouse в CI его поднимать нельзя.
13. **Расхождение:** с `.env.example` (`DJANGO_DEBUG=false`, `SITE_URL=` пусто, `DJANGO_CSRF_TRUSTED_ORIGINS=http://localhost:8180`) prod-подобный стек по README («`cp .env.example .env` … `docker compose up -d --build`») после этапа 9 не стартует. `validate_production_settings` при `DEBUG=False` требует `SITE_URL` на `https://`, его хост в `ALLOWED_HOSTS` и `CSRF_TRUSTED_ORIGINS` только `https://`. Вывод сделан по коду, **стек не запускался**.
14. При `SITE_ALLOW_INDEXING=false` (по умолчанию) `robots.txt` отдаёт `Disallow: /`. Аудит SEO Lighthouse `is-crawlable` на этом провалится и опустит категорию SEO.
15. Данные без сети: `load_content` (основной набор), `load_content --demo` (`content/demo/`: 6 событий, 2 записи блога, 1 наблюдение), `refresh_sky` (в сеть не ходит). Прогноз и Марс без сети в БД не попадают: команды загрузки из фикстур нет. Слаги demo: событие `primer-informativni-sastanak-prolecni-kurs-2027-01-30`, запись `primer-nebo-u-decembru-2026` (`nebo-meseca` — слаг тега; адрес исправлен 2026-12-13 после красного Lighthouse в CI).

**CSP**
16. `apps.core.middleware.SiteContentSecurityPolicyMiddleware` (подкласс `django.middleware.csp.ContentSecurityPolicyMiddleware`): для `reverse("admin:index")` с учётом script prefix сразу возвращает ответ без CSP. Для `MEDIA_URL` ставит `MEDIA_CSP`, для остальных путей — `SECURE_CSP`/`SECURE_CSP_REPORT_ONLY` (`config/settings/base.py:236–252`). Nonce: `process_request` ставит `request._csp_nonce = LazyNonce()`, публичный доступ — `django.middleware.csp.get_nonce(request)`, `build_policy(config, nonce)` подставляет его вместо `CSP.NONCE`. Существующий заголовок не перезаписывается.
17. Django 6.1 рисует media в штатном `admin/change_form.html` через `{% csp_nonce_attr media %}`, а это `media.render(attrs={"nonce": …})`. **Unfold 0.110.1 переопределяет `admin/change_form.html` и рисует `{{ media }}` без nonce** (`unfold/templates/admin/change_form.html:8`). В `skeleton.html` Unfold nonce тоже нет.
18. `django-js-asset` 5.0.0: `js_asset.media.Media` хранит `nonce`, есть `Media.from_media(media, nonce=…)` и `with_nonce(nonce)`, `render()` применяет nonce к importmap, CSS и JS. Будет ли `context["media"]` в `render_change_form` формы `Event`/`Post` экземпляром `js_asset.Media` и попадёт ли nonce в `<script type="importmap">` — **не проверено**: первый шаг `backend-dev` (спайк, AC-21).
19. ADR 0008, условие «Последствия»: «Свои шаблоны админки — только с новым ADR». Поэтому nonce даётся из Python (`render_change_form`), без переопределения шаблона.
20. Inline-стили в админке: `<style id="unfold-theme-colors">` (`skeleton.html:65`), `<style>` от htmx (`includeIndicatorStyles`). `setAttribute("style"…` встречается в `unfold/js/alpine/alpine.js` и `django_prose_editor/editor.js`, то есть нужен `style-src-attr`. URI `data:` в CSS Unfold, штатной админки, редактора и `static/vendor` — 0 (grep). `blob:` — 0.
21. Фреймы: Unfold ставит `@xframe_options_sameorigin` на `changelist_view`/`changeform_view` и открывает связанные объекты в `<iframe class="related-modal-frame">` (`ARCHITECTURE.md` §9). `prod.py:30` — `X_FRAME_OPTIONS = "DENY"`. Caddy не ставит `X-Frame-Options`/CSP (`infra/Caddyfile`).
22. Шаблон стража для админки уже есть: `e2e/test_csp_report_only.py` собирает события `securitypolicyviolation` скриптом `COLLECTOR` через `add_init_script`. Views-тесты заголовков — `tests/views/test_security_headers.py`.
23. **Расхождение:** `docs/PLAN.md`, этап 9 (строка 220) включает CSP админки в этап 9. Журнал 2026-12-12 («Этапу 7. … HSTS, CSP админки, блокирующий CSP») и заголовок `ARCHITECTURE.md` §9 «CSP админки — вход этапа 7» относят её к этапу 7. Спецификация следует `PLAN.md` и поручению владельца. Заголовок §9 architect поправит после «ок».

**Открытие кода**
24. В истории 17 коммитов, `.git` — 74 МБ. Быстрый read-only grep по `git log --all -p` на `ghp_…`, `AKIA…`, `BEGIN … PRIVATE KEY`, `tskey-` и по именам `.env`, `*.pem`, `*.key`, `credentials` дал 0 совпадений. **Это не заменяет gitleaks.**
25. Отслеживаются (`git ls-files`): `content/` (10 файлов — тексты adrb.org, основатели, биографии), `docs/CONTENT.md` (имена людей, вопросы обществу), `docs/presentation/` (31 картинка — скриншоты с текстами adrb.org), `docs/reports/` (152 картинки), `design/concepts/` (101 картинка, из них 4 снимка Марса NASA в `_assets/mars/`), `.claude/` (91 файл — роли, скиллы, Impeccable), `CLAUDE.md`, `PRODUCT.md`, `DESIGN.md`. Фото с adrb.org в репозитории нет (`content/` без картинок).
26. `LICENSE` нет. Шрифты — с лицензиями OFL (`static/fonts/LICENSE-SourceSans3.md`, `LICENSE-SourceSerif4.md`).
27. **Расхождение:** `docs/PLAN.md:223` ссылается на «вопросы 4 и 9» как на согласие на «тексты adrb.org и биографии». Вопрос 4 — про фото, вопрос 9 — про биографии председников. Согласие на тексты старого сайта, биографии и публикацию живых людей сведено в **К8** (`docs/CONTENT.md`, «Список вопросов клубу»), фото и афиши — в К4. Для открытия кода главное — К8: фото с adrb.org в репозитории нет, но на скриншотах в `docs/presentation/` и `docs/reports/` видны тексты.
28. Владение: `scripts/test-report-html.py` и `scripts/test-report.sh` по `CLAUDE.md` в зоне `data-engineer` (`scripts/`, кроме `record_fixtures.py`), хотя по смыслу это инструменты CI. Предложение — вопрос 11.

## 2. Критерии приёмки
Общие условия: обычные тесты в сеть не ходят. Где проверка — прогон CI, это сказано явно (слой «CI»), и проверяет её reviewer по логу прогона.

### 2.1. Витрина тестов
| AC | Вход → результат | Кто проверяет | Слой теста |
|---|---|---|---|
| AC-1 | Push в `main` после правок этапа → все jobs workflow `CI` (`lint`, `tests`, `e2e`, `audit`, `docker`, новые `lighthouse`, `secrets`) — `success`. Причина прошлых падений названа в отчёте `devops` | devops, reviewer | CI (лог прогона) |
| AC-2 | `pyproject.toml`: `pytest-cov` в группе `dev`, версия в `uv.lock`. `[tool.coverage.run]`: `source = ["apps", "config"]`, `branch = true`, `omit = ["*/migrations/*"]`. `[tool.coverage.report]`: `fail_under = N`, `skip_covered = true`, `show_missing = true`. В `ci.yml` и `scripts/test-report.sh` нет `--with pytest-cov` | reviewer | чтение файлов |
| AC-3 | `N` = целая часть покрытия (строки + ветви, `TOTAL` из `term`-отчёта) первого зелёного прогона `tests` с этими настройками минус 1. Покрытие ниже `N` → job `tests` падает с `FAIL Required test coverage of N% not reached` | devops | CI |
| AC-4 | Job `tests` дополнительно пишет `--cov-report=json:reports/coverage.json`. Артефакт `test-report` содержит `index.html`, `coverage/index.html`, `coverage.xml`, `coverage.json`, `junit/tests.xml` | devops | CI |
| AC-5 | `test-report-html.py OUT.html tests.xml --coverage-json coverage.json` на фикстуре (`coverage.json` из 3 файлов с `percent_covered` 100, 50, 0 и `totals.percent_covered` 60) → в HTML есть «Coverage 60%» и таблица из 3 строк (путь, %) по убыванию непокрытого. Строк исходного кода из фикстуры (поле `executed_lines` в нём есть, текста нет) и `<pre>` в выводе нет | qa-engineer | unit |
| AC-6 | `test-report-html.py OUT.html e2e.xml` на фикстуре JUnit с `classname` `e2e.test_forecast` (3 passed, 1 failed) и `e2e.test_mars` (2 passed) → в разделе e2e таблица по сценариям: `test_forecast` 3/1/0/0, `test_mars` 2/0/0/0. Сообщение падения показано под `test_forecast` | qa-engineer | unit |
| AC-7 | `test-report-html.py … --badges DIR` на фикстурах AC-5/AC-6 → `DIR/tests.svg` (текст `tests` и `9 passed, 1 failed`, цвет `#c62828` при падениях, `#2e7d32` без них) и `DIR/coverage.svg` (текст `coverage` и `60%`). Это валидный SVG (`xml.etree` парсит, корень `{http://www.w3.org/2000/svg}svg`), внешних ссылок (`href`, `url(`) нет | qa-engineer | unit |
| AC-8 | Job `report` (`needs: [tests, e2e, lighthouse]`, `if: ${{ !cancelled() }}`) скачивает артефакты и собирает `reports/public/`: `index.html` (pytest + e2e + покрытие таблицей + Lighthouse), `badges/`, `lighthouse/` (HTML-отчёты). В `reports/public/` нет каталога `coverage/`, файлов `trace.zip`, `*.py`, `coverage.xml` (проверка — шаг `find reports/public \( -name '*.py' -o -name 'trace.zip' -o -name 'coverage.xml' -o -path '*/coverage/*' \) | grep -q . && exit 1`). Артефакт `public-report` | devops | CI |
| AC-9 | Job `pages`: запускается только при `github.event_name == 'push' && github.ref == 'refs/heads/main' && vars.PUBLISH_TEST_REPORT == 'true'`. `permissions: pages: write, id-token: write` есть только у него. Публикует только `reports/public/` через `actions/upload-pages-artifact` и `actions/deploy-pages` (закреплены по SHA). Пока переменная не задана, job — `skipped` | devops, reviewer | CI + чтение `ci.yml` |
| AC-10 | README: первой строкой после заголовка — бейдж `https://github.com/Berezozol/adrb-site/actions/workflows/ci.yml/badge.svg?branch=main` со ссылкой на `…/actions/workflows/ci.yml`. Раздел «Tests» начинается с подраздела «What the tests check»: таблица слоёв с числом тестов на дату и одной строкой о том, что проверяет слой; как открыть отчёт (артефакты `test-report`, `e2e-report`, `public-report`; если Pages включены — адрес). «Status» соответствует `docs/PLAN.md` | tech-writer, reviewer | чтение (ручная) |

### 2.2. Доступность и Lighthouse
| AC | Вход → результат | Кто проверяет | Слой теста |
|---|---|---|---|
| AC-11 | Все сценарии `e2e/test_accessibility.py` (страницы × `sr`/`sr-latn`/`en` × 360/1280 × светлая/тёмная, пустые состояния, Марс, небо, прогноз) проверяются новой фикстурой `assert_no_wcag_violations`: axe с `runOnly` по тегам `WCAG_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]`, блокирует нарушение **любой** серьёзности → 0 нарушений. Найденные нарушения исправляет `frontend-dev`. Если исправление меняет дизайн (`design/README.md`) — вопрос владельцу до правки | e2e-qa | e2e |
| AC-12 | `e2e/test_admin_a11y_known.py`: полный axe (без `runOnly`) на `/admin/login/`, `/admin/`, списке и форме добавления `Event` и `Person`, светлая и тёмная тема, язык `sr` → множество `id` нарушений ⊆ `KNOWN_ADMIN_AXE_RULES = {"nested-interactive", "label-title-only", "region", "landmark-one-main", "aria-input-field-name"}`. Новое правило → падение с его `id` и `target`. Каждое правило в константе прокомментировано источником (`docs/PLAN.md:222`) | e2e-qa | e2e |
| AC-13 | `infra/lighthouse/lighthouserc.json`: `ci.collect.url` — ровно 15 адресов от `http://localhost:8180`: `/sr/`, `/en/`, `/sr-latn/`, `/sr/prognoza/`, `/sr/nebo/`, `/sr/mars/`, `/sr/dogadjaji/`, `/sr/dogadjaji/primer-informativni-sastanak-prolecni-kurs-2027-01-30/`, `/sr/blog/`, `/sr/blog/primer-nebo-u-decembru-2026/`, `/sr/o-drustvu/`, `/sr/teleskopi/`, `/sr/cene/`, `/sr/raspored/`, `/sr/kontakt/`. `numberOfRuns: 3`, настройки мобильного по умолчанию (без `preset: desktop`). `ci.assert.assertions`: `categories:performance`, `categories:accessibility`, `categories:best-practices`, `categories:seo` — `["error", {"minScore": 0.9, "aggregationMethod": "median-run"}]`. `ci.upload.target: "filesystem"`, `outputDir: "reports/lighthouse"`. `temporary-public-storage` не используется | devops, reviewer | чтение |
| AC-14 | Job `lighthouse`: пишет `.env` из шагов (`DJANGO_SECRET_KEY` из `openssl rand -base64 48`, `DJANGO_DEBUG=false`, `SITE_URL=https://localhost:8180`, `DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1`, `DJANGO_CSRF_TRUSTED_ORIGINS=https://localhost:8180`, `DJANGO_SECURE_SSL_REDIRECT=false`, `SITE_ALLOW_INDEXING=true`, `POSTGRES_*`/`DATABASE_URL` — значения CI) → `docker compose up -d --build web db caddy` (**без `scheduler`**) → `exec -T web python manage.py load_content`, `load_content --demo`, `refresh_sky` → `lhci autorun --config=infra/lighthouse/lighthouserc.json`. Медиана каждой категории на каждом адресе ≥ 0,9, иначе job падает и называет адрес и категорию. Артефакт `lighthouse-report` (`reports/lighthouse/`) | devops | CI |
| AC-15 | При прогоне AC-14 ни один контейнер не делает исходящих запросов к 7Timer, Open-Meteo, Mars API, `mars.nasa.gov`: в `docker compose ps` нет `scheduler`, в логах `web` нет `refresh_openmeteo`/`refresh_7timer`/`refresh_mars` | devops, reviewer | CI (лог) |
| AC-16 | `test-report-html.py … --lighthouse reports/lighthouse/manifest.json` на фикстуре (2 адреса × 3 прогона, у одного `isRepresentativeRun: true`, `summary` с 4 категориями) → таблица «Lighthouse (mobile)»: строка на адрес, 4 столбца, значения ×100 целыми у представительного прогона, ссылка на его `htmlPath`. Значение < 90 помечено классом `below` | qa-engineer | unit |
| AC-17 | Lighthouse ниже 0,9 → находки исправляет `frontend-dev` (шаблоны, CSS, статика), бэкенд — `backend-dev`. Повторный прогон AC-14 зелёный. Исправления не ломают AC-11 и существующие e2e | frontend-dev, e2e-qa | CI + e2e |

### 2.3. CSP админки (ADR 0015)
Общие имена — §7. Шаг А обязателен, шаг Б — по ответу на вопрос 7.

| AC | Вход → результат | Кто проверяет | Слой теста |
|---|---|---|---|
| AC-18 | Шаг А. `GET /admin/login/` → есть заголовок `Content-Security-Policy-Report-Only`, заголовка `Content-Security-Policy` нет. Политика = `build_policy(ADMIN_CSP_REPORT_ONLY, nonce)`, директивы ровно: `default-src 'self'; script-src 'self' 'unsafe-eval' 'nonce-<n>'; style-src 'self' 'unsafe-inline'; img-src 'self'; font-src 'self'; connect-src 'self'; frame-src 'self'; frame-ancestors 'self'; form-action 'self'; object-src 'none'; base-uri 'none'` (порядок — как в dict настроек) | qa-engineer | views |
| AC-19 | Два `GET /admin/login/` → `<n>` в заголовках разные, каждый — не короче 22 символов base64url (`secrets.token_urlsafe(16)`) | qa-engineer | views |
| AC-20 | Вошедший суперпользователь, `GET /admin/events/event/add/` и `GET /admin/blog/post/add/` → ровно один `<script type="importmap" nonce="<n>">`, `<n>` совпадает с nonce в заголовке ответа. `GET /admin/society/person/add/` (без редактора) → importmap нет, заголовок есть | qa-engineer | views |
| AC-21 | Спайк до AC-20: в отчёте `backend-dev` — тип `context["media"]` в `render_change_form` форм `Event`/`Post` и способ, которым nonce попадает в importmap. Если `js_asset.Media.from_media` недоступен для этого объекта — стоп и вопрос architect, без своих шаблонов (ADR 0008) | backend-dev | отчёт |
| AC-22 | Публичный сайт не меняется: `GET /sr/` → `Content-Security-Policy-Report-Only` с `frame-ancestors 'none'`, без `'unsafe-eval'` и без `nonce-`. `GET /media/<файл>` → `default-src 'none'; sandbox` (существующие тесты `test_security_headers.py` остаются зелёными без правок) | qa-engineer | views |
| AC-23 | `X-Frame-Options` не меняется: `GET /admin/events/event/add/` (вошедший) → `SAMEORIGIN`; `GET /admin/login/` → `DENY` | qa-engineer | views |
| AC-24 | Ответ view, у которого уже есть `Content-Security-Policy-Report-Only`/`Content-Security-Policy`, на `/admin/…` не перезаписывается (тестовый URL под префиксом админки или `csp_report_only_override`) | qa-engineer | views |
| AC-25 | `e2e/test_admin_csp.py` (`COLLECTOR` из `test_csp_report_only.py` через `add_init_script`), светлая и тёмная тема, `sr` и `en`: вход, `/admin/`, списки `Event`, `Post`, `Person`, `User`; формы добавления и изменения `Event` и `Post` с вводом текста в редактор во вкладках `sr` и `en` и сохранением; форма `Person` с загрузкой фото; открытие модального окна связанного объекта (`a.related-widget-wrapper-link`) и закрытие; командная панель (поиск) → 0 событий `securitypolicyviolation` | e2e-qa | e2e |
| AC-26 | Шаг Б (если выбран в вопросе 7): `ADMIN_CSP` = прежний `ADMIN_CSP_REPORT_ONLY`, `ADMIN_CSP_REPORT_ONLY = {}` → `GET /admin/login/` отдаёт `Content-Security-Policy` с теми же директивами, без Report-Only | qa-engineer | views |
| AC-27 | Шаг Б: AC-25 с `disposition == "enforce"` → 0 событий. Все `e2e/test_admin_*.py`, `test_events_blog_admin_to_site.py`, `test_society_admin_to_site.py`, `test_directions_admin.py`, `test_volunteer_groups.py`, `test_observation_posts.py` зелёные | e2e-qa | e2e |
| AC-28 | `ARCHITECTURE.md` §9: подраздел «CSP админки — вход этапа 7» становится «CSP админки» с итоговой политикой, проверками и правилом «при обновлении Unfold, `django-prose-editor` или `django-js-asset` — заново AC-20, AC-25» | architect | документ |
| AC-29 | `manage.py check --deploy --settings config.settings.prod --fail-level WARNING` с корректным env (`DJANGO_READ_ENV_FILE=false`, `SITE_URL=https://adrb.example`, `DJANGO_ALLOWED_HOSTS=adrb.example`, 64-символьный `DJANGO_SECRET_KEY`) → в выводе ровно `security.W004`, других `W`/`E` нет (регрессия от новых настроек CSP); из-за `W004` команда завершается с ненулевым кодом — тест это ожидает, а не считает падением (реализовано subprocess-ом: `tests/integration/test_prod_settings_process.py::test_check_deploy_fail_level_warning_reports_exactly_the_hsts_warning`). Код 0 — только с HSTS на демо (этап 7) | qa-engineer | integration (`call_command("check", deploy=True)` под override настроек или subprocess — на выбор qa, в отчёте) |

### 2.4. Подготовка к открытию кода
| AC | Вход → результат | Кто проверяет | Слой теста |
|---|---|---|---|
| AC-30 | gitleaks (закреплённая версия образа, вопрос 12) по всей истории: `docker run --rm -v <repo>:/repo:ro <image> git /repo --redact --report-format json --report-path /repo/reports/gitleaks.json` (или аналог с записью вне `:ro`) → 0 находок, либо каждая находка разобрана в `docs/reports/2026-12-XX-secrets-scan.md` (что, коммит, ложная или настоящая, что сделано). Настоящий секрет → стоп, вопрос владельцу (ротация, переписывание истории — только с его «ок») | devops (запуск), data-engineer (отчёт в `docs/reports/`) | ручная, один раз |
| AC-31 | Job CI `secrets`: gitleaks тем же образом по диапазону коммитов push/PR (`--log-opts="<base>..<head>"`), без выгрузки отчёта наружу. Новая находка → job падает | devops | CI |
| AC-32 | Инвентарь публичности: таблица путей из факта 25 с колонками «что внутри», «чьё», «нужно ли согласие (К4/К8)», «вариант без согласия: оставить / убрать из истории / заменить» — раздел §11 этой спецификации, подтверждает `content-editor` | content-editor | документ |
| AC-33 | `LICENSE` в корне: лицензия кода по ответу на вопрос 9. В README раздел «License» прямо говорит, что `content/`, скриншоты в `docs/presentation/`, `docs/reports/`, `design/concepts/` и тексты общества лицензией кода не покрываются, а шрифты — OFL (`static/fonts/LICENSE-*`). Файл кладёт тимлид (корень вне зон ролей) | тимлид, reviewer | чтение |

## 3. Решения
| # | Вопрос | Варианты | Рекомендация | Почему |
|---|---|---|---|---|
| Р1 | Покрытие: порог или только отчёт | а) только отчёт; б) порог «целевой» (90 %); в) порог-«пол» = измерено − 1, branch включён | **в** | Ловит регресс, но не заставляет писать тесты ради цифры. Ветви честнее строк. Миграции из знаменателя убираются |
| Р2 | Откуда `pytest-cov` | а) `--with` на лету (как сейчас); б) dev-зависимость в `uv.lock` | **б** | Версия закреплена и совпадает в CI и контейнере. `--with` при каждом прогоне берёт свежую версию из PyPI |
| Р3 | Где живёт отчёт | а) только артефакты CI; б) GitHub Pages этого репозитория; в) отдельный публичный репозиторий отчётов; г) внешний сервис (Codecov и т. п.) | **а сейчас, б после «ок»** (job `pages` готов и выключен переменной `PUBLISH_TEST_REPORT`); г — нет | Артефакты есть уже сейчас. Pages обходится без новых сервисов и токенов, но у приватного репозитория требует платного тарифа (факт 9, вопрос 2), а публикация — внешнее действие. Для «в» нужен второй репозиторий и токен деплоя. «г» — внешний сервис без ADR |
| Р4 | Что публично | а) весь `reports/`; б) `reports/public/`: сводка, таблица покрытия без исходников, Lighthouse, бейджи | **б** | В HTML покрытия и трейсах e2e лежит исходный код (факт 6). Пока код закрыт, его публиковать нельзя, а после открытия ссылка на код всё равно ведёт в репозиторий |
| Р5 | «Отчёт Playwright» | а) `pytest-html` (новая зависимость); б) своя сводка (`test-report-html.py`) + группировка по сценариям + трейсы падений в артефакте | **б** | Без новой зависимости, один формат для pytest и e2e. Трейсы уже пишутся (факт 6) |
| Р6 | Бейджи | а) shields.io/Codecov; б) бейдж workflow GitHub + свои SVG (`tests.svg`, `coverage.svg`) в публичном отчёте | **б** | Без внешнего сервиса. Свои SVG появятся в README только вместе с Pages |
| Р7 | Lighthouse: где и на чём | а) DevTools вручную; б) `lhci` в CI на dev-стеке; в) `lhci` в CI на prod-подобном стеке (`web`, `db`, `caddy`) | **в** | Измеряются настоящее сжатие, WhiteNoise и gunicorn. Прогон воспроизводим и записан. Node и npm-пакет нужны только в CI, в образы проекта не попадают |
| Р8 | Данные для Lighthouse | а) контент + demo + небо, прогноз и Марс пустые; б) новая команда загрузки прогноза и Марса из фикстур; в) живые `refresh_*` в CI | **а** | Без нового кода и без сети. Ограничение записывается в отчёт: главная, `/prognoza/` и `/mars/` измеряются в пустом состоянии, превью Марса не участвуют. «в» запрещено правилами (сеть в CI, production Mars API) |
| Р9 | Категории и пороги | а) только performance; б) четыре категории ≥ 0,9, медиана 3 прогонов; в) б, но performance — предупреждение | **б** | Так буквально написано в PLAN («≥ 90 на мобильном»). Если performance нестабилен на раннерах (3 прогона подряд по одному коммиту расходятся больше чем на 5 пунктов) — переход на «в» по решению владельца |
| Р10 | SEO и `robots.txt` | а) оставить `false`, SEO провалится; б) `SITE_ALLOW_INDEXING=true` только в `.env` job `lighthouse` | **б** | Тогда SEO измеряет разметку, а не закрытый демо-режим. Демо и prod по умолчанию не меняются |
| Р11 | axe на публичных страницах | а) как сейчас (`serious`/`critical`); б) теги WCAG A/AA до 2.2, любая серьёзность; в) б + правила `best-practice` | **б** | Проверяемая цель (WCAG 2.2 AA). `best-practice` (например, `region`) вне стандарта и даст шум |
| Р12 | Известные находки Unfold | а) не проверять; б) allowlist по `id` правил | **б** | Новое нарушение при обновлении Unfold будет замечено, известное не блокирует |
| Р13 | CSP админки: где | а) Caddy; б) Django, тот же middleware, отдельные настройки `ADMIN_CSP`/`ADMIN_CSP_REPORT_ONLY` | **б** | Nonce можно сгенерировать только в Django. Политика проверяется views-тестами в dev и CI. Caddy CSP не ставит (`ARCHITECTURE.md` §9) |
| Р14 | Importmap редактора | а) хеш при сборке; б) nonce через `render_change_form` в базовом классе админки; в) свой шаблон `admin/change_form.html` | **б** | Хеш меняется при каждой сборке (хешированные пути `ManifestStaticFilesStorage`). Свой шаблон по ADR 0008 требует нового ADR и расходится с Unfold при обновлении |
| Р15 | `style-src` админки | а) хеши `<style>`; б) `'self' 'unsafe-inline'` | **б** | Alpine и редактор ставят атрибут `style` (факт 20), хешами это не закрыть. Риск инъекции CSS в админке ниже риска поломки. Главная защита — `script-src` с nonce |
| Р16 | Report-Only или сразу блокирующая | а) сразу блокирующая; б) Report-Only до этапа 7; в) Report-Only (шаг А) → блокирующая (шаг Б) в этом же этапе, когда страж AC-25 и весь e2e админки зелёные | **в** | `report-uri` нет, поэтому Report-Only на демо новых данных не даст: всё видно только в e2e. e2e админки широкий (вход, формы, редактор, модальные окна, группы). Админка — самая ценная цель (сессия staff) |
| Р17 | ADR | — | ADR 0014 (публикация отчёта и Lighthouse CI), ADR 0015 (CSP админки) — черновики «предложен». ADR об открытии кода — после решения владельца | Внешний сервис публикации и новая политика безопасности трудно откатить. Открытие кода — решение владельца, вариантов в §10 достаточно |
| Р18 | Открытие кода | а) открыть этот репозиторий с историей как есть; б) приватный + публичный отчёт (Pages); в) новый публичный репозиторий с историей без `content/` и скриншотов (`git filter-repo`), этот остаётся приватным; г) ждать | **Сейчас — г + подготовка (AC-30…AC-33). После К8: «да» → а; «нет» или нет ответа → в. «б» — промежуточно, если тариф позволяет** | История — часть витрины, поэтому «а» лучше всего. «в» не переписывает рабочий репозиторий (необратимо, ломает ссылки на коммиты в `docs/`). `filter-repo` — внешняя загрузка и отдельное «ок» |
| Р19 | Лицензия кода | MIT; Apache-2.0; AGPL-3.0 | **MIT** | Витрина: минимум условий для читателя и работодателя. Apache-2.0 даёт патентную оговорку, но для сайта клуба она не нужна. AGPL ограничила бы другие клубы (цель 3) |

## 4. Изменения контрактов
нет (`docs/MARS-API.md` не меняется).

## 5. ADR
- **0014. Отчёт тестов: публичная витрина и Lighthouse CI** — `docs/adr/0014-test-report-showcase.md`, статус «принято» (владелец, 2026-12-13). Разделение отчёта на полный и публичный, GitHub Pages через переменную `PUBLISH_TEST_REPORT`, без внешних сервисов покрытия, `lhci` в CI на стеке без `scheduler`.
- **0015. CSP админки (Unfold)** — `docs/adr/0015-admin-csp.md`, статус «принято» (владелец, 2026-12-13). Отдельная политика для `/admin/` в Django, nonce importmap из `render_change_form`, `'unsafe-eval'` и `style-src 'unsafe-inline'` только для `/admin/`, шаги А/Б, правило повторного инвентаря.
- Открытие кода: ADR после решения владельца (вопрос 9).

## 6. Модель данных и поток
Моделей и миграций нет.

**Настройки** (`config/settings/base.py`, константы, не env — как `SECURE_CSP`):
- `ADMIN_CSP: dict[str, Any] = {}` (шаг А). Шаг Б — словарь из AC-18.
- `ADMIN_CSP_REPORT_ONLY: dict[str, Any]` = директивы AC-18 по порядку: `default-src [CSP.SELF]`, `script-src [CSP.SELF, CSP.UNSAFE_EVAL, CSP.NONCE]`, `style-src [CSP.SELF, CSP.UNSAFE_INLINE]`, `img-src`, `font-src`, `connect-src`, `frame-src`, `frame-ancestors`, `form-action` — `[CSP.SELF]`; `object-src`, `base-uri` — `[CSP.NONE]`. Шаг Б — `{}`.
- Существующие `SECURE_CSP`, `SECURE_CSP_REPORT_ONLY`, `MEDIA_CSP` не меняются.

**Поток CSP админки:** `SiteContentSecurityPolicyMiddleware.process_request` (родитель) ставит `LazyNonce`. `TranslatedModelAdmin.render_change_form` через `CSPNonceMediaMixin` заменяет `context["media"]` на `js_asset.media.Media.from_media(context["media"], nonce=get_nonce(request))`, `{{ media }}` Unfold рисует importmap с nonce. `process_response` на путях админки ставит `Content-Security-Policy` из `ADMIN_CSP` и `…-Report-Only` из `ADMIN_CSP_REPORT_ONLY` через `build_policy(config, get_nonce(request))`, если заголовка ещё нет. Пустой dict — заголовка нет.

**Поток отчёта:** `tests` → `test-report` (полный). `e2e` → `e2e-report` (полный, с трейсами падений). `lighthouse` → `lighthouse-report`. `report` собирает `reports/public/` из трёх артефактов → `public-report`. `pages` (выключен) публикует `public-report`.

## 7. Задания ролям и общие имена
Порядок: **devops AC-1 первым** (CI зелёный). Дальше параллельно пары `backend-dev` + `qa-engineer` (CSP, покрытие, скрипт отчёта) и `e2e-qa` (axe, allowlist, страж CSP). `frontend-dev` — после первого прогона AC-11/AC-14 по найденному. `tech-writer` — в конце, когда известны имена артефактов. `architect` — AC-28 после ревью.

| Роль | Задача | Файлы |
|---|---|---|
| devops | AC-1 (причина красного CI и исправление в своей зоне; если причина в чужой зоне — передать тимлиду с логом). AC-3, AC-4, AC-8, AC-9, AC-13–AC-15, AC-30 (запуск), AC-31. `ci.yml`: убрать `--with pytest-cov`, добавить `--cov-report=json:reports/coverage.json`, jobs `lighthouse`, `report`, `pages`, `secrets` (actions и образы закреплены по SHA/digest). Нужны ли правки `docker-compose.yml` для запуска без `scheduler` — в отчёте | `.github/workflows/ci.yml`, `infra/lighthouse/lighthouserc.json`, при необходимости `docker-compose.yml` |
| devops или data-engineer (вопрос 11) | `test-report-html.py`: `--coverage-json`, группировка e2e по сценариям, `--badges DIR`, `--lighthouse MANIFEST`, `--public` (без ссылок на `coverage/` и `e2e-failures/`). `test-report.sh`: без `--with pytest-cov`, флаг `--lighthouse` не добавлять (локально Node нет) | `scripts/test-report-html.py`, `scripts/test-report.sh` |
| backend-dev | AC-2 (`pyproject.toml`, `uv.lock`). AC-21 (спайк) → `ADMIN_CSP`, `ADMIN_CSP_REPORT_ONLY`, ветка админки в `SiteContentSecurityPolicyMiddleware.process_response`, `CSPNonceMediaMixin` в `TranslatedModelAdmin`. Шаг Б — смена двух настроек. `.env.example`: значения, с которыми prod-подобный стек стартует локально (факт 13: `SITE_URL=https://localhost:8180`, `DJANGO_CSRF_TRUSTED_ORIGINS=https://localhost:8180`) — с комментарием | `pyproject.toml`, `uv.lock`, `config/settings/base.py`, `apps/core/middleware.py`, `apps/core/admin_base.py`, `.env.example` |
| qa-engineer | AC-5, AC-6, AC-7, AC-16 (скрипт загружается через `importlib.util.spec_from_file_location`: в имени файла дефис). Фикстуры — `tests/fixtures/report/` (`tests.xml`, `e2e.xml`, `coverage.json`, `lighthouse-manifest.json`). AC-18–AC-20, AC-22–AC-24, AC-26 — в `tests/views/test_security_headers.py` или новом `tests/views/test_admin_csp.py`. AC-29 | `tests/` |
| e2e-qa | AC-11 (`assert_no_wcag_violations`, `WCAG_TAGS` в `e2e/conftest.py`; старая фикстура остаётся для мест, где проверка ограничена намеренно). AC-12, AC-25, AC-27 (шаг Б). Полный прогон e2e (~27 мин) — один раз в конце | `e2e/conftest.py`, `e2e/test_accessibility.py`, `e2e/test_admin_a11y_known.py`, `e2e/test_admin_csp.py`, `e2e/README.md` |
| frontend-dev | AC-17 и правки по AC-11. До правки, меняющей вид, — вопрос через тимлида | `templates/`, `static/` |
| content-editor | AC-32: подтвердить инвентарь §11 (что из `content/`, `docs/CONTENT.md`, скриншотов требует согласия К4/К8) | правок файлов нет, ответ в отчёте |
| data-engineer | Отчёт AC-30 по выводу gitleaks | `docs/reports/2026-12-XX-secrets-scan.md` |
| tech-writer | AC-10, раздел «License» (AC-33), «Status» по `docs/PLAN.md`, «Production-like stack» по новым значениям `.env.example` | `README.md` |
| тимлид | `LICENSE` (AC-33). `docs/PLAN.md`: «Готово, когда» (вопрос 10), строка 223 «вопросы 4 и 9» → «К8 (и К4 для фото)». `CLAUDE.md`: владение `scripts/test-report*` (вопрос 11). Переменная репозитория `PUBLISH_TEST_REPORT` и включение Pages — только после «ок» | `LICENSE`, `docs/PLAN.md`, `CLAUDE.md` |
| architect | AC-28, `ARCHITECTURE.md` §8 (отчёт, axe, Lighthouse) и §10 (ADR 0014, 0015) после «ок». Статусы ADR | `docs/ARCHITECTURE.md`, `docs/adr/` |

**Общие имена на стыке**
- Jobs CI: `lint`, `tests`, `e2e`, `audit`, `docker`, **`lighthouse`**, **`report`**, **`pages`**, **`secrets`**. Артефакты: `test-report`, `e2e-report`, **`lighthouse-report`**, **`public-report`**. Переменная репозитория: **`PUBLISH_TEST_REPORT`** (`'true'` — публиковать).
- Файлы отчёта: `reports/coverage.json`, `reports/lighthouse/manifest.json`, `reports/public/index.html`, `reports/public/badges/tests.svg`, `reports/public/badges/coverage.svg`, `reports/public/lighthouse/`.
- Флаги `test-report-html.py`: `--coverage-json PATH`, `--badges DIR`, `--lighthouse PATH`, `--public` (существующие `--title`, `--link` остаются).
- Lighthouse: `infra/lighthouse/lighthouserc.json`, 15 адресов AC-13, порт `8180`.
- Настройки: `ADMIN_CSP`, `ADMIN_CSP_REPORT_ONLY`. Класс: `apps.core.admin_base.CSPNonceMediaMixin`. Функция nonce: `django.middleware.csp.get_nonce`.
- e2e: фикстура `assert_no_wcag_violations`, константа `WCAG_TAGS`; `e2e/test_admin_a11y_known.py::KNOWN_ADMIN_AXE_RULES`; `e2e/test_admin_csp.py` (`COLLECTOR` берётся из `test_csp_report_only.py` или выносится в `conftest.py` — на выбор e2e-qa).
- Тестовые адреса админки: `/admin/login/`, `/admin/`, `/admin/events/event/add/`, `/admin/blog/post/add/`, `/admin/society/person/add/`. app_label — по умолчанию (`events`, `blog`, `society`; `apps/*/apps.py` проверены 2026-12-13); в тестах — `reverse("admin:events_event_add")`, `reverse("admin:blog_post_add")`, `reverse("admin:society_person_add")`.

## 8. Проверка и бюджет
- `/check` целиком: ruff, format, mypy, `makemigrations --check`, compilemessages, pytest, e2e. Полный e2e — один раз в конце (~27 мин), до этого — только затронутые файлы.
- CI: один зелёный прогон `main` со всеми jobs (AC-1), лог `lighthouse` с медианами, артефакт `public-report` скачан и просмотрен глазами (нет исходников, бейджи читаются).
- Глазами: если `frontend-dev` что-то правил — изменённые страницы в трёх языках, двух темах, 360 px. Админка: форма `Event` с редактором и модальное окно связанного объекта в обеих темах после шага Б.
- Бюджет: architect — этот запуск примерно 2–3 % недельного лимита, правка `ARCHITECTURE.md` после работ — < 1 %. data-engineer — отчёт gitleaks < 1 %.
- Объём (оценка): devops — 1–1,5 дня (причина красного CI неизвестна, это главный риск), скрипт отчёта — 0,5 дня, backend-dev — 0,5 дня, qa-engineer — 0,5 дня, e2e-qa — 0,5–1 день плюс прогоны, frontend-dev — от 0 до 1 дня (зависит от находок axe и Lighthouse, заранее неизвестно), tech-writer — 1–2 ч, тимлид — 1 ч.

## 9. Внешние запросы
Одобряются разом. Без «ок» ничего не скачивается и не публикуется.

| # | Куда | Сколько | Зачем |
|---|---|---|---|
| 1 | GitHub API (`gh run view --log-failed`) | 1–5 запросов чтения | AC-1: причина красного CI (devops) |
| 2 | PyPI (`pytest-cov`, `coverage`) | одно разрешение `uv lock` и пересборка dev-образа | AC-2 |
| 3 | GitHub: actions `actions/setup-node`, `actions/download-artifact`, `actions/upload-pages-artifact`, `actions/deploy-pages`, `actions/configure-pages` (если нужен) — поиск SHA релизов | разово при закреплении, далее — в каждом прогоне CI | AC-8, AC-9, AC-14 |
| 4 | npm registry: `@lhci/cli` (закреплённая версия, выбирается при установке) | каждый прогон job `lighthouse` (с кэшем npm) | AC-14 |
| 5 | Docker Hub в CI: `python:3.13-slim`, `postgres:17-alpine`, `caddy:2-alpine` | каждый прогон `lighthouse` (те же образы уже тянет job `docker`) | AC-14 |
| 6 | Chrome на раннере: предустановленный; если его нет — загрузка (Chrome for Testing или `npx playwright install chromium`) | каждый прогон `lighthouse` | AC-14 (выбор — devops, в отчёте) |
| 7 | Реестр образа gitleaks (`ghcr.io/gitleaks/gitleaks` или `zricethezav/gitleaks`), закреплённый digest | локально 1 раз, в CI — каждый прогон `secrets` | AC-30, AC-31 |
| 8 | GitHub Pages: включение в настройках репозитория, переменная `PUBLISH_TEST_REPORT` | — | **Отдельное «ок» после вопросов 2 и 3, не в этом наборе** |
| 9 | `git filter-repo` и создание нового публичного репозитория | — | **Отдельное «ок» после К8 и вопроса 9, не в этом наборе** |

Уже сделано при подготовке спецификации: один запрос чтения `gh run list --limit 5` (факт 1). Других запросов не было.

## 10. Вопросы владельцу
1. **Красный CI.** Разрешить `devops` прочитать логи падений (запрос 1) и чинить CI первой задачей этапа? — Рекомендация: да. Иначе бейдж будет красным, а `report` и `lighthouse` нечем проверить.
2. **Тариф GitHub.** Есть ли Pro/Team? Pages у приватного репозитория — только на платных тарифах. — Рекомендация: если нет, публичный отчёт появляется вместе с открытием кода, до этого — артефакты CI. Если есть, можно включить «б» из Р18 раньше.
3. **Публикация отчёта.** Когда включать `PUBLISH_TEST_REPORT`, и только публичную часть (Р4)? — Рекомендация: только `reports/public/`, включить после ответа на вопрос 2 отдельным «ок». Если публиковать полный отчёт — это равно открытию кода, и нужно сначала решить вопрос 9.
4. **Порог покрытия** (Р1): «пол» = измерено − 1, ветви включены, миграции исключены? — Рекомендация: да. Если нужен фиксированный порог (например, 90 %), сначала измерение, потом решение. Возможно, придётся дописывать тесты.
5. **Lighthouse** (Р7–Р9): CI на стеке без `scheduler`, прогноз и Марс пустые, четыре категории ≥ 90 с блокировкой? — Рекомендация: да. Если performance на раннерах нестабилен — перевести его в предупреждение (Р9 «в»).
6. **SEO в Lighthouse** (Р10): `SITE_ALLOW_INDEXING=true` только в job `lighthouse`? — Рекомендация: да. Иначе SEO будет ниже 90 из-за `Disallow: /`, и порог для SEO придётся снять.
7. **CSP админки** (Р16): шаг Б (блокирующая) в этом же этапе после зелёного e2e или Report-Only до этапа 7? — Рекомендация: шаг Б в этом этапе. Если «до этапа 7», AC-26/AC-27 переносятся туда, а этап 9 закрывается с Report-Only.
8. **`style-src 'unsafe-inline'` для `/admin/`** (Р15): согласны? — Рекомендация: да. Хеши сломают Alpine и редактор (факт 20), понадобятся свои шаблоны с новым ADR.
9. **Открытие кода** (Р18, Р19): цель — открыть этот репозиторий после «да» по К8, а при «нет» — новый публичный без `content/` и скриншотов? Лицензия кода — MIT? — Рекомендация: да и MIT. Сейчас только подготовка. При другом выборе меняются AC-33 и задача тимлида по `LICENSE`.
10. **«Готово, когда» этапа 9.** Перенести «`check --deploy` чистый» и «заголовки проверены на демо» в чек-лист этапа 7 (таблица §0)? — Рекомендация: да. Иначе этап 9 не закроется до демо-хоста, хотя всё локальное будет сделано.
11. **Владение `scripts/test-report*.{py,sh}`:** передать `devops` (правка `CLAUDE.md` тимлидом)? — Рекомендация: да, это инструменты CI. Если нет — их правит `data-engineer`, и ему нужна задача из §7.
12. **Внешние запросы §9, пункты 1–7:** одобрить разом? — Рекомендация: да. Пункты 8 и 9 — отдельно, позже.
13. **axe по WCAG при любой серьёзности** (Р11): если найдутся нарушения, правку дизайна согласовывать с вами по каждой? — Рекомендация: правки без изменения вида (атрибуты, `aria-*`, порядок заголовков) — без вопроса; цвет, размер, раскладка — с вопросом.

## 11. Инвентарь публичности (AC-32)
Черновик architect, поправки `content-editor` 2026-12-13 внесены (AC-32 подтверждён). Номера вопросов — `docs/CONTENT.md` («Список вопросов клубу», К-номера) и вопросы 9, 10, 16, 20 там же.

| Путь | Что внутри | Чьё | Согласие | Без согласия |
|---|---|---|---|---|
| `content/*.json` | переписанные тексты adrb.org (на сами тексты — К8), основатели, биографии председников (написаны Миланом Јеличићем — согласие на тексты или анонимное использование), цены, расписание. **Живые люди:** Дачић (председник сейчас), возможно Димитријевић, Кнежевић; в `blog.json` подпись «Бранко Миловановић»; в `events.json` — уведомление о скупштине с 12 кандидатами в управу, Дачић, Гашић (К6, вопрос 16) | общество, авторы текстов, названные люди | К8 (тексты, биографии, живые люди), К6 | убрать из истории (вариант «в» Р18), загрузка из приватного репозитория |
| `content/README.md` | URL фото adrb.org (К4); ПИБ, МБ, жиро-рачун общества (К13, решения нет); спам-ссылки `kattwilliams-tour.com`, `astromm.space` | общество | К4, К13 | убрать из истории; спам-URL убрать при публикации в любом варианте |
| `content/demo/` | вымышленные события и записи, без имён; `observations.json` без автора | проект | нет | оставить |
| `docs/CONTENT.md` | структура старого сайта, вопросы обществу; **имена есть** — в вопросах 9, 10, 16, 20, К6, К8; контакты организации (публичны, согласия не требуют); спам-ссылки (как выше) | проект + сведения об обществе | К8 (имена) | имена → роли («председник», «члан управе»); спам-URL убрать |
| `docs/presentation/` | картинки (31) — страницы нового сайта с фикстурами (биографии и т. д.); `.md` — имена в `prezentacija-za-upravu.md` | проект; тексты — общество | К8 | картинки — убрать из истории; в `.md` имена → роли |
| `docs/reports/` (152 картинки = 66 + 41 + 40 + 5) | скриншоты дизайна и проверок | проект; тексты — общество | К8 для скриншотов с текстами | убрать скриншоты с текстами, отчёты оставить; после удаления — битые ссылки в `design-review.md`, `design-d3.md` (поправить). Отчёты `r4`, `sky-*`, `forecast-*` — безопасны |
| `design/concepts/` (101 = 96 скриншотов + 1 картинка + 4 снимка NASA в `_assets/mars/`) | концепты; в HTML — адрес, телефон, «Од 1934.», слоган (факты общества); имён живых людей нет | проект; факты — общество; снимки — NASA (credit) | К8 для скриншотов и фактов общества | убрать скриншоты; снимки NASA оставить с авторством |
| `design/post-observation.html`, `design/about.html`, `design/critique-n7-n11.html` | макеты с именами, совпадающими с реальными (Миловановић, Јанковић) | проект | — | заменить на явно вымышленные имена |
| `.claude/skills/impeccable/` | сторонний пакет: лицензия Apache-2.0 (поле `license` в `SKILL.md`), файла `LICENSE`/`NOTICE` нет | `pbakaus/impeccable` | условия Apache-2.0 | добавить `LICENSE` (или `NOTICE` со ссылкой на `pbakaus/impeccable`) в каталог до открытия |
| `.claude/` (остальное), `CLAUDE.md`, `PRODUCT.md`, `DESIGN.md` | роли, скиллы, правила проекта; в `PRODUCT.md`, `DESIGN.md` — контакты общества; в `CLAUDE.md` — локальный путь `C:\Users\alexa` | автор | решение владельца (путь), контакты — публичны | путь убрать или обобщить |
| `apps/core/migrations/0002_initial_site_settings.py`, `apps/core/models.py` | контакты общества (начальные `SiteSettings`) | общество (публичные контакты) | нет (контакт организации) | оставить |
| `tests/` (`test_post_author`, `test_observation_model_rules`, `test_observation_admin`, `test_observation_pages`) | реальное имя «Бранко Миловановић» как тестовые данные | — | К8 | заменить на явно вымышленное (задача `qa-engineer`) |
| `docs/proposals/` (`stage-r4`, `critique-fixes`, `stage-3`) | имена людей | проект | К8 | имена → роли |
| весь репозиторий | телефон и `adrb@adrb.org` — 83 вхождения | общество (контакт организации) | нет | оставить |
| адрес `https://solindex.net` (публичный адрес Mars API владельца) | `.env.example`, `docs/ARCHITECTURE.md`, `docs/MARS-API.md`, `docs/PLAN.md`, `docs/adr/0013`, `docs/proposals/` (`stage9-hardening`, `stage-7`, `stage9-showcase`), `.claude/skills/mars-contract` | автор | решение владельца | оставить (адрес и так публичен через Funnel) или заменить на переменную |
| история git | имя и почта автора в коммитах; удалённые файлы остаются в старых коммитах | автор | решение владельца | удалённое из рабочего дерева в истории остаётся — только `git filter-repo` или новый репозиторий (вариант «в» Р18) |

## 12. 2026-12-13, после ревью
Отступления от первоначального текста спецификации, выявленные при разработке и ревью. Статус спецификации не меняется.

1. **AC-1, причина красного CI.** Валидатор prod-настроек этапа 9 требует `SITE_URL` (`https://`), его хост в `ALLOWED_HOSTS` и `https`-`CSRF_TRUSTED_ORIGINS`, а шаг `collectstatic` в `Dockerfile` давал только ключ и БД. Исправление: в том же `RUN` — фиктивные `SITE_URL=https://build.invalid`, `DJANGO_ALLOWED_HOSTS=build.invalid`, `DJANGO_CSRF_TRUSTED_ORIGINS=https://build.invalid` (не `ENV` образа). Матрица job `docker` — `fail-fast: false`. Факт 1 «какой job падает — не проверено» закрыт.
2. **Шаг Б CSP админки включён** (вопрос 7): `ADMIN_CSP` — блокирующая, `ADMIN_CSP_REPORT_ONLY = {}`; e2e-страж на практически всех страницах админки — 0 нарушений. §6 «Настройки» описывает шаг А, действует шаг Б.
3. **Nonce в админке вычисляется принудительно** — в §6 «Поток CSP админки» не было: `LazyNonce` Django 6.1 ложен до первого обращения и иначе выпадает из политики на страницах без inline-скриптов (`/admin/login/`).
4. **Ветка админки уважает `csp_override` / `csp_report_only_override`** (правка по ревью); AC-24 расширен этим случаем.
5. **AC-21 (спайк):** `js_asset.Media.from_media` в `render_change_form` применим, своих шаблонов нет — путь Р14 «б» подтверждён.
6. **Публичный отчёт (уточнение Р4, AC-8, решение тимлида в рамках ADR 0014):** из падений в `--public` — только имя теста и первая строка `message` ≤ 200 символов (трейсбек содержит исходники). HTML-отчёты Lighthouse в `reports/public/` **не копируются** (скриншоты с контентом общества, К8) — вместо «`lighthouse/` (HTML-отчёты)» в AC-8 только таблица оценок; AC-16 «ссылка на `htmlPath`» — только в полном отчёте. `pages` — только при `success()` и с явными `needs` (дополнение к AC-9).
7. **Цепочка поставки CI (дополнение к AC-14, §9 п. 4):** `@lhci/cli` — `npm ci` из `infra/lighthouse/package-lock.json`, не `npx` на лету; `persist-credentials: false` у checkout; `timeout-minutes` у jobs.
8. **Job `secrets` (дополнение к AC-31):** на PR изменение `.gitleaksignore` требует метку `secrets-ignore-approved`.
9. **Закрепление базовых образов** `postgres`, `caddy`, `python` по digest — не в этом этапе, остаётся этапу 7 (AC-16 там). §9 п. 5 — образы по тегу.
10. **AC-29 / «Готово, когда»:** `check --deploy --fail-level WARNING` даёт ровно `W004` и ненулевой код выхода; «чисто» — только с HSTS на демо (этап 7). Текст §0 и AC-29 уточнён.
11. **`X-Frame-Options` (reviewer NIT 8):** при `frame-ancestors` браузеры игнорируют XFO, поэтому на `/admin/login/` фактическая защита — `frame-ancestors 'self'`, а заголовок по AC-23 остаётся `DENY`. Записано в ADR 0015 и `ARCHITECTURE.md` §9.
12. **Правило санитайзера (security LOW-1):** из-за `'unsafe-eval'` в админке `apps/core/html.py` никогда не пропускает `x-*`, `hx-*`, `on*`, `style`; есть unit-тест. Пересмотреть `'unsafe-eval'`, когда Unfold даст CSP-сборку Alpine. Записано в ADR 0015 и `ARCHITECTURE.md` §9.
13. **AC-3, порог покрытия:** `fail_under` вписывается после первого зелёного CI — на момент ревью порога нет.
14. **Открыто, ждёт решения владельца:** `test_admin_login_has_only_known_axe_findings[chromium-dark]` красный — `color-contrast` 4,31:1 на `/admin/login/` в тёмной теме. Не исправлено и не внесено в allowlist AC-12.
15. **AC-32:** инвентарь §11 подтверждён `content-editor` с поправками; добавлены строки сверх факта 25 (миграция и модель с контактами, тестовые данные с реальным именем, макеты `design/*.html`, `docs/proposals/`, спам-ссылки, лицензия Impeccable, локальный путь в `CLAUDE.md`).
16. **AC-28:** `ARCHITECTURE.md` §8 (отчёт, axe, Lighthouse), §9 («CSP админки», `X-Frame-Options`, сборка образа, `check --deploy`), §10 (ADR 0014, 0015) обновлены; ADR 0014 и 0015 — «принято».
