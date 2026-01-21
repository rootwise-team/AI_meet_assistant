"""Pydantic models for API requests and responses"""
from datetime import datetime
from enum import Enum
from typing import Optional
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

    class Config:
        json_schema_extra = {
            "example": {
                "url": "https://meet.google.com/xxx-xxxx-xxx",
                "bot_name": "AI Assistant"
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
