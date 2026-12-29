"""Dashboard contract tests for native command/redeem operator diagnostics."""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class CommandRedeemDashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "web/assets/js/commands-redeems.js").read_text(
            encoding="utf-8"
        )

    def test_discovered_commands_use_native_account_scoped_profile_identity(self):
        self.assertIn(
            'return "twitch:"+nativeBroadcasterId+":command:"+slug;',
            self.source,
        )
        self.assertIn(
            'return "legacy:command-name:"+slug+',
            self.source,
        )
        self.assertNotIn('return "streamerbot:command-name:', self.source)

    def test_history_safe_retry_matches_case_insensitive_profile_identity(self):
        self.assertIn(
            'const sameProfileIdentity=(left,right)=>typeof left==="string"&&typeof right==="string"&&left.toLowerCase()===right.toLowerCase();',
            self.source,
        )
        self.assertIn(
            'entry&&entry.event_fingerprint===item.event_fingerprint&&sameProfileIdentity(entry.profile_id,profileId)',
            self.source,
        )

    def test_profile_rows_render_retry_safety_classification(self):
        self.assertIn('safe_after_repair:"safe to retry after repair"', self.source)
        self.assertIn('manual_review:"manual review before retry"', self.source)
        self.assertIn('not_applicable:"no retry required"', self.source)
        self.assertIn('+" · "+retrySafety', self.source)

    def test_retry_safety_is_allowlisted_before_display(self):
        self.assertIn(
            'Object.prototype.hasOwnProperty.call(retrySafetyLabels,diagnostic.retry_safety)',
            self.source,
        )
        self.assertIn('"retry safety unknown"', self.source)
        self.assertIn('diagnostic.last_outcome_guidance.slice(0,320)', self.source)


if __name__ == "__main__":
    unittest.main()

    def test_dashboard_health_displays_provider_retry_after_advisory(self):
        source = (ROOT / "web/assets/js/command-redeem-health.js").read_text(
            encoding="utf-8"
        )
        self.assertIn("last_provider_retry_after_seconds", source)
        self.assertIn("Provider requested a retry wait of ", source)
        self.assertIn("no automatic retry is scheduled", source)
        self.assertIn("profile.last_provider_retry_after_seconds <= 86400", source)

