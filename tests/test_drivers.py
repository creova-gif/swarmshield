"""Driver-boundary tests: JSONL detection source round-trip."""

import json
from pathlib import Path

from swarmshield.drivers import (
    JsonlDetectionSource,
    UdpDetectionEmitter,
    UdpDetectionSource,
    dump_detection_ticks,
)
from swarmshield.drivers.base import DetectionSource
from swarmshield.models import Detection, SensorKind
from swarmshield.sim.world import World


def _det(sensor_id: str = "rf-1", az: float = 0.3) -> Detection:
    return Detection(
        sensor_id=sensor_id,
        sensor_kind=SensorKind.RF,
        timestamp=0.0,
        sensor_position=(1.0, 2.0, 3.0),
        azimuth=az,
        elevation=0.1,
        bearing_std_rad=0.02,
    )


def test_jsonl_source_replays_ticks(tmp_path: Path) -> None:
    path = tmp_path / "dets.jsonl"
    path.write_text(
        json.dumps([_det().model_dump(mode="json")]) + "\n"
        + "[]\n"
        + json.dumps([_det("opt-1", -0.2).model_dump(mode="json")]) + "\n"
    )
    src: DetectionSource = JsonlDetectionSource(path)
    first = src.poll()
    assert len(first) == 1 and first[0].sensor_id == "rf-1"
    assert src.poll() == []  # empty tick is legal dropout
    third = src.poll()
    assert len(third) == 1 and third[0].sensor_kind is SensorKind.RF
    assert src.poll() == []  # EOF


def test_jsonl_source_rejects_malformed(tmp_path: Path) -> None:
    path = tmp_path / "bad.jsonl"
    path.write_text('{"not": "a list"}\n')
    src = JsonlDetectionSource(path)
    try:
        src.poll()
    except ValueError as e:
        assert "line 1" in str(e)
    else:  # pragma: no cover
        raise AssertionError("expected ValueError")


def test_dump_detection_ticks_round_trip(tmp_path: Path) -> None:
    world = World(n_drones=2, n_birds=1, seed=3, dropout=0.0)
    path = tmp_path / "stream.jsonl"
    n = dump_detection_ticks(world, 20, path)
    assert n == 20
    src = JsonlDetectionSource(path)
    total = 0
    for _ in range(n):
        total += len(src.poll())
    assert total > 0
    assert src.poll() == []  # EOF


def test_udp_source_round_trip(tmp_path: Path) -> None:
    import socket

    # find a free port by binding then releasing
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()

    with (
        UdpDetectionSource("127.0.0.1", port, timeout_s=2.0) as src,
        UdpDetectionEmitter("127.0.0.1", port) as tx,
    ):
        tx.send([_det("rf-1", 0.3)])
        tx.send([_det("opt-1", -0.2), _det("rf-2", 0.9)])
        tick = src.poll()
    assert len(tick) == 3
    assert {d.sensor_id for d in tick} == {"rf-1", "opt-1", "rf-2"}


def test_udp_source_timeout_returns_empty() -> None:
    import socket

    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()

    with UdpDetectionSource("127.0.0.1", port, timeout_s=0.1) as src:
        assert src.poll() == []  # quiet period = dropout, not error


def test_udp_source_rejects_malformed_datagram() -> None:
    import socket

    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()

    with UdpDetectionSource("127.0.0.1", port, timeout_s=2.0) as src:
        tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            tx.sendto(b"not json", ("127.0.0.1", port))
            try:
                src.poll()
            except ValueError as e:
                assert "invalid" in str(e)
            else:  # pragma: no cover
                raise AssertionError("expected ValueError")
        finally:
            tx.close()
