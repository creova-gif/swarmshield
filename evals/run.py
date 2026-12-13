#!/usr/bin/env python3
"""Versioned eval runner: SwarmShield subject vs. named naive comparator.

Reads ``evals/scenarios.json`` (manifest-pinned seeds/params), runs both the
``FusionPipeline`` subject and a cluster-geometry-only baseline through the
identical seeded world via ``run_benchmark``, and writes tier-tagged results
to ``evals/results/``.

Usage::

    PYTHONPATH=src python evals/run.py            # all scenarios
    PYTHONPATH=src python evals/run.py --scenario baseline-swarm
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from swarmshield.eval.benchmark import BenchmarkReport, run_benchmark
from swarmshield.eval.replay import load_fixture, run_fixture
from swarmshield.fusion.clustering import cluster_detections
from swarmshield.models import Detection, SensorKind, TargetClass, Track, TrackStatus
from swarmshield.sim.world import SensorConfig

RESULTS_DIR = Path(__file__).resolve().parent / "results"
MANIFEST = Path(__file__).resolve().parent / "scenarios.json"


class ClusterGeometryBaseline:
    """Naive comparator: same-tick geometry only, no temporal tracking.

    Every cluster's triangulated fix is emitted as a fresh pseudo-track per
    tick — the pre-ADR-001 design. It isolates the value the tracker adds:
    any MOTA/RMSE margin it cannot match is attributable to track-first
    association and lifecycle management, not to triangulation geometry.
    """

    def __init__(self) -> None:
        self._next_id = 1

    def process(self, detections: list[Detection]) -> list[Track]:
        tracks: list[Track] = []
        for obs in cluster_detections(detections):
            if obs.position is None:
                continue
            tracks.append(
                Track(
                    track_id=self._next_id,
                    status=TrackStatus.CONFIRMED,
                    classification=(
                        TargetClass.DRONE
                        if obs.rf_corroborated
                        else TargetClass.UNKNOWN
                    ),
                    class_score=obs.class_score,
                    position=obs.position,
                    velocity=(0.0, 0.0, 0.0),
                    position_std=obs.position_std,
                    hits=1,
                    misses=0,
                    rf_evidence=1.0 if obs.rf_corroborated else 0.0,
                    optical_evidence=1.0 if obs.optical_count else 0.0,
                    last_update=obs.timestamp,
                )
            )
            self._next_id += 1
        return tracks


def _report_payload(report: BenchmarkReport) -> dict[str, Any]:
    return {
        "rmse_m": report.rmse_m,
        "mota": report.mota,
        "bird_track_rate": report.bird_track_rate,
        "loop_time_ms_mean": report.loop_time_ms_mean,
        "loop_time_ms_p95": report.loop_time_ms_p95,
        "components": report.components,
    }


def _extra_sensors(
    spec: list[dict[str, Any]], *, dropout: float
) -> list[SensorConfig]:
    """Build ``SensorConfig``s from a scenario's ``extra_sensors`` entries."""
    sensors: list[SensorConfig] = []
    for i, s in enumerate(spec):
        sensors.append(
            SensorConfig(
                sensor_id=s.get("sensor_id", f"extra-{i + 1}"),
                kind=SensorKind(s.get("kind", "rf")),
                position=(
                    float(s["position"][0]),
                    float(s["position"][1]),
                    float(s["position"][2]),
                ),
                bearing_noise_rad=float(s.get("bearing_noise_deg", 1.0))
                * np.pi
                / 180.0,
                max_range_m=float(s.get("max_range_m", 3500.0)),
                dropout_prob=float(s.get("dropout_prob", dropout)),
                range_noise_m=(
                    float(s["range_noise_m"]) if "range_noise_m" in s else None
                ),
            )
        )
    return sensors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", help="run only the named scenario")
    args = parser.parse_args()

    manifest = json.loads(MANIFEST.read_text())
    scenarios = manifest["scenarios"]
    if args.scenario:
        scenarios = [s for s in scenarios if s["name"] == args.scenario]
        if not scenarios:
            print(f"unknown scenario: {args.scenario}", file=sys.stderr)
            return 2

    out: dict[str, Any] = {
        "manifest_version": manifest["manifest_version"],
        "tier": manifest["tier"],
        "ran_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "scenarios": [],
    }
    for sc in scenarios:
        if sc.get("source", "world") == "fixture":
            fixture = load_fixture(
                Path(__file__).resolve().parent.parent / sc["fixture"]
            )
            params = {
                "source": "fixture",
                "fixture": sc["fixture"],
                "ticks": len(fixture["ticks"]),
                "tier": fixture["tier"],
            }
            subject = run_fixture(fixture)
            naive = run_fixture(fixture, pipeline=ClusterGeometryBaseline())
        else:
            extra = _extra_sensors(
                sc.get("extra_sensors", []), dropout=float(sc["dropout"])
            )
            params = {
                "ticks": sc["ticks"],
                "n_drones": sc["n_drones"],
                "n_birds": sc["n_birds"],
                "dropout": sc["dropout"],
                "seed": sc["seed"],
                "tier": manifest["tier"],
                "extra_sensors": sc.get("extra_sensors", []),
                "rf_range_noise_m": sc.get("rf_range_noise_m"),
            }
            bench_params = {
                k: v
                for k, v in params.items()
                if k not in ("extra_sensors", "rf_range_noise_m")
            }
            bench_params["rf_range_noise_m"] = sc.get("rf_range_noise_m")
            subject = run_benchmark(**bench_params, extra_sensors=extra or None)
            naive = run_benchmark(
                **bench_params,
                pipeline=ClusterGeometryBaseline(),
                extra_sensors=extra or None,
            )
        row = {
            "name": sc["name"],
            "params": params,
            "subject": _report_payload(subject),
            "baseline_cluster_geometry": _report_payload(naive),
            "margin": {
                "mota": subject.mota - naive.mota,
                "rmse_m": naive.rmse_m - subject.rmse_m,
                "false_positives": (
                    naive.components["false_positives"]
                    - subject.components["false_positives"]
                ),
                "misses": naive.components["misses"] - subject.components["misses"],
            },
        }
        out["scenarios"].append(row)
        print(
            f"{sc['name']:<18} subject MOTA {subject.mota:+.3f} RMSE "
            f"{subject.rmse_m:6.1f} | naive MOTA {naive.mota:+.3f} RMSE "
            f"{naive.rmse_m:6.1f} | margin MOTA {row['margin']['mota']:+.3f}"
        )

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    path = RESULTS_DIR / f"results-{stamp}.json"
    path.write_text(json.dumps(out, indent=2) + "\n")
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
