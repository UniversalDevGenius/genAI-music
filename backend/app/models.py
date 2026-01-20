"""High‑level data model operations.

These functions combine database access and audio generation to
implement business logic, such as quota enforcement and record
creation.  Splitting them out of `main.py` makes the HTTP layer
simpler and easier to test.
"""
from datetime import datetime, timedelta
from typing import Tuple, Optional
from pathlib import Path
import asyncio

from .database import (
    get_user_track_count,
    create_user_if_not_exists,
    add_track,
    validate_user_id,
    update_user_last_login,
    get_user_by_id,
    create_user_by_email,
    get_user_by_email,
    can_generate_music,
    update_last_generation
)
from .config import settings
from .ai_generator import ai_generator
from .logger import logger, log_user_action, log_error
from .file_manager import file_manager


class QuotaExceededError(Exception):
    """Raised when a user tries to generate more than their allowed number of tracks."""


class InvalidUserError(Exception):
    """Raised when user ID is invalid or contains malicious content."""


class GenerationError(Exception):
    """Raised when music generation fails."""


class CooldownActiveError(Exception):
    """Raised when user tries to generate music before 24-hour cooldown expires."""


class EmailNotVerifiedError(Exception):
    """Raised when user tries to generate music with unverified email."""


async def create_track_for_email(email: str, prompt: str, duration: float, 
                              bpm: Optional[int] = None, style: Optional[str] = None,
                              language: Optional[str] = None) -> Tuple[str, str, Optional[list]]:
    """Generate a track for a user by email and persist it to the database.

    Args:
        email: User's email address.
        prompt: The user's description of the desired track.
        duration: Duration of the track in seconds.
        bpm: Optional tempo; used by AI generators.
        style: Optional style specification.
        language: Optional language specification.

    Returns:
        A tuple of the track ID and the file path as a string.

    Raises:
        CooldownActiveError: If the user hasn't waited 24 hours since last generation.
        EmailNotVerifiedError: If the email is not verified.
        GenerationError: If music generation fails.
    """
    try:
        # Check if user exists, create if not
        user = get_user_by_email(email)
        if not user:
            user_id = create_user_by_email(email)
            logger.info(f"Created new user {user_id} for email {email}")
        else:
            user_id = user["id"]
        
        # Check if email is verified
        if not user or not user.get("email_verified"):
            raise EmailNotVerifiedError(f"Email {email} is not verified. Please verify your email first.")
        
        # Check 24-hour cooldown
        if not can_generate_music(email):
            raise CooldownActiveError(f"Email {email} is in cooldown period. Please wait 24 hours between generations.")
        
        # Check disk space
        if not await file_manager.check_disk_space():
            raise GenerationError("Insufficient disk space for music generation")
        
        # Generate music using AI
        logger.info(f"Starting music generation for email {email}")
        track_id, file_path, clips = await ai_generator.generate_music(
            prompt, duration, bpm, style, language
        )
        
        # Validate generated file
        # File may not be WAV immediately if CometAPI returns MP3 first; allow None during async fetch
        if file_path:
            if not await file_manager.validate_audio_file(Path(file_path)):
                raise GenerationError("Generated audio file validation failed")
        
        # Persist to database with enhanced metadata
        add_track(
            user_id=user_id,
            track_id=track_id,
            file_path=str(file_path) if file_path else "",
            prompt=prompt,
            duration=duration,
            bpm=bpm,
            style=style,
            language=language,
            provider="suno_ai"
        )
        
        # Update last generation timestamp
        update_last_generation(email)
        
        # Log successful generation
        log_user_action("track_generated", user_id, {
            "track_id": track_id,
            "duration": duration,
            "provider": "suno_ai",
            "email": email
        })
        
        logger.info(f"Successfully generated track {track_id} for email {email}")
        return track_id, str(file_path), clips
        
    except (CooldownActiveError, EmailNotVerifiedError, GenerationError):
        # Re-raise these specific errors
        raise
    except Exception as e:
        # Log unexpected errors
        log_error(e, {
            "context": "create_track_for_email",
            "email": email,
            "prompt": prompt,
            "duration": duration
        })
        raise GenerationError(f"Unexpected error during track generation: {str(e)}")


async def get_user_track_info(user_id: str) -> dict:
    """Get comprehensive information about a user's tracks and quota."""
    try:
        if not validate_user_id(user_id):
            raise InvalidUserError(f"Invalid user ID format: {user_id}")
        
        current_count = get_user_track_count(user_id)
        quota_remaining = max(0, settings.MAX_TRACKS_PER_USER - current_count)
        
        return {
            "user_id": user_id,
            "current_track_count": current_count,
            "max_tracks_allowed": settings.MAX_TRACKS_PER_USER,
            "quota_remaining": quota_remaining,
            "can_generate": quota_remaining > 0
        }
        
    except Exception as e:
        log_error(e, {"context": "get_user_track_info", "user_id": user_id})
        raise


async def get_email_track_info(email: str) -> dict:
    """Get comprehensive information about a user's tracks and cooldown status."""
    try:
        user = get_user_by_email(email)
        if not user:
            return {
                "email": email,
                "exists": False,
                "verified": False,
                "can_generate": False,
                "cooldown_active": False,
                "next_generation_time": None
            }
        
        can_generate = can_generate_music(email)
        last_generation = user.get("last_generation")
        
        next_generation_time = None
        if last_generation and not can_generate:
            last_gen_time = datetime.fromisoformat(last_generation)
            next_generation_time = (last_gen_time.replace(microsecond=0) + timedelta(hours=24)).isoformat()
        
        return {
            "email": email,
            "exists": True,
            "verified": user.get("email_verified", False),
            "can_generate": can_generate,
            "cooldown_active": not can_generate and user.get("email_verified", False),
            "next_generation_time": next_generation_time,
            "user_id": user["id"]
        }
        
    except Exception as e:
        log_error(e, {"context": "get_email_track_info", "email": email})
        raise


async def cleanup_user_files(user_id: str) -> int:
    """Clean up all audio files for a specific user."""
    try:
        if not validate_user_id(user_id):
            raise InvalidUserError(f"Invalid user ID format: {user_id}")
        
        # This would need to be implemented to get user's files
        # For now, return 0
        logger.info(f"File cleanup requested for user {user_id}")
        return 0
        
    except Exception as e:
        log_error(e, {"context": "cleanup_user_files", "user_id": user_id})
        return 0


def get_system_status() -> dict:
    """Get overall system status for monitoring."""
    try:
        from .database import get_database_stats
        
        db_stats = get_database_stats()
        
        return {
            "status": "operational",
            "timestamp": datetime.now().isoformat(),
            "database": db_stats,
            "ai_provider": "suno_ai",
            "file_cleanup_active": file_manager.cleanup_task is not None and not file_manager.cleanup_task.done(),
            "max_tracks_per_user": settings.MAX_TRACKS_PER_USER,
            "rate_limits": {
                "per_minute": settings.RATE_LIMIT_PER_MINUTE,
                "per_hour": settings.RATE_LIMIT_PER_HOUR
            }
        }
        
    except Exception as e:
        log_error(e, {"context": "get_system_status"})
        return {
            "status": "error",
            "timestamp": datetime.now().isoformat(),
            "error": str(e)
        }