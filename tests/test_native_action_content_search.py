from pathlib import Path
import unittest


class NativeActionContentSearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (Path(__file__).resolve().parents[1] / "web/assets/js/app.js").read_text(encoding="utf-8")

    def test_action_search_indexes_trigger_and_nested_subaction_definitions(self):
        self.assertIn('JSON.stringify(a.triggers||[])', self.source)
        self.assertIn('JSON.stringify(a.subactions||[])', self.source)
        self.assertIn('.toLocaleLowerCase().includes(query)', self.source)

    def test_action_search_keeps_group_filter(self):
        self.assertIn('(!picker.value||a.group===picker.value)', self.source)


if __name__ == "__main__":
    unittest.main()
