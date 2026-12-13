#!/usr/bin/env python3
"""Record a World detection stream into an evals fixture.

Lab/pilot rigs will later produce the same format from real captures; this
recorder proves the replay path end-to-end on synthetic data (and stays
honestly tagged ``synthetic`` — recording does not upgrade the tier).

Usage::

    PYTHONPATH=src python evals/record.py \\
        --n-drones 20 --n-birds 10 --dropout 0.2 --seed 0 --ticks 200 \\
        --out evals/fixtures/baseline-seed0-200t.json
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from swarmshield.eval.replay import record_frames, write_fixture
from swarmshield.sim.world import World


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-drones", type=int, default=20)
    parser.add_argument("--n-birds", type=int, default=10)
    parser.add_argument("--dropout", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--ticks", type=int, default=200)
    parser.add_argument("--dt", type=float, default=0.1)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    provenance = (
        f"world.py n_drones={args.n_drones} n_birds={args.n_birds} "
        f"dropout={args.dropout} seed={args.seed} ticks={args.ticks} "
        f"recorded {time.strftime('%Y-%m-%d')}"
    )
    world = World(
        n_drones=args.n_drones,
        n_birds=args.n_birds,
        seed=args.seed,
        dt=args.dt,
        dropout=args.dropout,
    )
    fixture = record_frames(world, args.ticks, provenance=provenance)
    path = write_fixture(fixture, args.out)
    print(f"wrote {path} ({args.ticks} ticks, tier=synthetic)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
