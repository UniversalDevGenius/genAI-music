"""Rate limiting system using Redis with in-memory fallback.

This module provides rate limiting functionality for API endpoints,
with support for both per-user and global rate limits.
"""
import time
import asyncio
from typing import Optional, Dict, Tuple
from fastapi import HTTPException, status
import redis.asyncio as redis
try:
    from contextlib import asyncontextmanager
except ImportError:
    # Python 3.13+ compatibility
    from contextlib import asynccontextmanager as asyncontextmanager

from .config import settings
from .logger import logger, log_user_action

class RateLimiter:
    """Rate limiter with Redis backend and in-memory fallback."""
    
    def __init__(self):
        self.redis_client: Optional[redis.Redis] = None
        self.memory_limits: Dict[str, Dict[str, Tuple[int, float]]] = {}
        self._init_redis()
    
    def _init_redis(self):
        """Initialize Redis connection."""
        try:
            self.redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)
            logger.info("Redis connection established for rate limiting")
        except Exception as e:
            logger.warning(f"Redis connection failed, using in-memory rate limiting: {e}")
            self.redis_client = None
    
    async def _check_redis_rate_limit(self, key: str, limit: int, window: int) -> bool:
        """Check rate limit using Redis."""
        try:
            current_time = int(time.time())
            window_start = current_time - window
            
            # Remove expired entries
            await self.redis_client.zremrangebyscore(key, 0, window_start)
            
            # Count current requests
            current_count = await self.redis_client.zcard(key)
            
            if current_count >= limit:
                return False
            
            # Add current request
            await self.redis_client.zadd(key, {str(current_time): current_time})
            await self.redis_client.expire(key, window)
            
            return True
            
        except Exception as e:
            logger.error(f"Redis rate limit check failed: {e}")
            return await self._check_memory_rate_limit(key, limit, window)
    
    def _check_memory_rate_limit(self, key: str, limit: int, window: int) -> bool:
        """Check rate limit using in-memory storage."""
        current_time = time.time()
        
        if key not in self.memory_limits:
            self.memory_limits[key] = {}
        
        # Clean up expired entries
        expired_times = [
            req_time for req_time in self.memory_limits[key].keys()
            if current_time - req_time > window
        ]
        for expired_time in expired_times:
            del self.memory_limits[key][expired_time]
        
        # Check current count
        if len(self.memory_limits[key]) >= limit:
            return False
        
        # Add current request
        self.memory_limits[key][current_time] = current_time
        return True
    
    async def check_rate_limit(self, identifier: str, limit: int, window: int) -> bool:
        """Check if request is within rate limit."""
        key = f"rate_limit:{identifier}:{window}"
        
        if self.redis_client:
            return await self._check_redis_rate_limit(key, limit, window)
        else:
            return self._check_memory_rate_limit(key, limit, window)
    
    async def check_user_rate_limit(self, user_id: str) -> bool:
        """Check per-user rate limit."""
        # Per-minute limit
        per_minute = await self.check_rate_limit(
            f"user:{user_id}:minute", 
            settings.RATE_LIMIT_PER_MINUTE, 
            60
        )
        
        if not per_minute:
            logger.warning(f"User {user_id} exceeded per-minute rate limit")
            return False
        
        # Per-hour limit
        per_hour = await self.check_rate_limit(
            f"user:{user_id}:hour", 
            settings.RATE_LIMIT_PER_HOUR, 
            3600
        )
        
        if not per_hour:
            logger.warning(f"User {user_id} exceeded per-hour rate limit")
            return False
        
        return True
    
    async def check_global_rate_limit(self) -> bool:
        """Check global API rate limit."""
        return await self.check_rate_limit(
            "global:minute",
            settings.RATE_LIMIT_PER_MINUTE * 10,  # Allow more for global
            60
        )

# Global rate limiter instance
rate_limiter = RateLimiter()

async def require_rate_limit(user_id: Optional[str] = None):
    """Dependency to enforce rate limiting."""
    # Check global rate limit first
    if not await rate_limiter.check_global_rate_limit():
        logger.warning("Global rate limit exceeded")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Global rate limit exceeded. Please try again later."
        )
    
    # Check user-specific rate limit if user is authenticated
    if user_id:
        if not await rate_limiter.check_user_rate_limit(user_id):
            logger.warning(f"User {user_id} rate limit exceeded")
            log_user_action("rate_limit_exceeded", user_id)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please try again later."
            )

def get_rate_limit_info(user_id: Optional[str] = None) -> Dict[str, int]:
    """Get current rate limit information for a user."""
    info = {
        "per_minute_limit": settings.RATE_LIMIT_PER_MINUTE,
        "per_hour_limit": settings.RATE_LIMIT_PER_HOUR,
    }
    
    if user_id:
        # This would need to be implemented to get actual current usage
        # For now, just return the limits
        pass
    
    return info
