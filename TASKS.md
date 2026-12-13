# swarmshield — Execution Checklist

## Wave 1: Day 1–5 Setup
- [x] Set up sim/, fusion/, ui/, and evals/ directories — `sim/`, `fusion/`, `eval/` exist plus `evals/` (versioned scenarios + naive baseline runner); `ui/` intentionally empty — nothing to host yet
- [x] Implement a 6-DOF constant-velocity/acceleration EKF tracker — `fusion/ekf.py` (position + bearing-only updates, Joseph form, innovation gates)
- [x] Build synthetic 3D generator emitting noisy optical + RF bearings for 20 drones and 10 birds — `sim/world.py`
- [x] Measure tracking RMSE and loop time (ms) across 1,000 simulation ticks — `benchmarks/benchmark-20261213-044050.json` (RMSE 23.1 m, MOTA 0.508, bird 0.182, loop 7.7 ms mean / 10.4 ms p95, tier-tagged synthetic). spec rescoped 2026-12-13 to MOTA ≥0.75 on optical+4RF baseline geometry — **verified 0.759–0.828 (mean 0.786)** across seeds 0–4 on dedicated 1000-tick runs (seed-0 artifact `benchmarks/benchmark-20261213-130336.json`) — plateau at 3-sensor geometry documented in `experiments/tuning-log.md`

## Wave 2: MVP & Eval Gate
- [x] Write ADR-001 in `docs/adr/` — `docs/adr/001-track-first-association.md`
- [x] Write ADR-002 in `docs/adr/` — `docs/adr/002-range-augmented-measurements.md` (optional slant-range path; verified MOTA 0.879–0.901 sparse / 0.906 4RF at 25 m RF range noise, seeds 0–2, 1000 ticks)
- [x] Implement core pipeline + deterministic unit/eval tests — `fusion/pipeline.py` (track-first association, residual seeding, streak seeds); 35 deterministic tests green
- [x] Verify CI workflow passes (`ruff`/`mypy` or `cargo clippy`/`test` or `go test -race`) — `.github/workflows/ci.yml`; `ruff check`, `mypy --strict`, `pytest` all green locally

## Wave 3: Launch & Design Partner Validation
- [x] Publish clean README with reproducible benchmark numbers — `README.md` + `benchmarks/`
- [ ] Run first external design-partner or open-source release
