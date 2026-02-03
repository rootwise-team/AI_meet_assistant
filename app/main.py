"""Main FastAPI application"""
from fastapi import FastAPI, Request, HTTPException, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from typing import Dict
from datetime import datetime
import logging

from app import config
from app.models import HealthResponse, ErrorResponse
from app.api import routes

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="Bot Recorder API",
    description="HTTP API for automated recording of video meetings",
    version="1.0.0"
)

# In-memory storage for active tasks
active_tasks: Dict[str, dict] = {}

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class APIKeyMiddleware(BaseHTTPMiddleware):
    """Middleware to validate API key for all endpoints except /health"""

    async def dispatch(self, request: Request, call_next):
        # Skip authentication for public endpoints
        public_paths = ["/health", "/docs", "/redoc", "/openapi.json"]
        if request.url.path in public_paths:
            return await call_next(request)

        # Skip authentication if API_KEY is not configured (local development)
        if not config.API_KEY or config.API_KEY == "your-secret-key":
            return await call_next(request)

        # Check API key (header or query param for downloads)
        api_key = request.headers.get("X-API-Key") or request.query_params.get("api_key")
        if not api_key or api_key != config.API_KEY:
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"detail": "Invalid or missing API key"}
            )

        return await call_next(request)


# Add middleware
app.add_middleware(APIKeyMiddleware)


@app.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check():
    """
    Check system health status

    Returns current number of active recordings and system capacity.
    No authentication required.
    """
    active_count = len([
        task for task in active_tasks.values()
        if task.get("status") in ["starting", "recording"]
    ])

    return HealthResponse(
        status="ok",
        active_recordings=active_count,
        max_recordings=config.MAX_CONCURRENT_CONTAINERS
    )


# Include API routes
app.include_router(routes.router)


@app.on_event("startup")
async def startup_event():
    """Initialize application on startup"""
    logger.info("Bot Recorder API starting...")
    logger.info(f"Storage path: {config.STORAGE_PATH}")
    logger.info(f"Max concurrent recordings: {config.MAX_CONCURRENT_CONTAINERS}")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on application shutdown"""
    logger.info("Bot Recorder API shutting down...")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
