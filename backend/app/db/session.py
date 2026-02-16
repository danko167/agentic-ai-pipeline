"""
SQLAlchemy 2.0+ session/engine setup (sync).

Goals:
- Production-grade defaults for PostgreSQL (pooling, pre-ping, recycle)
- Still works with SQLite for local demos
- Provides both FastAPI dependency and a context manager for scripts

Notes:
- This is the *sync* SQLAlchemy pattern (not async).
- Use `DATABASE_URL` like:
    - sqlite:///./app.db
    - postgresql+psycopg://user:pass@host:5432/dbname
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings


def _is_sqlite(url: str) -> bool:
    # Covers: sqlite:///..., sqlite:///:memory:
    return url.startswith("sqlite")


def build_engine(database_url: str) -> Engine:
    """
    Create a SQLAlchemy Engine with sensible defaults.

    - SQLite: uses check_same_thread=False (common for web apps / multi-threaded dev servers)
    - Postgres/MySQL/etc: enables pre-ping + pooling settings suitable for production
    """
    if _is_sqlite(database_url):
        # SQLite defaults:
        # - Use check_same_thread=False for typical web usage / dev servers.
        # - Pool settings generally don't apply meaningfully to SQLite.
        return create_engine(
            database_url,
            connect_args={"check_same_thread": False},
            # echo=settings.SQLALCHEMY_ECHO  # if you have this in settings
        )

    # Production-ish defaults for networked DBs (Postgres, MySQL, etc.)
    # pool_pre_ping: avoids "stale connection" errors
    # pool_recycle: recycle connections to avoid idle timeouts
    # pool_size/max_overflow: tune based on deployment
    return create_engine(
        database_url,
        pool_pre_ping=True,
        pool_recycle=1800,   # 30 min
        pool_size=10,
        max_overflow=20,
        # echo=settings.SQLALCHEMY_ECHO  # if you have this in settings
    )


engine: Engine = build_engine(settings.DATABASE_URL)

# SQLAlchemy 2.0 style session factory
SessionLocal = sessionmaker(
    bind=engine,
    class_=Session,
    autoflush=False,
    autocommit=False,       # explicit commits
    expire_on_commit=False, # common “modern” setting to avoid surprise lazy-loads after commit
)


def get_db() -> Iterator[Session]:
    """
    FastAPI dependency that yields a DB session and guarantees cleanup.

    Usage:
        from fastapi import Depends
        from sqlalchemy.orm import Session

        @app.get("/...")
        def handler(db: Session = Depends(get_db)):
            ...
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def db_session() -> Iterator[Session]:
    """
    Context-managed session for scripts / background jobs / CLIs.

    Example:
        with db_session() as db:
            db.add(obj)
            db.commit()
    """
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
