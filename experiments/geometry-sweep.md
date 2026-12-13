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
