from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


def make_engine(url: str):
    is_sqlite = url.startswith("sqlite")
    # No upper limit on SQLite connections (they are file handles): with a full pool, requests that hold a connection
    # wait for a thread while the threads wait for a connection, and the API stands still (found by scripts/load_test.py).
    eng = create_engine(url, **({"connect_args": {"check_same_thread": False, "timeout": 30}, "pool_size": 20,
                                 "max_overflow": -1} if is_sqlite else {}))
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
# Hot worker and analytics queries; IF NOT EXISTS also upgrades databases made before these existed.
HOT_INDEXES = [
    "CREATE INDEX IF NOT EXISTS ix_tasks_status_due ON tasks (status, due_at)",
    "CREATE INDEX IF NOT EXISTS ix_notifications_status ON notifications (delivery_status)",
    "CREATE INDEX IF NOT EXISTS ix_alerts_status ON alerts (status)",
    "CREATE INDEX IF NOT EXISTS ix_events_incident_type ON incident_events (incident_id, event_type)",
    "CREATE INDEX IF NOT EXISTS ix_events_type ON incident_events (event_type)",
]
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
            for ddl in APPEND_ONLY_DDL + HOT_INDEXES:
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
