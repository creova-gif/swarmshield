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
tracks from residual rays that recur across >=9 of the last 12 ticks —
the temporal gate that makes a two-sensor fix safe to birth. Detections may
also carry optional slant range (`Detection.range_m`, ADR-002): a dedicated
EKF range update, range-gated association, and single-sensor ranged seeding
activate only when a sensor emits it — bearing-only operation is unchanged.
Lifecycle rules (`fusion/tracker.py`) kill ghosts:
fast tentative death, no-fix pruning, duplicate merging.

## Benchmark (synthetic tier)

Reproducible: `swarmshield bench` (1000 ticks, 20 drones / 10 birds,
dropout 0.2, seed 0). Latest artifact:
[`benchmarks/benchmark-20261213-044050.json`](benchmarks/benchmark-20261213-044050.json).

| metric | first baseline (2026-12-10) | current |
|--------|-----------------|---------|
| RMSE | 51.2 m | 23.1 m |
| MOTA | -0.84 | 0.508 (0.53–0.56 on seeds 1–2) |
| misses / 20000 | 19459 | 5573 |
| false positives | 17399 | 4263 |
| bird track rate | — | 0.18 |
| loop time mean / p95 | 17.8 ms | 7.7 / 10.4 ms |

Versioned eval suite (`evals/`): eight manifest-pinned scenarios scored against
a naive cluster-geometry baseline — subject MOTA margin +0.12 to +1.14
(`evals/results/results-20261213-183245.json`). Run with
`PYTHONPATH=src python evals/run.py`.

## CLI

`pip install -e .` installs the `swarmshield` command:

- `swarmshield bench [--ticks N --drones N --seed N --audit FILE]` — run the
  pipeline in simulation, print + persist a tier-tagged report; `--audit`
  writes a hash-chained track-history log.
- `swarmshield record --out FILE [--ticks N]` — record a sim stream to a
  `swarmshield-fixture/1` JSON file.
- `swarmshield replay FILE` — score the pipeline on a recorded fixture
  (report tier comes from the fixture; lab data can't be mislabeled).
- `swarmshield verify FILE` — verify a hash-chained audit log (detects any
  tamper, deletion, or reorder).

Known gap: coverage churn — ~33% of drone-ticks have no track within the 75 m
match gate, dominated by track death/reseed cycles when drones fly inside each
other's association gates. MOTA ~0.5 is a structural plateau for this
3-bearing-sensor geometry (see `experiments/tuning-log.md`). Spec rescoped
2026-12-13: acceptance is MOTA ≥0.75 on optical + 4 RF baselines —
**verified 0.759–0.828 (mean 0.786) across seeds 0–4** on dedicated
1000-tick runs (`benchmarks/benchmark-20261213-130336.json` seed 0);
≥0.9 remains aspirational for 5+ RF or ≤0.5° DF precision — **and is now
approached on synthetic data via the range path**: opt+2RF with 25 m
slant-range noise scores MOTA 0.879–0.901 (mean 0.891) across seeds 0–4
(1000 ticks, `benchmarks/benchmark-20261213-183254.json`).

## Development

Python 3.12+, `pip install -e ".[dev]"` (numpy, scipy, pydantic). Gates:
`ruff check`, `mypy`, `pytest` — all wired in `.github/workflows/ci.yml`.
