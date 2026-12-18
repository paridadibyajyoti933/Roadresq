from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"), index=True)
    key: Mapped[str] = mapped_column(String(40))
    owner_role: Mapped[str] = mapped_column(String(16))
    title: Mapped[str] = mapped_column(String(200))
    priority: Mapped[str | None] = mapped_column(String(4))
    required: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(16), default="PENDING")  # PENDING|IN_PROGRESS|DONE|BLOCKED|NOT_APPLICABLE
    created_at: Mapped[datetime] = mapped_column(DateTime)
    due_at: Mapped[datetime | None] = mapped_column(DateTime)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    completed_by: Mapped[str | None] = mapped_column(String(64))
    completion_evidence: Mapped[str | None] = mapped_column(Text)
    escalation_level: Mapped[int] = mapped_column(Integer, default=0)
    sla_key: Mapped[str | None] = mapped_column(String(40))
    assignment_id: Mapped[int | None] = mapped_column(ForeignKey("resource_assignments.id"))
    referral_id: Mapped[int | None] = mapped_column(ForeignKey("facility_referrals.id"))


class Escalation(Base):
    __tablename__ = "escalations"

    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"), index=True)
    task_id: Mapped[int | None] = mapped_column(ForeignKey("tasks.id"))
    sla_key: Mapped[str | None] = mapped_column(String(40))
    level: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    target_role: Mapped[str] = mapped_column(String(16))
    reason: Mapped[str] = mapped_column(Text)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime)
    resolution: Mapped[str | None] = mapped_column(Text)


class ClientAction(Base):
    """One row per crew action that came with a key, so a replay after lost connectivity is recognised."""

    __tablename__ = "client_actions"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey("resource_assignments.id"))
    action: Mapped[str] = mapped_column(String(16))
    occurred_at: Mapped[datetime | None] = mapped_column(DateTime)  # time on the crew device, not trusted
    received_at: Mapped[datetime] = mapped_column(DateTime)


class Notification(Base):
    """SIMULATED notification adapter records. Nothing is sent to real people."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int | None] = mapped_column(ForeignKey("incidents.id"), index=True)
    channel: Mapped[str] = mapped_column(String(20))  # SIM_PUSH|SIM_SMS
    recipient_role: Mapped[str] = mapped_column(String(16))
    recipient_ref: Mapped[str | None] = mapped_column(String(64))
    message_type: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    delivery_status: Mapped[str] = mapped_column(String(12), default="QUEUED")  # QUEUED|SENT|DELIVERED|FAILED|ACKED|CANCELLED


class RouteRecord(Base):
    __tablename__ = "route_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int | None] = mapped_column(ForeignKey("incidents.id"), index=True)
    purpose: Mapped[str] = mapped_column(String(20))  # candidates|facility|assignment
    provider: Mapped[str] = mapped_column(String(40))
    computed_at: Mapped[datetime] = mapped_column(DateTime)
    search_ms: Mapped[float] = mapped_column(Float)
    snap_distance_m: Mapped[float | None] = mapped_column(Float)
    targets: Mapped[int] = mapped_column(Integer, default=1)
    result: Mapped[dict | None] = mapped_column(JSON)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(16))
    display_name: Mapped[str] = mapped_column(String(120))
    resource_id: Mapped[int | None] = mapped_column(ForeignKey("resources.id"))
    facility_id: Mapped[int | None] = mapped_column(ForeignKey("facilities.id"))


class Metric(Base):
    __tablename__ = "metrics"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(40), index=True)
    value_ms: Mapped[float] = mapped_column(Float)
    at: Mapped[datetime] = mapped_column(DateTime)
    labels: Mapped[dict | None] = mapped_column(JSON)


class Alert(Base):
    """Team notification for the demo (R12): "[DEMO]" + case ID + link only, allowlisted numbers only."""

    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    trigger: Mapped[str] = mapped_column(String(40))
    incident_id: Mapped[int | None] = mapped_column(Integer, index=True)
    channel: Mapped[str] = mapped_column(String(20))  # simulated|whatsapp|sms
    recipient: Mapped[str] = mapped_column(String(40))  # masked in API output
    text: Mapped[str] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(12), default="QUEUED")  # QUEUED|SENT|DELIVERED|FAILED|BLOCKED
    sent_at: Mapped[datetime | None] = mapped_column(DateTime)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime)
    note: Mapped[str | None] = mapped_column(String(300))
    fallback_of: Mapped[int | None] = mapped_column(Integer)


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[str] = mapped_column(Text)


class AuditLog(Base):
    """Admin changes: who, when, old and new value."""

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime)
    actor: Mapped[str] = mapped_column(String(64))
    target: Mapped[str] = mapped_column(String(80))
    old_value: Mapped[str | None] = mapped_column(Text)
    new_value: Mapped[str | None] = mapped_column(Text)


class Media(Base):
    """Citizen photo or voice note. Stored outside the web root; served only to staff via the API."""

    __tablename__ = "media"

    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"), index=True)
    kind: Mapped[str] = mapped_column(String(8))  # photo|voice
    mime: Mapped[str] = mapped_column(String(30))
    size: Mapped[int] = mapped_column(Integer)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    filename: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    transcript: Mapped[str | None] = mapped_column(Text)  # typed by a person; never automatic (R13)
    transcript_by: Mapped[str | None] = mapped_column(String(64))


class Camera(Base):
    """SIMULATED demo camera: plays a recorded clip on a loop. Never a live feed (R15)."""

    __tablename__ = "cameras"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(24), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    road: Mapped[str] = mapped_column(String(120))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    heading: Mapped[int] = mapped_column(Integer)  # view direction, degrees from north
    status: Mapped[str] = mapped_column(String(10), default="ONLINE")  # ONLINE|OFFLINE|DEGRADED
    clip: Mapped[str] = mapped_column(String(40))
    source_type: Mapped[str] = mapped_column(String(20), default="SIMULATED_CLIP")  # SIMULATED_CLIP|HLS|MJPEG
    detections: Mapped[bool] = mapped_column(Boolean, default=False)
    started_at: Mapped[datetime] = mapped_column(DateTime)  # timeline origin of the looping clip
    last_frame_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_lead_at: Mapped[datetime | None] = mapped_column(DateTime)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True)
