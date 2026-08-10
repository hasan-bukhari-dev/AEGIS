"""Standalone AEGIS Core entry point for the packaged Windows sidecar."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config

from aegis_api.core.config import get_settings
from aegis_api.main import app


def _bundle_root() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))


def migrate() -> None:
    settings = get_settings()
    cfg = Config()
    cfg.set_main_option("script_location", str(_bundle_root() / "alembic"))
    cfg.set_main_option("sqlalchemy.url", settings.database_url)
    command.upgrade(cfg, "head")


def main() -> int:
    os.environ.setdefault("AEGIS_ENVIRONMENT", "production")
    settings = get_settings()
    migrate()
    uvicorn.run(
        app,
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level.lower(),
        access_log=False,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
