"""EKF unit tests: prediction consistency and bearing-update convergence."""

import numpy as np
import pytest

from swarmshield.fusion.ekf import ConstantVelocityEKF


def _bearing(
    sensor: tuple[float, float, float], pos: tuple[float, float, float]
) -> tuple[float, float]:
    rel = np.asarray(pos) - np.asarray(sensor)
    horiz = float(np.hypot(rel[0], rel[1]))
    az = float(np.arctan2(rel[1], rel[0]))
    el = float(np.arctan2(rel[2], horiz))
    return az, el


def test_constant_velocity_predict() -> None:
    ekf = ConstantVelocityEKF((0.0, 0.0, 100.0), (10.0, 0.0, 0.0), dt=0.1)
    ekf.predict()
    pos = ekf.position
    assert pos[0] == pytest.approx(1.0, abs=1e-6)
    assert pos[1] == pytest.approx(0.0, abs=1e-6)
    assert pos[2] == pytest.approx(100.0, abs=1e-6)


def test_bearing_updates_converge() -> None:
    """A target observed only by bearings from two sites should localize."""
    truth_pos = (800.0, 400.0, 120.0)
    sensor_a = (0.0, 0.0, 10.0)
    sensor_b = (500.0, -200.0, 10.0)
    ekf = ConstantVelocityEKF(
        (400.0, 0.0, 150.0), init_pos_std=200.0, init_vel_std=50.0
    )
    initial_err = float(np.linalg.norm(np.asarray(ekf.position) - truth_pos))
    for _ in range(30):
        ekf.predict(0.1)
        for sensor in (sensor_a, sensor_b):
            az, el = _bearing(sensor, truth_pos)
            ekf.update_bearing(sensor, az, el, meas_std_rad=0.005)
    final_err = float(np.linalg.norm(np.asarray(ekf.position) - truth_pos))
    assert final_err < initial_err * 0.2
    assert final_err < 50.0


def test_position_update_exact() -> None:
    ekf = ConstantVelocityEKF((0.0, 0.0, 0.0), init_pos_std=100.0)
    ekf.update_position((100.0, 50.0, 20.0), meas_std=1.0)
    pos = np.asarray(ekf.position)
    assert np.allclose(pos, [100.0, 50.0, 20.0], atol=1.0)
    assert ekf.position_std < 10.0


def test_covariance_stays_positive() -> None:
    ekf = ConstantVelocityEKF((0.0, 0.0, 100.0), (5.0, 0.0, 0.0))
    for _ in range(50):
        ekf.predict()
        az, el = _bearing((0.0, 0.0, 0.0), ekf.position)
        ekf.update_bearing((0.0, 0.0, 0.0), az, el, 0.01)
    eig = np.linalg.eigvalsh(ekf.covariance)
    assert np.all(eig > 0.0)
