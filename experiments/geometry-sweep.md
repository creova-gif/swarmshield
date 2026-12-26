# Experiment Log — Sensor-Geometry Sweep (rescope evidence)

All runs: `run_benchmark(ticks=1000, n_drones=20, n_birds=10, dropout=0.2, dt=0.1)`,
`World(extra_sensors=…)` (new param appends `SensorConfig`s after the default
opt-1 + rf-1 + rf-2). Tier: **synthetic**. Loop = CPU ms (process_time).

## Question

`experiments/tuning-log.md` showed MOTA plateaus at ~0.49–0.54 and flagged the
spec target (≥0.9, `PROJECT_SPEC.md` §4) for rescope: more RF baselines or
range-bearing sensors. This sweep quantifies the *baseline-count* option — the
cheapest rescope, since RF DF arrays are the product's own hardware.

## Results

Layout: opt-1 (0,0,10) 0.25° + rf-1 (400,-300) + rf-2 (-350,250), all RF 1.0°
bearing noise, max_range 3500 m, dropout 0.2 per sensor-target pair.

| config | seed 0 | seed 1 | seed 2 | mean |
|--------|--------|--------|--------|------|
| baseline opt + 2 RF | 0.508 | 0.556 | 0.530 | ~0.53 |
| +1 RF (0,600) | 0.557 | — | — | ~0.56 |
| **+2 RF spread** (0,600)+(600,300) | **0.759** | **0.795** | **0.828** | **~0.78** |
| +3 RF wide (adds (-600,-400)) | 0.809 | — | — | ~0.81 |
| +2 RF @ 0.5° noise | 0.864 | — | — | ~0.86 |

Details (seed 0): +2RF → misses 5573→2515, FP 4263→2307, RMSE 23.1→20.1 m;
+3RF → misses 1777, FP 2035, RMSE 19.3 m; +2RF@0.5° → misses 1546, FP 1175,
RMSE 16.2 m, bird 0.149. Loop time stays ≤10 ms CPU on every config — the
vectorized association scales fine with more sensors/detections.

Determinism witness: a duplicated +2RF row (noise arg typo) reproduced the
identical row bit-for-bit (0.759 / 20.1 / 2515 / 2307 / 0.169).

## Interpretation

- The plateau is **geometric, not algorithmic**: each added RF baseline buys
  ~+0.05 MOTA (1st), ~+0.20 (2nd, triangulation redundancy kicks in).
- opt + 4 RF reaches **~0.78**; opt + 5 RF ~0.81 (seed 0 only).
- Better DF precision matters as much as baselines: 4 RF @ 0.5° → **0.864**,
  closest to the spec target but still short.
- MOTA ≥0.9 likely needs ~5+ RF receivers, or 4 RF @ ≤0.5° plus a small
  algorithmic gain, or range-bearing sensors (not modeled — the pipeline is
  bearing-only end to end).

## Recommendation for the rescope decision

- **2 extra RF receivers** (→ 4 total) is the cheapest spec-viable step:
  MOTA ~0.78, misses −55%, FP −46%, still <10 ms CPU/tick.
- To claim ≥0.9 honestly, spec needs **≥5 RF baselines and/or ≤0.5° DF
  precision**, or a range-measurement extension (not modeled — pipeline is
  bearing-only end to end).
- If the hardware stays 3-sensor, amend the spec threshold to ~0.50-0.55 —
  the current plateau is reproducible and documented.

## Acceptance verification (2026-12-13, post-respec)

Respec approved: acceptance = MOTA ≥0.75 on optical + 4 RF baselines.
Dedicated `run_benchmark(ticks=1000, seed=0, extra_sensors=+2RF)`:

- **MOTA 0.7589 / 0.7951 / 0.8280 / 0.7789 / 0.7690** (seeds 0–4, mean 0.786) — **passes ≥0.75 on all five seeds**; seed 0 is the thin one (+0.009)
- RMSE 20.1 m, bird track rate 0.169, loop 9.9 ms mean / 13.8 ms p95
- Artifact: `benchmarks/benchmark-20261213-130336.json`
- Evals: `rich-geometry-4rf` scenario subject MOTA +0.592 (500 ticks —
  shorter horizon penalizes MOTA vs. the 1000-tick acceptance run),
  margin vs. naive +0.907; artifact `evals/results/results-20261213-130133.json`

## Post-sweep update (2026-12-13): range measurements change the answer

The sweep concluded ≥0.9 needed ~5+ RF baselines, ≤0.5° DF, or a range
extension "not modeled". ADR-002 models it: `Detection.range_m` with EKF
`update_range`, association range gating, and single-sensor ranged seeding.
Verified result — sparse opt+2RF with 25 m 1σ RF slant range reaches
**MOTA 0.879–0.901** (seeds 0–2, 1000 ticks), i.e. range capability on the
*existing* 3-sensor geometry beats the 5-baseline bearing-only projection.
Full numbers in `experiments/tuning-log.md` (range section) and
`docs/adr/002-range-augmented-measurements.md`.

## Post-sweep update (2026-12-25): merge-gate retune lifts every geometry

EXP-008 diagnosed the residual error as close-pair competition — the
120 m `merge_duplicates` default was collapsing the second track of
drone pairs flying <120 m apart. Retuning to 50 m (verified seeds 0–4,
1000 ticks) improved **all** geometries:

| config | before (mean) | after (mean) |
|---|---|---|
| sparse opt+2RF + 25 m range | 0.891 | **0.919 — all seeds ≥0.9** |
| opt+4RF bearing-only | 0.786 | **0.860** |
| opt+4RF + 25 m range | 0.906 (seed 0) | **0.956 / 0.963** (seeds 0–1) |

The ≥0.9 aspirational tier is now met on the *sparse* range-augmented
geometry — no extra baselines required. Artifact:
`benchmarks/benchmark-20261225-222231.json`.
