# Product Architecture — swarmshield

Date: 2026-12-28. Describes the repository as built; ADRs 001–002 record the
two load-bearing decisions. This is a **single-process Python library** — no
services, queues, databases, or network boundaries exist or are needed at
current scale (fusion loop runs in ~2–10 ms for 30 targets).

## System boundary

```
DetectionSource (protocol)          SwarmShieldPipeline              Consumers
┌─────────────────────┐   ticks    ┌──────────────────────────┐   tracks   ┌────────────┐
│ sim.World           │ ────────►  │ fusion.pipeline          │ ─────────► │ CLI / eval │
│ drivers.Jsonl...    │  Detections│  ├─ association          │            │ audit log  │
│ (future HW driver)  │            │  ├─ clustering           │            │ fixtures   │
└─────────────────────┘            │  ├─ tracker (EKF+life.)  │            └────────────┘
                                   └──────────────────────────┘
```

(`FusionPipeline.process(detections) -> list[Track]` is the single entry
point; `tracker` exposes the underlying `MultiTracker`.)
```

Dependency direction is strictly inward: `sim/` and `drivers/` produce
`Detection` objects (`models.py`); `fusion/` consumes them and emits `Track`s;
`eval/` and `cli.py` are outer consumers. `fusion/` never imports `sim/` or
`drivers/` — the boundary that keeps the kernel hardware-agnostic (ADR-001).

## Modules

| Module | Responsibility | Key types |
|---|---|---|
| `models.py` | Shared contracts: `Detection`, `Track`, `SensorKind`, enums | pydantic models, `extra="forbid"` |
| `fusion/ekf.py` | 6-DOF constant-velocity EKF; position fix, bearing, and 1-D range updates (Joseph form, gated) | `EKF` |
| `fusion/association.py` | Per-sensor gated Hungarian assignment of detections to track predictions; ray-chain perpendicular gate | `assign_detections` |
| `fusion/clustering.py` | Correspondence-set clustering on residual detections → position fixes for seeding; range-assisted fixes | `cluster`, `consistent_subset` |
| `fusion/tracker.py` | Track lifecycle: create/confirm/coast/delete, duplicate merge (50 m), dedup gate | `Tracker` |
| `fusion/pipeline.py` | Per-tick orchestration: assign → cluster residuals → seed (3-sensor fix or streak or ranged) → update → emit | `FusionPipeline` |
| `sim/world.py` | Seeded synthetic world: drone/bird kinematics, sensor geometry, dropout, noise, optional range | `World`, `SensorConfig` |
| `drivers/base.py` | `DetectionSource` protocol — the hardware boundary | `Protocol` |
| `drivers/jsonl.py` | JSONL file replay driver | `JsonlDetectionSource` |
| `eval/metrics.py` | MOTA, RMSE, FP/misses/IDSW vs. ground truth | `score` |
| `eval/benchmark.py` | `run_benchmark` harness, tier-tagged `BenchmarkReport` | — |
| `eval/replay.py` | Fixture record/replay (`swarmshield-fixture/1`) | — |
| `audit.py` | Hash-chained tamper-evident track-history log | `AuditLog` |
| `cli.py` | `swarmshield` console entry point | `main` |

## Data contracts

- `Detection`: `sensor_id`, `kind`, `timestamp`, `azimuth`, `elevation`,
  `classifier_score`, optional `range_m`/`range_std_m`, `bearing_std_rad`.
  Range fields are **optional and inert by default** — sensors without
  `range_noise_m` emit none, preserving bit-identical bearing-only runs.
- `Track`: `track_id`, EKF state, `hits`, `misses`, `status`
  (tentative/confirmed/coasting/dead), `class_label`.
- Fixture format `swarmshield-fixture/1`: versioned JSON with provenance
  (world params, seed, code version) — replay tier is inherited from the
  fixture so lab data cannot be mislabeled as synthetic.

## Architectural decisions on record

- **ADR-001** — track-first gated association (vs. cluster-first): prevents
  geometric ghosting after track birth.
- **ADR-002** — optional slant-range path: dedicated EKF update + gated
  association + single-sensor ranged seeding; verified path to MOTA ≥0.9.
- Spec rescope (2026-12-13, recorded in `PROJECT_SPEC.md` §4): acceptance
  MOTA ≥0.75 on optical+4RF bearing-only; ≥0.9 aspirational via range path.
- Merge gate 120→50 m (EXP-008): recovers close-pair tracks; evidence in
  `experiments/tuning-log.md`.

## Non-functional posture

- **Performance**: 2–10 ms mean loop (spec <50 ms) at 30 targets — single
  process is correct; no distribution needed.
- **Determinism**: seeded RNG throughout; benchmarks bit-reproducible per seed.
- **Security**: all external input schema-validated (pydantic); audit log is
  tamper-evident; threat model in `docs/THREAT_MODEL.md`; no secrets in repo.
- **Portability**: pure Python + numpy/scipy; runs on laptop-class hardware;
  designed to embed in a larger C2 pipeline later via `DetectionSource`.

## Explicitly absent (by design, not omission)

Database, auth, multi-tenancy, queues, caches, HTTP API, frontend — none are
required by the product's actual workload. Adding them now would violate the
directive's own "simplest architecture that satisfies actual requirements"
rule. They become relevant only when a hosted console or fleet-management
service is built (roadmap Phase 4+).
