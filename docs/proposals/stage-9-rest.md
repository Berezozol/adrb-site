# Этап 9 (остаток). Блокирующая CSP сайта, тревога по источникам, лимиты и закрепление образов — спецификация

Статус: принято (владелец, 2026-12-15; ответы — §10; ADR [0018](../adr/0018-source-monitoring.md))
Автор: architect. База: `eb69c9d`. Issue: метка `stage:9` (номер не проверялся).

Нумерация критериев своя: в тестах и отчётах — «AC-N stage-9-rest», чтобы не путать с AC прежних спецификаций этапа 9 (`2026-12-11-stage9-hardening.md`, `2026-12-13-stage9-showcase.md`).

## 0. Цель и границы
- **Цель:** у сайта до выкладки закрыто всё, что не зависит от демо-хоста. Публичная CSP блокирует. О сломанном источнике данных видно в логе `scheduler` и в шапке админки. У контейнеров есть потолок памяти, у Caddy — потолок тела запроса. Базовые образы закреплены по digest. ICC-профиль фото и ссылки в админке на данные чужого API не дают обхода.
- **Входит:**
  1. CSP публичного сайта: Report-Only → блокирующая (обмен двух настроек), страж e2e переводится на блокирующий режим.
  2. Мониторинг `SourceStatus`: команда `check_sources` + строка в `infra/crontab` + плашка Unfold `ENVIRONMENT` в шапке админки + колонка «Требует внимания» в списке статусов.
  3. `mem_limit` четырёх сервисов `docker-compose.yml`, согласованный с числом воркеров gunicorn.
  4. `request_body max_size` в `infra/Caddyfile` по маршрутам — согласован с лимитом фото.
  5. Базовые образы по digest в `Dockerfile` и `docker-compose.yml` + Dependabot (вопрос владельцу В3).
  6. ICC-профиль загруженного фото: ограничение размера и проверка заголовка; readonly URL в админке Mars — ссылка только для `http(s)`.
- **Не входит:**
  - Этап 7 (выкладка, в самом конце): Funnel, демо-хост, `ALLOWED_HOSTS`/`CSRF_TRUSTED_ORIGINS`/`SITE_URL` под демо, HSTS, `check --deploy` чистый на демо, проверка заголовков через Caddy и Funnel, изоляция сети демо, `MARS_API_PUBLIC_URL`, бэкапы, `/release`, лимит попыток входа и 2FA для `/admin/`, `http://` у 7Timer в `/release`.
  - Почта и внешние оповещения о сбоях источников — этап 7 или позже (на демо почта не настраивается).
  - Закрепление `postgres` в `docker-compose.yml` для разработки (`docker-compose.dev.yml`) — вопрос В4.
  - Согласие живых людей на биографии (К8): это не код.
  - Переоценка некоммерческого использования Open-Meteo — к слоям «запись» и «членство».
- **Готово, когда** (`docs/PLAN.md`, этап 9; уточнение): все AC ниже зелёные; CI зелёный; на публичных страницах `Content-Security-Policy` блокирующая, 0 нарушений в e2e; `check_sources` в расписании; в `docker-compose.yml` есть `mem_limit`, у образов — digest; `request_body` есть в Caddyfile. Пункты «Готово, когда» этапа 9 о витрине уже выполнены (см. §1.1). Остаются только открытие кода и публикация отчёта: они ждут К8 и отдельного «ок».

## 1. Факты

### 1.1. Что уже есть (не переделывать)
- 84c8736 (спецификация `2026-12-11-stage9-hardening.md`, ADR 0013):
  - `apps/core/outbound.py`: `trust_env=False`, `Accept-Encoding: identity`, сжатый ответ отклоняется, соединения только с публичными адресами (`MARS_API_ALLOW_PRIVATE_ADDRESS`);
  - `validate_production_settings`;
  - `Permissions-Policy`;
  - CSP сайта в режиме Report-Only;
  - `/media/*` — `default-src 'none'; sandbox` (Django и Caddy);
  - `cleanup_media` в crontab, удаление файла через `transaction.on_commit` (`apps/core/images.py::delete_file_after_commit`);
  - job `audit` (pip-audit).
- 864fcf0 (спецификация `2026-12-13-stage9-showcase.md`, ADR 0014, 0015):
  - блокирующая `ADMIN_CSP` с nonce;
  - actions закреплены по SHA;
  - jobs `lighthouse` (мобильный пресет, медиана ≥ 0,9, `infra/lighthouse/lighthouserc.json`), `report`, `pages` (выключен без `PUBLISH_TEST_REPORT`), `secrets` (gitleaks по всей истории, образ закреплён по digest);
  - покрытие с порогом 95;
  - axe с тегами `wcag2a, wcag2aa, wcag21a, wcag21aa, wcag22aa` (`e2e/conftest.py:22`);
  - бейдж CI, LICENSE (MIT, контент исключён), README.
- afd01b3 — хвосты перед открытием кода.
- **Витрина (п. 7 задачи):** все пункты «Готово, когда» этапа 9 о витрине есть в коде: отчёт в CI, покрытие с порогом, Lighthouse ≥ 0,9 мобильный, axe WCAG 2.2 A/AA, блокирующая CSP админки, gitleaks, LICENSE. Незакрытого нет. «CI зелёный» по коду не проверить — это проверка тимлида по последнему прогону.

### 1.2. CSP сайта
- `config/settings/base.py:239-252`: `SECURE_CSP = {}`, в `SECURE_CSP_REPORT_ONLY` — 10 директив, все `'self'`, `object-src`/`base-uri` `'none'`, `frame-ancestors 'none'`, без `report-uri`.
- `apps/core/middleware.py:51-86`: `SiteContentSecurityPolicyMiddleware` отдаёт `/admin/` политику `ADMIN_CSP*`, `MEDIA_URL` — `MEDIA_CSP`, остальным путям — родителя (`SECURE_CSP`/`SECURE_CSP_REPORT_ONLY`). **Когда `SECURE_CSP` станет непустой, `/admin/` её не получит:** ветка админки делает `return` раньше. Код middleware не меняется.
- `templates/` (без `admin/`): атрибутов `style=`, элементов `<style>`, inline `<script>` нет. Исключение — `<script type="application/ld+json">` в `templates/base.html:25-26`. Это блок данных, а не скрипт: браузер его не исполняет, и CSP `script-src` к нему не применяется. Подтверждение — `e2e/test_csp_report_only.py`: 0 событий `securitypolicyviolation` на главной (JSON-LD есть) в обеих темах.
- `static/js`: `eval`, `new Function`, `setAttribute('style')`, внешних URL нет. `static/js/moon-month.js:33` копирует `innerHTML` серверной разметки, в которой нет `style=`, — это безопасно.
- `static/css`: нет `data:`, внешних `url(…)` и `@import`.
- **Риск для параллельных сессий:** в макетах `design/redesign-2026-12/0*/style.css` есть `url("data:image/svg+xml,…")` (6+ мест), в `index.html` всех шести макетов — `style="…"` или `<style>`. При переносе в `static/`/`templates/` блокирующая `img-src 'self'` отрежет `data:`-картинки, а `style-src 'self'` — атрибуты `style` и элементы `<style>`. Решение Р1.3, правило — §7.2.
- Не проверено: технические страницы Django при `DEBUG=True` (debug 404/500) под блокирующей `style-src 'self'` могут потерять стили. Это касается только dev, текст страницы остаётся читаемым (Р1.4).
- Тесты, которые меняются: `tests/views/test_security_headers.py` (AC-23 «report-only», AC-26 «plain view»), `e2e/test_csp_report_only.py`.

### 1.3. SourceStatus
- `apps/core/models.py:86-144`: `STALE_FACTOR = 3`, `is_stale(now)` (нет `last_success_at` → `True`; иначе строго `now - last_success_at > 3 × expected_interval`), `consecutive_failures` (сбрасывается при успехе).
- Записывают статус:
  - `7timer` и `open-meteo` — `ForecastSnapshot.Source` в `apps/sky/models.py:27-28`, 3 ч и 1 ч;
  - `mars` и `mars-images` — `apps/mars/services.py:77-79`, 3 ч; `mars-images` пишется на каждом запуске, дошедшем до шага превью;
  - `sky` — `apps/sky/tonight.py:73-74`, 1 сутки.
- `apps/core/admin.py:56-79`: в `SourceStatusAdmin` только чтение, колонка `is_stale_now`.
- Своих шаблонов админки нет (условие ADR 0008), каталога `templates/admin/` нет. В Unfold 0.110.1 есть настройка `UNFOLD["ENVIRONMENT"]` — путь к callable `(request) -> [label, kind] | None`, плашка в шапке каждой страницы админки, без своих шаблонов. Не проверено по исходникам 0.110.1: проверяет `backend-dev` (шаг 0 задачи B2).

### 1.4. Память, воркеры, тело запроса
- `docker-compose.yml`: `web` — `gunicorn … --workers 3` (sync), `scheduler` — supercronic. У `db` (`postgres:17-alpine`) и `caddy` (`caddy:2-alpine`) лимитов нет. `Dockerfile` CMD дублирует `--workers 3`, compose его перекрывает.
- Ревью этапов 2, 4, 5:
  - загрузка фото на 49 Мп — до ~450 МБ на воркер, `web` ≥ 1 ГБ;
  - `scheduler` — превью PNG до 50 Мп (~650 МБ), распаковка ответа ~65 МБ на блок, `raw` до 2 МБ.
- Лимит фото: `PHOTO_MAX_BYTES = 5 MiB`, `MAX_PIXELS = 50_000_000` (`apps/core/images.py:29-32`).
- `DATA_UPLOAD_MAX_NUMBER_FILES = 20` (`config/settings/base.py:130`). `DATA_UPLOAD_MAX_MEMORY_SIZE` — по умолчанию Django, 2,5 МБ: только не-файловая часть тела.
- **Расхождение с ревью этапа 2 («≈ 6 МБ»):** форма записи в админке (`apps/blog/admin.py`, `ObservationPhotoInline`, `max_num = OBSERVATION_PHOTOS_MAX = 12`) отправляет обложку и до 12 фото **одним POST** — до 13 × 5 МиБ ≈ 65 МиБ. Единый лимит 6 МБ сломает сохранение записи с несколькими фото. Решение Р4.
- Публичных форм с POST нет: в `templates/` вне admin нет `method="post"`, переключатель языка — ссылки.

### 1.5. Образы
- `Dockerfile`:
  - `FROM python:3.13-slim AS supercronic`;
  - `FROM python:3.13-slim AS base`;
  - `COPY --from=ghcr.io/astral-sh/uv:0.13.9`.
- `docker-compose.yml`: `postgres:17-alpine`, `caddy:2-alpine`. `docker-compose.dev.yml:37`: `postgres:17-alpine`.
- `.github/dependabot.yml` нет. Образ gitleaks в CI уже закреплён по digest (прецедент).

### 1.6. ICC и readonly URL
- `apps/core/images.py:131-139`: `icc_profile` переносится в новый файл как есть, без проверки. Файл ≤ 5 МиБ, значит и профиль ≤ 5 МиБ. В PNG профиль (`iCCP`) Pillow распаковывает с потолком `ImageFile.MAX_TEXT_CHUNK` (1 МиБ). Это по исходникам Pillow; на версии из `uv.lock` не проверено.
- Readonly URL-поля в админках: только `MarsPhoto.image_url`, `full_image_url`, `source_link` (`apps/mars/admin.py:30-48`). Их пишет `refresh_mars` из ответа Mars API, проверки схемы при записи нет. На странице проверка есть только в `MarsPhoto` (`apps/mars/models.py:121`). У полей `SiteSettings.facebook_url`/`instagram_url` и `Event.registration_url` есть право `change` у волонтёров (`apps/core/groups.py`), значение проходит `URLValidator` формы (только `http/https/ftp/ftps`). У `apps/sky/admin.py` и `apps/events/admin.py` readonly-полей с URL нет.
- `javascript:` в `href` админки уже блокирует `ADMIN_CSP`: нет `'unsafe-inline'` в `script-src`. Задача Б3 — вторая линия защиты.

## 2. Критерии приёмки
| AC | Вход → результат | Кто проверяет | Слой теста |
|---|---|---|---|
| AC-1 | `GET` каждой публичной страницы из `PUBLIC_PAGES` (`tests/views/test_security_headers.py`) → заголовок `Content-Security-Policy` ровно `CSP_HEADER` (те же 10 директив и порядок, что были в Report-Only); заголовка `Content-Security-Policy-Report-Only` нет | qa-engineer | views |
| AC-2 | `GET /admin/login/` и `/admin/` → `Content-Security-Policy` = политика `ADMIN_CSP` (с `'unsafe-eval'` и nonce), а не `CSP_HEADER`; заголовок один | qa-engineer | views |
| AC-3 | `GET /media/blog/nepostoji.jpg` → `MEDIA_CSP_HEADER`, без Report-Only (как было); view с заранее поставленным `Content-Security-Policy` → заголовок не перезаписан (`tests/views/security_urls.py`) | qa-engineer | views |
| AC-4 | e2e `e2e/test_csp_site.py` (замена `test_csp_report_only.py`): страницы `/sr/`, `/en/`, `/sr-latn/`, `/sr/prognoza/`, `/sr/nebo/`, `/sr/mars/`, `/sr/dogadjaji/`, деталь события, `/sr/dogadjaji/arhiva/`, `/sr/blog/`, деталь записи, `/sr/blog/posmatranja/`, `/sr/o-drustvu/`, `/sr/teleskopi/`, `/sr/cene/`, `/sr/raspored/`, `/sr/kontakt/`, 404; темы `light`/`dark` → в ответе `content-security-policy`, нет `-report-only`; `window.__cspViolations == []` | e2e-qa | e2e |
| AC-5 | под блокирующей CSP на главной: `html[data-theme]` переключается кнопкой темы; у героя есть `data-sky-state`; блок месяца Луны превращён в кнопки (`[data-testid="moon-month-big"]` и `button.moon-day` ≥ 1) → JS реально исполнился | e2e-qa | e2e |
| AC-6 | весь набор `e2e/` зелёный под блокирующей CSP (обе политики — сайт и админка — блокирующие) | e2e-qa | e2e |
| AC-7 | `check_sources`: строки для всех 5 источников `MONITORED_SOURCES` свежие, `consecutive_failures` < 3 → код выхода 0, stdout ровно `OK: 5 sources`, stderr пуст | qa-engineer | integration |
| AC-8 | правила тревоги (таблица §6.2) на граничных значениях: `consecutive_failures` 2 → нет, 3 → `failures`; `now - last_success_at` = 3 × интервал → нет, + 1 с → `stale`; `last_success_at = None` → `stale`; строки нет → `missing`; сразу `stale` и `failures` → `reasons=stale,failures` (порядок фиксирован) | qa-engineer | unit (`source_alerts`) |
| AC-9 | `check_sources` при тревоге у `mars` (4 сбоя) → код выхода 1, stdout пуст, stderr ровно одна строка формата §6.2: `ALERT source=mars reasons=failures consecutive_failures=4 last_success_at=2026-12-15T09:41:00Z last_error="…"`; `last_error` обрезан до 200 символов, кавычки и переводы строк экранированы | qa-engineer | integration |
| AC-10 | строка `SourceStatus` с неизвестным именем (не из `MONITORED_SOURCES`), устаревшая → не даёт тревоги | qa-engineer | unit |
| AC-11 | `MONITORED_SOURCES` == {`ForecastSnapshot.Source.values`} ∪ {`apps.mars.services.SOURCE`, `IMAGES_SOURCE`} ∪ {`apps.sky.tonight.SKY_SOURCE`} (страж от переименования источника) | qa-engineer | unit |
| AC-12 | `infra/crontab` содержит строку `29 * * * *    python /app/manage.py check_sources` | qa-engineer | unit (чтение файла) |
| AC-13 | суперпользователь, у `mars` 3 сбоя → `GET /admin/` и `GET /admin/core/sourcestatus/` (язык админки `en`) содержат текст `1 data source needs attention`; тревог нет → текста нет; staff без права `core.view_sourcestatus` при тревоге → текста нет; аноним на `/admin/login/` → текста нет, 200 | qa-engineer | views |
| AC-14 | список `SourceStatus` в админке: колонка `Needs attention` (булева) истинна ровно у строк с тревогой | qa-engineer | views |
| AC-15 | `docker-compose.yml`: `mem_limit` — `web: 1536m`, `scheduler: 1g`, `db: 512m`, `caddy: 128m`; `web` — `--workers 3`; CI-шаг `infra-config` (job `docker`) — `docker compose -f docker-compose.yml config --format json` + `jq` сверяет четыре значения | devops | CI |
| AC-16 | `infra/Caddyfile`: в `handle /admin/*` — `request_body { max_size 70MB }`; в общем `handle` — `request_body { max_size 1MB }`; CI-шаг `infra-config` — `caddy validate --adapter caddyfile` на закреплённом образе Caddy → код 0 | devops | CI |
| AC-17 | `tests/unit/test_infra_pins.py`: каждая строка `FROM` и `COPY --from=` в `Dockerfile` и каждое `image:` в `docker-compose.yml` имеет вид `<имя>:<тег>@sha256:<64 hex>`; Caddyfile содержит оба `max_size` из AC-16, и `70MB` ≥ `13 × PHOTO_MAX_BYTES` (импорт из `apps.blog.models`/`apps.core.images`) | qa-engineer | unit |
| AC-18 | job CI `docker` собирает образ из закреплённых digest (зелёный) | devops | CI |
| AC-19 | `strip_image_metadata` с ICC-профилем 1 048 576 байт, корректный заголовок (`size` = длина, `acsp` на 36–39) → профиль в результате; 1 048 577 байт → профиля нет, фото сохранено, в логе `apps.core.images` WARNING `Dropped ICC profile`; 127 байт, неверная подпись, `size` ≠ длина → профиля нет | qa-engineer | unit |
| AC-20 | `MarsPhoto` с `source_link = "javascript:alert(1)"`, `full_image_url = "data:text/html,…"` → страница изменения в админке не содержит `href="javascript:` и `href="data:`, значения видны текстом; `https://…` → `<a href="https://…" rel="noopener noreferrer" target="_blank">` | qa-engineer | views |
| AC-21 | `apps.core.admin_base.safe_url_link`: `http`/`https` (любой регистр схемы) → ссылка; `javascript:`, `JaVaScRiPt:`, `data:`, `vbscript:`, `//host`, `""` → текст (`""` → `"—"`); значение экранируется | qa-engineer | unit |
| AC-22 | `docker compose -f docker-compose.dev.yml` и `.env.example` не изменены; новых Python-зависимостей нет (`uv.lock` без изменений) | reviewer | ручная (diff) |

## 3. Решения
| Вопрос | Варианты | Рекомендация | Почему |
|---|---|---|---|
| Р1.1 Перевод CSP сайта | а) обмен двух настроек; б) env-флаг `CSP_ENFORCE` | а) `SECURE_CSP = {…}`, `SECURE_CSP_REPORT_ONLY = {}`. Откат — обратный обмен, как у админки (комментарий в `base.py`) | так же устроено у `ADMIN_CSP`; флаг окружения дал бы демо-хост без CSP по ошибке |
| Р1.2 Страж e2e | а) переименовать и перевести на enforce; б) держать оба | а) `e2e/test_csp_site.py`, `test_csp_report_only.py` удалить; добавить AC-5 (JS реально работает) | под enforce нарушение — уже поломка, а не отчёт; один страж |
| Р1.3 `data:` в CSS макетов | а) строго: SVG — файлами в `static/img/`; б) `img-src 'self' data:` | а). Б) — запасной вариант, его включает тимлид без нового ADR, если перенос в файлы неудобен | `data:`-картинки не исполняют скрипт, но строгая политика проще в проверке; файлы кешируются |
| Р1.4 Debug-страницы Django в dev | а) оставить; б) Report-Only в `dev.py` | а) | e2e и Lighthouse должны видеть ту же политику, что демо; debug-страница остаётся читаемой |
| Р2.1 Где тревога | а) команда + лог `scheduler`; б) + плашка в админке; в) почта | а) + б). Почта — этап 7 | без внешних сервисов; плашку видит волонтёр, лог — дежурный (`docker compose logs scheduler`) |
| Р2.2 Плашка в админке | а) `UNFOLD["ENVIRONMENT"]`; б) свой `templates/admin/index.html`; в) `messages` на index | а) | ADR 0008: своих шаблонов админки нет; `ENVIRONMENT` — на всех страницах, без шаблона. Если у 0.110.1 этого ключа нет — стоп, к architect (вариант в — запасной) |
| Р2.3 Порог | а) константа `SourceStatus.ALERT_FAILURES = 3`; б) env | а) | рядом со `STALE_FACTOR`, одно значение для всех экземпляров; меньше вариантов для тестов |
| Р2.4 Какие источники | а) фиксированный `MONITORED_SOURCES`; б) все строки таблицы | а) + страж AC-11 | удалить устаревшую строку в админке нельзя (`has_delete_permission = False`) — она давала бы вечную тревогу; отсутствие строки — тоже тревога |
| Р2.5 Как часто | ежечасно `29 * * * *` | да | минута не занята другими командами; при интервале 1 ч у Open-Meteo stale наступает через 3 ч |
| Р3 Память | а) `web` 1 ГБ + 2 воркера; б) `web` 1,5 ГБ + 3 воркера | б) `web 1536m`, `scheduler 1g`, `db 512m`, `caddy 128m` (≈ 3,2 ГБ) | 3 × ~80 МБ база + две одновременные загрузки 49 Мп (2 × 450) ≈ 1,15 ГБ; три сразу — OOM убьёт воркер, gunicorn его перезапустит; `scheduler`: 650 МБ превью + ~200 МБ Python/Skyfield; Postgres с `shared_buffers` 128 МБ по умолчанию |
| Р4 Тело запроса | а) 6 МБ на всё; б) по маршрутам | б) `/admin/*` — 70 МБ (13 × 5 МиБ + поля), остальное — 1 МБ | а) ломает запись с фото (§1.4); публичных POST нет. **Принятый риск (security-ревью, LOW):** `/admin/*` принимает до 70 МБ и до входа — `CsrfViewMiddleware` разбирает multipart до проверки входа; при 3 воркерах до ~210 МБ временных файлов, память ограничена `mem_limit`. Решение: на этапе 7 `/admin/` не публикуется через Funnel (только tailnet); при публикации админки сузить 70 МБ до путей add/change моделей с фото, остальное `/admin/*` — 1 МБ |
| Р5.1 Формат закрепления | а) `тег@sha256:<индекс>`; б) только digest | а), digest **индекса** (multi-arch), не платформенного манифеста | тег читается человеком и Dependabot; индекс работает на amd64 (CI) и arm64 |
| Р5.2 Обновление digest | а) Dependabot `docker` + `docker-compose` + `github-actions`, раз в месяц; б) вручную перед `/release` | а) — вопрос В3 | закреплённые SHA actions и образов без бота устаревают тихо; PR от бота проходит весь CI. Python-зависимости (`uv`) Dependabot **не** обновляет — осознанно: уязвимости ловит job `audit` (pip-audit), `uv.lock` обновляется вручную. Образ `postgres` в `services` CI закреплён тем же digest, что в `docker-compose.yml` |
| Р5.3 dev-compose | а) закрепить; б) не трогать | б) — вопрос В4 | смена строки `image:` пересоздаёт контейнер `db` общего dev-стека при следующем `up` |
| Р6.1 ICC | а) `ImageCms`; б) потолок размера + проверка заголовка; в) выкидывать всегда | б) `PHOTO_ICC_MAX_BYTES = 1 MiB`, длина ≥ 128, `size` в байтах 0–3 (big-endian) = длина, `b"acsp"` на 36–39; иначе профиль выбрасывается, фото принимается, WARNING | без нового разбора LittleCMS на сервере; в) испортит цвета снимков с камер в Adobe RGB/P3 |
| Р6.2 readonly URL | а) проверка схемы при записи в `refresh_mars`; б) отображение в админке | б) helper `safe_url_link` + поля-методы в `MarsPhotoAdmin`. А) — нет: меняет поведение по контракту `docs/MARS-API.md` (меняется только с «ок» владельца) | страница уже фильтрует (`models.py:121`); админке нужна та же защита |

## 4. Изменения контрактов
`docs/MARS-API.md` не меняется.

## 5. ADR
- **[ADR 0018](../adr/0018-source-monitoring.md) «Тревога по источникам без внешних сервисов»** (принят 2026-12-15): контекст — §1.3; варианты — Р2.1–Р2.4; решение — `check_sources` (код выхода, stderr) в crontab `scheduler` и `UNFOLD["ENVIRONMENT"]`; последствия — доставка тревоги наружу (почта, проверка снаружи) отложена до этапа 7; новый источник обязан попасть в `MONITORED_SOURCES` (страж AC-11). Пишет architect после «ок».
- Остальное — без ADR (обратимо одной правкой): CSP (порядок задан ADR 0015 и §9), лимиты, digest, ICC, `safe_url_link`.

## 6. Модель данных и поток
Миграций нет. Новых env нет. Новых зависимостей нет.

### 6.1. Имена
- `apps/core/models.py`: `SourceStatus.ALERT_FAILURES = 3` (константа класса); свойство модели только про сбои — `has_alert_failures` (`consecutive_failures >= ALERT_FAILURES`). Не путать с колонкой админки `needs_attention` — она про любую причину (`missing`/`stale`/`failures`).
- `apps/core/monitoring.py` (новый):
  - `MONITORED_SOURCES: tuple[str, ...] = ("7timer", "open-meteo", "mars", "mars-images", "sky")` — строки, без импорта из `sky`/`mars`, чтобы не было циклов (сверку даёт AC-11);
  - `@dataclass(frozen=True) class SourceAlert: source: str; reasons: tuple[str, ...]; consecutive_failures: int; last_success_at: datetime | None; last_error: str`;
  - `def source_alerts(now: datetime) -> list[SourceAlert]` — по `MONITORED_SOURCES` в их порядке;
  - `def admin_environment(request: HttpRequest) -> list[str] | None` — для `UNFOLD["ENVIRONMENT"]`.
- `apps/core/management/commands/check_sources.py` — команда `check_sources`, без аргументов.
- `config/settings/base.py`:
  - `UNFOLD["ENVIRONMENT"] = "apps.core.monitoring.admin_environment"`;
  - `SECURE_CSP` / `SECURE_CSP_REPORT_ONLY` — обмен.
- `apps/core/admin.py`: `SourceStatusAdmin.list_display` + `needs_attention` (`@admin.display(boolean=True, description=_("Needs attention"))`).
- `apps/core/admin_base.py`: `def safe_url_link(url: str) -> SafeString | str`.
- `apps/mars/admin.py`: в `fields` вместо `image_url`, `full_image_url`, `source_link` — методы `image_url_link`, `full_image_url_link`, `source_link_link`. `description` — `verbose_name` поля модели, новых msgid нет.
- `apps/core/images.py`: `PHOTO_ICC_MAX_BYTES = 1024 * 1024`, `def _safe_icc_profile(data: bytes | None) -> bytes | None`.

### 6.2. Правила тревоги
Источник `s` из `MONITORED_SOURCES`, `now` — UTC.

| Условие | Причина (`reason`) |
|---|---|
| строки `SourceStatus(source=s)` нет | `missing` (других причин нет) |
| `row.is_stale(now)` (нет `last_success_at` или `now - last_success_at > 3 × expected_interval`, строго) | `stale` |
| `row.consecutive_failures >= SourceStatus.ALERT_FAILURES` (3) | `failures` |

- Порядок причин: `missing`, `stale`, `failures`. Тревога — хотя бы одна причина.
- Строки не из `MONITORED_SOURCES` игнорируются.

**Вывод `check_sources`:**
- Тревог нет: stdout `OK: <N> sources`, где N = `len(MONITORED_SOURCES)`; код 0.
- Тревоги есть:
  - на каждую — строка в stderr, порядок `MONITORED_SOURCES`:
    `ALERT source=<s> reasons=<r1,r2> consecutive_failures=<n> last_success_at=<YYYY-MM-DDTHH:MM:SSZ|never> last_error="<text>"`;
  - у `missing`: `consecutive_failures=0 last_success_at=never last_error=""`;
  - `<text>` — первые 200 символов `last_error`; `\` → `\\`, `"` → `\"`, перевод строки → `\n`;
  - stdout пуст, код 1 (`raise SystemExit(1)`, не `CommandError`: тогда без префикса `CommandError:`);
  - строки не переводятся (лог).
- supercronic пишет вывод задачи в свой лог и отмечает ненулевой код как ошибку задачи.

**Плашка в админке (`admin_environment`):**
- `None`, если пользователь не аутентифицирован, нет `core.view_sourcestatus` или тревог нет;
- иначе `[ngettext("%(count)d data source needs attention", "%(count)d data sources need attention", n) % {"count": n}, "danger"]`.

Свежий деплой: до первых `refresh_*` все пять источников — `missing`, это ожидаемо (первый час). В инструкцию дежурного — этап 7.

## 7. Задания ролям и общие имена
| Роль | Задача | Файлы |
|---|---|---|
| backend-dev | Б1 CSP: обмен настроек, комментарий об откате | `config/settings/base.py` |
| backend-dev | Б2 мониторинг. Шаг 0: убедиться, что `UNFOLD["ENVIRONMENT"]` есть в Unfold 0.110.1 (`unfold/settings.py`/шаблоны пакета в контейнере); нет — стоп, отчёт тимлиду. Дальше §6.1–6.2 | `apps/core/monitoring.py`, `apps/core/models.py`, `apps/core/admin.py`, `apps/core/management/commands/check_sources.py`, `config/settings/base.py` |
| backend-dev | Б3 ICC (Р6.1), `safe_url_link`, поля-методы Mars (Р6.2) | `apps/core/images.py`, `apps/core/admin_base.py`, `apps/mars/admin.py` |
| devops | Д1 `mem_limit` (Р3), комментарий о связи с `--workers 3` и 450 МБ на загрузку | `docker-compose.yml`, `Dockerfile` (комментарий у CMD) |
| devops | Д2 `request_body` (Р4): `handle /admin/*` с `reverse_proxy web:8000` и 70MB перед общим `handle` с 1MB | `infra/Caddyfile` |
| devops | Д3 digest (Р5.1) — после «ок» на внешние запросы §9; формат `python:3.13-slim@sha256:…` с комментарием «# tag 3.13-slim, digest of <дата>» | `Dockerfile`, `docker-compose.yml` |
| devops | Д4 строка `check_sources` в crontab (AC-12) | `infra/crontab` |
| devops | Д5 CI-шаг `infra-config` в job `docker` (AC-15, AC-16): `cp .env.example .env`, `docker compose config --format json \| jq`, `caddy validate` | `.github/workflows/ci.yml` |
| devops | Д6 (если В3 = да) Dependabot: `docker` (`/`), `docker-compose` (`/`), `github-actions` (`/`), `interval: monthly`, `open-pull-requests-limit: 3` | `.github/dependabot.yml` |
| qa-engineer | AC-1–3 (правка `test_security_headers.py`: `CSP_HEADER` вместо `CSP_REPORT_ONLY_HEADER`, пресет view — блокирующий заголовок), AC-7–14, AC-17, AC-19–21 | `tests/views/test_security_headers.py`, `tests/views/security_urls.py`, `tests/unit/test_source_alerts.py`, `tests/integration/test_check_sources.py`, `tests/views/test_admin_source_alert.py`, `tests/unit/test_infra_pins.py`, `tests/unit/test_photo_icc.py`, `tests/unit/test_safe_url_link.py`, `tests/views/test_mars_admin_urls.py` |
| e2e-qa | AC-4–6: `e2e/test_csp_site.py` вместо `test_csp_report_only.py`; ссылки в `e2e/README.md` | `e2e/` |

Пары: `backend-dev` + `qa-engineer`, `devops` (Д1–Д5) + `qa-engineer` (AC-17), `e2e-qa` — после Б1.

**Общие имена:** `SECURE_CSP`, `SECURE_CSP_REPORT_ONLY`, `CSP_HEADER` (константа в тестах), `check_sources`, `MONITORED_SOURCES`, `SourceAlert`, `source_alerts`, `admin_environment`, `SourceStatus.ALERT_FAILURES`, `SourceStatus.has_alert_failures` (свойство модели, только сбои), `needs_attention` (колонка админки, любая причина), `safe_url_link`, `image_url_link`/`full_image_url_link`/`source_link_link`, `PHOTO_ICC_MAX_BYTES`, `_safe_icc_profile`, CI-шаг `infra-config`.

**Новые msgid** (`locale/` — `content-editor`, `/translations`):
- `"%(count)d data source needs attention"` / `"%(count)d data sources need attention"` (ngettext; sr — три формы);
- `"Needs attention"`.

### 7.1. Правки для других сессий (не в зоне этой)
- `templates/`, `static/` (сессии дизайна и шрифтов): правило ниже, §7.2.
- `locale/` — два msgid выше.
- `docs/guide/` (`tech-writer`) — абзац: «Красная плашка „N извора података тражи пажњу“ в шапке админки — откройте „Статус извора“, колонка „Тражи пажњу“; сообщите тому, кто ведёт сайт».
- `docs/PLAN.md` (тимлид) — отметки этапа 9 и журнал §7.3.

### 7.2. Правило для `templates/` и `static/` (одна строка, передаёт тимлид)
> Публичная CSP теперь блокирующая (`'self'` везде): без `style="…"`, `<style>`, inline `<script>`/`on*=`/`javascript:` (в том числе внутри inline-SVG), без `data:` в CSS и `<img>` и без шрифтов, CSS, JS с чужих хостов — всё файлами в `static/`; динамика — классами, `data-*` или `el.style.prop = …` (CSSOM разрешён), а не `setAttribute('style')`/`innerHTML` со стилями; страж — `e2e/test_csp_site.py`.

### 7.3. Заготовка записи журнала для `docs/PLAN.md`
> - 2026-12-__ — **этап 9: остаток укрепления** (спецификация [`stage-9-rest.md`](proposals/stage-9-rest.md), ADR 0018).
>   - CSP публичного сайта — блокирующая (обмен `SECURE_CSP`/`SECURE_CSP_REPORT_ONLY`), страж `e2e/test_csp_site.py` на N страницах × 2 темы, 0 нарушений.
>   - Тревога по источникам: `check_sources` (код 1 и строки `ALERT …` в stderr) ежечасно в `scheduler`, красная плашка Unfold в шапке админки, колонка «Требует внимания».
>   - `mem_limit`: web 1,5 ГБ / scheduler 1 ГБ / db 512 МБ / caddy 128 МБ.
>   - Caddy `request_body`: `/admin/*` 70 МБ, остальное 1 МБ.
>   - Базовые образы по digest (+ Dependabot — по ответу В3).
>   - ICC-профиль фото ≤ 1 МиБ с проверкой заголовка; readonly URL Mars в админке — ссылка только для http(s).
>   - Проверки: … passed, e2e …, CI ….
>   - Вне этапа — этап 7 (выкладка).

## 8. Проверка и бюджет
- `/check` (ruff, mypy, pytest все слои, e2e). Образы и dev-стек **не пересобираются и не перезапускаются**: `check_sources` и тесты работают в текущем контейнере `web` (код примонтирован). Сборку с digest проверяет только CI (job `docker`, `lighthouse`).
- Глазами:
  - главная, прогноз, Марс, событие, запись — `sr`/`sr-latn`/`en`, светлая и тёмная тема, 360 px: ничего не пропало под блокирующей CSP;
  - админка: плашка при искусственной тревоге (в dev-БД `consecutive_failures = 3` у `sky` через shell, после — `refresh_sky`).
- Бюджет architect: этот запуск ~110k токенов; ADR 0018 и правка §9 после «ок» — ~20k.

### 8.1. Текст правки `docs/ARCHITECTURE.md` §9 (вносит architect после «ок»)
- Пункт «CSP публичного сайта — пока Report-Only…» заменить на:
  > CSP публичного сайта — **блокирующая** (этап 9, `stage-9-rest.md`): встроенный CSP Django 6.1 (`SECURE_CSP`, `SECURE_CSP_REPORT_ONLY = {}`) через `apps.core.middleware.SiteContentSecurityPolicyMiddleware`; все источники `'self'`, `object-src`/`base-uri` `'none'`, `frame-ancestors 'none'`; без `report-uri`. Откат к Report-Only — обмен двух настроек. Следствия для шаблонов и статики: без inline-стилей и скриптов, `data:`-URI и внешних хостов (правило — `stage-9-rest.md` §7.2); страж — `e2e/test_csp_site.py`.
- В «Фоновые обновления» после `cleanup_media` добавить:
  > `check_sources` — `29 * * * *`: тревога по `SourceStatus` (ADR 0018). Источник из `MONITORED_SOURCES` без строки, устаревший (`is_stale`) или с `consecutive_failures ≥ 3` → строка `ALERT …` в stderr и код 1 (видно в `docker compose logs scheduler`); та же тревога — красная плашка Unfold `ENVIRONMENT` в шапке админки для тех, у кого есть `core.view_sourcestatus`. Новый источник добавляется в `apps/core/monitoring.py::MONITORED_SOURCES`.
- Новый пункт после «Медиа»:
  > Ресурсы (`docker-compose.yml`): `mem_limit` — `web` 1536m (gunicorn `--workers 3`; загрузка фото 49 Мп — до ~450 МБ на воркер), `scheduler` 1g (превью PNG до 50 Мп ~650 МБ), `db` 512m, `caddy` 128m. Меняется число воркеров — пересчитать `web`. Тело запроса (Caddy `request_body`): `/admin/*` — 70MB (обложка + 12 фото записи по 5 МиБ одним POST), остальное — 1MB (публичных POST нет). Меняется `PHOTO_MAX_BYTES` или `OBSERVATION_PHOTOS_MAX` — пересчитать (страж `tests/unit/test_infra_pins.py`).
  > Образы: `FROM`, `COPY --from=` и `image:` в `Dockerfile`/`docker-compose.yml` — `тег@sha256:<digest индекса>`; обновление — Dependabot (или вручную перед `/release`); `docker-compose.dev.yml` не закрепляется.
- В §4 или у `apps/core/images.py` (раздел фото): «ICC-профиль сохраняется, только если ≤ 1 МиБ и заголовок корректен (`size`, `acsp`); иначе выбрасывается с WARNING».

## 9. Внешние запросы
Делает `devops` (задача Д3), одобряются разом:
1. Docker Hub (`registry-1.docker.io`, `auth.docker.io`) — `docker buildx imagetools inspect` для `python:3.13-slim`, `postgres:17-alpine`, `caddy:2-alpine`: 3 запроса манифеста (+ токены), без скачивания слоёв.
2. GHCR (`ghcr.io`) — `docker buildx imagetools inspect ghcr.io/astral-sh/uv:0.13.9`: 1 запрос.
3. (Если В3 = да) GitHub Dependabot — включается файлом `.github/dependabot.yml`, запросы делает GitHub, не мы.

Pull образов локально не нужен. Сборка с новыми digest — только в CI.

## 10. Вопросы владельцу
1. **В1. CSP сайта — блокирующая сейчас, пока сессии дизайна переносят макеты?** Рекомендация: да, с правилом §7.2 для этих сессий. Если «позже» — Б1 и AC-1–6 переносятся в конец работ по дизайну, остальное не меняется.
2. **В2. `data:`-SVG из макетов редизайна:** переносить файлами (строго) или разрешить `img-src 'self' data:`? Рекомендация: файлами. Если «разрешить» — `data:` добавляется в `img-src`, AC-1 меняет `CSP_HEADER`.
3. **В3. Dependabot (`docker`, `docker-compose`, `github-actions`, раз в месяц, ≤ 3 PR)?** Рекомендация: да — без него закреплённые digest и SHA устаревают тихо. Если нет — обновление вручную, пункт в `/release` (этап 7).
4. **В4. Закреплять `postgres` в `docker-compose.dev.yml`?** Рекомендация: нет — смена строки пересоздаст общий dev-контейнер `db`; dev пользуется тегом. Если да — отдельной задачей в момент, когда стек можно перезапустить.
5. **В5. Лимиты памяти (≈ 3,2 ГБ на ADRB) на ноутбуке рядом с production Mars API — хватит?** Рекомендация: принять Р3; если ОЗУ мало — `web` 1g и `--workers 2`.
6. **В6. Тело запроса `/admin/*` 70 МБ вместо «≈ 6 МБ» из ревью этапа 2** (иначе не сохранить запись с 12 фото). Рекомендация: да. Если нужен меньший лимит — уменьшить `OBSERVATION_PHOTOS_MAX` или грузить фото по одному (это доработка админки, не этот этап).
7. **В7. Внешние запросы §9 п. 1–2** (4 запроса манифестов, без скачивания). Рекомендация: одобрить.

**Ответы владельца (2026-12-15)** — все по рекомендации:
- В1 — да: CSP сайта блокирующая сейчас, с правилом §7.2.
- В2 — `data:`-SVG переносятся файлами, `img-src` без `data:`.
- В3 — да: Dependabot (`docker`, `docker-compose`, `github-actions`, раз в месяц).
- В4 — нет: `docker-compose.dev.yml` не закрепляется.
- В5 — да: лимиты Р3 (`web` 1536m, 3 воркера, `scheduler` 1g, `db` 512m, `caddy` 128m).
- В6 — да: `/admin/*` 70 МБ, остальное 1 МБ.
- В7 — да: внешние запросы §9 п. 1–2 одобрены.
- Ключ `UNFOLD["ENVIRONMENT"]` в Unfold 0.110.1 проверен тимлидом в контейнере (`unfold/settings.py`) — запасной вариант Р2.2 в) не нужен.
