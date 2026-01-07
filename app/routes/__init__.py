"""API route handlers."""

from app.routes.health import router as health_router
from app.routes.enroll import router as enroll_router
from app.routes.verify import router as verify_router

__all__ = [
    "health_router",
    "enroll_router",
    "verify_router",
]
