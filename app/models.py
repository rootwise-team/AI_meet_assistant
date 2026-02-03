"""Pydantic models for API requests and responses"""
from datetime import datetime
from enum import Enum
from typing import Optional, List, Literal
from pydantic import BaseModel, Field, HttpUrl


class TaskStatus(str, Enum):
    """Possible states of a recording task"""
    STARTING = "starting"
    RECORDING = "recording"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class RecordRequest(BaseModel):
    """Request to start recording a meeting"""
    url: str = Field(..., description="Meeting URL (Google Meet, Zoom, or Yandex Telemost)")
    bot_name: Optional[str] = Field(None, description="Name of the bot in the meeting")
    title: Optional[str] = Field(None, description="Meeting title (optional)")

    class Config:
        json_schema_extra = {
            "example": {
                "url": "https://meet.google.com/xxx-xxxx-xxx",
                "bot_name": "AI Assistant",
                "title": "Weekly Team Sync"
            }
        }


class RecordResponse(BaseModel):
    """Response after starting a recording"""
    task_id: str = Field(..., description="Unique identifier for the recording task")
    status: TaskStatus = Field(..., description="Current status of the task")

    class Config:
        json_schema_extra = {
            "example": {
                "task_id": "550e8400-e29b-41d4-a716-446655440000",
                "status": "starting"
            }
        }


class StatusResponse(BaseModel):
    """Response with task status information"""
    task_id: str = Field(..., description="Task identifier")
    status: TaskStatus = Field(..., description="Current status")
    started_at: Optional[datetime] = Field(None, description="When the recording started")
    error: Optional[str] = Field(None, description="Error message if task failed")

    class Config:
        json_schema_extra = {
            "example": {
                "task_id": "550e8400-e29b-41d4-a716-446655440000",
                "status": "recording",
                "started_at": "2024-01-15T10:00:00Z",
                "error": None
            }
        }


class HealthResponse(BaseModel):
    """System health status"""
    status: str = Field(..., description="Overall system status")
    active_recordings: int = Field(..., description="Number of currently active recordings")
    max_recordings: int = Field(..., description="Maximum allowed concurrent recordings")

    class Config:
        json_schema_extra = {
            "example": {
                "status": "ok",
                "active_recordings": 2,
                "max_recordings": 5
            }
        }


class ErrorResponse(BaseModel):
    """Error response"""
    detail: str = Field(..., description="Error message")

    class Config:
        json_schema_extra = {
            "example": {
                "detail": "Invalid API key"
            }
        }


class SummaryRequest(BaseModel):
    """Request to generate AI summary from transcription"""
    task_id: str = Field(..., description="Task ID with transcription data")
    model: str = Field("meta-llama/Llama-3.3-70B-Instruct-Turbo", description="Together AI model to use")
    language: str = Field("ru", description="Language for summary (ru, en, etc.)")

    class Config:
        json_schema_extra = {
            "example": {
                "task_id": "550e8400-e29b-41d4-a716-446655440000",
                "model": "meta-llama/Llama-3.3-70B-Instruct-Turbo",
                "language": "ru"
            }
        }


class SummaryResponse(BaseModel):
    """Response with AI-generated summary"""
    task_id: str = Field(..., description="Task ID")
    summary: str = Field(..., description="Generated summary text")
    model: str = Field(..., description="Model used for generation")

    class Config:
        json_schema_extra = {
            "example": {
                "task_id": "550e8400-e29b-41d4-a716-446655440000",
                "summary": "Main topics discussed: budget planning, project timeline...",
                "model": "meta-llama/Llama-3.1-8B-Instruct-Turbo"
            }
        }


class AskRequest(BaseModel):
    """Request to ask a question about transcription"""
    task_id: str = Field(..., description="Task ID with transcription data")
    question: str = Field(..., description="Question to ask about the content")
    model: str = Field("meta-llama/Llama-3.3-70B-Instruct-Turbo", description="Together AI model to use")
    language: str = Field("ru", description="Language for response (ru, en, etc.)")

    class Config:
        json_schema_extra = {
            "example": {
                "task_id": "550e8400-e29b-41d4-a716-446655440000",
                "question": "What were the main decisions made?",
                "model": "meta-llama/Llama-3.3-70B-Instruct-Turbo",
                "language": "ru"
            }
        }


class AskResponse(BaseModel):
    """Response with AI-generated answer"""
    task_id: str = Field(..., description="Task ID")
    question: str = Field(..., description="Original question")
    answer: str = Field(..., description="Generated answer")
    model: str = Field(..., description="Model used for generation")

    class Config:
        json_schema_extra = {
            "example": {
                "task_id": "550e8400-e29b-41d4-a716-446655440000",
                "question": "What were the main decisions made?",
                "answer": "The team decided to proceed with the new feature...",
                "model": "meta-llama/Llama-3.1-8B-Instruct-Turbo"
            }
        }


class ActionItemsRequest(BaseModel):
    """Request to extract action items from transcription"""
    task_id: str = Field(..., description="Task ID with transcription data")
    model: str = Field("meta-llama/Llama-3.3-70B-Instruct-Turbo", description="Together AI model to use")
    language: str = Field("ru", description="Language for response (ru, en, etc.)")

    class Config:
        json_schema_extra = {
            "example": {
                "task_id": "550e8400-e29b-41d4-a716-446655440000",
                "model": "meta-llama/Llama-3.3-70B-Instruct-Turbo",
                "language": "ru"
            }
        }


class ActionItemsResponse(BaseModel):
    """Response with extracted action items"""
    task_id: str = Field(..., description="Task ID")
    action_items: str = Field(..., description="Extracted action items")
    model: str = Field(..., description="Model used for generation")

    class Config:
        json_schema_extra = {
            "example": {
                "task_id": "550e8400-e29b-41d4-a716-446655440000",
                "action_items": "1. Ivan to prepare report by Friday...",
                "model": "meta-llama/Llama-3.3-70B-Instruct-Turbo"
            }
        }


class SentimentRequest(BaseModel):
    """Request to analyze sentiment of transcription"""
    task_id: str = Field(..., description="Task ID with transcription data")
    model: str = Field("meta-llama/Llama-3.3-70B-Instruct-Turbo", description="Together AI model to use")
    language: str = Field("ru", description="Language for response (ru, en, etc.)")

    class Config:
        json_schema_extra = {
            "example": {
                "task_id": "550e8400-e29b-41d4-a716-446655440000",
                "model": "meta-llama/Llama-3.3-70B-Instruct-Turbo",
                "language": "ru"
            }
        }


class SentimentResponse(BaseModel):
    """Response with sentiment analysis"""
    task_id: str = Field(..., description="Task ID")
    sentiment: str = Field(..., description="Sentiment analysis")
    model: str = Field(..., description="Model used for generation")

    class Config:
        json_schema_extra = {
            "example": {
                "task_id": "550e8400-e29b-41d4-a716-446655440000",
                "sentiment": "Overall tone: positive...",
                "model": "meta-llama/Llama-3.3-70B-Instruct-Turbo"
            }
        }


class ProtocolMetadata(BaseModel):
    """Protocol metadata for UI"""
    id: str = Field(..., description="Task/Protocol ID")
    title: str = Field(..., description="Meeting title")
    date: str = Field(..., description="Recording date")
    duration: str = Field("Unknown", description="Duration in format like '45 min'")
    participants: List[str] = Field(default_factory=list, description="List of participants")
    summary: Optional[str] = Field(None, description="AI-generated summary")
    sentiment: Literal["positive", "neutral", "negative", "mixed"] = Field("neutral", description="Meeting sentiment")
    topics: List[str] = Field(default_factory=list, description="List of topics discussed")
    status: str = Field(..., description="Current status")
    has_video: bool = Field(False, description="Whether video file exists")
    has_audio: bool = Field(False, description="Whether audio file exists")
    has_transcription: bool = Field(False, description="Whether transcription exists")

    class Config:
        json_schema_extra = {
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "title": "Weekly Product Sync",
                "date": "14 Oct 2023",
                "duration": "45 min",
                "participants": ["Alex", "Maria", "Dmitry"],
                "summary": "Discussed new UI kit...",
                "sentiment": "positive",
                "topics": ["UI Kit", "Design"],
                "status": "completed",
                "has_video": True,
                "has_audio": True,
                "has_transcription": True
            }
        }


class ProtocolListResponse(BaseModel):
    """Response with list of protocols"""
    protocols: List[ProtocolMetadata] = Field(..., description="List of protocols")
    total: int = Field(..., description="Total number of protocols")

    class Config:
        json_schema_extra = {
            "example": {
                "protocols": [],
                "total": 0
            }
        }


class TranscriptionResponse(BaseModel):
    """Response with transcription text"""
    task_id: str = Field(..., description="Task ID")
    text: str = Field(..., description="Transcription text")

    class Config:
        json_schema_extra = {
            "example": {
                "task_id": "550e8400-e29b-41d4-a716-446655440000",
                "text": "Hello everyone, let's start the meeting..."
            }
        }
