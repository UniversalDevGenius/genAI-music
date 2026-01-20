"""Pydantic schemas for API requests and responses."""

from pydantic import BaseModel, Field, validator, EmailStr
from typing import Optional, List
from datetime import datetime

# Email Verification Authentication
class EmailVerificationRequest(BaseModel):
    """Email verification request."""
    email: EmailStr = Field(..., description="User's email address for verification")

class EmailVerificationCodeRequest(BaseModel):
    """Email verification code request."""
    email: EmailStr = Field(..., description="User's email address")
    verification_code: str = Field(..., description="6-digit verification code sent to email")

class EmailAuthRequest(BaseModel):
    """Email authentication request."""
    email: EmailStr = Field(..., description="User's verified email address")

class EmailAuthResponse(BaseModel):
    """Email authentication response."""
    access_token: str
    token_type: str
    expires_in: int
    user_info: dict

class EmailVerificationResponse(BaseModel):
    """Email verification response."""
    message: str
    verification_code: str  # Remove this in production
    email: str
    expires_in_hours: int

# User Information
class UserInfo(BaseModel):
    """User information response."""
    user_id: str
    email: str
    email_verified: bool
    created_at: Optional[datetime] = None
    last_login: Optional[datetime] = None

# Music Generation
class MusicGenerationRequest(BaseModel):
    """Music generation request."""
    prompt: str = Field(..., min_length=1, max_length=1000, description="Description of the music to generate")
    duration: float = Field(..., ge=1.0, le=300.0, description="Duration in seconds (1-300)")
    bpm: Optional[int] = Field(None, ge=30, le=200, description="Tempo in beats per minute (30-200)")
    style: Optional[str] = Field(None, max_length=100, description="Musical style (e.g., jazz, rock, classical)")
    language: Optional[str] = Field(None, max_length=50, description="Language for lyrics or style")

class MusicGenerationResponse(BaseModel):
    """Music generation response."""
    track_id: str
    file_path: Optional[str] = None
    prompt: str
    duration: float
    bpm: Optional[int] = None
    style: Optional[str] = None
    language: Optional[str] = None
    provider: str
    created_at: datetime
    # New: list of clips for streaming (mp3)
    clips: Optional[List[dict]] = None

# Track Information
class TrackInfo(BaseModel):
    """Track information response."""
    track_id: str
    user_id: str
    file_path: str
    prompt: Optional[str] = None
    duration: Optional[float] = None
    bpm: Optional[int] = None
    style: Optional[str] = None
    language: Optional[str] = None
    provider: Optional[str] = None
    created_at: datetime

# User Track Information
class UserTrackInfo(BaseModel):
    """User track information response."""
    email: str
    exists: bool
    verified: bool
    can_generate: bool
    cooldown_active: bool
    next_generation_time: Optional[str] = None
    user_id: Optional[str] = None

# Error Responses
class ErrorResponse(BaseModel):
    """Standard error response."""
    detail: str
    error_code: Optional[str] = None
    timestamp: Optional[datetime] = None

# Health Check
class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    timestamp: datetime
    version: str
    uptime: float

# System Status
class SystemStatusResponse(BaseModel):
    """System status response."""
    status: str
    timestamp: datetime
    database: dict
    ai_provider: str
    file_cleanup_active: bool
    rate_limits: dict