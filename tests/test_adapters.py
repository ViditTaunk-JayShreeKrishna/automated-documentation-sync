import base64
import unittest

from doc_sync.adapters.confluence import ConfluenceAdapter, PAGE_ID
from doc_sync.adapters.github import GitHubAdapter, REPOSITORY
from doc_sync.adapters.jira import ISSUE_KEY, JiraAdapter
from doc_sync.http import ConflictError, JsonResponse, NotFoundError, ResponseValidationError


class FakeClient:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def request(self, method, url, *, headers=None, payload=None):
        self.calls.append((method, url, headers or {}, payload))
        if not self.responses:
            raise AssertionError("Unexpected platform request")
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def response(body, status=200):
    return JsonResponse(status, body, {})


class GitHubAdapterTests(unittest.TestCase):
    def test_reads_versioned_markdown(self):
        client = FakeClient(
            response(
                {
                    "type": "file",
                    "sha": "b" * 40,
                    "encoding": "base64",
                    "content": base64.b64encode(b"# approved\n").decode(),
                }
            )
        )
        adapter = GitHubAdapter(client, "token")
        item = adapter.read_markdown("requirements.md")
        self.assertEqual(item.content, "# approved\n")
        self.assertEqual(item.sha, "b" * 40)
        self.assertIn(REPOSITORY, client.calls[0][1])
        self.assertIn("ref=main", client.calls[0][1])

    def test_reads_and_validates_protected_main_revision(self):
        client = FakeClient(response({"object": {"sha": "a" * 40}}))
        adapter = GitHubAdapter(client, "token")
        self.assertEqual(adapter.read_branch_revision(), "a" * 40)
        self.assertIn("/git/ref/heads/main", client.calls[0][1])

    def test_writes_only_mapped_markdown_with_expected_file_sha(self):
        client = FakeClient(response({"content": {"sha": "c" * 40}}))
        adapter = GitHubAdapter(client, "token")
        result = adapter.write_markdown(
            "requirements.md",
            "# new\n",
            expected_file_sha="b" * 40,
            source_revision="a" * 40,
        )
        method, url, _headers, payload = client.calls[0]
        self.assertEqual(method, "PUT")
        self.assertEqual(result, "c" * 40)
        self.assertEqual(payload["sha"], "b" * 40)
        self.assertEqual(payload["branch"], "main")
        self.assertNotIn("issues", url)

    def test_rejects_unmapped_paths_and_missing_fields(self):
        adapter = GitHubAdapter(FakeClient(), "token")
        with self.assertRaises(ResponseValidationError):
            adapter.read_markdown("README.md")
        with self.assertRaises(ResponseValidationError):
            GitHubAdapter(FakeClient(response({"type": "file"})), "token").read_markdown(
                "requirements.md"
            )

    def test_not_found_is_preserved(self):
        adapter = GitHubAdapter(FakeClient(NotFoundError("missing")), "token")
        with self.assertRaises(NotFoundError):
            adapter.read_markdown("requirements.md")

    def test_repository_cannot_be_overridden(self):
        with self.assertRaises(ValueError):
            GitHubAdapter(FakeClient(), "token", repository="other/repo")


class JiraAdapterTests(unittest.TestCase):
    def test_lists_comments_and_appends_only_a_traceable_comment(self):
        client = FakeClient(
            response(
                {
                    "total": 1,
                    "comments": [
                        {
                            "id": "17",
                            "body": {
                                "type": "doc",
                                "content": [
                                    {"type": "paragraph", "content": [{"text": "synced"}]}
                                ],
                            },
                        }
                    ],
                }
            ),
            response({"id": "18"}),
        )
        adapter = JiraAdapter(client, "owner@example.test", "jira-token")
        comments = adapter.list_progress_comments()
        self.assertEqual(comments[0].text, "synced")
        marker_sha = "d" * 40
        self.assertEqual(adapter.append_progress_comment(marker_sha, "verified"), "18")
        method, url, _headers, payload = client.calls[1]
        self.assertEqual(method, "POST")
        self.assertIn(f"/issue/{ISSUE_KEY}/comment", url)
        self.assertNotIn("/transitions", url)
        self.assertNotIn("/description", url)
        self.assertIn(f"doc-sync-source:{marker_sha}", payload["body"]["content"][0]["content"][0]["text"])

    def test_jira_missing_fields_and_not_found_are_reported(self):
        with self.assertRaises(ResponseValidationError):
            JiraAdapter(FakeClient(response({"comments": []})), "a@b.test", "token").list_progress_comments()
        with self.assertRaises(NotFoundError):
            JiraAdapter(FakeClient(NotFoundError("missing")), "a@b.test", "token").list_progress_comments()

    def test_jira_malformed_comment_content_is_rejected(self):
        client = FakeClient(
            response(
                {
                    "total": 1,
                    "comments": [
                        {"id": "1", "body": {"content": "not-a-list"}}
                    ],
                }
            )
        )
        with self.assertRaises(ResponseValidationError):
            JiraAdapter(client, "a@b.test", "token").list_progress_comments()

    def test_incomplete_jira_pagination_fails_closed_before_deduplication(self):
        from doc_sync.conflicts import ensure_jira_comment_once

        client = FakeClient(response({"total": 1, "comments": []}))
        adapter = JiraAdapter(client, "a@b.test", "token")
        with self.assertRaisesRegex(ResponseValidationError, "pagination"):
            ensure_jira_comment_once(adapter, "a" * 40, "progress")
        self.assertEqual([call[0] for call in client.calls], ["GET"])


class ConfluenceAdapterTests(unittest.TestCase):
    def test_reads_and_updates_only_existing_requirements_page(self):
        page = {
            "id": PAGE_ID,
            "title": "Requirements",
            "version": {"number": 7},
            "body": {"storage": {"value": "<p>before</p>"}},
        }
        client = FakeClient(response(page), response(page), response({"id": PAGE_ID, "version": {"number": 8}}))
        adapter = ConfluenceAdapter(client, "owner@example.test", "token")
        current = adapter.read_requirements_page()
        self.assertEqual(current.version, 7)
        version = adapter.write_requirements_page(
            "<p>after</p>", expected_version=7, source_revision="e" * 40
        )
        self.assertEqual(version, 8)
        method, url, _headers, payload = client.calls[-1]
        self.assertEqual(method, "PUT")
        self.assertTrue(url.endswith(f"/content/{PAGE_ID}"))
        self.assertEqual(payload["body"]["storage"]["value"], "<p>after</p>")
        self.assertEqual(payload["version"]["number"], 8)

    def test_stale_page_version_prevents_write(self):
        page = {
            "id": PAGE_ID,
            "title": "Requirements",
            "version": {"number": 9},
            "body": {"storage": {"value": "<p>newer</p>"}},
        }
        client = FakeClient(response(page))
        adapter = ConfluenceAdapter(client, "owner@example.test", "token")
        with self.assertRaises(ConflictError):
            adapter.write_requirements_page(
                "<p>stale</p>", expected_version=8, source_revision="e" * 40
            )
        self.assertEqual(len(client.calls), 1)

    def test_missing_fields_and_not_found_are_reported(self):
        with self.assertRaises(ResponseValidationError):
            ConfluenceAdapter(FakeClient(response({"id": PAGE_ID})), "a@b.test", "token").read_requirements_page()
        with self.assertRaises(NotFoundError):
            ConfluenceAdapter(FakeClient(NotFoundError("missing")), "a@b.test", "token").read_requirements_page()

    def test_boolean_version_is_not_accepted_as_page_version(self):
        with self.assertRaises(ResponseValidationError):
            ConfluenceAdapter(
                FakeClient(
                    response(
                        {
                            "id": PAGE_ID,
                            "title": "Requirements",
                            "version": {"number": True},
                            "body": {"storage": {"value": "<p>text</p>"}},
                        }
                    )
                ),
                "a@b.test",
                "token",
            ).read_requirements_page()


if __name__ == "__main__":
    unittest.main()
