# Replication Challenge — SwarmShield

Run at each major milestone per the Moat-Driven directive. Latest: 2026-12-12,
post track-first fusion refactor.

## Assumption

Competitor has: frontier AI models, AI coding agents, open-source software,
experienced engineers, funding, and access to our public repo/docs.

## What they can reproduce

| Horizon | Reproducible | Effort |
|---|---|---|
| 24 hours | Repo structure, sim world, EKF skeleton, basic Hungarian association, README claims | An AI agent working from `AGENTS.md` + ADRs |
| 1 week | Working track-first pipeline at roughly current MOTA; all 18 tests; CI gates | Small team + agent; the code is the spec |
| 1 month | Feature parity on synthetic benchmarks; maybe a radar or acoustic driver | Funded team; sensor drivers are the long pole |
| 3 months | Parity plus one real sensor integration and pilot deployment | Requires hardware access and calibration data |
| 6+ months | Better accuracy via proprietary datasets, emitter fingerprinting, field-tuned gates | Needs authorized operational data we don't have yet |
| Multi-year | Institutional trust, procurement acceptance, accumulated edge-case fixtures | Relationship- and data-bound |

## Weakest assumptions to harden

1. **The moat is currently mostly code, and code is cheap.** The eval suite
   and tuning log help but are also visible. The durable assets must become
   *authorized operational data* and *verified outcomes* — both blocked on
   design partners (TASKS Wave 3).
2. **Sensor drivers are the real product surface.** A competitor with a
   radar driver beats us on observability regardless of fusion quality.
   Priority: land one real driver to prove the hardware-agnostic boundary.
3. **Accuracy story is synthetic-only.** Until lab/pilot tier results exist,
   brand-trust claims are provisional — documented honestly in the register.

## Conclusion

The defensible core today is the *disciplined eval + honest reporting
process*, not the algorithm. That is worth something (it prevents silent
regressions and supports procurement) but is not yet a business moat. The
next milestone that changes the replication math is the first authorized
pilot dataset entering `evals/` at `tier: pilot`.
