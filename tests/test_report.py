import unittest

from doc_sync.report import DestinationResult, SyncReport


class ReportTests(unittest.TestCase):
    def test_success_requires_every_destination_write_and_verification(self):
        report = SyncReport(
            "a" * 40,
            tuple(
                DestinationResult(name, "succeeded", "verified")
                for name in ("github", "jira", "confluence")
            ),
        )
        self.assertTrue(report.success)
        self.assertFalse(report.requires_intervention)
        self.assertIn("verified_success", report.to_json())

    def test_partial_outcomes_are_reported_and_require_intervention(self):
        report = SyncReport(
            "a" * 40,
            (
                DestinationResult("github", "succeeded", "verified"),
                DestinationResult("jira", "failed", "not_started", "temporary failure"),
                DestinationResult("confluence", "succeeded", "failed", "read-back mismatch"),
            ),
        )
        self.assertFalse(report.success)
        self.assertTrue(report.requires_intervention)
        self.assertIn("read-back mismatch", report.to_json())

    def test_missing_destination_withholds_success(self):
        report = SyncReport(
            "a" * 40,
            (DestinationResult("github", "succeeded", "verified"),),
        )
        self.assertFalse(report.success)

    def test_duplicate_destinations_are_rejected(self):
        with self.assertRaises(ValueError):
            SyncReport(
                "a" * 40,
                (
                    DestinationResult("jira", "failed", "not_started"),
                    DestinationResult("jira", "succeeded", "verified"),
                ),
            )


if __name__ == "__main__":
    unittest.main()
