# Business Model

## Model

Venture-startup / research-prototype path per `PROJECT_SPEC.md`:
**$2k–$10k per site per year**, air-gapped license, sold to regional
airports, utilities/substations, maritime ports, and critical-infrastructure
security teams.

## Why this ICP

- Regulatory pressure to detect/coordinated-respond to unauthorized drones
  (post-2024 counter-UAS rulemaking in many jurisdictions).
- Air-gapped/sovereign requirement rules out cloud-only trackers.
- Existing C-UAS suites are hardware-bundle expensive; a software-only
  fusion layer that works with sensors the customer already owns undercuts
  the bundle.

## Revenue logic

- **License**: annual per-site fee covering the fusion kernel + drivers +
  support. Price anchored to "one avoided security incident" economics,
  not to sensor count.
- **Services (early)**: sensor-integration and calibration labor — real
  revenue while the product matures, and the source of the proprietary
  edge-case data that feeds the eval suite.
- **Future**: outcome-verified pricing tier (see
  `docs/strategy/COUNTER_POSITIONING.md`) once pilot telemetry defines
  "verified track-hour" contractually.

## What must be true

1. At least one real sensor driver (the hardware-agnostic boundary is
   currently only exercised synthetically).
2. Lab-tier benchmark results before any paid pilot.
3. A design partner willing to authorize telemetry use for eval fixtures.
