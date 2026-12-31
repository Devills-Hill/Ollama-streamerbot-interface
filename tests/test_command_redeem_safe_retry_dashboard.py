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
        self.assertIn('candidates.slice(0,100)', self.script)
        self.assertIn('"event_fingerprint": hashlib.sha256(event_id.encode("utf-8")).hexdigest()[:24]', (ROOT / "command_redeem_service.py").read_text(encoding="utf-8"))
        self.assertIn('Retry this delivery safely', self.script)
        self.assertIn('entry.event_fingerprint===item.event_fingerprint', self.script)

    def test_history_explains_outcomes_and_only_marks_live_safe_candidates_retryable(self):
        self.assertIn('const guidance={admitted:', self.script)
        self.assertIn('handler_failed:"The handler ran but reported a failure. Review side effects before any manual replay', self.script)
        self.assertIn('candidate?"Safe retry available"', self.script)
        self.assertIn('"Manual review required"', self.script)
        self.assertIn('"No retry required"', self.script)
        self.assertIn('if(guidance[outcome])row.title=guidance[outcome]', self.script)

    def test_safe_retry_lifecycle_metrics_are_rendered_and_warn_before_expiry(self):
        service = (ROOT / "command_redeem_service.py").read_text(encoding="utf-8")
        self.assertIn('"safe_retry_grants": len(retry_expiries)', service)
        self.assertIn('"safe_retry_expiring_within_60s":', service)
        self.assertIn('"safe_retry_expired_total": self._safe_retry_expired_count', service)
        self.assertIn('"safe_retry_evicted_total": self._safe_retry_evicted_count', service)
        self.assertIn('retryExpiring+" safe retry grant(s) expiring soon"', self.script)
        self.assertIn('next expiry "+retryNext', self.script)

    def test_safe_retry_candidates_explain_the_original_failure(self):
        service = (ROOT / "command_redeem_service.py").read_text(encoding="utf-8")
        self.assertIn('str(result)[:80],', service)
        self.assertIn('"reason": (grant[5] if len(grant) > 5', service)
        self.assertIn('reasonLabels={rng_failed:', self.script)
        self.assertIn('Random-value storage failed', self.script)
        self.assertIn('Random-value store unavailable', self.script)

    def test_retry_action_uses_existing_safe_retry_endpoint(self):
        self.assertIn('/api/v1/commands-redeems/retry-safe-delivery', self.script)
        self.assertIn('JSON.stringify({provider_event_id:item.provider_event_id})', self.script)
        self.assertIn('button.textContent=retrying?"Retry in progress…":"Retry safely"', self.script)
        self.assertIn('button.disabled=busy||retrying', self.script)
        self.assertIn('status("Safe retry queued ("+result.outcome+")', self.script)
        self.assertIn('await load()', self.script)
        self.assertIn('historyRecords=data.dispatch_history?.records||[]', self.script)
        self.assertIn('finally{busy=false;renderSafeRetryCandidates(dispatchHealth?.safe_retry_candidates);}', self.script)


if __name__ == "__main__":
    unittest.main()
