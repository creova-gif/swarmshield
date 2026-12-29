# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- `UdpDetectionSource` / `UdpDetectionEmitter` live-ingest driver: normalized
  `Detection` ticks over UDP (one JSON object per datagram; arrays also
  accepted), the gateway path for real sensor integrations. Timeout-on-quiet
  = dropout, not error.
- `swarmshield stream` / `swarmshield emit` CLI: live pipeline on a UDP feed,
  plus a paced sim emitter for end-to-end testing without hardware.
- Package metadata for PyPI: description, readme, license, classifiers,
  project URLs.

## [0.1.0] — 2026-12-26

Initial public-quality release of the synthetic-tier fusion kernel.

### Added

- Track-first gated Hungarian association pipeline (`fusion/`) with EKF
  position/bearing/range updates, correspondence clustering, streak seeding,
  and lifecycle management.
- Seeded 3D simulator (`sim/world.py`): 20 drones / 10 birds, optical + RF
  bearing sensors, per-sensor dropout, optional slant-range noise.
- Versioned eval suite (`evals/`): 8 manifest-pinned scenarios vs. a naive
  cluster-geometry baseline; subject beats baseline on all scenarios.
- Fixture record/replay path (`swarmshield record|replay|verify`) with
  `swarmshield-fixture/1` format and hash-chained tamper-evident audit log.
- `DetectionSource` driver boundary with `JsonlDetectionSource` for
  lab/pilot-tier recorded data.
- `swarmshield` CLI (`bench`, `record`, `replay`, `verify`).
- 38 deterministic tests; `ruff check` + `mypy --strict` clean; CI workflow.

### Verified benchmarks (synthetic tier, 1000 ticks, deterministic seeds)

- Acceptance geometry (optical + 4 RF baselines, bearing-only):
  MOTA 0.843–0.872, mean 0.860 across seeds 0–4 — meets rescoped spec
  MOTA ≥ 0.75.
- Range-augmented (opt+2RF + 25 m slant range): MOTA 0.907–0.940,
  mean 0.919, all five seeds ≥ 0.9 — meets the aspirational tier.
- Loop time 2–10 ms mean across configurations (spec < 50 ms).

### Documented

- ADR-001 (track-first association), ADR-002 (range-augmented measurements).
- Full moat/strategy/business/legal/evaluation doc corpus under `docs/`.
- Experiment log (`experiments/tuning-log.md`) including rejected levers
  with negative results.
