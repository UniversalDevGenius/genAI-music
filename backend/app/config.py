"""Application configuration values.

Central location for configuration variables.  These can be
overridden with environment variables at runtime.  For example,
`APP_PORT` defines the default port on which the API will run.
"""
from pathlib import Path
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Settings:
    """Configuration values with sensible defaults.

    In production you should consider loading these from a .env file
    or environment variables to avoid hardcoding secrets.  For this
    prototype the defaults are fine.
    """
    # Port on which the FastAPI server will listen
    APP_PORT: int = int(os.getenv("APP_PORT", 8000))

    # Directory where generated audio will be stored
    OUTPUT_DIR: Path = Path(os.getenv("OUTPUT_DIR", Path(__file__).resolve().parent.parent / "outputs"))

    # SQLite database file
    DB_PATH: Path = Path(os.getenv("DB_PATH", Path(__file__).resolve().parent.parent / "database.db"))

    # Maximum number of tracks a user can generate (MVP requirement)
    MAX_TRACKS_PER_USER: int = int(os.getenv("MAX_TRACKS_PER_USER", 1))

    # Sample rate used for dummy audio generation
    SAMPLE_RATE: int = int(os.getenv("SAMPLE_RATE", 44100))

    # Authentication settings
    SECRET_KEY: str = os.getenv("SECRET_KEY", "your-secret-key-change-in-production")
    ALGORITHM: str = os.getenv("ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 30))

    # Rate limiting
    RATE_LIMIT_PER_MINUTE: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", 10))
    RATE_LIMIT_PER_HOUR: int = int(os.getenv("RATE_LIMIT_PER_HOUR", 100))

    # Redis settings for rate limiting
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379")

    # AI Model settings
    AI_MODEL_PROVIDER: str = os.getenv("AI_MODEL_PROVIDER", "suno")  # suno, musicgen, musiclm, etc.
    
    # Suno AI settings
    SUNO_API_KEY: str = os.getenv("SUNO_API_KEY", "")
    SUNO_API_URL: str = os.getenv("SUNO_API_URL", "https://api.suno.ai/v1")
    
    # MusicGen settings
    MUSICGEN_MODEL_SIZE: str = os.getenv("MUSICGEN_MODEL_SIZE", "medium")
    
    # File management
    MAX_FILE_SIZE_MB: int = int(os.getenv("MAX_FILE_SIZE_MB", 50))
    FILE_CLEANUP_DAYS: int = int(os.getenv("FILE_CLEANUP_DAYS", 7))
    MIN_DISK_SPACE_GB: float = float(os.getenv("MIN_DISK_SPACE_GB", 1.0))

    # Logging
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE: str = os.getenv("LOG_FILE", "app.log")

    # Health check settings
    HEALTH_CHECK_INTERVAL: int = int(os.getenv("HEALTH_CHECK_INTERVAL", 30))


settings = Settings()