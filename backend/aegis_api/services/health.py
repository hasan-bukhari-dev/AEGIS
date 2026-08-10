from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from aegis_api.core.config import APP_NAME, APP_VERSION, get_settings


class HealthService:
    def status(self, db: Session) -> dict:
        db.execute(text("SELECT 1"))
        settings = get_settings()
        return {
            "status": "ok",
            "application": APP_NAME,
            "version": APP_VERSION,
            "environment": settings.environment,
            "database": "ok",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
