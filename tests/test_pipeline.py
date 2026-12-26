"""End-to-end pipeline tests on the synthetic world."""

import numpy as np
from numpy.typing import NDArray

from swarmshield.fusion.pipeline import FusionPipeline
from swarmshield.fusion.tracker import MultiTracker
from swarmshield.models import (
    Detection,
    Observation,
    SensorKind,
    TargetClass,
    Track,
)
from swarmshield.sim.world import World


def _run(
    world: World, pipeline: FusionPipeline, ticks: int
) -> list[tuple[list[Track], dict[int, NDArray[np.float64]]]]:
    out = []
    for _ in range(ticks):
        _t, dets, truth = world.step()
        tracks = pipeline.process(dets)
        out.append((tracks, truth))
    return out


def test_pipeline_tracks_drones() -> None:
    world = World(n_drones=5, n_birds=3, seed=1, dropout=0.1)
    pipeline = FusionPipeline(dt=0.1)
    last_tracks = []
    for tracks, _truth in _run(world, pipeline, 200):
        last_tracks = tracks
    drone_tracks = [t for t in last_tracks if t.classification is TargetClass.DRONE]
    assert len(drone_tracks) >= 3


def test_birds_do_not_emit_rf_and_classify_as_bird() -> None:
    world = World(n_drones=0, n_birds=5, seed=2, dropout=0.1)
    rf_detections = 0
    pipeline = FusionPipeline(dt=0.1)
    for _ in range(100):
        _t, dets, _truth = world.step()
        rf_detections += sum(1 for d in dets if d.rf_signature)
        tracks = pipeline.process(dets)
    assert rf_detections == 0
    bird_or_unknown = [
        t
        for t in tracks
        if t.classification in (TargetClass.BIRD, TargetClass.UNKNOWN)
    ]
    assert len(bird_or_unknown) >= len(tracks) * 0.5


def test_determinism() -> None:
    def run() -> list[tuple[int, tuple[float, ...]]]:
        world = World(n_drones=3, n_birds=2, seed=7, dropout=0.2)
        pipeline = FusionPipeline(dt=0.1)
        out = []
        for _ in range(50):
            _t, dets, _truth = world.step()
            for trk in pipeline.process(dets):
                out.append((trk.track_id, tuple(round(v, 3) for v in trk.position)))
        return out

    assert run() == run()


def _det(sensor_id: str, az: float, el: float = 0.0) -> Detection:
    return Detection(
        sensor_id=sensor_id,
        sensor_kind=SensorKind.RF,
        timestamp=0.0,
        sensor_position=(0.0, 0.0, 0.0),
        azimuth=az,
        elevation=el,
        bearing_std_rad=0.02,
    )


def test_streak_detection_requires_persistence() -> None:
    pipe = FusionPipeline(
        streak_window=4, streak_min_hits=3, streak_gate_sigmas=2.5
    )
    persistent = _det("rf-1", 0.5)
    transient = _det("rf-1", -0.8)
    # 3 history ticks: persistent ray present each time, transient once.
    for i in range(3):
        pipe._resid_hist.append(
            {
                "rf-1": [persistent]
                + ([_det("rf-1", -0.8 + 0.001 * i)] if i == 0 else []),
                "rf-2": [_det("rf-2", 1.1)],
            }
        )
    streaks = pipe._streak_detections([persistent, transient, _det("rf-2", 1.1)])
    assert persistent in streaks
    assert transient not in streaks
    # rf-2 ray: only 3 history hits + current = 4 >= 3 -> streak member.
    assert any(d.sensor_id == "rf-2" for d in streaks)


def test_streak_detection_empty_history() -> None:
    pipe = FusionPipeline(streak_min_hits=3)
    assert pipe._streak_detections([_det("rf-1", 0.0)]) == []


def test_range_sensors_seed_and_track() -> None:
    """Ranged RF detections localize targets without multi-ray fixes.

    With ``rf_range_noise_m`` set, every RF detection carries slant range,
    so even a lone RF detection is a complete fix — tracks should appear
    and converge well below the bearing-only error floor.
    """
    world = World(
        n_drones=5, n_birds=2, seed=3, dropout=0.1, rf_range_noise_m=25.0
    )
    drone_ids = {
        tgt.target_id for tgt in world.targets
        if tgt.target_class is TargetClass.DRONE
    }
    pipeline = FusionPipeline(dt=0.1)
    best_err = float("inf")
    for _ in range(200):
        _t, dets, truth = world.step()
        tracks = pipeline.process(dets)
        drone_positions = [
            np.asarray(truth[tid]) for tid in drone_ids if tid in truth
        ]
        for trk in tracks:
            if trk.classification is not TargetClass.DRONE:
                continue
            if not drone_positions:
                continue
            err = min(
                float(np.linalg.norm(np.asarray(trk.position) - p))
                for p in drone_positions
            )
            best_err = min(best_err, err)
    assert best_err < 100.0


def test_range_fields_absent_by_default() -> None:
    """Bearing-only worlds must not emit range (keeps benchmarks identical)."""
    world = World(n_drones=3, n_birds=1, seed=4, dropout=0.0)
    _t, dets, _truth = world.step()
    assert dets
    assert all(d.range_m is None and d.range_std_m == 0.0 for d in dets)


def test_merge_gate_preserves_close_distinct_tracks() -> None:
    """The 50 m merge gate must not collapse distinct close drones.

    Regression for EXP-008: the previous 120 m default merged away the
    second track of every drone pair separated <120 m — a guaranteed miss
    per pair plus respawn churn (~+0.04 MOTA recovered at 50 m).
    """
    wide = MultiTracker(dt=0.1)
    for pos in [(1000.0, 0.0, 100.0), (1080.0, 0.0, 100.0)]:
        wide.create_track(
            Observation(timestamp=0.0, position=pos, position_std=20.0)
        )
    assert wide.merge_duplicates() == 0
    assert len(wide.active_trackers()) == 2

    tight = MultiTracker(dt=0.1)
    for pos in [(1000.0, 0.0, 100.0), (1030.0, 0.0, 100.0)]:
        tight.create_track(
            Observation(timestamp=0.0, position=pos, position_std=20.0)
        )
    assert tight.merge_duplicates() == 1
    assert len(tight.active_trackers()) == 1
