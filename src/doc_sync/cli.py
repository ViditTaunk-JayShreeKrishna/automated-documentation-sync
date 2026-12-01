"""Command-line proposal analysis and gated post-merge publishing."""

from __future__ import annotations

import argparse
import html
import os
import subprocess
import sys
from pathlib import Path

from .adapters.confluence import ConfluenceAdapter
from .adapters.github import GitHubAdapter
from .adapters.jira import JiraAdapter
from .config import Settings
from .conflicts import assert_publish_revision, ensure_jira_comment_once
from .http import JsonHttpClient
from .impact import analyze_changes
from .mapping import MappingError, SyncMap
from .proposal import build_proposal
from .report import DestinationResult, SyncReport
from .retry import RetryPolicy
from .verify import ExpectedGitHubFile, ExpectedSync, verify_destinations

_REPOSITORY = "ViditTaunk-JayShreeKrishna/automated-documentation-sync"


def _full_sha(value: str) -> bool:
    return len(value) == 40 and all(character in "0123456789abcdef" for character in value)


def git_changed_paths(base: str, head: str) -> tuple[str, ...]:
    if not _full_sha(base) or not _full_sha(head):
        raise ValueError("Git diff requires full lowercase commit SHAs")
    completed = subprocess.run(
        ["git", "diff", "--name-only", "--no-renames", "-z", f"{base}...{head}"],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        paths = tuple(
            item.decode("utf-8")
            for item in completed.stdout.split(b"\0")
            if item
        )
    except UnicodeError:
        raise ValueError("Changed path is not valid UTF-8") from None
    return paths


def _git_parent(revision: str) -> str:
    completed = subprocess.run(
        ["git", "rev-parse", f"{revision}^1"],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="ascii",
    )
    parent = completed.stdout.strip()
    if not _full_sha(parent):
        raise ValueError("Unable to resolve the publishing source's parent revision")
    return parent


def markdown_as_confluence_storage(markdown: str) -> str:
    """Preserve source text literally in a safe, deterministic storage block."""
    return "<pre>" + html.escape(markdown, quote=False) + "</pre>"


def _propose(args: argparse.Namespace) -> int:
    mapping = SyncMap.load(args.mapping)
    impact = analyze_changes(git_changed_paths(args.base, args.head), mapping)
    if not impact.affected_outputs:
        text = "No mapped documentation outputs were affected; no proposal generated.\n"
    else:
        text = build_proposal(args.head, impact).render_markdown()
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


def _publish(args: argparse.Namespace) -> int:
    # Branch protection supplies the actual Project Owner review gate. This
    # workflow additionally remains disabled until deployment prerequisites
    # are verified out of band.
    if os.environ.get("DOC_SYNC_PUBLISH_ENABLED") != "true":
        raise ValueError("Publishing is disabled until deployment prerequisites are verified")
    if os.environ.get("GITHUB_EVENT_NAME") != "push":
        raise ValueError("Publishing is permitted only for a post-merge push event")
    if os.environ.get("GITHUB_REF") != "refs/heads/main":
        raise ValueError("Publishing is restricted to protected main")
    if os.environ.get("GITHUB_REPOSITORY") != _REPOSITORY:
        raise ValueError("Publishing is restricted to the approved repository")
    if os.environ.get("GITHUB_SHA") != args.source:
        raise ValueError("Publishing source differs from the GitHub event revision")
    if os.environ.get("DOC_SYNC_APPROVED_REVISION") != args.source:
        raise ValueError("Publishing source does not match the approved revision")
    actual_base = _git_parent(args.source)
    assert_publish_revision(
        approved_revision=os.environ["DOC_SYNC_APPROVED_REVISION"],
        event_revision=args.source,
        branch="main",
        expected_base_revision=args.base,
        actual_base_revision=actual_base,
    )

    settings = Settings.from_env(publishing=True)
    mapping = SyncMap.load(args.mapping)
    impact = analyze_changes(git_changed_paths(args.base, args.source), mapping)
    changed_outputs = set(impact.changed_outputs)
    if not impact.affected_outputs or not set(impact.affected_outputs).issubset(changed_outputs):
        raise MappingError(
            "All affected documentation outputs must be explicitly present in the approved merge"
        )

    client = JsonHttpClient(
        {"api.github.com", "demo-capstone-github-copilot.atlassian.net"}
    )
    github = GitHubAdapter(client, settings.github_token or "", repository=_REPOSITORY,
                           allowed_paths=mapping.outputs)
    jira = JiraAdapter(
        client, settings.jira_email or "", settings.jira_api_token or ""
    )
    confluence = ConfluenceAdapter(
        client, settings.confluence_email or "", settings.confluence_api_token or ""
    )
    retry = RetryPolicy()
    if retry.run(github.read_branch_revision) != args.source:
        raise ValueError("GitHub main moved past the approved source revision")
    statuses = {"github": "succeeded", "jira": "succeeded", "confluence": "succeeded"}
    details: dict[str, str] = {}
    github_expected: list[ExpectedGitHubFile] = []
    for path in sorted(impact.affected_outputs):
        try:
            local_content = Path(path).read_text(encoding="utf-8")
            remote = retry.run(lambda path=path: github.read_markdown(path))
            if remote.content != local_content:
                raise ValueError(f"GitHub Markdown conflicts with approved merge: {path}")
            github_expected.append(ExpectedGitHubFile(path, local_content, remote.sha))
        except Exception as error:
            statuses["github"] = "failed"
            details["github"] = str(error)
            break

    if statuses["github"] == "failed":
        report = SyncReport(
            args.source,
            (
                DestinationResult("github", "failed", "not_started", details["github"]),
                DestinationResult("jira", "not_started", "not_started", "GitHub preflight failed"),
                DestinationResult("confluence", "not_started", "not_started", "GitHub preflight failed"),
            ),
        )
        sys.stdout.write(report.to_json() + "\n")
        return 1

    progress = (
        f"Documentation synchronization for {', '.join(sorted(impact.affected_outputs))} "
        f"from source revision {args.source}."
    )
    try:
        retry.run(lambda: ensure_jira_comment_once(jira, args.source, progress))
    except Exception as error:
        statuses["jira"] = "failed"
        details["jira"] = str(error)

    confluence_content = ""
    confluence_version = 0
    confluence_version_message = None
    try:
        page = retry.run(confluence.read_requirements_page)
        markdown = Path("requirements.md").read_text(encoding="utf-8")
        confluence_content = markdown_as_confluence_storage(markdown)
        confluence_version = page.version
        # A fresh read is not an approved baseline and cannot prove traceability.
        # Fail closed until a proposal-bound page version is available.
        confluence_version_message = f"Documentation sync from {args.source}"
        if page.content != confluence_content or page.version_message != confluence_version_message:
            raise ValueError(
                "Confluence update blocked: no approved proposal-bound page version; "
                "human intervention required"
            )
    except Exception as error:
        statuses["confluence"] = "failed"
        details["confluence"] = str(error)

    expected = ExpectedSync(
        args.source,
        tuple(github_expected),
        progress,
        confluence_content,
        max(1, confluence_version),
        confluence_version_message,
    )
    report = verify_destinations(
        github,
        jira,
        confluence,
        expected,
        write_statuses=statuses,
        retry=retry,
    )
    if details:
        report = SyncReport(
            report.source_revision,
            tuple(
                DestinationResult(
                    result.destination,
                    result.write_status,
                    result.verification_status,
                    details.get(result.destination, result.detail),
                )
                for result in report.destinations
            ),
        )
    sys.stdout.write(report.to_json() + "\n")
    return 0 if report.success else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="doc-sync")
    commands = parser.add_subparsers(dest="command", required=True)
    propose = commands.add_parser("propose")
    propose.add_argument("--base", required=True)
    propose.add_argument("--head", required=True)
    propose.add_argument("--mapping", default="docs/sync-map.yml")
    propose.add_argument("--output")
    propose.set_defaults(handler=_propose)
    publish = commands.add_parser("publish")
    publish.add_argument("--base", required=True)
    publish.add_argument("--source", required=True)
    publish.add_argument("--mapping", default="docs/sync-map.yml")
    publish.set_defaults(handler=_publish)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.handler(args)
    except Exception as error:
        sys.stderr.write(f"doc-sync: {error}\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
