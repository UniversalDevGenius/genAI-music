"""AI Music Generation Module.

This module handles music generation using various AI providers.
Currently supports Suno AI for high-quality music generation.
"""
import os
import uuid
import requests
import httpx
import asyncio
import random
import logging
from pathlib import Path
from typing import Optional, Tuple, Dict, Any
from urllib.parse import urlparse
import tempfile
import shutil

from .config import settings
from .file_manager import file_manager
from .logger import log_error, log_system_event

logger = logging.getLogger(__name__)

class AudioResult:
    """Result object for audio generation."""
    
    def __init__(self, audio_url: str, task_id: str, status: str, metadata: dict, lyrics: Optional[str] = None, duration: int = 30, clip_id: Optional[str] = None):
        self.audio_url = audio_url
        self.task_id = task_id
        self.status = status
        self.metadata = metadata
        self.lyrics = lyrics
        self.duration = duration
        self.clip_id = clip_id

class AIGenerator:
    """AI Music Generator using Suno AI API."""
    
    def __init__(self):
        # API Keys - Get from respective platforms
        self.suno_api_key = os.getenv('SUNO_API_KEY')  # From CometAPI
        self.udio_api_key = os.getenv('UDIO_API_KEY')  # From MusicAPI.ai
        self.eleven_api_key = os.getenv('ELEVEN_API_KEY')  # From ElevenLabs

        # API Endpoints
        self.suno_base_url = "https://api.cometapi.com"

        # Default headers
        self.suno_headers = {
            "Authorization": f"Bearer {self.suno_api_key}",
            "Content-Type": "application/json"
        }
        
        # Validate API key on initialization
        if not self.suno_api_key:
            logger.warning("SUNO_API_KEY not found. Suno AI generation will not be available.")
        elif "placeholder" in self.suno_api_key:
            logger.warning("Using placeholder API key - will return mock response.")
        else:
            logger.info("Suno AI API key configured successfully.")
    
    async def generate_music(self, prompt: str, duration: float, bpm: Optional[int] = None, 
                           style: Optional[str] = None, language: Optional[str] = None) -> Tuple[str, Path, Optional[list]]:
        """Generate music using Suno AI API."""
        if not self.suno_api_key:
            raise Exception("SUNO_API_KEY environment variable required for music generation")
        
        track_id = uuid.uuid4().hex
        output_dir = Path(settings.OUTPUT_DIR)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Check disk space before generation
        if not await file_manager.check_disk_space():
            raise Exception("Insufficient disk space for music generation")
        
        try:
            logger.info(f"Generating music with Suno AI for track: {track_id}")
            
            # Generate music using Suno AI
            audio_result = await self.generate_suno_music(
                prompt=prompt,
                duration=int(duration),
                model="chirp-auk"  # Supported model per CometAPI
            )
            
            if audio_result.status != "completed":
                raise Exception(f"Suno AI generation failed with status: {audio_result.status}")
            
            # If clips are available (MP3 streaming), return immediately
            clips = audio_result.metadata.get("clips") if isinstance(audio_result.metadata, dict) else None
            if clips and len(clips) > 0:
                log_system_event("music_generated", {
                    "provider": "suno_ai",
                    "track_id": track_id,
                    "duration": duration,
                    "model": "chirp-auk",
                    "clips_count": len(clips)
                })
                # Scheduled MP3 downloads will run in background (optional caching)
                return track_id, None, clips

            # Fallback: no clips found (unexpected). Return with no file_path or clips.
            log_system_event("music_generated", {
                "provider": "suno_ai",
                "track_id": track_id,
                "duration": duration,
                "model": "chirp-auk",
                "clips_count": 0
            })
            return track_id, None, None
                
        except Exception as e:
            log_error(e, {
                "context": "suno_generation_failed",
                "track_id": track_id,
                "provider": "suno_ai"
            })
            logger.error(f"Suno AI generation failed: {e}")
            raise Exception(f"Music generation failed: {str(e)}")
    
    async def generate_suno_music(self, 
                           prompt: str, 
                           lyrics: Optional[str] = None,
                           duration: int = 30,
                           model: str = "chirp-auk") -> AudioResult:
        """
        Generate music using Suno AI via CometAPI

        Args:
            prompt: Description of desired music
            lyrics: Optional custom lyrics
            duration: Duration in seconds (max 240s)
            model: "chirp-auk" (recommended) or "chirp-bluejay"
        """

        if not self.suno_api_key:
            raise ValueError("SUNO_API_KEY environment variable required")
        
        # Check for placeholder key and provide helpful error
        if "placeholder" in self.suno_api_key:
            raise ValueError("Please provide a valid CometAPI key. Current key is a placeholder.")

        # Use inspiration mode if no lyrics provided, custom mode if lyrics provided
        if lyrics:
            # Custom mode with lyrics
            payload = {
                "prompt": lyrics,
                "tags": prompt,  # Use the prompt as tags for style
                "mv": model,
                "title": f"Generated Track {uuid.uuid4().hex[:8]}"
            }
        else:
            # Inspiration mode
            payload = {
                "mv": model,
                "gpt_description_prompt": prompt
            }

        response = requests.post(
            f"{self.suno_base_url}/suno/submit/music",
            headers=self.suno_headers,
            json=payload,
            timeout=300  # 5 minutes for generation
        )

        if response.status_code != 200:
            if "quota exhausted" in response.text.lower():
                raise Exception("CometAPI quota exhausted. Please check your API key balance.")
            raise Exception(f"CometAPI Suno Error: {response.status_code} - {response.text}")

        try:
            result = response.json()
        except Exception as e:
            # If response is not JSON, it might be a string or other format
            logger.error(f"Failed to parse CometAPI response as JSON: {response.text}")
            raise Exception(f"Invalid JSON response from CometAPI: {response.text}")

        # Log the response for debugging
        logger.info(f"CometAPI response: {result}")

        # CometAPI returns a task ID first, then we need to poll for the result
        if isinstance(result, dict) and result.get("code") == "success" and "data" in result:
            task_id = result["data"]
            logger.info(f"CometAPI task created with ID: {task_id}")
            
            # Poll for the result
            return await self._poll_cometapi_result(task_id, prompt, model, duration)
        else:
            raise Exception(f"Invalid response format from CometAPI: {result}")
    
    async def _poll_cometapi_result(self, task_id: str, prompt: str, model: str, duration: int) -> AudioResult:
        """Poll CometAPI for the result of a music generation task at 20s interval with progress logs."""
        interval_seconds = 20.0
        max_duration_seconds = 10 * 60  # 10 minutes
        start_time = asyncio.get_event_loop().time()
        last_status = None
        last_raw = None

        async with httpx.AsyncClient(timeout=30.0) as client:
            while True:
                try:
                    r = await client.get(
                        f"{self.suno_base_url}/suno/fetch/{task_id}",
                        headers=self.suno_headers,
                    )
                    r.raise_for_status()
                    result = r.json()
                    last_raw = result
                    logger.info(f"CometAPI poll result: {result}")

                    if result.get("code") != "success":
                        raise Exception(f"Invalid poll response from CometAPI: {result}")

                    task_obj = result.get("data") or {}
                    status = (task_obj.get("status") or "").upper()
                    last_status = status

                    # Progress bar log
                    elapsed = asyncio.get_event_loop().time() - start_time
                    percent = min(int((elapsed / max_duration_seconds) * 100), 99)
                    logger.info(f"[Task {task_id}] Status={status} Elapsed={int(elapsed)}s Progress=[{'#'*(percent//5)}{'-'*(20 - percent//5)}] {percent}%")

                    # Success
                    if status in {"SUCCESS", "COMPLETED", "DONE"}:
                        items = task_obj.get("data") or []
                        if not items:
                            raise Exception("CometAPI returned SUCCESS but no clips in data[].")

                        clip = items[0]
                        audio_url = clip.get("audio_url") or ""
                        clip_id = clip.get("id") or ""

                        # capture all clips for frontend streaming
                        try:
                            all_clips = []
                            for it in items:
                                all_clips.append({
                                    "clip_id": it.get("id") or it.get("clip_id"),
                                    "title": it.get("title"),
                                    "audio_url": it.get("audio_url"),
                                    "duration": it.get("duration"),
                                    "status": it.get("status"),
                                    "tags": (it.get("metadata", {}) or {}).get("tags")
                                })
                        except Exception:
                            all_clips = None

                        # schedule background MP3 downloads after ~7 minutes
                        try:
                            asyncio.create_task(self._delayed_download_mp3s(items, delay_seconds=7*60))
                        except Exception as _:
                            pass

                        return AudioResult(
                            audio_url=audio_url,
                            task_id=task_id,
                            status="completed",
                            metadata={
                                "model": model,
                                "prompt": prompt,
                                "lyrics": (clip.get("metadata", {}) or {}).get("prompt") or "",
                                "title": clip.get("title", ""),
                                "style": (clip.get("metadata", {}) or {}).get("tags", ""),
                                "clips": all_clips,
                            },
                            lyrics=(clip.get("metadata", {}) or {}).get("prompt") or "",
                            duration=duration,
                            clip_id=clip_id,
                        )

                    # Failed
                    if status in {"FAILED", "ERROR"}:
                        reason = task_obj.get("fail_reason") or "Unknown error"
                        raise Exception(f"CometAPI task failed: {reason}")

                    # Still processing – fixed 20s interval
                    await asyncio.sleep(interval_seconds)

                    # Timeout check
                    if (asyncio.get_event_loop().time() - start_time) > max_duration_seconds:
                        break
                except Exception as e:
                    logger.error(f"Error polling CometAPI task {task_id}: {e}")
                    await asyncio.sleep(interval_seconds)

        raise Exception(
            f"CometAPI task {task_id} timed out after {int(max_duration_seconds/interval_seconds)} attempts "
            f"(last_status={last_status}, last_raw={last_raw})"
        )
    
    async def _delayed_download_mp3s(self, items: list, delay_seconds: int = 420) -> None:
        """After a delay, download MP3s for each clip to local outputs directory."""
        try:
            await asyncio.sleep(delay_seconds)
            for it in items or []:
                clip_id = it.get("id") or it.get("clip_id")
                audio_url = it.get("audio_url")
                if not clip_id or not audio_url:
                    continue
                try:
                    self._save_mp3(audio_url, clip_id)
                except Exception as e:
                    logger.warning(f"Failed saving MP3 for clip {clip_id}: {e}")
        except Exception as e:
            logger.warning(f"Delayed MP3 download task error: {e}")

    def _save_mp3(self, audio_url: str, clip_id: str) -> Path:
        """Download MP3 file for given clip id and return file path."""
        out_path = Path(settings.OUTPUT_DIR) / f"{clip_id}.mp3"
        try:
            resp = requests.get(audio_url, stream=True, timeout=60)
            resp.raise_for_status()
            with open(out_path, 'wb') as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            logger.info(f"Saved MP3 for clip {clip_id} -> {out_path}")
            return out_path
        except Exception as e:
            raise Exception(f"MP3 download failed: {e}")

    # WAV download removed; MP3 is the canonical format
    
    def get_available_providers(self) -> list:
        """Get list of available AI providers."""
        providers = []
        if self.suno_api_key:
            providers.append('suno_ai')
        return providers
    
    def get_provider_status(self) -> Dict[str, Any]:
        """Get status of all AI providers."""
        status = {}
        
        if self.suno_api_key:
            status['suno_ai'] = {
                "available": True,
                "status": "configured",
                "description": "Suno AI music generation via CometAPI",
                "model": "chirp-v3-5",
                "quality": "9.5/10",
                "cost": "$0.144 per generation"
            }
        else:
            status['suno_ai'] = {
                "available": False,
                "status": "not_configured",
                "description": "Suno AI music generation (requires SUNO_API_KEY)",
                "error": "API key not found"
            }
        
        return status

# Global instance
ai_generator = AIGenerator()
