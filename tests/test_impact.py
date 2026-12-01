import unittest

from doc_sync.impact import analyze_changes
from doc_sync.mapping import MappingError, SyncMap


class ImpactTests(unittest.TestCase):
    def setUp(self):
        self.mapping = SyncMap.load("docs/sync-map.yml")

    def test_distinguishes_changed_input_from_affected_documentation(self):
        result = analyze_changes(["docs/user-story.md"], self.mapping)
        self.assertEqual(result.changed_inputs, ("docs/user-story.md",))
        self.assertEqual(result.changed_outputs, ())
        self.assertEqual(result.affected_outputs, ("requirements.md",))

    def test_changed_output_is_not_misclassified_as_an_input(self):
        result = analyze_changes(["requirements.md"], self.mapping)
        self.assertEqual(result.changed_inputs, ())
        self.assertEqual(result.changed_outputs, ("requirements.md",))
        self.assertEqual(
            result.affected_outputs,
            ("architecture.md", "design-review.md", "impl-plan.md", "requirements.md"),
        )

    def test_explicit_implementation_paths_are_ignored(self):
        result = analyze_changes(["src/doc_sync/new_module.py", "tests/test_new.py"], self.mapping)
        self.assertEqual(result.ignored_inputs, ("src/doc_sync/new_module.py", "tests/test_new.py"))
        self.assertEqual(result.affected_outputs, ())

    def test_unmapped_documentation_path_escalates_without_guessing(self):
        with self.assertRaisesRegex(MappingError, "human review"):
            analyze_changes(["docs/new-official-page.md"], self.mapping)


if __name__ == "__main__":
    unittest.main()
