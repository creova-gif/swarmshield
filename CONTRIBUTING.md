# CONTRIBUTING — swarmshield

## Setup

```bash
uv sync            # or: pip install -e .
```

Python 3.12+. Gates (all must pass before merge):

```bash
ruff check src tests evals
mypy --strict src/
pytest
```

CI runs the same gates via `.github/workflows/ci.yml`.

## Rules that are not negotiable

1. **Deterministic tests.** Every change ships with deterministic unit tests.
   Never weaken a gate or threshold to make a test pass — if a benchmark
   regresses, fix the code or document the regression honestly.
2. **Honest benchmarks.** Never claim benchmark numbers without a run.
   Benchmark artifacts live in `benchmarks/` and `evals/results/` and are
   tier-tagged (`synthetic` today). Synthetic results are never presented as
   pilot or production measurements.
3. **Moat register.** Update `docs/strategy/moat_register.yaml` whenever a
   capability, benchmark, or maturity gate (M0–M6) changes. Never inflate a
   maturity gate without reproducible evidence.
4. **ADRs.** Non-trivial design choices go in `docs/adr/` using
   `000-template.md`.
5. **Secrets.** Never commit `.env`, keys, or PII/PHI fixtures.

## Benchmarking notes

- `evals/run.py` scores the pipeline against a naive cluster-geometry
  baseline across manifest-pinned scenarios — run it after fusion changes.
- Timing-sensitive assertions assume an unloaded machine; if `test_benchmark`
  fails only on loop time while the host is saturated, re-run it in isolation
  before investigating.
