# Competitor Landscape — Counter-Drone Fusion

Assessment date: 2026-12-12. Sources: public product literature; no
customer interviews yet — treat share/positioning claims as hypotheses.

## Segments

| Segment | Examples | Model | Fusion approach |
|---|---|---|---|
| Turnkey C-UAS suites | Dedrone, Aaronia, Robin Radar, Blighter, Fortem | Hardware + software bundle, per-site license | Tightly coupled to own sensors; fusion is a feature, not a product |
| Radar-first trackers | Robin, Blighter, Echodyne | Sensor sale + software | Radar tracks natively; RF/optical fusion is add-on |
| RF detection | Aaronia AARTOS, CRFS | RF-only or RF+optical | Direction-finding only; no true multistatic position fixes |
| Research/open | OpenSkiron, various academic JPDA/MHT trackers | OSS | Bearing-only multistatic fusion exists in literature but is not productized for clutter rejection |

## Where SwarmShield differs

- **Hardware-agnostic kernel** (ADR-001): consumes normalized `Detection`
  messages; any bearing sensor plugs in. Incumbents' fusion is welded to
  their own sensor suite — a buyer cannot mix best-of-breed sensors.
- **Clutter-first design**: bird rejection via RF-corroboration is a
  first-class signal, not a classifier afterthought. Most C-UAS vendors
  treat birds as a nuisance handled by the optical classifier alone.
- **Air-gapped licensing**: data-residency buyers (utilities, defense,
  ports) cannot use cloud-dependent trackers.

## Honest weaknesses vs. incumbents

- No real sensor drivers yet — everything is synthetic. Incumbents have
  calibrated hardware, RF fingerprint libraries, and field data.
- No radar modality at all; RF here is bearing-only DF, not pulse-Doppler.
- MOTA ~0.21 on sparse 3-sensor geometry bearing-only; rescoped acceptance
  ≥0.75 on opt+4RF **verified 0.843–0.872 across seeds 0–4, mean 0.860**;
  with 25 m RF slant range the sparse geometry reaches **0.919 mean, all
  seeds ≥0.9** (synthetic) — accuracy story still unproven on lab tier.
- No protocol integrations (ASTM F3411/OpenCDS drone ID), no C2 output.

## Replication timeline (see MOAT.md §Competitor Replication Challenge)

- 24h: an AI agent clones the repo structure and a naive tracker.
- 1 week: gated Hungarian + EKF is standard fare; differentiation is thin.
- 3 months: a funded team matches the synthetic benchmark.
- Multi-year: the defensible core is accumulated edge-case fixtures,
  verified operational outcomes, and sensor-agnostic integration surface —
  none of which exist yet without design partners.
