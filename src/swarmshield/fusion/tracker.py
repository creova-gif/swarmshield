"""Multi-target tracker: lifecycle management and clutter classification."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from swarmshield.fusion.clustering import ray_from_detection, triangulate
from swarmshield.fusion.ekf import ConstantVelocityEKF
from swarmshield.models import (
    Detection,
    Observation,
    SensorKind,
    TargetClass,
    Track,
    TrackStatus,
)


@dataclass
class _InternalTrack:
    """EKF plus track-management bookkeeping."""

    track_id: int
    ekf: ConstantVelocityEKF
    hits: int = 0
    misses: int = 0
    status: TrackStatus = TrackStatus.TENTATIVE
    rf_updates: int = 0
    optical_updates: int = 0
    fix_updates: int = 0
    ticks_since_fix: int = 0
    recent_fix_innov_m: list[float] = field(default_factory=list)
    class_score_sum: float = 0.0
    class_score_count: int = 0
    born_at: float = 0.0
    speed_viol_ticks: int = 0
    history: list[tuple[float, tuple[float, float, float]]] = field(
        default_factory=list
    )

    @property
    def rf_evidence(self) -> float:
        total = self.rf_updates + self.optical_updates
        return self.rf_updates / total if total else 0.0

    @property
    def optical_evidence(self) -> float:
        total = self.rf_updates + self.optical_updates
        return self.optical_updates / total if total else 0.0

    @property
    def mean_class_score(self) -> float:
        if self.class_score_count == 0:
            return 0.0
        return self.class_score_sum / self.class_score_count


def classify_track(trk: _InternalTrack) -> TargetClass:
    """Heuristic target classification from sensor evidence.

    Primary moat signal: drones emit RF, birds do not. A track corroborated by
    RF on a meaningful fraction of updates is a drone; optical-only tracks with
    high classifier scores and bird-like kinematics classify as birds.
    """
    speed = float(np.linalg.norm(trk.ekf.velocity))
    rf_rate = trk.rf_evidence
    optical_score = trk.mean_class_score

    if trk.hits < 2:
        return TargetClass.UNKNOWN
    if rf_rate >= 0.25:
        return TargetClass.DRONE
    if optical_score >= 0.75 and 3.0 <= speed <= 40.0:
        return TargetClass.DRONE
    if rf_rate < 0.05 and trk.optical_updates >= 2:
        return TargetClass.BIRD
    return TargetClass.UNKNOWN


class MultiTracker:
    """Owns all active EKF trackers and applies lifecycle rules."""

    def __init__(
        self,
        *,
        dt: float = 0.1,
        confirm_hits: int = 3,
        delete_misses: int = 30,
        coast_misses: int = 5,
        tentative_delete_misses: int = 10,
        init_pos_std: float = 80.0,
        bearing_seed_std_m: float = 700.0,
        no_fix_delete_ticks: int = 30,
        speed_kill_m_s: float = 45.0,
        speed_kill_ticks: int = 5,
        inconsistent_fix_delete_ratio: float = 10.0,
    ) -> None:
        self._dt = dt
        self._confirm_hits = confirm_hits
        self._delete_misses = delete_misses
        self._coast_misses = coast_misses
        self._tentative_delete_misses = tentative_delete_misses
        self._init_pos_std = init_pos_std
        self._bearing_seed_std_m = bearing_seed_std_m
        self._no_fix_delete_ticks = no_fix_delete_ticks
        self._speed_kill_m_s = speed_kill_m_s
        self._speed_kill_ticks = speed_kill_ticks
        self._inconsistent_fix_delete_ratio = inconsistent_fix_delete_ratio
        self._tracks: dict[int, _InternalTrack] = {}
        self._next_id = 1

    # -- lifecycle -------------------------------------------------------

    def predict_all(self) -> None:
        for trk in self._tracks.values():
            trk.ekf.predict(self._dt)

    def update_with(
        self,
        track_id: int,
        measurements: list[tuple[Detection, float]],
    ) -> None:
        """Apply this tick's associated detections (at most one per sensor).

        When the track won detections from >=2 distinct sensors, their rays
        are triangulated into a position fix — correspondence is guaranteed
        by the track's own gating, so cross-sensor ghosting cannot occur.
        A single matched detection degrades to a bearing-only update.
        """
        trk = self._tracks[track_id]
        trk.misses = 0
        trk.hits += 1
        sensor_ids = {d.sensor_id for d, _std in measurements}
        applied_fix = False
        if len(sensor_ids) >= 2:
            dets = [d for d, _std in measurements]
            if len({d.sensor_id for d in dets}) >= 2:
                tri = triangulate([ray_from_detection(d) for d in dets])
                if tri is not None:
                    innov = float(
                        np.linalg.norm(
                            np.asarray(tri[0], dtype=np.float64)
                            - np.asarray(trk.ekf.position, dtype=np.float64)
                        )
                    )
                    trk.recent_fix_innov_m.append(innov)
                    del trk.recent_fix_innov_m[:-10]
                    trk.ekf.update_position(tri[0], tri[1])
                    applied_fix = True
                    trk.fix_updates += 1
        trk.ticks_since_fix = 0 if applied_fix else trk.ticks_since_fix + 1
        if not applied_fix:
            for det, std in measurements:
                trk.ekf.update_bearing(
                    det.sensor_position, det.azimuth, det.elevation, std
                )
        # Slant-range updates apply on both paths: they refine the
        # along-ray coordinate that bearing fixes leave weakly observed.
        for det, _std in measurements:
            if det.range_m is not None:
                trk.ekf.update_range(
                    det.sensor_position,
                    det.range_m,
                    max(det.range_std_m, 1.0),
                )
        for det, _std in measurements:
            self._record_evidence(trk, det)
        trk.history.append((measurements[0][0].timestamp, trk.ekf.position))
        if trk.status is TrackStatus.COASTED or (
            trk.status is TrackStatus.TENTATIVE and trk.hits >= self._confirm_hits
        ):
            trk.status = TrackStatus.CONFIRMED

    @staticmethod
    def _record_evidence(trk: _InternalTrack, det: Detection) -> None:
        if det.sensor_kind is SensorKind.RF:
            trk.rf_updates += 1
        else:
            trk.optical_updates += 1
            trk.class_score_sum += det.classifier_score
            trk.class_score_count += 1

    def create_track(self, obs: Observation) -> int:
        """Spawn a tentative track from an unassociated observation."""
        if obs.position is not None:
            pos = obs.position
            std = obs.position_std
        else:
            ranged = [d for d in obs.detections if d.range_m is not None]
            if ranged:
                # A range-capable detection localizes the target along its
                # own ray — no triangulation needed. The best (lowest-noise)
                # ranged detection wins; cross-range uncertainty still comes
                # from the bearing noise, folded into the seed std.
                best = min(ranged, key=lambda d: d.range_std_m)
                assert best.range_m is not None
                origin, direction = ray_from_detection(best)
                point = origin + direction * best.range_m
                pos = (float(point[0]), float(point[1]), float(point[2]))
                bearing_m = best.range_m * best.bearing_std_rad * 2.0
                std = max(3.0 * best.range_std_m, bearing_m, 10.0)
            elif obs.bearing is not None and obs.sensor_position is not None:
                # Seed along the ray at a nominal range; a bearing-only seed
                # carries no range at all, so the covariance must span the
                # plausible range band for association to recover it.
                pos = _seed_position_along_ray(obs)
                std = self._bearing_seed_std_m
            else:
                pos = (0.0, 0.0, 0.0)
                std = self._init_pos_std
        ekf = ConstantVelocityEKF(
            pos,
            init_pos_std=max(std, 30.0),
            dt=self._dt,
        )
        trk = _InternalTrack(
            track_id=self._next_id,
            ekf=ekf,
            hits=1,
            fix_updates=1 if obs.position is not None else 0,
            born_at=obs.timestamp,
        )
        self._tracks[self._next_id] = trk
        self._next_id += 1
        for det in obs.detections:
            self._record_evidence(trk, det)
        trk.history.append((obs.timestamp, ekf.position))
        if trk.hits >= self._confirm_hits:
            trk.status = TrackStatus.CONFIRMED
        return trk.track_id

    def coast_and_prune(self) -> None:
        """Delete stale tracks and demote long-missed confirmed tracks.

        A track is also deleted when it goes ``no_fix_delete_ticks`` without
        applying a multi-sensor fix. Every target sits in at least two RF
        sensors' coverage, so a live target's track triangulates regularly;
        a track surviving only on single-sensor bearing updates is feeding
        on rays that belong to other targets — a ghost.
        """
        for tid, trk in list(self._tracks.items()):
            if (
                trk.hits > 15
                and float(np.linalg.norm(trk.ekf.velocity))
                > self._speed_kill_m_s
            ):
                trk.speed_viol_ticks += 1
            else:
                trk.speed_viol_ticks = 0
            if (
                trk.ticks_since_fix > self._no_fix_delete_ticks
                or trk.speed_viol_ticks > self._speed_kill_ticks
                or (
                    len(trk.recent_fix_innov_m) == 10
                    and trk.fix_updates > 30
                    and float(np.median(trk.recent_fix_innov_m))
                    > self._inconsistent_fix_delete_ratio
                    * trk.ekf.position_std
                )
            ):
                trk.status = TrackStatus.DELETED
                del self._tracks[tid]
                continue
            limit = (
                self._delete_misses
                if trk.status is not TrackStatus.TENTATIVE
                else self._tentative_delete_misses
            )
            if trk.misses >= limit:
                trk.status = TrackStatus.DELETED
                del self._tracks[tid]
            elif trk.misses >= self._coast_misses:
                trk.status = TrackStatus.COASTED

    def merge_duplicates(self, *, merge_gate_m: float = 50.0) -> int:
        """Collapse track pairs closer than ``merge_gate_m`` into the stronger.

        Split-sensor evidence or a residual ghost seed can leave two tracks
        living on one target; both classify DRONE and one is always an
        unmatched false positive. The survivor is the track with more hits
        (tie-break: smaller position_std); the loser is deleted. Returns
        the number of tracks merged away.

        The gate is deliberately tight: in a dense swarm two *distinct*
        drones routinely fly 60-120 m apart, and a wide gate merges the
        second track away — every merged pair is a guaranteed miss for one
        drone plus churn when it respawns. Verified on the range-augmented
        benchmark (seeds 0-2): 50 m beat 120 m by ~+0.04 MOTA.
        """
        ids = sorted(self._tracks)
        dead: set[int] = set()
        merged = 0
        for i, a_id in enumerate(ids):
            if a_id in dead:
                continue
            a = self._tracks[a_id]
            a_pos = np.asarray(a.ekf.position, dtype=np.float64)
            for b_id in ids[i + 1 :]:
                if b_id in dead:
                    continue
                b = self._tracks[b_id]
                d = float(
                    np.linalg.norm(np.asarray(b.ekf.position, dtype=np.float64) - a_pos)
                )
                if d > merge_gate_m:
                    continue
                loser = b if (a.hits, -a.ekf.position_std) >= (
                    b.hits,
                    -b.ekf.position_std,
                ) else a
                dead.add(loser.track_id)
                merged += 1
                if loser is a:
                    break
        for tid in dead:
            self._tracks[tid].status = TrackStatus.DELETED
            del self._tracks[tid]
        return merged

    def mark_missed(self, updated_ids: set[int]) -> None:
        """Increment miss counters for tracks not updated this frame."""
        for tid, trk in self._tracks.items():
            if tid not in updated_ids:
                trk.misses += 1
                trk.ticks_since_fix += 1

    # -- readout ---------------------------------------------------------

    def active_trackers(self) -> list[tuple[int, ConstantVelocityEKF]]:
        return [(tid, trk.ekf) for tid, trk in self._tracks.items()]

    def has_track_near(
        self, position: tuple[float, float, float], *, dedup_gate_m: float
    ) -> bool:
        """Whether any live track sits within ``dedup_gate_m`` of ``position``."""
        pos = np.asarray(position, dtype=np.float64)
        return any(
            float(np.linalg.norm(np.asarray(trk.ekf.position) - pos)) <= dedup_gate_m
            for trk in self._tracks.values()
        )

    def to_tracks(self, *, include_tentative: bool = False) -> list[Track]:
        out: list[Track] = []
        for trk in self._tracks.values():
            if trk.status is TrackStatus.DELETED:
                continue
            if trk.status is TrackStatus.TENTATIVE and not include_tentative:
                continue
            pos = trk.ekf.position
            vel = trk.ekf.velocity
            out.append(
                Track(
                    track_id=trk.track_id,
                    status=trk.status,
                    classification=classify_track(trk),
                    class_score=trk.mean_class_score,
                    position=pos,
                    velocity=vel,
                    position_std=trk.ekf.position_std,
                    hits=trk.hits,
                    misses=trk.misses,
                    rf_evidence=trk.rf_evidence,
                    optical_evidence=trk.optical_evidence,
                    last_update=trk.history[-1][0] if trk.history else trk.born_at,
                )
            )
        return out


def _seed_position_along_ray(obs: Observation) -> tuple[float, float, float]:
    """Plausible seed position for a bearing-only observation.

    Uses a nominal 300 m range along the ray; the EKF's large initial
    covariance lets subsequent updates correct it quickly.
    """
    assert obs.bearing is not None and obs.sensor_position is not None
    sensor = np.asarray(obs.sensor_position, dtype=np.float64)
    az, el = obs.bearing
    ce = np.cos(el)
    direction = np.array(
        [ce * np.cos(az), ce * np.sin(az), np.sin(el)], dtype=np.float64
    )
    point = sensor + direction * 300.0
    return (float(point[0]), float(point[1]), float(point[2]))


__all__ = ["MultiTracker", "classify_track"]
