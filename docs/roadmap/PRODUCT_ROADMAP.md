# Product Roadmap

Gated sequence; each phase requires the evidence listed before the next
begins. Mirrors `docs/business/GO_TO_MARKET.md`.

## Phase 0 — MDP (current)

- [x] Fusion kernel: EKF + gated Hungarian + correspondence clustering +
      lifecycle (track-first, ADR-001)
- [x] Synthetic world + eval harness + versioned scenario suite
- [x] Moat docs, register, ADRs, CI gates
- [x] Honest plateau analysis (`experiments/tuning-log.md`)

**Exit criteria:** all met except spec MOTA≥0.9 — assessed unreachable
under current geometry; spec rescope required (see PROJECT_SPEC.md note).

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
