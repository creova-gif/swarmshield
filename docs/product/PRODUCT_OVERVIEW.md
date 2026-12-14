# Product Overview — SwarmShield

## What it is

A hardware-agnostic, air-gapped-ready **multistatic counter-drone fusion
kernel**: normalized bearing detections in, tracked target picture out.

## Primary workflow (the complete MDP loop)

```
sensor drivers ──► Detection[] ──► FusionPipeline.process()
                                        │  predict → gated association →
                                        │  triangulated fixes → lifecycle
                                        ▼
                                   Track[] {position, velocity,
                                            classification, status}
                                        │
                                        ▼
                          eval/benchmark harness (synthetic → lab → pilot)
```

## What exists today (verified)

- `src/swarmshield/models.py` — `Detection`, `Observation`, `Track`,
  `SensorKind`, `TargetClass`, `TrackStatus`.
- `src/swarmshield/sim/world.py` — seeded synthetic world: 20 drones, 10
  birds, 1 optical + 2 RF sensors, 20% dropout.
- `src/swarmshield/fusion/` — EKF, gated Hungarian association, ray-chain
  eligibility, correspondence clustering, multi-target lifecycle.
- `src/swarmshield/eval/` — RMSE / MOTA / bird-track-rate / loop-time
  harness; `evals/` versioned scenario suite vs. naive baseline.
- `src/swarmshield/drivers/` — `DetectionSource` protocol + JSONL replay
  driver (`dump_detection_ticks`/`JsonlDetectionSource`), the ingestion
  boundary real sensor drivers will implement.
- 26 deterministic tests; ruff + mypy --strict clean; CI wired.

## What does NOT exist yet (do not claim otherwise)

- Real sensor drivers, radar/acoustic modalities, protocol integrations.
- UI of any kind.
- Lab/pilot tier data; all results are `tier: synthetic`.
- Rescoped acceptance MOTA ≥0.75 on opt+4RF geometry — **verified**
  0.759–0.828 across seeds 0–4 (mean 0.786) on dedicated
  1000-tick runs (`benchmarks/benchmark-20261213-130336.json` seed 0);
  see `experiments/geometry-sweep.md`.
- Optional slant-range measurement path (ADR-002): `Detection.range_m`,
  EKF `update_range`, range-gated association, single-sensor ranged
  seeding. Verified MOTA 0.879–0.901 (mean 0.891, seeds 0–4) on the sparse geometry with 25 m
  RF range noise — approaching the ≥0.9 aspirational tier on synthetic
  data (five-seed mean 0.891, best seed 0.902)
  (`benchmarks/benchmark-20261213-183254.json`).

## Moat summary

See `docs/MOAT.md` and `docs/strategy/moat_register.yaml`. Primary moats:
process power (the tuned fusion pipeline) and proprietary resources
(versioned eval suite). Both at M2 — prototype verified on synthetic
tier, not yet commercially validated.
