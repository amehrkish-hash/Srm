"""Database engine and session lifecycle, with paths anchored to the project root."""

import os
from pathlib import Path
from contextlib import contextmanager
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from .models import Base

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "srm_agent.db"
_raw_database_url = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH.as_posix()}")

# Resolve relative SQLite paths against the repository root, not the current shell directory.
if _raw_database_url.startswith("sqlite:///") and not _raw_database_url.startswith("sqlite:////"):
    _relative = _raw_database_url.removeprefix("sqlite:///")
    if _relative and _relative != ":memory:" and not Path(_relative).is_absolute():
        _raw_database_url = f"sqlite:///{(PROJECT_ROOT / _relative).resolve().as_posix()}"
DATABASE_URL = _raw_database_url

if DATABASE_URL.startswith("sqlite:///") and ":memory:" not in DATABASE_URL:
    Path(DATABASE_URL.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
connect_args = {"check_same_thread": False, "timeout": 30} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True, echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)


def init_db() -> None:
    """Create missing tables. Existing user and business data are never deleted."""
    Base.metadata.create_all(bind=engine)


@contextmanager
def get_db() -> Session:
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_db_session() -> Session:
    """Return a session for explicit dependency-managed use; caller must close it."""
    return SessionLocal()
