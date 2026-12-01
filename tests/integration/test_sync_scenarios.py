import argparse
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from doc_sync import cli
from doc_sync.conflicts import (
    assert_confluence_page_current,
    ensure_jira_comment_once,
)
from doc_sync.config import ConfigurationError, Settings
from doc_sync.http import ConflictError, NotFoundError
from doc_sync.impact import analyze_changes
from doc_sync.mapping import MappingError, SyncMap
from doc_sync.retry import RetryExhausted, RetryPolicy, RetryableError
from doc_sync.verify import ExpectedGitHubFile, ExpectedSync, verify_destinations


class FakeGitHub:
    def __init__(self, documents):
        self.documents = documents

    def read_branch_revision(self):
        return "a" * 40

    def read_markdown(self, path, *, ref):
        if ref != "a" * 40:
            raise AssertionError("Verifier did not read the approved source revision")
        value = self.documents[path]
        if isinstance(value, Exception):
            raise value
        content, sha = value
        return SimpleNamespace(path=path, content=content, sha=sha)


class FakeJira:
    def __init__(self, comments=(), error=None):
        self.comments = list(comments)
        self.error = error
        self.appended = []

    def list_progress_comments(self):
        if self.error:
            raise self.error
        return tuple(self.comments)

    def append_progress_comment(self, source_revision, progress):
        self.appended.append((source_revision, progress))
        return "new"


class FakeConfluence:
    def __init__(self, content, version):
        self.content = content
        self.version = version

    def read_requirements_page(self):
        return SimpleNamespace(content=self.content, version=self.version)


class SyncAcceptanceScenarios(unittest.TestCase):
    def setUp(self):
        self.source = "a" * 40
        self.progress = "Verified synchronization"
        self.expected = ExpectedSync(
            self.source,
            (
                ExpectedGitHubFile("requirements.md", "# approved\n", "b" * 40),
                ExpectedGitHubFile("architecture.md", "# architecture\n", "c" * 40),
            ),
            self.progress,
            "<pre>approved</pre>",
            4,
        )

    def make_platforms(self, *, jira_error=None, github_error=None, version=4):
        github_docs = {
            "requirements.md": ("# approved\n", "b" * 40),
            "architecture.md": ("# architecture\n", "c" * 40),
        }
        if github_error:
            github_docs["architecture.md"] = github_error
        marker = f"doc-sync-source:{self.source}"
        jira = FakeJira([SimpleNamespace(text=f"{self.progress} [{marker}]")], jira_error)
        return (
            FakeGitHub(github_docs),
            jira,
            FakeConfluence("<pre>approved</pre>", version),
        )

    def test_s1_distinguishes_changed_inputs_and_document_outputs(self):
        mapping = SyncMap.load("docs/sync-map.yml")
        input_impact = analyze_changes(["docs/user-story.md"], mapping)
        output_impact = analyze_changes(["requirements.md"], mapping)
        self.assertEqual(input_impact.changed_inputs, ("docs/user-story.md",))
        self.assertIn("requirements.md", input_impact.affected_outputs)
        self.assertEqual(output_impact.changed_outputs, ("requirements.md",))
        self.assertNotIn("requirements.md", output_impact.changed_inputs)

    def test_s3_unknown_document_relationship_escalates(self):
        mapping = SyncMap.load("docs/sync-map.yml")
        with self.assertRaises(MappingError):
            analyze_changes(["docs/unreviewed.md"], mapping)

    def test_approval_gate_blocks_before_credentials_or_network(self):
        args = argparse.Namespace(
            base="b" * 40, source=self.source, mapping="docs/sync-map.yml"
        )
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ValueError, "disabled"):
                cli._publish(args)

    def test_missing_publishing_fields_fail_without_exposing_values(self):
        with self.assertRaises(ConfigurationError):
            Settings.from_env(
                {"DOC_SYNC_GITHUB_TOKEN": "private-value"}, publishing=True
            )

    def test_s4_all_three_destinations_need_matching_readback(self):
        report = verify_destinations(
            *self.make_platforms(),
            self.expected,
        )
        self.assertTrue(report.success)
        self.assertFalse(report.requires_intervention)

    def test_not_found_and_partial_failure_are_reported_per_destination(self):
        github, jira, confluence = self.make_platforms(jira_error=NotFoundError("missing"))
        report = verify_destinations(github, jira, confluence, self.expected)
        self.assertFalse(report.success)
        self.assertEqual(report.destinations[1].verification_status, "failed")
        self.assertTrue(report.requires_intervention)

    def test_s5_retry_stops_at_three_total_attempts(self):
        attempts = 0

        def transient_failure():
            nonlocal attempts
            attempts += 1
            raise RetryableError("temporary")

        with self.assertRaises(RetryExhausted):
            RetryPolicy(sleep=lambda _delay: None).run(transient_failure)
        self.assertEqual(attempts, 3)

    def test_s6_stale_page_version_is_a_conflict(self):
        with self.assertRaises(ConflictError):
            assert_confluence_page_current(3, 4)

    def test_jira_marker_prevents_duplicate_progress_comment(self):
        marker = f"doc-sync-source:{self.source}"
        jira = FakeJira([SimpleNamespace(text=f"already done {marker}")])
        self.assertFalse(ensure_jira_comment_once(jira, self.source, self.progress))
        self.assertEqual(jira.appended, [])

    def test_success_is_withheld_when_any_readback_mismatches(self):
        github, jira, confluence = self.make_platforms(version=5)
        report = verify_destinations(github, jira, confluence, self.expected)
        self.assertFalse(report.success)
        self.assertEqual(report.destinations[2].verification_status, "failed")

    def test_failed_write_is_reported_without_claiming_readback_success(self):
        github, jira, confluence = self.make_platforms()
        report = verify_destinations(
            github,
            jira,
            confluence,
            self.expected,
            write_statuses={"confluence": "failed"},
        )
        self.assertFalse(report.success)
        self.assertEqual(report.destinations[2].verification_status, "not_started")


if __name__ == "__main__":
    unittest.main()
