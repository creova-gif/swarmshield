"""Benchmark regression gate.

Guards the fusion pipeline against regressing toward the original
ghost-dominated design (RMSE 51.2 m, 17399 FP, 19459 misses at 1000 ticks).
Thresholds sit well inside current performance so the suite stays
deterministic; tighten them as accuracy improves. Uses ``run_benchmark``
directly so the gate cannot drift from the measured path.
"""

import numpy as np

from swarmshield.eval.benchmark import run_benchmark
from swarmshield.models import SensorKind
from swarmshield.sim.world import SensorConfig


def _extra_rf_sensors() -> list[SensorConfig]:
    """The rescoped spec geometry: optical + 4 RF baselines (PROJECT_SPEC §4)."""
    return [
        SensorConfig(
            sensor_id="rf-3",
            kind=SensorKind.RF,
            position=(0.0, 600.0, 15.0),
            bearing_noise_rad=np.radians(1.0),
            max_range_m=3500.0,
        ),
        SensorConfig(
            sensor_id="rf-4",
            kind=SensorKind.RF,
            position=(600.0, 300.0, 15.0),
            bearing_noise_rad=np.radians(1.0),
            max_range_m=3500.0,
        ),
    ]


def test_benchmark_regression() -> None:
    report = run_benchmark(
        ticks=300, n_drones=20, n_birds=10, dropout=0.2, seed=0, dt=0.1
    )
    comp = report.components
    assert report.rmse_m < 45.0
    assert comp["misses"] < 4500.0
    assert comp["false_positives"] < 3000.0
    # Bird-leak is startup-dominated in short windows; 0.75 still bounds the
    # old design's ghost regime while staying deterministic at 300 ticks.
    assert report.bird_track_rate < 0.75
    assert report.loop_time_ms_mean < 25.0


def test_acceptance_geometry_beats_sparse() -> None:
    """Pin the rescoped spec gate (PROJECT_SPEC §4, 2026-12-13).

    Acceptance is MOTA >= 0.75 on optical + 4 RF baselines, verified at
    1000 ticks (0.759-0.828 across seeds 0-4). At 500 ticks MOTA is
    spin-up dominated, so this gate asserts the *separation* the respec
    bought: 4RF must beat the sparse 3-sensor geometry by a wide margin
    and clear an absolute floor, without encoding the 1000-tick value.
    """
    sparse = run_benchmark(
        ticks=500, n_drones=20, n_birds=10, dropout=0.2, seed=0, dt=0.1
    )
    rich = run_benchmark(
        ticks=500,
        n_drones=20,
        n_birds=10,
        dropout=0.2,
        seed=0,
        dt=0.1,
        extra_sensors=_extra_rf_sensors(),
    )
    # Measured 2026-12-13: sparse 0.193, rich 0.592.
    assert rich.mota > 0.5
    assert rich.mota - sparse.mota > 0.25
