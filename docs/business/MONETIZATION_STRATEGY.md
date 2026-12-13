# Monetization Strategy

## Phases

| Phase | Mechanism | Gate to advance |
|---|---|---|
| Now (synthetic) | None — research prototype | N/A |
| Pre-pilot | Paid integration services; design-partner discounts | Lab-tier eval results |
| Pilot | Per-site annual license ($2k–$10k) + integration fee | Working driver + pilot contract |
| Post-pilot | Tiered packaging (below); outcome-verified add-on | Verified outcome metrics from pilot data |

## Packaging sketch (validate with customers — do not assume)

- **Site license**: fusion kernel + N sensor drivers + local UI/alerting.
- **Driver pack**: per-sensor-modality add-on (RF DF array, optical, radar,
  acoustic). This is where hardware-agnosticism becomes revenue: customers
  buy drivers à la carte.
- **Protocol pack**: ASTM F3411/OpenCDS ingest + C2/federation outputs.
- **Assurance pack**: audit logging, tamper-evident track history,
  compliance reporting — sells to regulated buyers.
- **Managed eval**: periodic re-benchmarking against the customer's own
  recorded scenarios (requires authorized telemetry retention).

## Unit-economics watch-items

- Compute is trivial (~4 ms/tick numpy); infrastructure cost ≈ support
  labor. Gross margin is healthy if integration labor is productized
  (driver SDK + conformance test fixtures in `evals/`).
- The real cost center is sensor calibration/integration engineering —
  budget pilot pricing to cover it honestly rather than absorbing it.
