"""Cross-sensor bearing correspondence and observation building.

A cluster is a correspondence set: at most one detection per sensor, grown by
best-match extension and validated by mutual residual consistency against the
triangulated fix. Two detections from the same sensor never share a cluster —
one sensor emits one ray per target per tick.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from swarmshield.models import Detection, Observation, SensorKind

FloatArray = NDArray[np.float64]

_MAX_FIX_RANGE_M = 4500.0


def bearing_ray(
    sensor_position: tuple[float, float, float],
    azimuth: float,
    elevation: float,
) -> tuple[FloatArray, FloatArray]:
    """Return (origin, unit direction) for an az/el bearing ray."""
    ce = np.cos(elevation)
    direction = np.array(
        [ce * np.cos(azimuth), ce * np.sin(azimuth), np.sin(elevation)],
        dtype=np.float64,
    )
    return np.asarray(sensor_position, dtype=np.float64), direction


def ray_from_detection(det: Detection) -> tuple[FloatArray, FloatArray]:
    return bearing_ray(det.sensor_position, det.azimuth, det.elevation)


def triangulate(
    rays: list[tuple[FloatArray, FloatArray]],
) -> tuple[tuple[float, float, float], float] | None:
    """Robust midpoint estimate for >=2 bearing rays.

    Returns ``(position, std)``; ``std`` is a conservative 1-sigma estimate in
    meters. Uses the component-wise median of pairwise closest-approach
    midpoints so a single noisy ray pair cannot dominate the fix.
    """
    if len(rays) < 2:
        return None
    points: list[tuple[float, float, float]] = []
    for i in range(len(rays)):
        for j in range(i + 1, len(rays)):
            p = _closest_point(rays[i], rays[j])
            if p is not None:
                points.append(p)
    if not points:
        return None
    xs = sorted(p[0] for p in points)
    ys = sorted(p[1] for p in points)
    zs = sorted(p[2] for p in points)
    n = len(points)
    pos = (
        xs[n // 2] if n % 2 else 0.5 * (xs[n // 2 - 1] + xs[n // 2]),
        ys[n // 2] if n % 2 else 0.5 * (ys[n // 2 - 1] + ys[n // 2]),
        zs[n // 2] if n % 2 else 0.5 * (zs[n // 2 - 1] + zs[n // 2]),
    )
    spread = sum(
        ((p[0] - pos[0]) ** 2 + (p[1] - pos[1]) ** 2 + (p[2] - pos[2]) ** 2) ** 0.5
        for p in points
    ) / n
    ranges = [
        (
            (pos[0] - float(o[0])) ** 2
            + (pos[1] - float(o[1])) ** 2
            + (pos[2] - float(o[2])) ** 2
        )
        ** 0.5
        for o, _d in rays
    ]
    mean_range = sum(ranges) / len(ranges)
    std = max(spread, mean_range * 0.03, 5.0)
    return pos, std


def _closest_point(
    ray_a: tuple[FloatArray, FloatArray], ray_b: tuple[FloatArray, FloatArray]
) -> tuple[float, float, float] | None:
    """Midpoint of the shortest segment between two skew rays."""
    o1, d1 = ray_a
    o2, d2 = ray_b
    x1, y1, z1 = float(o1[0]), float(o1[1]), float(o1[2])
    x2, y2, z2 = float(o2[0]), float(o2[1]), float(o2[2])
    a1, b1, c1 = float(d1[0]), float(d1[1]), float(d1[2])
    a2, b2, c2 = float(d2[0]), float(d2[1]), float(d2[2])
    wx, wy, wz = x1 - x2, y1 - y2, z1 - z2
    a = a1 * a1 + b1 * b1 + c1 * c1
    b = a1 * a2 + b1 * b2 + c1 * c2
    c = a2 * a2 + b2 * b2 + c2 * c2
    d = a1 * wx + b1 * wy + c1 * wz
    e = a2 * wx + b2 * wy + c2 * wz
    denom = a * c - b * b
    if abs(denom) < 1e-12:
        return None
    s = (b * e - c * d) / denom
    t = (a * e - b * d) / denom
    # Require the closest points to lie in front of both sensors; negative
    # parameters indicate degenerate geometry (target behind a sensor).
    if s < 0.0 or t < 0.0:
        return None
    p1x, p1y, p1z = x1 + s * a1, y1 + s * b1, z1 + s * c1
    p2x, p2y, p2z = x2 + t * a2, y2 + t * b2, z2 + t * c2
    return (
        0.5 * (p1x + p2x),
        0.5 * (p1y + p2y),
        0.5 * (p1z + p2z),
    )


def ray_approach(
    ray_a: tuple[FloatArray, FloatArray],
    ray_b: tuple[FloatArray, FloatArray],
) -> tuple[float, float] | None:
    """(half_gap, along_on_a) at closest approach, or None.

    Returns None for parallel rays and for pairs whose closest approach lies
    behind either sensor — a real target is always in front of both.
    """
    o1, d1 = ray_a
    o2, d2 = ray_b
    wx, wy, wz = (
        float(o1[0]) - float(o2[0]),
        float(o1[1]) - float(o2[1]),
        float(o1[2]) - float(o2[2]),
    )
    a1, b1, c1 = float(d1[0]), float(d1[1]), float(d1[2])
    a2, b2, c2 = float(d2[0]), float(d2[1]), float(d2[2])
    a = a1 * a1 + b1 * b1 + c1 * c1
    b = a1 * a2 + b1 * b2 + c1 * c2
    c = a2 * a2 + b2 * b2 + c2 * c2
    d = a1 * wx + b1 * wy + c1 * wz
    e = a2 * wx + b2 * wy + c2 * wz
    denom = a * c - b * b
    if abs(denom) < 1e-12:
        return None
    s = (b * e - c * d) / denom
    t = (a * e - b * d) / denom
    if s <= 0.0 or t <= 0.0:
        return None
    p1x, p1y, p1z = float(o1[0]) + s * a1, float(o1[1]) + s * b1, float(o1[2]) + s * c1
    p2x, p2y, p2z = float(o2[0]) + t * a2, float(o2[1]) + t * b2, float(o2[2]) + t * c2
    gap = (
        (p1x - p2x) ** 2 + (p1y - p2y) ** 2 + (p1z - p2z) ** 2
    ) ** 0.5 * 0.5
    return gap, s


def _ray_gap_m(
    ray: tuple[FloatArray, FloatArray],
    point: tuple[float, float, float] | FloatArray,
) -> float:
    """Distance from ``point`` to ray ``ray`` (clamped at origin)."""
    origin, direction = ray
    px = point[0] - float(origin[0])
    py = point[1] - float(origin[1])
    pz = point[2] - float(origin[2])
    dx, dy, dz = float(direction[0]), float(direction[1]), float(direction[2])
    along = px * dx + py * dy + pz * dz
    if along < 0.0:
        return float((px * px + py * py + pz * pz) ** 0.5)
    cx, cy, cz = px - along * dx, py - along * dy, pz - along * dz
    return float((cx * cx + cy * cy + cz * cz) ** 0.5)


def _cluster_gap(
    cluster: list[int],
    rays: list[tuple[FloatArray, FloatArray]],
) -> float | None:
    """Worst member-ray residual (m) against the cluster's triangulated fix.

    Joint consistency score for a candidate cluster: how far the least
    agreeable ray sits from the common fix. ``None`` when the rays cannot
    triangulate (parallel or behind-sensor geometry).
    """
    tri = triangulate([rays[k] for k in cluster])
    if tri is None:
        return None
    pos = np.asarray(tri[0], dtype=np.float64)
    return max(_ray_gap_m(rays[k], pos) for k in cluster)


def _prune_inconsistent(
    cluster: list[int],
    rays: list[tuple[FloatArray, FloatArray]],
    gate_m: float,
) -> list[int]:
    """Drop members whose ray disagrees with the consensus fix.

    The seed (index 0) is never peeled by this loop: if all members agree but
    the seed alone misses the fix, the cluster collapses to the seed and the
    freed members are re-clustered downstream.
    """
    idxs = list(cluster)
    while len(idxs) >= 2:
        tri = triangulate([rays[k] for k in idxs])
        if tri is None:
            return idxs[:1]
        pos = np.asarray(tri[0], dtype=np.float64)
        gaps = [_ray_gap_m(rays[k], pos) for k in idxs]
        member_gaps = gaps[1:]
        worst = int(np.argmax(member_gaps))
        if member_gaps[worst] <= gate_m:
            return idxs if gaps[0] <= gate_m else idxs[:1]
        idxs.pop(worst + 1)
    return idxs


def consistent_subset(
    dets: list[Detection], *, residual_gate_m: float
) -> list[Detection]:
    """Largest subset of detections whose rays agree on one fix.

    Greedily drops the detection whose ray misses the joint triangulation
    by the most until every member lies within ``residual_gate_m`` — or
    until fewer than two members remain, in which case the pair with the
    smallest mutual gap is returned. Two rays always define a midpoint,
    so the check can only discriminate when three or more rays compete.
    """
    remaining = list(dets)
    while len({d.sensor_id for d in remaining}) > 2:
        tri = triangulate([ray_from_detection(d) for d in remaining])
        if tri is None:
            break
        fix, _std = tri
        fix_pos = np.asarray(fix, dtype=np.float64)
        worst: Detection | None = None
        worst_gap = 0.0
        for det in remaining:
            origin, direction = ray_from_detection(det)
            rel = fix_pos - origin
            closest = origin + direction * max(float(np.dot(rel, direction)), 0.0)
            gap = float(np.linalg.norm(fix_pos - closest))
            if gap > worst_gap:
                worst_gap = gap
                worst = det
        if worst is None or worst_gap <= residual_gate_m:
            break
        remaining.remove(worst)
    return remaining



def _range_fix(dets: list[Detection]) -> tuple[tuple[float, float, float], float]:
    """Position fix from the lowest-noise ranged detection in ``dets``.

    A slant-range measurement plus the detection's own bearing ray is a
    complete 3-D fix — no second sensor required. The std folds in range
    noise, the along-ray lever arm of bearing noise, and a floor for
    unmodeled error.
    """
    best = min(dets, key=lambda d: d.range_std_m)
    assert best.range_m is not None
    origin, direction = ray_from_detection(best)
    point = origin + direction * best.range_m
    bearing_m = best.range_m * best.bearing_std_rad * 2.0
    std = max(3.0 * best.range_std_m, bearing_m, 10.0)
    return (
        (float(point[0]), float(point[1]), float(point[2])),
        std,
    )


def _obs_from_cluster(
    cluster: list[int],
    detections: list[Detection],
    rays: list[tuple[FloatArray, FloatArray]],
    position_gate_m: float,
    pairing_ambiguous: bool,
) -> Observation:
    dets = [detections[k] for k in cluster]
    optical = [d for d in dets if d.sensor_kind is SensorKind.OPTICAL]
    rf = [d for d in dets if d.sensor_kind is SensorKind.RF]
    primary = optical[0] if optical else dets[0]
    ranged = [d for d in dets if d.range_m is not None]
    position: tuple[float, float, float] | None = None
    position_std = 1e6
    if len(dets) >= 2:
        tri = triangulate([rays[k] for k in cluster])
        if tri is not None:
            position, position_std = tri
            if pairing_ambiguous and len(dets) <= 2:
                # Two-ray fixes cannot reveal a wrong sensor pairing, and a
                # competing ray was nearly as consistent — emit the bearing
                # observation only rather than a likely-wrong position fix.
                # A ranged member is exempt: its own ray+range is an
                # unambiguous fix regardless of which target the other ray
                # belongs to.
                if ranged:
                    position, position_std = _range_fix(ranged)
                else:
                    position = None
            elif len(dets) == 2:
                # Residual pairing ambiguity is bounded by the cluster gate,
                # so the std floor must reflect that rather than just the
                # geometric spread of the two rays. A ranged member
                # measurement constrains the along-ray coordinate, so it
                # can tighten — never loosen — that floor.
                if ranged:
                    _, range_std = _range_fix(ranged)
                    floor = min(position_gate_m, range_std)
                else:
                    floor = position_gate_m
                position_std = max(position_std, floor)
        elif ranged:
            # Bearings could not triangulate (near-parallel rays) but a
            # range measurement still localizes the target on its ray.
            position, position_std = _range_fix(ranged)
    elif ranged:
        # Single ranged detection: bearing + slant range is already a
        # complete fix. Singleton clusters reach here for every residual
        # detection, so this is what lets one range-capable sensor seed.
        position, position_std = _range_fix(ranged)
    return Observation(
        timestamp=primary.timestamp,
        position=position,
        position_std=position_std,
        bearing=(primary.azimuth, primary.elevation),
        sensor_position=primary.sensor_position,
        rf_corroborated=bool(rf),
        class_score=(
            float(np.mean([d.classifier_score for d in optical])) if optical else 0.0
        ),
        detection_count=len(dets),
        optical_count=len(optical),
        rf_count=len(rf),
        detections=dets,
    )


def cluster_detections(
    detections: list[Detection],
    *,
    position_gate_m: float = 60.0,
    pair_gate_m: float = 75.0,
) -> list[Observation]:
    """Cluster same-tick detections into candidate observations.

    Each detection seeds or joins at most one cluster, and a cluster holds at
    most one detection per sensor. Optical detections seed first (they carry
    the classifier score); unpaired RF rays then cluster across RF sensors so
    optical-missed contacts still triangulate. Every cluster is validated by
    residual consistency against its own triangulated fix.
    """
    rays = [ray_from_detection(d) for d in detections]
    by_sensor: dict[str, list[int]] = {}
    for i, d in enumerate(detections):
        by_sensor.setdefault(d.sensor_id, []).append(i)
    kind_of = {
        sid: detections[idxs[0]].sensor_kind for sid, idxs in by_sensor.items()
    }
    optical_sids = [s for s in by_sensor if kind_of[s] is SensorKind.OPTICAL]
    rf_sids = [s for s in by_sensor if kind_of[s] is SensorKind.RF]

    used: set[int] = set()
    observations: list[Observation] = []

    def _grow(
        seed: int, candidate_sids: list[str], pair_gate_m: float
    ) -> tuple[list[int], bool]:
        """Grow a cluster; also report whether any member pick was ambiguous.

        A pick is ambiguous when a second unused ray from the same sensor was
        nearly as consistent with the seed as the chosen one — the cluster
        cannot prove which target the ray belongs to.
        """
        cluster = [seed]
        used.add(seed)
        ambiguous = False
        for sid in candidate_sids:
            gaps: list[tuple[float, int]] = []
            for j in by_sensor[sid]:
                if j in used:
                    continue
                m = ray_approach(rays[seed], rays[j])
                if m is None:
                    continue
                gap, along = m
                if along <= _MAX_FIX_RANGE_M and gap < pair_gate_m:
                    gaps.append((gap, j))
            if not gaps:
                continue
            gaps.sort()
            best_gap, best_j = gaps[0]
            cluster.append(best_j)
            used.add(best_j)
            if len(gaps) > 1:
                second_gap = gaps[1][0]
                if second_gap < max(best_gap * 1.5, best_gap + 20.0):
                    ambiguous = True
        pruned = _prune_inconsistent(cluster, rays, position_gate_m)
        for dropped in set(cluster) - set(pruned):
            used.discard(dropped)
        return pruned, ambiguous

    for sid in optical_sids:
        for i in by_sensor[sid]:
            if i in used:
                continue
            others = [s for s in optical_sids if s != sid]
            cluster, ambiguous = _grow(i, rf_sids + others, pair_gate_m)
            observations.append(
                _obs_from_cluster(
                    cluster, detections, rays, position_gate_m, ambiguous
                )
            )

    for sid in rf_sids:
        for i in by_sensor[sid]:
            if i in used:
                continue
            others = [s for s in rf_sids if s != sid]
            cluster, ambiguous = _grow(i, others, pair_gate_m)
            observations.append(
                _obs_from_cluster(
                    cluster, detections, rays, position_gate_m, ambiguous
                )
            )

    return observations


def fuse_detections(detections: list[Detection]) -> Observation:
    """Build a single observation from detections already assigned to one target.

    Used by the track-first fusion path: correspondence is decided by track
    association upstream, so no clustering gate or pairing-ambiguity penalty
    applies — the std floor only reflects triangulation geometry.
    """
    if not detections:
        raise ValueError("fuse_detections requires at least one detection")
    rays = [ray_from_detection(d) for d in detections]
    obs = _obs_from_cluster(
        list(range(len(detections))),
        detections,
        rays,
        position_gate_m=0.0,
        pairing_ambiguous=False,
    )
    # _obs_from_cluster floors 2-ray std at position_gate_m; with gate 0 the
    # floor is the triangulation's own geometric estimate.
    return obs


__all__ = [
    "bearing_ray",
    "cluster_detections",
    "fuse_detections",
    "ray_from_detection",
    "triangulate",
]
