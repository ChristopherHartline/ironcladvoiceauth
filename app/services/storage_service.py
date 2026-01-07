"""Storage service for voiceprint persistence."""

import logging
from datetime import datetime
from pathlib import Path
from typing import Optional, List
from uuid import UUID, uuid4
import json

import aiosqlite
import numpy as np

from app.config import get_settings
from app.models.enrollment import EnrollmentRecord

logger = logging.getLogger(__name__)


class StorageService:
    """Service for persisting voiceprints and enrollment data."""

    def __init__(self):
        self.settings = get_settings()
        self._db_path = self._get_db_path()
        self._embedding_dir = Path(self.settings.voiceprint_storage_path) / "embeddings"

    def _get_db_path(self) -> Path:
        """Extract database path from URL."""
        # Handle sqlite+aiosqlite:///./path format
        url = self.settings.database_url
        if ":///" in url:
            path_part = url.split(":///")[-1]
            return Path(path_part)
        return Path("./data/voiceprints/voice_auth.db")

    async def initialize(self):
        """Initialize database schema and directories."""
        # Ensure directories exist
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._embedding_dir.mkdir(parents=True, exist_ok=True)

        # Create tables
        async with aiosqlite.connect(str(self._db_path)) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS enrollments (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL UNIQUE,
                    display_name TEXT,
                    embedding_path TEXT NOT NULL,
                    audio_duration_seconds REAL NOT NULL,
                    sample_rate INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 1
                )
            """)
            await db.execute("""
                CREATE INDEX IF NOT EXISTS idx_enrollments_user_id
                ON enrollments(user_id)
            """)
            await db.commit()

        logger.info(f"Database initialized at {self._db_path}")

    async def save_enrollment(
        self,
        user_id: str,
        embedding: np.ndarray,
        audio_duration: float,
        sample_rate: int,
        display_name: Optional[str] = None,
    ) -> EnrollmentRecord:
        """
        Save a new enrollment or update existing one.

        Args:
            user_id: Unique user identifier
            embedding: 256-dim numpy array
            audio_duration: Duration of enrollment audio in seconds
            sample_rate: Audio sample rate
            display_name: Optional human-readable name

        Returns:
            EnrollmentRecord with saved data
        """
        enrollment_id = uuid4()
        now = datetime.utcnow()

        # Save embedding to file
        embedding_filename = f"{enrollment_id}.npy"
        embedding_path = self._embedding_dir / embedding_filename
        np.save(str(embedding_path), embedding)

        record = EnrollmentRecord(
            id=enrollment_id,
            user_id=user_id,
            display_name=display_name,
            embedding_path=str(embedding_path),
            audio_duration_seconds=audio_duration,
            sample_rate=sample_rate,
            created_at=now,
            updated_at=now,
            is_active=True,
        )

        async with aiosqlite.connect(str(self._db_path)) as db:
            # Delete existing enrollment for user (re-enrollment)
            await db.execute(
                "DELETE FROM enrollments WHERE user_id = ?",
                (user_id,)
            )

            await db.execute(
                """
                INSERT INTO enrollments
                (id, user_id, display_name, embedding_path, audio_duration_seconds,
                 sample_rate, created_at, updated_at, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(record.id),
                    record.user_id,
                    record.display_name,
                    record.embedding_path,
                    record.audio_duration_seconds,
                    record.sample_rate,
                    record.created_at.isoformat(),
                    record.updated_at.isoformat(),
                    1 if record.is_active else 0,
                )
            )
            await db.commit()

        logger.info(f"Saved enrollment for user_id={user_id}, id={enrollment_id}")
        return record

    async def get_enrollment(self, user_id: str) -> Optional[EnrollmentRecord]:
        """Get enrollment record for a user."""
        async with aiosqlite.connect(str(self._db_path)) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM enrollments WHERE user_id = ? AND is_active = 1",
                (user_id,)
            ) as cursor:
                row = await cursor.fetchone()

        if row is None:
            return None

        return EnrollmentRecord(
            id=UUID(row["id"]),
            user_id=row["user_id"],
            display_name=row["display_name"],
            embedding_path=row["embedding_path"],
            audio_duration_seconds=row["audio_duration_seconds"],
            sample_rate=row["sample_rate"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
            is_active=bool(row["is_active"]),
        )

    async def get_embedding(self, user_id: str) -> Optional[np.ndarray]:
        """Load embedding for a user."""
        record = await self.get_enrollment(user_id)
        if record is None:
            return None

        embedding_path = Path(record.embedding_path)
        if not embedding_path.exists():
            logger.error(f"Embedding file not found: {embedding_path}")
            return None

        return np.load(str(embedding_path))

    async def delete_enrollment(self, user_id: str) -> bool:
        """Soft delete an enrollment."""
        async with aiosqlite.connect(str(self._db_path)) as db:
            cursor = await db.execute(
                "UPDATE enrollments SET is_active = 0, updated_at = ? WHERE user_id = ?",
                (datetime.utcnow().isoformat(), user_id)
            )
            await db.commit()
            return cursor.rowcount > 0

    async def list_enrollments(self, active_only: bool = True) -> List[EnrollmentRecord]:
        """List all enrollments."""
        query = "SELECT * FROM enrollments"
        if active_only:
            query += " WHERE is_active = 1"
        query += " ORDER BY created_at DESC"

        async with aiosqlite.connect(str(self._db_path)) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(query) as cursor:
                rows = await cursor.fetchall()

        return [
            EnrollmentRecord(
                id=UUID(row["id"]),
                user_id=row["user_id"],
                display_name=row["display_name"],
                embedding_path=row["embedding_path"],
                audio_duration_seconds=row["audio_duration_seconds"],
                sample_rate=row["sample_rate"],
                created_at=datetime.fromisoformat(row["created_at"]),
                updated_at=datetime.fromisoformat(row["updated_at"]),
                is_active=bool(row["is_active"]),
            )
            for row in rows
        ]

    async def user_exists(self, user_id: str) -> bool:
        """Check if a user has an active enrollment."""
        record = await self.get_enrollment(user_id)
        return record is not None
