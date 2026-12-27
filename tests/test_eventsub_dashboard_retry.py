from pathlib import Path
import unittest


class NativeEventSubDashboardRetryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (Path(__file__).resolve().parents[1] / "web/assets/js/app.js").read_text(encoding="utf-8")

    def test_retry_requests_are_single_flight_per_scope(self):
        self.assertIn("const nativeEventSubRetryRequests=new Set();", self.source)
        self.assertIn('if(nativeEventSubRetryRequests.has(key)||(key==="all-optional"&&nativeEventSubRetryRequests.size>0)||nativeEventSubRetryRequests.has("all-optional"))return;', self.source)
        self.assertIn("nativeEventSubRetryRequests.add(key);", self.source)
        self.assertIn("nativeEventSubRetryRequests.delete(key);", self.source)

    def test_retry_controls_are_disabled_while_submission_is_pending(self):
        self.assertIn('button.disabled=true;if(button.id==="twitch-eventsub-retry-required")', self.source)
        self.assertIn("button.disabled=prior[index].disabled;button.textContent=prior[index].text", self.source)

    def test_retained_delivery_recovery_is_available_and_single_request(self):
        self.assertIn('id="twitch-eventsub-retry-deliveries" disabled>Retry retained deliveries</button>', self.html)
        self.assertIn('api("/api/v1/twitch/eventsub/retry-deliveries"', self.source)
        self.assertIn('addEventListener("click",retryNativeEventSubDeliveries)', self.source)
        self.assertIn('notificationCount("pending_admissions")<1', self.source)

    def test_conflicts_are_reported_and_canonical_state_is_refreshed(self):
        self.assertIn('error.status===409?"Retry conflict: "', self.source)
        self.assertIn("try{await refreshRuntime()}catch(error)", self.source)


if __name__ == "__main__":
    unittest.main()
