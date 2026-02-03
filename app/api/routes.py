"""API route handlers"""
from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse
import re
from pathlib import Path
from typing import Dict
import uuid
from datetime import datetime
import logging
import shutil
import docker
from docker.errors import DockerException

from app import config
from app.models import (
    RecordRequest, RecordResponse, StatusResponse,
    TaskStatus, ErrorResponse, SummaryRequest, SummaryResponse,
    AskRequest, AskResponse, ActionItemsRequest, ActionItemsResponse,
    SentimentRequest, SentimentResponse, ProtocolMetadata, ProtocolListResponse,
    TranscriptionResponse
)
import json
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


def save_protocol_metadata(task_id: str, data: dict) -> None:
    """Save protocol metadata to JSON file"""
    metadata_path = config.STORAGE_PATH / task_id / "metadata.json"
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    with open(metadata_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)


def load_protocol_metadata(task_id: str) -> dict | None:
    """Load protocol metadata from JSON file"""
    metadata_path = config.STORAGE_PATH / task_id / "metadata.json"
    if metadata_path.exists():
        with open(metadata_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return None


def generate_metadata_from_files(task_id: str, task_dir: Path) -> dict:
    """Generate metadata from existing files"""
    done_file = task_dir / "done"
    completion_time = datetime.now()
    if done_file.exists():
        try:
            completion_time = datetime.fromtimestamp(done_file.stat().st_mtime)
        except Exception:
            pass

    has_video = (task_dir / "video.webm").exists() or (task_dir / "final.mp4").exists()
    has_audio = (task_dir / "audio.mp3").exists()
    has_transcription = (task_dir / "transcription.txt").exists()

    summary = None
    summary_path = task_dir / "summary.txt"
    if summary_path.exists():
        try:
            summary = summary_path.read_text(encoding='utf-8')
        except Exception:
            pass

    topics = []

    return {
        "id": task_id,
        "title": f"Meeting {task_id[:8]}",
        "date": completion_time.strftime("%d %b %Y"),
        "duration": "Unknown",
        "participants": [],
        "summary": summary,
        "sentiment": "neutral",
        "topics": topics,
        "status": "completed",
        "has_video": has_video,
        "has_audio": has_audio,
        "has_transcription": has_transcription
    }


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

    # Check concurrent recording limit by counting actual running containers
    active_count = 0
    if docker_client:
        try:
            running_containers = docker_client.containers.list(
                filters={"name": "bot-recorder-", "status": "running"}
            )
            active_count = len(running_containers)
            logger.info(f"Active bot containers: {active_count}")
        except DockerException as e:
            logger.warning(f"Could not check running containers: {e}")
            # Fallback to in-memory count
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
    meeting_title = request.title or f"Meeting {task_id[:8]}"
    tasks[task_id] = {
        "task_id": task_id,
        "url": request.url,
        "bot_name": bot_name,
        "platform": platform,
        "status": TaskStatus.STARTING,
        "started_at": datetime.utcnow(),
        "error": None
    }

    # Save initial metadata for UI
    initial_metadata = {
        "id": task_id,
        "title": meeting_title,
        "date": datetime.now().strftime("%d %b %Y"),
        "duration": "Recording...",
        "participants": [],
        "summary": None,
        "sentiment": "neutral",
        "topics": [],
        "status": "starting",
        "has_video": False,
        "has_audio": False,
        "has_transcription": False,
        "url": request.url,
        "bot_name": bot_name,
        "platform": platform,
        "started_at": datetime.utcnow().isoformat()
    }
    save_protocol_metadata(task_id, initial_metadata)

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
            if config.DEEPGRAM_KEY and config.DEEPGRAM_KEY != "1123":
                environment["DEEPGRAM_KEY"] = config.DEEPGRAM_KEY

            # Add Together AI API key if configured
            if config.TOGETHER_API_KEY:
                environment["TOGETHER_API_KEY"] = config.TOGETHER_API_KEY

            container = docker_client.containers.run(
                config.DOCKER_IMAGE_NAME,
                detach=True,
                remove=True,
                name=f"bot-recorder-{task_id}",
                environment=environment,
                volumes={
                    config.HOST_STORAGE_PATH: {"bind": "/output", "mode": "rw"}
                },
                mem_limit=config.DOCKER_MEMORY_LIMIT,
                cpu_quota=int(config.DOCKER_CPU_LIMIT * 100000),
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
    task_dir = config.STORAGE_PATH / task_id
    if not task_dir.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task {task_id} not found"
        )

    video_path = task_dir / "video.webm"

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
    task_dir = config.STORAGE_PATH / task_id
    if not task_dir.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task {task_id} not found"
        )

    audio_path = task_dir / "audio.mp3"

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


@router.get("/protocols", response_model=ProtocolListResponse, tags=["Protocols"])
async def list_protocols():
    """
    List all recorded protocols with metadata

    Scans storage directory for recordings and returns their metadata.
    Shows completed recordings (with 'done' marker) and recordings with video/audio files.
    """
    protocols = []

    if config.STORAGE_PATH.exists():
        for task_dir in config.STORAGE_PATH.iterdir():
            if task_dir.is_dir():
                task_id = task_dir.name

                done_marker = task_dir / "done"
                failed_marker = task_dir / "failed"
                has_video = (task_dir / "video.webm").exists() or (task_dir / "video.mkv").exists() or (task_dir / "final.mp4").exists()
                has_audio = (task_dir / "audio.mp3").exists()

                # Skip if no done marker AND no media files (only metadata.json)
                if not done_marker.exists() and not has_video and not has_audio:
                    continue

                metadata = load_protocol_metadata(task_id)

                if metadata is None:
                    metadata = generate_metadata_from_files(task_id, task_dir)
                    try:
                        save_protocol_metadata(task_id, metadata)
                    except PermissionError:
                        # Directory may be owned by Docker/root, skip saving
                        pass

                # Update status based on markers
                if done_marker.exists():
                    metadata["status"] = "completed"
                elif failed_marker.exists():
                    metadata["status"] = "failed"
                elif has_video or has_audio:
                    metadata["status"] = "processing"  # Has media but not processed yet

                # Update has_video/has_audio flags
                metadata["has_video"] = has_video
                metadata["has_audio"] = has_audio
                metadata["has_transcription"] = (task_dir / "transcription.txt").exists()

                # Update summary from file if exists and not in metadata
                summary_path = task_dir / "summary.txt"
                if summary_path.exists() and not metadata.get("summary"):
                    try:
                        metadata["summary"] = summary_path.read_text(encoding='utf-8')
                    except Exception:
                        pass

                protocols.append(ProtocolMetadata(**metadata))

    protocols.sort(key=lambda p: p.date, reverse=True)

    return ProtocolListResponse(protocols=protocols, total=len(protocols))


@router.get("/protocol/{task_id}", response_model=ProtocolMetadata, tags=["Protocols"])
async def get_protocol(task_id: str):
    """
    Get detailed protocol metadata by ID
    """
    task_dir = config.STORAGE_PATH / task_id

    if not task_dir.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Protocol {task_id} not found"
        )

    metadata = load_protocol_metadata(task_id)
    if metadata is None:
        metadata = generate_metadata_from_files(task_id, task_dir)
        save_protocol_metadata(task_id, metadata)

    # Update summary from file if exists and not in metadata
    summary_path = task_dir / "summary.txt"
    if summary_path.exists() and not metadata.get("summary"):
        try:
            metadata["summary"] = summary_path.read_text(encoding='utf-8')
        except Exception:
            pass

    # Update flags from actual files
    metadata["has_video"] = (task_dir / "video.webm").exists() or (task_dir / "final.mp4").exists()
    metadata["has_audio"] = (task_dir / "audio.mp3").exists()
    metadata["has_transcription"] = (task_dir / "transcription.txt").exists()

    # Update status if done
    if (task_dir / "done").exists():
        metadata["status"] = "completed"

    return ProtocolMetadata(**metadata)


@router.get("/transcription/{task_id}", response_model=TranscriptionResponse, tags=["Download"])
async def get_transcription(task_id: str):
    """
    Get transcription text for a recording
    """
    transcription_path = config.STORAGE_PATH / task_id / "transcription.txt"

    if not transcription_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcription not found"
        )

    return TranscriptionResponse(
        task_id=task_id,
        text=transcription_path.read_text(encoding='utf-8')
    )


@router.delete("/protocol/{task_id}", tags=["Protocols"])
async def delete_protocol(task_id: str):
    """
    Delete a protocol and all its files permanently

    Args:
        task_id: Task identifier

    Returns:
        Success message

    Raises:
        HTTPException: If protocol not found or deletion fails
    """
    task_dir = config.STORAGE_PATH / task_id

    if not task_dir.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Protocol {task_id} not found"
        )

    # Check if recording is still active
    if docker_client:
        try:
            containers = docker_client.containers.list(
                filters={"name": f"bot-recorder-{task_id}"}
            )
            if containers:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Cannot delete: recording is still in progress. Stop it first."
                )
        except DockerException as e:
            logger.warning(f"Could not check container status: {e}")

    try:
        shutil.rmtree(task_dir)
        logger.info(f"Deleted protocol {task_id} and all files")

        # Remove from in-memory tasks if exists
        if task_id in tasks:
            del tasks[task_id]

        return {"message": f"Protocol {task_id} deleted successfully"}
    except PermissionError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission denied. Files may be owned by Docker/root."
        )
    except Exception as e:
        logger.error(f"Failed to delete protocol {task_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete protocol: {str(e)}"
        )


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
