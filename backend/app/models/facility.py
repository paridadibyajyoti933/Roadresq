from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Facility(Base):
    __tablename__ = "facilities"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(160))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    capability_tags: Mapped[list] = mapped_column(JSON, default=list)  # TRAUMA_CENTRE|NEURO|BLOOD_BANK|ICU
    scheme_designated: Mapped[bool] = mapped_column(Boolean, default=False)
    contact_ref: Mapped[str | None] = mapped_column(String(80))
    source: Mapped[str] = mapped_column(String(200))
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True)


class FacilityReferral(Base):
    __tablename__ = "facility_referrals"

    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"), index=True)
    facility_id: Mapped[int] = mapped_column(ForeignKey("facilities.id"))
    contacted_at: Mapped[datetime] = mapped_column(DateTime)
    contacted_by: Mapped[str] = mapped_column(String(64))
    response_at: Mapped[datetime | None] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(10), default="PENDING")  # PENDING|ACCEPTED|REJECTED
    reason: Mapped[str | None] = mapped_column(Text)
    team_ready_at: Mapped[datetime | None] = mapped_column(DateTime)
    selected: Mapped[bool] = mapped_column(Boolean, default=True)
    eta_s: Mapped[float | None] = mapped_column(Float)
    handover_at: Mapped[datetime | None] = mapped_column(DateTime)
    handover_confirmed_by: Mapped[str | None] = mapped_column(String(64))
    mist_mechanism: Mapped[str | None] = mapped_column(Text)
    mist_injuries: Mapped[str | None] = mapped_column(Text)
    mist_signs: Mapped[str | None] = mapped_column(Text)
    mist_treatment: Mapped[str | None] = mapped_column(Text)
    mist_submitted_at: Mapped[datetime | None] = mapped_column(DateTime)
