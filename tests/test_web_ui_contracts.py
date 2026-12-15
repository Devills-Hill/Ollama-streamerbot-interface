"""Static UI contract checks for the V1.1 dashboard controls and accessibility hooks."""
from pathlib import Path
import unittest


class WebUIContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (Path(__file__).resolve().parents[1] / "web" / "index.html").read_text(encoding="utf-8")

    def test_primary_v11_controls_are_present(self):
        required_ids = (
            "configuration-overview-refresh",
            "configuration-overview",
            "advanced-settings-search",
            "advanced-settings-save",
            "settings-compatibility",
            "hardware-save",
            "profile-apply",
            "permissions-save",
            "emergency-stop-toggle",
            "update-refresh",
            "analytics-refresh",
            "capabilities-refresh",
            "backup-create",
            "setup-event-preview",
            "setup-event-preview-result",
            "security-access-status",
            "dashboard-token-rotate",
        )
        for element_id in required_ids:
            with self.subTest(element_id=element_id):
                self.assertIn(f'id="{element_id}"', self.html)

    def test_settings_overview_and_apply_timing_have_live_feedback(self):
        self.assertIn("Apply timing:", self.html)
        self.assertIn("function pendingAdvancedSettingChanges()", self.html)
        self.assertIn("function renderConfigurationOverview()", self.html)
        self.assertIn('id="configuration-overview-status"', self.html)
        self.assertIn('aria-live="polite"', self.html)

    def test_offline_setup_preview_uses_local_only_endpoint(self):
        self.assertIn('JSON.stringify({action:"offline_event_preview"})', self.html)
        self.assertIn("No public output, Streamer.bot action, viewer-history write or live stream-state change occurred.", self.html)
        self.assertIn('id="setup-event-preview"', self.html)

    def test_access_mode_capability_evidence_and_update_notes_are_visible(self):
        self.assertIn('id="security-access-status"', self.html)
        self.assertIn("Current access mode: LAN", self.html)
        self.assertIn("item.implementation_evidence", self.html)
        self.assertIn("result.recovery_method", self.html)
        self.assertIn("result.release_notes", self.html)

    def test_dashboard_contains_responsive_and_keyboard_accessibility_hooks(self):
        self.assertIn("@media", self.html)
        self.assertIn("max-width", self.html)
        self.assertIn('role="status"', self.html)
        self.assertIn('aria-live="polite"', self.html)


if __name__ == "__main__":
    unittest.main()
