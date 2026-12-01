"""Per-destination write and read-back report models."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass

_SHA = re.compile(r"^[0-9a-f]{40}$")
_TARGETS = {"github", "jira", "confluence"}


@dataclass(frozen=True)
class DestinationResult:
    destination: str
    write_status: str
    verification_status: str
    detail: str = ""

    def __post_init__(self) -> None:
        if self.destination not in _TARGETS:
            raise ValueError("Unknown synchronization destination")
        if self.write_status not in {"not_started", "succeeded", "failed"}:
            raise ValueError("Invalid destination write status")
        if self.verification_status not in {"not_started", "verified", "failed"}:
            raise ValueError("Invalid destination verification status")


@dataclass(frozen=True)
class SyncReport:
    source_revision: str
    destinations: tuple[DestinationResult, ...]

    def __post_init__(self) -> None:
        if not _SHA.fullmatch(self.source_revision):
            raise ValueError("Report requires a full source revision")
        names = [result.destination for result in self.destinations]
        if len(names) != len(set(names)):
            raise ValueError("Report contains duplicate destination results")

    @property
    def success(self) -> bool:
        return {result.destination for result in self.destinations} == _TARGETS and all(
            result.write_status == "succeeded"
            and result.verification_status == "verified"
            for result in self.destinations
        )

    @property
    def requires_intervention(self) -> bool:
        return not self.success

    def to_json(self) -> str:
        payload = {
            "source_revision": self.source_revision,
            "status": "verified_success" if self.success else "partial_or_failed",
            "requires_intervention": self.requires_intervention,
            "destinations": [asdict(item) for item in self.destinations],
        }
        return json.dumps(payload, sort_keys=True, indent=2)
