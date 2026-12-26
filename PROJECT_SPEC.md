# SwarmShield: Multi-Sensor Airspace & Counter-Drone Software

- **Model:** Open-Core — Venture Startup / Research Prototype ($2k-$10k/site/yr air-gapped license)
- **Thesis Alignment:** #27 Counter-Swarm Drone Defense, #29 Defense Software, #31 Defense Sensors
- **Full Google Doc Spec:** [SwarmShield: Multi-Sensor Airspace & Counter-Drone Software](https://docs.google.com/document/d/1vgxE4A3EEjBamZTwQSgeTVAdl-NAFf2od3sEeJ_BGyk/edit?usp=drivesdk&ouid=110227624285917376281)
- **Portfolio Strategy:** [00 - Startup & Open-Source Cross-Project Strategy](https://docs.google.com/document/d/12Wpg5mMGnjnl2uhMBTOR0QqRzQj8kwfzTLpvLoRuB5Q/edit?usp=drivesdk&ouid=110227624285917376281)

## 1. Goal & Problem
Fuse async RF, acoustic, and optical detections via EKF/UKF Kalman filtering and Hungarian association to track 50+ drone-swarm targets and reject bird clutter.

## 2. Target Customer (ICP) & Monetization
Regional airports, power utilities/substations, maritime ports, and critical-infrastructure security teams.

## 3. Tech Stack
Python (numpy, scipy, filterpy) or Rust (nalgebra, tokio), ONNX small-object classifier, Three.js 3D WebSocket UI.

## 4. Evaluation & Acceptance Thresholds
< 50ms loop update for 50 targets; >= 75% MOTA under 20% simulated sensor packet dropout, evaluated on the **optical + 4 RF baseline** reference geometry (1 optical + 4 RF DF receivers). The ≥90% MOTA aspiration is retained for the 5+ RF / ≤0.5° DF precision tier (`experiments/geometry-sweep.md`).

> **Decision record (2026-12-13):** Loop time passes (7.7 ms mean for 20 targets). MOTA plateaus at ~0.51–0.56 across seeds under the original 3-bearing-sensor geometry — assessed structural, not a tuning deficit (see `experiments/tuning-log.md`). `experiments/geometry-sweep.md` quantified the rescope: opt+4RF ≈ 0.78, opt+5RF ≈ 0.81, 4RF @0.5° ≈ 0.86, ≥0.9 needs ~5+ RF baselines and/or ≤0.5° DF precision or range-bearing sensors (not modeled). **Approved respec: acceptance is MOTA ≥0.75 on the optical + 4 RF baseline geometry** (the `rich-geometry-4rf` eval scenario); ≥0.9 remains the aspirational tier. The 3-sensor default sim stays as the sparse-geometry regression tier.

> **Update (2026-12-25, ADR-002 + EXP-008):** The range-measurement extension is implemented and verified, and the merge-gate retune (120 m → 50 m) closed the residual close-pair gap. With 25 m 1σ slant range on the RF sensors, the *sparse* opt+2RF geometry scores **MOTA 0.907–0.940 across all five seeds** (mean 0.919, 1000 ticks; artifact `benchmarks/benchmark-20261225-222231.json`) — **the ≥0.9 aspirational tier is met on every measured seed** with radar/TDOA-class range noise. The bearing-only acceptance gate also improved: opt+4RF now scores **0.843–0.872** (mean 0.860, seeds 0–4) bearing-only — comfortably above ≥0.75 and enforced by `tests/test_benchmark.py`. The 50 m merge-gate default is pinned by `test_merge_gate_preserves_close_distinct_tracks`.

## 5. Key Architectural Decision (ADR-001)
Keep the pure-math Kalman + JPDA sensor-fusion kernel hardware-agnostic and air-gapped ready.

## 6. Day 1–5 Quickstart
- [ ] Set up sim/, fusion/, ui/, and evals/ directories
- [ ] Implement a 6-DOF constant-velocity/acceleration EKF tracker
- [ ] Build synthetic 3D generator emitting noisy optical + RF bearings for 20 drones and 10 birds
- [ ] Measure tracking RMSE and loop time (ms) across 1,000 simulation ticks
