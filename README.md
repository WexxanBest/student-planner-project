# Студенческий планировщик

Синхронный CLI для импорта праздников из **Nager.Date** и добавления локальных задач в единый JSON `tasks.json`.

## Требования

- Python 3.12+


## Установка и запуск

```bash
python -m venv .venv
.venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Запуск модулем:

```bash
python -m planner_cli fetch-holidays --country RU --year 2025 --days 60 --keyword day --out data/tasks.json
python -m planner_cli add-local --title "Прочитать статью по FastAPI" --date 2025-09-01 --out data/tasks.json
```

## Формат данных

Единая модель:

```json
{
  "id": "str",
  "title": "str",
  "date": "YYYY-MM-DD",
  "type": "holiday | task | meeting | deadline | news"
}
```

Идентификаторы:

* Nager: `nager_{COUNTRY}_{date}_{slug}`
* Локальные: `local_{date}_{slug}`

`slug` — нижний регистр, не-алфанумерик → `_`, схлопывание `_`, обрезка до 40 символов.

## Фильтры

* `--days`: оставить события в диапазоне `[сегодня, сегодня + N]` включительно.
* `--keyword`: фильтр по подстроке (без учёта регистра) в `title`.

## Поведение при повторных запусках

* JSON читается из `--out` (по умолчанию `data/tasks.json`).
* Выполняется **мердж** и **дедуп** по `id`. Новые элементы с уже существующим `id` — пропускаются.

## Сообщения и коды возврата

Успех:

```
OK: Imported=X, Added=Y, Skipped=Z, Saved='data/tasks.json'
```

Ошибки:

* `1` — сетевые/HTTP:

  ```
  ERROR: Nager.Date responded with 500 for RU/2025
  ```
* `2` — невалидный JSON или неожиданный формат/пустой ответ:

  ```
  ERROR: Unexpected response schema from Nager.Date
  ERROR: Empty holidays list from Nager.Date for RU/2025
  ERROR: Invalid JSON in existing output file
  ```
* `3` — некорректные аргументы:

  ```
  ERROR: Invalid --date, expected YYYY-MM-DD >= today
  ERROR: --title must be non-empty
  ```

## Тесты

Тесты используют `pytest`, `responses`:

```bash
pytest
```

## Линтеры


```bash
python -m ruff check .
python -m mypy src 
```

Отчёт покрытия выводится в терминал.

## Структура

```
project_root/
├── src/planner_cli/
│   ├── __init__.py
│   ├── __main__.py
│   ├── cli.py
│   ├── nager_client.py
│   ├── normalize.py
│   ├── filters.py
│   ├── io.py
│   └── types.py
├── tests/
│   ├── conftest.py
│   ├── test_normalize.py
│   ├── test_filters.py
│   ├── test_io_merge.py
│   └── test_nager_client.py
├── data/              # создаётся автоматически при записи
├── requirements.txt
├── pyproject.toml
├── mypy.ini
└── README.md
```

## Примеры

```bash
# Импорт праздников России на 2025 год + ближайшие 60 дней + keyword
python -m planner_cli fetch-holidays --country RU --year 2025 --days 60 --keyword day --out data/tasks.json

# Добавить локальную задачу
python -m planner_cli add-local --title "Прочитать статью по FastAPI" --date 2025-09-01 --out data/tasks.json
```
