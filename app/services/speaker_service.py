"""Speaker verification service using Resemblyzer."""

import logging
from pathlib import Path
from typing import Tuple, Optional

import numpy as np
import soundfile as sf
from sklearn.metrics.pairwise import cosine_similarity

from app.config import get_settings

logger = logging.getLogger(__name__)

# Lazy load Resemblyzer to avoid slow import at startup
_encoder = None


def _get_encoder():
    """Lazy load the VoiceEncoder to avoid slow startup."""
    global _encoder
    if _encoder is None:
        logger.info("Loading Resemblyzer VoiceEncoder (first request may be slow)...")
        from resemblyzer import VoiceEncoder
        _encoder = VoiceEncoder()
        logger.info("VoiceEncoder loaded successfully")
    return _encoder


class SpeakerService:
    """Service for speaker verification using Resemblyzer."""

    def __init__(self):
        self.settings = get_settings()

    def validate_audio(self, audio_path: Path) -> Tuple[bool, Optional[str], Optional[float]]:
        """
        Validate audio file meets requirements.

        Returns:
            Tuple of (is_valid, error_message, duration_seconds)
        """
        try:
            info = sf.info(str(audio_path))
            duration = info.duration

            if duration < self.settings.min_audio_duration_seconds:
                return (
                    False,
                    f"Audio too short: {duration:.1f}s (minimum: {self.settings.min_audio_duration_seconds}s)",
                    duration,
                )

            if duration > self.settings.max_audio_duration_seconds:
                return (
                    False,
                    f"Audio too long: {duration:.1f}s (maximum: {self.settings.max_audio_duration_seconds}s)",
                    duration,
                )

            return True, None, duration

        except Exception as e:
            logger.error(f"Failed to validate audio: {e}")
            return False, f"Invalid audio file: {str(e)}", None

    def preprocess_audio(self, audio_path: Path) -> np.ndarray:
        """
        Load and preprocess audio for embedding extraction.

        Resemblyzer expects:
        - Mono audio
        - 16kHz sample rate
        - Float32 format
        """
        from resemblyzer import preprocess_wav

        # preprocess_wav handles resampling and normalization
        wav = preprocess_wav(str(audio_path))
        return wav

    def create_embedding(self, audio_path: Path) -> np.ndarray:
        """
        Generate 256-dimensional voiceprint embedding from audio.

        Args:
            audio_path: Path to audio file (WAV, MP3, etc.)

        Returns:
            256-dimensional numpy array representing the speaker's voice
        """
        encoder = _get_encoder()

        # Preprocess audio (resampling, normalization)
        wav = self.preprocess_audio(audio_path)

        # Generate embedding
        embedding = encoder.embed_utterance(wav)

        logger.debug(f"Generated embedding with shape {embedding.shape}")
        return embedding

    def verify(
        self,
        audio_path: Path,
        enrollment_embedding: np.ndarray,
        threshold: Optional[float] = None,
    ) -> Tuple[bool, float]:
        """
        Compare audio against enrolled voiceprint.

        Args:
            audio_path: Path to verification audio
            enrollment_embedding: Stored voiceprint (256-dim array)
            threshold: Optional custom threshold (defaults to config)

        Returns:
            Tuple of (is_verified, similarity_score)
        """
        if threshold is None:
            threshold = self.settings.similarity_threshold

        # Generate embedding for verification audio
        verification_embedding = self.create_embedding(audio_path)

        # Compute cosine similarity
        similarity = cosine_similarity(
            [enrollment_embedding],
            [verification_embedding]
        )[0][0]

        # Convert to Python float
        similarity = float(similarity)

        is_verified = similarity >= threshold

        logger.info(
            f"Verification result: similarity={similarity:.4f}, "
            f"threshold={threshold}, verified={is_verified}"
        )

        return is_verified, similarity

    def get_audio_info(self, audio_path: Path) -> dict:
        """Get metadata about an audio file."""
        info = sf.info(str(audio_path))
        return {
            "duration_seconds": info.duration,
            "sample_rate": info.samplerate,
            "channels": info.channels,
            "format": info.format,
            "subtype": info.subtype,
        }
