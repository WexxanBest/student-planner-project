# Студенческий планировщик

Асинхронный сервис: регистрация/логин (JWT), CRUD по задачам, защищённый импорт праздников Nager.Date, а также **асинхронные интеграции**: погода (Open-Meteo) и тематические новости (Spaceflight News).  
БД: MongoDB (motor). В тестах репозитории **мокируются in-memory** (Mongo не требуется), внешние HTTP-вызовы — через `respx`.

В репозитории три части одного проекта:

- **Часть 1 (CLI)** — `src/planner_cli`: импорт праздников из Nager.Date в `data/tasks.json`, нормализация/фильтры/мердж.
- **Часть 2 (API)** — `src/app`: FastAPI + MongoDB (motor), JWT-авторизация, CRUD задач, импорт Nager.Date.
- **Часть 3 (Интеграции)** — новые эндпоинты импорта через httpx.AsyncClient: **/import/weather** (Open-Meteo) и **/import/news** (Spaceflight).

---

## Установка

```bash
python -m venv .venv
. .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

---

## Часть 1 — CLI

Примеры:

```bash
# Импорт праздников России на 2025 год + ближайшие 60 дней + фильтр по слову
python -m planner_cli fetch-holidays --country RU --year 2025 --days 60 --keyword day --out data/tasks.json

# Добавить локальную задачу
python -m planner_cli add-local --title "Прочитать статью по FastAPI" --date 2025-09-01 --out data/tasks.json
```

Результат — `data/tasks.json` со структурой:

```json
[
  { "id": "nager_RU_2025-12-01_national_day", "title": "National Day", "date": "2025-11-12", "type": "holiday" },
  { "id": "local_2025-09-01_fastapi", "title": "Прочитать статью по FastAPI", "date": "2025-09-01", "type": "task" }
]
```

---

## Часть 2 — FastAPI

Запуск dev-сервера:

```bash
uvicorn app.main:app --reload
# Swagger: http://127.0.0.1:8000/docs
```


### ENV
* `MONGO_DSN` (например, `mongodb://localhost:27017`)
* `MONGO_DB`  (например, `planner`)
* `JWT_SECRET` (строка ≥ 32 символов)
* `JWT_ALG` (по умолчанию `HS256`)
* `JWT_EXPIRE_MINUTES` (например, `60`)

Пример:
```bash
export MONGO_DSN="mongodb://localhost:27017"
export MONGO_DB="planner"
export JWT_SECRET="change-me-please-32+chars"
export JWT_EXPIRE_MINUTES=60
```

### Базовые эндпоинты

* `POST /auth/register` → `{id,email}` (409 при дублирующемся email)
* `POST /auth/login` → `{access_token, token_type="bearer", expires_in}`
* `POST /tasks` (Bearer) → создать
* `GET /tasks` (Bearer) → список (`date`, `type`, `q`)
* `GET /tasks/{id}` / `PATCH /tasks/{id}` / `DELETE /tasks/{id}` (Bearer)
* `POST /import/nager?country=RO&year=2025` (Bearer) → импорт праздников

### Импорт Nager.Date (повтор из части 2)

* Асинхронный клиент `httpx`, таймаут 10s
* Нормализация:
  `title=localName|name`, `date=YYYY-MM-DD`, `type="holiday"`, `status="todo"`,
  `source="nager"`, `meta.source_id="nager_{country}_{date}_{slug}"`
* Дедупликация по `(user_id, meta.source_id)`.

### Быстрый старт (curl)

```bash
# Регистрация
curl -X POST http://127.0.0.1:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"alice@example.com","password":"Qwerty123!"}'

# Логин
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"alice@example.com","password":"Qwerty123!"}' | jq -r .access_token)

# Создать задачу
curl -X POST http://127.0.0.1:8000/tasks \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"title":"Сдать ДЗ по FastAPI","date":"2025-10-02","type":"task"}'
```

---

## Часть 3 — Асинхронные интеграции (httpx): Погода и Новости

Новые защищённые эндпоинты импорта (Bearer-токен обязателен):

* `POST /import/weather` — Open-Meteo (прогноз) → **задачи-действия** (`type="task"`)
* `POST /import/news` — Spaceflight News (статьи) → **задачи на чтение** (`type="news"`)

Под капотом используется `httpx.AsyncClient` (таймаут 10s, keep-alive лимиты).
Дубликаты не создаются: дедуп по `(user_id, meta.source_id)`.

### /import/weather — Open-Meteo

**Body (JSON):**

```json
{
  "lat": 44.43,
  "lon": 26.10,
  "days": 3,
  "hot_from": 27,
  "cold_to": 0
}
```

Параметры:

* `lat`, `lon` — обязательные координаты.
* `days` — горизонт прогноза (1–7), по умолчанию `3`.
* `hot_from` — порог «жарко», по умолчанию `25`.
* `cold_to` — порог «холодно», по умолчанию `0`.

**Правила генерации задач (`type="task"`, `source="open-meteo"`):**

* осадки (weathercode ∈ 51–57, 66–67, 80–82) → **«Взять зонт»** (`..._rain`)
* `temperature_2m_max ≥ hot_from` → **«Пить больше воды»** (`..._hot`)
* `temperature_2m_min ≤ cold_to` → **«Тёплая одежда»** (`..._cold`)

`meta.source_id = "openmeteo_<lat>_<lon>_<date>_<rule>"` (lat/lon округлены до 2 знаков).

**Пример запроса (curl):**

```bash
curl -X POST "http://127.0.0.1:8000/import/weather" \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"lat":44.43,"lon":26.10,"days":3,"hot_from":27,"cold_to":0}'
```

**Пример ответа (200 OK):**

```json
{
  "imported": 2,
  "skipped": 1,
  "details": [
    { "id": "66d0aa22e9...", "title": "Взять зонт", "date": "2025-10-11", "type": "task" },
    { "id": "66d0aa55f0...", "title": "Пить больше воды", "date": "2025-10-12", "type": "task" }
  ],
  "errors": []
}
```

Ошибки:

* `400` — неверные координаты/диапазон `days`.
* `502` — внешний сервис недоступен/таймаут: `{"detail":"Open-Meteo unavailable"}`.

---

### /import/news — Spaceflight News

**Body (JSON):**

```json
{
  "q": "spacex",
  "from": "2025-10-01",
  "limit": 10
}
```

Параметры:

* `q` — обязательные ключевые слова (поиск), например `spacex`, `launch`.
* `from` — опционально, нижняя граница даты публикации (`YYYY-MM-DD`).
* `limit` — 1–50 (по умолчанию 20).

Нормализация (`type="news"`, `source="spaceflight"`):

* `title = article.title`
* `date = published_at[:10]`
* `meta = { "source_id": "spaceflight_<article_id_or_url_hash>", "source_url": "<url>" }`

**Пример запроса (curl):**

```bash
curl -X POST "http://127.0.0.1:8000/import/news" \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"q":"spacex","from":"2025-10-01","limit":5}'
```

**Пример ответа (200 OK):**

```json
{
  "imported": 3,
  "skipped": 0,
  "details": [
    { "id": "66d0bb33f1...", "title": "SpaceX launches ...", "date": "2025-10-10", "type": "news" }
  ],
  "errors": []
}
```

Ошибки:

* `400` — пустой `q` / некорректные значения `limit`.
* `502` — внешний сервис недоступен/таймаут: `{"detail":"Spaceflight News unavailable"}`.

---

## Формат ошибок (общий)

```json
{ "detail": "Human readable message" }
```

Коды:

* `400 Bad Request` — неверные параметры (`lat/lon/days`, пустой `q`, неверная дата).
* `401 Unauthorized` — нет/просрочен токен.
* `403 Forbidden` — попытка доступа к чужому ресурсу.
* `404 Not Found` — ресурс не найден.
* `409 Conflict` — дубликат e-mail при регистрации.
* `422 Unprocessable Entity` — ошибки валидации.
* `502 Bad Gateway` — ошибка внешнего API/таймаут.

---

## Тесты

* аутентификация/CRUD/импорт Nager: `tests/test_auth.py`, `tests/test_tasks_crud.py`, `tests/test_import_nager.py`
* интеграции: `tests/test_import_weather.py`, `tests/test_import_news.py`, `tests/test_import_common.py`
* внешние HTTP-вызовы мокируются через `respx`; in-memory репозитории подменяют Mongo.

Запуск:

```bash
pytest -q --asyncio-mode=auto --cov=src --cov-report=term-missing
```

> Для тестов инициализация реальной Mongo не требуется (репозитории переопределяются через `dependency_overrides`).

---

## HTTP-клиент и производительность

* Все внешние вызовы — **асинхронные** (`httpx.AsyncClient`) с таймаутом 10s.
* Переиспользуются настройки: `limits(max_connections=10, max_keepalive_connections=5)`, `Accept: application/json`.
* Смотри фабрику клиента: `src/app/core/http.py`.

---

## Структура

```
src/
├─ planner_cli/                 # Часть 1
└─ app/                         # Часть 2 + 3
   ├─ main.py
   ├─ core/
   │  ├─ config.py
   │  ├─ security.py
   │  └─ http.py
   ├─ db/
   │  ├─ mongo.py
   │  └─ repositories.py
   ├─ models/
   │  ├─ users.py
   │  └─ tasks.py
   ├─ api/
   │  ├─ auth.py
   │  ├─ tasks.py
   │  └─ importers.py           # /import/nager, /import/weather, /import/news
   ├─ external/                 # интеграции (httpx)
   │  ├─ base.py
   │  ├─ nager.py
   │  ├─ weather_open_meteo.py
   │  └─ news_spaceflight.py
   └─ services/
      └─ nager.py               # шима для обратной совместимости (часть 2)
tests/
```

---

## Полезные команды

```bash
# Запустить API
uvicorn app.main:app --reload

# Проброс токена и импорт погоды/новостей (пример)
TOKEN="..." # см. /auth/login
curl -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"lat":44.43,"lon":26.10,"days":3}' http://127.0.0.1:8000/import/weather

curl -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"q":"spacex","limit":5}' http://127.0.0.1:8000/import/news
```

---

## Примечания

* Дедуп реализован на уровне репозиториев по ключу `(user_id, meta.source_id)`.
* Для Open-Meteo lat/lon нормализуются до двух знаков в `source_id` (стабильные ключи).
* UI-страница `/ui/tasks` (простая таблица) доступна как демо.
* Линтер/типизация: ruff + mypy (строгий режим) — см. `pyproject.toml`.

---

```
```
