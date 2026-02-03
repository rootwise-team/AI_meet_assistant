#!/bin/bash
set -e

echo "=== Bot Recorder Worker Starting ==="
echo "Task ID: ${TASK_ID}"
echo "URL: ${URL}"
echo "Bot Name: ${BOT_NAME}"

# Create output directory
OUTPUT_DIR="/output/${TASK_ID}"
mkdir -p "${OUTPUT_DIR}"

# Get duration from environment variable or use default (3 hours = 10800 seconds)
DURATION=${MAX_DURATION:-10800}
echo "Recording duration: ${DURATION} seconds"

# Cleanup function
cleanup() {
    echo "=== Cleaning up processes ==="

    # Stop FFmpeg processes gracefully
    if [ -n "${FFMPEG_AUDIO_PID}" ] && kill -0 ${FFMPEG_AUDIO_PID} 2>/dev/null; then
        echo "Stopping FFmpeg audio (PID: ${FFMPEG_AUDIO_PID})..."
        kill -INT ${FFMPEG_AUDIO_PID} 2>/dev/null && sleep 2
        kill -TERM ${FFMPEG_AUDIO_PID} 2>/dev/null && sleep 1
        kill -KILL ${FFMPEG_AUDIO_PID} 2>/dev/null 2>/dev/null || true
    fi

    if [ -n "${FFMPEG_VIDEO_PID}" ] && kill -0 ${FFMPEG_VIDEO_PID} 2>/dev/null; then
        echo "Stopping FFmpeg video (PID: ${FFMPEG_VIDEO_PID})..."
        kill -INT ${FFMPEG_VIDEO_PID} 2>/dev/null && sleep 2
        kill -TERM ${FFMPEG_VIDEO_PID} 2>/dev/null && sleep 1
        kill -KILL ${FFMPEG_VIDEO_PID} 2>/dev/null 2>/dev/null || true
    fi

    # Stop Xvfb
    if [ -n "${XVFB_PID}" ] && kill -0 ${XVFB_PID} 2>/dev/null; then
        echo "Stopping Xvfb (PID: ${XVFB_PID})..."
        kill -TERM ${XVFB_PID} 2>/dev/null && sleep 1
        kill -KILL ${XVFB_PID} 2>/dev/null 2>/dev/null || true
    fi

    # Stop PulseAudio
    echo "Stopping PulseAudio..."
    pulseaudio --kill 2>/dev/null || true
}

# Set up trap for cleanup (only INT and TERM, not EXIT to avoid killing recorder.py)
trap cleanup INT TERM

# 1. Start Xvfb virtual display
echo "Starting Xvfb..."
Xvfb :99 -screen 0 1280x720x24 +extension RANDR &
XVFB_PID=$!
export DISPLAY=:99
sleep 3
echo "Xvfb started with PID ${XVFB_PID}"

# 2. Start PulseAudio
echo "Starting PulseAudio..."
pulseaudio --start --exit-idle-time=-1 --log-target=file:"${OUTPUT_DIR}/pulseaudio.log" --log-level=debug
sleep 2

# Create virtual audio sink
echo "Creating virtual audio device..."
pactl load-module module-null-sink sink_name=virtual_speaker sink_properties=device.description="Virtual_Speaker"
pactl set-default-sink virtual_speaker

# Verify audio device created
echo "Audio devices:"
pactl list short sinks | tee "${OUTPUT_DIR}/audio_devices.log"

# 3. Run the Selenium recorder first (so browser starts rendering)
echo "Starting Selenium recorder..."
python -u /app/recorder.py \
    --url "${URL}" \
    --bot-name "${BOT_NAME}" \
    --task-id "${TASK_ID}" \
    --duration "${DURATION}" \
    >> "${OUTPUT_DIR}/recorder.log" 2>&1 &
RECORDER_PID=$!
echo "Recorder started with PID ${RECORDER_PID}"

# Give browser time to start
echo "Waiting for browser to initialize..."
sleep 5

# 4. Wait for bot to join meeting (signal file created by recorder.py)
echo "Waiting for bot to join meeting..."
JOINED_SIGNAL="${OUTPUT_DIR}/joined"
for i in {1..60}; do
    if [ -f "${JOINED_SIGNAL}" ]; then
        echo "Bot joined meeting! Starting recording..."
        break
    fi
    # Also check if recorder already failed
    if ! kill -0 ${RECORDER_PID} 2>/dev/null; then
        echo "Recorder process ended before joining"
        break
    fi
    sleep 1
    if [ $i -eq 60 ]; then
        echo "Warning: Bot did not join after 60 seconds, starting recording anyway"
    fi
done

# Small delay after join to ensure meeting is fully loaded
sleep 3

# 5. Start FFmpeg video recording
echo "Starting FFmpeg video capture..."

ffmpeg -f x11grab -video_size 1280x720 -framerate 25 -i :99.0 \
    -codec:v libx264 -preset ultrafast -crf 23 -y \
    -pix_fmt yuv420p \
    -thread_queue_size 512 \
    "${OUTPUT_DIR}/video.mkv" \
    >> "${OUTPUT_DIR}/ffmpeg_video.log" 2>&1 &
FFMPEG_VIDEO_PID=$!
echo "FFmpeg video capture started with PID ${FFMPEG_VIDEO_PID}"

# Small delay to ensure video capture is running
sleep 2

# 5. Start FFmpeg audio recording
echo "Starting FFmpeg audio capture..."
ffmpeg -f pulse -i virtual_speaker.monitor \
    -codec:a libmp3lame -b:a 128k -ac 2 -ar 44100 \
    -y \
    "${OUTPUT_DIR}/audio.mp3" \
    >> "${OUTPUT_DIR}/ffmpeg_audio.log" 2>&1 &
FFMPEG_AUDIO_PID=$!
echo "FFmpeg audio capture started with PID ${FFMPEG_AUDIO_PID}"

# 6. Monitor the recorder process and stop everything when it ends
echo "Monitoring recorder process..."
set +e
wait ${RECORDER_PID}
RECORDER_EXIT=$?
set -e
echo "Recorder exited with code: ${RECORDER_EXIT}"

# 7. Stop FFmpeg processes manually
cleanup

# 8. Give FFmpeg time to finish writing last frames
echo "Waiting for FFmpeg to finish writing..."
sleep 3

# 9. Check if recording was successful
# Accept exit code 0 (normal) if video file exists
if [ ${RECORDER_EXIT} -eq 0 ] && [ -f "${OUTPUT_DIR}/video.mkv" ] && [ -s "${OUTPUT_DIR}/video.mkv" ]; then
    echo "Processing recorded files..."

    # Check if files are valid and not empty
    if [ -s "${OUTPUT_DIR}/audio.mp3" ] && [ -s "${OUTPUT_DIR}/video.mkv" ]; then
        # 10. Merge audio and video
        echo "Merging audio and video..."
        ffmpeg -i "${OUTPUT_DIR}/video.mkv" -i "${OUTPUT_DIR}/audio.mp3" \
            -c:v copy -c:a aac -y \
            "${OUTPUT_DIR}/final.mp4" \
            >> "${OUTPUT_DIR}/ffmpeg_merge.log" 2>&1

        if [ -f "${OUTPUT_DIR}/final.mp4" ]; then
            echo "Merge successful"

            # Get recording duration
            DURATION_SEC=$(ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "${OUTPUT_DIR}/final.mp4" 2>/dev/null | cut -d. -f1 || echo "0")
            echo "Actual recording duration: ${DURATION_SEC} seconds"

            # 11. Transcribe audio if DEEPGRAM_KEY is set
            if [ -n "${DEEPGRAM_KEY}" ] && [ -s "${OUTPUT_DIR}/audio.mp3" ]; then
                echo "=== Starting transcription ==="
                echo "DEEPGRAM_KEY: ${DEEPGRAM_KEY:0:10}... (length: ${#DEEPGRAM_KEY})"
                echo "Audio file size: $(stat -f%z "${OUTPUT_DIR}/audio.mp3" 2>/dev/null || stat -c%s "${OUTPUT_DIR}/audio.mp3" 2>/dev/null)"

                python -u /app/transcription.py \
                    --api-key "${DEEPGRAM_KEY}" \
                    --audio "${OUTPUT_DIR}/audio.mp3" \
                    --output "${OUTPUT_DIR}" \
                    >> "${OUTPUT_DIR}/transcription.log" 2>&1

                TRANSCRIPTION_EXIT=$?
                echo "Transcription exited with code: ${TRANSCRIPTION_EXIT}"

                if [ -f "${OUTPUT_DIR}/transcription.txt" ]; then
                    echo "Transcription completed successfully"
                    echo "Transcription file size: $(stat -f%z "${OUTPUT_DIR}/transcription.txt" 2>/dev/null || stat -c%s "${OUTPUT_DIR}/transcription.txt" 2>/dev/null)"

                    # 11.1 Generate summary if TOGETHER_API_KEY is set
                    if [ -n "${TOGETHER_API_KEY}" ]; then
                        echo "=== Starting summary generation ==="
                        python -u /app/together_ai.py \
                            --api-key "${TOGETHER_API_KEY}" \
                            --transcription "${OUTPUT_DIR}/transcription.txt" \
                            --output "${OUTPUT_DIR}" \
                            >> "${OUTPUT_DIR}/summary.log" 2>&1

                        SUMMARY_EXIT=$?
                        echo "Summary generation exited with code: ${SUMMARY_EXIT}"

                        if [ -f "${OUTPUT_DIR}/summary.txt" ]; then
                            echo "Summary generated successfully"
                        else
                            echo "Summary generation failed (check summary.log)"
                        fi
                    else
                        echo "Skipping summary generation (TOGETHER_API_KEY not set)"
                    fi
                else
                    echo "Transcription failed (check transcription.log)"
                fi
            else
                echo "Skipping transcription (DEEPGRAM_KEY not set or no audio)"
                echo "DEEPGRAM_KEY set: $([ -n "${DEEPGRAM_KEY}" ] && echo 'yes' || echo 'no')"
                echo "Audio file exists and not empty: $([ -s "${OUTPUT_DIR}/audio.mp3" ] && echo 'yes' || echo 'no')"
            fi

            # 12. Create WebM version if recording is not too long
            if [ ${DURATION_SEC} -lt 7200 ]; then  # Less than 2 hours
                echo "Creating WebM version..."
                ffmpeg -i "${OUTPUT_DIR}/final.mp4" \
                    -c:v libvpx-vp9 -crf 30 -b:v 0 \
                    -c:a libopus -y \
                    "${OUTPUT_DIR}/video.webm" \
                    >> "${OUTPUT_DIR}/ffmpeg_webm.log" 2>&1
            fi
        fi
    else
        echo "Warning: Audio or video file missing or empty, using video only"
        # Just copy video as final output
        cp "${OUTPUT_DIR}/video.mkv" "${OUTPUT_DIR}/final.mp4" 2>/dev/null || true
    fi

    # Create success marker
    echo "Recording completed successfully at $(date)" > "${OUTPUT_DIR}/done"
    echo "Recorder exit code: ${RECORDER_EXIT}" >> "${OUTPUT_DIR}/done"
    echo "=== Recording Completed Successfully ==="
    exit 0
else
    # Create failure marker
    echo "Recording failed: Recorder exit code ${RECORDER_EXIT}" > "${OUTPUT_DIR}/failed"
    echo "=== Recording Failed ==="
    exit 1
fi
