"""End-to-end pipeline tests on the synthetic world."""

import numpy as np
from numpy.typing import NDArray

from swarmshield.fusion.pipeline import FusionPipeline
from swarmshield.models import TargetClass, Track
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
