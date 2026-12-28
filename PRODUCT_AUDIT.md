# Product Audit — swarmshield

Audit date: 2026-12-28. Scope: entire repository at `main` (HEAD `6371acc`).
Method: full tree inspection, module-by-module read of `src/`, test inventory,
marker sweep, git/CI/config review. Findings reflect repository evidence only.

## Product identity

swarmshield is a **Python library + CLI**: a multi-sensor fusion kernel for
counter-drone airspace awareness. Inputs are bearing (az/el) detections from
heterogeneous sensors — optionally with slant range — plus a classifier score.
Outputs are fused 3D tracks with drone/bird classification. There is **no web
UI, no database, no network service, and no deployable server** in this
repository. The product surface is:

- `swarmshield` Python package (`pip install -e .`, console script `swarmshield`)
- `swarmshield` CLI: `bench`, `record`, `replay`, `verify`
- `evals/` versioned evaluation harness (8 scenarios vs. naive baseline)
- `evals/fixtures/` recorded-stream replay fixtures
- `benchmarks/` reproducible benchmark artifacts

## Feature completeness inventory

| Area | State | Evidence |
|---|---|---|
| EKF (position, bearing, range updates) | Implemented, tested | `fusion/ekf.py`, `tests/test_ekf.py` |
| Track-first gated Hungarian association | Implemented, tested | `fusion/association.py`, `tests/test_pipeline.py` |
| Correspondence clustering + streak seeding | Implemented, tested | `fusion/clustering.py`, `fusion/pipeline.py` |
| Track lifecycle (tentative/confirmed/dead, merge, dedup) | Implemented, tested | `fusion/tracker.py` |
| Sensor world simulator (dropout, range noise, extra sensors) | Implemented | `sim/world.py` |
| Eval metrics (MOTA, RMSE, FP/misses/IDSW) | Implemented, tested | `eval/metrics.py`, `tests/test_metrics.py` |
| Benchmark harness (tier-tagged reports) | Implemented, tested | `eval/benchmark.py`, `tests/test_benchmark.py` |
| Fixture record/replay/verify | Implemented, tested | `eval/replay.py`, `tests/test_benchmark.py` |
| JSONL `DetectionSource` driver | Implemented, tested | `drivers/jsonl.py`, `tests/test_drivers.py` |
| Tamper-evident audit log | Implemented, tested | `audit.py`, `tests/test_audit.py` |
| CLI | Implemented, exercised in docs | `cli.py` |
| Real hardware `DetectionSource` driver | **Not implemented — external dependency** | needs hardware/protocol choice (roadmap Phase 1) |
| Lab/pilot-tier recorded data | **Not available — external dependency** | roadmap Phase 2 |
| JPDA/MHT joint assignment | **Deferred — research item** | `experiments/tuning-log.md`, roadmap Phase 3 |

## Fake / placeholder sweep

Searched `*.py` for `TODO|FIXME|XXX|HACK|MOCK|DEMO|PLACEHOLDER|HARDCODED|
TEMPORARY|SIMULATED|NotImplementedError`: **zero matches**.

Non-Python sweep of docs/config found only legitimate uses: the simulator
(`sim/world.py`) is *explicitly labeled* synthetic and every benchmark artifact
is tier-tagged `synthetic`; eval fixtures are versioned test data, clearly
separated from production paths. No hardcoded production metrics, no mock API
responses, no dead buttons (no UI exists), no fake integrations.

**Verdict: no production-facing fake functionality found.**

## Known defects / risks

1. **No git remote** — repository exists only locally; CI workflow is defined
   but cannot execute; PR/branch-protection governance is impossible until a
   remote exists. (External dependency: hosting decision.)
2. **LICENSE was a stub** — fixed this audit (full Apache-2.0 text restored).
3. **`version = "0.1.0"` never released** — no tags, no published artifact;
   CHANGELOG seeded at 0.1.0 pending first release decision.
4. **Sensor realism ceiling** — all accuracy claims are synthetic-tier;
   range-noise σ=25 m is an assumption pending lab measurement (documented in
   spec §4 and ADR-002). Multipath could degrade the range path.
5. **Coverage residual** — ~8% MOTA headroom on acceptance geometry comes from
   lifecycle/association churn (duplicate tracks 50–120 m band), not
   observability; separability analysis in `experiments/tuning-log.md` shows
   simple gates cannot fix it — needs joint assignment (Phase 3).
6. **Single maintainer** — bus factor 1; no CODEOWNERS (appropriate for solo
   repo, noted for when collaborators join).

## Stack assessment

Python 3.12+, hatchling build, deps: `pydantic>=2.9`, `numpy>=2.0`,
`scipy>=1.13` — all mature, permissively licensed, appropriate. Dev: pytest,
ruff, mypy strict. Stack is sound; no migration indicated. The Wappalyzer
reference stack (Next.js/Tailwind/Vercel) is **not applicable** — this is not
a web product; adopting it would be cargo cult.

## Directive-section applicability

| Directive section | Applicability |
|---|---|
| §1 Discovery / assessment | Done — this document + PRODUCT_ARCHITECTURE.md |
| §2 Architecture | Done — PRODUCT_ARCHITECTURE.md; ADRs 001–002 exist |
| §3 Impeccable / Unslop tooling | **N/A** — no frontend exists; design tooling has no surface to act on. Revisit when a UI/console ships. |
| §4 Paper Design brand kit | **N/A** — no Paper workspace exists for this product; brand is textual/docs only. |
| §5 UI/UX | **N/A** — no UI. CLI UX is documented and exercised. |
| §6 Fake functionality | **Pass** — zero findings (above) |
| §7 Completeness | Kernel complete for synthetic tier; hardware driver + data externally gated |
| §8 Marketing site/kit | **N/A** — no web presence in repo; GTM docs exist under `docs/business/` |
| §9 Repo hygiene | Partially done — LICENSE fixed, CHANGELOG added, issue templates added; remote/PR governance blocked on hosting decision |
| §10 PR governance | **Blocked** — no git remote; cannot open PRs. Local commits follow conventional style. |
| §11 Testing/security | Pass — 38 tests, ruff, mypy strict, threat model + audit log |
| §12–13 Loop / release gates | Assessed in RELEASE_READINESS.md |
