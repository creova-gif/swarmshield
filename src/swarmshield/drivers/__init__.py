"""Sensor-driver boundary: upstream sources of ``Detection`` messages.

The fusion kernel is hardware-agnostic (ADR-001): drivers translate vendor
protocols, recorders, or simulators into normalized ``Detection`` objects on
the ENU frame defined in ``swarmshield.models``. A driver never sees tracks
and never mutates pipeline state — it only produces measurements.
"""

from swarmshield.drivers.base import DetectionSource
from swarmshield.drivers.jsonl import (
    JsonlDetectionSource,
    dump_detection_ticks,
)
from swarmshield.drivers.network import (
    UdpDetectionEmitter,
    UdpDetectionSource,
)

__all__ = [
    "DetectionSource",
    "JsonlDetectionSource",
    "UdpDetectionEmitter",
    "UdpDetectionSource",
    "dump_detection_ticks",
]
