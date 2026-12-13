"""Fusion pipeline: track-assisted detection association and track seeding.

Association is track-first (ADR-001): each track's EKF prediction gates this
tick's detections per sensor by angular innovation, so cross-sensor
correspondence is resolved by temporal continuity rather than fragile
same-tick geometry. A track that wins detections from >=2 sensors triangulates
its *own* rays into a position fix — geometric ghosting is structurally
impossible once a track exists. Geometric clustering runs only on leftover
rays to seed new tracks, where ambiguity is bounded by tighter gates plus a
dedup check against live tracks.
"""

from __future__ import annotations

import math
from collections import deque

import numpy as np
from numpy.typing import NDArray

from swarmshield.fusion.association import (
    assign_detections,
    detection_bearing_cost,
)
from swarmshield.fusion.clustering import (
    cluster_detections,
    consistent_subset,
    ray_from_detection,
)
from swarmshield.fusion.tracker import MultiTracker
from swarmshield.models import Detection, SensorKind, Track

FloatArray = NDArray[np.float64]


def _wrap(a: float) -> float:
    return float((a + np.pi) % (2.0 * np.pi) - np.pi)


_MEAS_STD_BY_KIND = {
    SensorKind.OPTICAL: 0.006,  # ~0.35 deg — optical bearing noise + slack
    SensorKind.RF: 0.02,  # ~1.15 deg — RF bearing noise + slack
}


def _ray_approach_ok(
    origins_a: FloatArray,
    dirs_a: FloatArray,
    origins_b: FloatArray,
    dirs_b: FloatArray,
    gate_m: float,
) -> NDArray[np.bool_]:
    """(A, B) matrix: A-ray and B-ray approach within ``gate_m``.

    Vectorized ``ray_approach``: same skew-ray closed form, same exclusions
    (parallel rays or closest approach behind either sensor).
    """
    w = origins_a[:, None, :] - origins_b[None, :, :]
    a = np.einsum("ij,ij->i", dirs_a, dirs_a)[:, None]
    b = np.einsum("ij,kj->ik", dirs_a, dirs_b)
    c = np.einsum("ij,ij->i", dirs_b, dirs_b)[None, :]
    d = np.einsum("hi,hdi->hd", dirs_a, w)
    e = np.einsum("di,hdi->hd", dirs_b, w)
    denom = a * c - b * b
    with np.errstate(divide="ignore", invalid="ignore"):
        s = (b * e - c * d) / denom
        t = (a * e - b * d) / denom
    p1 = origins_a[:, None, :] + s[..., None] * dirs_a[:, None, :]
    p2 = origins_b[None, :, :] + t[..., None] * dirs_b[None, :, :]
    gap = np.linalg.norm(p1 - p2, axis=-1) * 0.5
    return np.asarray(
        (np.abs(denom) >= 1e-12) & (s > 0.0) & (t > 0.0) & (gap <= gate_m),
        dtype=np.bool_,
    )


def _rays_approach_within(
    origins_a: FloatArray,
    dirs_a: FloatArray,
    origins_b: FloatArray,
    dirs_b: FloatArray,
    gate_m: float,
) -> NDArray[np.bool_]:
    """(B,) mask: each B-ray approaches some A-ray within ``gate_m``.

    Reduced over the held-ray axis so a track's ray set gates each
    candidate at once.
    """
    ok = _ray_approach_ok(origins_a, dirs_a, origins_b, dirs_b, gate_m)
    return np.asarray(ok.any(axis=0), dtype=np.bool_)


class FusionPipeline:
    """One tick of the sense-fuse-track loop.

    Hardware-agnostic by construction (ADR-001): consumes normalized
    ``Detection`` messages and emits ``Track`` objects. Sensor drivers and
    classifiers plug in upstream.
    """

    def __init__(
        self,
        *,
        dt: float = 0.1,
        confirm_hits: int = 3,
        delete_misses: int = 30,
        position_gate_m: float = 60.0,
        bearing_meas_std_rad: float = 0.01,
        ray_chain_gate_m: float = 60.0,
        fix_residual_gate_m: float = 150.0,
        streak_window: int = 12,
        streak_min_hits: int = 9,
        streak_gate_sigmas: float = 2.5,
    ) -> None:
        self._tracker = MultiTracker(
            dt=dt,
            confirm_hits=confirm_hits,
            delete_misses=delete_misses,
        )
        self._dt = dt
        self._position_gate_m = position_gate_m
        self._bearing_meas_std_rad = bearing_meas_std_rad
        self._ray_chain_gate_m = ray_chain_gate_m
        self._fix_residual_gate_m = fix_residual_gate_m
        self._streak_window = streak_window
        self._streak_min_hits = streak_min_hits
        self._streak_gate_sigmas = streak_gate_sigmas
        # Residual rays per tick, oldest first. A ray that keeps appearing
        # at the same bearing across contiguous ticks is a real emitter the
        # 3-sensor seed gate cannot yet triangulate; persistence is what
        # separates it from a chance ray crossing.
        self._resid_hist: deque[dict[str, list[Detection]]] = deque(
            maxlen=streak_window
        )

    def _meas_std(self, det: Detection) -> float:
        if det.bearing_std_rad > 0.0:
            return float(det.bearing_std_rad)
        return _MEAS_STD_BY_KIND.get(det.sensor_kind, self._bearing_meas_std_rad)

    @staticmethod
    def _ang_dist(a: Detection, b: Detection) -> float:
        daz = _wrap(a.azimuth - b.azimuth)
        de = a.elevation - b.elevation
        return math.sqrt(daz * daz + de * de)

    def _streak_detections(self, residual: list[Detection]) -> list[Detection]:
        """Residual rays whose bearing recurs across the history window.

        A ray is a streak member when, counting this tick, it appears in at
        least ``streak_min_hits`` of the last ``streak_window`` ticks for its
        sensor within a ``streak_gate_sigmas`` angular gate. Persistence —
        not same-tick geometry — is what makes a two-ray fix trustworthy
        enough to birth a track.
        """
        if len(self._resid_hist) + 1 < self._streak_min_hits:
            return []
        by_sensor_hist: dict[str, list[list[Detection]]] = {}
        for tick in self._resid_hist:
            for sid, dets in tick.items():
                by_sensor_hist.setdefault(sid, []).append(dets)
        streaks: list[Detection] = []
        for det in residual:
            past = by_sensor_hist.get(det.sensor_id, [])
            hits = 1
            std = self._meas_std(det)
            for tick_dets in past:
                if any(
                    self._ang_dist(det, old) <= self._streak_gate_sigmas
                    * math.sqrt(std * std + self._meas_std(old) ** 2)
                    for old in tick_dets
                ):
                    hits += 1
            if hits >= self._streak_min_hits:
                streaks.append(det)
        return streaks

    def process(self, detections: list[Detection]) -> list[Track]:
        """Process one tick of detections; returns current track list."""
        self._tracker.predict_all()

        by_sensor: dict[str, list[Detection]] = {}
        for det in detections:
            by_sensor.setdefault(det.sensor_id, []).append(det)

        # Sequential sensor assignment (ADR-001): sensors run tightest
        # bearing noise first, so each track's first won ray carries the
        # most positional information. A track already holding a ray may
        # only win a later sensor's detection when the new ray approaches
        # its held ray within ray_chain_gate_m — the wins must describe
        # one physical point, which is what prevents a track from silently
        # accumulating detections that belong to different targets.
        sensor_order = sorted(
            by_sensor,
            key=lambda sid: (
                by_sensor[sid][0].sensor_kind is not SensorKind.RF,
                self._meas_std(by_sensor[sid][0]),
            ),
        )
        trackers = self._tracker.active_trackers()
        track_rays: dict[int, list[tuple[FloatArray, FloatArray]]] = {
            tid: [] for tid, _e in trackers
        }
        per_track: dict[int, list[tuple[Detection, float]]] = {}
        claimed_by: dict[int, int] = {}
        for sid in sensor_order:
            dets = by_sensor[sid]
            std = self._meas_std(dets[0])
            det_rays = [ray_from_detection(d) for d in dets]
            eligible = None
            if any(track_rays[tid] for tid, _e in trackers):
                eligible = np.ones((len(trackers), len(dets)), dtype=bool)
                det_o = np.array([r[0] for r in det_rays])
                det_d = np.array([r[1] for r in det_rays])
                # Batch the ray-chain gate: one (held-rays x dets)
                # computation for all tracks, then a per-track
                # any-reduction — a Python call per track rebuilds the
                # same einsums and dominated loop time.
                flat = [
                    (ri, ray)
                    for ri, (tid, _e) in enumerate(trackers)
                    for ray in track_rays[tid]
                ]
                owner = np.array([ri for ri, _r in flat])
                held_o = np.array([r[0] for _ri, r in flat])
                held_d = np.array([r[1] for _ri, r in flat])
                ok = _ray_approach_ok(
                    held_o, held_d, det_o, det_d, self._ray_chain_gate_m
                )
                for ri in np.unique(owner):
                    eligible[ri, :] = ok[owner == ri].any(axis=0)
            for track_id, det_idx, _cost in assign_detections(
                trackers, dets, meas_std_rad=std, eligible=eligible
            ):
                per_track.setdefault(track_id, []).append((dets[det_idx], std))
                claimed_by[id(dets[det_idx])] = track_id
                track_rays[track_id].append(det_rays[det_idx])

        # Joint-consistency filter: a track that won rays which cannot
        # share a common fix keeps only the agreeing subset. The dropped
        # rays were claimed by the wrong track — they go back into play
        # for a second assignment round rather than feeding a ghost.
        freed: list[tuple[Detection, int]] = []
        for track_id, measurements in per_track.items():
            dets = [d for d, _std in measurements]
            if len({d.sensor_id for d in dets}) >= 3:
                kept = consistent_subset(
                    dets, residual_gate_m=self._fix_residual_gate_m
                )
                kept_ids = {id(d) for d in kept}
                freed.extend(
                    (d, track_id)
                    for d, _std in measurements
                    if id(d) not in kept_ids
                )
                per_track[track_id] = [
                    (d, std) for d, std in measurements if id(d) in kept_ids
                ]

        # Second round: a freed ray goes to the live track whose bearing
        # prediction matches it best — excluding the track that just
        # rejected it. Rays nobody can use return to the residual pool.
        for det, dropper in freed:
            claimed_by.pop(id(det), None)
            std = self._meas_std(det)
            best_id: int | None = None
            best_cost = float("inf")
            for tid, ekf in trackers:
                if tid == dropper:
                    continue
                c = detection_bearing_cost(ekf, det, meas_std_rad=std)
                if c is not None and c < best_cost:
                    best_id, best_cost = tid, c
            if best_id is not None:
                per_track.setdefault(best_id, []).append((det, std))
                claimed_by[id(det)] = best_id

        updated_tracks: set[int] = set()
        for track_id, measurements in per_track.items():
            self._tracker.update_with(track_id, measurements)
            updated_tracks.add(track_id)

        # Rays no live track could claim seed new tracks. Only a
        # triangulated fix seeds: a bearing-only observation carries no
        # range. Clustering stays on residuals — re-clustering claimed
        # detections every tick is quadratic cost for no benefit: a ghost
        # holding a real target's ray starves within no_fix_delete_ticks
        # and the ray returns to the residual pool.
        residual = [d for d in detections if id(d) not in claimed_by]
        by_sensor_resid: dict[str, list[Detection]] = {}
        for det in residual:
            by_sensor_resid.setdefault(det.sensor_id, []).append(det)
        self._resid_hist.append(by_sensor_resid)
        observations = cluster_detections(
            residual,
            position_gate_m=self._position_gate_m,
            pair_gate_m=75.0,
        )
        for obs in observations:
            if obs.position is None:
                continue
            # Seeding requires a 3-sensor fix: two rays always produce a
            # midpoint, so a two-sensor cluster cannot distinguish a real
            # target from a ghost intersection. A wrong triple within the
            # cluster gate is rare; real targets delay seeding by at most a
            # few ticks while ghosts are never born. (Optical+RF two-ray
            # seeding with a drone-score gate was tried and reverted:
            # misses fell but ghost false positives roughly doubled.)
            # Exception: an observation containing a slant-range measurement
            # is already a complete fix — one range-capable sensor suffices.
            has_range = any(d.range_m is not None for d in obs.detections)
            if len({d.sensor_id for d in obs.detections}) < 3 and not has_range:
                continue
            # Class-consistency: an optical detection the classifier reads
            # as bird-like must not corroborate an RF fix — RF implies an
            # emitter, which a bird cannot be. Rejecting here keeps
            # bird-adjacent ghost tracks from ever being born.
            if obs.rf_corroborated and 0.0 < obs.class_score < 0.45:
                continue
            # Dedup: a residual fix landing on a live track is that track's
            # own detections escaping the association gates — reseeding it
            # would fork the track and hand the ghost half the evidence.
            if self._tracker.has_track_near(
                obs.position, dedup_gate_m=self._position_gate_m
            ):
                continue
            updated_tracks.add(self._tracker.create_track(obs))

        # Bearing-persistence seeding: rays that survived unclaimed for
        # several ticks get a second chance as a two-ray fix. Same-tick
        # two-ray clustering was tried and rejected (ghost intersections
        # flood); requiring the pairing to persist across the window is
        # the temporal gate that keeps real emitters and drops chance
        # crossings.
        streaks = self._streak_detections(residual)
        if streaks:
            for obs in cluster_detections(
                streaks,
                position_gate_m=self._position_gate_m,
                pair_gate_m=75.0,
            ):
                if obs.position is None:
                    continue
                has_range = any(d.range_m is not None for d in obs.detections)
                if len({d.sensor_id for d in obs.detections}) < 2 and not has_range:
                    continue
                if obs.rf_corroborated and 0.0 < obs.class_score < 0.45:
                    continue
                if self._tracker.has_track_near(
                    obs.position, dedup_gate_m=self._position_gate_m
                ):
                    continue
                updated_tracks.add(self._tracker.create_track(obs))

        self._tracker.merge_duplicates()
        self._tracker.mark_missed(updated_tracks)
        self._tracker.coast_and_prune()
        return self._tracker.to_tracks()

    @property
    def tracker(self) -> MultiTracker:
        return self._tracker


__all__ = ["FusionPipeline"]
