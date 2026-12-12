# Этап 7. Демо-выкладка (инфраструктура) — спецификация

Статус: черновик, отложено до решения о показе (2026-11-30)

> **2026-12-12, перенос в этап 9** (`docs/proposals/2026-12-11-stage9-hardening.md`, одобрен владельцем 2026-12-12). Этап 9 закрывает:
> - AC-31 и AC-32 — проверки `prod.py` и тесты к ним;
> - пункт 3.1;
> - пункт 2.3 — код и dev-часть, вместе со строкой Caddy (`devops`);
> - пункты 5.5 и 5.6 §2а — фабрика httpx-клиентов.
>
> `pip-audit` (0.7а) становится dev-зависимостью и CI-job этапа 9. Здесь остаются digest базовых образов (вместе с AC-16) и HSTS (Р5).
Автор: architect (по входу devops и security-reviewer, 2026-11-30). База: `8ac810d`. Issue: #? (метка `stage:7`).

## 0. Цель и границы
- **Цель:** владелец получает prod-подобный стек, готовый к переносу на ноутбук: публичная ссылка через Tailscale Funnel без админки, админка только в tailnet, ресурсы и сеть ограничены (рядом production Mars API), есть бэкап с проверкой восстановления, стек переживает перезагрузку, а внешняя проверка раз в час сообщает о падении.
- **Входит:** все пункты «до показа» из таблицы §2а. Это Caddy за Funnel, разделение публичного и админ-доступа, `prod.py`, лимиты, логи, сети, теги образов, бэкап, внешняя проверка доступности, скилл `/release`, разовый `pip-audit`, шаги владельца (§11).
- **Не входит:**
  - Презентация и инструкция для волонтёров. Это другая сессия (`docs/presentation/`, `docs/guide/`).
  - «Данные демо» (вопросы 1, 6, 23, 24; согласие 4 и 9). Ждут этапа А, решают content-editor и владелец.
  - Перенос на ноутбук, узел Tailscale, Funnel, ACL, автозапуск Docker Desktop, сон Windows. Владелец делает это руками после отдельного «ок» по §11.
  - Все пункты с меткой «этап 9».
  - Тесты в `tests/` и `e2e/`. Это зона этапа 6, см. AC-32.
- **Готово, когда (эта часть):**
  - Все пункты «до показа» сделаны и проверены на `docker compose -p adrb-demo -f docker-compose.yml -f docker-compose.local.yml` (`127.0.0.1:8180` и `:8181`): `deploy/smoke.sh`, `deploy/netcheck.sh`, `deploy/check-deploy.sh`, бэкап и восстановление дают зелёный результат.
  - `check --deploy --fail-level WARNING` без замечаний, кроме допустимого `security.W004`, который разрешён списком `deploy/check-deploy-allowed.txt` до этапа 9 (§3, Р5).
  - reviewer и security-reviewer дали APPROVE.
  - У владельца на руках коммит, `deploy/README.md` с шагами §11 и `/release`.
- **Готово, когда (этап целиком, `docs/PLAN.md`):** демо доступно по ссылке, все e2e зелёные на демо, презентация готова. Закрывается после переноса на ноутбук и 7 дней без вмешательства (AC-37), не в этой сессии.

## 1. Факты
1. Mars API публичен как `https://solindex.net`, в `.env.example` и `docs/MARS-API.md` уже так (вход тимлида). Значит, на демо `MARS_API_BASE_URL` и `MARS_API_PUBLIC_URL` = `https://solindex.net`, и доступ к `host.docker.internal:8000` не нужен. ARCHITECTURE §9 ещё описывает внутренний адрес как вариант (правка §9 — после «ок», это зона architect).
2. `docker-compose.yml` (база):
   - `name: adrb`;
   - сервисы `web` (gunicorn, `--workers 3`), `scheduler` (supercronic), `db` (`postgres:17-alpine`), `caddy` (`caddy:2-alpine`, `127.0.0.1:${ADRB_HTTP_PORT:-8180}:80`);
   - тома `adrb_pgdata`, `adrb_media`;
   - сеть одна, по умолчанию; `mem_limit` нет; ротации логов нет;
   - healthcheck `web` бьёт в `http://127.0.0.1:8000/health` без `Host`.
3. `infra/Caddyfile`: один site-блок `:80` без проверки `Host`; заголовки `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`, `-Server`; `/media/*` из тома; всё остальное `reverse_proxy web:8000`. `X-Forwarded-Proto`, `request_body`, `X-Robots-Tag` нет.
4. `config/settings/prod.py`:
   - проверяет `SECRET_KEY`;
   - `SECURE_PROXY_SSL_HEADER` = XFP;
   - `SECURE_SSL_REDIRECT` = env, по умолчанию `True`;
   - `SECURE_REDIRECT_EXEMPT=[r"^health$"]`;
   - cookie `Secure`;
   - `SECURE_HSTS_SECONDS` = env, по умолчанию 0;
   - `X_FRAME_OPTIONS="DENY"`.

   Проверок `SITE_URL`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` нет.
5. `config/urls.py`: админка `path("admin/", …)` вне `i18n_patterns`, только `/admin/`. `/health`, `/robots.txt`, `/sitemap.xml` тоже вне языков.
6. Публичных форм с `POST` или загрузкой файлов в `templates/` нет: поиск `<form`/`method="post"` вне админки на базе `8ac810d` пуст. Этап 6 идёт параллельно и может их добавить (не проверено).
7. Сейчас `check --deploy` даёт `security.W004` (HSTS) и `security.W008` (SSL redirect выключен в локальном `.env`). Это вход тимлида, сам прогон не повторялся.
8. Имя проекта compose расходится:
   - в compose `name: adrb`;
   - ARCHITECTURE §9: демо `-p adrb`;
   - локальная проверка в этой сессии: `-p adrb-demo`.

   По `CLAUDE.md` порт 8000 «на этой машине» занят production Mars API, то есть машина разработки, вероятно, и есть демо-ноутбук (не проверено). Тогда проверочный и боевой стеки живут в одном Docker и обязаны различаться именем проекта. Вопрос 1 в §10.
9. Поведение Tailscale и Docker Desktop, на котором стоит схема, не проверено. Это помечено в тексте и проверяется на этапе разработки или переноса.

## 2а. Разделение пунктов ревью: до показа / этап 9 / не нужно
Источник пунктов — `docs/PLAN.md`, «Этап 7». Если devops и security-reviewer расходятся, в последнем столбце написано, чью сторону я выбрал.

| # | Пункт | Решение | Обоснование |
|---|---|---|---|
| 0.1 | Caddy: `X-Forwarded-Proto https`, site по имени хоста, `ALLOWED_HOSTS`/`CSRF` ровно под хост | до показа | Без этого бесконечный 301 (`SECURE_SSL_REDIRECT`). Чужой `Host` отсекается в Caddy и в Django. |
| 0.2 | `/admin/` не через Funnel | до показа | Отдельный listener, только tailnet (Р2). |
| 0.2а | Лимит попыток входа, 2FA | этап 9 (к этапу 8) | Админка не в интернете. |
| 0.3 | HSTS | этап 9 | На `*.ts.net` HSTS даёт W005/W021 вместо W004 (Р5). |
| 0.4 | CSP сайта (Report-Only, inline-скрипт темы, htmx без eval) | этап 9 | Работа в шаблонах, это зона этапа 6. |
| 0.5 | `Permissions-Policy` шире | этап 9 | Базовая есть. |
| 0.6 | actions и образы по SHA/digest | этап 9 | Но **точные теги** `caddy`, `postgres`, `tailscale` — до показа (AC-16). Сторона security: плавающий `2-alpine` после перезапуска может принести другую версию, а это бьёт по устойчивости. |
| 0.7 | `pip-audit` в CI | этап 9 | — |
| 0.7а | `pip-audit` перед выкладкой, разово | до показа | Нужен «ок» на запрос (§9). Покрывает 2.4, 3.3, 4.4. |
| 0.8 | `check --deploy --fail-level WARNING` в `/release` | до показа | Через список допустимых ID (Р5). |
| 0.9 | `SITE_URL` из окружения | до показа | Код готов, задаётся значение. |
| 2.1 | `mem_limit` web/scheduler | до показа | Числа — Р4. |
| 2.2 | `request_body max_size` | до показа | Публичный 256 КБ, админский 6 МБ (Р4). |
| 2.3 | `/media/*` CSP `default-src 'none'; sandbox` | до показа | Одна строка, вреда нет. Обе роли допускают «сейчас», выбираю «сейчас». |
| 2.4 | `pip-audit` Pillow, Django | до показа | В 0.7а. |
| 2.5 | ICC-профиль фото | этап 9 | Код `apps/`. Память ограничена `mem_limit`, загружают доверенные админы. |
| 2.6 | Согласие на биографии | условие показа | Не код. Ссылку получают только договорившиеся; `X-Robots-Tag` — AC-12. |
| 3.1 | `prod.py`: `SITE_URL` обязателен, запрет `*` | до показа | Тест в `tests/` — AC-32, передаётся этапу 6. |
| 3.2 | CSP админки | этап 9 | Админка только в tailnet. Вход — ARCHITECTURE §9. |
| 3.3 | `pip-audit` nh3, icalendar, prose-editor, js-asset, dateutil | до показа | В 0.7а (`uv export` даёт всё дерево). |
| 3.4 | Путь админки не в `robots.txt` | не нужно | `SITE_ALLOW_INDEXING=false` → `Disallow: /`. Вернуться на этапе 8. |
| 4.1 | `mem_limit` scheduler (распаковка ~65 МБ, `raw` 2 МБ) | до показа | Покрыто 5.3. |
| 4.2 | Мониторинг `SourceStatus` | этап 9 | Нужен код в `apps/`. |
| 4.3 | `SEVENTIMER_BASE_URL` на `http://` → отметка в `/release` | до показа | Строка чек-листа. |
| 4.4 | `pip-audit` httpx, httpcore, tenacity, pygments | до показа | В 0.7а. |
| 4.5 | Open-Meteo: некоммерческое использование | не сейчас | Демо некоммерческое. Вернуться перед слоями «запись»/«оплата» и этапом 10. |
| 5.1 | `MARS_API_PUBLIC_URL` | до показа | `https://solindex.net`, в `/release`. |
| 5.2 | CSP `img-src 'self'` | этап 9 | Часть CSP сайта. |
| 5.3 | `mem_limit` scheduler под превью ~650 МБ | до показа | 1024m (Р4). |
| 5.4 | Мониторинг `mars`, `mars-images` | этап 9 | Как 4.2. |
| 5.5 | `trust_env=False` в httpx | этап 9 | Код `apps/`. До показа проверяется только отсутствие `*_PROXY` в env (AC-24). Сторона security. |
| 5.6 | `Accept-Encoding: identity` | этап 9 | Лимит размера и таймаут уже есть. |
| 5.7 | Проверка приватных адресов источников | этап 9 | Адреса задаёт env, не посетитель. |
| 5.8 | Unfold readonly `URLField` | этап 9 | Доверенный админ, админка вне интернета. |
| 5.9 | Изоляция сети демо | до показа | Р3, остаточный риск — вопрос 6. |
| У.1 | Стек поднимается после перезагрузки | до показа | `restart: unless-stopped` и шаги владельца. Без входа в Windows — вопрос 2. |
| У.2 | Сон отключён | до показа | Шаг владельца. |
| У.3 | Проверка доступности снаружи раз в час | до показа | GitHub Actions (Р7). |
| У.4 | 7 дней без вмешательства | до показа | Это критерий (AC-37): выкладка должна закончиться не позже, чем за 7 дней до показа. |
| + | Ротация логов Docker | до показа | Диск общий с Mars API. Предложили обе роли. |
| + | Healthcheck `web` с `Host` из `SITE_URL` | до показа | Иначе 400 при точном `ALLOWED_HOSTS`. |
| + | `TS_AUTHKEY` только у `tailscale` (`.env.tailscale`) | до показа | `env_file: .env` отдаёт ключ в web/scheduler. |
| + | Бэкапы вне контекста сборки | до показа | Иначе `COPY . .` запечёт дамп в образ. |
| + | Реальный IP посетителя (`X-Forwarded-For`) | этап 9 | Расхожусь с devops: IP ни для чего не нужен, а ручной проброс XFF подделывается посетителем. |

## 2. Критерии приёмки
Слои:
- **smoke** — `deploy/smoke.sh <base-url> [--host H]`;
- **net** — `deploy/netcheck.sh`;
- **deploy** — `deploy/check-deploy.sh`;
- **inspect** — `docker inspect` / `docker compose config`;
- **backup** — `deploy/backup-now.sh` + `deploy/restore-check.sh`;
- **ревью** — security-reviewer;
- **ручная** — владелец на ноутбуке после переноса.

Локально `H` — значение `ADRB_PUBLIC_HOST` из проверочного `.env`. Запросы идут на `127.0.0.1:8180` (публичный) и `:8181` (админ) с `-H "Host: H"`.

| AC | Вход → результат | Кто | Слой |
|---|---|---|---|
| AC-1 | Публичный listener, `Host: H`, `GET /sr/`, `/en/`, `/sr-latn/` → 200, `Location` нет; `curl -L --max-redirs 3 /` → 200 на `/sr/` | devops | smoke |
| AC-2 | Публичный, `Host: evil.example` → 421 (или 400) без `Location`; в теле нет HTML сайта | devops | smoke |
| AC-3 | Публичный, `GET /health` → 200 без редиректа | devops | smoke |
| AC-4 | Публичный: `/admin`, `/admin/`, `/admin/login/`, `/ADMIN/`, `/%61dmin/`, `//admin/`, `/admin/../admin/` → 404; в теле 0 вхождений `csrfmiddlewaretoken` | devops; security | smoke |
| AC-5 | Админ-listener, `GET /admin/login/` → 200 с формой; вход суперпользователя + сохранение `SiteSettings` с `Origin: https://H:<ADMIN_PORT>` → без ошибки CSRF (302/200) | devops (curl-скрипт); владелец в браузере через tailnet | smoke; ручная |
| AC-6 | `docker compose config`: у `caddy` нет `ports:` в основном `docker-compose.yml`; порт админ-listener на хост не публикуется | devops | inspect |
| AC-7 | После переноса, устройство вне tailnet: `https://H:<ADMIN_PORT>/admin/` → соединение не устанавливается; `https://H/admin/` → 404 | владелец | ручная |
| AC-8 | После переноса, из интернета: `curl -sSL --max-redirs 3 https://H/sr/` → 200, сертификат валиден | владелец | ручная |
| AC-9 | Публичный `/sr/`: `<link rel="canonical">` и `og:url` начинаются с `https://H/`, в том числе при запросе с `X-Forwarded-Host: evil.example` | devops; security | smoke |
| AC-10 | Публичный `GET /robots.txt` → тело содержит строку `Disallow: /` и не содержит `Sitemap:` | devops | smoke |
| AC-11 | Публичный `/sr/`: каждый из `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`, `X-Frame-Options: DENY`, `Cross-Origin-Opener-Policy` встречается **ровно один раз**; заголовка `Server` нет | devops; security | smoke |
| AC-12 | Публичный и админ-listener, любой ответ: `X-Robots-Tag: noindex, nofollow`, один раз | devops | smoke |
| AC-13 | `Set-Cookie` сессии и `csrftoken` после входа (AC-5): `Secure`, `SameSite=Lax`; сессия `HttpOnly` | security | smoke; ревью |
| AC-14 | `GET /media/` и `/media/<подкаталог>/` → 404, без листинга; `/media/../infra/Caddyfile`, `/media/%2e%2e/…` → 404; существующий файл в `/media/` → 200 с `Content-Security-Policy: default-src 'none'; sandbox` | devops; security | smoke |
| AC-15 | `POST` 300 КБ на публичный listener → 413; `POST` 7 МБ на админ-listener → 413; `POST` 5 МБ на админ-listener не отвергается Caddy (ответ Django ≠ 413) | devops | smoke |
| AC-16 | `docker compose config`: образы `caddy`, `postgres` (db и backup — один тег), `tailscale/tailscale` с точной версией (`x.y.z`), без `latest`/`2-alpine`/`17-alpine`; `web` и `scheduler` — `image: adrb-site:${ADRB_TAG:-current}` | devops | inspect |
| AC-17 | `docker inspect` каждого контейнера: `HostConfig.Memory` > 0 и равен Р4; `MemorySwap` = `Memory` | devops | inspect |
| AC-18 | `docker inspect` каждого контейнера: `LogConfig.Type=json-file`, `max-size=10m`, `max-file=3` | devops | inspect |
| AC-19 | `docker inspect web`: `State.Health.Status=healthy` при `DJANGO_ALLOWED_HOSTS=H` (healthcheck шлёт `Host` из `SITE_URL`) | devops | inspect |
| AC-20 | Сети: `web→db:5432` открыто; `web→host.docker.internal:8000`, `web→solindex.net:443`, `db→1.1.1.1:443`, `caddy→1.1.1.1:443`, `backup→1.1.1.1:443` → ошибка | devops; security | net |
| AC-21 | Сети: `scheduler→solindex.net:443`, `scheduler→mars.nasa.gov:443` → открыто (TCP-соединение, без HTTP); `scheduler→host.docker.internal:8000` → ошибка или «принятый риск» с явной строкой в выводе `netcheck.sh` | devops; security | net |
| AC-22 | `web` и `scheduler` не содержат `TS_AUTHKEY` в окружении (`docker exec … env`, вывод — только имена переменных) | devops | inspect |
| AC-23 | В `web`: `DEBUG` = False (`manage.py shell -c`), `SITE_ALLOW_INDEXING` = False, `MARS_API_PUBLIC_URL` и `MARS_API_BASE_URL` = `https://solindex.net` | devops | deploy |
| AC-24 | В `web` и `scheduler` нет переменных `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY` (любой регистр) | devops; security | inspect |
| AC-25 | `deploy/check-deploy.sh` выполняет `manage.py check --deploy` в `web` и завершается кодом 0, только если множество ID предупреждений ⊆ `deploy/check-deploy-allowed.txt` (сейчас `security.W004`). Подложить любой другой ID (например, `DJANGO_SECURE_SSL_REDIRECT=false` → W008) → код ≠ 0, ID в выводе | devops | deploy |
| AC-26 | Образ `adrb-site:current`: в `/app` нет `.env`, `.env.tailscale`, `backups/`, `*.dump`, `tasteshift/` | devops; security | inspect |
| AC-27 | `deploy/backup-now.sh` → в `${ADRB_BACKUP_DIR}` появляются `adrb-<UTC>.dump` (`pg_restore -l` проходит) и `media-<UTC>.tgz`; путь вне каталога репозитория | devops | backup |
| AC-28 | `deploy/restore-check.sh <файл>` → восстановление в пустую `adrb_restore_check` без ошибок; счёт строк по списку таблиц совпадает с боевой БД; проверочная БД удалена; код 0 | devops | backup |
| AC-29 | Ротация бэкапов: при `BACKUP_KEEP_DAYS=14` старые дампы удаляются, но всегда остаются минимум 3 файла (прогон на подложенных датах) | devops | backup |
| AC-30 | Разовый `pip-audit` по `uv export --frozen --no-dev` → 0 уязвимостей или каждая найденная записана в отчёт `/release` с решением | devops | ручная (команда) |
| AC-31 | `prod.py` при `DEBUG=False`: пустой `SITE_URL`, `SITE_URL=http://…`, `*` или `.x` в `ALLOWED_HOSTS`, хост `SITE_URL` не в `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` с `http://` или `*` → `ImproperlyConfigured` при `manage.py check`; корректный набор → старт | devops (CI-job `deploy-check` + ручной прогон каждого случая) | deploy |
| AC-32 | То же, что AC-31, тестами `tests/` (unit) | qa-engineer **сессии этапа 6 / после неё** | unit |
| AC-33 | `/release` (`.claude/skills/release/SKILL.md`) содержит: бэкап до выкладки, `check-deploy.sh`, `smoke.sh`, `netcheck.sh`, чек-лист env (п. 4 §7), отметку `SEVENTIMER_BASE_URL` на `http://`, откат по тегу `adrb-site:prev`; ничего над демо без «ок» владельца | reviewer | ревью |
| AC-34 | `.github/workflows/uptime.yml`: `schedule` раз в час, `GET $DEMO_URL/health` = 200 и `GET $DEMO_URL/sr/` = 200 с маркером в теле; при ошибке run красный. Пока `DEMO_URL` не задан — успешный пропуск с предупреждением | reviewer; владелец (остановить `web` → красный run и письмо) | ревью; ручная |
| AC-35 | После переноса: перезагрузка ноутбука (с входом в Windows) → через ≤ 10 мин `https://H/health` 200 без рук | владелец | ручная |
| AC-36 | Публичная поверхность `adrb-demo` (AC-1…AC-26) проверена, замечаний уровня «блокирует» нет | security-reviewer | ревью |
| AC-37 | 7 дней подряд до показа: все запуски `uptime.yml` зелёные или отказы объяснены; ручных действий со стеком не было | владелец | ручная |

## 3. Решения
| # | Вопрос | Варианты | Рекомендация | Почему |
|---|---|---|---|---|
| Р1 | Где Funnel | A. sidecar `tailscale/tailscale` в compose — отдельный узел `TS_HOSTNAME`, userspace, том `ts_state`, `TS_SERVE_CONFIG=/config/serve.json`; B. Funnel на хосте | **A** | Своё имя и сертификат. Serve-конфиг хоста (Mars API) не трогается. Узел ограничен тегом `tag:adrb-demo` в ACL. B даёт одно имя на хост, и любая правка задевает Mars. Подстановка `${TS_CERT_DOMAIN}` в serve.json и userspace-режим не проверены. |
| Р2 | Админка | a. отдельный listener Caddy `:8081` + `tailscale serve` без Funnel; b. различать по заголовкам `Tailscale-*`; c. лимит попыток + 2FA | **a** | Заголовки — не граница доверия. Публичный listener `:8080` отвечает 404 на `/admin*` (denylist `path /admin /admin/*`, Caddy сравнивает декодированный путь, AC-4 проверяет варианты). Порт serve в tailnet — **8444**: Funnel возможен только на 443/8443/10000, поэтому включить его на 8444 нельзя даже ошибкой (не проверено, что serve принимает 8444; запасной вариант — 8443 без `AllowFunnel`). Резерв без tailnet — `docker compose exec web python manage.py …`; если нужен браузер — override §6 с `127.0.0.1:8181`. Allowlist префиксов отклонён: каждый новый URL этапа 6 пришлось бы вносить в Caddyfile. |
| Р3 | Сети и scheduler→хост | a. `edge`/`backend` internal + `egress` у scheduler и tailscale; b. прокси-allowlist для scheduler; c. правила Windows Firewall | **a** + принять остаточный риск до этапа 9 (вопрос 6) | У `web`, `db`, `caddy`, `backup` выхода нет. Scheduler на bridge-сети по IP шлюза достаёт хост (Docker Desktop, compose это не закрывает). Но URL задаёт только env, а Mars API на `:8000` и так публичен через Funnel. `extra_hosts: host.docker.internal:127.0.0.1` закрывает только имя. b ломается об `trust_env=False` (5.5) и добавляет сервис. c — правка хоста, этап 9. |
| Р4 | Лимиты | — | `web` 1536m/1.0 cpu (gunicorn `--workers 2 --timeout 30 --max-requests 1000 --max-requests-jitter 100`); `scheduler` 1024m/0.5; `db` 512m/1.0; `caddy` 128m/0.5; `tailscale` 256m/0.5; `backup` 256m/0.5; `memswap_limit`=`mem_limit`. `request_body`: публичный **256KB**, админский **6MB** | 2×450 МБ на пик загрузки фото + база; превью до ~650 МБ. Публичных `POST`/форм нет (факт 6), поэтому беру 256 КБ, а не 1 МБ из входа security. Если этап 6 добавит публичную форму, поднять до 1MB одной строкой. Админский лимит: фото ≤ 5 МБ + multipart. Сумма ~3,7 ГБ, память WSL2-VM проверяет владелец. |
| Р5 | W004 / HSTS | a. HSTS на `*.ts.net` (даёт W005/W021); b. `SILENCED_SYSTEM_CHECKS=["security.W004"]` в `prod.py` (devops); c. `check-deploy.sh` + список допустимых ID в `deploy/check-deploy-allowed.txt` (security) | **c** | b прячет предупреждение и в CI, и на этапах 8–9: его легко забыть, и чистый `check --deploy` этапа 9 стал бы ложным. c оставляет предупреждение видимым, список — один файл с комментарием «удалить на этапе 9». Этап 9 закрывается при пустом списке. Расхождение с devops. |
| Р6 | `X-Forwarded-Proto`/XFF | — | Caddy на обоих listener: `header_up X-Forwarded-Proto https`; `USE_X_FORWARDED_HOST` не включать; XFF не пробрасывать | XFP ставит прокси и перезаписывает значение клиента. Реальный IP — этап 9 (расхождение с devops). |
| Р7 | Внешняя проверка доступности | a. GitHub Actions `schedule` + секрет `DEMO_URL`; b. UptimeRobot и т. п.; c. задача на ноутбуке | **a** | Проверка идёт снаружи (ловит падение Funnel и сон), а URL не уходит третьей стороне. `/sr/` читает БД, поэтому падение БД тоже ловится. Частота «примерно раз в час», запуски GitHub задерживаются. Минуты приватного репо (~730/мес + CI) не проверены; если не хватит — раз в 2 часа. |
| Р8 | Бэкап | a. сервис `backup` (`postgres:<тот же тег>`), цикл раз в час: дамп, если последний старше 24 ч; `pg_dump -Fc` → проверка `pg_restore -l` → переименование; `tar` тома медиа (ro); b. cron хоста | **a**, каталог `${ADRB_BACKUP_DIR}` — bind-mount **вне репозитория** + `backups/` в `.dockerignore` | Цикл догоняет пропуск после сна. Именованный том пропадёт при сбросе Docker Desktop. Копию вне ноутбука делает владелец (вопрос 3). В дампе хеши паролей и e-mail админов, поэтому внешняя копия шифруется. |
| Р9 | Проверка локально без Tailscale | — | Override `docker-compose.local.yml`: сеть `hostpub` (bridge) только у `caddy`, `127.0.0.1:${ADRB_HTTP_PORT:-8180}:8080` и `127.0.0.1:${ADRB_ADMIN_HTTP_PORT:-8181}:8081`; `tailscale` в профиле `funnel` (без профиля не стартует); `scheduler` с `command: supercronic -test /app/infra/crontab && sleep infinity` | Из internal-сетей порт не публикуется (поведение Docker, проверить), поэтому в демо у `caddy` выхода нет. Локальная проверка не ходит в источники по расписанию. Внешние запросы — только из §9. |
| Р10 | Порты Caddy | `:80` с `cap_drop: ALL` vs `:8080` | **`:8080` публичный, `:8081` админский** | Привилегированный порт и файловые capabilities образа caddy при `cap_drop: ALL` + `no-new-privileges` — риск, что caddy не стартует (не проверено). Непривилегированные порты снимают вопрос. |
| Р11 | Имя проекта | `adrb` / `adrb-demo` | Демо — `-p adrb` (совпадает с `name:` и ARCHITECTURE §9), локальная проверка — `-p adrb-demo` + override | Вопрос 1. |

## 4. Изменения контрактов
Нет.

## 5. ADR
- **0012 «Демо: отдельный узел Tailscale в compose, админка только в tailnet»** — Р1, Р2, Р3 (сети и принятый остаточный риск), Р9. Пишется после «ок» на спецификацию.
- Р5 (список допустимых предупреждений) и Р8 (сервис `backup`) — в последствиях ADR 0012, отдельный ADR не нужен.

## 6. Схема сервисов, сети, переменные, поток бэкапа
```
Интернет ─Funnel :443─▶ tailscale (узел TS_HOSTNAME) ─▶ caddy:8080 (публичный: Host=H, /admin*→404, body 256KB)
tailnet  ─serve :8444 (без Funnel)─▶ tailscale ─▶ caddy:8081 (админ: весь сайт, body 6MB)
caddy ─▶ web:8000 (gunicorn) ─▶ db:5432;  caddy /media ◀─ adrb_media (ro)
scheduler ─egress─▶ 7Timer, Open-Meteo, solindex.net, mars.nasa.gov;  пишет adrb_media
backup ─▶ db:5432;  читает adrb_media (ro);  пишет ${ADRB_BACKUP_DIR} (bind, вне репо)
```

| Сеть | Тип | Сервисы |
|---|---|---|
| `edge` | `internal: true` | tailscale, caddy, web |
| `backend` | `internal: true` | web, scheduler, db, backup |
| `egress` | bridge | scheduler, tailscale |
| `hostpub` | bridge, только в `docker-compose.local.yml` | caddy |

- Все сервисы: `restart: unless-stopped`, `logging` json-file 10m×3, `security_opt: [no-new-privileges:true]`; `cap_drop: [ALL]` у web, scheduler, caddy (проверить старт).
- Порты на хосте в демо: **нет**.
- `web` healthcheck: `GET http://127.0.0.1:8000/health` с `Host`, равным hostname из `SITE_URL`.
- `serve.json` (`infra/tailscale/serve.json`): `TCP` 443 и 8444 `HTTPS:true`; `Web` `${TS_CERT_DOMAIN}:443` → `http://caddy:8080`, `${TS_CERT_DOMAIN}:8444` → `http://caddy:8081`; `AllowFunnel` только `${TS_CERT_DOMAIN}:443`.
- Не проверено: Tailscale serve передаёт исходный `Host`. Если нет — Caddy ставит `header_up Host {$ADRB_PUBLIC_HOST}`, проверка `@wrong` переносится на `X-Forwarded-Host`. Тогда spec надо обновить.

Строки для `.env.example` (правит тимлид; `<tailnet>` подставляет владелец):
```
# --- Demo host (stage 7) ---
ADRB_PUBLIC_HOST=adrb-demo.<tailnet>.ts.net
SITE_URL=https://adrb-demo.<tailnet>.ts.net
DJANGO_ALLOWED_HOSTS=adrb-demo.<tailnet>.ts.net
DJANGO_CSRF_TRUSTED_ORIGINS=https://adrb-demo.<tailnet>.ts.net,https://adrb-demo.<tailnet>.ts.net:8444
DJANGO_SECURE_SSL_REDIRECT=true
SITE_ALLOW_INDEXING=false
MARS_API_BASE_URL=https://solindex.net
MARS_API_PUBLIC_URL=https://solindex.net
ADRB_TAG=current
# Local check only (docker-compose.local.yml)
ADRB_HTTP_PORT=8180
ADRB_ADMIN_HTTP_PORT=8181
# --- Backups (outside the repository) ---
ADRB_BACKUP_DIR=C:/Users/<user>/adrb-backups
BACKUP_KEEP_DAYS=14
```

Шаблон `.env.tailscale.example` (файл `.env.tailscale` читает только сервис `tailscale`):
```
TS_AUTHKEY=
TS_HOSTNAME=adrb-demo
TS_EXTRA_ARGS=--advertise-tags=tag:adrb-demo
```

`.gitignore` (тимлид): `.env.tailscale`, `backups/`. `.dockerignore` (devops): `.env*`, `backups/`, `*.dump`, `tasteshift/`.

Поток бэкапа:
1. `backup` раз в час: если последнему дампу ≥ 24 ч → `pg_dump -Fc` во временный файл → `pg_restore -l` → переименование в `adrb-YYYYmmddTHHMMSSZ.dump` → `media-….tgz` → ротация (14 дней, минимум 3 файла).
2. `/release`: `deploy/backup-now.sh` (`exec backup /backup.sh once`) → `deploy/restore-check.sh`.
3. Еженедельно владелец копирует каталог на внешний носитель (вопрос 3).
4. Восстановление в боевую БД — только руками и с «ок» владельца.

## 7. Задания ролям и общие имена
Запрет для всех: не трогать `docker-compose.dev.yml`, dev-часть `Dockerfile`, `apps/`, `config/` (кроме `prod.py`), `templates/`, `static/`, `tests/`, `e2e/`. Сеть демо не трогать, Tailscale не настраивать.

| Роль | Задача | Файлы |
|---|---|---|
| devops | Compose по §6 и Р1–Р4, Р8–Р10. Caddyfile: два listener, `@wrong` → 421, `@admin` → 404, `request_body`, `header_up X-Forwarded-Proto https`, `X-Robots-Tag "noindex, nofollow"`, CSP для `/media/*`; без дублей заголовков с Django (AC-11). `serve.json`, `backup.sh`. Prod-часть `Dockerfile`: фиктивные `SITE_URL=https://build.invalid`, `DJANGO_ALLOWED_HOSTS=build.invalid`, `DJANGO_CSRF_TRUSTED_ORIGINS=https://build.invalid` на шаге `collectstatic`. `prod.py`: проверки AC-31 (без `SILENCED_SYSTEM_CHECKS`). Скрипты `deploy/`. CI: job `deploy-check` (AC-31, `check-deploy.sh`) и `docker compose config -q`; `uptime.yml`. `/release` по `engineering:deploy-checklist`. Разовый `pip-audit` в одноразовом контейнере, без новой зависимости в `pyproject.toml`. `deploy/README.md` с §11 и откатом. Самопроверка: AC-1…AC-31, AC-33, AC-34 на `adrb-demo`. | `docker-compose.yml`, `docker-compose.local.yml`, `Dockerfile` (prod), `.dockerignore`, `infra/Caddyfile`, `infra/tailscale/serve.json`, `infra/backup.sh`, `config/settings/prod.py`, `.github/workflows/ci.yml`, `.github/workflows/uptime.yml`, `deploy/{smoke,netcheck,check-deploy,backup-now,restore-check}.sh`, `deploy/check-deploy-allowed.txt`, `deploy/README.md`, `.claude/skills/release/SKILL.md` |
| security-reviewer | Публичная поверхность на `adrb-demo` (AC-4, 9, 11–14, 20–26, 36): обход `/admin`, заголовки, cookie, медиа, сети, секреты в образе и env; `prod.py`. Только чтение. | — |
| reviewer | Код и скрипты этапа, AC-33, AC-34, соответствие spec и ADR 0012. Только чтение. | — |
| тимлид | `.env.example`, `.gitignore`, `.env.tailscale.example` (строки §6); передать AC-32 сессии этапа 6; правки PLAN (журнал). ARCHITECTURE §9 правит architect после «ок». | — |

Общие имена:
- сервисы `web`, `scheduler`, `db`, `caddy`, `tailscale`, `backup`;
- сети `edge`, `backend`, `egress`, `hostpub`;
- тома `adrb_pgdata`, `adrb_media`, `ts_state`;
- listener'ы caddy `:8080` (публичный) и `:8081` (админ); serve `443` (Funnel) и `8444` (tailnet);
- образ `adrb-site:${ADRB_TAG}`, метки `current`/`prev`;
- профиль `funnel`;
- переменные — §6;
- файл допустимых ID `deploy/check-deploy-allowed.txt`;
- секрет GitHub `DEMO_URL`;
- проверочная БД `adrb_restore_check`.

Чек-лист env в `/release` (без вывода значений): `SITE_URL` = `https://` + `ADRB_PUBLIC_HOST`; `SITE_ALLOW_INDEXING=false`; `MARS_API_BASE_URL` и `MARS_API_PUBLIC_URL` = `https://solindex.net`; `SEVENTIMER_BASE_URL` не `http://` (иначе отметка); `DJANGO_SECURE_SSL_REDIRECT=true`; нет `*_PROXY`; `TS_AUTHKEY` только в `.env.tailscale`.

## 8. Проверка и бюджет
Локально, в Git Bash:
1. `docker compose -p adrb-demo -f docker-compose.yml -f docker-compose.local.yml up -d --build`.
2. `deploy/smoke.sh http://127.0.0.1:8180 --host H --admin http://127.0.0.1:8181`, `deploy/netcheck.sh -p adrb-demo`, `deploy/check-deploy.sh -p adrb-demo`.
3. `deploy/backup-now.sh` + `deploy/restore-check.sh`.
4. `docker inspect` по AC-16…AC-19 и AC-22.
5. Завершить: `docker compose -p adrb-demo … down`. Тома не удалять без «ок».

Глазами: `/sr/`, `/en/`, `/sr-latn/` на 8180 с `Host` — страница та же, что в dev. Скриншоты интерфейса не требуются: этап не меняет шаблоны.
Бюджет: architect — этот запуск. devops — основной расход: сборка образа и прогоны. security-reviewer и reviewer — по одному запуску.

## 9. Внешние запросы (одобряются разом)
| Хост | Сколько | Зачем |
|---|---|---|
| Docker Hub (`caddy`, `postgres`), Docker Hub или ghcr (`tailscale/tailscale`) | 3 pull точных тегов + повтор при сборке | AC-16 |
| PyPI (+ OSV, если выбран) | 1 запуск `pip-audit`: установка инструмента (~15 пакетов) + ~1 запрос на зависимость (~70) | AC-30 |
| `solindex.net:443`, `mars.nasa.gov:443`, `www.7timer.info:443`, `api.open-meteo.com:443` | `netcheck.sh`: TCP-соединения без HTTP, ≤ 2 на хост за прогон, ≤ 5 прогонов | AC-21 |
| `solindex.net`, `mars.nasa.gov` (по желанию) | 1 ручной `refresh_mars` на `adrb-demo`: ≤ 2 запроса к Mars API + ≤ 24 превью | Сквозная проверка ссылки на `https://solindex.net/…` (security). Без «ок» — пропустить. |
| Tailscale, GitHub Actions → демо | 0 в этой сессии | Только у владельца после переноса |

К демо-хосту до переноса запросов нет.

## 10. Вопросы владельцу
1. **Имя проекта.** Рекомендация: демо `-p adrb`, локальная проверка `-p adrb-demo`. Если демо тоже `adrb-demo`, меняется `name:` в compose и ARCHITECTURE §9.
2. **Перезагрузка без входа в Windows** (обновления, питание). Как сейчас поднимается Mars API? Рекомендация: тот же механизм. Если стек должен вставать без входа, нужен отдельный шаг (служба или задача планировщика), это вне этапа и требует «ок».
3. **Копия бэкапов вне ноутбука** (внешний диск или облако, раз в неделю, зашифровано). Рекомендация: внешний диск. Если не делать, сбой диска уничтожит и сайт, и бэкапы.
4. **Имя `adrb-demo.<tailnet>.ts.net`** попадёт в публичные CT-логи вместе с именем tailnet. Допустимо? Если нет, нужно нейтральное `TS_HOSTNAME`, а имя tailnet всё равно видно.
5. **Внешние запросы §9** (pull образов, разовый `pip-audit`, TCP-проверки, по желанию один `refresh_mars`) — «ок» одним списком?
6. **Остаточный риск:** `scheduler` по IP шлюза достаёт `:8000` хоста (Mars API, и так публичный) до этапа 9. Рекомендация: принять. Если нет, нужен egress-прокси или правило файрвола, это +сервис или правка хоста.
7. **Доступ к админке демо** — только ваше устройство в tailnet? Рекомендация: да. Волонтёрам на показе — демонстрация с вашего экрана; иначе их устройства в tailnet и ACL.
8. **Дата показа.** От неё отсчитываются 7 дней (AC-37); выкладка должна завершиться раньше.

## 11. Шаги владельца на ноутбуке (после отдельного «ок» на перенос)
1. Tailscale admin → DNS: MagicDNS и HTTPS Certificates включены, запомнить имя `<tailnet>.ts.net`.
2. Access controls (сначала сохранить текущий ACL, не задеть Mars API):
   - `tagOwners` для `tag:adrb-demo` — ваша учётка;
   - `nodeAttrs`: `{"target":["tag:adrb-demo"],"attr":["funnel"]}`;
   - правило: src — ваши устройства, dst — `tag:adrb-demo:8444`;
   - проверить, что `tag:adrb-demo` как **источник** не попадает под правило «всё всем». Иначе sidecar увидит устройства tailnet (не проверено).
3. Settings → Keys: одноразовый ключ (reusable выкл.), тег `tag:adrb-demo`, срок ≤ 90 дней. Вписать его в `.env.tailscale`, не в чат и не в репозиторий.
4. Создать каталог бэкапов вне репозитория (`ADRB_BACKUP_DIR`). Создать `.env` и `.env.tailscale` из шаблонов: `DJANGO_SECRET_KEY` (≥ 50 случайных символов), `POSTGRES_PASSWORD`, значения §6 с вашим `<tailnet>`.
5. Docker Desktop: «Start Docker Desktop when you sign in». Resources: памяти VM хватает на ~3,7 ГБ лимитов плюс стек Mars, место на диске есть.
6. Сон: `powercfg /change standby-timeout-ac 0`, `powercfg /change hibernate-timeout-ac 0`; при закрытии крышки от сети — «ничего не делать». Активные часы Windows Update (см. вопрос 2).
7. GitHub → Settings → Secrets → `DEMO_URL=https://adrb-demo.<tailnet>.ts.net`; уведомления Actions по почте включены.
8. `docker compose -p adrb --profile funnel up -d --build` → `deploy/smoke.sh https://<H>`, `deploy/netcheck.sh -p adrb`, `deploy/backup-now.sh`, `deploy/restore-check.sh`. Затем `createsuperuser` через `exec web`, пароль сильный.
9. В admin console у узла видно Funnel на 443. Проверить AC-7, AC-8, AC-5 (в браузере), AC-34 (остановить `web` → красный run → `up -d`), AC-35 (перезагрузка).
10. Закончить не позже, чем за 7 дней до показа. Дальше 7 дней без вмешательства (AC-37). При сбое — диагностика только чтением, перезапуск по решению владельца.
