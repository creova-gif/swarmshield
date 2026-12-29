"""UDP detection source/emitter: live network ingest for sensor gateways.

Wire format — one datagram per tick, payload is a JSON array of ``Detection``
objects (identical serialization to the JSONL fixture lines), or a single
``Detection`` object::

    [{"sensor_id": "rf-1", "sensor_kind": "rf", ...}, ...]

This is the live-ingest path: a vendor adapter or site gateway normalizes
proprietary sensor output (RF DF bearings, optical tracks, radar plots) into
``Detection`` messages and forwards them here. ``poll`` drains every pending
datagram and returns the combined tick; an empty list means no data arrived
within ``timeout_s`` — dropout is a first-class input, not an error.

Security note: bind to a trusted interface/VLAN. Detection payloads are
schema-validated but the protocol has no authentication — deploy behind the
site network's existing controls.
"""

from __future__ import annotations

import json
import select
import socket
from typing import Any

from pydantic import TypeAdapter, ValidationError

from swarmshield.drivers.base import DetectionSource
from swarmshield.models import Detection

_DETECTIONS = TypeAdapter(list[Detection])
_DETECTION = TypeAdapter(Detection)
_MAX_DATAGRAM = 65507


def _decode_datagram(data: bytes) -> list[Detection]:
    try:
        payload: Any = json.loads(data)
    except json.JSONDecodeError as e:
        raise ValueError(f"invalid JSON datagram: {e}") from e
    try:
        if isinstance(payload, list):
            return _DETECTIONS.validate_python(payload)
        return [_DETECTION.validate_python(payload)]
    except ValidationError as e:
        raise ValueError(f"invalid detection payload: {e}") from e


class UdpDetectionSource(DetectionSource):
    """Receives normalized ``Detection`` ticks over UDP.

    ``poll`` blocks up to ``timeout_s`` for the first datagram, then drains
    all immediately-pending datagrams and returns the merged tick. Returns
    ``[]`` on timeout (sensor dropout / quiet period).
    """

    def __init__(
        self,
        host: str = "0.0.0.0",
        port: int = 9760,
        *,
        timeout_s: float = 1.0,
    ) -> None:
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.bind((host, port))
        self._sock.setblocking(False)
        self._timeout_s = timeout_s

    def poll(self) -> list[Detection]:
        ready, _, _ = select.select([self._sock], [], [], self._timeout_s)
        if not ready:
            return []
        out: list[Detection] = []
        while True:
            ready, _, _ = select.select([self._sock], [], [], 0)
            if not ready:
                return out
            data, _addr = self._sock.recvfrom(_MAX_DATAGRAM)
            out.extend(_decode_datagram(data))

    def close(self) -> None:
        self._sock.close()

    def __enter__(self) -> UdpDetectionSource:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


class UdpDetectionEmitter:
    """Sends ``Detection`` ticks as UDP datagrams (gateway/test counterpart)."""

    def __init__(self, host: str, port: int) -> None:
        self._addr = (host, port)
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def send(self, detections: list[Detection]) -> None:
        payload = json.dumps([d.model_dump(mode="json") for d in detections])
        self._sock.sendto(payload.encode(), self._addr)

    def close(self) -> None:
        self._sock.close()

    def __enter__(self) -> UdpDetectionEmitter:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


__all__ = ["UdpDetectionSource", "UdpDetectionEmitter"]
