"""Health monitoring and system status system.

This module provides comprehensive health checks for all system
components including database, file system, AI providers, and more.
"""
import time
import psutil
import asyncio
from datetime import datetime, timedelta
from typing import Dict, Any, List
from pathlib import Path

from .config import settings
from .logger import logger, log_system_event, log_error
from .database import get_database_stats
from .file_manager import file_manager
from .ai_generator import ai_generator
from .rate_limiter import rate_limiter

class HealthMonitor:
    """Comprehensive health monitoring system."""
    
    def __init__(self):
        self.start_time = time.time()
        self.last_check = None
        self.health_status = "unknown"
        self.check_results = {}
        self.uptime = 0
    
    def get_uptime(self) -> float:
        """Get system uptime in seconds."""
        return time.time() - self.start_time
    
    async def check_database_health(self) -> Dict[str, Any]:
        """Check database connectivity and performance."""
        try:
            start_time = time.time()
            db_stats = get_database_stats()
            response_time = time.time() - start_time
            
            return {
                "status": "healthy",
                "response_time": round(response_time, 3),
                "stats": db_stats
            }
        except Exception as e:
            log_error(e, {"context": "database_health_check"})
            return {
                "status": "unhealthy",
                "error": str(e),
                "response_time": None
            }
    
    async def check_file_system_health(self) -> Dict[str, Any]:
        """Check file system health and disk space."""
        try:
            # Check disk space
            disk_usage = await file_manager.get_disk_usage_info()
            
            # Check if cleanup is running
            cleanup_active = file_manager.cleanup_task is not None and not file_manager.cleanup_task.done()
            
            # Check output directory
            output_dir = Path(settings.OUTPUT_DIR)
            output_dir_exists = output_dir.exists()
            output_dir_writable = output_dir.is_dir() and os.access(output_dir, os.W_OK)
            
            # Count audio files
            audio_files = await file_manager.list_audio_files()
            total_files = len(audio_files)
            
            # Calculate total size
            total_size_mb = sum(file_info.get("size_mb", 0) for file_info in audio_files)
            
            return {
                "status": "healthy" if all([output_dir_exists, output_dir_writable, disk_usage.get("free_gb", 0) > settings.MIN_DISK_SPACE_GB]) else "warning",
                "disk_usage": disk_usage,
                "output_directory": {
                    "exists": output_dir_exists,
                    "writable": output_dir_writable,
                    "path": str(output_dir)
                },
                "audio_files": {
                    "count": total_files,
                    "total_size_mb": round(total_size_mb, 2)
                },
                "cleanup_active": cleanup_active
            }
            
        except Exception as e:
            log_error(e, {"context": "filesystem_health_check"})
            return {
                "status": "unhealthy",
                "error": str(e)
            }
    
    async def check_ai_provider_health(self) -> Dict[str, Any]:
        """Check AI provider health and availability."""
        try:
            provider_info = ai_generator.get_provider_status()
            
            # Check if Suno AI is available
            suno_available = provider_info.get("suno_ai", {}).get("available", False)
            
            return {
                "status": "healthy" if suno_available else "warning",
                "provider": "suno_ai",
                "provider_working": suno_available,
                "available_providers": list(provider_info.keys()),
                "suno_configured": suno_available,
                "description": "Suno AI music generation via CometAPI"
            }
            
        except Exception as e:
            log_error(e, {"context": "ai_provider_health_check"})
            return {
                "status": "unhealthy",
                "error": str(e)
            }
    
    async def check_rate_limiter_health(self) -> Dict[str, Any]:
        """Check rate limiter health."""
        try:
            # Check if Redis is available
            redis_available = rate_limiter.redis_client is not None
            
            return {
                "status": "healthy",
                "redis_available": redis_available,
                "fallback_mode": not redis_available,
                "rate_limits": {
                    "per_minute": settings.RATE_LIMIT_PER_MINUTE,
                    "per_hour": settings.RATE_LIMIT_PER_HOUR
                }
            }
            
        except Exception as e:
            log_error(e, {"context": "rate_limiter_health_check"})
            return {
                "status": "unhealthy",
                "error": str(e)
            }
    
    async def check_system_resources(self) -> Dict[str, Any]:
        """Check system resource usage."""
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            
            # Memory usage
            memory = psutil.virtual_memory()
            
            # Process info
            process = psutil.Process()
            process_memory = process.memory_info()
            
            return {
                "status": "healthy",
                "cpu": {
                    "usage_percent": round(cpu_percent, 2),
                    "count": psutil.cpu_count()
                },
                "memory": {
                    "total_gb": round(memory.total / (1024**3), 2),
                    "available_gb": round(memory.available / (1024**3), 2),
                    "used_percent": round(memory.percent, 2)
                },
                "process": {
                    "memory_mb": round(process_memory.rss / (1024**2), 2),
                    "cpu_percent": round(process.cpu_percent(), 2)
                }
            }
            
        except Exception as e:
            log_error(e, {"context": "system_resources_health_check"})
            return {
                "status": "unhealthy",
                "error": str(e)
            }
    
    async def run_comprehensive_health_check(self) -> Dict[str, Any]:
        """Run all health checks and return comprehensive status."""
        try:
            start_time = time.time()
            
            # Run all health checks concurrently
            checks = await asyncio.gather(
                self.check_database_health(),
                self.check_file_system_health(),
                self.check_ai_provider_health(),
                self.check_rate_limiter_health(),
                self.check_system_resources(),
                return_exceptions=True
            )
            
            # Process results
            check_names = [
                "database", "file_system", "ai_provider", 
                "rate_limiter", "system_resources"
            ]
            
            self.check_results = {}
            overall_status = "healthy"
            
            for name, result in zip(check_names, checks):
                if isinstance(result, Exception):
                    self.check_results[name] = {
                        "status": "unhealthy",
                        "error": str(result)
                    }
                    overall_status = "unhealthy"
                else:
                    self.check_results[name] = result
                    if result.get("status") == "unhealthy":
                        overall_status = "unhealthy"
                    elif result.get("status") == "warning" and overall_status == "healthy":
                        overall_status = "warning"
            
            # Update overall status
            self.health_status = overall_status
            self.last_check = datetime.now()
            
            # Calculate check duration
            check_duration = time.time() - start_time
            
            # Log health check results
            if overall_status == "healthy":
                logger.info(f"Health check completed successfully in {check_duration:.3f}s")
            elif overall_status == "warning":
                logger.warning(f"Health check completed with warnings in {check_duration:.3f}s")
            else:
                logger.error(f"Health check failed in {check_duration:.3f}s")
            
            return {
                "status": overall_status,
                "timestamp": datetime.now().isoformat(),
                "uptime": round(self.get_uptime(), 2),
                "check_duration": round(check_duration, 3),
                "checks": self.check_results,
                "version": "1.0.0"
            }
            
        except Exception as e:
            log_error(e, {"context": "comprehensive_health_check"})
            return {
                "status": "error",
                "timestamp": datetime.now().isoformat(),
                "error": str(e),
                "uptime": round(self.get_uptime(), 2)
            }
    
    def get_quick_status(self) -> Dict[str, Any]:
        """Get quick status without running full health checks."""
        return {
            "status": self.health_status,
            "timestamp": self.last_check.isoformat() if self.last_check else None,
            "uptime": round(self.get_uptime(), 2),
            "last_check": self.last_check.isoformat() if self.last_check else None
        }

# Global health monitor instance
health_monitor = HealthMonitor()

# Import os for file system checks
import os
