# ADR-001: Track-First Association with Residual Geometric Seeding
- **Status:** Accepted
- **Owner:** Justin Mafie

## Context

Multistatic bearings-only fusion (one optical mast + two omnidirectional RF
receivers) must turn per-sensor az/el rays into tracks for 20 drones among
10 birds. The original design clustered same-tick detections geometrically
and tracked the resulting position fixes. It failed structurally: bearing
rays are infinite, so a skew-line closest-approach test admits almost any
cross-target pair. Every drone's RF ray "corroborated" every cluster, ~98%
of triangulated fixes landed >150 m from truth (median ~490 m), and the
benchmark scored RMSE 51.2 m / MOTA -0.84 with 17k false positives from
ghost intersections that spawn and survive 30 ticks each.

## Decision

Resolve cross-sensor correspondence by **temporal continuity, not same-tick
geometry**:

1. Each tick, `assign_detections` runs a gated Hungarian assignment of each
   sensor's detections to *existing* track predictions, scored by angular
   innovation normalized by sensor noise plus capped track uncertainty
   (`association.py`).
2. A track that wins detections from >=2 distinct sensors triangulates its
   *own* rays into a position fix (`tracker.update_with`), with a
   `_consistent_subset` residual prune when >=3 rays compete. Ghosting is
   structurally impossible once a track exists — a track can only ever fix
   on rays its own prediction gated.
3. Geometric clustering (`cluster_detections`, correspondence sets of <=1
   detection per sensor) runs **only on residual unclaimed detections** to
   seed new tracks. Seeding requires a 3-sensor fix plus a
   bird-classifier consistency check — a two-ray midpoint cannot
   distinguish a target from a ghost intersection.
4. Lifecycle suppresses residual ghosts: tentative tracks die fast
   (`tentative_delete_misses`), any track without a multi-sensor fix for
   `no_fix_delete_ticks` is deleted, and `merge_duplicates` collapses
   tracks within 120 m.

## Alternatives Considered

- **Cluster-first, track-the-fixes (original):** rejected — the ghost
  intersection problem is inherent to bearings-only same-tick geometry.
- **Global multi-frame assignment / MHT:** correct in principle but a much
  heavier implementation for a synthetic baseline; revisit if association
  ambiguity remains after tuning.
- **Rao-Blackwellized / PDA filters:** soft-assignment could help marginal
  cases; deferred — Hungarian gating is simpler, deterministic, and
  auditable, which the process-power moat requires.

## Consequences & Failure Modes

- **Birth bottleneck:** mitigated on two axes — joint-consistency
  reassignment frees rays stolen by bad fixes, and bearing-persistence
  streaks seed bearing-only tracks from residual rays that recur across
  contiguous ticks (optical seeds additionally require a drone-like
  classifier score). A residual 3-sensor cluster still seeds fully
  triangulated tracks.
- **Ray stealing:** Hungarian assigns each detection to at most one
  track, so a ghost near a real bearing can claim the ray. Mitigated by
  fast tentative death, no-fix pruning, and a joint-consistency second
  round — a track whose >=3 won rays cannot share a common fix keeps
  only the agreeing subset, and freed rays re-assign to the
  best-matching *other* track. Tracks re-anchor when their fixes
  persistently disagree with the filter by many sigmas.
- **Loop cost:** solved — `assign_detections` and the ray-chain
  eligibility check are vectorized over track x detection / held-ray x
  detection matrices; measured 5.8 ms CPU mean / 8.5 ms p95 per tick
  (100 ms budget), down from 292 ms. Timing is `time.process_time` —
  wall-clock flakes under unrelated machine load.
- Verified on `benchmarks/benchmark-20261212-230413.json`
  (tier=synthetic): RMSE 22.3 m, MOTA 0.486, misses 6964, FP 3315,
  bird-track rate 0.17 (baseline was RMSE 51.2, MOTA -0.84,
  misses 19459, FP 17399). Versioned eval suite (`evals/`, 5 pinned
  scenarios) shows MOTA margin +0.26 to +0.87 over a naive
  cluster-geometry baseline.
