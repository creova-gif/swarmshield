"""Clustering and association tests."""

import numpy as np

from swarmshield.fusion.association import associate, association_cost
from swarmshield.fusion.clustering import bearing_ray, cluster_detections, triangulate
from swarmshield.fusion.ekf import ConstantVelocityEKF
from swarmshield.models import Detection, Observation, SensorKind, TargetClass


def _det(
    kind: SensorKind,
    sensor_id: str,
    pos: tuple[float, float, float],
    target: tuple[float, float, float],
    **kw: object,
) -> Detection:
    rel = np.asarray(target) - np.asarray(pos)
    az = float(np.arctan2(rel[1], rel[0]))
    el = float(np.arctan2(rel[2], np.hypot(rel[0], rel[1])))
    return Detection(
        sensor_id=sensor_id,
        sensor_kind=kind,
        timestamp=0.0,
        sensor_position=pos,
        azimuth=az,
        elevation=el,
        **kw,  # type: ignore[arg-type]
    )


def test_triangulate_two_rays() -> None:
    target = (500.0, 300.0, 100.0)
    rays = [
        bearing_ray((0.0, 0.0, 10.0), *_bearing(target, (0.0, 0.0, 10.0))),
        bearing_ray((300.0, -100.0, 10.0), *_bearing(target, (300.0, -100.0, 10.0))),
    ]
    result = triangulate(rays)
    assert result is not None
    pos, std = result
    err = float(np.linalg.norm(np.asarray(pos) - target))
    assert err < 30.0
    assert std > 0.0


def _bearing(
    target: tuple[float, float, float],
    sensor: tuple[float, float, float],
) -> tuple[float, float]:
    rel = np.asarray(target) - np.asarray(sensor)
    return (
        float(np.arctan2(rel[1], rel[0])),
        float(np.arctan2(rel[2], np.hypot(rel[0], rel[1]))),
    )


def test_cluster_fuses_optical_and_rf() -> None:
    target = (600.0, 200.0, 120.0)
    dets = [
        _det(SensorKind.OPTICAL, "opt-1", (0.0, 0.0, 10.0), target,
             class_hint=TargetClass.DRONE, classifier_score=0.9),
        _det(SensorKind.RF, "rf-1", (400.0, -300.0, 15.0), target,
             rf_signature=True),
    ]
    obs = cluster_detections(dets)
    assert len(obs) == 1
    o = obs[0]
    assert o.rf_corroborated
    assert o.optical_count == 1
    assert o.rf_count == 1
    assert o.position is not None


def test_cluster_separates_two_targets() -> None:
    a = (600.0, 200.0, 120.0)
    b = (-500.0, 400.0, 100.0)
    dets = [
        _det(SensorKind.OPTICAL, "opt-1", (0.0, 0.0, 10.0), a),
        _det(SensorKind.OPTICAL, "opt-1", (0.0, 0.0, 10.0), b),
        _det(SensorKind.RF, "rf-1", (400.0, -300.0, 15.0), a, rf_signature=True),
    ]
    obs = cluster_detections(dets)
    assert len(obs) == 2
    corroborated = [o for o in obs if o.rf_corroborated]
    assert len(corroborated) == 1


def test_associate_gates_far_observation() -> None:
    ekf = ConstantVelocityEKF((0.0, 0.0, 100.0), init_pos_std=10.0)
    near = Observation(
        timestamp=0.0,
        position=(5.0, 0.0, 100.0),
        position_std=5.0,
    )
    far = Observation(
        timestamp=0.0,
        position=(5000.0, 0.0, 100.0),
        position_std=5.0,
    )
    assert association_cost(ekf, near) is not None
    assert association_cost(ekf, far) is None
    pairs = associate([(1, ekf)], [near, far])
    assert len(pairs) == 1
    assert pairs[0][1] == 0


def test_single_ranged_detection_produces_fix() -> None:
    """One bearing+range detection is a complete 3-D fix."""
    target = (800.0, 400.0, 120.0)
    sensor = (0.0, 0.0, 10.0)
    rel = np.asarray(target) - np.asarray(sensor)
    rng_true = float(np.linalg.norm(rel))
    det = _det(
        SensorKind.RF,
        "rf-1",
        sensor,
        target,
        rf_signature=True,
        range_m=rng_true,
        range_std_m=20.0,
    )
    obs = cluster_detections([det])
    assert len(obs) == 1
    assert obs[0].position is not None
    pos = np.asarray(obs[0].position)
    assert float(np.linalg.norm(pos - np.asarray(target))) < 150.0


def test_bearing_only_single_detection_has_no_fix() -> None:
    """Regression: without range, a singleton still emits bearing-only."""
    det = _det(
        SensorKind.RF,
        "rf-1",
        (400.0, -300.0, 15.0),
        (800.0, 200.0, 120.0),
        rf_signature=True,
    )
    obs = cluster_detections([det])
    assert len(obs) == 1
    assert obs[0].position is None
