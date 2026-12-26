# ADR-002: Optional Slant-Range Measurements in the Fusion Kernel
- **Status:** Accepted
- **Owner:** Justin Mafie

## Context

ADR-001 made track-first association the spine of the fusion kernel, but the
measurement model stayed bearings-only: every detection contributed an az/el
ray, position fixes came from multi-ray triangulation, and a track could
never observe range directly. The geometry sweep
(`experiments/geometry-sweep.md`) showed the residual accuracy ceiling is
observability, not association — bearing-only sensors at 1° noise leave
~30 m/ray cross-range uncertainty at operational ranges, and MOTA plateaued
near 0.5 on the sparse geometry no matter how the gates were tuned.

Real counter-UAS deployments increasingly field range-capable RF sensors
(TDOA/DRFM geolocation) and radar. The kernel needed a measurement path for
them that did not disturb the bearing-only path or invalidate existing
benchmarks.

## Decision

Add **optional** slant range to the detection contract and consume it at
three points, all inert when no sensor emits range:

1. `Detection.range_m` / `range_std_m` (Pydantic, `None` = bearing-only).
   `SensorConfig.range_noise_m` makes the sim emit range; `World` and
   `run_benchmark` expose `rf_range_noise_m` for the built-in RF pair.
   With the field unset, no RNG draws occur — every prior benchmark is
   bit-identical.
2. `ConstantVelocityEKF.update_range`: a 1-D nonlinear update
   (`h(x) = ||x − sensor||`, Jacobian = unit line-of-sight) with the same
   Mahalanobis innovation gate as the bearing update. It constrains only
   the along-ray coordinate; cross-range stays with bearing.
3. Consumption points:
   - `MultiTracker.update_with` applies a gated range update per ranged
     detection on both the fix and bearing-only paths.
   - `assign_detections` adds a sigma-scaled range residual to the
     association cost (Euclidean combination with the angular cost) plus a
     hard 4σ range gate.
   - `cluster_detections`/`_obs_from_cluster` emit a position fix from a
     single ranged detection (`_range_fix`), rescue fixes when bearings
     cannot triangulate, and tighten — never loosen — the two-ray std
     floor.
   - `MultiTracker.create_track` seeds from the lowest-noise ranged
     detection when no triangulated fix exists.

Seeding policy: the 3-sensor fix requirement is unchanged **except** that
an observation containing a ranged detection may seed from fewer sensors —
a bearing+range pair is already a complete fix. The class-consistency and
`has_track_near` dedup checks still apply, and bad seeds remain bounded by
the tentative-track lifecycle.

## Alternatives Considered

- **Collapse range+bearing into a Cartesian point update** (`update_position`
  on `sensor + range·dir`): simpler, but discards the anisotropic noise —
  along-ray error is `range_std` while cross-ray error is
  `range·bearing_std`, often an order of magnitude apart. The dedicated
  scalar update keeps the EKF honest.
- **Range only inside triangulation** (constrain the along-ray coordinate
  of `_closest_point`): helps fixes but leaves association and seeding
  untouched — the two places where observability actually binds.
- **Always-on range for all sensors**: rejected — it would silently change
  every existing benchmark's RNG stream and conflate "kernel supports
  range" with "deployment has range".

## Consequences & Failure Modes

- Verified (1000 ticks): sparse opt+2RF geometry with 25 m RF range
  scores **MOTA 0.907–0.940 across all five seeds** (0.912 / 0.907 /
  0.927 / 0.911 / 0.940, mean 0.919; artifact
  `benchmarks/benchmark-20261225-222231.json`) after the EXP-008
  merge-gate retune (120 m → 50 m, which recovered ~+0.03 MOTA by
  stopping the collapse of second tracks on close drone pairs).
  RMSE ~15 m and bird-track rate falls (range fixes make bird tracks
  converge faster to classified-BIRD or die as tentative).
- The aspirational MOTA ≥ 0.9 tier is **met on all five measured seeds**
  on synthetic data with radar/TDOA-class range noise — it no longer
  requires 5+ bearing-only baselines. The bearing-only acceptance gate
  also improved to 0.843–0.872 (mean 0.860) on opt+4RF.
- Failure mode: a *bad* range (multipath, spoofing) can now seed tracks
  directly. Mitigations in place: innovation gate on `update_range`, the
  association range gate, tentative-track lifecycle, and class-consistency
  checks. Lab-tier validation with real range error statistics is a Phase
  1/2 dependency, not yet evidenced.
- Loop cost stays ~2–6 ms mean — far under the 50 ms gate.
