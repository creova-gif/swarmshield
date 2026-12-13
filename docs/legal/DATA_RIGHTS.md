# Data Rights

## Principles

1. **Customer data belongs to the customer.** Full export in open formats
   (JSON/CSV/parquet) at any time, including on offboarding. No hostage
   retention — the switching-cost moat is workflow integration, not data.
2. **No training on customer data without explicit written authorization.**
   Default posture: customer telemetry is processed in-memory for tracking
   and optionally retained per contract; it is never used to train models
   or improve other customers' systems unless the contract says so.
3. **Aggregated statistics** (e.g., "median fix residual by range band")
   may inform product improvement only where contracts permit and only in
   non-identifying form.
4. **Our own synthetic data is unrestricted** — `sim/` scenarios carry no
   third-party rights issues.
5. **Sensor-captured data in the field** may include incidental personal
   data (faces, plates). Any optical pipeline storing imagery requires a
   retention/minimization policy before pilot deployment — currently N/A
   because no imagery is stored (bearings only).

## Current compliance posture

- No PII collected, stored, or transmitted. Detections are bearings +
  classifier scores only.
- Air-gapped deployment is a first-class config (counter-positioning
  moat), which also minimizes data-residency exposure.
- Before first pilot: legal review of customer telemetry rights,
  export format, and incident-notification terms.
