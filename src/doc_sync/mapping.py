"""Strict loader for the version-controlled, JSON-compatible YAML mapping."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class MappingError(ValueError):
    """Raised when source-to-document relationships are absent or ambiguous."""


@dataclass(frozen=True)
class SyncMap:
    relationships: dict[str, tuple[str, ...]]
    outputs: frozenset[str]
    ignored_prefixes: tuple[str, ...]

    @classmethod
    def load(cls, path: str | Path) -> "SyncMap":
        try:
            raw = Path(path).read_text(encoding="utf-8")
            data = json.loads(raw, object_pairs_hook=_unique_object)
        except (OSError, UnicodeError, json.JSONDecodeError, MappingError) as exc:
            raise MappingError(f"Unable to load synchronization map: {exc}") from exc
        if not isinstance(data, dict) or set(data) != {
            "schema_version", "ignored_prefixes", "outputs", "relationships"
        }:
            raise MappingError("Mapping must contain exactly the supported top-level fields")
        if data["schema_version"] != 1:
            raise MappingError("Unsupported mapping schema version")
        outputs = _paths(data["outputs"], "outputs")
        ignored = data["ignored_prefixes"]
        if not isinstance(ignored, list) or not all(
            isinstance(item, str) and item.endswith("/") and _safe_path(item[:-1])
            for item in ignored
        ):
            raise MappingError("ignored_prefixes must contain safe directory prefixes")
        relationships_raw = data["relationships"]
        if not isinstance(relationships_raw, list):
            raise MappingError("relationships must be a list")
        relationships: dict[str, tuple[str, ...]] = {}
        for relation in relationships_raw:
            if not isinstance(relation, dict) or set(relation) != {"source", "outputs"}:
                raise MappingError("Each relationship must contain source and outputs")
            source = _path(relation["source"], "source")
            destinations = _paths(relation["outputs"], f"outputs for {source}")
            if source in relationships:
                raise MappingError(f"Ambiguous duplicate source mapping: {source}")
            if source in outputs:
                # Output documents may also be inputs to later approved documents.
                pass
            if not set(destinations).issubset(outputs):
                raise MappingError(f"Relationship for {source} names an undeclared output")
            relationships[source] = tuple(destinations)
        if not relationships:
            raise MappingError("At least one explicit relationship is required")
        return cls(relationships, frozenset(outputs), tuple(ignored))

    def targets_for(self, source: str) -> tuple[str, ...] | None:
        normalized = _path(source, "source")
        return self.relationships.get(normalized)

    def is_ignored(self, path: str) -> bool:
        normalized = _path(path, "changed path")
        return any(normalized.startswith(prefix) for prefix in self.ignored_prefixes)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise MappingError(f"Duplicate mapping field: {key}")
        result[key] = value
    return result


def _safe_path(value: str) -> bool:
    return (
        bool(value)
        and re.fullmatch(r"[A-Za-z0-9._/-]+", value) is not None
        and not value.startswith("/")
        and all(part not in {"", ".", ".."} for part in value.split("/"))
    )


def _path(value: Any, label: str) -> str:
    if not isinstance(value, str) or not _safe_path(value):
        raise MappingError(f"Invalid {label} path")
    return value


def _paths(value: Any, label: str) -> list[str]:
    if not isinstance(value, list) or not value:
        raise MappingError(f"{label} must be a non-empty list")
    paths = [_path(item, label) for item in value]
    if len(set(paths)) != len(paths):
        raise MappingError(f"Duplicate path in {label}")
    return paths
