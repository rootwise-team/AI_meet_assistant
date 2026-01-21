#!/bin/bash
set -e

echo "=== Bot Recorder Worker Starting ==="
echo "Task ID: ${TASK_ID}"
echo "URL: ${URL}"
echo "Bot Name: ${BOT_NAME}"

# Create output directory if it doesn't exist
OUTPUT_DIR="/output/${TASK_ID}"
mkdir -p "${OUTPUT_DIR}"

# Start virtual display
echo "Starting Xvfb..."
Xvfb :99 -screen 0 1280x720x24 &
XVFB_PID=$!
sleep 2

# Start FFmpeg recording in background
echo "Starting FFmpeg recording..."
ffmpeg -f x11grab -video_size 1280x720 -framerate 25 -i :99 \
    -codec:v libx264 -preset ultrafast -crf 23 \
    "${OUTPUT_DIR}/raw.mkv" \
    > "${OUTPUT_DIR}/ffmpeg.log" 2>&1 &
FFMPEG_PID=$!

echo "FFmpeg started with PID: ${FFMPEG_PID}"
sleep 2

# Run the recorder script
echo "Starting Playwright recorder..."
python /app/recorder.py \
    --url "${URL}" \
    --bot-name "${BOT_NAME}" \
    --task-id "${TASK_ID}" \
    2>&1 | tee "${OUTPUT_DIR}/logs.txt"

RECORDER_EXIT=$?
echo "Recorder exited with code: ${RECORDER_EXIT}"

# Stop FFmpeg gracefully
echo "Stopping FFmpeg..."
kill -INT ${FFMPEG_PID} 2>/dev/null || true
wait ${FFMPEG_PID} 2>/dev/null || true

# Stop Xvfb
echo "Stopping Xvfb..."
kill ${XVFB_PID} 2>/dev/null || true

# Check if recording was successful
if [ ${RECORDER_EXIT} -eq 0 ] && [ -f "${OUTPUT_DIR}/raw.mkv" ]; then
    echo "Processing video files..."

    # Convert to WebM
    echo "Converting to WebM..."
    if ffmpeg -i "${OUTPUT_DIR}/raw.mkv" \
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
