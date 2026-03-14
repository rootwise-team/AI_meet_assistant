# AI meet assistant

HTTP API для автоматической записи видеовстреч с транскрибацией и AI-анализом.

Бот подключается к встрече через браузер (Puppeteer), записывает видео и аудио через FFmpeg, транскрибирует речь через Deepgram и генерирует саммари через Together AI.

## Возможности

- Запись встреч из **Zoom** и **Yandex Telemost** через браузерного бота
- Одновременный захват видео (x11grab) и аудио (PulseAudio)
- Автоматическая транскрибация через **Deepgram** (Nova-2, автоопределение языка)
- AI-анализ встречи через **Together AI** — саммари, задачи, вопросы, тональность
- До 5 параллельных записей (настраивается)
- Каждая запись в изолированном Docker-контейнере

## Установка

```bash
# Зависимости API
pip install -r requirements.txt

# Сборка worker-образа
cd worker
docker build -t bot-recorder-worker .
```

## Использование

Запуск API-сервера:

```bash
uvicorn app.main:app --port 8000
```

Запуск записи:

```bash
curl -X POST http://localhost:8000/record \
  -H "X-API-Key: your-secret-api-key" \
  -H "Content-Type: application/json" \
  -d '{"url": "your_url"}'
```

```json
{"task_id": "550e8400-e29b-41d4-a716-446655440000", "status": "starting"}
```

Проверка статуса:

```bash
curl http://localhost:8000/status/550e8400-... -H "X-API-Key: your-secret-api-key"
```

```json
{"task_id": "550e8400-...", "status": "completed", "started_at": "2026-02-18T10:00:00Z", "error": null}
```

Скачивание результатов:

```bash
curl http://localhost:8000/video/{task_id} -H "X-API-Key: ..." -o recording.webm
curl http://localhost:8000/audio/{task_id} -H "X-API-Key: ..." -o recording.mp3
```

## API

Все эндпоинты кроме `GET /health` требуют заголовок `X-API-Key`.

### `GET /health`

Состояние сервиса. Без авторизации.

```json
{"status": "ok", "active_recordings": 0, "max_recordings": 5}
```

### `POST /record`

Запустить запись встречи.

- `url` (string, обязательный) — URL встречи (Zoom или Telemost)
- `bot_name` (string, опциональный) — имя бота, по умолчанию `"AI Assistant"`

Возвращает `task_id` и `status`.

### `GET /status/{task_id}`

Получить статус задачи.

Возможные статусы: `starting` → `recording` → `processing` → `completed` | `failed`

### `GET /video/{task_id}`

Скачать видео (`.webm`). Доступно после статуса `completed`.

### `GET /audio/{task_id}`

Скачать аудио (`.mp3`). Доступно после статуса `completed`.

### `DELETE /task/{task_id}`

Остановить активную запись и убить worker-контейнер.

### `POST /summary`

Сгенерировать AI-саммари по транскрипции.

- `task_id` (string, обязательный)
- `model` (string, опциональный) — по умолчанию `"meta-llama/Llama-3.3-70B-Instruct-Turbo"`
- `language` (string, опциональный) — по умолчанию `"ru"`

### `POST /ask`

Задать вопрос по содержанию встречи.

- `task_id` (string, обязательный)
- `question` (string, обязательный)
- `model` (string, опциональный)
- `language` (string, опциональный)

### `POST /action-items`

Извлечь задачи с ответственными и дедлайнами.

- `task_id` (string, обязательный)
- `model` (string, опциональный)
- `language` (string, опциональный)

### `POST /sentiment`

Анализ тональности и настроения встречи.

- `task_id` (string, обязательный)
- `model` (string, опциональный)
- `language` (string, опциональный)

## Принцип работы

1. `POST /record` запускает Docker-контейнер для задачи
2. В контейнере стартуют **Xvfb** (виртуальный дисплей) и **PulseAudio** (виртуальное аудио-устройство)
3. **Puppeteer** открывает Chrome в non-headless режиме (рендерится на Xvfb), переходит по URL встречи, выключает микрофон/камеру и подключается
4. **FFmpeg** параллельно захватывает видео через `x11grab` и аудио через `pulse`
5. Когда встреча завершается (бот детектирует редирект), запись останавливается
6. Видео и аудио объединяются в `final.mp4`
7. Аудио отправляется в **Deepgram** для транскрибации
8. Транскрипция отправляется в **Together AI** для генерации саммари

## Конфигурация

Через переменные окружения или `.env` файл:

| Переменная | По умолчанию | Описание |
|---|---|---|
| `API_KEY` | `your-secret-key` | Ключ авторизации API |
| `BOT_NAME` | `AI Assistant` | Имя бота во встрече |
| `MAX_CONCURRENT_CONTAINERS` | `5` | Макс. параллельных записей |
| `MAX_DURATION` | `10800` | Макс. длительность записи в секундах (3ч) |
| `STORAGE_PATH` | `./storage` | Путь к хранилищу файлов |
| `DEEPGRAM_KEY` | — | API-ключ Deepgram (транскрибация) |
| `TOGETHER_API_KEY` | — | API-ключ Together AI (саммари) |

## Docker Compose

```bash
docker compose up -d
```

API доступен на `http://localhost:8001`. Требуется монтирование Docker-сокета для запуска worker-контейнеров.

## Ручной запуск worker

```bash
docker run --rm \
  -v $(pwd)/storage:/output \
  -e TASK_ID=test-001 \
  -e URL="https://telemost.yandex.ru/j/123456789" \
  -e BOT_NAME="Bot" \
  -e MAX_DURATION=300 \
  -e DEEPGRAM_KEY="..." \
  -e TOGETHER_API_KEY="..." \
  --shm-size=2g \
  bot-recorder-worker
```

## Требования

- Python 3.11+
- Docker
- ~2 GB RAM на worker-контейнер

## Лицензия

MIT
