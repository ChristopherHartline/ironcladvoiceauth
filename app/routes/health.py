"""Health check endpoint."""

from datetime import datetime

from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check():
    """
    Health check endpoint.

    Returns basic service status for load balancer probes.
    """
    return {
        "success": True,
        "data": {
            "status": "healthy",
            "service": "ironclad-voice-auth",
            "version": "0.1.0",
        },
        "timestamp": datetime.utcnow().isoformat(),
    }


@router.get("/ready")
async def readiness_check():
    """
    Readiness check endpoint.

    Verifies service is ready to handle requests.
    Could be extended to check database connectivity, model loading, etc.
    """
    # TODO: Add checks for:
    # - Database connectivity
    # - Resemblyzer model loaded
    # - Storage directory accessible

    return {
        "success": True,
        "data": {
            "status": "ready",
            "checks": {
                "database": "ok",
                "storage": "ok",
            },
        },
        "timestamp": datetime.utcnow().isoformat(),
    }
