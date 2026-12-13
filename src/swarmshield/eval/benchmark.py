"""Benchmark runner: full sim -> fusion -> eval loop with timing."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from swarmshield.audit import TrackAuditLog
from swarmshield.eval.metrics import EvalAccumulator, FrameRecord
from swarmshield.fusion.pipeline import FusionPipeline
from swarmshield.models import TargetClass
from swarmshield.sim.world import SensorConfig, World


@dataclass(frozen=True)
class BenchmarkReport:
    ticks: int
    tier: str
    rmse_m: float
    mota: float
    bird_track_rate: float
    loop_time_ms_mean: float
    loop_time_ms_p95: float
    components: dict[str, float]


def run_benchmark(
    *,
    ticks: int = 1000,
    n_drones: int = 20,
    n_birds: int = 10,
    dropout: float = 0.2,
    seed: int = 0,
    dt: float = 0.1,
    tier: str = "synthetic",
    pipeline: FusionPipeline | None = None,
    extra_sensors: list[SensorConfig] | None = None,
    rf_range_noise_m: float | None = None,
    audit_path: Path | None = None,
) -> BenchmarkReport:
    """Run the full pipeline for ``ticks`` ticks and score it.

    ``tier`` tags the result environment (``synthetic``/``laboratory``/
    ``pilot``/``production``) per docs/evaluation/EVALUATION_METHODOLOGY.md.
    ``pipeline`` injects a comparator processor for eval runs; ``None``
    builds the default ``FusionPipeline``. ``audit_path`` writes a
    hash-chained track-history log alongside the run (tamper-evident —
    ``audit.verify_log`` detects any later mutation).
    """
    world = World(
        n_drones=n_drones,
        n_birds=n_birds,
        seed=seed,
        dt=dt,
        dropout=dropout,
        extra_sensors=extra_sensors,
        rf_range_noise_m=rf_range_noise_m,
    )
    if pipeline is None:
        pipeline = FusionPipeline(dt=dt)
    acc = EvalAccumulator()
    loop_times: list[float] = []
    audit = TrackAuditLog(audit_path) if audit_path is not None else None

    for tick, _ in enumerate(range(ticks)):
        t, detections, truth = world.step()
        # CPU time, not wall time: the loop is single-threaded and
        # CPU-bound, and process time excludes scheduling delays from
        # unrelated load on a shared machine.
        start = time.process_time()
        tracks = pipeline.process(detections)
        elapsed_ms = (time.process_time() - start) * 1000.0
        loop_times.append(elapsed_ms)
        if audit is not None:
            audit.observe(tick, tracks)

        drone_truth = {
            tid: pos
            for tid, pos in truth.items()
            if _is_drone(world, tid)
        }
        bird_truth = {
            tid: pos
            for tid, pos in truth.items()
            if not _is_drone(world, tid)
        }
        acc.add(
            FrameRecord(
                truth_drone_positions=drone_truth,
                truth_bird_positions=bird_truth,
                tracks=tracks,
            )
        )

    if audit is not None:
        audit.close()
    times = np.asarray(loop_times, dtype=np.float64)
    report = BenchmarkReport(
        ticks=ticks,
        tier=tier,
        rmse_m=acc.rmse(),
        mota=acc.mota(),
        bird_track_rate=acc.bird_track_rate(),
        loop_time_ms_mean=float(np.mean(times)),
        loop_time_ms_p95=float(np.percentile(times, 95)),
        components=acc.components(),
    )
    return report


def _is_drone(world: World, target_id: int) -> bool:
    for tgt in world.targets:
        if tgt.target_id == target_id:
            return tgt.target_class is TargetClass.DRONE
    return False


def write_report(report: BenchmarkReport, out_dir: Path) -> Path:
    """Persist a benchmark report as JSON under ``benchmarks/``."""
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    path = out_dir / f"benchmark-{stamp}.json"
    payload = {
        "ticks": report.ticks,
        "tier": report.tier,
        "rmse_m": report.rmse_m,
        "mota": report.mota,
        "bird_track_rate": report.bird_track_rate,
        "loop_time_ms_mean": report.loop_time_ms_mean,
        "loop_time_ms_p95": report.loop_time_ms_p95,
        "components": report.components,
    }
    path.write_text(json.dumps(payload, indent=2) + "\n")
    return path


__all__ = ["BenchmarkReport", "run_benchmark", "write_report"]
