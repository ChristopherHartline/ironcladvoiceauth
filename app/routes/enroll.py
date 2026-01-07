"""Voice enrollment endpoints."""

import logging
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, Form, UploadFile, HTTPException

from app.config import get_settings
from app.models.enrollment import EnrollmentData, EnrollmentResponse, EnrollmentError
from app.services.speaker_service import SpeakerService
from app.services.storage_service import StorageService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/voice", tags=["enrollment"])

# Services (will be properly injected in main.py via dependency injection)
speaker_service = SpeakerService()
storage_service = StorageService()


@router.post("/enroll", response_model=EnrollmentResponse)
async def enroll_voice(
    audio: UploadFile = File(..., description="Audio file (WAV preferred, 10-60 seconds)"),
    user_id: str = Form(..., min_length=1, max_length=255, description="Unique user identifier"),
    display_name: Optional[str] = Form(None, max_length=255, description="Human-readable name"),
):
    """
    Enroll a user's voiceprint.

    Accepts an audio file containing 10-60 seconds of speech.
    Creates a 256-dimensional embedding that uniquely identifies the speaker.

    If the user already has an enrollment, it will be replaced.
    """
    settings = get_settings()

    # Validate file type
    if audio.content_type and not audio.content_type.startswith("audio/"):
        raise HTTPException(
            status_code=400,
            detail={
                "success": False,
                "error": f"Invalid file type: {audio.content_type}. Expected audio file.",
                "error_code": "INVALID_FILE_TYPE",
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
        # Validate audio duration
        is_valid, error_msg, duration = speaker_service.validate_audio(tmp_path)
        if not is_valid:
            raise HTTPException(
                status_code=400,
                detail={
                    "success": False,
                    "error": error_msg,
                    "error_code": "INVALID_AUDIO",
                    "timestamp": datetime.utcnow().isoformat(),
                }
            )

        # Get audio info
        audio_info = speaker_service.get_audio_info(tmp_path)

        # Generate embedding
        logger.info(f"Creating voiceprint for user_id={user_id}")
        embedding = speaker_service.create_embedding(tmp_path)

        # Save to storage
        record = await storage_service.save_enrollment(
            user_id=user_id,
            embedding=embedding,
            audio_duration=duration,
            sample_rate=audio_info["sample_rate"],
            display_name=display_name,
        )

        return EnrollmentResponse(
            success=True,
            data=EnrollmentData(
                enrollment_id=record.id,
                user_id=record.user_id,
                display_name=record.display_name,
                created_at=record.created_at,
                audio_duration_seconds=record.audio_duration_seconds,
            ),
            timestamp=datetime.utcnow(),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Enrollment failed for user_id={user_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "success": False,
                "error": f"Enrollment failed: {str(e)}",
                "error_code": "ENROLLMENT_FAILED",
                "timestamp": datetime.utcnow().isoformat(),
            }
        )
    finally:
        # Clean up temp file
        try:
            tmp_path.unlink()
        except Exception:
            pass


@router.get("/enrollments/{user_id}")
async def get_enrollment(user_id: str):
    """Get enrollment status for a user."""
    record = await storage_service.get_enrollment(user_id)

    if record is None:
        raise HTTPException(
            status_code=404,
            detail={
                "success": False,
                "error": f"No enrollment found for user_id={user_id}",
                "error_code": "USER_NOT_ENROLLED",
                "timestamp": datetime.utcnow().isoformat(),
            }
        )

    return {
        "success": True,
        "data": {
            "enrollment_id": str(record.id),
            "user_id": record.user_id,
            "display_name": record.display_name,
            "created_at": record.created_at.isoformat(),
            "audio_duration_seconds": record.audio_duration_seconds,
            "is_active": record.is_active,
        },
        "timestamp": datetime.utcnow().isoformat(),
    }


@router.delete("/enrollments/{user_id}")
async def delete_enrollment(user_id: str):
    """Delete (deactivate) a user's enrollment."""
    deleted = await storage_service.delete_enrollment(user_id)

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail={
                "success": False,
                "error": f"No enrollment found for user_id={user_id}",
                "error_code": "USER_NOT_ENROLLED",
                "timestamp": datetime.utcnow().isoformat(),
            }
        )

    return {
        "success": True,
        "data": {
            "message": f"Enrollment deleted for user_id={user_id}",
            "user_id": user_id,
        },
        "timestamp": datetime.utcnow().isoformat(),
    }
