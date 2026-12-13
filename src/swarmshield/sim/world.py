"""Synthetic 3-D world generating ground truth and sensor detections.

Produces drone and bird trajectories, then emulates optical (bearing +
classifier score) and RF (bearing + signature) sensors with configurable
noise, field-of-view, and packet dropout. Deterministic under a fixed seed —
required for reproducible benchmarks (moat: evaluation integrity).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

from swarmshield.models import Detection, SensorKind, TargetClass

FloatArray = NDArray[np.float64]


@dataclass(frozen=True)
class Trajectory:
    """Parametric ground-truth path for one target."""

    target_class: TargetClass
    origin: FloatArray
    velocity: FloatArray
    # Maneuver parameters (drone evasive / bird flap).
    maneuver_amp: FloatArray = field(
        default_factory=lambda: np.zeros(3, dtype=np.float64)
    )
    maneuver_freq: float = 0.0
    flap_freq: float = 0.0
    flap_amp: float = 0.0

    def position_at(self, t: float) -> FloatArray:
        pos = self.origin + self.velocity * t
        if self.maneuver_freq > 0.0:
            pos = pos + self.maneuver_amp * np.sin(2.0 * np.pi * self.maneuver_freq * t)
        if self.flap_freq > 0.0:
            pos = pos + np.array(
                [0.0, 0.0, self.flap_amp * np.sin(2.0 * np.pi * self.flap_freq * t)],
                dtype=np.float64,
            )
        return pos


@dataclass
class TruthTarget:
    """Live ground-truth state for one target."""

    target_id: int
    target_class: TargetClass
    trajectory: Trajectory
    rf_emitter: bool

    def position_at(self, t: float) -> FloatArray:
        return self.trajectory.position_at(t)


@dataclass
class SensorConfig:
    """Static sensor placement and noise model."""

    sensor_id: str
    kind: SensorKind
    position: tuple[float, float, float]
    # Optical: FOV half-angles and pixel-equivalent noise.
    fov_az_rad: float = np.radians(60.0)
    fov_el_rad: tuple[float, float] = (-np.radians(10.0), np.radians(60.0))
    bearing_noise_rad: float = np.radians(0.3)
    dropout_prob: float = 0.2
    # RF: detection range and noise.
    max_range_m: float = 3000.0
    classifier_drone_prob: float = 0.9
    # Optional slant-range noise (m, 1-sigma). ``None`` = bearing-only
    # sensor; when set, every detection carries ``range_m``/``range_std_m``.
    range_noise_m: float | None = None


class World:
    """Generates ground truth and per-tick sensor detections."""

    def __init__(
        self,
        *,
        n_drones: int = 20,
        n_birds: int = 10,
        seed: int = 0,
        dt: float = 0.1,
        duration_s: float = 100.0,
        dropout: float = 0.2,
        extra_sensors: list[SensorConfig] | None = None,
        rf_range_noise_m: float | None = None,
    ) -> None:
        self._rng = np.random.default_rng(seed)
        self._dt = dt
        self._duration = duration_s
        self._dropout = dropout
        self._extra_sensors = extra_sensors or []
        self._rf_range_noise_m = rf_range_noise_m
        self.targets: list[TruthTarget] = []
        self.sensors: list[SensorConfig] = []
        self._build_world(n_drones, n_birds)
        self._t = 0.0

    # -- construction ------------------------------------------------------

    def _build_world(self, n_drones: int, n_birds: int) -> None:
        # Sensor layout: optical mast + two RF receivers for multistatic.
        self.sensors = [
            SensorConfig(
                sensor_id="opt-1",
                kind=SensorKind.OPTICAL,
                position=(0.0, 0.0, 10.0),
                bearing_noise_rad=np.radians(0.25),
                dropout_prob=self._dropout,
            ),
            SensorConfig(
                sensor_id="rf-1",
                kind=SensorKind.RF,
                position=(400.0, -300.0, 15.0),
                bearing_noise_rad=np.radians(1.0),
                dropout_prob=self._dropout,
                max_range_m=3500.0,
                range_noise_m=self._rf_range_noise_m,
            ),
            SensorConfig(
                sensor_id="rf-2",
                kind=SensorKind.RF,
                position=(-350.0, 250.0, 15.0),
                bearing_noise_rad=np.radians(1.0),
                dropout_prob=self._dropout,
                max_range_m=3500.0,
                range_noise_m=self._rf_range_noise_m,
            ),
        ]
        self.sensors.extend(self._extra_sensors)
        self._spawn_drones(n_drones)
        self._spawn_birds(n_birds)

    def _spawn_drones(self, n: int) -> None:
        """Swarm ingress through the optical sensor's forward sector.

        Origins are placed at azimuths inside the camera FOV (roughly
        +/-50 deg) at ranges of 0.8-2.5 km so the scenario exercises the
        full detect-track pipeline rather than only RF-only contacts.
        """
        for i in range(n):
            az = self._rng.uniform(-0.85, 0.85)
            rng_m = self._rng.uniform(800.0, 2500.0)
            altitude = self._rng.uniform(60.0, 250.0)
            origin = np.array(
                [
                    rng_m * np.cos(az),
                    rng_m * np.sin(az),
                    altitude,
                ],
                dtype=np.float64,
            )
            speed = self._rng.uniform(12.0, 35.0)
            # Ingress: head roughly toward the sensor origin with spread.
            to_sensor = -origin.copy()
            to_sensor[2] *= 0.3
            heading = to_sensor / np.linalg.norm(to_sensor) + self._rng.normal(
                0, 0.2, 3
            )
            heading[2] = np.clip(heading[2], -0.3, 0.3)
            velocity = heading / np.linalg.norm(heading) * speed
            maneuver_amp = self._rng.uniform(0.0, 4.0, 3)
            maneuver_freq = self._rng.uniform(0.05, 0.3)
            traj = Trajectory(
                target_class=TargetClass.DRONE,
                origin=origin,
                velocity=velocity,
                maneuver_amp=maneuver_amp,
                maneuver_freq=maneuver_freq,
            )
            self.targets.append(
                TruthTarget(
                    target_id=i,
                    target_class=TargetClass.DRONE,
                    trajectory=traj,
                    rf_emitter=True,
                )
            )

    def _spawn_birds(self, n: int) -> None:
        """Bird clutter: slow circling/flapping paths, no RF emission."""
        for i in range(n):
            center_angle = self._rng.uniform(-0.8, 0.8)
            center_range = self._rng.uniform(400.0, 1500.0)
            center = np.array(
                [
                    center_range * np.cos(center_angle),
                    center_range * np.sin(center_angle),
                    self._rng.uniform(40.0, 150.0),
                ],
                dtype=np.float64,
            )
            radius = self._rng.uniform(50.0, 200.0)
            # Approximate circling with sinusoidal velocity via maneuver params.
            speed = self._rng.uniform(5.0, 12.0)
            heading = np.array(
                [np.cos(center_angle + np.pi / 2), np.sin(center_angle + np.pi / 2), 0.02],
                dtype=np.float64,
            )
            velocity = heading / np.linalg.norm(heading) * speed
            traj = Trajectory(
                target_class=TargetClass.BIRD,
                origin=center,
                velocity=velocity,
                maneuver_amp=np.array(
                    [radius, radius, 0.0], dtype=np.float64
                ),
                maneuver_freq=self._rng.uniform(0.02, 0.08),
                flap_freq=self._rng.uniform(3.0, 8.0),
                flap_amp=self._rng.uniform(0.5, 2.0),
            )
            self.targets.append(
                TruthTarget(
                    target_id=10_000 + i,
                    target_class=TargetClass.BIRD,
                    trajectory=traj,
                    rf_emitter=False,
                )
            )

    # -- stepping -----------------------------------------------------------

    @property
    def time(self) -> float:
        return self._t

    def step(self) -> tuple[float, list[Detection], dict[int, FloatArray]]:
        """Advance one tick; return (t, detections, ground_truth_positions)."""
        self._t += self._dt
        t = self._t
        truth: dict[int, FloatArray] = {}
        detections: list[Detection] = []
        for tgt in self.targets:
            pos = tgt.position_at(t)
            truth[tgt.target_id] = pos
            for sensor in self.sensors:
                det = self._sense(tgt, sensor, pos, t)
                if det is not None:
                    detections.append(det)
        return t, detections, truth

    def _sense(
        self,
        tgt: TruthTarget,
        sensor: SensorConfig,
        pos: FloatArray,
        t: float,
    ) -> Detection | None:
        """Generate one noisy detection or ``None`` (FOV/dropout/no RF)."""
        sensor_pos = np.asarray(sensor.position, dtype=np.float64)
        rel = pos - sensor_pos
        rng = float(np.linalg.norm(rel))
        if rng < 1e-6:
            return None
        if sensor.kind is SensorKind.RF and not tgt.rf_emitter:
            return None  # Birds emit no RF — the core clutter-rejection cue.
        if sensor.kind is SensorKind.RF and rng > sensor.max_range_m:
            return None
        az = float(np.arctan2(rel[1], rel[0]))
        el = float(np.arctan2(rel[2], np.hypot(rel[0], rel[1])))
        # Optical FOV gating.
        if sensor.kind is SensorKind.OPTICAL:
            if abs(_wrap(az)) > sensor.fov_az_rad:
                return None
            if not (sensor.fov_el_rad[0] <= el <= sensor.fov_el_rad[1]):
                return None
        # Packet dropout (applied per sensor-target pair).
        if self._rng.random() < sensor.dropout_prob:
            return None
        noise = self._rng.normal(0.0, sensor.bearing_noise_rad, 2)
        az_noisy = az + noise[0]
        el_noisy = float(np.clip(el + noise[1], -np.pi / 2, np.pi / 2))
        range_m: float | None = None
        range_std_m = 0.0
        if sensor.range_noise_m is not None:
            range_std_m = sensor.range_noise_m
            range_m = max(1.0, rng + float(self._rng.normal(0.0, range_std_m)))
        if sensor.kind is SensorKind.OPTICAL:
            # Optical classifier: drones score high, birds low with overlap.
            p_drone = (
                sensor.classifier_drone_prob
                if tgt.target_class is TargetClass.DRONE
                else self._rng.uniform(0.05, 0.4)
            )
            score = float(np.clip(p_drone + self._rng.normal(0, 0.08), 0.0, 1.0))
            hint = (
                TargetClass.DRONE
                if score >= 0.5
                else (TargetClass.BIRD if score < 0.35 else TargetClass.UNKNOWN)
            )
            return Detection(
                sensor_id=sensor.sensor_id,
                sensor_kind=SensorKind.OPTICAL,
                timestamp=t,
                sensor_position=sensor.position,
                azimuth=_wrap(az_noisy),
                elevation=el_noisy,
                class_hint=hint,
                classifier_score=score,
                snr_db=float(self._rng.uniform(10.0, 30.0)),
                bearing_std_rad=sensor.bearing_noise_rad,
                range_m=range_m,
                range_std_m=range_std_m,
            )
        return Detection(
            sensor_id=sensor.sensor_id,
            sensor_kind=SensorKind.RF,
            timestamp=t,
            sensor_position=sensor.position,
            azimuth=_wrap(az_noisy),
            elevation=el_noisy,
            rf_signature=True,
            snr_db=float(self._rng.uniform(5.0, 25.0)),
            bearing_std_rad=sensor.bearing_noise_rad,
            range_m=range_m,
            range_std_m=range_std_m,
        )


def _wrap(angle: float) -> float:
    return float((angle + np.pi) % (2.0 * np.pi) - np.pi)


__all__ = ["SensorConfig", "Trajectory", "TruthTarget", "World"]
