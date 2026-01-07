"""Pydantic models for voice verification."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class VerificationRequest(BaseModel):
    """Request model for voice verification."""

    user_id: str = Field(..., min_length=1, max_length=255, description="User ID to verify against")
    # Note: audio file is handled separately via multipart form


class VerificationData(BaseModel):
    """Data payload for verification response."""

    verified: bool
    similarity: float = Field(..., ge=0.0, le=1.0, description="Cosine similarity score")
    threshold: float = Field(..., description="Threshold used for verification")
    user_id: str
    # Phase 2 additions (optional until implemented)
    spoof_score: Optional[float] = Field(None, ge=0.0, le=1.0, description="Probability of spoofed audio")
    is_spoof: Optional[bool] = None
    # Phase 3 additions (optional until implemented)
    transcript: Optional[str] = None
    phrase_match: Optional[bool] = None
    # Session info
    session_token: Optional[str] = Field(None, description="JWT token valid for session_ttl_minutes")
    session_expires_at: Optional[datetime] = None


class VerificationResponse(BaseModel):
    """Response model for verification result."""

    success: bool = True
    data: VerificationData
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class VerificationError(BaseModel):
    """Error response for verification failures."""

    success: bool = False
    error: str
    error_code: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# Challenge-Response models (Phase 3)

class ChallengeRequest(BaseModel):
    """Request to generate a new challenge phrase."""

    user_id: str = Field(..., description="User ID requesting challenge")


class ChallengeData(BaseModel):
    """Data for challenge response."""

    challenge_id: UUID
    phrase: str = Field(..., description="Phrase user must speak")
    expires_at: datetime
    user_id: str


class ChallengeResponse(BaseModel):
    """Response with challenge phrase."""

    success: bool = True
    data: ChallengeData
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ChallengeVerificationRequest(BaseModel):
    """Request to verify against a challenge."""

    user_id: str
    challenge_id: UUID
    # Note: audio file is handled separately via multipart form
