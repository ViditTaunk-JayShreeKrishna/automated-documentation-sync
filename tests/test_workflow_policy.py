import unittest
from pathlib import Path


class WorkflowPolicyTests(unittest.TestCase):
    def setUp(self):
        self.propose = Path(".github/workflows/propose.yml").read_text(encoding="utf-8")
        self.publish = Path(".github/workflows/publish.yml").read_text(encoding="utf-8")

    def test_proposal_workflow_is_pr_read_only_and_secret_free(self):
        self.assertIn("pull_request:", self.propose)
        self.assertIn("contents: read", self.propose)
        self.assertIn("persist-credentials: false", self.propose)
        self.assertIn("ref: ${{ github.event.pull_request.base.sha }}", self.propose)
        self.assertIn("path: .untrusted-doc-sync", self.propose)
        self.assertIn("working-directory: .untrusted-doc-sync", self.propose)
        self.assertIn("PYTHONPATH: ${{ github.workspace }}/src", self.propose)
        self.assertIn("TRUSTED_MAPPING: ${{ github.workspace }}/docs/sync-map.yml", self.propose)
        self.assertIn(' --mapping "$TRUSTED_MAPPING"', self.propose)
        self.assertIn("python -P -m doc_sync.cli propose", self.propose)
        self.assertNotIn("pull_request_target", self.propose)
        self.assertNotIn("secrets.", self.propose)
        self.assertNotIn("contents: write", self.propose)

    def test_publisher_is_post_merge_serialized_and_disabled_until_enabled(self):
        self.assertIn("push:", self.publish)
        self.assertIn("branches: [main]", self.publish)
        self.assertIn("if: vars.DOC_SYNC_PUBLISH_ENABLED == 'true'", self.publish)
        self.assertIn("cancel-in-progress: false", self.publish)
        self.assertIn("python -m doc_sync.cli publish", self.publish)
        self.assertNotIn("pull_request:", self.publish)
        self.assertNotIn("pull_request_target", self.publish)

    def test_workflows_select_python_312_and_use_scoped_token_permissions(self):
        for workflow in (self.propose, self.publish):
            self.assertIn('python-version: "3.12"', workflow)
            self.assertIn("permissions:", workflow)
            self.assertNotIn("contents: write", workflow)
        self.assertIn("DOC_SYNC_JIRA_API_TOKEN", self.publish)
        self.assertIn("DOC_SYNC_CONFLUENCE_API_TOKEN", self.publish)


if __name__ == "__main__":
    unittest.main()
