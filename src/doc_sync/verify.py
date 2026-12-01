"""Independent destination read-back and success gating."""

from __future__ import annotations

from dataclasses import dataclass

from .adapters.confluence import ConfluenceAdapter
from .adapters.github import GitHubAdapter
from .adapters.jira import JiraAdapter
from .report import DestinationResult, SyncReport
from .retry import RetryPolicy


@dataclass(frozen=True)
class ExpectedGitHubFile:
    path: str
    content: str
    sha: str


@dataclass(frozen=True)
class ExpectedSync:
    source_revision: str
    github_files: tuple[ExpectedGitHubFile, ...]
    jira_progress: str
    confluence_content: str
    confluence_version: int
    confluence_version_message: str | None = None


def verify_destinations(
    github: GitHubAdapter,
    jira: JiraAdapter,
    confluence: ConfluenceAdapter,
    expected: ExpectedSync,
    *,
    write_statuses: dict[str, str] | None = None,
    retry: RetryPolicy | None = None,
) -> SyncReport:
    """Read each destination independently; any failed read-back withholds success."""
    writes = write_statuses or {}
    retry = retry or RetryPolicy()
    results = (
        _verify_github(github, expected, writes.get("github", "succeeded"), retry),
        _verify_jira(jira, expected, writes.get("jira", "succeeded"), retry),
        _verify_confluence(confluence, expected, writes.get("confluence", "succeeded"), retry),
    )
    return SyncReport(expected.source_revision, results)


def _verify_github(adapter, expected, write_status: str, retry: RetryPolicy) -> DestinationResult:
    if write_status != "succeeded":
        return DestinationResult("github", write_status, "not_started", "Write did not succeed")
    try:
        if retry.run(adapter.read_branch_revision) != expected.source_revision:
            return DestinationResult(
                "github",
                "succeeded",
                "failed",
                "GitHub main no longer points at the approved source revision",
            )
        if not expected.github_files:
            return DestinationResult("github", "succeeded", "failed", "No GitHub files to verify")
        for item in expected.github_files:
            actual = retry.run(lambda: adapter.read_markdown(item.path, ref=expected.source_revision))
            if actual.content != item.content or actual.sha != item.sha:
                return DestinationResult(
                    "github",
                    "succeeded",
                    "failed",
                    f"Read-back content or file version mismatch: {item.path}",
                )
        return DestinationResult(
            "github",
            "succeeded",
            "verified",
        )
    except Exception as error:
        return DestinationResult("github", "succeeded", "failed", f"Read-back failed: {error}")


def _verify_jira(adapter, expected, write_status: str, retry: RetryPolicy) -> DestinationResult:
    if write_status != "succeeded":
        return DestinationResult("jira", write_status, "not_started", "Write did not succeed")
    marker = f"doc-sync-source:{expected.source_revision}"
    expected_text = f"{expected.jira_progress.strip()} [{marker}]"
    try:
        comments = retry.run(adapter.list_progress_comments)
        matches = any(comment.text == expected_text for comment in comments)
        return DestinationResult(
            "jira",
            "succeeded",
            "verified" if matches else "failed",
            "" if matches else "Source-linked Jira progress comment not found",
        )
    except Exception as error:
        return DestinationResult("jira", "succeeded", "failed", f"Read-back failed: {error}")


def _verify_confluence(adapter, expected, write_status: str, retry: RetryPolicy) -> DestinationResult:
    if write_status != "succeeded":
        return DestinationResult("confluence", write_status, "not_started", "Write did not succeed")
    try:
        actual = retry.run(adapter.read_requirements_page)
        matches = (
            actual.content == expected.confluence_content
            and actual.version == expected.confluence_version
            and (
                expected.confluence_version_message is None
                or actual.version_message == expected.confluence_version_message
            )
        )
        return DestinationResult(
            "confluence",
            "succeeded",
            "verified" if matches else "failed",
            "" if matches else "Read-back content or page version mismatch",
        )
    except Exception as error:
        return DestinationResult(
            "confluence", "succeeded", "failed", f"Read-back failed: {error}"
        )
