# Experiment Log — Fusion Tuning & Coverage Analysis

All runs: `World(n_drones=20, n_birds=10, dropout=0.2, dt=0.1)`, `FusionPipeline(dt=0.1)`,
1000 ticks unless noted, metrics via `EvalAccumulator` (MATCH_GATE_M = 75 m).
Tier: **synthetic**. Deterministic per seed (verified: identical repeat runs).

## Verified baselines (current code)

| seed | MOTA | RMSE (m) | bird rate | misses | FP |
|------|------|----------|-----------|--------|-----|
| 0    | 0.486 | 22.3 | 0.167 | 6964 | 3315 |
| 1    | 0.518 | 22.0 | 0.117 | 7751 | 1885 |
| 2    | 0.541 | 20.6 | 0.201 | 6558 | 2619 |

Benchmark artifact: `benchmarks/benchmark-20261212-184415.json` (seed 0, 1000 ticks,
loop 4.4 ms mean / 6.2 ms p95 — well under the 25 ms gate).

## Parameter sweeps (seed 0, 1000 ticks) — all within noise of baseline

| knob | values tried | result |
|------|--------------|--------|
| `ray_gate_sigmas` (perpendicular ray gate) | 3.0 / 3.5 / 4.0 / 8.0 | 3.5 best (+0.061 vs 8.0); 3.0/4.0 ≈ tie. **Kept 3.5** |
| `position_gate_m` | 60 / 120 | 60 better (−0.013 vs +0.061 MOTA delta earlier). **Kept 60** |
| `ray_chain_gate_m` | 60 / 100 | 60 better (−0.045 vs −0.125). **Kept 60** |
| `merge_gate_m` | 0 / 15 / 30 / 60 / 120 | Non-monotonic (30→0.521, 15→0.474 on seed 0) but **does not replicate on seed 1** (120→0.518 vs 30→0.509). Seed noise — **kept 120** |
| `no_fix_delete_ticks` | 15 / 30 / 45 | 30 best (0.466 / 0.486 / 0.485). **Kept 30** |
| `confirm_hits` | 2 / 3 | tie (0.483 vs 0.486). **Kept 3** |
| `fix_residual_gate_m` | 100 / 150 / 250 | 150 best (0.416 / 0.486 / 0.449). **Kept 150** |
| `pair_gate_m` (residual clustering) | 60 / 75 | Seed-0 gain (0.507) does **not** replicate: seed1 0.507 vs 0.518 baseline, seed2 identical. **Kept 75** |
| output tentative tracks | on / off | 0.483 vs 0.486 — slightly worse (FP up). **Kept off** |
| `_meas_std` from `bearing_std_rad` | on / off | **Kept on**: 0.486 vs 0.448 on seed 0 |
| two-ray / two-sensor seeding | tried earlier | Reverted — ghost flood (FP ~4000). Birds emit no RF but drone↔drone RF pairing ambiguity is unresolvable at seed time |

## Coverage diagnosis (seed 0, 1000 ticks)

- 20 000 drone-frames total. Covered (DRONE track ≤75 m): 13 165 (66 %).
- Misclassified-but-covered: **0**. Uncovered with *no* track of any class/status within 75 m: 6 658.
- Including TENTATIVE tracks changes almost nothing (only ~177 near-frames are tentative).
- **Misses are coverage gaps, not classification or output-filtering losses.**
- Per-drone cover@75m ranges 0.20–1.00. Worst drones (d05, d06, d08, d13, d14) show high
  track churn: nearest track_id changes every few ticks — tracks die and reseed rather
  than holding identity. Mean drone-pair separation <120 m is ~1 pair/tick; sub-100 m
  approaches occur (d5–d13 min 32 m), inside association gates.
- Optical FOV coverage is **not** the discriminator: poorly covered drones d06/d14 have
  ~100 % FOV coverage; well-covered d09 has only 29 %.

## Interpretation (honest)

MOTA ~0.49–0.54 is a **structural plateau** for this sensor geometry, not a tuning
deficit: 3 bearing-only sensors (1 optical @0.25°, 2 RF @1.0°), 20 % per-sensor
dropout, 20 drones in a compressed swarm at 0.4–2.5 km. RF cross-range noise alone is
~30 m per ray at 1.5 km; when two drones fall inside each other's association gates,
Hungarian assignment swaps or corrupts both tracks, producing the observed churn.
The MOTA ≥0.9 spec target is **not reachable** with this geometry; it should be
re-scoped (more RF baselines, narrower swarm, or range-bearing sensors) or the spec
amended. All knob sweeps above are documented so the plateau is not re-litigated.

## Next levers (not yet tried)

- Joint multi-frame assignment / track-oriented MHT for close drone pairs.
- RF+RF two-ray seeding gated by temporal consistency (tentative tracks that must
  re-fix within N ticks) — earlier attempt flooded ghosts; needs a stricter
  confirmation rule.
- Per-detection identity-free RF clustering across ticks (RF rays have no per-emitter
  ID, so emitter tracking is itself a research problem — see RESEARCH_AGENDA).

## Bearing-persistence streak seeding (2026-12-13)

The "RF+RF / two-ray seeding gated by temporal consistency" lever, implemented as
`_streak_detections` in `pipeline.py`: a residual ray that recurs within a
2.5-sigma angular gate in >=9 of the last 12 ticks may seed a track via a
two-sensor `cluster_detections` fix (>=2 distinct sensors, same class-consistency
and `has_track_near` dedup as the 3-sensor path).

| config | seed 0 | seed 1 | seed 2 |
|---|---|---|---|
| baseline (no streaks) | 0.486 | 0.518 | 0.541 |
| streaks 6/10 @3.0sig | 0.480 | — | — |
| streaks 9/12 @2.5sig (**kept**) | **0.508** | **0.556** | 0.530 |

Effect is consistent: misses drop ~1 300–1 400/tick-run on every seed
(6964→5573, seed0) at the cost of ~+800–950 false positives — net MOTA
+0.022 / +0.038 / −0.011 (mean +0.016). Bird track rate rises on some seeds
(0.167→0.196, seed0; seed2 0.285) — streak ghosts sometimes classify bird,
which keeps them out of the drone FP count but inflates the bird metric.
Loop time ~7.6 ms mean (was 4.4) — still far under the 25 ms gate.

Verdict: **kept** — it attacks the documented binding constraint (coverage
gaps, not classification). Remaining untried: joint multi-frame assignment,
per-emitter RF tracking.

## Range-augmented measurements (2026-12-13, ADR-002)

The "range-measurement extension" lever from the untried list is implemented:
`Detection.range_m`/`range_std_m`, `SensorConfig.range_noise_m`, EKF
`update_range`, range term in `assign_detections`, `_range_fix` seeding in
clustering, and ranged-seed fallback in `create_track`. All inert when no
sensor emits range (no extra RNG draws — prior benchmarks bit-identical).

500-tick seed-0 sweep (`rf_range_noise_m` = 1σ slant-range noise on both
built-in RF sensors; +2 RF extras carry the same noise on the 4RF geometry):

| config | MOTA | RMSE | misses | FP |
|---|---|---|---|---|
| sparse, no range | +0.193 | 28.1 | 4602 | 3467 |
| sparse, range σ=50 m | +0.741 | 24.4 | 1448 | 1144 |
| sparse, range σ=25 m | +0.809 | 17.7 | 1194 | 710 |
| sparse, range σ=10 m | +0.796 | 14.2 | 1271 | 771 |
| sparse, range σ=5 m | +0.785 | 12.2 | 1316 | 832 |
| 4RF, range σ=25 m | +0.845 | 17.3 | 880 | 666 |
| 4RF, range σ=15 m | +0.836 | 15.2 | 828 | 811 |

1000-tick verification (the number that matters):

| config | seed 0 | seed 1 | seed 2 | seeds 3–4 |
|---|---|---|---|---|
| sparse + RF range σ=25 m | 0.879 | **0.901** | 0.899 | 0.894 / 0.882 |
| 4RF + RF range σ=25 m | 0.906 | — | — | — |

Five-seed mean for sparse+r25: **0.891** — within ~0.01 of the ≥0.9 tier;
only seed 1 clears it outright.

Artifacts: `benchmarks/benchmark-20261213-183254.json` (sparse+r25, seed 1,
MOTA 0.9015, RMSE 15.3 m, loop 2.2 ms mean), eval scenario
`range-augmented` in `evals/results/results-20261213-183245.json`
(subject +0.809 vs naive −0.333 at 500 ticks, margin +1.143 — largest in
the suite).

Findings:

- Range is the single biggest accuracy lever measured: sparse geometry
  0.19→0.88–0.90, roughly matching the former 4–5× bearing-only baseline
  requirement at a fraction of the hardware cost.
- MOTA saturates ~0.80–0.91 regardless of range σ below ~25 m — the
  residual is misses+FP (~1.7–2.0k/20k drone-ticks), i.e. lifecycle and
  association churn, not fix precision. confirm_hits=2 / longer
  delete_misses gave only +0.005 — not adopted.
- Bird track rate *falls* with range (0.29→0.15 at 1000 ticks): ranged
  fixes converge bird tracks to classified-BIRD or kill them as
  tentative faster.
- ≥0.9 is *approached* on synthetic data with TDOA/radar-class range
  noise (five-seed mean 0.891, best seed 0.902) — only on the
  range-capable configuration. The bearing-only
  spec gate (≥0.75 on opt+4RF) is unchanged.

## 2026-12-14 — merge-gate retune closes the residual gap (EXP-008)

Diagnosis of the residual ~0.01–0.02 MOTA gap (sparse opt+2RF + 25 m range,
500 ticks, seed 0): of ~1154 misses, ~750 are close-pair competition — the
nearest track exists but lost the Hungarian to another GT, or is already
claimed by a different drone. GT pairs fly ≤150 m apart ~1100 pair-ticks
per 500 ticks. `merge_duplicates` at its 120 m default was collapsing the
second track of every pair separated <120 m — a guaranteed miss for one
drone plus respawn churn.

Sweep (500 ticks, seed 0 unless noted; `merge_gate_m` is the only variable):

| merge gate | MOTA | RMSE | miss | FP | ID switches |
|---|---|---|---|---|---|
| 200 | 0.680 | — | — | — | — |
| 160 | 0.721 | — | — | — | — |
| 120 (old default) | 0.809 | 17.7 | 1194 | 710 | 1 |
| 90 | 0.816 | — | — | — | — |
| 75 | 0.839 | — | — | — | — |
| 70 | 0.823 | 17.6 | 811 | 950 | 13 |
| 60 | 0.838 | 18.1 | 751 | 846 | 19 |
| **50** | **0.854** | 17.5 | 683 | 764 | 16 |
| 40 | 0.853 | 17.9 | 627 | 816 | 28 |

Seed check at merge=50 (500 ticks): seed 1 **0.855** (was 0.826),
seed 2 **0.876** (was 0.830) — consistent ~+0.035 across seeds.

Also swept and rejected on this config: `inconsistent_fix_delete_ratio`
{6.0, 4.0, 2.5} all worse (0.769/0.734/0.724 — kills real tracks);
`no_fix_delete_ticks` {15, 20, 45} all worse (0.804/0.789/0.775).

1000-tick verification with merge=50 (the number that matters):

| config | seeds 0–2 | seeds 3–4 |
|---|---|---|
| sparse + RF range σ=25 m | 0.912 / 0.907 / 0.927 | 0.911 / 0.940 |
| opt+4RF bearing-only | 0.853 / 0.843 / 0.867 | 0.864 / 0.872 |

Five-seed means: sparse+r25 **0.919** (all seeds ≥0.9 — the aspirational
tier is met for the first time); opt+4RF bearing-only **0.860** (was
0.786). Dedicated artifact: `benchmarks/benchmark-20261225-222231.json`
(seed 1, MOTA 0.907, RMSE 15.1 m, loop 3.5 ms mean).

The wide merge gate was hurting close drone pairs in *every* geometry —
bearing-only included. Trade-off noted: ID switches rise to ~16–32 per
1000-tick run (from ~1), still far inside the MOTA budget since switches
only cost when they cross the 75 m match gate.

## position_gate_m / dedup-gate sweep (post merge=50, sparse+RF-range σ=25 m, 500 ticks seed 0)

`position_gate_m` couples the clustering admission gate and the
`has_track_near` seeding-dedup gate, so this sweep moves both. Tested
whether the 60 m dedup gate still blocks second-track seeding for close
pairs after the merge retune.

| gate | MOTA | RMSE | miss | FP | ID sw |
|---|---|---|---|---|---|
| 30 | 0.833 | 18.2 | 616 | 1014 | 38 |
| 40 | 0.814 | 18.3 | 662 | 1174 | 27 |
| 50 | 0.850 | 17.8 | 613 | 869 | 21 |
| **60** | **0.854** | 17.5 | 683 | 764 | 16 |
| 75 | 0.846 | 18.6 | 653 | 857 | 31 |

Rejected: 60 m remains optimal; spread is ±0.02, within seed noise, and
no value shows a consistent direction. The dedup gate is not the
binding constraint for close pairs — `merge_duplicates` was.

## merge-gate separability diagnostic (why std-aware merge was rejected)

Instrumented `merge_duplicates` on the range config (500 ticks, seed 0)
and labeled every track pair <200 m by nearest drone truth. This
measures whether a covariance/uncertainty-aware merge gate could beat
the fixed 50 m gate.

| pair label | n | d p10/p50/p90 (m) | mean-std med/p90 (m) |
|---|---|---|---|
| same-drone (true duplicate) | 249 | 45 / 82 / 112 | 16 / 41 |
| distinct drones | 1707 | 89 / 138 / 190 | 12 / 23 |
| mixed (drone + ghost/bird) | 310 | 113 / 148 / 185 | 18 / 39 |
| ghost-ghost | 127 | 82 / 110 / 193 | 38 / 48 |

Findings:

- True duplicates live *farther* than the gate: only 29/249 same-drone
  pairs are <50 m; 87 are 50-80 m and 124 are 80-120 m (coasting/diverged
  second tracks). The 50 m gate catches ~12% of duplicates.
- But distinct pairs also populate 50-80 m (98) and even <50 m (19) —
  the distance distributions overlap almost completely.
- `position_std` does not separate the classes either: same-drone med
  16 m vs distinct med 12 m (p90s 41 vs 23 — some signal but heavy
  overlap); ghost-ghost is the only cleanly separable class (std ~38 m).
- Conclusion: no (distance, std) gate can cleanly split same-drone
  duplicates from distinct close pairs. A Mahalanobis/std-aware variant
  would trade wrong-merges for missed-merges at roughly even odds —
  rejected on evidence, not intuition. Remaining duplicate FP (~200-400
  ticks/500) needs upstream prevention (duplicate-birth suppression) or
  joint multi-frame assignment, both deferred pending pilot data.

Follow-up discriminator check (same diagnostic, hits/tentative captured):
in the 50-120 m band, same-drone duplicates have min-hits median 8 vs
distinct pairs 19 — but low min-hits selects ghost-ghost pairs (78%
<=3) far more than duplicates (30%). Every hits threshold K in
{2,3,4,6,9} yields wrong-merges > right-merges (best ratio 0.79 at
K=2). Hits-gated extended merge rejected on the same evidence.
