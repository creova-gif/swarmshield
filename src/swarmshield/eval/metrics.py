"""Tracking metrics: position RMSE, MOTA, bird false-track rate.

MOTA follows the CLEAR-MOT convention simplified for this domain:
per frame, ground-truth drone targets are matched to reported DRONE-classified
tracks by nearest position (Hungarian, gated); misses, false positives, and
identity switches are counted. Bird-classified or UNKNOWN tracks do not count
as false positives — they are clutter tracks, reported separately via
``bird_track_rate``.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import linear_sum_assignment

from swarmshield.models import TargetClass, Track

FloatArray = NDArray[np.float64]

MATCH_GATE_M = 75.0


@dataclass
class FrameRecord:
    """One tick of ground truth + reported tracks for metric accumulation."""

    truth_drone_positions: dict[int, FloatArray]
    truth_bird_positions: dict[int, FloatArray]
    tracks: list[Track]


@dataclass
class EvalAccumulator:
    """Accumulates per-frame records and computes final metrics."""

    records: list[FrameRecord] = field(default_factory=list)

    def add(self, record: FrameRecord) -> None:
        self.records.append(record)

    # -- per-frame matching ------------------------------------------------

    def _match_frame(
        self, rec: FrameRecord
    ) -> tuple[dict[int, int], int, int]:
        """Match GT drones to reported drone tracks.

        Returns ``(gt_to_track, misses, false_positives)``.
        """
        gt_ids = sorted(rec.truth_drone_positions)
        drone_tracks = [t for t in rec.tracks if t.classification is TargetClass.DRONE]
        if not gt_ids:
            return {}, 0, len(drone_tracks)
        if not drone_tracks:
            return {}, len(gt_ids), 0
        cost = np.full((len(gt_ids), len(drone_tracks)), np.inf)
        for i, gid in enumerate(gt_ids):
            gt_pos = rec.truth_drone_positions[gid]
            for j, trk in enumerate(drone_tracks):
                d = float(np.linalg.norm(np.asarray(trk.position) - gt_pos))
                if d <= MATCH_GATE_M:
                    cost[i, j] = d
        feasible = np.where(np.isfinite(cost), cost, 1e6)
        rows, cols = linear_sum_assignment(feasible)
        row_idx = np.asarray(rows, dtype=np.intp).tolist()
        col_idx = np.asarray(cols, dtype=np.intp).tolist()
        gt_to_track: dict[int, int] = {}
        matched_tracks: set[int] = set()
        for r, c in zip(row_idx, col_idx, strict=True):
            if np.isfinite(cost[r, c]):
                gt_to_track[gt_ids[r]] = drone_tracks[c].track_id
                matched_tracks.add(drone_tracks[c].track_id)
        misses = len(gt_ids) - len(gt_to_track)
        fps = len(drone_tracks) - len(matched_tracks)
        return gt_to_track, misses, fps

    # -- aggregate metrics -------------------------------------------------

    def rmse(self) -> float:
        """Position RMSE (m) across all matched drone track-frames."""
        sq_err: list[float] = []
        for rec in self.records:
            gt_to_track, _, _ = self._match_frame(rec)
            tracks_by_id = {t.track_id: t for t in rec.tracks}
            for gid, tid in gt_to_track.items():
                trk = tracks_by_id.get(tid)
                if trk is None:
                    continue
                err = float(
                    np.linalg.norm(
                        np.asarray(trk.position) - rec.truth_drone_positions[gid]
                    )
                )
                sq_err.append(err * err)
        if not sq_err:
            return float("nan")
        return float(np.sqrt(np.mean(sq_err)))

    def mota(self) -> float:
        """MOTA = 1 - (misses + false_positives + id_switches) / total_gt."""
        total_gt = 0
        misses = 0
        fps = 0
        id_switches = 0
        prev_assignment: dict[int, int] = {}
        for rec in self.records:
            gt_to_track, m, fp = self._match_frame(rec)
            total_gt += len(rec.truth_drone_positions)
            misses += m
            fps += fp
            # ID switch: same GT matched to a different track_id than last frame.
            for gid, tid in gt_to_track.items():
                prev = prev_assignment.get(gid)
                if prev is not None and prev != tid:
                    id_switches += 1
            prev_assignment = gt_to_track
        if total_gt == 0:
            return float("nan")
        return 1.0 - (misses + fps + id_switches) / total_gt

    def bird_track_rate(self) -> float:
        """Fraction of frames with >=1 confirmed DRONE track near a bird.

        Measures clutter leakage: a track classified DRONE within the match
        gate of a bird ground-truth position is a bird false alarm.
        """
        frames_with_leak = 0
        total_frames = 0
        for rec in self.records:
            total_frames += 1
            leaked = False
            drone_tracks = [
                t for t in rec.tracks if t.classification is TargetClass.DRONE
            ]
            for trk in drone_tracks:
                for bpos in rec.truth_bird_positions.values():
                    if float(np.linalg.norm(np.asarray(trk.position) - bpos)) <= MATCH_GATE_M:
                        leaked = True
                        break
                if leaked:
                    break
            if leaked:
                frames_with_leak += 1
        if total_frames == 0:
            return float("nan")
        return frames_with_leak / total_frames

    def components(self) -> dict[str, float]:
        """Raw counts for reporting."""
        total_gt = misses = fps = idsw = 0
        prev: dict[int, int] = {}
        for rec in self.records:
            gt_to_track, m, fp = self._match_frame(rec)
            total_gt += len(rec.truth_drone_positions)
            misses += m
            fps += fp
            for gid, tid in gt_to_track.items():
                if gid in prev and prev[gid] != tid:
                    idsw += 1
            prev = gt_to_track
        return {
            "total_gt": float(total_gt),
            "misses": float(misses),
            "false_positives": float(fps),
            "id_switches": float(idsw),
        }


__all__ = ["EvalAccumulator", "FrameRecord", "MATCH_GATE_M"]
