"""SQLite-first session configuration shared by the API and Alembic."""

from collections.abc import Iterator
from functools import lru_cache
import os
from pathlib import Path

from sqlalchemy import create_engine, event, update
from sqlalchemy.engine import Engine, URL, make_url
from sqlalchemy.orm import Session

from app.db.models import Company

SQLITE_PATH = Path(__file__).resolve().parents[3] / "data" / "nexora.sqlite3"


def database_url() -> URL:
    configured_url = os.environ.get("NEXORA_DATABASE_URL")
    if configured_url is not None:
        return make_url(configured_url)
    return URL.create("sqlite", database=str(SQLITE_PATH))


def create_database_engine(url: str | URL) -> Engine:
    parsed_url = make_url(url)
    if parsed_url.get_backend_name() != "sqlite":
        return create_engine(parsed_url)

    engine = create_engine(parsed_url, connect_args={"autocommit": False})

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        autocommit = connection.autocommit
        connection.autocommit = True
        try:
            cursor = connection.cursor()
            try:
                cursor.execute("PRAGMA foreign_keys=ON")
            finally:
                cursor.close()
        finally:
            connection.autocommit = autocommit

    return engine


@lru_cache(maxsize=1)
def _default_engine() -> Engine:
    return create_database_engine(database_url())


def new_session() -> Session:
    return Session(_default_engine())


def get_session() -> Iterator[Session]:
    with new_session() as session:
        yield session


def lock_company(session: Session, company_id) -> bool:
    """Serialize import and detector writes for a company until transaction end."""
    result = session.execute(update(Company).where(Company.id == company_id).values(
        id=Company.id, updated_at=Company.updated_at,
    ))
    return result.rowcount == 1
