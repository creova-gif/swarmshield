"""JSONL detection source: replay recorded sensor streams.

File format — one JSON array of ``Detection`` objects per line, one line
per tick::

    [{"sensor_id": "rf-1", "sensor_kind": "rf", ...}, ...]
    []
    [...]

This is the lab-tier ingestion path: recorded sensor output (or a
``World`` dump via :func:`dump_detection_ticks`) streams through the same
``DetectionSource`` interface a live driver will implement.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import TypeAdapter, ValidationError

from swarmshield.drivers.base import DetectionSource
from swarmshield.models import Detection

if TYPE_CHECKING:
    from swarmshield.sim.world import World

_DETECTIONS = TypeAdapter(list[Detection])


class JsonlDetectionSource(DetectionSource):
    """Replays a JSONL tick stream through the ``DetectionSource`` protocol."""

    def __init__(self, path: str | Path) -> None:
        self._lines = Path(path).read_text().splitlines()
        self._pos = 0

    def poll(self) -> list[Detection]:
        if self._pos >= len(self._lines):
            return []
        line = self._lines[self._pos].strip()
        self._pos += 1
        if not line:
            return []
        try:
            return _DETECTIONS.validate_json(line)
        except ValidationError as e:
            raise ValueError(
                f"invalid detection tick at line {self._pos}: {e}"
            ) from e


def dump_detection_ticks(world: World, ticks: int, path: str | Path) -> int:
    """Record ``ticks`` ticks of ``world`` detections to a JSONL stream.

    Returns the number of ticks written. Each line is a JSON array of
    ``Detection`` dicts, matching :class:`JsonlDetectionSource`.
    """
    out = Path(path)
    n = 0
    with out.open("w") as f:
        for _ in range(ticks):
            _t, detections, _truth = world.step()
            f.write(
                json.dumps([d.model_dump(mode="json") for d in detections])
                + "\n"
            )
            n += 1
    return n


__all__ = ["JsonlDetectionSource", "dump_detection_ticks"]
