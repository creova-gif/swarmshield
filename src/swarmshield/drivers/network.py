"""UDP detection source/emitter: live network ingest for sensor gateways.

Wire format — one datagram per ``Detection``, payload is a single
``Detection`` object (a JSON array is also accepted for batch senders)::

    {"sensor_id": "rf-1", "sensor_kind": "rf", ...}

Per-detection datagrams keep every message far below UDP size limits
regardless of tick density; ``poll`` drains all pending datagrams into one
tick, so tick boundaries are defined by the consumer's poll cadence, not
the sender's.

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
            data, _addr = self._sock.recvfrom(65507)
            out.extend(_decode_datagram(data))

    def close(self) -> None:
        self._sock.close()

    def __enter__(self) -> UdpDetectionSource:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


class UdpDetectionEmitter:
    """Sends ``Detection`` ticks as UDP datagrams (gateway/test counterpart).

    ``send`` emits one datagram per detection so arbitrarily dense ticks
    never exceed datagram size limits; receivers merge pending datagrams
    into a tick on each ``poll``.
    """

    def __init__(self, host: str, port: int) -> None:
        self._addr = (host, port)
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def send(self, detections: list[Detection]) -> None:
        for det in detections:
            payload = json.dumps(det.model_dump(mode="json"))
            self._sock.sendto(payload.encode(), self._addr)

    def close(self) -> None:
        self._sock.close()

    def __enter__(self) -> UdpDetectionEmitter:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


__all__ = ["UdpDetectionSource", "UdpDetectionEmitter"]
