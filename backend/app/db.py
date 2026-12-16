from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


def make_engine(url: str):
    is_sqlite = url.startswith("sqlite")
    eng = create_engine(url, connect_args={"check_same_thread": False, "timeout": 30} if is_sqlite else {})
    if is_sqlite:
        @event.listens_for(eng, "connect")
        def _pragmas(dbapi_conn, _rec) -> None:
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA synchronous=NORMAL")
            cur.close()
    return eng


engine = make_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

# DB-level guard: incident_events is append-only.
APPEND_ONLY_DDL = [
    """CREATE TRIGGER IF NOT EXISTS incident_events_no_update BEFORE UPDATE ON incident_events
       BEGIN SELECT RAISE(ABORT, 'incident_events is append-only'); END""",
    """CREATE TRIGGER IF NOT EXISTS incident_events_no_delete BEFORE DELETE ON incident_events
       BEGIN SELECT RAISE(ABORT, 'incident_events is append-only'); END""",
]


def init_db(eng=None) -> None:
    from app import models  # noqa: F401  (register tables)

    eng = eng or engine
    Base.metadata.create_all(eng)
    if eng.url.get_backend_name() == "sqlite":
        with eng.begin() as conn:
            for ddl in APPEND_ONLY_DDL:
                conn.exec_driver_sql(ddl)
            # create_all never alters a table, so databases made before M8 need the new column.
            if "parent_id" not in {c[1] for c in conn.exec_driver_sql("PRAGMA table_info(incidents)")}:
                conn.exec_driver_sql("ALTER TABLE incidents ADD COLUMN parent_id INTEGER REFERENCES incidents(id)")


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
