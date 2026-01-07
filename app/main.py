"""
IRONCLAD Voice Authentication Service

FastAPI application for speaker verification and voice-based authentication.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routes import health_router, enroll_router, verify_router
from app.services.storage_service import StorageService

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    settings = get_settings()

    # Startup
    logger.info(f"Starting {settings.app_name} v0.1.0")
    logger.info(f"Environment: {settings.app_env}")
    logger.info(f"Debug mode: {settings.debug}")

    # Initialize storage
    storage = StorageService()
    await storage.initialize()

    # Pre-warm Resemblyzer (optional, speeds up first request)
    if not settings.is_production:
        logger.info("Development mode: Skipping model pre-load")
    else:
        logger.info("Production mode: Pre-loading models...")
        # Import triggers model loading
        from app.services.speaker_service import _get_encoder
        _get_encoder()

    yield

    # Shutdown
    logger.info("Shutting down voice auth service")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        description="Voice-based authentication for IRONCLAD infrastructure operations",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if settings.debug else None,
        redoc_url="/redoc" if settings.debug else None,
    )

    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include routers
    app.include_router(health_router)
    app.include_router(enroll_router)
    app.include_router(verify_router)

    return app


# Create app instance
app = create_app()


@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "service": "IRONCLAD Voice Authentication",
        "version": "0.1.0",
        "docs": "/docs",
        "health": "/health",
        "endpoints": {
            "enroll": "POST /api/voice/enroll",
            "verify": "POST /api/voice/verify",
            "verify_token": "POST /api/voice/verify-token",
        },
    }


if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_level=settings.log_level.lower(),
    )
