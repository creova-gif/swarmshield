"""Shared domain models for SwarmShield.

World frame: ENU (East-North-Up), meters, seconds. Azimuth is radians measured
counter-clockwise from East (``atan2(dy, dx)``); elevation is radians above the
local horizon. All angles wrap to ``[-pi, pi]``.
"""

from __future__ import annotations

from enum import StrEnum

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

Vec3 = tuple[float, float, float]


class TargetClass(StrEnum):
    """Coarse target taxonomy. ``UNKNOWN`` is used before classification locks."""

    DRONE = "drone"
    BIRD = "bird"
    UNKNOWN = "unknown"


class SensorKind(StrEnum):
    OPTICAL = "optical"
    RF = "rf"


class TrackStatus(StrEnum):
    """Track lifecycle states."""

    TENTATIVE = "tentative"
    CONFIRMED = "confirmed"
    COASTED = "coasted"
    DELETED = "deleted"


class Detection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    """A single-sensor measurement: bearing (az/el) plus provenance."""

    sensor_id: str
    sensor_kind: SensorKind
    timestamp: float
    sensor_position: Vec3
    azimuth: float = Field(ge=-np.pi, le=np.pi)
    elevation: float = Field(ge=-np.pi / 2, le=np.pi / 2)
    class_hint: TargetClass = TargetClass.UNKNOWN
    classifier_score: float = Field(default=0.0, ge=0.0, le=1.0)
    rf_signature: bool = False
    snr_db: float = 0.0
    # 1-sigma bearing noise of this detection (radians, per axis).
    bearing_std_rad: float = Field(default=0.01, gt=0.0)
    # Optional slant-range measurement (m) from range-capable sensors
    # (TDOA, radar, stereo). ``None`` means bearing-only; sensors that
    # cannot range simply never set it, keeping the pipeline's bearing
    # path fully exercised.
    range_m: float | None = Field(default=None, gt=0.0)
    range_std_m: float = Field(default=0.0, ge=0.0)


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    """A clustered candidate target fused from >=1 detections in one tick.

    ``position``/``position_std`` are set when two or more bearing rays were
    triangulated; ``bearing``/``sensor_position`` describe a bearing-only
    observation when only a single ray was available.
    """

    timestamp: float
    position: Vec3 | None = None
    position_std: float = Field(default=1e6, gt=0.0)
    bearing: tuple[float, float] | None = None
    sensor_position: Vec3 | None = None
    rf_corroborated: bool = False
    class_score: float = 0.0
    detection_count: int = 1
    optical_count: int = 0
    rf_count: int = 0
    detections: list[Detection] = Field(default_factory=list)


class Track(BaseModel):
    model_config = ConfigDict(extra="forbid")

    """Public track state emitted by the fusion pipeline."""

    track_id: int
    status: TrackStatus
    classification: TargetClass
    class_score: float
    position: Vec3
    velocity: Vec3
    position_std: float
    hits: int
    misses: int
    rf_evidence: float
    optical_evidence: float
    last_update: float
