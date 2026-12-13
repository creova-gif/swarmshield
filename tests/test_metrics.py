"""Evaluation metric tests with synthetic perfect/imperfect tracks."""

import numpy as np

from swarmshield.eval.metrics import EvalAccumulator, FrameRecord
from swarmshield.models import TargetClass, Track, TrackStatus


def _track(
    tid: int,
    pos: tuple[float, float, float],
    cls: TargetClass = TargetClass.DRONE,
) -> Track:
    return Track(
        track_id=tid,
        status=TrackStatus.CONFIRMED,
        classification=cls,
        class_score=0.9,
        position=pos,
        velocity=(0.0, 0.0, 0.0),
        position_std=5.0,
        hits=10,
        misses=0,
        rf_evidence=0.8,
        optical_evidence=0.2,
        last_update=0.0,
    )


def test_perfect_tracking_mota_one() -> None:
    acc = EvalAccumulator()
    for i in range(10):
        acc.add(
            FrameRecord(
                truth_drone_positions={1: np.array([100.0 * i, 0.0, 50.0])},
                truth_bird_positions={},
                tracks=[_track(1, (100.0 * i, 0.0, 50.0))],
            )
        )
    assert acc.mota() == 1.0
    assert acc.rmse() == 0.0


def test_missed_target_lowers_mota() -> None:
    acc = EvalAccumulator()
    acc.add(
        FrameRecord(
            truth_drone_positions={1: np.array([0.0, 0.0, 50.0])},
            truth_bird_positions={},
            tracks=[],
        )
    )
    assert acc.mota() == 0.0
    assert acc.components()["misses"] == 1.0


def test_false_positive_lowers_mota() -> None:
    acc = EvalAccumulator()
    acc.add(
        FrameRecord(
            truth_drone_positions={1: np.array([0.0, 0.0, 50.0])},
            truth_bird_positions={},
            tracks=[
                _track(1, (0.0, 0.0, 50.0)),
                _track(2, (500.0, 500.0, 50.0)),
            ],
        )
    )
    # 1 GT matched, 1 FP: MOTA = 1 - (0 + 1 + 0) / 1 = 0
    assert acc.mota() == 0.0
    assert acc.components()["false_positives"] == 1.0


def test_id_switch_counted() -> None:
    acc = EvalAccumulator()
    acc.add(
        FrameRecord(
            truth_drone_positions={1: np.array([0.0, 0.0, 50.0])},
            truth_bird_positions={},
            tracks=[_track(1, (0.0, 0.0, 50.0))],
        )
    )
    acc.add(
        FrameRecord(
            truth_drone_positions={1: np.array([10.0, 0.0, 50.0])},
            truth_bird_positions={},
            tracks=[_track(2, (10.0, 0.0, 50.0))],
        )
    )
    assert acc.components()["id_switches"] == 1.0


def test_bird_leak_detected() -> None:
    acc = EvalAccumulator()
    acc.add(
        FrameRecord(
            truth_drone_positions={},
            truth_bird_positions={99: np.array([200.0, 0.0, 80.0])},
            tracks=[_track(5, (210.0, 5.0, 80.0), cls=TargetClass.DRONE)],
        )
    )
    assert acc.bird_track_rate() == 1.0
