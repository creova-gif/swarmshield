"""``swarmshield`` command-line interface.

Subcommands:

- ``bench``   — run the fusion pipeline in simulation, print and persist a report.
- ``record``  — record a simulation stream to a ``swarmshield-fixture/1`` JSON file.
- ``replay``  — score a pipeline on a recorded fixture (report tier comes from
  the fixture and cannot be overridden).
- ``verify``  — verify a hash-chained track-history audit log.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from pathlib import Path

from swarmshield.audit import verify_log
from swarmshield.eval.benchmark import BenchmarkReport, run_benchmark, write_report
from swarmshield.eval.replay import (
    load_fixture,
    record_frames,
    run_fixture,
    write_fixture,
)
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
