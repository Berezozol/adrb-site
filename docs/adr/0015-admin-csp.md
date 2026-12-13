# 0015. CSP админки (Unfold): своя политика в Django, nonce для importmap

- Статус: Принято
- Дата: 2026-12-13
- Решение: владелец, 2026-12-13 («Да, по рекомендациям») — спецификация [`docs/proposals/2026-12-13-stage9-showcase.md`](../proposals/2026-12-13-stage9-showcase.md), решения Р13–Р16, вопросы 7, 8. Шаг Б (блокирующая) включён в этапе 9
- Связано: [0007](0007-rich-text-prose-editor-nh3.md) (редактор `django-prose-editor`), [0008](0008-admin-theme-unfold.md) (Unfold; условие 8 — CSP; свои шаблоны админки — только с новым ADR)

## Контекст

У публичного сайта CSP в режиме Report-Only (этап 9, `SECURE_CSP_REPORT_ONLY`). У `/media/*` — блокирующая песочница. `/admin/` CSP не получает совсем: `SiteContentSecurityPolicyMiddleware` пропускает этот путь. Инвентарь Unfold 0.110.1 (`ARCHITECTURE.md` §9) и проверка 2026-12-13 дали следующее:

- Внешних хостов нет.
- Исполняемый inline-скрипт один: `<script type="importmap">` редактора на формах `Event`/`Post`. Пути в нём хешированы `ManifestStaticFilesStorage`, поэтому хеш CSP меняется при каждой сборке.
- В Django 6.1 nonce к media применяет `{% csp_nonce_attr media %}`, но Unfold переопределяет `admin/change_form.html` и рисует `{{ media }}` без nonce. `django-js-asset` 5.0 умеет nonce (`Media.from_media(…, nonce=…)`).
- Alpine.js (стандартная сборка) и htmx исполняют код через `new Function`/`eval`, поэтому нужен `'unsafe-eval'`.
- Inline-стили: `<style id="unfold-theme-colors">`, `<style>` от htmx. Alpine и редактор ставят атрибут `style` через `setAttribute`.
- Unfold открывает связанные объекты в `<iframe>` своего хоста и ставит `X-Frame-Options: SAMEORIGIN` на списках и формах.

## Варианты

| Вопрос | Варианты |
|---|---|
| Где ставить | Caddy (nonce невозможен) / **Django, тот же middleware, отдельные `ADMIN_CSP`, `ADMIN_CSP_REPORT_ONLY`** |
| Importmap | хеш при сборке (меняется каждую сборку) / свой шаблон `admin/change_form.html` (нужен ADR, расходится с Unfold при обновлении) / **nonce из `render_change_form` базового класса админки** |
| Стили | хеши `<style>` (атрибуты `style` не закрыть) / **`'self' 'unsafe-inline'` только для `/admin/`** |
| Порядок | сразу блокирующая / Report-Only до этапа 7 / **Report-Only (шаг А) → блокирующая (шаг Б) в этапе 9 после зелёного e2e-стража** |

## Решение

Для `/admin/` (определяется как сейчас, через `reverse("admin:index")` с учётом script prefix):

```
default-src 'self'; script-src 'self' 'unsafe-eval' 'nonce-…'; style-src 'self' 'unsafe-inline';
img-src 'self'; font-src 'self'; connect-src 'self'; frame-src 'self'; frame-ancestors 'self';
form-action 'self'; object-src 'none'; base-uri 'none'
```

- Шаг А: политика в `ADMIN_CSP_REPORT_ONLY`, `ADMIN_CSP = {}`. Страж — `e2e/test_admin_csp.py` (0 событий `securitypolicyviolation` на входе, списках, формах с редактором, модальном окне связанного объекта, в обеих темах).
- Шаг Б: та же политика в `ADMIN_CSP`, Report-Only пуст. Условие — шаг А и весь e2e админки зелёные. `report-uri` нет, поэтому Report-Only в живом использовании новых данных не даст, и ждать дольше смысла нет.
- Nonce: `apps.core.admin_base.CSPNonceMediaMixin.render_change_form` оборачивает `context["media"]` в `js_asset.media.Media.from_media(…, nonce=get_nonce(request))`. Своих шаблонов нет: условие ADR 0008 соблюдено.
- `X-Frame-Options` не меняется (`DENY` из `prod.py`, `SAMEORIGIN` от Unfold на формах). Публичный сайт и `/media/*` не меняются.

### Итог внедрения (2026-12-13, после ревью)

- Действует шаг Б: `ADMIN_CSP` — политика выше, `ADMIN_CSP_REPORT_ONLY = {}`. e2e-страж `e2e/test_admin_csp.py` на практически всех страницах админки — 0 нарушений при `disposition == "enforce"`.
- **Nonce вычисляется принудительно** в ветке админки middleware: `LazyNonce` Django 6.1 ложен до первого обращения, и на страницах без inline-скриптов (`/admin/login/`) `'nonce-…'` иначе выпал бы из заголовка.
- Ветка админки уважает `csp_override` / `csp_report_only_override` у view (как родитель Django) и не перезаписывает заголовок, уже поставленный view (правка по ревью).
- Nonce importmap — через `js_asset.Media.from_media` в `render_change_form`, без шаблонов (спайк AC-21 подтвердил).
- **`X-Frame-Options` против `frame-ancestors`.** Если в CSP есть `frame-ancestors`, браузеры игнорируют `X-Frame-Options`. Поэтому на `/admin/login/` фактическая защита — `frame-ancestors 'self'`, хотя заголовок по AC-23 остаётся `DENY`. Это сознательно: страница входа в фрейме своего же хоста не даёт кликджекинга с чужого сайта, а XFO `DENY` сохраняется для браузеров без CSP Level 2. Если нужен строгий `DENY` для входа — `frame-ancestors 'none'` на `/admin/login/` отдельным решением (reviewer, NIT 8).
- **Правило санитайзера** (security LOW-1). Из-за `'unsafe-eval'` Alpine и htmx исполняют выражения из атрибутов разметки, в том числе в HTML статей, который админка показывает. Поэтому `apps/core/html.py` никогда не пропускает атрибуты `x-*`, `hx-*`, `on*` и `style`; страж — `tests/unit/test_html_sanitizer.py`. Расширение `ALLOWED_ATTRIBUTES` (ADR 0007) — только с проверкой этого правила.

## Последствия

- `'unsafe-eval'` и `style-src 'unsafe-inline'` остаются в админке, пока Unfold использует стандартную сборку Alpine. От XSS через `script-src` защищают nonce и `'self'`. Inline-скрипт без nonce не исполнится (после шага Б).
- При обновлении Unfold, `django-prose-editor`, `django-js-asset` или Django инвентарь проходится заново: views-тест nonce importmap и e2e-страж CSP — обязательная часть обновления (дополнение к правилу версии ADR 0008).
- Если в Unfold появится CSP-сборка Alpine, политику можно ужесточить: убрать `'unsafe-eval'`. Тогда же пересматривается, нужно ли правило санитайзера в нынешнем виде (оно останется полезным против `on*` и `style`).
- Откат к шагу А: обмен значений `ADMIN_CSP` и `ADMIN_CSP_REPORT_ONLY`. Выключить: обе `{}` — заголовок пропадает, код остаётся.