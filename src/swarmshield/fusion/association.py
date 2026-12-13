"""Track-to-observation data association via gated Hungarian assignment."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import linear_sum_assignment

from swarmshield.fusion.ekf import ConstantVelocityEKF
from swarmshield.models import Detection, Observation

FloatArray = NDArray[np.float64]

_POSITION_COST_CAP = 1e6


def _wrap_angle(a: float) -> float:
    return (a + np.pi) % (2.0 * np.pi) - np.pi


def detection_bearing_cost(
    ekf: ConstantVelocityEKF,
    det: Detection,
    *,
    meas_std_rad: float,
    max_track_uncertainty_rad: float = 0.06,
) -> float | None:
    """Angular-innovation cost between a track prediction and one detection.

    ``sigma_ang`` combines the sensor's bearing noise with the track's
    position uncertainty projected onto the sensor's bearing plane. The
    track-uncertainty term is capped so a fresh, uncertain track cannot
    out-bid a converged track purely by having a wider gate — within the
    cap, the track whose prediction is angularly closest still wins.
    """
    sensor = np.asarray(det.sensor_position, dtype=np.float64)
    rel = np.asarray(ekf.position, dtype=np.float64) - sensor
    horiz = float(np.hypot(rel[0], rel[1]))
    rng = float(np.linalg.norm(rel))
    if horiz < 1e-6 or rng < 1e-6:
        return None
    pred_az = float(np.arctan2(rel[1], rel[0]))
    pred_el = float(np.arctan2(rel[2], horiz))
    daz = abs(_wrap_angle(det.azimuth - pred_az))
    del_ = abs(det.elevation - pred_el)
    ang = float(np.hypot(daz, del_))
    sigma_ang = float(
        np.hypot(
            meas_std_rad,
            min(2.0 * ekf.position_std / rng, max_track_uncertainty_rad),
        )
    )
    cost = ang / sigma_ang
    if cost > 4.0:
        return None
    return cost


def assign_detections(
    trackers: list[tuple[int, ConstantVelocityEKF]],
    detections: list[Detection],
    *,
    meas_std_rad: float,
    max_cost: float = 4.0,
    eligible: NDArray[np.bool_] | None = None,
    ray_gate_sigmas: float = 3.5,
) -> list[tuple[int, int, float]]:
    """One-to-one Hungarian assignment of a single sensor's detections to tracks.

    ``eligible`` is an optional (tracks x detections) mask that removes pairs
    from consideration outright — used by the sequential-assignment pipeline
    to forbid ray combinations that cannot describe one physical point.

    ``ray_gate_sigmas`` adds a perpendicular-distance gate: the detection's
    bearing ray must pass within this many combined sigmas of the track's
    predicted position. The angular gate alone is too permissive at long
    range (a converged track still accepts rays hundreds of metres off),
    which lets ghost tracks steal live targets' detections.
    """
    if not trackers or not detections:
        return []
    track_pos = np.array([ekf.position for _tid, ekf in trackers])
    track_std = np.array([ekf.position_std for _tid, ekf in trackers])
    sensors = np.array([d.sensor_position for d in detections])
    az = np.array([d.azimuth for d in detections])
    el = np.array([d.elevation for d in detections])

    rel = track_pos[:, None, :] - sensors[None, :, :]
    horiz = np.hypot(rel[..., 0], rel[..., 1])
    rng = np.linalg.norm(rel, axis=2)
    pred_az = np.arctan2(rel[..., 1], rel[..., 0])
    pred_el = np.arctan2(rel[..., 2], horiz)
    daz = np.abs(_wrap_angle(az[None, :] - pred_az))
    del_ = np.abs(el[None, :] - pred_el)
    ang = np.hypot(daz, del_)
    sigma_ang = np.hypot(
        meas_std_rad,
        np.minimum(
            2.0 * track_std[:, None] / np.maximum(rng, 1e-12), 0.06
        ),
    )
    cost = ang / sigma_ang
    has_rng = np.array([d.range_m is not None for d in detections])
    if has_rng.any():
        # Range-capable detections add an along-ray residual term. The
        # combined cost is the Euclidean norm of the two sigma-scaled
        # residuals; a separate hard gate rejects pairings whose range
        # disagrees even when the bearing happens to align.
        det_range = np.array(
            [d.range_m if d.range_m is not None else np.nan for d in detections]
        )
        det_rstd = np.array(
            [max(d.range_std_m, 1.0) for d in detections], dtype=np.float64
        )
        resid = np.abs(rng - det_range[None, :])
        sigma_r = np.hypot(det_rstd[None, :], track_std[:, None])
        range_cost = np.where(has_rng[None, :], resid / sigma_r, 0.0)
        cost = np.hypot(cost, range_cost)
        range_ok = (~has_rng)[None, :] | (resid <= 4.0 * sigma_r)
    else:
        range_ok = np.ones_like(cost, dtype=bool)
    gate = min(4.0, max_cost)
    valid = (horiz >= 1e-6) & (rng >= 1e-6) & (cost <= gate) & range_ok

    if ray_gate_sigmas > 0.0:
        ce = np.cos(el)
        dirs = np.stack(
            [ce * np.cos(az), ce * np.sin(az), np.sin(el)], axis=1
        )  # (n_det, 3)
        # Perpendicular distance from each predicted position to each ray.
        w = track_pos[:, None, :] - sensors[None, :, :]
        cross = np.cross(dirs[None, :, :], w)
        perp = np.linalg.norm(cross, axis=2)
        sigma_cross = np.hypot(
            track_std[:, None], meas_std_rad * np.maximum(rng, 1e-12)
        )
        valid &= perp <= ray_gate_sigmas * sigma_cross
    if eligible is not None:
        valid &= eligible
    raw = np.where(valid, cost, np.inf)
    feasible = np.where(np.isfinite(raw), raw, _POSITION_COST_CAP)
    rows, cols = linear_sum_assignment(feasible)
    pairs: list[tuple[int, int, float]] = []
    for r, c in zip(rows.tolist(), cols.tolist(), strict=True):
        if np.isfinite(raw[r, c]):
            pairs.append((trackers[r][0], int(c), float(raw[r, c])))
    return pairs


def _bearing_cost(
    ekf: ConstantVelocityEKF,
    obs: Observation,
    *,
    bearing_gate_rad: float,
) -> float | None:
    """Cost for a bearing-only observation (angular innovation)."""
    if obs.bearing is None or obs.sensor_position is None:
        return None
    sensor = np.asarray(obs.sensor_position, dtype=np.float64)
    rel = np.asarray(ekf.position, dtype=np.float64) - sensor
    horiz = float(np.hypot(rel[0], rel[1]))
    if horiz < 1e-6:
        return None
    pred_az = float(np.arctan2(rel[1], rel[0]))
    pred_el = float(np.arctan2(rel[2], horiz))
    daz = abs(_wrap_angle(obs.bearing[0] - pred_az))
    del_ = abs(obs.bearing[1] - pred_el)
    ang = float(np.hypot(daz, del_))
    if ang > bearing_gate_rad:
        return None
    rng = float(np.linalg.norm(rel))
    sigma_ang = max(bearing_gate_rad / 3.0, (ekf.position_std / max(rng, 1.0)) * 3.0)
    cost = ang / sigma_ang
    if not obs.rf_corroborated:
        cost *= 1.25
    return cost


def association_cost(
    ekf: ConstantVelocityEKF,
    obs: Observation,
    *,
    bearing_gate_rad: float = 0.15,
) -> float | None:
    """Normalized cost between a predicted track and an observation.

    Returns ``None`` when the pair fails gating. Lower is better; costs are in
    roughly "sigma-like" units so a single threshold works across modalities.
    """
    pos_std = max(ekf.position_std, 1.0)
    if obs.position is not None:
        pred = np.asarray(ekf.position, dtype=np.float64)
        diff = pred - np.asarray(obs.position, dtype=np.float64)
        dist = float(np.linalg.norm(diff))
        sigma = pos_std + obs.position_std
        cost = dist / sigma
        if cost > 9.0:  # ~9-sigma gate
            return None
        # RF-absent observations are weaker evidence for RF-active tracks.
        if not obs.rf_corroborated and obs.optical_count > 0:
            cost *= 1.25
        return cost
    return _bearing_cost(ekf, obs, bearing_gate_rad=bearing_gate_rad)


def _position_cost_matrix(
    trackers: list[tuple[int, ConstantVelocityEKF]],
    obs_positions: FloatArray,
    obs_stds: FloatArray,
    obs_rf: list[bool],
    obs_optical: list[int],
) -> FloatArray:
    """Vectorized gated cost matrix for position-bearing observations."""
    track_pos = np.array(
        [ekf.position for _tid, ekf in trackers], dtype=np.float64
    )
    track_std = np.array(
        [max(ekf.position_std, 1.0) for _tid, ekf in trackers],
        dtype=np.float64,
    )
    diff = track_pos[:, None, :] - obs_positions[None, :, :]
    dist = np.linalg.norm(diff, axis=2)
    sigma = track_std[:, None] + obs_stds[None, :]
    cost = dist / sigma
    gated = cost > 9.0
    cost = np.where(gated, np.inf, cost)
    # RF-absent optical observations are weaker evidence.
    weak = np.array(
        [
            (not rf) and opt > 0
            for rf, opt in zip(obs_rf, obs_optical, strict=True)
        ],
        dtype=np.float64,
    )
    cost = cost * (1.0 + 0.25 * weak[None, :])
    return cost


def associate(
    trackers: list[tuple[int, ConstantVelocityEKF]],
    observations: list[Observation],
    *,
    max_cost: float = 9.0,
) -> list[tuple[int, int, float]]:
    """Hungarian assignment of observations to tracks.

    ``trackers`` is a list of ``(track_id, ekf)``. Returns
    ``(track_id, obs_index, cost)`` triples for accepted pairs. Position
    observations are scored with a vectorized gated cost; bearing-only
    observations fall back to per-pair angular scoring.
    """
    if not trackers or not observations:
        return []
    n_obs = len(observations)
    pos_idx = [j for j, o in enumerate(observations) if o.position is not None]
    bearing_idx = [j for j in range(n_obs) if j not in set(pos_idx)]

    raw = np.full((len(trackers), n_obs), np.inf, dtype=np.float64)

    if pos_idx:
        obs_pos = np.array(
            [observations[j].position for j in pos_idx],
            dtype=np.float64,
        )
        obs_stds = np.array(
            [observations[j].position_std for j in pos_idx], dtype=np.float64
        )
        obs_rf = [observations[j].rf_corroborated for j in pos_idx]
        obs_opt = [observations[j].optical_count for j in pos_idx]
        sub = _position_cost_matrix(
            trackers, obs_pos, obs_stds, obs_rf, obs_opt
        )
        sub = np.where(sub > max_cost, np.inf, sub)
        for col, j in enumerate(pos_idx):
            raw[:, j] = sub[:, col]

    for j in bearing_idx:
        obs = observations[j]
        for i, (_tid, ekf) in enumerate(trackers):
            c = _bearing_cost(ekf, obs, bearing_gate_rad=0.15)
            if c is not None and c <= max_cost:
                raw[i, j] = c

    # scipy requires a fully feasible matrix; pad infeasible cells with a
    # large finite cost and filter them out after assignment.
    feasible = np.where(np.isfinite(raw), raw, _POSITION_COST_CAP)
    rows, cols = linear_sum_assignment(feasible)
    row_idx = np.asarray(rows, dtype=np.intp).tolist()
    col_idx = np.asarray(cols, dtype=np.intp).tolist()
    pairs: list[tuple[int, int, float]] = []
    for r, c in zip(row_idx, col_idx, strict=True):
        if np.isfinite(raw[r, c]):
            pairs.append((trackers[r][0], int(c), float(raw[r, c])))
    return pairs


__all__ = [
    "assign_detections",
    "associate",
    "association_cost",
    "detection_bearing_cost",
]
