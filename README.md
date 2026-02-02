# Bot Recorder API

Автоматическая запись видеовстреч через HTTP API.

## Структура проекта

```
bot_api/
├── app/                    # API сервис (FastAPI)
│   ├── api/
│   │   └── routes.py      # HTTP эндпоинты
│   ├── config.py          # Конфигурация
│   ├── main.py            # Точка входа
│   └── models.py          # Pydantic модели
├── worker/                # Worker контейнер
│   ├── Dockerfile         # Образ для записи
│   ├── entrypoint.sh      # Скрипт запуска
│   ├── recorder.py        # Selenium бот
│   └── requirements.txt   # Зависимости worker
├── storage/               # Записи (создается автоматически)
├── requirements.txt       # Зависимости API
└── docker-compose.yml     # Оркестрация (опционально)
```

## Быстрый старт

### 1. Локальный запуск (без Docker)

```bash
# Установить зависимости
pip install -r requirements.txt

# Запустить API сервер
python -m uvicorn app.main:app --reload

# API доступен на http://localhost:8000
# Документация: http://localhost:8000/docs
```

### 2. Сборка Worker контейнера

```bash
/status/
docker build -t bot-recorder-worker .
```

### 3. Тестирование

```bash
# Проверка health
curl http://localhost:8000/health

# Запуск записи (требует Docker worker)
curl -X POST http://localhost:8000/record \
  -H "X-API-Key: your-secret-key" \
  -H "Content-Type: application/json" \
  -d '{"url":"https://meet.google.com/xxx-yyyy-zzz"}'
```

## Конфигурация

Настройки в `app/config.py` или через переменные окружения:

- `API_KEY` - ключ для доступа к API (default: "your-secret-key")
- `BOT_NAME` - имя бота во встрече (default: "AI Assistant")
- `MAX_CONCURRENT_CONTAINERS` - лимит одновременных записей (default: 5)
- `DATA_RETENTION_DAYS` - срок хранения файлов (default: 7)
- `JOIN_TIMEOUT` - таймаут подключения, сек (default: 600)
- `MAX_DURATION` - макс длительность записи, сек (default: 10800)
- `RESOLUTION` - разрешение записи (default: "1280x720")
- `STORAGE_PATH` - путь к хранилищу (default: "./storage")

## API Эндпоинты

### GET /health
Проверка состояния сервиса (без авторизации)

**Response:**
```json
{
  "status": "ok",
  "active_recordings": 0,
  "max_recordings": 5
}
```

### POST /record
Запуск записи встречи

**Headers:** `X-API-Key: your-secret-key`

**Request:**
```json
{
  "url": "https://meet.google.com/xxx-yyyy-zzz",
  "bot_name": "AI Assistant"
}
```

**Response (201):**
```json
{
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "starting"
}
```

### GET /status/{task_id}
Получить статус задачи

**Headers:** `X-API-Key: your-secret-key`

**Response:**
```json
{
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "recording",
  "started_at": "2024-01-15T10:00:00Z",
  "error": null
}
```

**Возможные статусы:** `starting`, `recording`, `processing`, `completed`, `failed`

### GET /video/{task_id}
Скачать видео (.webm)

**Headers:** `X-API-Key: your-secret-key`

### GET /audio/{task_id}
Скачать аудио (.mp3)

**Headers:** `X-API-Key: your-secret-key`

### DELETE /task/{task_id}
Остановить запись

**Headers:** `X-API-Key: your-secret-key`

## Поддерживаемые платформы

- ✅ Google Meet
- ⏳ Zoom (в разработке)
- ⏳ Yandex Telemost (в разработке)

## Чекпоинты разработки

### ✅ CHECKPOINT 1: Базовый API
- API сервер работает
- Авторизация через API ключ
- Валидация URL
- Базовые эндпоинты

### 🔄 CHECKPOINT 2: Docker Worker
- Сборка образа
- Установка всех утилит (Xvfb, FFmpeg, Playwright)
- Тестовый запуск контейнера

### ⏳ CHECKPOINT 3: Подключение к Google Meet
- Бот подключается к реальной встрече
- Отключение микрофона/камеры
- Ввод имени

### ⏳ CHECKPOINT 4: Запись видео
- FFmpeg захватывает экран
- Конвертация в WebM и MP3
- Сохранение файлов

### ⏳ CHECKPOINT 5: Полная интеграция
- API запускает Docker контейнеры
- Отслеживание статуса
- Скачивание файлов

### ⏳ CHECKPOINT 6: Стабильность
- Таймауты
- Обработка ошибок
- Лимиты

## Требования

- Python 3.11+
- Docker Desktop (для Windows)
- 1GB RAM на контейнер
- 1 CPU на контейнер

## Следующие шаги

1. ✅ Создать базовую структуру API
2. 🔄 Собрать Docker worker образ
3. ⏳ Реализовать подключение к Google Meet
4. ⏳ Настроить запись через FFmpeg
5. ⏳ Интегрировать API с Docker
6. ⏳ Добавить обработку ошибок и таймауты



docker run --rm \
  -v c:\work\bot_api\storage:/output \
  -e TASK_ID=test-transcription \
  -e URL="https://telemost.yandex.ru/..." \
  -e BOT_NAME="Bot" \
  -e DEEPGRAM_API_KEY="your-api-key-here" \
  -e MAX_DURATION=300 \
  bot-recorder-worker
