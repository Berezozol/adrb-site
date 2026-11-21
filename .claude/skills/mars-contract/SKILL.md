---
name: mars-contract
description: Проверить контракт сайта АДРБ с Mars API — контрактные тесты на фикстурах и против живого сервиса; при расхождении решить, чья сторона меняется, и подготовить задачу для репозитория mars-rover-api.
argument-hint: "[fixtures — только на фикстурах]"
---

Контракт — `docs/MARS-API.md`; тесты — `tests/contract/` (`qa-engineer`). Аргументы: $ARGUMENTS

## 1. На фикстурах
`docker compose -f docker-compose.dev.yml exec -T web python -m pytest -q -m "contract and not contract_live" tests/contract`

## 2. На живом сервисе (если не `fixtures`)
- Запросы: `GET` к ручкам из `docs/MARS-API.md`, единицы штук — лимит Mars API 60 в минуту. Покажи мне список и **жди «ок»**, если они не одобрены в плане этапа.
- Сначала доступность (вне лимита): `docker compose -f docker-compose.dev.yml exec -T web python -c "import httpx; print(httpx.get('<адрес>/health', timeout=10).status_code)"` — публичный `https://mars-api.sungrazing-menkent.ts.net`, при неудаче запасной `http://host.docker.internal:8000`.
- `docker compose -f docker-compose.dev.yml exec -T -e MARS_API_LIVE_BASE_URL=<адрес> web python -m pytest -q -m contract_live tests/contract`
- `MARS_API_BASE_URL` здесь не помогает: в `config/settings/test.py` он зашит (`https://mars-api.test`). Без `MARS_API_LIVE_BASE_URL` живые тесты пропускаются.
- Сервис недоступен (ноутбук выключен, Funnel не отвечает) — это не провал контракта: так и доложи.

## 3. Расхождение
Для каждого падения определи сторону — сам не выбирай, если неочевидно:
- **Mars API отступил от своего контракта** (`docs/API.md` в `mars-rover-api`) — дефект Mars API: подготовь текст задачи для его репозитория (ручка, запрос, ожидалось, получено).
- **Сайту нужно больше, чем даёт Mars API** — предложение новой ручки или поля для `mars-rover-api` (там правится через его `/contract-change`); `docs/MARS-API.md` обновляется после выкладки.
- **Устарели фикстуры или тест** — `/record-fixtures mars-api` и задача `qa-engineer`.

## 4. Отчёт
Результат по шагам 1–2, расхождения и предложенная сторона, готовые тексты задач для `mars-rover-api`. В репозиторий Mars API из этой сессии ничего не пиши.
