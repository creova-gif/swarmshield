# Competitive Benchmarks

All results tier-tagged. **Nothing below is a production or pilot
measurement.**

## Internal baselines

| Baseline | What it measures | Latest result |
|---|---|---|
| Naive cluster-geometry tracker (`evals/run.py`) | Value of temporal tracking vs. same-tick geometry only | Subject beats it on all 8 scenarios: MOTA margin +0.119 to +1.143 (`evals/results/results-20261213-183245.json`) |
| First working baseline (2026-12-10, `benchmarks/benchmark-20261210-101003.json`) | Progress of the fusion kernel itself | RMSE 51.2→23.1 m; MOTA −0.84→0.508; loop 17.8→7.7 ms mean |

## Current verified numbers (seed 0, 1000 ticks, dropout 0.2)

| Metric | Value | Artifact |
|---|---|---|
| RMSE | 23.1 m | `benchmarks/benchmark-20261213-044050.json` |
| MOTA | 0.508 (0.556 / 0.530 on seeds 1 / 2) | same |
| Bird track rate | 0.167 | same |
| Loop time | 7.7 ms mean / 10.4 ms p95 | same |
| Spec target (bearing-only opt+4RF) | MOTA ≥0.75, loop <50 ms | **Met** — 0.759–0.828 across seeds 0–4 (mean 0.786), artifact `benchmarks/benchmark-20261213-130336.json` |
| Aspirational tier (range-capable) | MOTA ≥0.9 | **Approached on synthetic** (mean 0.891, best seed 0.902) — sparse opt+2RF with 25 m RF slant range: 0.879–0.901, mean 0.891 (seeds 0–4); 4RF+range 0.906. Artifact `benchmarks/benchmark-20261213-183254.json`; ADR-002 |

## External baselines — not yet established

No competitor product has been benchmarked head-to-head. Claims like
"better than Dedrone" would be fabrication at this stage and are
prohibited. Head-to-head evaluation requires either a licensed competitor
product or published benchmark data — queued behind design-partner and
lab-tier work.

## Regression gates

`tests/test_benchmark.py` enforces: RMSE <45 m, misses <4500,
FP <3000, bird rate <0.75, loop <25 ms mean (300-tick smoke run).
Thresholds are floors, not targets — do not tighten them to hide
regressions or loosen them without an ADR.
