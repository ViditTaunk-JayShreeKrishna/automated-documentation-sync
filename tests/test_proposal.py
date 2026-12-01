import unittest

from doc_sync.impact import Impact, analyze_changes
from doc_sync.mapping import SyncMap
from doc_sync.proposal import ProposalError, build_proposal


class ProposalTests(unittest.TestCase):
    def setUp(self):
        mapping = SyncMap.load("docs/sync-map.yml")
        self.impact = analyze_changes(["docs/user-story.md"], mapping)
        self.sha = "a" * 40

    def test_proposal_is_deterministic_and_source_referenced(self):
        first = build_proposal(self.sha, self.impact)
        second = build_proposal(self.sha, self.impact)
        self.assertEqual(first.render_markdown(), second.render_markdown())
        self.assertIn(f"`{self.sha}`", first.render_markdown())
        self.assertIn("`docs/user-story.md`", first.render_markdown())
        self.assertIn("`requirements.md`", first.render_markdown())

    def test_proposal_cannot_authorize_publication_or_invent_content(self):
        rendered = build_proposal(self.sha, self.impact).render_markdown()
        self.assertIn("Project Owner review required", rendered)
        self.assertIn("Publishing: **Not authorized", rendered)
        self.assertIn("No document content is synthesized", rendered)

    def test_rejects_non_full_commit_revision(self):
        with self.assertRaises(ProposalError):
            build_proposal("latest", self.impact)

    def test_rejects_empty_or_unmapped_impact(self):
        empty = Impact((), (), (), ())
        with self.assertRaisesRegex(ProposalError, "No mapped"):
            build_proposal(self.sha, empty)

    def test_canonicalizes_path_order_for_deterministic_output(self):
        first = Impact(
            ("z.md", "a.md"),
            (),
            ("requirements.md",),
            (),
        )
        second = Impact(
            ("a.md", "z.md"),
            (),
            ("requirements.md",),
            (),
        )
        self.assertEqual(
            build_proposal(self.sha, first).render_markdown(),
            build_proposal(self.sha, second).render_markdown(),
        )

    def test_rejects_path_injection(self):
        invalid = Impact(("evil`path.md",), (), ("requirements.md",), ())
        with self.assertRaisesRegex(ProposalError, "invalid document path"):
            build_proposal(self.sha, invalid)


if __name__ == "__main__":
    unittest.main()
