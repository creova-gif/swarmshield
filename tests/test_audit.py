"""Hash-chained audit log: append, verify, tamper/delete detection."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from swarmshield.audit import TrackAuditLog, verify_log
from swarmshield.eval.benchmark import run_benchmark
from swarmshield.models import TargetClass, Track, TrackStatus


def _track(tid: int, status: TrackStatus, cls: TargetClass) -> Track:
    return Track(
        track_id=tid,
        status=status,
        classification=cls,
        class_score=0.5,
        position=(1.0, 2.0, 3.0),
        velocity=(0.0, 0.0, 0.0),
        position_std=5.0,
        hits=3,
        misses=0,
        rf_evidence=0.5,
        optical_evidence=0.5,
        last_update=0.0,
    )


def test_chain_verifies(tmp_path: Path) -> None:
    path = tmp_path / "audit.jsonl"
    with TrackAuditLog(path) as log:
        log.observe(0, [_track(1, TrackStatus.TENTATIVE, TargetClass.UNKNOWN)])
        log.observe(1, [_track(1, TrackStatus.CONFIRMED, TargetClass.DRONE)])
        log.observe(2, [])
    assert verify_log(path) == 4
    events = [json.loads(line)["event"] for line in path.read_text().splitlines()]
    assert events == [
        "track_birth",
        "track_confirmed",
        "track_reclassified",
        "track_lost",
    ]


def test_tamper_detected(tmp_path: Path) -> None:
    path = tmp_path / "audit.jsonl"
    with TrackAuditLog(path) as log:
        log.observe(0, [_track(1, TrackStatus.CONFIRMED, TargetClass.DRONE)])
        log.observe(1, [_track(2, TrackStatus.TENTATIVE, TargetClass.BIRD)])
    lines = path.read_text().splitlines()
    rec = json.loads(lines[0])
    rec["classification"] = "bird"  # rewrite history: drone -> bird
    lines[0] = json.dumps(rec)
    path.write_text("\n".join(lines) + "\n")
    with pytest.raises(ValueError, match="digest mismatch"):
        verify_log(path)


def test_deletion_detected(tmp_path: Path) -> None:
    path = tmp_path / "audit.jsonl"
    with TrackAuditLog(path) as log:
        log.observe(0, [_track(1, TrackStatus.CONFIRMED, TargetClass.DRONE)])
        log.observe(1, [_track(2, TrackStatus.TENTATIVE, TargetClass.BIRD)])
        log.observe(2, [])
    lines = path.read_text().splitlines()
    path.write_text("\n".join(lines[:1] + lines[2:]) + "\n")
    with pytest.raises(ValueError, match="chain break"):
        verify_log(path)


def test_benchmark_writes_audit(tmp_path: Path) -> None:
    path = tmp_path / "audit.jsonl"
    run_benchmark(
        ticks=60, n_drones=20, n_birds=10, dropout=0.2, seed=0, dt=0.1,
        audit_path=path,
    )
    n = verify_log(path)
    assert n > 0  # tracks were born/lost during the run
