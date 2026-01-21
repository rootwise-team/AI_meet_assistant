"""API route handlers"""
from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse
import re
from pathlib import Path
from typing import Dict
import uuid
from datetime import datetime
import logging

from app import config
from app.models import (
    RecordRequest, RecordResponse, StatusResponse,
    TaskStatus, ErrorResponse
)

logger = logging.getLogger(__name__)

router = APIRouter()

# In-memory task storage (will be replaced with proper storage later)
tasks: Dict[str, dict] = {}


def validate_meeting_url(url: str) -> str:
    """
    Validate and identify meeting platform

    Args:
        url: Meeting URL to validate

    Returns:
        Platform name (google_meet, zoom, telemost)

    Raises:
        HTTPException: If URL is invalid or unsupported
    """
    # Google Meet patterns
    google_meet_patterns = [
        r'https?://meet\.google\.com/[a-z]{3}-[a-z]{4}-[a-z]{3}',
        r'https?://meet\.google\.com/[a-zA-Z0-9-]+'
    ]

    # Zoom patterns
    zoom_patterns = [
        r'https?://.*zoom\.us/j/\d+',
        r'https?://.*zoom\.us/my/[a-zA-Z0-9]+'
    ]

    # Yandex Telemost patterns
    telemost_patterns = [
        r'https?://telemost\.yandex\.ru/j/\d+'
    ]

    for pattern in google_meet_patterns:
        if re.match(pattern, url):
            return "google_meet"

    for pattern in zoom_patterns:
        if re.match(pattern, url):
            return "zoom"

    for pattern in telemost_patterns:
        if re.match(pattern, url):
            return "telemost"

    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail="Invalid meeting URL. Supported platforms: Google Meet, Zoom, Yandex Telemost"
    )


@router.post("/record", response_model=RecordResponse, status_code=status.HTTP_201_CREATED, tags=["Recording"])
async def start_recording(request: RecordRequest):
    """
    Start recording a meeting

    Args:
        request: Recording request with meeting URL and optional bot name

    Returns:
        Task ID and initial status

    Raises:
        HTTPException: If URL is invalid, too many concurrent recordings, etc.
    """
    # Validate URL
    platform = validate_meeting_url(request.url)
    logger.info(f"Validated URL for platform: {platform}")

    # Check concurrent recording limit
    active_count = len([
        task for task in tasks.values()
        if task.get("status") in [TaskStatus.STARTING, TaskStatus.RECORDING]
    ])

    if active_count >= config.MAX_CONCURRENT_CONTAINERS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Maximum concurrent recordings limit reached ({config.MAX_CONCURRENT_CONTAINERS})"
        )

    # Generate task ID
    task_id = str(uuid.uuid4())

    # Create storage directory
    task_dir = config.STORAGE_PATH / task_id
    task_dir.mkdir(parents=True, exist_ok=True)
    logger.info(f"Created task directory: {task_dir}")

    # Store task information
    bot_name = request.bot_name or config.BOT_NAME
    tasks[task_id] = {
        "task_id": task_id,
        "url": request.url,
        "bot_name": bot_name,
        "platform": platform,
        "status": TaskStatus.STARTING,
        "started_at": datetime.utcnow(),
        "error": None
    }

    logger.info(f"Created task {task_id} for {platform} meeting")

    # TODO: Launch Docker container in next implementation phase

    return RecordResponse(
        task_id=task_id,
        status=TaskStatus.STARTING
    )


@router.get("/status/{task_id}", response_model=StatusResponse, tags=["Recording"])
async def get_task_status(task_id: str):
    """
    Get recording task status

    Args:
        task_id: Task identifier

    Returns:
        Task status information

    Raises:
        HTTPException: If task not found
    """
    if task_id not in tasks:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task {task_id} not found"
        )

    task = tasks[task_id]

    # Check for completion markers in storage
    task_dir = config.STORAGE_PATH / task_id
    if task_dir.exists():
        if (task_dir / "done").exists():
            task["status"] = TaskStatus.COMPLETED
        elif (task_dir / "failed").exists():
            task["status"] = TaskStatus.FAILED
            # Try to read error message
            error_file = task_dir / "failed"
            try:
                task["error"] = error_file.read_text().strip()
            except Exception:
                task["error"] = "Recording failed"

    return StatusResponse(
        task_id=task["task_id"],
        status=task["status"],
        started_at=task.get("started_at"),
        error=task.get("error")
    )


@router.get("/video/{task_id}", tags=["Download"])
async def download_video(task_id: str):
    """
    Download recorded video

    Args:
        task_id: Task identifier

    Returns:
        Video file (.webm)

    Raises:
        HTTPException: If task not found or video not ready
    """
    if task_id not in tasks:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task {task_id} not found"
        )

    video_path = config.STORAGE_PATH / task_id / "video.webm"

    if not video_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video file not found. Recording may still be in progress."
        )

    return FileResponse(
        path=str(video_path),
        media_type="video/webm",
        filename=f"recording_{task_id}.webm"
    )


@router.get("/audio/{task_id}", tags=["Download"])
async def download_audio(task_id: str):
    """
    Download extracted audio

    Args:
        task_id: Task identifier

    Returns:
        Audio file (.mp3)

    Raises:
        HTTPException: If task not found or audio not ready
    """
    if task_id not in tasks:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task {task_id} not found"
        )

    audio_path = config.STORAGE_PATH / task_id / "audio.mp3"

    if not audio_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Audio file not found. Recording may still be in progress."
        )

    return FileResponse(
        path=str(audio_path),
        media_type="audio/mpeg",
        filename=f"recording_{task_id}.mp3"
    )


@router.delete("/task/{task_id}", tags=["Recording"])
async def stop_recording(task_id: str):
    """
    Stop an active recording

    Args:
        task_id: Task identifier

    Returns:
        Success message

    Raises:
        HTTPException: If task not found
    """
    if task_id not in tasks:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task {task_id} not found"
        )

    task = tasks[task_id]

    # TODO: Stop Docker container in next implementation phase

    # Mark task as failed
    task["status"] = TaskStatus.FAILED
    task["error"] = "Manually stopped"

    logger.info(f"Task {task_id} stopped by user")

    return {"message": f"Task {task_id} stopped"}
