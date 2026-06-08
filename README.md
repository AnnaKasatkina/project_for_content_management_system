# GENERATOR_3000

Учебный ML-сервис генерации текста на Python. Backend реализован на FastAPI, тяжелая генерация выполняется в Celery worker, история хранится в PostgreSQL, Redis используется как брокер и backend очереди, UI построен на Streamlit, а Nginx служит единой точкой входа.

## Архитектура

```text
User
  |
  v
Nginx :80
  |-- /          -> Streamlit UI :8501
  |-- /api/*    -> FastAPI :8000
                     |
                     |-- PostgreSQL: история запросов
                     |-- Redis: broker/backend Celery
                     |-- Celery worker: ML-инференс
                     |-- Prometheus metrics: /metrics

Prometheus -> FastAPI /metrics
Grafana    -> Prometheus datasource
```

API не хранит статусы задач в памяти: состояние задач находится в Redis/Celery backend, а история генераций в PostgreSQL. UI общается только с FastAPI через REST.

## Запуск

1. Проверьте настройки в `.env`. Безопасный шаблон лежит в `.env.example`.
2. Запустите весь проект одной командой:

```bash
docker compose up --build -d
```

3. Откройте сервис:

- UI: [http://localhost](http://localhost)
- Prometheus: [http://localhost:9090](http://localhost:9090)
- Grafana: [http://localhost:3000](http://localhost:3000), логин и пароль по умолчанию `admin` / `admin`

Первый старт может занять больше времени, потому что контейнеры устанавливают зависимости и скачивают бесплатную HuggingFace-модель `sshleifer/tiny-gpt2` в Docker volume `model_cache`.

## Основные Endpoints

- `GET /api/health` - состояние PostgreSQL, Redis и ML-модели.
- `POST /api/generate` - постановка задачи генерации текста.
- `GET /api/tasks/{task_id}` - polling статуса задачи.
- `WS /api/ws/tasks/{task_id}` - WebSocket статус задачи.
- `GET /api/history` - история генераций.
- `GET /api/metrics` - Prometheus-метрики.

## Примеры cURL

Health check:

```bash
curl http://localhost/api/health
```

Поставить задачу генерации:

```bash
curl -X POST http://localhost/api/generate \
  -H "Content-Type: application/json" \
  -d "{\"prompt\":\"Продолжи текст: учебный ML-сервис на FastAPI помогает\",\"creativity\":0.7,\"max_tokens\":96}"
```

Проверить статус задачи:

```bash
curl http://localhost/api/tasks/<task_id>
```

Получить историю:

```bash
curl "http://localhost/api/history?limit=10"
```

## Данные и инфраструктура

Docker Compose поднимает PostgreSQL, Redis, FastAPI, Celery worker, Streamlit UI, Nginx, Prometheus и Grafana. Для изоляции используются сети `frontend_net` и `backend_net`: UI и Nginx не подключены к Redis. Для постоянства данных настроены volumes `postgres_data`, `redis_data` и `model_cache`.

## Разработка

Alembic применяет миграции при старте API контейнера:

```bash
docker compose logs -f api
```

Остановить проект:

```bash
docker compose down
```
