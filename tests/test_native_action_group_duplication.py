from pathlib import Path
import unittest


class NativeActionGroupDuplicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (Path(__file__).resolve().parents[1] / "web/assets/js/app.js").read_text(encoding="utf-8")

    def test_group_duplication_regenerates_ids_in_both_condition_branches(self):
        self.assertIn("if(Array.isArray(step.children))step.children.forEach(regenerate)", self.source)
        self.assertIn("if(Array.isArray(step.else_children))step.else_children.forEach(regenerate)", self.source)

    def test_group_duplication_checks_all_generated_ids_against_existing_store(self):
        self.assertIn("const reserved={action:new Set(),trigger:new Set(),step:new Set()}", self.source)
        self.assertIn("if(!reserved[kind].has(id.toLowerCase()))", self.source)
        self.assertIn("for(let attempt=0;attempt<32;attempt++)", self.source)

    def test_group_duplication_keeps_recursive_regeneration_for_nested_conditions(self):
        self.assertIn("const regenerate=step=>{step.id=", self.source)
        self.assertIn("clone.subactions.forEach(regenerate)", self.source)


if __name__ == "__main__":
    unittest.main()
