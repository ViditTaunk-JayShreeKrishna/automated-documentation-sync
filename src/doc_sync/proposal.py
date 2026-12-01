"""Deterministic, review-only proposal rendering with source traceability."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .impact import Impact

_COMMIT_SHA = re.compile(r"^[0-9a-f]{40}$")
_REVIEWED_PATH = re.compile(r"^[A-Za-z0-9._/-]+$")


class ProposalError(ValueError):
    """Raised when a proposal cannot be built without guessing."""


@dataclass(frozen=True)
class Proposal:
    source_revision: str
    changed_inputs: tuple[str, ...]
    changed_outputs: tuple[str, ...]
    affected_outputs: tuple[str, ...]

    def render_markdown(self) -> str:
        lines = [
            "# Documentation synchronization proposal",
            "",
            f"- Source revision: `{self.source_revision}`",
            "- Status: **Draft — Project Owner review required**",
            "- Publishing: **Not authorized by this proposal**",
            "",
            "## Changed inputs",
        ]
        lines.extend(f"- `{path}`" for path in self.changed_inputs)
        if not self.changed_inputs:
            lines.append("- None")
        lines.extend(("", "## Changed documentation outputs"))
        lines.extend(f"- `{path}`" for path in self.changed_outputs)
        if not self.changed_outputs:
            lines.append("- None")
        lines.extend(
            (
                "",
                "## Affected documentation for review",
            )
        )
        lines.extend(f"- `{path}`" for path in self.affected_outputs)
        lines.extend(
            (
                "",
                "No document content is synthesized. Review the referenced source "
                "and prepare any required edits explicitly; unresolved relationships "
                "must be sent for human review.",
                "",
            )
        )
        return "\n".join(lines)


def build_proposal(source_revision: str, impact: Impact) -> Proposal:
    if not isinstance(source_revision, str) or not _COMMIT_SHA.fullmatch(source_revision):
        raise ProposalError("Source revision must be a full lowercase Git commit SHA")
    if not impact.affected_outputs:
        raise ProposalError("No mapped documentation outputs; no proposal can be generated")
    collections = (
        impact.changed_inputs,
        impact.changed_outputs,
        impact.affected_outputs,
    )
    if any(
        not isinstance(path, str)
        or not _REVIEWED_PATH.fullmatch(path)
        or ".." in path.split("/")
        for collection in collections
        for path in collection
    ):
        raise ProposalError("Impact contains an invalid document path")
    if any(len(set(collection)) != len(collection) for collection in collections):
        raise ProposalError("Impact paths must be unique")
    changed_outputs = tuple(sorted(impact.changed_outputs))
    affected_outputs = tuple(sorted(impact.affected_outputs))
    if not set(changed_outputs).issubset(affected_outputs):
        raise ProposalError("Changed outputs must be included among affected outputs")
    return Proposal(
        source_revision,
        tuple(sorted(impact.changed_inputs)),
        changed_outputs,
        affected_outputs,
    )
