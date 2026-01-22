#!/bin/bash
set -e

echo "=== Bot Recorder Worker Starting ==="
echo "Task ID: ${TASK_ID}"
echo "URL: ${URL}"
echo "Bot Name: ${BOT_NAME}"

# Create output directory if it doesn't exist
OUTPUT_DIR="/output/${TASK_ID}"
mkdir -p "${OUTPUT_DIR}"

# Note: No longer using Xvfb and FFmpeg x11grab
# Playwright records video directly in headless mode

# Get duration from environment variable or use default (3 hours = 10800 seconds)
DURATION=${MAX_DURATION:-10800}
echo "Recording duration: ${DURATION} seconds"

# Run the recorder script
echo "Starting Playwright recorder..."
python /app/recorder.py \
    --url "${URL}" \
    --bot-name "${BOT_NAME}" \
    --task-id "${TASK_ID}" \
    --duration "${DURATION}" \
    2>&1 | tee "${OUTPUT_DIR}/logs.txt"

RECORDER_EXIT=$?
echo "Recorder exited with code: ${RECORDER_EXIT}"

# Find the Playwright video file (usually named with UUID like video-1.webm or just video.webm)
PLAYWRIGHT_VIDEO=$(find "${OUTPUT_DIR}" -name "*.webm" -type f | head -n 1)

if [ -n "${PLAYWRIGHT_VIDEO}" ]; then
    echo "Found Playwright video: ${PLAYWRIGHT_VIDEO}"
    # Rename to raw.mkv for compatibility with existing pipeline
    mv "${PLAYWRIGHT_VIDEO}" "${OUTPUT_DIR}/raw.mkv"
    echo "Renamed to raw.mkv"
fi

# Check if recording was successful
if [ ${RECORDER_EXIT} -eq 0 ] && [ -f "${OUTPUT_DIR}/raw.mkv" ]; then
    echo "Processing video files..."

    # Convert to WebM
    echo "Converting to WebM..."
    if ffmpeg -i "${OUTPUT_DIR}/raw.mkv" \
        -ss 00:00:30 \
        -c:v libvpx-vp9 -crf 30 -b:v 0 \
        -c:a libopus \
        "${OUTPUT_DIR}/video.webm" \
        >> "${OUTPUT_DIR}/ffmpeg.log" 2>&1; then
        echo "WebM conversion successful"
    else
        echo "WebM conversion failed" >> "${OUTPUT_DIR}/logs.txt"
    fi

    # Extract audio to MP3
    echo "Extracting audio to MP3..."
    if ffmpeg -i "${OUTPUT_DIR}/raw.mkv" \
        -vn -acodec libmp3lame -q:a 2 \
        "${OUTPUT_DIR}/audio.mp3" \
        >> "${OUTPUT_DIR}/ffmpeg.log" 2>&1; then
        echo "Audio extraction successful"
    else
        echo "Audio extraction failed" >> "${OUTPUT_DIR}/logs.txt"
    fi

    # Create success marker
    echo "Recording completed successfully at $(date)" > "${OUTPUT_DIR}/done"
    echo "=== Recording Completed Successfully ==="
    exit 0
else
    # Create failure marker
    echo "Recording failed: Recorder exit code ${RECORDER_EXIT}" > "${OUTPUT_DIR}/failed"
    echo "=== Recording Failed ==="
    exit 1
fi
