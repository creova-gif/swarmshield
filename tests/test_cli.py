"""CLI smoke tests: emit -> stream end-to-end over localhost UDP."""

import socket
import threading

import pytest

from swarmshield.cli import main


def _free_port() -> int:
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    probe.bind(("127.0.0.1", 0))
    port = int(probe.getsockname()[1])
    probe.close()
    return port


def test_emit_stream_round_trip(capsys: pytest.CaptureFixture[str]) -> None:
    port = _free_port()
    emitter_done = threading.Event()

    def emit() -> None:
        assert (
            main(
                [
                    "emit",
                    "--ticks",
                    "15",
                    "--dt",
                    "0.01",
                    "--drones",
                    "4",
                    "--birds",
                    "1",
                    "--seed",
                    "7",
                    "--port",
                    str(port),
                ]
            )
            == 0
        )
        emitter_done.set()

    t = threading.Thread(target=emit, daemon=True)
    t.start()
    rc = main(["stream", "--port", str(port), "--ticks", "15", "--dt", "0.01"])
    t.join(timeout=10)
    assert emitter_done.is_set()
    assert rc == 0
    out = capsys.readouterr().out
    assert "tick" in out and "tracks" in out
