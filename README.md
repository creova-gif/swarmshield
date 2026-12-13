# SwarmShield: Multi-Sensor Airspace & Counter-Drone Software

Multistatic counter-drone sensor fusion: one optical mast + two RF receivers
emit noisy az/el bearings; a track-first fusion pipeline resolves cross-sensor
correspondence by temporal continuity and tracks 20 drones among 10 birds in a
synthetic 3D world.

- **Spec & GTM Doc:** [SwarmShield: Multi-Sensor Airspace & Counter-Drone Software](https://docs.google.com/document/d/1vgxE4A3EEjBamZTwQSgeTVAdl-NAFf2od3sEeJ_BGyk/edit?usp=drivesdk&ouid=110227624285917376281)
- **Portfolio Strategy:** [Startup & Open-Source Cross-Project Strategy](https://docs.google.com/document/d/12Wpg5mMGnjnl2uhMBTOR0QqRzQj8kwfzTLpvLoRuB5Q/edit?usp=drivesdk&ouid=110227624285917376281)
- **Standards:** See `AGENTS.md`, `docs/adr/000-template.md`, and `docs/THREAT_MODEL.md`.

## Architecture

See [ADR-001](docs/adr/001-track-first-association.md). Track-first gated
Hungarian association (`fusion/association.py`) assigns each sensor's
detections to EKF track predictions; tracks triangulate their own rays, so
geometric ghosting cannot occur after birth. Correspondence-set clustering
(`fusion/clustering.py`) runs only on residual detections to seed new tracks
(3-sensor fix required); bearing-persistence streaks additionally seed
bearing-only tracks from residual rays that recur across contiguous ticks. Lifecycle rules (`fusion/tracker.py`) kill ghosts:
fast tentative death, no-fix pruning, duplicate merging.

## Benchmark (synthetic tier)

Reproducible: `PYTHONPATH=src python -c "from swarmshield.eval.benchmark import run_benchmark; run_benchmark()"`
(1000 ticks, 20 drones / 10 birds, dropout 0.2, seed 0). Latest artifact:
[`benchmarks/benchmark-20261212-184415.json`](benchmarks/benchmark-20261212-184415.json).

| metric | first baseline (2026-12-10) | current |
|--------|-----------------|---------|
| RMSE | 51.2 m | 22.3 m |
| MOTA | -0.84 | 0.486 (0.52–0.54 on seeds 1–2) |
| misses / 20000 | 19459 | 6964 |
| false positives | 17399 | 3315 |
| bird track rate | — | 0.17 |
| loop time mean / p95 | 17.8 ms | 4.4 / 6.2 ms |

Versioned eval suite (`evals/`): five manifest-pinned scenarios scored against
a naive cluster-geometry baseline — subject MOTA margin +0.30 to +0.91
(`evals/results/results-20261212-185028.json`). Run with
`PYTHONPATH=src python evals/run.py`.

Known gap: coverage churn — ~33% of drone-ticks have no track within the 75 m
match gate, dominated by track death/reseed cycles when drones fly inside each
other's association gates. MOTA ~0.5 is a structural plateau for this
3-bearing-sensor geometry (see `experiments/tuning-log.md`); the spec's ≥0.9
MOTA target needs either a richer sensor mix or a rescoped threshold.

## Development

Python 3.12+, `pip install -e .` (numpy, scipy, pydantic). Gates:
`ruff check src tests`, `mypy --strict src/`, `pytest` — all wired in
`.github/workflows/ci.yml`.
