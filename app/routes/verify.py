"""Voice verification endpoints."""

import logging
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, File, Form, UploadFile, HTTPException
from jose import jwt

from app.config import get_settings
from app.models.verification import VerificationData, VerificationResponse
from app.services.speaker_service import SpeakerService
from app.services.storage_service import StorageService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/voice", tags=["verification"])

# Services
speaker_service = SpeakerService()
storage_service = StorageService()


def create_session_token(user_id: str, settings) -> tuple[str, datetime]:
    """Create a JWT session token valid for configured TTL."""
    expires_at = datetime.utcnow() + timedelta(minutes=settings.session_ttl_minutes)
    payload = {
        "sub": user_id,
        "type": "voice_auth_session",
        "exp": expires_at,
        "iat": datetime.utcnow(),
    }
    token = jwt.encode(payload, settings.secret_key, algorithm="HS256")
    return token, expires_at


@router.post("/verify", response_model=VerificationResponse)
async def verify_voice(
    audio: UploadFile = File(..., description="Audio file for verification"),
    user_id: str = Form(..., min_length=1, max_length=255, description="User ID to verify against"),
):
    """
    Verify a speaker against their enrolled voiceprint.

    Compares the provided audio against the stored enrollment embedding.
    Returns similarity score and verification result.

    If verified, returns a session token valid for 15 minutes.
    """
    settings = get_settings()

    # Check if user is enrolled
    enrollment = await storage_service.get_enrollment(user_id)
    if enrollment is None:
        raise HTTPException(
            status_code=404,
            detail={
                "success": False,
                "error": f"User not enrolled: {user_id}",
                "error_code": "USER_NOT_ENROLLED",
                "timestamp": datetime.utcnow().isoformat(),
            }
        )

    # Load stored embedding
    stored_embedding = await storage_service.get_embedding(user_id)
    if stored_embedding is None:
        raise HTTPException(
            status_code=500,
            detail={
                "success": False,
                "error": "Failed to load stored voiceprint",
                "error_code": "EMBEDDING_LOAD_FAILED",
                "timestamp": datetime.utcnow().isoformat(),
            }
        )

    # Save uploaded file temporarily
    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            content = await audio.read()
            tmp.write(content)
            tmp_path = Path(tmp.name)
    except Exception as e:
        logger.error(f"Failed to save uploaded file: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "success": False,
                "error": "Failed to process uploaded file",
                "error_code": "FILE_PROCESSING_ERROR",
                "timestamp": datetime.utcnow().isoformat(),
            }
        )

    try:
        # Validate audio (can be shorter for verification)
        is_valid, error_msg, duration = speaker_service.validate_audio(tmp_path)

        # For verification, we allow shorter clips (5 seconds)
        if duration is not None and duration < 5:
            raise HTTPException(
                status_code=400,
                detail={
                    "success": False,
                    "error": f"Audio too short for verification: {duration:.1f}s (minimum: 5s)",
                    "error_code": "AUDIO_TOO_SHORT",
                    "timestamp": datetime.utcnow().isoformat(),
                }
            )

        # Perform verification
        logger.info(f"Verifying voice for user_id={user_id}")
        is_verified, similarity = speaker_service.verify(
            audio_path=tmp_path,
            enrollment_embedding=stored_embedding,
            threshold=settings.similarity_threshold,
        )

        # Create session token if verified
        session_token = None
        session_expires_at = None
        if is_verified:
            session_token, session_expires_at = create_session_token(user_id, settings)
            logger.info(f"Verification successful for user_id={user_id}, session created")
        else:
            logger.warning(f"Verification failed for user_id={user_id}, similarity={similarity:.4f}")

        return VerificationResponse(
            success=True,
            data=VerificationData(
                verified=is_verified,
                similarity=similarity,
                threshold=settings.similarity_threshold,
                user_id=user_id,
                session_token=session_token,
                session_expires_at=session_expires_at,
            ),
            timestamp=datetime.utcnow(),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Verification failed for user_id={user_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "success": False,
                "error": f"Verification failed: {str(e)}",
                "error_code": "VERIFICATION_FAILED",
                "timestamp": datetime.utcnow().isoformat(),
            }
        )
    finally:
        # Clean up temp file
        try:
            tmp_path.unlink()
        except Exception:
            pass


@router.post("/verify-token")
async def verify_session_token(token: str = Form(...)):
    """
    Verify a session token is still valid.

    Used by middleware to check if a voice-authenticated session is active.
    """
    settings = get_settings()

    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])

        if payload.get("type") != "voice_auth_session":
            raise HTTPException(
                status_code=401,
                detail={
                    "success": False,
                    "error": "Invalid token type",
                    "error_code": "INVALID_TOKEN_TYPE",
                    "timestamp": datetime.utcnow().isoformat(),
                }
            )

        return {
            "success": True,
            "data": {
                "valid": True,
                "user_id": payload.get("sub"),
                "expires_at": datetime.fromtimestamp(payload.get("exp")).isoformat(),
            },
            "timestamp": datetime.utcnow().isoformat(),
        }

    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=401,
            detail={
                "success": False,
                "error": "Session token expired",
                "error_code": "TOKEN_EXPIRED",
                "timestamp": datetime.utcnow().isoformat(),
            }
        )
    except jwt.JWTError as e:
        raise HTTPException(
            status_code=401,
            detail={
                "success": False,
                "error": f"Invalid token: {str(e)}",
                "error_code": "INVALID_TOKEN",
                "timestamp": datetime.utcnow().isoformat(),
            }
        )
