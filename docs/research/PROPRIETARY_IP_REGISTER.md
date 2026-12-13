# Proprietary IP Register

| Asset | Type | Status | Location | Notes |
|---|---|---|---|---|
| Track-first gated association pipeline | Copyrightable software | Internal, unlicensed | `src/swarmshield/fusion/` | Original composition of established techniques; no patent claim |
| Correspondence-set clustering + consistency pruning | Copyrightable software | Internal | `src/swarmshield/fusion/clustering.py` | Same |
| Versioned eval suite (scenarios + naive baseline + runner) | Copyrightable software + dataset | Internal | `evals/` | Scenarios are synthetic; becomes proprietary when pilot fixtures added |
| Tuning log / experiment registry | Trade-secret-adjacent documentation | Internal | `experiments/`, `docs/research/` | Documents what does NOT work — real engineering value |
| ADR-001/002 design decisions | Copyrightable documentation | Internal | `docs/adr/` | |
| Future: emitter fingerprint model | Potentially patentable? | Not started | — | Requires professional prior-art search before any claim |
| Future: pilot telemetry dataset | Licensed data asset | Not started | — | Data rights per `docs/legal/DATA_RIGHTS.md` |

## Licensing posture

Open-core (see `docs/legal/IP_AND_LICENSING.md`): kernel + sim + eval suite
intended open source; commercial value in managed deployments, sensor
drivers, protocol integrations, and accumulated eval fixtures. Nothing in
the repo currently asserts exclusive ownership of third-party code — all
dependencies are standard OSS (numpy, scipy, pydantic) under permissive
licenses.
