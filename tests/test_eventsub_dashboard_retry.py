from pathlib import Path
import unittest


class NativeEventSubDashboardRetryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (Path(__file__).resolve().parents[1] / "web/assets/js/app.js").read_text(encoding="utf-8")
        cls.health_source = (Path(__file__).resolve().parents[1] / "web/assets/js/native-twitch-health.js").read_text(encoding="utf-8")
        cls.html = (Path(__file__).resolve().parents[1] / "web/index.html").read_text(encoding="utf-8")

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

    def test_retry_telemetry_is_rendered_in_native_health_panel(self):
        for label in (
            "EventSub retry attempts",
            "EventSub retry admissions",
            "EventSub last retry outcome",
            "EventSub last retry attempt",
            "EventSub last retry success",
            "EventSub pending batch size",
        ):
            with self.subTest(label=label):
                self.assertIn(label, self.health_source)

    def test_required_chat_retry_control_reflects_active_scheduler_state(self):
        self.assertIn('const requiredRetryActive = ["scheduled", "manual_pending", "running"].includes(requiredRetryStatus);', self.health_source)
        self.assertIn('requiredRetryStatus === "running"', self.health_source)
        self.assertIn('requiredRetryStatus === "manual_pending"', self.health_source)
        self.assertIn('requiredRetryActive ? requiredRetryLabel : "Retry required chat subscription"', self.health_source)
        self.assertIn('{ required_chat: true }, requiredRetryActive', self.health_source)

    def test_revocation_rows_render_live_retry_state_and_outcome(self):
        for value in (
            "Not queued", "Scheduled", "Queued", "Running", "Blocked",
            "Attempts exhausted", "Stopped", "last ", "retryLast",
            "item.retry.attempts", "item.retry.last.outcome",
        ):
            self.assertIn(value, self.health_source)
        self.assertIn('item.retry.status', self.health_source)

    def test_revocation_rows_offer_targeted_recovery_after_permissions_are_restored(self):
        self.assertIn('revocations.filter(item => item.resolved !== true && item.family !== "required"', self.health_source)
        self.assertIn('family: item.family, event_type: item.type', self.health_source)
        self.assertIn('"Retry " + item.type', self.health_source)
        self.assertIn('api("/api/v1/twitch/eventsub/retry"', self.health_source)

    def test_bulk_optional_retry_disables_only_when_all_unavailable_are_active(self):
        self.assertIn('const optionalRetryQueued = count(subscriptionRecovery.optional_retry_queued) || 0;', self.health_source)
        self.assertIn('const allOptionalRetriesActive = optionalRetryQueued >= subscriptionRecovery.optional_unavailable;', self.health_source)
        self.assertIn('"All unavailable optional subscriptions already queued"', self.health_source)
        self.assertIn('{}, allOptionalRetriesActive', self.health_source)

    def test_targeted_optional_retry_controls_reflect_active_scheduler_state(self):
        self.assertIn('const retryActive = ["scheduled", "manual_pending", "running"].includes(retryStatus);', self.health_source)
        self.assertIn('"Retry running · " + item.type', self.health_source)
        self.assertIn('"Retry queued · " + item.type', self.health_source)
        self.assertIn('"Retry scheduled · " + item.type', self.health_source)
        self.assertIn('{ family: item.family, event_type: item.type },', self.health_source)
        self.assertIn('      retryActive\n     );', self.health_source)

    def test_resolved_revocations_are_audit_only_and_hide_retry_controls(self):
        self.assertIn('Resolved · subscription restored', self.health_source)
        self.assertIn('item.resolved !== true', self.health_source)
        self.assertIn('item.resolved_at', self.health_source)
        self.assertIn('item.resolved === true', self.health_source)

    def test_subscription_revocation_recovery_guidance_is_allow_listed(self):
        for label in (
            "Reconnect Twitch account",
            "Restore subscription access",
            "Restore moderator access",
            "Update subscription version",
            "Automatic retry scheduled",
            "Manual review required",
        ):
            self.assertIn(label, self.health_source)
        self.assertIn('"automatic_retry", "manual_review"', self.health_source)

    def test_subscription_revocations_are_visible_and_bounded(self):
        self.assertIn('"Recent subscription revocations"', self.health_source)
        self.assertIn('"Recent EventSub subscription revocations"', self.health_source)
        self.assertIn('health.subscription_revocations.length > 16', self.health_source)
        self.assertIn('item.status.length <= 40', self.health_source)

    def test_validated_health_preserves_cooldown_revocations_and_history_storage(self):
        self.assertIn("chat_delivery_cooldown: health.chat_delivery_cooldown", self.health_source)
        self.assertIn("subscription_revocations: health.subscription_revocations", self.health_source)
        self.assertIn("recovery_history_storage: historyStorage", self.health_source)

    def test_chat_cooldown_health_contract_is_bounded_and_typed(self):
        self.assertIn('typeof chatCooldown.active !== "boolean"', self.health_source)
        self.assertIn('typeof chatCooldown.remaining_seconds !== "number"', self.health_source)
        self.assertIn("chatCooldown.remaining_seconds > 86400", self.health_source)
        self.assertIn("Number.isFinite(chatCooldown.remaining_seconds)", self.health_source)

    def test_retry_telemetry_contract_rejects_unsafe_values(self):
        self.assertIn('"retry_attempts", "retry_admitted", "pending_admission_batch_size"', self.health_source)
        self.assertIn('["idle", "admitted", "backpressured", "callback_error", "unknown"]', self.health_source)
        self.assertIn('["retry_last_attempt_at", "retry_last_success_at"]', self.health_source)
        self.assertIn('Number.isFinite(admission[key]) && admission[key] >= 0', self.health_source)


if __name__ == "__main__":
    unittest.main()
