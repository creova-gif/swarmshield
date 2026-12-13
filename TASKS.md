# swarmshield — Execution Checklist

## Wave 1: Day 1–5 Setup
- [x] Set up sim/, fusion/, ui/, and evals/ directories — `sim/`, `fusion/`, `eval/` exist plus `evals/` (versioned scenarios + naive baseline runner); `ui/` intentionally empty — nothing to host yet
- [x] Implement a 6-DOF constant-velocity/acceleration EKF tracker — `fusion/ekf.py` (position + bearing-only updates, Joseph form, innovation gates)
- [x] Build synthetic 3D generator emitting noisy optical + RF bearings for 20 drones and 10 birds — `sim/world.py`
- [x] Measure tracking RMSE and loop time (ms) across 1,000 simulation ticks — `benchmarks/benchmark-20261213-044050.json` (RMSE 23.1 m, MOTA 0.508, bird 0.182, loop 7.7 ms mean / 10.4 ms p95, tier-tagged synthetic). MOTA spec ≥0.9 assessed unreachable under current 3-sensor geometry — plateau documented in `experiments/tuning-log.md`; requires spec rescope or richer sensor mix

## Wave 2: MVP & Eval Gate
- [x] Write ADR-001 in `docs/adr/` — `docs/adr/001-track-first-association.md`
- [x] Implement core pipeline + deterministic unit/eval tests — `fusion/pipeline.py` (track-first association, residual seeding, streak seeds); 21 deterministic tests green
- [x] Verify CI workflow passes (`ruff`/`mypy` or `cargo clippy`/`test` or `go test -race`) — `.github/workflows/ci.yml`; `ruff check`, `mypy --strict`, `pytest` all green locally

## Wave 3: Launch & Design Partner Validation
- [x] Publish clean README with reproducible benchmark numbers — `README.md` + `benchmarks/`
- [ ] Run first external design-partner or open-source release
