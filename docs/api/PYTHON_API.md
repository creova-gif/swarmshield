# Python API Reference — swarmshield

Public surface as of v0.1.0. Everything below is importable after
`pip install -e .` (or `PYTHONPATH=src`). Internal modules (`fusion.ekf`,
`fusion.association`, etc.) are implementation details — the stable
integration points are `models`, `FusionPipeline`, `drivers`, `eval`,
`audit`, and `cli`.

## `swarmshield.models`

| Name | Kind | Purpose |
|---|---|---|
| `Detection` | pydantic model | One sensor observation: `sensor_id`, `kind` (`SensorKind`), `timestamp`, `azimuth`, `elevation`, `classifier_score`, optional `range_m`/`range_std_m`, `bearing_std_rad`. `extra="forbid"`. |
| `Observation` | pydantic model | Fused per-tick observation used internally for seeding (position + std + supporting detections). |
| `Track` | pydantic model | Fused track: `track_id`, position/velocity/covariance, `hits`, `misses`, `status` (`TrackStatus`), `class_label` (`TargetClass`). |
| `SensorKind` | StrEnum | `optical`, `rf`, … (see module for full set). |
| `TargetClass` | StrEnum | `drone`, `bird`, `unknown`. |
| `TrackStatus` | StrEnum | `tentative`, `confirmed`, `coasting`, `dead`. |

## `swarmshield.fusion.pipeline`

```python
pipeline = FusionPipeline()            # defaults verified by benchmarks
tracks = pipeline.process(detections)  # list[Detection] -> list[Track]
pipeline.tracker                     # -> MultiTracker (inspection/tests)
```

`process` is the whole pipeline for one tick: gated association → residual
clustering → seeding (3-sensor fix, bearing-persistence streak, or ranged
single-sensor) → EKF updates → lifecycle → emitted tracks.

## `swarmshield.drivers`

```python
from swarmshield.drivers.base import DetectionSource   # Protocol: poll() -> list[Detection]
from swarmshield.drivers.jsonl import JsonlDetectionSource, dump_detection_ticks
from swarmshield.drivers.network import UdpDetectionSource, UdpDetectionEmitter
```

Implement `DetectionSource` for real hardware; `JsonlDetectionSource` replays
recorded streams (used by `swarmshield replay` and lab-tier fixtures).
`UdpDetectionSource`/`UdpDetectionEmitter` are the live-ingest path: one UDP
datagram per `Detection` (a JSON array per datagram is also accepted),
schema-identical to the `Detection` model — intended for vendor adapters or
site gateways that normalize proprietary sensor output. `poll()` drains all
pending datagrams into one tick and returns `[]` on timeout (dropout is not
an error). The protocol has no authentication — deploy on a trusted
interface/VLAN.

## `swarmshield.eval`

- `benchmark.run_benchmark(ticks, n_drones, n_birds, dropout, seed,
  extra_sensors, rf_range_noise_m, ...)` → `BenchmarkReport`
  (`.components` dict: misses / fp / id_switches; tier-tagged).
- `metrics.score(...)` → MOTA, RMSE, bird track rate vs. ground truth.
- `replay` — fixture record/load for `swarmshield-fixture/1` files.

## `swarmshield.audit`

- `TrackAuditLog(path)` — hash-chained track-history log; context manager;
  `observe(tick, tracks)` per tick.
- `verify_log(path) -> int` — returns number of verified records; raises on
  tamper/deletion/reorder.

## `swarmshield.cli`

```
swarmshield bench [--ticks N] [--drones N] [--seed N] [--audit FILE] [--range-noise-m X]
swarmshield record --out FILE [--ticks N]
swarmshield replay FILE
swarmshield verify FILE
```

## Versioning policy

Pre-1.0: breaking changes may occur between minor versions and will be called
out in `CHANGELOG.md`. Benchmark-facing defaults are considered stable —
changing them requires updating benchmark artifacts and the experiment log.
