from collections.abc import Iterator

import sqlalchemy
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings

# One synchronous Engine per process (API, worker, import, Alembic).
engine = sqlalchemy.create_engine(settings.database_url, pool_pre_ping=True)

SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one Session per request, closed after it."""
    with SessionLocal() as session:
        yield session
