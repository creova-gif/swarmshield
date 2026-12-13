# Moat Architecture — How Defensibility Is Built Into the System

## Design decisions that carry moat weight

### ADR-001: hardware-agnostic fusion kernel

`fusion/` depends only on `models.py` (`Detection`, `Observation`, `Track`).
No sensor SDK, no network, no cloud. Consequences:

- **Switching-cost moat (future):** customers integrate once at the message
  boundary; ripping out SwarmShield means re-integrating every upstream
  sensor driver — genuine workflow lock-in, not data hostage.
- **Counter-positioning:** air-gapped/sovereign deployments are a config
  choice, not a fork. Incumbents built on cloud telemetry cannot match
  without restructuring.
- **Process power:** the kernel is pure deterministic math — fully testable,
  auditable, reproducible. This is what makes the eval suite meaningful.

### Correspondence-set clustering (`fusion/clustering.py`)

A cluster is a set of at most one detection per sensor, grown by best-match
extension and validated by residual consistency against its own fix. This
invariants-first design is what keeps ghost intersections rare enough that
seeding can require 3-sensor fixes — the load-bearing decision behind the
current MOTA plateau being coverage-bound rather than FP-bound.

### Track-first association (`fusion/pipeline.py`)

Association order is RF-first by design: RF bearings are noisier but always
present for drones; optical is precise but birds pollute it. Each track's
won rays must chain within `ray_chain_gate_m`, and `consistent_subset`
re-filters multi-sensor wins each tick. This is the domain-specific
orchestration a generic "detect → associate → update" wrapper does not have.

### Eval architecture as moat substrate

`evals/` separates **tier** (synthetic / lab / pilot / production) from
**scenario** (pinned seed + params). Maturity gates in
`docs/strategy/moat_register.yaml` may only advance on tier-appropriate
evidence. This discipline is itself a brand-trust asset: buyers can
distinguish verified claims from demos.

## What is deliberately NOT built yet

- Customer data lake / telemetry retention (needs authorized pilot data —
  see `docs/research/DATA_STRATEGY.md`).
- Rule graph / protocol library (ASTM F3411 etc.) — open-core boundary TBD.
- UI — nothing to host; `ui/` intentionally absent.
