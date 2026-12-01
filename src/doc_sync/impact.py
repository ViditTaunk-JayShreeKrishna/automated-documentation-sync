"""Classify changed inputs and documentation outputs using only reviewed mappings."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .mapping import MappingError, SyncMap


@dataclass(frozen=True)
class Impact:
    changed_inputs: tuple[str, ...]
    changed_outputs: tuple[str, ...]
    affected_outputs: tuple[str, ...]
    ignored_inputs: tuple[str, ...]


def analyze_changes(changed_paths: Iterable[str], mapping: SyncMap) -> Impact:
    changed = tuple(dict.fromkeys(changed_paths))
    inputs: list[str] = []
    outputs: list[str] = []
    ignored: list[str] = []
    affected: set[str] = set()
    for path in changed:
        targets = mapping.targets_for(path)
        if path in mapping.outputs:
            outputs.append(path)
            affected.add(path)
            if targets is not None:
                affected.update(targets)
        elif targets is not None:
            inputs.append(path)
            affected.update(targets)
        elif mapping.is_ignored(path):
            ignored.append(path)
        else:
            raise MappingError(f"Unmapped changed path requires human review: {path}")
    return Impact(
        tuple(inputs),
        tuple(outputs),
        tuple(sorted(affected)),
        tuple(ignored),
    )
