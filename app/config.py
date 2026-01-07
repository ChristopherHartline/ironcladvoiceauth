"""Configuration management for IRONCLAD Voice Authentication."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Application
    app_name: str = "IRONCLAD Voice Auth"
    app_env: str = "development"
    debug: bool = True
    host: str = "0.0.0.0"
    port: int = 8000

    # Security
    secret_key: str = "change-me-in-production"
    session_ttl_minutes: int = 15

    # Speaker Verification
    similarity_threshold: float = 0.65
    min_audio_duration_seconds: int = 10
    max_audio_duration_seconds: int = 60

    # Storage
    database_url: str = "sqlite+aiosqlite:///./data/voiceprints/voice_auth.db"
    voiceprint_storage_path: str = "./data/voiceprints"

    # CORS
    allowed_origins: str = "http://localhost:3000,http://localhost:5000"

    # Logging
    log_level: str = "INFO"

    # Phase 2: Anti-Spoofing
    spoof_threshold: float = 0.5
    rawnet2_model_path: str = "./models/rawnet2.pt"

    # Phase 3: ASR
    nemo_model_name: str = "nvidia/parakeet-ctc-0.6b"
    phrase_match_threshold: float = 0.8

    @property
    def cors_origins(self) -> List[str]:
        """Parse comma-separated CORS origins."""
        return [origin.strip() for origin in self.allowed_origins.split(",")]

    @property
    def voiceprint_path(self) -> Path:
        """Get voiceprint storage path as Path object."""
        return Path(self.voiceprint_storage_path)

    @property
    def is_production(self) -> bool:
        """Check if running in production mode."""
        return self.app_env.lower() == "production"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
