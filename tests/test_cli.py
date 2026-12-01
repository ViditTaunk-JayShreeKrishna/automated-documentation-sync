import argparse
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from doc_sync import cli


class CliTests(unittest.TestCase):
    def test_publishing_is_disabled_by_default_before_credentials_or_network(self):
        args = argparse.Namespace(base="a" * 40, source="b" * 40, mapping="docs/sync-map.yml")
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ValueError, "disabled"):
                cli._publish(args)

    def test_enabled_publish_still_requires_the_expected_event_repository_and_sha(self):
        args = argparse.Namespace(base="a" * 40, source="b" * 40, mapping="docs/sync-map.yml")
        env = {
            "DOC_SYNC_PUBLISH_ENABLED": "true",
            "GITHUB_EVENT_NAME": "push",
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_REPOSITORY": "untrusted/fork",
            "GITHUB_SHA": args.source,
            "DOC_SYNC_APPROVED_REVISION": args.source,
        }
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaisesRegex(ValueError, "approved repository"):
                cli._publish(args)

    def test_publish_cli_reports_disabled_without_leaking_configuration(self):
        output = io.StringIO()
        with patch.dict(os.environ, {}, clear=True), contextlib.redirect_stderr(output):
            result = cli.main(["publish", "--base", "a" * 40, "--source", "b" * 40])
        self.assertEqual(result, 2)
        self.assertIn("disabled", output.getvalue())
        self.assertNotIn("token", output.getvalue().lower())

    def test_markdown_is_preserved_in_safe_confluence_storage(self):
        content = "# Title\n\n<script>alert('x')</script>\n&"
        stored = cli.markdown_as_confluence_storage(content)
        self.assertTrue(stored.startswith("<pre>"))
        self.assertIn("&lt;script&gt;", stored)
        self.assertNotIn("<script>", stored)
        self.assertIn("&amp;", stored)

    def test_proposal_cli_writes_reviewable_summary(self):
        with tempfile.TemporaryDirectory() as directory:
            target = os.path.join(directory, "summary.md")
            args = argparse.Namespace(
                base="a" * 40,
                head="b" * 40,
                mapping="docs/sync-map.yml",
                output=target,
            )
            with patch.object(cli, "git_changed_paths", return_value=("docs/user-story.md",)):
                self.assertEqual(cli._propose(args), 0)
            content = Path(target).read_text(encoding="utf-8")
            self.assertIn("Project Owner review required", content)
            self.assertIn("docs/user-story.md", content)
            self.assertIn("requirements.md", content)

    def test_proposal_without_mapped_outputs_does_not_invent_update(self):
        with tempfile.TemporaryDirectory() as directory:
            target = os.path.join(directory, "summary.md")
            args = argparse.Namespace(
                base="a" * 40,
                head="b" * 40,
                mapping="docs/sync-map.yml",
                output=target,
            )
            with patch.object(cli, "git_changed_paths", return_value=("src/doc_sync/new.py",)):
                self.assertEqual(cli._propose(args), 0)
            self.assertIn("no proposal generated", Path(target).read_text(encoding="utf-8"))

    def test_publisher_blocks_unapproved_confluence_base(self):
        self._assert_confluence_blocked("requirements.md")

    def test_confluence_gate_blocks_publication_for_non_requirements_outputs(self):
        self._assert_confluence_blocked("impl-plan.md")

    def _assert_confluence_blocked(self, output):
        source, base = "a" * 40, "b" * 40
        args = argparse.Namespace(base=base, source=source, mapping="docs/sync-map.yml")
        env = {
            "DOC_SYNC_PUBLISH_ENABLED": "true", "GITHUB_EVENT_NAME": "push",
            "GITHUB_REF": "refs/heads/main", "GITHUB_REPOSITORY": cli._REPOSITORY,
            "GITHUB_SHA": source, "DOC_SYNC_APPROVED_REVISION": source,
        }
        settings = SimpleNamespace(github_token="x", jira_email="x", jira_api_token="x",
                                   confluence_email="x", confluence_api_token="x")
        github, jira, confluence = MagicMock(), MagicMock(), MagicMock()
        github.read_branch_revision.return_value = source
        github.read_markdown.return_value = SimpleNamespace(content="approved", sha="c" * 40)
        jira.list_progress_comments.return_value = ()
        confluence.read_requirements_page.return_value = SimpleNamespace(
            content="newer approved page", version=9, version_message=None
        )
        impact = SimpleNamespace(affected_outputs=(output,), changed_outputs=(output,))
        out = io.StringIO()
        with patch.dict(os.environ, env, clear=True), \
             patch.object(cli, "_git_parent", return_value=base), \
             patch.object(cli.Settings, "from_env", return_value=settings), \
             patch.object(cli.SyncMap, "load", return_value=SimpleNamespace(outputs={output})), \
             patch.object(cli, "git_changed_paths", return_value=()), \
             patch.object(cli, "analyze_changes", return_value=impact), \
             patch.object(cli, "GitHubAdapter", return_value=github), \
             patch.object(cli, "JiraAdapter", return_value=jira), \
             patch.object(cli, "ConfluenceAdapter", return_value=confluence), \
             patch.object(Path, "read_text", return_value="approved"), \
             contextlib.redirect_stdout(out):
            self.assertEqual(cli._publish(args), 1)
        confluence.write_requirements_page.assert_not_called()
        result = json.loads(out.getvalue())
        self.assertTrue(result["requires_intervention"])
        self.assertIn("proposal-bound page version", result["destinations"][2]["detail"])

    def test_github_preflight_failure_stops_external_writes(self):
        source, base = "a" * 40, "b" * 40
        args = argparse.Namespace(base=base, source=source, mapping="docs/sync-map.yml")
        env = {
            "DOC_SYNC_PUBLISH_ENABLED": "true", "GITHUB_EVENT_NAME": "push",
            "GITHUB_REF": "refs/heads/main", "GITHUB_REPOSITORY": cli._REPOSITORY,
            "GITHUB_SHA": source, "DOC_SYNC_APPROVED_REVISION": source,
        }
        settings = SimpleNamespace(github_token="x", jira_email="x", jira_api_token="x",
                                   confluence_email="x", confluence_api_token="x")
        github, jira, confluence = MagicMock(), MagicMock(), MagicMock()
        github.read_branch_revision.return_value = source
        github.read_markdown.return_value = SimpleNamespace(content="different", sha="c" * 40)
        impact = SimpleNamespace(affected_outputs=("requirements.md",),
                                 changed_outputs=("requirements.md",))
        out = io.StringIO()
        with patch.dict(os.environ, env, clear=True), \
             patch.object(cli, "_git_parent", return_value=base), \
             patch.object(cli.Settings, "from_env", return_value=settings), \
             patch.object(cli.SyncMap, "load", return_value=SimpleNamespace(outputs={"requirements.md"})), \
             patch.object(cli, "git_changed_paths", return_value=()), \
             patch.object(cli, "analyze_changes", return_value=impact), \
             patch.object(cli, "GitHubAdapter", return_value=github), \
             patch.object(cli, "JiraAdapter", return_value=jira), \
             patch.object(cli, "ConfluenceAdapter", return_value=confluence), \
             patch.object(Path, "read_text", return_value="approved"), \
             contextlib.redirect_stdout(out):
            self.assertEqual(cli._publish(args), 1)
        jira.list_progress_comments.assert_not_called()
        jira.append_progress_comment.assert_not_called()
        confluence.read_requirements_page.assert_not_called()
        confluence.write_requirements_page.assert_not_called()
        result = json.loads(out.getvalue())
        self.assertEqual(result["destinations"][1]["write_status"], "not_started")


if __name__ == "__main__":
    unittest.main()
