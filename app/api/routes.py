"""API route handlers"""
from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse
import re
from pathlib import Path
from typing import Dict
import uuid
from datetime import datetime
import logging
import docker
from docker.errors import DockerException

from app import config
from app.models import (
    RecordRequest, RecordResponse, StatusResponse,
    TaskStatus, ErrorResponse, SummaryRequest, SummaryResponse,
    AskRequest, AskResponse, ActionItemsRequest, ActionItemsResponse,
    SentimentRequest, SentimentResponse
)
from app.together_ai import get_together_client

logger = logging.getLogger(__name__)

# Initialize Docker client
try:
    docker_client = docker.from_env()
except DockerException as e:
    logger.error(f"Failed to initialize Docker client: {e}")
    docker_client = None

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
        r'https?://telemost\.yandex\.ru/j/\d+',
        r'https?://telemost\.360\.yandex\.ru/j/\d+'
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

    # Launch Docker container
    if docker_client:
        try:
            environment = {
                "TASK_ID": task_id,
                "URL": request.url,
                "BOT_NAME": bot_name,
                "MAX_DURATION": str(config.MAX_DURATION),
            }

            # Add Deepgram API key if configured
            logger.info(f"DEEPGRAM_KEY from config: '{config.DEEPGRAM_KEY[:10]}...' (length: {len(config.DEEPGRAM_KEY)})")
            if config.DEEPGRAM_KEY and config.DEEPGRAM_KEY != "1123":
                environment["DEEPGRAM_KEY"] = config.DEEPGRAM_KEY
                logger.info("DEEPGRAM_KEY added to worker environment")
            else:
                logger.warning("DEEPGRAM_KEY NOT added to worker (default or empty)")

            # Add Together API key if configured
            if config.TOGETHER_API_KEY:
                environment["TOGETHER_API_KEY"] = config.TOGETHER_API_KEY

            container = docker_client.containers.run(
                config.DOCKER_IMAGE_NAME,
                detach=True,
                remove=True,
                name=f"bot-recorder-{task_id}",
                environment=environment,
                volumes={
                    str(config.STORAGE_PATH.absolute()): {"bind": "/output", "mode": "rw"}
                },
                mem_limit=config.DOCKER_MEMORY_LIMIT,
                cpu_quota=int(config.DOCKER_CPU_LIMIT * 100000),
                shm_size="2g",
            )

            tasks[task_id]["container_id"] = container.id
            tasks[task_id]["status"] = TaskStatus.RECORDING
            logger.info(f"Started container {container.id} for task {task_id}")

        except DockerException as e:
            logger.error(f"Failed to start container for task {task_id}: {e}")
            tasks[task_id]["status"] = TaskStatus.FAILED
            tasks[task_id]["error"] = f"Failed to start recording: {str(e)}"
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to start recording: {str(e)}"
            )
    else:
        logger.warning("Docker client not available - task created but not started")

    return RecordResponse(
        task_id=task_id,
        status=tasks[task_id]["status"]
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

    # Stop Docker container if running
    if docker_client and "container_id" in task:
        try:
            container = docker_client.containers.get(task["container_id"])
            container.stop(timeout=10)
            logger.info(f"Stopped container {task['container_id']} for task {task_id}")
        except DockerException as e:
            logger.error(f"Failed to stop container for task {task_id}: {e}")

    # Mark task as failed
    task["status"] = TaskStatus.FAILED
    task["error"] = "Manually stopped"

    logger.info(f"Task {task_id} stopped by user")

    return {"message": f"Task {task_id} stopped"}


@router.post("/summary", response_model=SummaryResponse, tags=["AI"])
async def generate_summary(request: SummaryRequest):
    """
    Generate AI summary from transcription using Together AI
    
    Args:
        request: Summary request with task_id, model, and language
    
    Returns:
        Generated summary text
    
    Raises:
        HTTPException: If transcription missing or Together AI unavailable
    """
    # Check if Together AI is available
    together_client = get_together_client()
    if not together_client.is_available():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Together AI service is not available. Please configure TOGETHER_API_KEY."
        )
    
    # Read transcription file
    transcription_path = config.STORAGE_PATH / request.task_id / "transcription.txt"
    if not transcription_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcription file not found. The recording may not have been transcribed yet."
        )
    
    try:
        transcription_text = transcription_path.read_text(encoding='utf-8')
        
        if not transcription_text.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Transcription file is empty"
            )
        
        logger.info(f"Generating summary for task {request.task_id}...")
        
        # Generate summary using Together AI
        summary = together_client.generate_summary(
            transcription_text=transcription_text,
            model=request.model,
            language=request.language
        )
        
        if summary is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to generate summary"
            )
        
        return SummaryResponse(
            task_id=request.task_id,
            summary=summary,
            model=request.model
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating summary: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error generating summary: {str(e)}"
        )


@router.post("/ask", response_model=AskResponse, tags=["AI"])
async def ask_question(request: AskRequest):
    """
    Ask a question about transcription using Together AI
    
    Args:
        request: Ask request with task_id, question, model, and language
    
    Returns:
        AI-generated answer
    
    Raises:
        HTTPException: If transcription missing or Together AI unavailable
    """
    # Check if Together AI is available
    together_client = get_together_client()
    if not together_client.is_available():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Together AI service is not available. Please configure TOGETHER_API_KEY."
        )
    
    # Read transcription file
    transcription_path = config.STORAGE_PATH / request.task_id / "transcription.txt"
    if not transcription_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcription file not found. The recording may not have been transcribed yet."
        )
    
    try:
        transcription_text = transcription_path.read_text(encoding='utf-8')
        
        if not transcription_text.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Transcription file is empty"
            )
        
        logger.info(f"Answering question for task {request.task_id}: {request.question[:50]}...")
        
        # Generate answer using Together AI
        answer = together_client.ask_question(
            transcription_text=transcription_text,
            question=request.question,
            model=request.model,
            language=request.language
        )
        
        if answer is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to generate answer"
            )
        
        return AskResponse(
            task_id=request.task_id,
            question=request.question,
            answer=answer,
            model=request.model
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error answering question: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error answering question: {str(e)}"
        )


@router.post("/action-items", response_model=ActionItemsResponse, tags=["AI"])
async def extract_action_items(request: ActionItemsRequest):
    """
    Extract action items from transcription using Together AI
    
    Args:
        request: ActionItems request with task_id, model, and language
    
    Returns:
        Extracted action items
    
    Raises:
        HTTPException: If transcription missing or Together AI unavailable
    """
    # Check if Together AI is available
    together_client = get_together_client()
    if not together_client.is_available():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Together AI service is not available. Please configure TOGETHER_API_KEY."
        )
    
    # Read transcription file
    transcription_path = config.STORAGE_PATH / request.task_id / "transcription.txt"
    if not transcription_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcription file not found. The recording may not have been transcribed yet."
        )
    
    try:
        transcription_text = transcription_path.read_text(encoding='utf-8')
        
        if not transcription_text.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Transcription file is empty"
            )
        
        logger.info(f"Extracting action items for task {request.task_id}...")
        
        # Extract action items using Together AI
        action_items = together_client.extract_action_items(
            transcription_text=transcription_text,
            model=request.model,
            language=request.language
        )
        
        if action_items is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to extract action items"
            )
        
        return ActionItemsResponse(
            task_id=request.task_id,
            action_items=action_items,
            model=request.model
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error extracting action items: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error extracting action items: {str(e)}"
        )


@router.post("/sentiment", response_model=SentimentResponse, tags=["AI"])
async def analyze_sentiment(request: SentimentRequest):
    """
    Analyze sentiment of transcription using Together AI
    
    Args:
        request: Sentiment request with task_id, model, and language
    
    Returns:
        Sentiment analysis
    
    Raises:
        HTTPException: If transcription missing or Together AI unavailable
    """
    # Check if Together AI is available
    together_client = get_together_client()
    if not together_client.is_available():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Together AI service is not available. Please configure TOGETHER_API_KEY."
        )
    
    # Read transcription file
    transcription_path = config.STORAGE_PATH / request.task_id / "transcription.txt"
    if not transcription_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcription file not found. The recording may not have been transcribed yet."
        )
    
    try:
        transcription_text = transcription_path.read_text(encoding='utf-8')
        
        if not transcription_text.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Transcription file is empty"
            )
        
        logger.info(f"Analyzing sentiment for task {request.task_id}...")
        
        # Analyze sentiment using Together AI
        sentiment = together_client.analyze_sentiment(
            transcription_text=transcription_text,
            model=request.model,
            language=request.language
        )
        
        if sentiment is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to analyze sentiment"
            )
        
        return SentimentResponse(
            task_id=request.task_id,
            sentiment=sentiment,
            model=request.model
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error analyzing sentiment: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error analyzing sentiment: {str(e)}"
        )
