# Настройка для Windows

Этот проект полностью работает на Windows через Docker Desktop. Вот что нужно знать:

## Требования

1. **Docker Desktop для Windows**
   - Скачать: https://www.docker.com/products/docker-desktop
   - Минимум: Windows 10 64-bit (Home или Pro) с WSL2
   - После установки перезагрузить компьютер

2. **Python 3.11+**
   - Уже установлен ✅

## Особенности Windows

### ✅ Что работает автоматически:

1. **Пути к файлам** - код использует `pathlib.Path`, поэтому автоматически работает на Windows:
   ```python
   # В config.py
   STORAGE_PATH = Path("./storage")  # Работает на Windows и Linux
   ```

2. **Docker volumes** -  Docker Desktop автоматически конвертирует Windows пути:
   ```yaml
   volumes:
     - ./storage:/storage  # Windows: C:\work\bot_api\storage → Linux: /storage
   ```

3. **Line endings** - Git автоматически конвертирует CRLF ↔ LF для `.sh` файлов

### ⚠️ Что нужно проверить:

1. **Docker Desktop запущен**
   ```powershell
   docker --version
   # Должно показать: Docker version 24.x.x или выше
   ```

2. **WSL2 включен** (Docker Desktop использует WSL2 на Windows)
   ```powershell
   wsl --status
   # Должно показать версию WSL 2
   ```

3. **Режим Linux containers** (по умолчанию в Docker Desktop)
   - Правый клик на иконку Docker в трее
   - Убедиться что НЕ выбрано "Switch to Windows containers"

## Пошаговая установка

### Шаг 1: Установка Docker Desktop

1. Скачать и установить Docker Desktop
2. Перезагрузить компьютер
3. Запустить Docker Desktop
4. Дождаться пока Docker полностью запустится (иконка в трее станет зеленой)

### Шаг 2: Проверка Docker

```powershell
# Открыть PowerShell или CMD
cd C:\work\bot_api

# Проверить Docker
docker --version
docker ps

# Если есть ошибки - перезапустить Docker Desktop
```

### Шаг 3: Сборка Worker образа

```powershell
# Перейти в директорию worker
cd worker

# Собрать образ (займет 5-10 минут при первой сборке)
docker build -t bot-recorder-worker .

# Проверить что образ создан
docker images | findstr bot-recorder
```

### Шаг 4: Тестирование Worker

```powershell
# Проверить что все утилиты установлены
docker run --rm bot-recorder-worker python recorder.py --help
docker run --rm bot-recorder-worker which ffmpeg
docker run --rm bot-recorder-worker which Xvfb
docker run --rm bot-recorder-worker playwright --version
```

Ожидаемый вывод:
```
/usr/bin/ffmpeg
/usr/bin/Xvfb
Version 1.40.0
```

### Шаг 5: Запуск API

```powershell
# Вернуться в корень проекта
cd ..

# Запустить API сервер
python -m uvicorn app.main:app --reload
```

API будет доступен на http://localhost:8000

### Шаг 6: Тестирование полного flow

```powershell
# В другом окне PowerShell

# 1. Проверить health
curl http://localhost:8000/health

# 2. Создать тестовую встречу в Google Meet
# (открыть в браузере и скопировать ссылку)

# 3. Запустить запись
curl -X POST http://localhost:8000/record `
  -H "X-API-Key: your-secret-key" `
  -H "Content-Type: application/json" `
  -d '{\"url\":\"https://meet.google.com/etq-ansp-ruu"}'

# 4. Проверить статус
curl -H "X-API-Key: your-secret-key" http://localhost:8000/status/15547dd9-bd8f-490a-8ac7-53936fcd60d8
```

## Возможные проблемы и решения

### Проблема 1: "docker: command not found"

**Причина:** Docker Desktop не запущен или не в PATH

**Решение:**
1. Запустить Docker Desktop вручную
2. Подождать 1-2 минуты пока запустится
3. Перезапустить PowerShell

### Проблема 2: "Error response from daemon: ... access is denied"

**Причина:** Недостаточно прав или Docker не может получить доступ к диску

**Решение:**
1. Открыть Docker Desktop
2. Settings → Resources → File Sharing
3. Добавить диск C:\ (или диск где находится проект)
4. Apply & Restart

### Проблема 3: "The system cannot find the path specified" при монтировании volumes

**Причина:** Docker Desktop не настроен для доступа к диску

**Решение:**
Использовать абсолютный путь:
```powershell
docker run -v C:\work\bot_api\storage:/output bot-recorder-worker
```

### Проблема 4: Медленная сборка образа

**Причина:** Нормально для первого раза - Docker загружает базовый образ (~500MB) и устанавливает пакеты

**Решение:** Подождать 5-10 минут. Следующие сборки будут быстрее благодаря кэшу.

### Проблема 5: "standard_init_linux.go: ... exec format error"

**Причина:** Docker Desktop в режиме Windows containers вместо Linux

**Решение:**
1. Правый клик на Docker в трее
2. Выбрать "Switch to Linux containers"
3. Перезапустить Docker Desktop

## Отличия от Linux

### Производительность
- Docker на Windows работает через виртуализацию (WSL2)
- Немного медленнее чем native Linux (~5-10%)
- Для разработки это не критично

### Пути к файлам
- API использует Windows пути: `C:\work\bot_api\storage`
- Docker внутри видит Linux пути: `/storage`
- Конвертация происходит автоматически

### Line endings
- Windows использует CRLF (`\r\n`)
- Linux использует LF (`\n`)
- Git автоматически конвертирует для `.sh` файлов
- Если возникнут проблемы, использовать `dos2unix` внутри контейнера

## Проверка что всё работает

### CHECKPOINT 2: Docker Worker

```powershell
cd worker
docker build -t bot-recorder-worker .
docker run --rm bot-recorder-worker which ffmpeg
docker run --rm bot-recorder-worker which Xvfb
docker run --rm bot-recorder-worker python recorder.py --help
```

Если все команды выполняются без ошибок - ✅ CHECKPOINT 2 пройден!

### CHECKPOINT 3: Подключение к Google Meet

1. Создать тестовую встречу: https://meet.google.com/
2. Скопировать ссылку
3. Запустить тестовый контейнер:

```powershell
# Создать директорию для тестового вывода
mkdir -p storage\test-123

# Запустить worker (он попробует подключиться)
docker run --rm `
  -v ${PWD}\storage:/output `
  -e TASK_ID=test-123 `
  -e URL="https://meet.google.com/ozp-iqbv-efm" `
  -e BOT_NAME="Test Bot" `
  bot-recorder-work  er
```

docker run --rm `
  -v ${PWD}\storage:/output `
  -e TASK_ID=test-123 `
  -e URL="https://meet.google.com/hbb-ffvi-zby" `
  -e BOT_NAME="Test Bot" `
  bot-recorder-worker

4. Открыть встречу в браузере - должен появиться участник "Test Bot"

## Советы для Windows

1. **Используйте PowerShell** вместо CMD для лучшей поддержки команд
2. **Включите WSL2** для лучшей производительности Docker
3. **Добавьте storage/ в .gitignore** (уже сделано) - файлы записей могут быть большими
4. **Используйте Docker Desktop Dashboard** для мониторинга контейнеров

## Альтернатива: WSL2 напрямую

Если хотите еще лучшую производительность:

```powershell
# Установить WSL2 Ubuntu
wsl --install -d Ubuntu

# Войти в WSL2
wsl

# В WSL2 всё работает как на native Linux
cd /mnt/c/work/bot_api
python -m uvicorn app.main:app --reload
```

Но для разработки Docker Desktop достаточно!

## Следующие шаги

После успешного тестирования Docker worker:
- ✅ CHECKPOINT 1: Базовый API ✅
- 🔄 CHECKPOINT 2: Docker Worker (выполняем сейчас)
- ⏳ CHECKPOINT 3: Подключение к Google Meet
- ⏳ CHECKPOINT 4: Запись видео
- ⏳ CHECKPOINT 5: Полная интеграция
- ⏳ CHECKPOINT 6: Обработка ошибок

Готовы продолжить? 🚀
