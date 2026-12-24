"""Runtime integration tests for the metadata-only native command observer."""
import unittest
from unittest.mock import Mock, patch

from headless_runtime import HeadlessChatbotRuntime


class _ProfileStore:
    def snapshot(self):
        return {
            "profiles": [{
                "kind": "command",
                "id": "streamerbot:command:42",
                "display_name": "!hello",
                "enabled": True,
                "reaction_mode": "fixed_response",
            }]
        }


class NativeCommandRuntimeObservationTests(unittest.TestCase):
    def make_runtime(self):
        runtime = HeadlessChatbotRuntime.__new__(HeadlessChatbotRuntime)
        runtime.capabilities = {
            "GetCommands": {
                "status": "ok",
                "commands": [{"id": "42", "name": "!hello"}],
            }
        }
        runtime.command_redeem_profile_store = _ProfileStore()
        runtime.on_log = Mock()
        runtime._log = runtime.on_log
        return runtime

    def test_command_event_is_observed_and_only_bounded_metadata_is_logged(self):
        runtime = self.make_runtime()
        payload = {
            "command": "!hello",
            "message": "viewer supplied private text",
        }

        runtime._observe_native_command_event(payload)

        logged = " ".join(str(call.args[0]) for call in runtime.on_log.call_args_list)
        self.assertIn("observed and correlated", logged)
        self.assertIn("streamerbot:command:42", logged)
        self.assertNotIn("viewer supplied private text", logged)
        self.assertIn("no response sent", logged)

    def test_command_event_short_circuits_generic_event_reaction_pipeline(self):
        runtime = self.make_runtime()
        runtime._observe_native_command_event = Mock()
        with patch("headless_runtime.classify_headless_event_route") as classify:
            runtime._handle_event({
                "source": "Command",
                "type": "Triggered",
                "data": {"command": "!hello", "message": "untrusted"},
            }, generation=1)

        runtime._observe_native_command_event.assert_called_once_with(
            {"command": "!hello", "message": "untrusted"}
        )
        classify.assert_not_called()

    def test_non_object_command_payload_is_rejected_without_generic_fallback(self):
        runtime = self.make_runtime()
        runtime._observe_native_command_event = Mock()
        runtime._log = Mock()
        with patch("headless_runtime.classify_headless_event_route") as classify:
            runtime._handle_event({
                "source": "Command",
                "type": "Triggered",
                "data": "not-an-object",
            }, generation=1)

        runtime._observe_native_command_event.assert_not_called()
        runtime._log.assert_called_once()
        classify.assert_not_called()


if __name__ == "__main__":
    unittest.main()
