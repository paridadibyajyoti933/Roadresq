from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[int] = mapped_column(primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    received_at: Mapped[datetime] = mapped_column(DateTime)
    source_type: Mapped[str] = mapped_column(String(20))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    location_text: Mapped[str | None] = mapped_column(String(300))
    highway_ref: Mapped[str | None] = mapped_column(String(60))
    location_confidence: Mapped[str] = mapped_column(String(10), default="MEDIUM")  # HIGH|MEDIUM|LOW
    reported_injured_count: Mapped[int] = mapped_column(Integer, default=0)
    patients_count: Mapped[int] = mapped_column(Integer, default=1)
    description: Mapped[str | None] = mapped_column(Text)
    source_payload: Mapped[dict | None] = mapped_column(JSON)  # raw adapter payload, synthetic
    verification_status: Mapped[str] = mapped_column(String(12), default="UNVERIFIED")
    priority: Mapped[str | None] = mapped_column(String(4))
    priority_reason: Mapped[str | None] = mapped_column(Text)
    workflow_state: Mapped[str] = mapped_column(String(24), default="RECEIVED", index=True)
    dup_of_id: Mapped[int | None] = mapped_column(ForeignKey("incidents.id"))
    dup_status: Mapped[str] = mapped_column(String(20), default="NONE")  # NONE|FLAGGED|CONFIRMED|DISMISSED
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("incidents.id"))  # same crash, another patient
    disposition: Mapped[str | None] = mapped_column(Text)
    closure_exception: Mapped[str | None] = mapped_column(Text)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime)


class IncidentEvent(Base):
    """APPEND-ONLY. Enforced by ORM guard (services/events.py) and SQLite triggers (db.py)."""

    __tablename__ = "incident_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"), index=True)
    at: Mapped[datetime] = mapped_column(DateTime)
    actor: Mapped[str] = mapped_column(String(64))
    role: Mapped[str] = mapped_column(String(16))
    event_type: Mapped[str] = mapped_column(String(40))
    field: Mapped[str | None] = mapped_column(String(40))
    prev_value: Mapped[str | None] = mapped_column(Text)
    new_value: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(24), default="api")
    note: Mapped[str | None] = mapped_column(Text)
    data: Mapped[dict | None] = mapped_column(JSON)
