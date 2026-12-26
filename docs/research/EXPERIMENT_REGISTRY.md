# Experiment Registry

Every experiment gets an entry here *before* results are claimed.
Detailed logs live in `experiments/`.

| ID | Date | Hypothesis | Method | Result | Status |
|---|---|---|---|---|---|
| EXP-001 | 2026-12-10 | EKF+Hungarian beats cluster-geometry baseline | `evals/run.py`, 5 scenarios | Subject MOTA margin +0.30..+0.91 | **Verified (synthetic)** |
| EXP-002 | 2026-12-12 | Track-first association fixes ghost intersections | pipeline refactor + benchmarks | MOTA −0.84 → ~0.49; loop 17.8→~4 ms | **Verified (synthetic)** |
| EXP-003 | 2026-12-12 | Gate/knob tuning closes MOTA gap | 8-knob sweep, seeds 0–2 | Plateau ~0.49–0.54; all deltas within seed noise | **Negative result** — see `experiments/tuning-log.md` |
| EXP-004 | 2026-12-12 | Optical+RF two-ray seeding (score-gated) improves coverage | seed-gate relaxation, seeds 0–1 | Misses −740 but FP +2000; MOTA worse both seeds | **Negative result** — reverted |
| EXP-007 | 2026-12-13 | Slant-range measurements break the bearing-only observability plateau | ADR-002 range path; σ sweep 5–50 m; 5 seeds × 1000 ticks | Sparse opt+2RF MOTA 0.879–0.901 (mean 0.891); 4RF+range 0.906; RMSE ~15 m | **Verified (synthetic)** — approaches ≥0.9 tier; lab-tier range-error validation pending |
| EXP-008 | 2026-12-25 | Tight merge gate (120→50 m) recovers close-pair tracks | merge_gate sweep 40–200 m; seeds 0–4 × 1000 ticks | Sparse+r25 MOTA 0.891→**0.919 mean, all seeds ≥0.9**; opt+4RF bearing-only 0.786→0.860 | **Verified (synthetic)** — ≥0.9 tier met; ID switches rise slightly (16–32/run), within MOTA budget |
| EXP-005 | TBD | JPDA/MHF resolves close-pair track churn | — | — | Proposed |
| EXP-006 | TBD | RF emitter fingerprinting restores per-emitter identity | — | — | Proposed (needs RF signature model in sim) |

## Rules

- Negative results are recorded with the same rigor as positive ones.
- Synthetic-tier results never advance a moat gate past M3 without a
  lab/pilot-tier replication.
