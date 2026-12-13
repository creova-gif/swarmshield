"""Benchmark regression gate.

Guards the fusion pipeline against regressing toward the original
ghost-dominated design (RMSE 51.2 m, 17399 FP, 19459 misses at 1000 ticks).
Thresholds sit well inside current performance so the suite stays
deterministic; tighten them as accuracy improves. Uses ``run_benchmark``
directly so the gate cannot drift from the measured path.
"""

from swarmshield.eval.benchmark import run_benchmark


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
