# Unit Economics (Illustrative — Pre-Revenue)

Per-site annual license at midpoint $6k/yr.

| Cost element | Estimate | Notes |
|---|---|---|
| Infrastructure | ~$0 | Air-gapped/on-prem; no cloud inference |
| Compute | ~$0 | ~4 ms/tick numpy on commodity hardware |
| Support | 4–8 hrs/yr × $150/hr = $600–1,200 | Assumes productized drivers; higher until then |
| Integration amortization | $10–30k one-time per site | Dominant cost; must be productized via driver SDK + conformance tests |
| Gross margin (license only, excl. integration) | ~80–90% | Healthy if integration is separately priced |

## What breaks the model

- Per-site bespoke calibration eating margin → mitigate with the driver
  conformance suite (`evals/` extension).
- Support burden from false-positive fatigue → the bird/clutter metrics
  (bird_track_rate, FP counts) are the operational KPIs to watch.

## Cost-per-verified-outcome (future metric)

Once pilot tier exists: cost to produce one verified track-hour =
(infra + support + amortized integration) / verified track-hours. This is
the number that makes outcome-based pricing defensible.
