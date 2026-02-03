"""Configuration for Bot Recorder API"""
import os
from pathlib import Path

# API Configuration
API_KEY = os.getenv("API_KEY", "your-secret-key")

# Bot Configuration
BOT_NAME = os.getenv("BOT_NAME", "AI Assistant")

# System Limits
MAX_CONCURRENT_CONTAINERS = int(os.getenv("MAX_CONCURRENT_CONTAINERS", "5"))
DATA_RETENTION_DAYS = int(os.getenv("DATA_RETENTION_DAYS", "7"))

# Timeouts (in seconds)
JOIN_TIMEOUT = int(os.getenv("JOIN_TIMEOUT", "600"))  # 10 minutes
MAX_DURATION = int(os.getenv("MAX_DURATION", "10800"))  # 3 hours

# Recording Configuration
RESOLUTION = os.getenv("RESOLUTION", "1280x720")

# Storage Configuration
STORAGE_PATH = Path(os.getenv("STORAGE_PATH", "./storage"))
STORAGE_PATH.mkdir(exist_ok=True, parents=True)

# Host storage path for Docker bind mounts (when running API in container)
# This should be the path on the HOST machine, not inside the API container
HOST_STORAGE_PATH = os.getenv("HOST_STORAGE_PATH", str(STORAGE_PATH.absolute()))

DEEPGRAM_KEY = os.getenv("DEEPGRAM_KEY", "1123")

# Together AI Configuration
TOGETHER_API_KEY = os.getenv("TOGETHER_API_KEY", "")

# Docker Configuration
DOCKER_IMAGE_NAME = "bot-recorder-worker"
DOCKER_MEMORY_LIMIT = "1g"
DOCKER_CPU_LIMIT = 1.0
