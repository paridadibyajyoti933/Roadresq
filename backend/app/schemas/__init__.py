"""Request bodies. Every input is validated here."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SourceType = Literal["CITIZEN_SOS", "OPERATOR", "SENSOR_MSD", "AIS140_SOS", "SIM_112", "RESPONDER"]
Reason = Field(min_length=3, max_length=1000)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginIn(Strict):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=200)


class IncidentCreate(Strict):
    idempotency_key: str = Field(min_length=8, max_length=128)
    source_type: SourceType = "OPERATOR"
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    location_text: str | None = Field(None, max_length=300)
    highway_ref: str | None = Field(None, max_length=60)
    location_confidence: Literal["HIGH", "MEDIUM", "LOW"] = "MEDIUM"
    reported_injured_count: int = Field(0, ge=0, le=200)
    patients_count: int = Field(1, ge=0, le=200)
    description: str | None = Field(None, max_length=2000)


class PublicSOS(Strict):
    idempotency_key: str = Field(min_length=8, max_length=128, pattern=r"^[A-Za-z0-9._:-]+$")  # also used in URLs
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    location_text: str | None = Field(None, max_length=300)
    reported_injured_count: int = Field(0, ge=0, le=200)
    description: str | None = Field(None, max_length=1000)

    @field_validator("location_text", "description")
    @classmethod
    def _no_control_characters(cls, v: str | None) -> str | None:
        if v and any(ord(c) < 32 and c not in "\t\n\r" for c in v):
            raise ValueError("control characters are not allowed")
        return v


class IncidentPatch(Strict):
    lat: float | None = Field(None, ge=-90, le=90)
    lon: float | None = Field(None, ge=-180, le=180)
    location_text: str | None = Field(None, max_length=300)
    highway_ref: str | None = Field(None, max_length=60)
    location_confidence: Literal["HIGH", "MEDIUM", "LOW"] | None = None
    reported_injured_count: int | None = Field(None, ge=0, le=200)
    patients_count: int | None = Field(None, ge=0, le=200)
    description: str | None = Field(None, max_length=2000)
    reason: str = Reason


class VerifyIn(Strict):
    decision: Literal["START", "VERIFIED", "REJECTED"]
    reason: str = Reason


class PrioritiseIn(Strict):
    priority: Literal["P1", "P2", "P3"]
    reason: str = Reason


class ReasonIn(Strict):
    reason: str = Reason


class CrewStamp(Strict):
    """Sent by the crew app with every action: a replay with the same key changes nothing."""
    key: str | None = Field(None, min_length=8, max_length=64)
    occurred_at: datetime | None = None  # device time of the tap


class RejectIn(CrewStamp):
    reason: str = Reason


class RerouteIn(Strict):
    decision: Literal["ACCEPTED", "DECLINED"]
    reason: str | None = Field(None, min_length=3, max_length=1000)


class AddPatientIn(PrioritiseIn):
    idempotency_key: str = Field(min_length=8, max_length=128)


class DedupIn(Strict):
    decision: Literal["CONFIRMED", "DISMISSED"]
    reason: str = Reason


class CloseIn(Strict):
    disposition: str = Field(min_length=3, max_length=1000)
    confirm: bool
    exception_reason: str | None = Field(None, min_length=10, max_length=1000)


class GateIn(Strict):
    checks: list[Literal["location", "injured_count", "callback"]] | None = None
    skip_reason: str | None = Field(None, max_length=40)


class SosDetailsIn(Strict):
    reported_injured_count: int = Field(ge=0, le=200)


class TranscriptIn(Strict):
    text: str = Field(min_length=1, max_length=4000)


class ConfigIn(Strict):
    path: str = Field(max_length=80)
    value: float


class FacilityEditIn(Strict):
    capability_tags: list[Literal["TRAUMA_CENTRE", "NEURO", "BLOOD_BANK", "ICU"]] | None = None
    scheme_designated: bool | None = None
    verified_now: bool = False


class UnitStatusIn(Strict):
    availability: Literal["AVAILABLE", "RETURNING", "OFF_DUTY"]
    reason: str = Reason


class KillSwitchIn(Strict):
    on: bool


class PlaybackIn(Strict):
    speed: float = Field(ge=1, le=60)  # 1 = real time


class FeedbackIn(Strict):
    useful: bool


class AssignIn(Strict):
    resource_id: int
    override_reason: str | None = Field(None, min_length=3, max_length=1000)


class LocationIn(Strict):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    fix_at: datetime | None = None  # time of the GPS fix (UTC if no offset); defaults to now
    source: Literal["device"] | None = None  # "device": a real phone reports for this unit; the simulated feed stops


class AvailabilityIn(Strict):
    availability: Literal["AVAILABLE", "RETURNING", "OFF_DUTY"]
    reason: str = Reason


class TaskCompleteIn(Strict):
    evidence: str = Field(min_length=3, max_length=1000)
    status: Literal["DONE", "NOT_APPLICABLE"] = "DONE"


class ReferralIn(Strict):
    facility_id: int
    reason: str = Reason


class ReferralResponseIn(Strict):
    decision: Literal["ACCEPTED", "REJECTED"]
    reason: str = Reason


class MistIn(CrewStamp):
    mechanism: str = Field(min_length=2, max_length=1000)
    injuries: str = Field(min_length=2, max_length=1000)
    signs: str = Field(min_length=2, max_length=1000)
    treatment: str = Field(min_length=2, max_length=1000)


class HandoverIn(Strict):
    referral_id: int
    note: str | None = Field(None, max_length=1000)


class RouteIn(Strict):
    from_lat: float = Field(ge=-90, le=90)
    from_lon: float = Field(ge=-180, le=180)
    to_lat: float = Field(ge=-90, le=90)
    to_lon: float = Field(ge=-180, le=180)


class Point(Strict):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class MatrixIn(Strict):
    origin: Point
    targets: list[Point] = Field(min_length=1, max_length=200)


class EventDelayIn(Strict):
    ms: float = Field(ge=0, le=600_000)
