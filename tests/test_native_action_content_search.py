from pathlib import Path
import unittest


class NativeActionContentSearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (Path(__file__).resolve().parents[1] / "web/assets/js/app.js").read_text(encoding="utf-8")

    def test_action_search_indexes_trigger_and_nested_subaction_definitions(self):
        self.assertIn('JSON.stringify(action.triggers||[])', self.source)
        self.assertIn('JSON.stringify(action.subactions||[])', self.source)
        self.assertIn('.toLocaleLowerCase().includes(query)', self.source)

    def test_action_search_keeps_group_filter(self):
        self.assertIn('return matches&&(!group||action.group===group)', self.source)

    def test_select_visible_uses_the_same_content_search_as_render(self):
        self.assertIn('state.actions.filter(a=>actionMatchesSearch(a,q,g))', self.source)
        self.assertNotIn('(a.name+" "+a.group+" "+a.id).toLowerCase().includes(q)', self.source)

    def test_manual_run_button_uses_one_consistent_safety_guard(self):
        self.assertIn('action.enabled===true&&!state.dirty&&!state.saveAllInFlight', self.source)
        self.assertIn('if(!canRunSelected())return;', self.source)
        self.assertIn('byId("actions-run").disabled=!canRunSelected()', self.source)


if __name__ == "__main__":
    unittest.main()
