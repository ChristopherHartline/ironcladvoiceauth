"""Pydantic models for voice enrollment."""

from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class EnrollmentRequest(BaseModel):
    """Request model for voice enrollment."""

    user_id: str = Field(..., min_length=1, max_length=255, description="Unique user identifier")
    display_name: Optional[str] = Field(None, max_length=255, description="Human-readable name")
    # Note: audio file is handled separately via multipart form


class EnrollmentResponse(BaseModel):
    """Response model for successful enrollment."""

    success: bool = True
    data: "EnrollmentData"
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class EnrollmentData(BaseModel):
    """Data payload for enrollment response."""

    enrollment_id: UUID
    user_id: str
    display_name: Optional[str]
    created_at: datetime
    audio_duration_seconds: float


class EnrollmentRecord(BaseModel):
    """Database record for enrolled voiceprint."""

    id: UUID = Field(default_factory=uuid4)
    user_id: str
    display_name: Optional[str] = None
    embedding_path: str  # Path to .npy file
    audio_duration_seconds: float
    sample_rate: int
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    is_active: bool = True

    class Config:
        from_attributes = True


class EnrollmentError(BaseModel):
    """Error response for enrollment failures."""

    success: bool = False
    error: str
    error_code: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# Update forward references
EnrollmentResponse.model_rebuild()
