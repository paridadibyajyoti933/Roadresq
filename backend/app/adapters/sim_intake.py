"""SIMULATED intake adapters. No real device, AIS-140 backend or 112/ERSS system is connected.

One interface: a validated payload that turns itself into incident fields.
Machine sources leave the description empty, so duplicate detection falls back to distance and time.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, ClassVar, Literal

from pydantic import Field

from app.schemas import Strict


class IntakePayload(Strict):
    source_type: ClassVar[str]
    timestamp: datetime  # when the source says it happened; received_at is set by the server
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)

    def key(self) -> str:
        """The same message sent again gives the same key, so a resend never creates a second incident."""
        raise NotImplementedError

    def extra(self) -> dict[str, Any]:
        return {}

    def incident_fields(self) -> dict[str, Any]:
        return {"idempotency_key": f"{self.source_type}:{self.key()}", "source_type": self.source_type,
                "lat": self.lat, "lon": self.lon, "location_confidence": "HIGH",
                "source_payload": self.model_dump(mode="json"), **self.extra()}


class SensorMsd(IntakePayload):
    """Modelled on the eCall Minimum Set of Data; not a conforming implementation."""
    source_type = "SENSOR_MSD"
    device_id: str = Field(min_length=1, max_length=40)
    message_id: int = Field(ge=0)
    direction_deg: int | None = Field(None, ge=0, le=359)
    vehicle_type: Literal["CAR", "TWO_WHEELER", "BUS", "TRUCK", "OTHER"]
    occupants: int = Field(1, ge=0, le=100)
    trigger: Literal["AUTOMATIC", "MANUAL"]
    position_trusted: bool = True

    def key(self) -> str:
        return f"{self.device_id}:{self.message_id}"

    def extra(self) -> dict[str, Any]:
        return {"patients_count": max(1, self.occupants),
                "location_confidence": "HIGH" if self.position_trusted else "LOW"}


class Ais140Sos(IntakePayload):
    source_type = "AIS140_SOS"
    device_id: str = Field(min_length=1, max_length=40)
    emergency: Literal[True]  # a routine tracking packet is not an incident

    def key(self) -> str:
        return f"{self.device_id}:{self.timestamp.isoformat()}"


class Sim112(IntakePayload):
    """Push event. Carries no caller name or phone number on purpose."""
    source_type = "SIM_112"
    event_id: str = Field(min_length=1, max_length=80)
    location_text: str | None = Field(None, max_length=300)
    description: str | None = Field(None, max_length=2000)
    reported_injured_count: int = Field(0, ge=0, le=200)

    def key(self) -> str:
        return self.event_id

    def extra(self) -> dict[str, Any]:
        return {"location_confidence": "MEDIUM", "location_text": self.location_text, "description": self.description,
                "reported_injured_count": self.reported_injured_count,
                "patients_count": max(1, self.reported_injured_count)}


class CameraLead(IntakePayload):
    """A pre-computed detection on a SIMULATED camera clip. Only a lead: the case starts UNVERIFIED,
    with no priority and no injury or severity guess (R16)."""
    source_type = "CAMERA_SIMULATED"
    camera_code: str = Field(min_length=1, max_length=24)
    camera_name: str = Field(max_length=200)
    event_id: str = Field(min_length=1, max_length=40)
    loop: int = Field(ge=0)
    clip: str = Field(max_length=40)
    start_s: float = Field(ge=0)
    end_s: float = Field(ge=0)
    confidence: float = Field(ge=0, le=1)
    label: Literal["possible crash"] = "possible crash"
    note: str = "pre-computed, not live inference"

    def key(self) -> str:
        return f"{self.camera_code}:{self.event_id}:{self.loop}"

    def extra(self) -> dict[str, Any]:
        return {"location_confidence": "MEDIUM", "location_text": f"{self.camera_name} (simulated camera)"}
