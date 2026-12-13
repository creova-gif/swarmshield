"""6-DOF constant-velocity EKF for a single target.

State ``x = [x, y, z, vx, vy, vz]`` in ENU meters. Supports two measurement
models:

- ``update_position`` — linear position fix (e.g. triangulated multi-static fix)
- ``update_bearing`` — nonlinear az/el bearing from a known sensor location
- ``update_range`` — nonlinear slant range from a known sensor location
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]

STATE_DIM = 6
_INNOVATION_GATE_SIGMA = 8.0


def _bearing_az_el(rel: FloatArray) -> tuple[float, float]:
    """Azimuth/elevation of a relative position vector."""
    horizontal = float(np.hypot(rel[0], rel[1]))
    az = float(np.arctan2(rel[1], rel[0]))
    el = float(np.arctan2(rel[2], horizontal)) if horizontal > 1e-9 else 0.0
    return az, el


class ConstantVelocityEKF:
    """Constant-velocity EKF with bearing-only and position measurement updates."""

    def __init__(
        self,
        position: tuple[float, float, float],
        velocity: tuple[float, float, float] = (0.0, 0.0, 0.0),
        *,
        dt: float = 0.1,
        process_noise_pos: float = 0.5,
        process_noise_vel: float = 2.0,
        init_pos_std: float = 50.0,
        init_vel_std: float = 20.0,
    ) -> None:
        self._x = np.zeros(STATE_DIM, dtype=np.float64)
        self._x[:3] = position
        self._x[3:] = velocity
        self._p = np.diag(
            [init_pos_std**2] * 3 + [init_vel_std**2] * 3
        ).astype(np.float64)
        self._dt = dt
        self._q_pos = process_noise_pos**2
        self._q_vel = process_noise_vel**2

    # -- prediction ------------------------------------------------------

    def predict(self, dt: float | None = None) -> None:
        """Constant-velocity predict step; optionally overrides ``dt``."""
        step = self._dt if dt is None else dt
        f = np.eye(STATE_DIM, dtype=np.float64)
        f[0, 3] = f[1, 4] = f[2, 5] = step
        q = np.zeros((STATE_DIM, STATE_DIM), dtype=np.float64)
        # White-noise acceleration model: Q = G G^T * q_a.
        g = np.zeros((STATE_DIM, 3), dtype=np.float64)
        g[0, 0] = g[1, 1] = g[2, 2] = 0.5 * step * step
        g[3, 0] = g[4, 1] = g[5, 2] = step
        accel_var = (self._q_vel / max(step, 1e-6)) ** 2
        q = (g @ g.T) * accel_var + np.diag(
            [self._q_pos**2 * step] * 3 + [self._q_vel**2 * step] * 3
        )
        self._x = f @ self._x
        self._p = f @ self._p @ f.T + q

    # -- updates ---------------------------------------------------------

    def update_position(
        self, position: tuple[float, float, float], meas_std: float
    ) -> None:
        """Linear Kalman update from a 3-D position fix.

        Applies an innovation gate: fixes whose normalized innovation exceeds
        ``_INNOVATION_GATE_SIGMA`` are rejected as outliers (e.g. bad
        triangulation fixes) rather than corrupting the track.
        """
        z = np.asarray(position, dtype=np.float64)
        innovation = z - self._x[:3]
        s = self._p[:3, :3] + np.eye(3, dtype=np.float64) * meas_std**2
        maha = float(innovation @ np.linalg.solve(s, innovation))
        if maha > _INNOVATION_GATE_SIGMA**2 * 3.0:
            return
        h = np.zeros((3, STATE_DIM), dtype=np.float64)
        h[:3, :3] = np.eye(3)
        r = np.eye(3, dtype=np.float64) * meas_std**2
        self._apply(h, z, r)

    def update_bearing(
        self,
        sensor_position: tuple[float, float, float],
        azimuth: float,
        elevation: float,
        meas_std_rad: float,
    ) -> None:
        """EKF update from an az/el bearing measured at ``sensor_position``."""
        sensor = np.asarray(sensor_position, dtype=np.float64)
        rel = self._x[:3] - sensor
        horiz = float(np.hypot(rel[0], rel[1]))
        rng = float(np.linalg.norm(rel))
        if rng < 1e-6:
            return
        pred_az, pred_el = _bearing_az_el(rel)
        # Innovation with wraparound on azimuth.
        daz = (azimuth - pred_az + np.pi) % (2.0 * np.pi) - np.pi
        innovation = np.array([daz, elevation - pred_el], dtype=np.float64)
        h = self._bearing_jacobian(rel, horiz, rng)
        r = np.eye(2, dtype=np.float64) * meas_std_rad**2
        s = h @ self._p @ h.T + r
        try:
            maha = float(innovation @ np.linalg.solve(s, innovation))
        except np.linalg.LinAlgError:
            return
        if maha > _INNOVATION_GATE_SIGMA**2 * 2.0:
            return
        self._apply(h, innovation, r, innovation_already_centered=True)

    def update_range(
        self,
        sensor_position: tuple[float, float, float],
        range_m: float,
        meas_std_m: float,
    ) -> None:
        """EKF update from a slant-range measurement at ``sensor_position``.

        ``h(x) = ||x - sensor||`` — the Jacobian is the unit line-of-sight
        vector, so the update only constrains the along-ray direction and
        leaves cross-range uncertainty to the bearing updates.
        """
        sensor = np.asarray(sensor_position, dtype=np.float64)
        rel = self._x[:3] - sensor
        rng = float(np.linalg.norm(rel))
        if rng < 1e-6:
            return
        innovation = np.array([range_m - rng], dtype=np.float64)
        h = np.zeros((1, STATE_DIM), dtype=np.float64)
        h[0, :3] = rel / rng
        r = np.array([[meas_std_m**2]], dtype=np.float64)
        s = h @ self._p @ h.T + r
        try:
            maha = float(innovation @ np.linalg.solve(s, innovation))
        except np.linalg.LinAlgError:
            return
        if maha > _INNOVATION_GATE_SIGMA**2:
            return
        self._apply(h, innovation, r, innovation_already_centered=True)

    def _bearing_jacobian(
        self, rel: FloatArray, horiz: float, rng: float
    ) -> FloatArray:
        """2x6 Jacobian of [az, el] wrt state at relative position ``rel``."""
        h = np.zeros((2, STATE_DIM), dtype=np.float64)
        dx, dy, dz = rel[0], rel[1], rel[2]
        if horiz > 1e-9:
            h[0, 0] = -dy / (horiz * horiz)
            h[0, 1] = dx / (horiz * horiz)
            denom = horiz * rng * rng
            if denom > 1e-9:
                h[1, 0] = -dz * dx / denom
                h[1, 1] = -dz * dy / denom
                h[1, 2] = horiz / (rng * rng)
        return h

    def _apply(
        self,
        h: FloatArray,
        z: FloatArray,
        r: FloatArray,
        *,
        innovation_already_centered: bool = False,
    ) -> None:
        """Joseph-form Kalman update shared by all measurement models."""
        if not innovation_already_centered:
            z_pred = h @ self._x
            innovation = z - z_pred
        else:
            innovation = z
        s = h @ self._p @ h.T + r
        try:
            k = np.linalg.solve(s.T, (self._p @ h.T).T).T
        except np.linalg.LinAlgError:
            return
        self._x = self._x + k @ innovation
        i_kh = np.eye(STATE_DIM, dtype=np.float64) - k @ h
        self._p = i_kh @ self._p @ i_kh.T + k @ r @ k.T

    # -- readout ---------------------------------------------------------

    @property
    def state(self) -> FloatArray:
        return self._x.copy()

    @property
    def position(self) -> tuple[float, float, float]:
        return (float(self._x[0]), float(self._x[1]), float(self._x[2]))

    @property
    def velocity(self) -> tuple[float, float, float]:
        return (float(self._x[3]), float(self._x[4]), float(self._x[5]))

    @property
    def position_std(self) -> float:
        """Approximate 1-sigma position uncertainty from covariance trace."""
        return float(np.sqrt(max(np.trace(self._p[:3, :3]), 0.0) / 3.0))

    @property
    def covariance(self) -> FloatArray:
        return self._p.copy()
