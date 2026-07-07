# PR Reviewer Assignment Service

Сервис для автоматического назначения ревьюеров на PR внутри команды, безопасного переназначения ревьюеров, merge-голосования, управления командами/пользователями и получения статистики.

## Что умеет сервис

- Создание команды и участников.
- Получение команды по имени.
- Массовая деактивация всех участников команды.
- Изменение активности пользователя.
- Создание PR и автоматическое назначение до 2 ревьюеров.
- Получение PR по id.
- Merge PR с идемпотентным поведением.
- Переназначение ревьюера в PR.
- Получение списка PR, где пользователь ревьюер.
- Получение агрегированной статистики по назначениям.

## Стек

- Python 3.12+
- FastAPI
- SQLAlchemy 2.0 async
- Alembic
- PostgreSQL (`asyncpg`) в runtime
- SQLite (`aiosqlite`) в тестах
- Pytest / pytest-asyncio / pytest-cov
- Ruff
- Locust

## Архитектура

Feature-based структура с разделением по слоям:

- `api` — HTTP слой (роутеры FastAPI)
- `service` — бизнес-логика
- `repository` — доступ к данным
- `models` — ORM модели
- `schemas` — DTO запросов/ответов

В сервисах используются Protocol-контракты и фабрики репозиториев, но API-роутеры сейчас вызывают сервисы напрямую через `get_db`.

## Структура проекта

```text
app/
  main.py
  db.py
  config.py
  exceptions.py
  features/
    pull_requests/
    teams/
    users/
    stats/
    shared/
alembic/
tests/
  unit/
  integration/
  e2e/
load_test/
```

## API

Базовый префикс: `http://localhost:8080/api/v1`

- `POST /team`
- `GET /team/{team_name}`
- `POST /team/{team_name}/deactivate`
- `PATCH /users/{user_id}/active`
- `GET /users/{user_id}/reviews`
- `POST /pullRequest`
- `GET /pullRequest/{pr_id}`
- `POST /pullRequest/{pr_id}/merge`
- `POST /pullRequest/{pr_id}/reassign`
- `GET /stats`
- `GET /health`

Swagger UI: `http://localhost:8080/docs`

## Бизнес-правила (реализовано)

- **Create PR**
  - автор должен существовать;
  - кандидаты — активные участники команды автора, кроме автора;
  - назначается до 2 ревьюеров.

- **Merge PR**
  - если PR уже merged — возвращается текущее состояние (идемпотентно);
  - для open PR нужны голоса всех назначенных ревьюеров;
  - повторный голос того же ревьюера безопасен.

- **Reassign PR**
  - запрещен для merged PR (`PR_MERGED`);
  - `old_user_id` должен быть назначен (`NOT_ASSIGNED`);
  - если нет кандидата на замену:
    - ревьюер удаляется только если есть хотя бы один другой активный ревьюер;
    - иначе `NO_CANDIDATE`.

- **Deactivate team**
  - массово выставляет `is_active=false`;
  - текущие назначения в открытых PR не пересчитываются автоматически.

## Запуск (Docker)

1) Подготовить `.env` в корне проекта:

```env
POSTGRES_DB=pr_service
POSTGRES_USER=postgres
POSTGRES_PASSWORD=change_me
LOG_LEVEL=INFO
```

2) Запустить:

```bash
docker compose up --build
```

Доступ:

- API: `http://localhost:8080`
- PostgreSQL (из внешних инструментов): `127.0.0.1:55432`

Сброс БД:

```bash
docker compose down -v
docker compose up --build
```

## Локальный запуск

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python -m alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload
```

## Makefile

```bash
make up         # docker compose up --build
make down       # docker compose down -v
make migrate    # alembic upgrade head
make test       # pytest
make lint       # ruff check .
make load-test  # locust -f load_test/locustfile.py --headless -u 1 -r 1 -t 2m --host http://localhost:8080
```

## Тесты

Запуск:

```bash
make test
```

Фактический состав тестов:

- unit-тесты сервисного слоя (`tests/unit/test_services.py`);
- integration-тесты API (`tests/integration/test_api.py`), включая edge-cases и конкурентные сценарии;
- e2e health-check (`tests/e2e/test_health.py`).

Текущее состояние:

- `32 passed`

Покрытие:

```bash
pytest --cov=app --cov-report=term-missing
```

## Линтер

```bash
make lint
```

Ruff правила из `pyproject.toml`: `E`, `F`, `I`, `UP`, `B` (ignore: `B008`).

## Нагрузочное тестирование

Сценарий: `load_test/locustfile.py`  
Цели и параметры: `load_test/RESULTS.md`

- до 20 команд / 200 пользователей;
- целевой throughput: 5 RPS;
- SLI p95: <= 300 ms;
- SLI успешности: >= 99.9%;
- покрытие всех публичных endpoint-ов в одном прогоне.

Запуск:

```bash
make load-test
```

## Коды ошибок

- `TEAM_EXISTS` (400)
- `PR_EXISTS` (409)
- `PR_MERGED` (409)
- `NOT_ASSIGNED` (409)
- `NO_CANDIDATE` (409)
- `NOT_FOUND` (404)

## Примечания

- В тестах используется SQLite для быстрого изолированного прогона.
- В Docker и основном runtime используется PostgreSQL.
