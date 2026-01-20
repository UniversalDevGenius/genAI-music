"""Structured logging system using loguru.

This module provides a centralized logging configuration with different
log levels, file rotation, and structured output for production use.
"""
import sys
from pathlib import Path
from loguru import logger
from .config import settings

# Remove default logger
logger.remove()

# Console logging with colors
logger.add(
    sys.stdout,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
    level=settings.LOG_LEVEL,
    colorize=True
)

# File logging with rotation
log_file = Path(settings.LOG_FILE)
log_file.parent.mkdir(parents=True, exist_ok=True)

logger.add(
    log_file,
    format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
    level=settings.LOG_LEVEL,
    rotation="10 MB",
    retention="7 days",
    compression="zip"
)

# Structured logging for API requests
def log_api_request(method: str, path: str, user_id: str = None, status_code: int = None, duration: float = None):
    """Log API request details."""
    try:
        duration_str = f"{duration:.3f}s" if duration is not None else "N/A"
        user_info = f" - User: {user_id}" if user_id else ""
        status_info = f" - Status: {status_code}" if status_code is not None else ""
        
        logger.info(f"API Request: {method} {path}{status_info}{user_info} - Duration: {duration_str}")
    except Exception as e:
        logger.error(f"Failed to log API request: {e}")

def log_user_action(action: str, user_id: str, details: dict = None):
    """Log user actions for audit purposes."""
    log_data = {
        "type": "user_action",
        "action": action,
        "user_id": user_id,
        "details": details or {}
    }
    logger.info(f"User Action: {action} by {user_id} - {details}")

def log_system_event(event: str, details: dict = None):
    """Log system-level events."""
    log_data = {
        "type": "system_event",
        "event": event,
        "details": details or {}
    }
    logger.info(f"System Event: {event} - {details}")

def log_error(error: Exception, context: dict = None):
    """Log errors with context information."""
    log_data = {
        "type": "error",
        "error_type": type(error).__name__,
        "error_message": str(error),
        "context": context or {}
    }
    logger.error(f"Error: {type(error).__name__}: {str(error)} - Context: {context}")

# Export the configured logger
__all__ = ["logger", "log_api_request", "log_user_action", "log_system_event", "log_error"]
