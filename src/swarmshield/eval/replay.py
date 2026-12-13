"""Recorded-fixture replay for lab/pilot-tier evaluation.

A fixture captures one detection stream: per-tick detections, ground-truth
positions, and a static target-class table. Replaying it feeds the pipeline
the identical stream regardless of world generation — the only difference
between subject and comparator is the fusion code under test.

Tier honesty: a fixture's ``tier`` describes where its data was captured
(synthetic recorder, lab rig, pilot site). Recording synthetic data does not
upgrade it — a World-generated fixture stays ``synthetic``.

Format ``swarmshield-fixture/1`` (JSON):

.. code-block:: json

    {
      "format": "swarmshield-fixture/1",
      "tier": "synthetic",
      "provenance": "world.py seed=0 n=20d/10b dropout=0.2, recorder 2026-12-13",
      "dt": 0.1,
      "targets": [{"id": 1, "class": "drone"}],
      "ticks": [
        {"t": 0.1, "detections": [{"sensor_id": "opt-1", ...}],
         "truth": {"1": [12.0, 3.4, 80.0]}}
      ]
    }
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from swarmshield.eval.benchmark import BenchmarkReport
from swarmshield.eval.metrics import EvalAccumulator, FrameRecord
from swarmshield.fusion.pipeline import FusionPipeline
from swarmshield.models import Detection, TargetClass
from swarmshield.sim.world import World

FloatArray = NDArray[np.float64]

JsonValue = float | int | str | bool | None | list["JsonValue"] | dict[str, "JsonValue"]

FIXTURE_FORMAT = "swarmshield-fixture/1"

_TIERS = {"synthetic", "laboratory", "pilot", "production"}


def _round(obj: JsonValue, digits: int) -> JsonValue:
    if isinstance(obj, float):
        return round(obj, digits)
    if isinstance(obj, list):
        return [_round(v, digits) for v in obj]
    if isinstance(obj, dict):
        return {k: _round(v, digits) for k, v in obj.items()}
    return obj


def record_frames(
    world: World,
    ticks: int,
    *,
    tier: str = "synthetic",
    provenance: str = "",
) -> dict[str, Any]:
    """Record ``ticks`` ticks of a World into a fixture dict."""
    if tier not in _TIERS:
        raise ValueError(f"unknown tier {tier!r}; expected one of {_TIERS}")
    fixture: dict[str, Any] = {
        "format": FIXTURE_FORMAT,
        "tier": tier,
        "provenance": provenance or f"world.py {world!r}, recorded {time.strftime('%Y-%m-%d')}",
        "dt": getattr(world, "_dt", 0.1),
        "targets": [
            {"id": t.target_id, "class": t.target_class.value}
            for t in world.targets
        ],
        "ticks": [],
    }
    for _ in range(ticks):
        t, detections, truth = world.step()
        fixture["ticks"].append(
            {
                "t": t,
                "detections": [
                    _round(d.model_dump(mode="json"), 6) for d in detections
                ],
                "truth": {
                    str(tid): _round([float(v) for v in pos], 4)
                    for tid, pos in truth.items()
                },
            }
        )
    return fixture


def write_fixture(fixture: dict[str, Any], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(fixture) + "\n")
    return path


def load_fixture(path: Path) -> dict[str, Any]:
    fixture: dict[str, Any] = json.loads(path.read_text())
    if fixture.get("format") != FIXTURE_FORMAT:
        raise ValueError(f"{path}: unknown fixture format {fixture.get('format')!r}")
    if fixture.get("tier") not in _TIERS:
        raise ValueError(f"{path}: unknown tier {fixture.get('tier')!r}")
    return fixture


def run_fixture(
    fixture: dict[str, Any],
    pipeline: FusionPipeline | None = None,
) -> BenchmarkReport:
    """Replay a recorded fixture through a pipeline and score it.

    The report's tier comes from the fixture itself — it cannot be
    overridden, so a lab recording can never be mislabeled synthetic and
    vice versa.
    """
    tier = fixture["tier"]
    if tier not in _TIERS:
        raise ValueError(f"unknown tier {tier!r}; expected one of {_TIERS}")
    if pipeline is None:
        pipeline = FusionPipeline(dt=float(fixture.get("dt", 0.1)))

    drone_ids = {
        t["id"] for t in fixture["targets"] if t["class"] == TargetClass.DRONE
    }
    acc = EvalAccumulator()
    loop_times: list[float] = []
    for frame in fixture["ticks"]:
        detections = [Detection(**d) for d in frame["detections"]]
        start = time.process_time()
        tracks = pipeline.process(detections)
        loop_times.append((time.process_time() - start) * 1000.0)
        truth = {int(k): np.asarray(v, dtype=np.float64) for k, v in frame["truth"].items()}
        acc.add(
            FrameRecord(
                truth_drone_positions={i: p for i, p in truth.items() if i in drone_ids},
                truth_bird_positions={
                    i: p for i, p in truth.items() if i not in drone_ids
                },
                tracks=tracks,
            )
        )

    times = np.asarray(loop_times, dtype=np.float64)
    return BenchmarkReport(
        ticks=len(fixture["ticks"]),
        tier=tier,
        rmse_m=acc.rmse(),
        mota=acc.mota(),
        bird_track_rate=acc.bird_track_rate(),
        loop_time_ms_mean=float(np.mean(times)),
        loop_time_ms_p95=float(np.percentile(times, 95)),
        components=acc.components(),
    )
