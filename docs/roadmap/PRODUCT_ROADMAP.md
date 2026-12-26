# Product Roadmap

Gated sequence; each phase requires the evidence listed before the next
begins. Mirrors `docs/business/GO_TO_MARKET.md`.

## Phase 0 — MDP (current)

- [x] Fusion kernel: EKF + gated Hungarian + correspondence clustering +
      lifecycle (track-first, ADR-001)
- [x] Synthetic world + eval harness + versioned scenario suite
- [x] Moat docs, register, ADRs, CI gates
- [x] Honest plateau analysis (`experiments/tuning-log.md`)

**Exit criteria:** all met. Spec rescoped 2026-12-13 (approved): MOTA ≥0.75
on optical + 4 RF baseline geometry; `rich-geometry-4rf` eval scenario pins
the target tier. **Verified:** dedicated 1000-tick acceptance runs MOTA
0.843–0.872 across seeds 0–4 (mean 0.860) after the EXP-008 merge-gate
retune — **acceptance met on all five seeds with margin**. The ≥0.9
aspirational tier is also met on synthetic data: sparse opt+2RF + 25 m RF
slant range scores 0.907–0.940 (mean 0.919, all seeds ≥0.9;
`benchmarks/benchmark-20261225-222231.json`).

## Phase 1 — Real observability

- [ ] One real sensor driver (RF DF array preferred — feeds the core moat); `DetectionSource` protocol + JSONL replay driver landed (`src/swarmshield/drivers/`)
- [ ] `tier: lab` scenarios in `evals/` with recorded noise
- [ ] Lab-tier benchmark replication of synthetic results

**Exit criteria:** M3-grade evidence at lab tier in moat register.

## Phase 2 — Design partners

- [ ] 2–3 paid/discounted pilots with telemetry-rights clauses
- [ ] First `tier: pilot` fixtures in `evals/` (the real moat asset)
- [ ] Protocol integration decision (ASTM F3411/OpenCDS)

**Exit criteria:** M4 evidence; first revenue.

## Phase 3 — Commercial product

- [ ] Packaging per `docs/business/PRICING_PACKAGING.md`
- [ ] Assurance/audit pack; tamper-evident track history
- [ ] Optional: JPDA/MHT or emitter fingerprinting if pilot data justifies
      (EXP-005/006 in `docs/research/EXPERIMENT_REGISTRY.md`)

## Explicitly deferred

UI, radar/acoustic modalities, multi-site federation, any ML component —
each waits for pilot evidence rather than speculative build-out.
