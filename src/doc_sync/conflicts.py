"""Fail-closed source/base checks and Jira source-marker deduplication."""

from __future__ import annotations

import re
from typing import Protocol

from .http import ConflictError

_SHA = re.compile(r"^[0-9a-f]{40}$")


class JiraCommentStore(Protocol):
    def list_progress_comments(self): ...

    def append_progress_comment(self, source_revision: str, progress: str) -> str: ...


def assert_publish_revision(
    *,
    approved_revision: str,
    event_revision: str,
    branch: str,
    expected_base_revision: str,
    actual_base_revision: str,
) -> None:
    if not all(
        _SHA.fullmatch(value)
        for value in (approved_revision, event_revision, expected_base_revision, actual_base_revision)
    ):
        raise ConflictError("Publishing requires full source and base revisions")
    if branch != "main":
        raise ConflictError("Publishing is restricted to protected main")
    if approved_revision != event_revision:
        raise ConflictError("Approved source revision differs from publishing event")
    if expected_base_revision != actual_base_revision:
        raise ConflictError("Publishing base revision is stale")


def assert_github_file_current(expected_sha: str, actual_sha: str) -> None:
    if not _SHA.fullmatch(expected_sha) or not _SHA.fullmatch(actual_sha):
        raise ConflictError("GitHub file version is missing or invalid")
    if expected_sha != actual_sha:
        raise ConflictError("GitHub Markdown changed since proposal")


def assert_confluence_page_current(expected_version: int, actual_version: int) -> None:
    if expected_version < 1 or actual_version < 1 or expected_version != actual_version:
        raise ConflictError("Confluence page version changed since proposal")


def ensure_jira_comment_once(
    adapter: JiraCommentStore, source_revision: str, progress: str
) -> bool:
    """Append once; workflow-level serialization is required to close concurrent races."""
    if not _SHA.fullmatch(source_revision):
        raise ConflictError("Jira deduplication requires a full source revision")
    marker = f"doc-sync-source:{source_revision}"
    if any(marker in comment.text for comment in adapter.list_progress_comments()):
        return False
    adapter.append_progress_comment(source_revision, progress)
    return True
