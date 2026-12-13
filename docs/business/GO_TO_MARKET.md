# Go-to-Market

## Sequence (each step gated)

1. **Now:** open-source release of kernel + sim + eval suite (clean README,
   reproducible benchmarks). Goal: credibility + contributor/driver interest.
   *Gate: CI green, license chosen, CONTRIBUTING.md in place.*
2. **Lab validation:** record real sensor noise, add `tier: lab` scenarios to
   `evals/`. Goal: replace synthetic-only claims.
   *Gate: lab-tier M3 evidence in the moat register.*
3. **Design partners:** 2–3 sites (airport/utility/port) under paid or
   discounted pilot with explicit telemetry-rights clauses
   (`docs/legal/DATA_RIGHTS.md`). Goal: first `tier: pilot` fixtures — the
   real moat asset.
   *Gate: signed pilot agreements with data authorization.*
4. **Commercial launch:** per-site licensing + driver packs. Goal: first
   revenue + M4 moat evidence.
   *Gate: purchase orders, not LOIs.*

## Channels

- Direct to critical-infrastructure security teams (long cycle, high ACV).
- Integrators/system integrators who already sell sensors — SwarmShield as
  the fusion layer under their hardware (fits the hardware-agnostic moat).
- Open-source community → design-partner pipeline (defensible only if the
  eval suite stays the quality bar).

## Anti-goals

- No marketplace, no community features, no growth hacks — the buyer is a
  security operations team, not a consumer.
- No cloud SaaS motion: air-gapped is the requirement, not a limitation.
