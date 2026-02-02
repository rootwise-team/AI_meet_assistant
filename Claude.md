# Проблема с записью аудио в bot-recorder

## Текущая ситуация

Бот успешно записывает **видео** встреч, но **аудио не записывается**. Видеофайлы создаются корректно, но в них отсутствует аудио-дорожка.

## Почему аудио не работает

### 1. Playwright's `record_video_dir` не записывает аудио

Встроенная функция записи видео Playwright (`record_video_dir`) записывает **только видеопоток без звука**. Это документированное ограничение Playwright.

**Код в recorder.py (строки 94-95):**
```python
record_video_dir=f'/output/{self.task_id}',
record_video_size={'width': 1280, 'height': 720},
```

Этот подход создает `.webm` файлы **без аудио-дорожки**.

### 2. Headless режим не создает аудио-поток

Браузер запускается с `headless=True` (строка 76 в recorder.py):
```python
self.browser = await playwright.chromium.launch(
    headless=True,
    ...
)
```

В headless режиме Chrome **не создает аудио-поток**, который можно было бы захватить внешними средствами (FFmpeg, PulseAudio).

### 3. Fake media devices не передают реальный звук

Флаги запуска браузера (строки 80-81):
```python
'--use-fake-ui-for-media-stream',
'--use-fake-device-for-media-stream',
```

Создают **виртуальные** микрофон и камеру, которые не передают реальный аудио-поток из встречи в систему.

### 4. FFmpeg пытается извлечь несуществующее аудио

В `entrypoint.sh` (строки 59-67) есть попытка извлечь MP3:
```bash
ffmpeg -i "${OUTPUT_DIR}/raw.mkv" \
    -vn -acodec libmp3lame -q:a 2 \
    "${OUTPUT_DIR}/audio.mp3"
```

Но так как в `raw.mkv` **нет аудио-дорожки**, команда завершается с ошибкой:
```
Output file #0 does not contain any stream
```

Эта ошибка записывается в лог как "Audio extraction failed".

## Почему headless=False ломает программу

При попытке использовать `headless=False` (чтобы браузер рендерился на виртуальный дисплей Xvfb и можно было захватить аудио), **программа валится с ошибкой**.

Возможные причины:
- Конфликт: Xvfb не запускается (его убрали из entrypoint.sh)
- Playwright-stealth может быть несовместим с headless=False
- Отсутствие необходимых графических библиотек в контейнере

---

## ✅ НАЙДЕННОЕ РЕШЕНИЕ: Анализ meetingbot-zoom

### Как они решили проблему с аудио

Проект **meetingbot-zoom** успешно записывает аудио используя **Selenium + Xvfb + PulseAudio + FFmpeg**. Вот ключевые отличия:

#### 1. **Используют Selenium вместо Playwright**

**Файл:** `meetingbot-zoom/src/bot.py`

```python
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

# Инициализация драйвера
service = Service('/usr/local/bin/chromedriver')
self.driver = webdriver.Chrome(service=service, options=chrome_options)
```

**Почему это важно:** Selenium более стабильно работает с headless=False и Xvfb.

#### 2. **Условный headless режим (строки 62-71)**

```python
# ВАЖНО: если запись включена, НЕ используем headless
# Chrome должен рендериться на Xvfb display для записи ffmpeg
if HEADLESS and not ENABLE_RECORDING:
    chrome_options.add_argument("--headless=new")
    print("   Режим: headless (без GUI)")
else:
    if ENABLE_RECORDING:
        print("   Режим: с GUI на Xvfb (для записи)")
    else:
        print("   Режим: с отображением браузера")
```

**Ключевой момент:** При включенной записи (`ENABLE_RECORDING=true`) браузер запускается **БЕЗ headless** и рендерится на Xvfb display.

#### 3. **Настройки Chrome для работы с аудио (строки 79-82)**

```python
# Аудио опции для PulseAudio
chrome_options.add_argument("--enable-audio-service-sandbox=false")
chrome_options.add_argument("--autoplay-policy=no-user-gesture-required")
```

**НЕТ флагов:**
- ❌ `--mute-audio` (который у нас заглушает звук!)
- ❌ `--disable-features=AudioServiceOutOfProcess`

#### 4. **Захват аудио через PulseAudio (recorder.py:34-45)**

```python
cmd = [
    "ffmpeg",
    "-f", "pulse",  # ← Захват через PulseAudio!
    "-i", "virtual_speaker.monitor",  # ← Виртуальное устройство
    "-codec:a", "libmp3lame",
    "-b:a", "128k",
    "-ac", "1",  # Моно (достаточно для речи)
    "-ar", "16000",  # 16kHz для Whisper
    "-flush_packets", "1",  # Сразу писать без буферизации
    "-y",
    str(self.temp_path)
]
```

**Ключевое отличие:** FFmpeg захватывает аудио **напрямую из PulseAudio**, а не пытается извлечь из видеофайла.

#### 5. **Настройка виртуального PulseAudio устройства**

Они используют `virtual_speaker.monitor` - это виртуальное аудио-устройство PulseAudio, которое захватывает весь звук из браузера.

#### 6. **Xvfb запускается в entrypoint**

У них есть запуск Xvfb перед запуском браузера (а у нас в entrypoint.sh это закомментировано).

---

## Рабочее решение для bot-recorder

### Вариант 1: Полный переход на Selenium + Xvfb + PulseAudio (РЕКОМЕНДУЕТСЯ)

**Что нужно сделать:**

1. **Заменить Playwright на Selenium в recorder.py**
   - Установить `selenium` и `webdriver-manager`
   - Переписать логику присоединения к встрече

2. **Вернуть Xvfb в entrypoint.sh**
   ```bash
   # Start virtual display
   Xvfb :99 -screen 0 1280x720x24 &
   XVFB_PID=$!
   sleep 2
   ```

3. **Настроить PulseAudio виртуальное устройство**
   ```bash
   # Start PulseAudio
   pulseaudio --start --exit-idle-time=-1

   # Create virtual sink
   pactl load-module module-null-sink sink_name=virtual_speaker
   pactl set-default-sink virtual_speaker
   ```

4. **Запустить FFmpeg для захвата аудио параллельно**
   ```bash
   # Start FFmpeg audio recording
   ffmpeg -f pulse -i virtual_speaker.monitor \
       -codec:a libmp3lame -b:a 128k -ac 1 -ar 16000 \
       "${OUTPUT_DIR}/audio.mp3" &
   FFMPEG_AUDIO_PID=$!
   ```

5. **Изменить настройки Chrome в recorder.py**
   ```python
   # Убрать эти флаги:
   # '--mute-audio',
   # '--disable-features=AudioServiceOutOfProcess',

   # Добавить:
   '--enable-audio-service-sandbox=false',
   '--autoplay-policy=no-user-gesture-required',

   # И главное - headless=False когда ENABLE_RECORDING=true
   ```

6. **Запись видео через FFmpeg x11grab**
   ```bash
   ffmpeg -f x11grab -video_size 1280x720 -framerate 25 -i :99 \
       -codec:v libx264 -preset ultrafast -crf 23 \
       "${OUTPUT_DIR}/video.mkv" &
   FFMPEG_VIDEO_PID=$!
   ```

7. **Объединить видео и аудио после записи**
   ```bash
   ffmpeg -i video.mkv -i audio.mp3 \
       -c:v copy -c:a aac \
       final.mp4
   ```

**Плюсы:**
- ✅ Полноценная запись видео + аудио
- ✅ Проверенное решение (работает в meetingbot-zoom)
- ✅ Stable - Selenium надежнее в non-headless режиме

**Минусы:**
- ⚠️ Требует переписывания recorder.py
- ⚠️ headless=False может иметь проблемы (нужно тестировать)

---

### Вариант 2: Гибридный подход (Playwright для видео + FFmpeg для аудио)

**Что нужно сделать:**

1. Оставить Playwright `record_video_dir` для видео (как сейчас)
2. Добавить параллельный захват аудио через PulseAudio
3. Объединить video.webm (без аудио) + audio.mp3 в финальный файл

**Проблема:** В headless режиме Chrome не создает аудио-поток даже для PulseAudio.

**Вывод:** Этот вариант **не сработает** без headless=False.

---

### Вариант 3: Записывать только видео (ТЕКУЩЕЕ СОСТОЯНИЕ)

**Что сделать:**
- Убрать попытку извлечения MP3 из entrypoint.sh
- Обновить документацию, что записывается только видео
- Убрать `-c:a libopus` из конвертации в WebM

**Плюсы:**
- ✅ Работает стабильно
- ✅ Не требует переработки

**Минусы:**
- ❌ Нет аудио

---

## Рекомендация

**Оптимальное решение:** **Вариант 1** - полный переход на архитектуру meetingbot-zoom:

1. Selenium вместо Playwright
2. headless=False с Xvfb
3. PulseAudio для захвата аудио
4. FFmpeg для видео (x11grab) и аудио (pulse)

Это требует переработки, но даст **полноценную запись с аудио**, как в meetingbot-zoom.

---

## Ключевые файлы из meetingbot-zoom для изучения

1. **bot.py** - настройка Selenium, Chrome options, условный headless
2. **recorder.py** - класс AudioRecorder с FFmpeg + PulseAudio
3. **Dockerfile** - установка зависимостей (Selenium, chromedriver, PulseAudio)
4. **entrypoint.sh** (если есть) - запуск Xvfb и PulseAudio

---

## Технические детали решения из meetingbot-zoom

### Chrome Flags для аудио:
```python
chrome_options.add_argument("--enable-audio-service-sandbox=false")
chrome_options.add_argument("--autoplay-policy=no-user-gesture-required")
chrome_options.add_argument("--use-fake-ui-for-media-stream")
chrome_options.add_argument("--use-fake-device-for-media-stream")

# НЕТ этих флагов:
# "--mute-audio"  ← Это заглушает весь звук!
# "--disable-features=AudioServiceOutOfProcess"
```

### PulseAudio команды:
```bash
# Запуск PulseAudio
pulseaudio --start --exit-idle-time=-1

# Создание виртуального устройства
pactl load-module module-null-sink sink_name=virtual_speaker
pactl set-default-sink virtual_speaker

# Проверка что устройство создано
pactl list short sinks
```

### FFmpeg команда для захвата аудио:
```bash
ffmpeg -f pulse -i virtual_speaker.monitor \
    -codec:a libmp3lame -b:a 128k -ac 1 -ar 16000 \
    -flush_packets 1 -y audio.mp3
```

---

## Итог

**Проблема:** Playwright в headless режиме не создает аудио-поток, `record_video_dir` не записывает звук.

**Решение:** Использовать подход из meetingbot-zoom:
- Selenium (или Playwright в headless=False)
- Xvfb для виртуального дисплея
- PulseAudio для захвата аудио
- FFmpeg для записи видео и аудио отдельно
- Объединение в финальный файл

**Статус:** Требует переработки, но гарантированно даст аудио.
