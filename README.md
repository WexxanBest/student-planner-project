# Студенческий планировщик

FastAPI‑приложение для управления учебными задачами, сбора внешних событий (праздники, погода, новости), отправки напоминаний и плановых очисток. Хранилище по умолчанию — MongoDB, кеширование — Redis, вход через JWT.

## Быстрый старт

```bash
python -m venv .venv
. .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

После запуска — интерактивная документация в `http://127.0.0.1:8000/docs`.

## Основные возможности

- Регистрация и авторизация по JWT (`/auth/register`, `/auth/login`).
- CRUD для задач (`/tasks`).
- Импорт данных:
  - `/import/nager` — государственные праздники (Nager.Date).
  - `/import/weather` — погодные рекомендации (Open-Meteo).
  - `/import/news` — космические новости (Spaceflight News).
- Кеширование ответов `/tasks` и `/import/preview/*` в Redis.
- Планировщик фоновых задач (APScheduler) с импортами, очистками и напоминаниями.
- Dev‑эндпоинты обслуживания `/maintenance/*` для ручных запусков.

## Структура проекта

```
src/app/
  api/                 # Маршруты FastAPI
  core/                # Конфиг, DI, логирование, безопасность
  repositories/        # Репозитории пользователей и задач (Mongo/InMemory)
  scheduler/           # Функции джобов и настройка APScheduler
  external/            # Клиенты внешних API
  cache/               # Ключи и сервисы кеширования
  services/            # Прикладные сервисы (превью и др.)
  main.py              # Точка входа FastAPI
```

Тесты лежат в `tests/`, запускаются `pytest`.

## Конфигурация через ENV

| Переменная | Назначение |
|------------|------------|
| `APP_ENV` | Название окружения (используется в ключах кеша). |
| `MONGO_DSN`, `MONGO_DB` | Подключение к MongoDB. |
| `JWT_SECRET`, `JWT_ALG`, `JWT_EXPIRE_MINUTES` | Настройки JWT. |
| `REDIS_URL` | Подключение к Redis. |
| `CACHE_TTL_SECONDS`, `CACHE_MAX_BYTES` | Базовые параметры кеша. |
| `CACHE_TTL_TASKS`, `CACHE_TTL_PREVIEW` | TTL для `/tasks` и `/import/preview/*`. |
| `DISABLE_MONGO_STARTUP`, `DISABLE_REDIS_STARTUP` | Отключают автоматическую инициализацию ресурсов. |
| `LOG_LEVEL`, `LOG_FORMAT`, `LOG_FILE_PATH`, `LOG_ROTATE_MB`, `LOG_BACKUP_COUNT` | Логирование. |
| `SCHED_ENABLE` | Включить фоновые джобы. |
| `SCHED_TIMEZONE` | Таймзона планировщика. |
| `SCHED_WEATHER_EVERY_HOURS` или `SCHED_WEATHER_CRON` | Расписание импорта погоды. |
| `SCHED_WEATHER_LAT`, `SCHED_WEATHER_LON` | Координаты по умолчанию. |
| `SCHED_WEATHER_DAYS`, `SCHED_WEATHER_HOT_FROM`, `SCHED_WEATHER_COLD_TO` | Настройка рекомендаций погоды. |
| `SCHED_NEWS_EVERY_MINUTES`, `SCHED_NEWS_QUERY`, `SCHED_NEWS_LIMIT`, `SCHED_NEWS_FROM` | Расписание и параметры импорта новостей. |
| `SCHED_CLEANUP_CRON` | CRON‑выражение очистки задач. |
| `REMINDER_EVERY_SEC`, `REMINDER_LOOKAHEAD_MIN` | Частота проверки напоминаний и окно поиска. |
| `CLEANUP_DONE_OLDER_THAN_DAYS` | Возраст задач со статусом `done`, которые архивируются. |
| `ENABLE_MAINTENANCE_ENDPOINTS`, `MAINTENANCE_TOKEN` | Доступ к `/maintenance/*`. |

## Инъекция зависимостей

Все внешние ресурсы создаются в `app.core.di`:

- `init_dependencies()` / `shutdown_dependencies()` выполняют инициализацию/закрытие Mongo, Redis и httpx клиента.
- Провайдеры `get_users_repo`, `get_tasks_repo`, `get_http_client`, `get_redis` и т.д. доступны через `Depends`.
- Для тестов можно подменять зависимости через `app.dependency_overrides` или `app.state.tasks_repo_override` / `app.state.users_repo_override`.

## Кеширование и логирование

- `/tasks` и `/import/preview/*` кэшируются в Redis, ключи формируются через `app.cache.keys`.
- Все записи логируются в формате JSON (по умолчанию) с полями `time`, `level`, `message`, `request_id`, `user_id`, а также дополнительными полями для HTTP‑запросов и джобов.

## Планировщик и фоновые задачи

Модуль `app.scheduler` содержит четыре основные джобы:

1. `import_weather` — импорт рекомендаций погоды для выбранных пользователей.
2. `import_news` — импорт космических новостей.
3. `cleanup_done` — архивирование «старых» выполненных задач (`archived=true`, `meta.archived_at`).
4. `send_reminders` — напоминания по задачам с актуальным окном и установка `meta.reminded_at`.

`start_scheduler()` регистрирует джобы только если `SCHED_ENABLE=1` и APScheduler установлен. На остановке приложения `shutdown_scheduler()` завершает работу планировщика.

## Maintenance API (dev only)

Доступно только при `ENABLE_MAINTENANCE_ENDPOINTS=true` и валидном `X-Admin-Token`:

- `POST /maintenance/run-import?source=weather|news|nager`
- `POST /maintenance/cleanup`
- `POST /maintenance/check-reminders`

Эндпоинты используют те же функции, что и планировщик, поэтому удобно тестировать импорты и очистки локально.

## Данные задач

- Новые поля: `archived`, `meta.reminded_at`, `meta.remind_before_min` (опционально), `meta.archived_at`.
- Репозиторий задач умеет: искать задачи в окне для напоминаний, помечать `reminded_at`, архивировать выполненные задачи, вставлять элементы с дедупликацией по `meta.source_id`.

## Тесты

Запуск тестов:

```bash
venv\Scripts\python.exe -m pytest
```

В комплект входят проверки DI‑оверрайдов, джобов, maintenance‑эндпоинтов, кеш‑инвалидации и существующих REST‑сценариев.

---

Проект можно расширять, добавляя новые источники данных, интеграции или UI‑слой поверх существующих REST‑эндпоинтов.
