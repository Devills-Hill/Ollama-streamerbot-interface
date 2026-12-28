"""Contract tests for operator-visible safe native dispatch recovery."""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class SafeRetryDashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = (ROOT / "web/assets/js/commands-redeems.js").read_text(
            encoding="utf-8"
        )
        cls.html = (ROOT / "web/index.html").read_text(encoding="utf-8")
        cls.api = (ROOT / "webapp.py").read_text(encoding="utf-8")

    def test_dashboard_renders_bounded_safe_retry_candidates(self):
        self.assertIn('id="commands-redeems-safe-retries"', self.html)
        self.assertIn('safe_retry_candidates(limit=100)', self.api)
        self.assertIn('renderSafeRetryCandidates(dispatchHealth?.safe_retry_candidates)', self.script)
        self.assertIn('items.slice(0,100)', self.script)

    def test_retry_action_uses_existing_safe_retry_endpoint(self):
        self.assertIn('/api/v1/commands-redeems/retry-safe-delivery', self.script)
        self.assertIn('JSON.stringify({provider_event_id:item.provider_event_id})', self.script)
        self.assertIn('button.textContent="Retry safely"', self.script)
        self.assertIn('await loadProfiles()', self.script)
        self.assertIn('finally{busy=false;renderSafeRetryCandidates(dispatchHealth?.safe_retry_candidates);}', self.script)


if __name__ == "__main__":
    unittest.main()
