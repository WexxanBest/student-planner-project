# Студенческий планировщик

Асинхронный сервис: регистрация/логин (JWT), CRUD по задачам, защищённый импорт праздников Nager.Date.  
БД: MongoDB (motor). В тестах репозитории **мокируются in-memory** (Mongo не требуется).

В репозитории две независимые части одного проекта:

- **Часть 1 (CLI)** — `src/planner_cli`: импорт праздников из Nager.Date в `data/tasks.json`, нормализация/фильтры/мердж.
- **Часть 2 (API)** — `src/app`: FastAPI + MongoDB (motor), JWT-авторизация, CRUD задач, импорт Nager.Date.

## Установка

```bash
python -m venv .venv
. .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Часть 1 — CLI

Примеры:

```bash
python -m planner_cli fetch-holidays --country RO --year 2025 --days 60 --keyword day --out data/tasks.json
python -m planner_cli add-local --title "Прочитать статью по FastAPI" --date 2025-09-01 --out data/tasks.json
```

## Часть 2 — FastAPI

Запуск:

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

### Эндпоинты

* `POST /auth/register` → `{id,email}` (409 при дублирующемся email)
* `POST /auth/login` → `{access_token, token_type="bearer", expires_in}`
* `POST /tasks` (Bearer) → создать
* `GET /tasks` (Bearer) → список (`date`, `type`, `q`)
* `GET /tasks/{id}` / `PATCH /tasks/{id}` / `DELETE /tasks/{id}` (Bearer)
* `POST /import/nager?country=RO&year=2025` (Bearer) → импорт праздников

### Импорт Nager.Date

* Асинхронный клиент `httpx`, таймаут 10s
* Нормализация: `title=localName|name`, `date=YYYY-MM-DD`, `type="holiday"`, `status="todo"`,
  `source="nager"`, `meta.source_id="nager_{country}_{date}_{slug}"`
* Дедупликация по `(user_id, meta.source_id)`.


### Примеры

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

## Тесты

```bash
pytest -q --asyncio-mode=auto --cov=src --cov-report=term-missing
```

## Структура

```
src/
├─ planner_cli/   # Часть 1
└─ app/           # Часть 2
tests/
```

> Оба модуля ставятся из `src`, mypy/pytest настроены на общий код.