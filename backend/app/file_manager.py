"""File management system with cleanup and monitoring.

This module handles audio file storage, cleanup of old files,
disk space monitoring, and file validation.
"""
import os
import shutil
import asyncio
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Tuple, Optional
import psutil
import aiofiles
import wave

from .config import settings
from .logger import logger, log_system_event, log_error

class FileManager:
    """Manages audio file storage, cleanup, and monitoring."""
    
    def __init__(self):
        self.output_dir = Path(settings.OUTPUT_DIR)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.cleanup_task: Optional[asyncio.Task] = None
    
    async def start_cleanup_scheduler(self):
        """Start the background cleanup scheduler."""
        if self.cleanup_task is None or self.cleanup_task.done():
            self.cleanup_task = asyncio.create_task(self._cleanup_scheduler())
            logger.info("File cleanup scheduler started")
    
    async def stop_cleanup_scheduler(self):
        """Stop the background cleanup scheduler."""
        if self.cleanup_task and not self.cleanup_task.done():
            self.cleanup_task.cancel()
            try:
                await self.cleanup_task
            except asyncio.CancelledError:
                pass
            logger.info("File cleanup scheduler stopped")
    
    async def _cleanup_scheduler(self):
        """Background task that periodically cleans up old files."""
        while True:
            try:
                await asyncio.sleep(settings.HEALTH_CHECK_INTERVAL * 60)  # Run every health check interval
                await self.cleanup_old_files()
                await self.check_disk_space()
            except asyncio.CancelledError:
                break
            except Exception as e:
                log_error(e, {"context": "cleanup_scheduler"})
                await asyncio.sleep(60)  # Wait before retrying
    
    async def cleanup_old_files(self) -> int:
        """Remove audio files older than the configured retention period."""
        try:
            cutoff_date = datetime.now() - timedelta(days=settings.FILE_CLEANUP_DAYS)
            removed_count = 0
            
            for file_path in self.output_dir.glob("*.wav"):
                try:
                    file_stat = file_path.stat()
                    file_age = datetime.fromtimestamp(file_stat.st_mtime)
                    
                    if file_age < cutoff_date:
                        file_path.unlink()
                        removed_count += 1
                        logger.info(f"Removed old file: {file_path.name}")
                        
                except Exception as e:
                    log_error(e, {"context": "file_cleanup", "file": str(file_path)})
            
            if removed_count > 0:
                log_system_event("files_cleaned", {"count": removed_count})
                logger.info(f"Cleaned up {removed_count} old audio files")
            
            return removed_count
            
        except Exception as e:
            log_error(e, {"context": "cleanup_old_files"})
            return 0
    
    async def check_disk_space(self) -> bool:
        """Check if there's sufficient disk space available."""
        try:
            disk_usage = psutil.disk_usage(self.output_dir)
            available_gb = disk_usage.free / (1024**3)
            
            if available_gb < settings.MIN_DISK_SPACE_GB:
                log_system_event("low_disk_space", {
                    "available_gb": round(available_gb, 2),
                    "threshold_gb": settings.MIN_DISK_SPACE_GB
                })
                logger.warning(f"Low disk space: {available_gb:.2f}GB available, threshold: {settings.MIN_DISK_SPACE_GB}GB")
                return False
            
            return True
            
        except Exception as e:
            log_error(e, {"context": "check_disk_space"})
            return False
    
    async def get_disk_usage_info(self) -> dict:
        """Get current disk usage information."""
        try:
            disk_usage = psutil.disk_usage(self.output_dir)
            return {
                "total_gb": round(disk_usage.total / (1024**3), 2),
                "used_gb": round(disk_usage.used / (1024**3), 2),
                "free_gb": round(disk_usage.free / (1024**3), 2),
                "percent_used": round((disk_usage.used / disk_usage.total) * 100, 2)
            }
        except Exception as e:
            log_error(e, {"context": "get_disk_usage_info"})
            return {}
    
    async def validate_audio_file(self, file_path: Path) -> bool:
        """Validate that a file is a valid WAV audio file."""
        try:
            if not file_path.exists():
                return False
            
            # Check file size
            file_size_mb = file_path.stat().st_size / (1024**2)
            if file_size_mb > settings.MAX_FILE_SIZE_MB:
                logger.warning(f"File {file_path.name} exceeds size limit: {file_size_mb:.2f}MB")
                return False
            
            # Validate WAV format
            with wave.open(str(file_path), 'rb') as wav_file:
                # Basic WAV validation
                if wav_file.getnchannels() not in [1, 2]:  # Mono or stereo
                    logger.warning(f"Invalid channel count in {file_path.name}")
                    return False
                
                if wav_file.getsampwidth() not in [1, 2, 4]:  # 8, 16, or 32 bit
                    logger.warning(f"Invalid sample width in {file_path.name}")
                    return False
                
                if wav_file.getframerate() <= 0:
                    logger.warning(f"Invalid frame rate in {file_path.name}")
                    return False
            
            return True
            
        except Exception as e:
            log_error(e, {"context": "validate_audio_file", "file": str(file_path)})
            return False
    
    async def get_file_info(self, file_path: Path) -> Optional[dict]:
        """Get detailed information about an audio file."""
        try:
            if not file_path.exists():
                return None
            
            stat = file_path.stat()
            
            info = {
                "name": file_path.name,
                "size_bytes": stat.st_size,
                "size_mb": round(stat.st_size / (1024**2), 2),
                "created": datetime.fromtimestamp(stat.st_ctime),
                "modified": datetime.fromtimestamp(stat.st_mtime),
                "is_valid": await self.validate_audio_file(file_path)
            }
            
            # Add WAV-specific info if valid
            if info["is_valid"]:
                with wave.open(str(file_path), 'rb') as wav_file:
                    info.update({
                        "channels": wav_file.getnchannels(),
                        "sample_width": wav_file.getsampwidth(),
                        "frame_rate": wav_file.getframerate(),
                        "frames": wav_file.getnframes(),
                        "duration_seconds": round(wav_file.getnframes() / wav_file.getframerate(), 2)
                    })
            
            return info
            
        except Exception as e:
            log_error(e, {"context": "get_file_info", "file": str(file_path)})
            return None
    
    async def list_audio_files(self) -> List[dict]:
        """List all audio files with their information."""
        files = []
        for file_path in self.output_dir.glob("*.wav"):
            file_info = await self.get_file_info(file_path)
            if file_info:
                files.append(file_info)
        
        # Sort by modification time (newest first)
        files.sort(key=lambda x: x["modified"], reverse=True)
        return files
    
    async def delete_file(self, file_path: Path) -> bool:
        """Safely delete an audio file."""
        try:
            if file_path.exists() and file_path.suffix == '.wav':
                file_path.unlink()
                logger.info(f"Deleted file: {file_path.name}")
                return True
            return False
        except Exception as e:
            log_error(e, {"context": "delete_file", "file": str(file_path)})
            return False

# Global file manager instance
file_manager = FileManager()
