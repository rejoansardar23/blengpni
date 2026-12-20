"""FastAPI SQLAlchemy session dependency for Blengpni production routers."""

from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy.orm import Session


def get_blengpni_db() -> Iterator[Session]:
    """Yield a live SQLAlchemy Session from Open WebUI's configured database engine."""
    from open_webui.internal.db import SessionLocal

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
