"""Utility functions for audio generation and file handling."""
from pathlib import Path
from typing import Tuple
import uuid
import wave
import numpy as np

from .config import settings


def generate_sine_wave(duration: float, frequency: float = 440.0) -> Tuple[str, Path]:
    """Generate a simple sine wave WAV file.

    Args:
        duration: Length of the audio in seconds.
        frequency: Frequency of the sine wave in Hertz.

    Returns:
        A tuple of the generated track ID and the file path to the WAV file.

    The generated file is stored in the output directory defined in
    `settings.OUTPUT_DIR`.  If that directory does not exist it is created.
    """
    sample_rate = settings.SAMPLE_RATE
    # Build time array
    t = np.linspace(0, duration, int(sample_rate * duration), False)
    # Generate sine wave.  Multiply by 0.5 to reduce amplitude (avoid clipping)
    note = 0.5 * np.sin(2 * np.pi * frequency * t)
    # Convert to 16‑bit PCM
    audio = (note * 32767).astype(np.int16)

    track_id = uuid.uuid4().hex
    output_dir = settings.OUTPUT_DIR
    output_dir.mkdir(parents=True, exist_ok=True)
    file_path = output_dir / f"{track_id}.wav"
    # Write the WAV file
    with wave.open(str(file_path), "wb") as wf:
        wf.setnchannels(1)  # mono
        wf.setsampwidth(2)  # bytes per sample (16‑bit)
        wf.setframerate(sample_rate)
        wf.writeframes(audio.tobytes())

    return track_id, file_path