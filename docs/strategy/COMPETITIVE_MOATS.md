# Competitive Moats — SwarmShield

Machine-readable source of truth: `moat_register.yaml` (same directory).
This document is the human-readable rationale; the register tracks maturity.

## Primary moats

### 1. Process power — domain-specialized fusion pipeline (M2)

The defensible artifact is not "a Kalman filter" — it is the accumulated set of
gates, lifecycle rules, and failure recoveries that make bearing-only
multi-sensor association work under clutter and dropout:

- Track-first gated Hungarian association (`fusion/association.py`):
  correspondence resolved by temporal continuity, not same-tick geometry.
- Ray-chain eligibility + joint-consistency filtering
  (`fusion/pipeline.py`, `fusion/clustering.py`): a track may only accumulate
  detections that can describe one physical point.
- Ghost-killing lifecycle (`fusion/tracker.py`): tentative death,
  no-fix pruning, speed-violation kill, duplicate merge.
- RF-corroboration classification: birds emit no RF, so emitter evidence is a
  structural clutter-rejection signal competitors cannot get from optics alone.

Replication challenge: the *components* are cloneable in days; the tuned gate
interaction surface (documented in `experiments/tuning-log.md`) is the part
that takes iteration against real edge cases to reproduce.

### 2. Proprietary resources — versioned eval suite (M2)

`evals/scenarios.json` pins five scenarios (dense swarm, bird-heavy,
degraded sensors, sparse) with seeds and tier tags; `evals/run.py` scores any
change against a naive baseline. This suite is the compounding asset: every
real-world failure mode added as a fixture makes future regressions
impossible to ship silently — and it is not derivable from public data.

## Supporting moats

- **Brand trust (M2):** honest benchmark reporting — the MOTA plateau is
  documented rather than hidden (`experiments/tuning-log.md`,
  `PROJECT_SPEC.md` status note). Reproducible artifacts in `benchmarks/`.
- **Counter-positioning (M1):** air-gapped, hardware-agnostic kernel — the
  fusion core consumes normalized `Detection` messages and emits `Track`s;
  no cloud dependency, no per-site telemetry, licensable on-prem.
- **Scale economies (M1):** ~4 ms/tick for 20 targets in pure numpy — cost
  per site is near zero, supporting usage-flat licensing.

## Not yet claimed

Switching costs, network effects, and compounding data moats remain M0–M1:
they require design partners and authorized operational data. Nothing in the
register claims otherwise.
