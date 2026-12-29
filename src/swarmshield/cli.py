"""``swarmshield`` command-line interface.

Subcommands:

- ``bench``   — run the fusion pipeline in simulation, print and persist a report.
- ``record``  — record a simulation stream to a ``swarmshield-fixture/1`` JSON file.
- ``replay``  — score a pipeline on a recorded fixture (report tier comes from
  the fixture and cannot be overridden).
- ``stream``  — run the pipeline live on a UDP detection feed.
- ``emit``    — stream simulated detections over UDP (feed for ``stream``).
- ``verify``  — verify a hash-chained track-history audit log.
"""

from __future__ import annotations

import argparse
import sys
import time
from collections.abc import Callable
from pathlib import Path

from swarmshield.audit import TrackAuditLog, verify_log
from swarmshield.drivers import UdpDetectionEmitter, UdpDetectionSource
from swarmshield.eval.benchmark import BenchmarkReport, run_benchmark, write_report
from swarmshield.eval.replay import (
    load_fixture,
    record_frames,
    run_fixture,
    write_fixture,
)
from swarmshield.fusion.pipeline import FusionPipeline
from swarmshield.models import TrackStatus
from swarmshield.sim.world import World


def _add_world_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--ticks", type=int, default=1000)
    p.add_argument("--drones", type=int, default=20, dest="n_drones")
    p.add_argument("--birds", type=int, default=10, dest="n_birds")
    p.add_argument("--dropout", type=float, default=0.2)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--dt", type=float, default=0.1)
    p.add_argument(
        "--range-noise-m",
        type=float,
        default=None,
        help="1-sigma slant-range noise (m) emitted by RF sensors; "
        "unset = bearing-only",
    )


def _print_report(report: BenchmarkReport) -> None:
    print(f"ticks             {report.ticks}")
    print(f"tier              {report.tier}")
    print(f"rmse_m            {report.rmse_m:.1f}")
    print(f"mota              {report.mota:.3f}")
    print(f"bird_track_rate   {report.bird_track_rate:.3f}")
    print(f"loop_ms mean/p95  {report.loop_time_ms_mean:.1f} / {report.loop_time_ms_p95:.1f}")
    for k, v in sorted(report.components.items()):
        print(f"  {k:<15} {v:g}")


def _bench(args: argparse.Namespace) -> int:
    report = run_benchmark(
        ticks=args.ticks,
        n_drones=args.n_drones,
        n_birds=args.n_birds,
        dropout=args.dropout,
        seed=args.seed,
        dt=args.dt,
        tier=args.tier,
        rf_range_noise_m=args.range_noise_m,
        audit_path=Path(args.audit) if args.audit else None,
    )
    _print_report(report)
    if args.out:
        path = write_report(report, Path(args.out))
        print(f"report            {path}")
    if args.audit:
        print(f"audit             {args.audit} ({verify_log(Path(args.audit))} records, chain ok)")
    return 0


def _record(args: argparse.Namespace) -> int:
    world = World(
        n_drones=args.n_drones,
        n_birds=args.n_birds,
        seed=args.seed,
        dt=args.dt,
        dropout=args.dropout,
        rf_range_noise_m=args.range_noise_m,
    )
    fixture = record_frames(world, args.ticks, tier=args.tier, provenance=args.provenance)
    path = write_fixture(fixture, Path(args.out))
    print(f"fixture           {path} ({args.ticks} ticks, tier={args.tier})")
    return 0


def _replay(args: argparse.Namespace) -> int:
    fixture = load_fixture(Path(args.fixture))
    report = run_fixture(fixture)
    _print_report(report)
    if args.out:
        path = write_report(report, Path(args.out))
        print(f"report            {path}")
    return 0


def _verify(args: argparse.Namespace) -> int:
    n = verify_log(Path(args.audit))
    print(f"chain ok: {n} records verified")
    return 0


def _stream(args: argparse.Namespace) -> int:
    pipeline = FusionPipeline(dt=args.dt)
    audit = TrackAuditLog(Path(args.audit)) if args.audit else None
    ticks = 0
    try:
        with UdpDetectionSource(
            args.host, args.port, timeout_s=max(2.0 * args.dt, 0.2)
        ) as src:
            while args.ticks <= 0 or ticks < args.ticks:
                detections = src.poll()
                start = time.process_time()
                tracks = pipeline.process(detections)
                loop_ms = (time.process_time() - start) * 1000.0
                if audit is not None:
                    audit.observe(ticks, tracks)
                n_confirmed = sum(
                    1 for t in tracks if t.status is TrackStatus.CONFIRMED
                )
                print(
                    f"tick {ticks:>6} | dets {len(detections):>3} | "
                    f"tracks {len(tracks):>3} ({n_confirmed} confirmed) | "
                    f"loop {loop_ms:.1f}ms",
                    flush=True,
                )
                ticks += 1
    except KeyboardInterrupt:
        print("\ninterrupted", file=sys.stderr)
    finally:
        if audit is not None:
            audit.close()
    if args.audit:
        print(f"audit             {args.audit} ({verify_log(Path(args.audit))} records, chain ok)")
    return 0


def _emit(args: argparse.Namespace) -> int:
    world = World(
        n_drones=args.n_drones,
        n_birds=args.n_birds,
        seed=args.seed,
        dt=args.dt,
        dropout=args.dropout,
        rf_range_noise_m=args.range_noise_m,
    )
    sent = 0
    try:
        with UdpDetectionEmitter(args.host, args.port) as tx:
            while args.ticks <= 0 or sent < args.ticks:
                _t, detections, _truth = world.step()
                tx.send(detections)
                sent += 1
                time.sleep(args.dt)
    except KeyboardInterrupt:
        print("\ninterrupted", file=sys.stderr)
    print(f"emitted {sent} ticks to {args.host}:{args.port}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="swarmshield",
        description="Multi-sensor airspace & counter-drone fusion.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("bench", help="run the pipeline in simulation and score it")
    _add_world_args(p)
    p.add_argument("--tier", default="synthetic")
    p.add_argument("--out", default="benchmarks", help="report output dir ('' to skip)")
    p.add_argument("--audit", default="", help="write hash-chained audit log to this path")
    p.set_defaults(fn=_bench)

    p = sub.add_parser("record", help="record a simulation stream to a fixture file")
    _add_world_args(p)
    p.add_argument("--tier", default="synthetic")
    p.add_argument("--provenance", default="")
    p.add_argument("--out", required=True, help="fixture output path (.json)")
    p.set_defaults(fn=_record)

    p = sub.add_parser("replay", help="score the pipeline on a recorded fixture")
    p.add_argument("fixture", help="path to a swarmshield-fixture/1 JSON file")
    p.add_argument("--out", default="", help="report output dir ('' to skip)")
    p.set_defaults(fn=_replay)

    p = sub.add_parser("stream", help="run the pipeline live on a UDP detection feed")
    p.add_argument("--host", default="0.0.0.0", help="UDP bind address")
    p.add_argument("--port", type=int, default=9760)
    p.add_argument("--ticks", type=int, default=0, help="0 = run until Ctrl-C")
    p.add_argument("--dt", type=float, default=0.1)
    p.add_argument("--audit", default="", help="write hash-chained audit log to this path")
    p.set_defaults(fn=_stream)

    p = sub.add_parser("emit", help="stream simulated detections over UDP")
    _add_world_args(p)
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=9760)
    p.set_defaults(fn=_emit)

    p = sub.add_parser("verify", help="verify a hash-chained audit log")
    p.add_argument("audit", help="path to an audit .jsonl file")
    p.set_defaults(fn=_verify)

    args = parser.parse_args(argv)
    fn: Callable[[argparse.Namespace], int] = args.fn
    try:
        return fn(args)
    except (ValueError, FileNotFoundError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
