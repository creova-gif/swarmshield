# Counter-Positioning — Where Incumbents Cannot Follow Cheaply

## Position 1: sensor-agnostic, air-gapped fusion kernel

Incumbent C-UAS suites (Dedrone, Aaronia, Robin, Blighter, Fortem) monetize
hardware bundles; their fusion is welded to their own sensors and often
cloud-dependent. SwarmShield's kernel consumes normalized detections and
runs fully on-prem. A customer can field best-of-breed sensors (a radar
here, an RF DF array there, an optical mast elsewhere) under one tracker.

**Why incumbents can't copy cheaply:** unbundling their fusion from their
sensor stack cannibalizes the hardware-margin business model and strands
their installed base's integration assumptions.

**Validation status:** architectural only (ADR-001). Needs a real second
sensor driver to prove the boundary holds — currently only the synthetic
world exercises it.

## Position 2: outcome-honest pricing (future)

Spec model is $2k–$10k/site/yr air-gapped license. A defensible variant is
pricing per *verified track-hour* or per protected site with published
accuracy SLAs backed by the eval suite — buyers pay for measured
performance, not sensor count. Incumbents price per camera/array; they
cannot offer outcome pricing without exposing their own accuracy.

**Validation status:** hypothesis. Requires pilot telemetry to define
"verified outcome" contractually.

## Position 3: open-core trust for regulated buyers

Airports, utilities, and ports face procurement friction around opaque
foreign/cloud software. An open-core kernel with reproducible benchmarks
and a documented moat boundary (`docs/legal/IP_AND_LICENSING.md`) shortens
security review — a wedge enterprise vendors with closed stacks can't pull.

**Validation status:** M1–M2. Threat model exists (`docs/THREAT_MODEL.md`);
independent security review still required before commercial claims.
