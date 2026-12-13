"""Tamper-evident track-history log (brand_trust / Phase-3 assurance pack).

Append-only JSONL where each record carries ``prev_digest`` + ``digest``
(SHA-256 over the canonical record JSON). Any mutation, deletion, or
reordering of history is detected by ``verify_log``.

Observer design: ``TrackAuditLog.observe`` diffs the pipeline's emitted
track list between ticks and records lifecycle events — birth, confirm,
coast, classification change, loss — so the fusion code needs no logging
hooks and the log is a faithful derivative of emitted output.

Record schema:

.. code-block:: json

    {"seq": 3, "tick": 41, "event": "track_confirmed",
     "track_id": 12, "classification": "drone",
     "position": [x, y, z], "prev_digest": "...", "digest": "..."}
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from swarmshield.models import Track

GENESIS = "0" * 64


def _canonical(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()


def _digest(payload: dict[str, Any]) -> str:
    return hashlib.sha256(_canonical(payload)).hexdigest()


class TrackAuditLog:
    """Append-only hash-chained recorder for track lifecycle events."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._prev = GENESIS
        self._seq = 0
        self._seen: dict[int, Track] = {}
        self._fh = path.open("a")

    def _emit(self, tick: int, event: str, track: Track | None, track_id: int) -> None:
        rec: dict[str, Any] = {
            "seq": self._seq,
            "tick": tick,
            "event": event,
            "track_id": track_id,
        }
        if track is not None:
            rec["classification"] = track.classification.value
            rec["status"] = track.status.value
            rec["position"] = [round(float(v), 4) for v in track.position]
        rec["prev_digest"] = self._prev
        rec["digest"] = _digest(rec)
        self._fh.write(json.dumps(rec) + "\n")
        self._fh.flush()
        self._prev = rec["digest"]
        self._seq += 1

    def observe(self, tick: int, tracks: list[Track]) -> None:
        """Diff ``tracks`` against the previous tick and record transitions."""
        current = {t.track_id: t for t in tracks}
        for tid, trk in current.items():
            prev = self._seen.get(tid)
            if prev is None:
                self._emit(tick, "track_birth", trk, tid)
            else:
                if trk.status is not prev.status:
                    self._emit(tick, f"track_{trk.status.value}", trk, tid)
                if trk.classification is not prev.classification:
                    self._emit(tick, "track_reclassified", trk, tid)
        for tid in self._seen:
            if tid not in current:
                self._emit(tick, "track_lost", None, tid)
        self._seen = current

    def close(self) -> None:
        self._fh.close()

    def __enter__(self) -> TrackAuditLog:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def verify_log(path: Path) -> int:
    """Verify the hash chain; return record count. Raises on any break."""
    prev = GENESIS
    count = 0
    for lineno, line in enumerate(path.read_text().splitlines(), start=1):
        rec = json.loads(line)
        if rec["prev_digest"] != prev:
            raise ValueError(f"line {lineno}: chain break (prev_digest mismatch)")
        if rec["digest"] != _digest({k: v for k, v in rec.items() if k != "digest"}):
            raise ValueError(f"line {lineno}: digest mismatch (record tampered)")
        prev = rec["digest"]
        count += 1
    return count


__all__ = ["TrackAuditLog", "verify_log"]
