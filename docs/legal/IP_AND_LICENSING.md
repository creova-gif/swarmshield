# IP & Licensing — Open-Core Boundary

## Model

**Open-core**: the fusion kernel, simulator, and eval suite are intended to
be open source (permissive license — final choice pending; MIT or Apache-2.0
both fit, decide before first external release). Commercial value lives in
the layers below.

## Boundary (current proposal — finalize at Wave 3)

| Layer | License | Rationale |
|---|---|---|
| `fusion/` kernel (EKF, association, clustering, tracker) | OSS | Credibility engine; reviewers can verify benchmark claims |
| `sim/` + `evals/` | OSS | Reproducibility is the brand-trust moat — keep it open |
| Sensor drivers (real hardware adapters) | Commercial | Integration labor + calibration IP; the actual product surface |
| Protocol integrations (ASTM F3411/OpenCDS, C2 outputs) | Commercial | Customer workflow lock-in |
| Managed/pilot eval fixtures + outcome reports | Commercial | Compounding proprietary resources |
| Enterprise: audit logging, multi-site federation, support | Commercial | Classic open-core upsell |

## Obligations

- All OSS dependencies are permissively licensed (numpy, scipy, pydantic);
  run `cargo audit`/license scan equivalents before release.
- No copyleft contamination in the commercial layer.
- Contributed IP: external contributions require a CLA or equivalent
  assignment before merge — needed before any commercial licensing claim.

## Honest status

No license file exists yet; no external contributors; no patent filings.
This document is the intended boundary, not a legal instrument.
