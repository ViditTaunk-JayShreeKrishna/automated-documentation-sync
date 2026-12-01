import unittest

from doc_sync.config import ConfigurationError, Settings


class SettingsTests(unittest.TestCase):
    def test_analysis_configuration_does_not_require_or_read_secrets(self):
        self.assertEqual(Settings.from_env({}), Settings())

    def test_publishing_requires_every_platform_credential(self):
        with self.assertRaisesRegex(ConfigurationError, "DOC_SYNC_GITHUB_TOKEN"):
            Settings.from_env({}, publishing=True)

    def test_whitespace_is_missing_and_secret_values_are_not_in_error(self):
        with self.assertRaises(ConfigurationError) as caught:
            Settings.from_env({"DOC_SYNC_GITHUB_TOKEN": "  "}, publishing=True)
        self.assertNotIn("secret", str(caught.exception).lower())

    def test_complete_publishing_configuration_is_accepted(self):
        values = {
            "DOC_SYNC_GITHUB_TOKEN": "gh-secret",
            "DOC_SYNC_JIRA_EMAIL": "owner@example.test",
            "DOC_SYNC_JIRA_API_TOKEN": "jira-secret",
            "DOC_SYNC_CONFLUENCE_EMAIL": "owner@example.test",
            "DOC_SYNC_CONFLUENCE_API_TOKEN": "conf-secret",
        }
        settings = Settings.from_env(values, publishing=True)
        self.assertEqual(settings.github_token, "gh-secret")
        self.assertEqual(settings.jira_api_token, "jira-secret")
        self.assertNotIn("gh-secret", repr(settings))
        self.assertNotIn("jira-secret", repr(settings))


if __name__ == "__main__":
    unittest.main()
