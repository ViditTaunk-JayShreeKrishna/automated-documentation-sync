import base64
import unittest

from doc_sync.adapters.confluence import ConfluenceAdapter, PAGE_ID
from doc_sync.adapters.github import GitHubAdapter
from doc_sync.adapters.jira import JiraAdapter
from doc_sync.http import JsonResponse, NotFoundError
from doc_sync.retry import RetryPolicy, RetryableError
from doc_sync.verify import ExpectedGitHubFile, ExpectedSync, verify_destinations
from unittest.mock import patch


class FakeClient:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def request(self, method, url, *, headers=None, payload=None):
        self.calls.append((method, url, payload))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def response(body):
    return JsonResponse(200, body, {})


def adapters(
    github_content="# updated\n",
    github_sha="b" * 40,
    jira_comments=None,
    page_content="<p>updated</p>",
    page_version=8,
    page_message=None,
):
    github = GitHubAdapter(
        FakeClient(
            response({"object": {"sha": "a" * 40}}),
            response(
                {
                    "type": "file",
                    "sha": github_sha,
                    "encoding": "base64",
                    "content": base64.b64encode(github_content.encode()).decode(),
                }
            )
        ),
        "token",
    )
    jira = JiraAdapter(
        FakeClient(
            response(
                {
                    "total": len(jira_comments or []),
                    "comments": jira_comments or [],
                }
            )
        ),
        "a@b.test",
        "token",
    )
    confluence = ConfluenceAdapter(
        FakeClient(
            response(
                {
                    "id": PAGE_ID,
                    "title": "Requirements",
                    "version": {"number": page_version, "message": page_message},
                    "body": {"storage": {"value": page_content}},
                }
            )
        ),
        "a@b.test",
        "token",
    )
    return github, jira, confluence


class VerifyTests(unittest.TestCase):
    def setUp(self):
        self.sha = "a" * 40
        self.expected = ExpectedSync(
            self.sha,
            (ExpectedGitHubFile("requirements.md", "# updated\n", "b" * 40),),
            "Verified synchronization",
            "<p>updated</p>",
            8,
        )
        self.comment = {
            "id": "42",
            "body": {
                "type": "doc",
                "content": [
                    {
                        "type": "paragraph",
                        "content": [
                            {
                                "type": "text",
                                "text": f"Verified synchronization [doc-sync-source:{self.sha}]",
                            }
                        ],
                    }
                ],
            },
        }

    def test_success_requires_independent_matching_readback_for_all_targets(self):
        report = verify_destinations(*adapters(jira_comments=[self.comment]), self.expected)
        self.assertTrue(report.success)
        self.assertEqual(
            {item.destination: item.verification_status for item in report.destinations},
            {"github": "verified", "jira": "verified", "confluence": "verified"},
        )

    def test_content_or_version_mismatch_withholds_success(self):
        report = verify_destinations(
            *adapters(github_content="# stale\n", page_version=9, jira_comments=[self.comment]),
            self.expected,
        )
        self.assertFalse(report.success)
        self.assertEqual(report.destinations[0].verification_status, "failed")
        self.assertEqual(report.destinations[2].verification_status, "failed")

    def test_github_branch_movement_withholds_success(self):
        github, jira, confluence = adapters(jira_comments=[self.comment])
        github._client.responses[0] = response({"object": {"sha": "f" * 40}})
        report = verify_destinations(github, jira, confluence, self.expected)
        self.assertFalse(report.success)
        self.assertIn("no longer points", report.destinations[0].detail)

    def test_confluence_source_traceability_is_checked_after_update(self):
        message = f"Documentation sync from {self.sha}"
        expected = ExpectedSync(
            self.expected.source_revision,
            self.expected.github_files,
            self.expected.jira_progress,
            self.expected.confluence_content,
            self.expected.confluence_version,
            message,
        )
        matching = verify_destinations(
            *adapters(jira_comments=[self.comment], page_message=message),
            expected,
        )
        self.assertTrue(matching.success)
        missing = verify_destinations(
            *adapters(jira_comments=[self.comment]),
            expected,
        )
        self.assertFalse(missing.success)
        self.assertIn("mismatch", missing.destinations[2].detail)

    def test_missing_jira_marker_and_not_found_are_reported_as_partial(self):
        missing_marker = {
            "id": "42",
            "body": {"type": "doc", "content": [{"type": "paragraph", "content": [{"text": "old"}]}]},
        }
        report = verify_destinations(
            *adapters(jira_comments=[missing_marker]),
            self.expected,
        )
        self.assertFalse(report.success)
        self.assertIn("not found", report.destinations[1].detail)

        github, jira, confluence = adapters(jira_comments=[self.comment])
        github._client.responses[1] = NotFoundError("Platform resource was not found")
        missing = verify_destinations(github, jira, confluence, self.expected)
        self.assertFalse(missing.success)
        self.assertIn("not found", missing.destinations[0].detail.lower())

    def test_failed_write_is_not_reported_as_verified(self):
        report = verify_destinations(
            *adapters(jira_comments=[self.comment]),
            self.expected,
            write_statuses={"jira": "failed"},
        )
        self.assertFalse(report.success)
        self.assertEqual(report.destinations[1].verification_status, "not_started")

    def test_transient_readback_retries_only_the_failed_operation(self):
        github, jira, confluence = adapters(jira_comments=[self.comment])
        original = jira.list_progress_comments
        with patch.object(jira, "list_progress_comments", side_effect=[
            RetryableError("temporary"), RetryableError("temporary"), original()
        ]) as read:
            report = verify_destinations(
                github, jira, confluence, self.expected,
                retry=RetryPolicy(sleep=lambda _: None),
            )
        self.assertTrue(report.success)
        self.assertEqual(read.call_count, 3)
        self.assertEqual(len(github._client.calls), 2)
        self.assertEqual(len(confluence._client.calls), 1)

    def test_exhausted_readback_retries_report_partial(self):
        github, jira, confluence = adapters(jira_comments=[self.comment])
        with patch.object(jira, "list_progress_comments", side_effect=RetryableError("temporary")) as read:
            report = verify_destinations(
                github, jira, confluence, self.expected,
                retry=RetryPolicy(sleep=lambda _: None),
            )
        self.assertEqual(read.call_count, 3)
        self.assertFalse(report.success)
        self.assertIn("3 total attempts", report.destinations[1].detail)


if __name__ == "__main__":
    unittest.main()
