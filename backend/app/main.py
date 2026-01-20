"""FastAPI server exposing the generative music API with email-based authentication.

This server provides:
- AI music generation with multiple providers
- Email-based authentication and verification
- 24-hour cooldown between generations
- Rate limiting and file management
- Health monitoring and system status
- Comprehensive logging and error handling
"""
import time
import asyncio
from datetime import datetime
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, status, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPBearer
from pathlib import Path

from .schemas import (
    MusicGenerationRequest, MusicGenerationResponse, EmailVerificationRequest,
    EmailVerificationCodeRequest, EmailAuthRequest, EmailAuthResponse,
    EmailVerificationResponse, UserInfo, UserTrackInfo, SystemStatusResponse,
    HealthResponse, ErrorResponse
)
from .models import (
    create_track_for_email, CooldownActiveError, EmailNotVerifiedError,
    GenerationError, get_email_track_info, get_system_status
)
from .auth import (
    get_current_user, get_current_user_email, authenticate_email_user,
    request_email_verification, verify_email_with_code
)
from .rate_limiter import require_rate_limit, get_rate_limit_info
from .health import health_monitor
from .file_manager import file_manager
from .ai_generator import ai_generator
from .logger import logger, log_api_request, log_user_action, log_system_event
from .config import settings

# Global startup/shutdown context
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    logger.info("Starting AI Music Generator API")
    
    # Start file cleanup scheduler
    await file_manager.start_cleanup_scheduler()
    
    # Run initial health check
    await health_monitor.run_comprehensive_health_check()
    
    log_system_event("application_started", {"version": "1.0.0"})
    logger.info("AI Music Generator API started successfully")
    
    yield
    
    # Shutdown
    logger.info("Shutting down AI Music Generator API")
    
    # Stop file cleanup scheduler
    await file_manager.stop_cleanup_scheduler()
    
    log_system_event("application_shutdown", {"uptime": health_monitor.get_uptime()})
    logger.info("AI Music Generator API shutdown complete")

# Create FastAPI app
app = FastAPI(
    title="AI Music Generator",
    version="1.0.0",
    description="AI-powered music generation API with email verification and 24-hour cooldown",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001"
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Request timing middleware
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    """Add request processing time to response headers."""
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    return response

# Request logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all incoming requests."""
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    
    # Extract user ID from JWT token if present
    user_id = None
    try:
        auth_header = request.headers.get("authorization")
        if auth_header and auth_header.startswith("Bearer "):
            from .auth import verify_token
            token = auth_header.split(" ")[1]
            token_data = verify_token(token)
            if token_data:
                user_id = token_data.user_id
    except Exception:
        pass
    
    # Log the request
    log_api_request(
        method=request.method,
        path=str(request.url.path),
        user_id=user_id,
        status_code=response.status_code,
        duration=process_time
    )
    
    return response

# Health check endpoints
@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Basic health check endpoint."""
    try:
        uptime = health_monitor.get_uptime()
        return HealthResponse(
            status="healthy",
            timestamp=datetime.now(),
            version="1.0.0",
            uptime=uptime
        )
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Health check failed"
        )

@app.get("/health/detailed")
async def detailed_health_check():
    """Detailed health check with system information."""
    try:
        return await health_monitor.run_comprehensive_health_check()
    except Exception as e:
        logger.error(f"Detailed health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Detailed health check failed"
        )

@app.get("/status", response_model=SystemStatusResponse)
async def get_system_status():
    """Get comprehensive system status."""
    try:
        return get_system_status()
    except Exception as e:
        logger.error(f"Failed to get system status: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve system status"
        )

# Email verification endpoints
@app.post("/auth/verify-email", response_model=EmailVerificationResponse)
async def verify_email_request(req: EmailVerificationRequest):
    """Request email verification by sending a verification code."""
    try:
        return await request_email_verification(req.email)
    except Exception as e:
        logger.error(f"Failed to request email verification: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to request email verification"
        )

@app.post("/auth/verify-code", response_model=EmailAuthResponse)
async def verify_email_code(req: EmailVerificationCodeRequest):
    """Verify email with verification code and get authentication token."""
    try:
        return await verify_email_with_code(req.email, req.verification_code)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to verify email code: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to verify email code"
        )

@app.post("/auth/login", response_model=EmailAuthResponse)
async def login_with_email(req: EmailAuthRequest):
    """Login with verified email and get authentication token."""
    try:
        return await authenticate_email_user(req.email)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to login with email: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to login with email"
        )

@app.get("/auth/me", response_model=UserInfo)
async def get_current_user_info(current_user: str = Depends(get_current_user)):
    """Get current user information."""
    try:
        current_user_email = await get_current_user_email(current_user)
        user_info = await get_email_track_info(current_user_email)
        
        return UserInfo(
            user_id=current_user,
            email=current_user_email,
            email_verified=user_info["verified"],
            created_at=datetime.now(),  # This would come from database in real implementation
            last_login=datetime.now()
        )
    except Exception as e:
        logger.error(f"Failed to get user info: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve user information"
        )

@app.get("/auth/user-status/{email}", response_model=UserTrackInfo)
async def get_user_status(email: str):
    """Get user status including verification and cooldown information."""
    try:
        return await get_email_track_info(email)
    except Exception as e:
        logger.error(f"Failed to get user status: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve user status"
        )

# Music generation endpoint
@app.post("/generate", response_model=MusicGenerationResponse)
async def generate_track(
    req: MusicGenerationRequest,
    current_user_email: str = Depends(get_current_user_email)
):
    """Generate a new music track for an authenticated user.
    
    This endpoint enforces 24-hour cooldown, rate limiting, and uses
    the configured AI provider with fallback mechanisms.
    """
    start_time = time.time()
    
    try:
        # Apply rate limiting
        await require_rate_limit(current_user_email)
        
        # Generate music
        track_id, file_path, clips = await create_track_for_email(
            current_user_email, req.prompt, req.duration, req.bpm, req.style, req.language
        )
        
        # Calculate generation time
        generation_time = time.time() - start_time
        
        # Log successful generation
        log_user_action("track_generated", current_user_email, {
            "track_id": track_id,
            "duration": req.duration,
            "generation_time": generation_time
        })
        
        # Include clips if available
        resp = MusicGenerationResponse(
            track_id=track_id,
            file_path=file_path,
            prompt=req.prompt,
            duration=req.duration,
            bpm=req.bpm,
            style=req.style,
            language=req.language,
            provider="suno_ai",
            created_at=datetime.now(),
            clips=clips
        )
        return resp
        
    except CooldownActiveError as exc:
        log_user_action("cooldown_active", current_user_email)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc)
        )
    except EmailNotVerifiedError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc)
        )
    except GenerationError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc)
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(f"Unexpected error in generate_track: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error"
        )

# Track management endpoints
@app.get("/tracks/{track_id}")
async def download_track(track_id: str, current_user: str = Depends(get_current_user)):
    """Download a generated track."""
    try:
        from .database import get_track_by_id
        track = get_track_by_id(track_id)
        
        if not track:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Track not found"
            )
        
        # Check if user owns the track
        if track["user_id"] != current_user:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to this track"
            )
        
        file_path = track["file_path"]
        if not file_path:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Track file path not found"
            )
        
        # Check if file exists and is valid
        file_path_obj = Path(file_path)
        if not file_path_obj.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Track file not found"
            )
        
        # Validate the audio file
        if not await file_manager.validate_audio_file(file_path_obj):
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Track file is corrupted or invalid"
            )
        
        return FileResponse(
            path=file_path,
            filename=f"track_{track_id}.wav",
            media_type="audio/wav"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to download track: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to download track"
        )

@app.get("/tracks/{track_id}/info")
async def get_track_info(track_id: str, current_user: str = Depends(get_current_user)):
    """Get information about a specific track."""
    try:
        from .database import get_track_by_id
        track = get_track_by_id(track_id)
        
        if not track:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Track not found"
            )
        
        # Check if user owns the track
        if track["user_id"] != current_user:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to this track"
            )
        
        return track
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get track info: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve track information"
        )

# Rate limiting information
@app.get("/rate-limits")
async def get_rate_limit_information(current_user_email: str = Depends(get_current_user_email)):
    """Get rate limiting information for the current user."""
    return get_rate_limit_info(current_user_email)

# AI provider information
@app.get("/providers")
async def get_ai_providers():
    """Get information about available AI providers."""
    try:
        return {
            "available_providers": ai_generator.get_available_providers(),
            "provider_status": ai_generator.get_provider_status()
        }
    except Exception as e:
        logger.error(f"Failed to get provider info: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve provider information"
        )

# Root endpoint
@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "message": "Suno AI Music Generator API",
        "version": "1.0.0",
        "description": "Generate high-quality music with Suno AI using email verification and 24-hour cooldown",
        "endpoints": {
            "health": "/health",
            "status": "/status",
            "auth": {
                "verify_email": "/auth/verify-email",
                "verify_code": "/auth/verify-code",
                "login": "/auth/login",
                "me": "/auth/me"
            },
            "generate": "/generate",
            "tracks": "/tracks/{track_id}",
            "providers": "/providers"
        }
    }