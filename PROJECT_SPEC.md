# SwarmShield: Multi-Sensor Airspace & Counter-Drone Software

- **Model:** Venture Startup / Research Prototype ($2k-$10k/site/yr air-gapped license)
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
< 50ms loop update for 50 targets; >= 90% MOTA under 20% simulated sensor packet dropout.

> **Status note (2026-12-13):** Loop time passes (7.7 ms mean for 20 targets). MOTA plateaus at ~0.51–0.56 across seeds under the current 3-bearing-sensor geometry — assessed structural, not a tuning deficit (see `experiments/tuning-log.md`). The ≥90% target is **not reachable at 3 sensors**; `experiments/geometry-sweep.md` quantifies the rescope: opt+4RF ≈ 0.78, 4RF @0.5° ≈ 0.86, ≥0.9 needs ~5+ RF baselines and/or ≤0.5° DF precision or range-bearing sensors (not modeled). Cheapest spec-viable step: 2 extra RF receivers — now pinned as the `rich-geometry-4rf` eval scenario. Decision pending: amend threshold to ~0.5–0.55 for the 3-sensor config, or respec to a 4–5 RF baseline geometry.

## 5. Key Architectural Decision (ADR-001)
Keep the pure-math Kalman + JPDA sensor-fusion kernel hardware-agnostic and air-gapped ready.

## 6. Day 1–5 Quickstart
- [ ] Set up sim/, fusion/, ui/, and evals/ directories
- [ ] Implement a 6-DOF constant-velocity/acceleration EKF tracker
- [ ] Build synthetic 3D generator emitting noisy optical + RF bearings for 20 drones and 10 birds
- [ ] Measure tracking RMSE and loop time (ms) across 1,000 simulation ticks
