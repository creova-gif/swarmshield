"""Security invariants (SECURITY.md): secrets hygiene + strict schemas."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest
from pydantic import ValidationError

from swarmshield.models import (
    Detection,
    Observation,
    SensorKind,
    TargetClass,
    Track,
    TrackStatus,
)

ROOT = Path(__file__).resolve().parent.parent

# Secret-shaped patterns; kept conservative to avoid false positives on
# legitimate constants (all matches require explicit credential context).
SECRET_PATTERNS = [
    re.compile(r"(?i)(api[_-]?key|secret|password|token)\s*[:=]\s*['\"][^'\"]{8,}"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"AKIA[0-9A-Z]{16}"),  # AWS access key id
    re.compile(r"sk-[a-zA-Z0-9]{20,}"),  # OpenAI-style key
    re.compile(r"ghp_[a-zA-Z0-9]{20,}"),  # GitHub PAT
    re.compile(r"xox[baprs]-[a-zA-Z0-9-]{10,}"),  # Slack token
]


def _tracked_files() -> list[Path]:
    """Files tracked by this repo's own .git (not the parent Documents repo)."""
    if (ROOT / ".git").exists():
        out = subprocess.run(
            ["git", "-C", str(ROOT), "ls-files"],
            capture_output=True,
            text=True,
            check=True,
        )
        return [ROOT / f for f in out.stdout.splitlines() if f]
    return [p for p in ROOT.rglob("*") if p.is_file() and ".venv" not in p.parts]


def test_no_secrets_in_tracked_files() -> None:
    """SECURITY.md: zero hardcoded credentials in source control."""
    hits: list[str] = []
    for path in _tracked_files():
        if path.suffix in {".pyc", ".png", ".jpg", ".pdf"} or not path.is_file():
            continue
        try:
            text = path.read_text(errors="ignore")
        except OSError:
            continue
        for pattern in SECRET_PATTERNS:
            for match in pattern.finditer(text):
                # Allow self-referential hits: this test file legitimately
                # contains the patterns it scans for.
                if path.name == "test_security.py":
                    continue
                hits.append(f"{path}:{match.group(0)[:40]}")
    assert hits == []


def _detection() -> Detection:
    return Detection(
        sensor_id="opt-1",
        sensor_kind=SensorKind.OPTICAL,
        timestamp=0.0,
        sensor_position=(0.0, 0.0, 10.0),
        azimuth=0.1,
        elevation=0.2,
    )


def test_untrusted_models_reject_extra_fields() -> None:
    """Every external input is untrusted: unknown fields must not pass."""
    with pytest.raises(ValidationError):
        Detection(**{**_detection().model_dump(), "injected": 1})
    with pytest.raises(ValidationError):
        Observation(timestamp=0.0, injected=True)  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        Track(
            track_id=1,
            status=TrackStatus.TENTATIVE,
            classification=TargetClass.DRONE,
            class_score=0.5,
            position=(0.0, 0.0, 0.0),
            velocity=(0.0, 0.0, 0.0),
            position_std=5.0,
            hits=1,
            misses=0,
            rf_evidence=0.5,
            optical_evidence=0.5,
            last_update=0.0,
            injected="x",  # type: ignore[call-arg]
        )


def test_detection_field_bounds() -> None:
    """Schema bounds on untrusted fields are enforced, not advisory."""
    with pytest.raises(ValidationError):
        Detection(**{**_detection().model_dump(), "azimuth": 4.0})
    with pytest.raises(ValidationError):
        Detection(**{**_detection().model_dump(), "classifier_score": 1.5})
    with pytest.raises(ValidationError):
        Detection(**{**_detection().model_dump(), "bearing_std_rad": 0.0})
