"""End-to-end pipeline tests on the synthetic world."""

import numpy as np
from numpy.typing import NDArray

from swarmshield.fusion.pipeline import FusionPipeline
from swarmshield.models import Detection, SensorKind, TargetClass, Track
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
