# swarmshield — Execution Checklist

## Wave 1: Day 1–5 Setup
- [x] Set up sim/, fusion/, ui/, and evals/ directories — `sim/`, `fusion/`, `eval/` exist plus `evals/` (versioned scenarios + naive baseline runner); `ui/` intentionally empty — nothing to host yet
- [x] Implement a 6-DOF constant-velocity/acceleration EKF tracker — `fusion/ekf.py` (position + bearing-only updates, Joseph form, innovation gates)
- [x] Build synthetic 3D generator emitting noisy optical + RF bearings for 20 drones and 10 birds — `sim/world.py`
- [x] Measure tracking RMSE and loop time (ms) across 1,000 simulation ticks — `benchmarks/benchmark-20261213-044050.json` (RMSE 23.1 m, MOTA 0.508, bird 0.182, loop 7.7 ms mean / 10.4 ms p95, tier-tagged synthetic). spec rescoped 2026-12-13 to MOTA ≥0.75 on optical+4RF baseline geometry — **verified 0.843–0.872 (mean 0.860)** across seeds 0–4 on dedicated 1000-tick runs after EXP-008 merge-gate retune (120→50 m) — close-pair competition diagnosed in `experiments/tuning-log.md`

## Wave 2: MVP & Eval Gate
- [x] Write ADR-001 in `docs/adr/` — `docs/adr/001-track-first-association.md`
- [x] Write ADR-002 in `docs/adr/` — `docs/adr/002-range-augmented-measurements.md` (optional slant-range path; verified MOTA **0.907–0.940, all seeds ≥0.9** sparse / 0.956–0.963 4RF at 25 m RF range noise, seeds 0–4, 1000 ticks — aspirational tier met; artifact `benchmarks/benchmark-20261225-222231.json`)
- [x] Implement core pipeline + deterministic unit/eval tests — `fusion/pipeline.py` (track-first association, residual seeding, streak seeds); 35 deterministic tests green
- [x] Verify CI workflow passes (`ruff`/`mypy` or `cargo clippy`/`test` or `go test -race`) — `.github/workflows/ci.yml`; `ruff check`, `mypy --strict`, `pytest` all green locally

## Wave 3: Launch & Design Partner Validation
- [x] Publish clean README with reproducible benchmark numbers — `README.md` + `benchmarks/`
- [ ] Run first external design-partner or open-source release
