# Moat Verification — How Maturity Gates Advance

## Rule

A moat gate (M0–M6) advances only with evidence at the appropriate tier:

| Gate | Minimum evidence |
|---|---|
| M0→M1 | Literature/prior-art review + hypothesis documented |
| M1→M2 | Working prototype in repo |
| M2→M3 | Reproducible benchmark artifact (`benchmarks/` or `evals/results/`) |
| M3→M4 | Paying customer validation |
| M4→M5 | Compounding usage data |
| M5→M6 | Sustained independent support |

Synthetic-tier evidence caps a moat at M3. No synthetic result may be
described as "proven" or "commercially validated."

## Current gate evidence

| Moat | Gate | Evidence artifact |
|---|---|---|
| Process power | M2 | `benchmarks/benchmark-20261212-184415.json`, `evals/results/results-20261212-185028.json`, 18 tests |
| Proprietary resources | M2 | `evals/scenarios.json` manifest + baseline runner |
| Brand trust | M2 | `docs/THREAT_MODEL.md`, honest plateau documentation in `experiments/tuning-log.md` |
| Counter-positioning | M1 | ADR-001 architecture; no commercial validation |
| Scale economies | M1 | 4.4 ms/tick measurement; no cost model validated |
| Switching costs / network effects | M0–M1 | Hypotheses only — require customers |

## Verification checklist per milestone

- [ ] Benchmark artifact committed and tier-tagged
- [ ] `moat_register.yaml` `latest_verified_result` cites the artifact
- [ ] Negative results recorded in `experiments/` and
      `docs/research/EXPERIMENT_REGISTRY.md`
- [ ] No claim exceeds the evidence tier
