import unittest

from doc_sync.conflicts import (
    assert_confluence_page_current,
    assert_github_file_current,
    assert_publish_revision,
    ensure_jira_comment_once,
)
from doc_sync.http import ConflictError


class FakeJira:
    def __init__(self, comments=()):
        self.comments = list(comments)
        self.appended = []

    def list_progress_comments(self):
        return tuple(self.comments)

    def append_progress_comment(self, source_revision, progress):
        self.appended.append((source_revision, progress))
        return "new"


class Comment:
    def __init__(self, text):
        self.text = text


class ConflictTests(unittest.TestCase):
    def test_publishing_requires_matching_approved_source_and_expected_base(self):
        sha = "a" * 40
        assert_publish_revision(
            approved_revision=sha,
            event_revision=sha,
            branch="main",
            expected_base_revision="b" * 40,
            actual_base_revision="b" * 40,
        )
        with self.assertRaises(ConflictError):
            assert_publish_revision(
                approved_revision=sha,
                event_revision="c" * 40,
                branch="main",
                expected_base_revision="b" * 40,
                actual_base_revision="b" * 40,
            )

    def test_wrong_branch_or_stale_base_is_blocked(self):
        for branch, base in (("feature", "b" * 40), ("main", "c" * 40)):
            with self.subTest(branch=branch, base=base), self.assertRaises(ConflictError):
                assert_publish_revision(
                    approved_revision="a" * 40,
                    event_revision="a" * 40,
                    branch=branch,
                    expected_base_revision="b" * 40,
                    actual_base_revision=base,
                )

    def test_destination_version_conflicts_fail_closed(self):
        with self.assertRaises(ConflictError):
            assert_github_file_current("a" * 40, "b" * 40)
        with self.assertRaises(ConflictError):
            assert_confluence_page_current(2, 3)
        assert_github_file_current("a" * 40, "a" * 40)
        assert_confluence_page_current(3, 3)

    def test_jira_source_marker_deduplicates_before_append(self):
        sha = "d" * 40
        jira = FakeJira([Comment(f"progress doc-sync-source:{sha}")])
        self.assertFalse(ensure_jira_comment_once(jira, sha, "progress"))
        self.assertEqual(jira.appended, [])

    def test_jira_appends_when_marker_is_absent(self):
        jira = FakeJira()
        self.assertTrue(ensure_jira_comment_once(jira, "d" * 40, "progress"))
        self.assertEqual(len(jira.appended), 1)


if __name__ == "__main__":
    unittest.main()
