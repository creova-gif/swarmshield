"""Protocol for upstream detection sources."""

from __future__ import annotations

from typing import Protocol

from swarmshield.models import Detection


class DetectionSource(Protocol):
    """Produces one tick of detections per ``poll``.

    Implementations may be live sensor adapters (RF DF arrays, optical
    trackers, radar), file/stream replay, or the synthetic ``World``.
    ``poll`` returns an empty list when the source has no data for the
    tick — dropout is a first-class input, not an error.
    """

    def poll(self) -> list[Detection]: ...
