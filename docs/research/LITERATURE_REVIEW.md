# Literature Review — Multistatic Bearing-Only Tracking

Scope: techniques relevant to `fusion/`. Reviewed for prior art before any
novelty claim (per `RESEARCH_AGENDA.md` §2). No claim in this codebase is
currently asserted as novel research — the implementation is an original
composition of established methods.

## Established techniques in use

| Technique | Where | Prior art |
|---|---|---|
| Constant-velocity EKF, Joseph-form update | `fusion/ekf.py` | Standard (Bar-Shalom); bearing-only EKF observability caveats well known |
| Gated Hungarian (2-D) assignment | `fusion/association.py` | Blackman & Popoli; JPDA/MHT are the heavier alternatives deliberately deferred |
| Ray-pair closest-approach triangulation, median-of-pairs robust fix | `fusion/clustering.py` | Classical multistatic TDOA/bearing triangulation; median aggregation is a standard robustification |
| Track lifecycle (tentative/confirmed/coasted/deleted) | `fusion/tracker.py` | Standard MHT-free tracker management (Blackman) |

## Relevant literature (not yet implemented)

- **JPDA / MHT** — principled handling of association ambiguity in dense
  swarms; the current single-best-assignment + ray-chain gates are a
  deliberate MDP simplification. Candidate for the close-pair churn problem
  documented in `experiments/tuning-log.md`.
- ** bearings-only tracking observability** — range observability requires
  sensor maneuver or multiple static sensors; our 3-static-sensor geometry
  is marginal, which is the root cause of the MOTA plateau.
- **RF emitter fingerprinting / specific emitter identification (SEI)** —
  could provide per-emitter identity that bearing-only RF lacks; the single
  highest-leverage research direction for this codebase.
- **Random-finite-set (PHD/CPHD) filters** — natural fit for unknown and
  varying target counts; heavier lift, revisit after pilot data.

## Novelty posture

Nothing here is claimed as novel. If a genuinely new result emerges (e.g.,
a seeding rule that provably bounds ghost rate under emitter ambiguity),
it goes through `experiments/` with hypothesis + baseline + negative
findings before any IP claim (`docs/legal/IP_AND_LICENSING.md`).
