import json
import tempfile
import unittest
from pathlib import Path

from doc_sync.mapping import MappingError, SyncMap


class MappingTests(unittest.TestCase):
    def setUp(self):
        self.path = Path("docs/sync-map.yml")

    def test_loads_reviewed_relationships(self):
        mapping = SyncMap.load(self.path)
        self.assertEqual(mapping.targets_for("docs/user-story.md"), ("requirements.md",))
        self.assertIsNone(mapping.targets_for("unknown.md"))

    def test_missing_mapping_file_fails_closed(self):
        with self.assertRaises(MappingError):
            SyncMap.load("docs/not-a-sync-map.yml")

    def test_duplicate_source_is_ambiguous(self):
        data = {
            "schema_version": 1,
            "ignored_prefixes": [],
            "outputs": ["requirements.md"],
            "relationships": [
                {"source": "story.md", "outputs": ["requirements.md"]},
                {"source": "story.md", "outputs": ["requirements.md"]},
            ],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "map.yml"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(MappingError, "Ambiguous"):
                SyncMap.load(path)

    def test_duplicate_json_fields_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "map.yml"
            path.write_text(
                '{"schema_version":1,"schema_version":1,"ignored_prefixes":[],'
                '"outputs":["requirements.md"],"relationships":['
                '{"source":"story.md","outputs":["requirements.md"]}]}',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(MappingError, "Duplicate"):
                SyncMap.load(path)

    def test_windows_drive_and_path_traversal_are_rejected(self):
        data = {
            "schema_version": 1,
            "ignored_prefixes": [],
            "outputs": ["C:/private.md"],
            "relationships": [
                {"source": "../story.md", "outputs": ["C:/private.md"]}
            ],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "map.yml"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(MappingError, "Invalid"):
                SyncMap.load(path)


if __name__ == "__main__":
    unittest.main()
