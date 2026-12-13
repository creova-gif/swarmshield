# Data Strategy

## Tiers (mirrors eval tier tags)

| Tier | Source | Rights basis | Moat relevance |
|---|---|---|---|
| `synthetic` | `sim/world.py` — seeded generator | Fully owned | Reproducibility substrate only; zero competitive moat |
| `lab` | Recorded sensor feeds in controlled range | Owned by us | First real observability data; enables lab-tier M3 claims |
| `pilot` | Design-partner sites, contractually authorized | Explicit customer agreement required | The compounding asset: edge cases no competitor has |
| `production` | Operational telemetry | Per-customer contract; exportable | Outcome verification + pricing evidence |

## Rules

1. **No training/fine-tuning on customer data without explicit written
   authorization** — ever. Aggregated, anonymized *statistics* may be used
   only where the contract permits; raw telemetry never leaves the customer
   boundary by default.
2. Every dataset entering `evals/` carries provenance: source, license/
   consent basis, collection date, version. The manifest pins seeds/params
   for reproducibility.
3. Customer data is exportable in open formats at any time — portability is
   a contractual feature, not a favor (supports the switching-cost moat
   honestly).
4. Before any ML component (e.g., emitter fingerprinting, visual
   classifier) trains on non-synthetic data, a data-rights review entry is
   added to `docs/legal/DATA_RIGHTS.md`.

## Near-term dataset needs (priority order)

1. Real RF bearing noise characterization (is 1.0° Gaussian realistic?).
2. Optical detection/dropout/FOV behavior on real cameras.
3. Bird vs. drone RF-absence confirmation at operational ranges.
4. Multi-drone close-approach geometry (the current churn driver).
