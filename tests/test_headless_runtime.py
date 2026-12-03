"""Offline tests for the Docker headless chatbot orchestration."""

import tempfile
import unittest
from unittest.mock import Mock, patch
from pathlib import Path

from headless_runtime import HeadlessChatbotRuntime


class HeadlessRuntimeTests(unittest.TestCase):
    def make_runtime(self):
        return HeadlessChatbotRuntime(
            settings_provider=lambda: {
                "bot_login": "saint_prototype_nr5",
                "stream_url": "ws://host.docker.internal:8080/",
            },
            llama_url="http://llama:8080/v1",
            data_dir=Path(tempfile.gettempdir()),
        )

    def test_only_addressed_chat_triggers_generation_while_live(self):
        runtime = self.make_runtime()
        runtime.connected.set()
        runtime.stream_live.set()
        runtime._generate_and_send = Mock()
        runtime._handle_event({
            "source": "Twitch",
            "type": "ChatMessage",
            "data": {"user": {"login": "viewer", "name": "Viewer"}, "message": {"text": "hello chat"}},
        }, 0)
        runtime._generate_and_send.assert_not_called()
        runtime._handle_event({
            "source": "Twitch",
            "type": "ChatMessage",
            "data": {"user": {"login": "viewer", "name": "Viewer"}, "message": {"text": "hello @saint_prototype_nr5"}},
        }, 0)
        runtime._generate_and_send.assert_called_once()

    def test_replies_to_direct_reply_target_but_not_thread_root(self):
        runtime = self.make_runtime()
        runtime.connected.set()
        runtime.stream_live.set()
        runtime._generate_and_send = Mock()
        runtime._handle_event({
            "source": "Twitch",
            "type": "ChatMessage",
            "data": {
                "user": {"login": "viewer"},
                "message": {"text": "I agree"},
                "reply": {"userLogin": "saint_prototype_nr5", "threadUserLogin": "another_viewer"},
            },
        }, 0)
        runtime._generate_and_send.assert_called_once()

    def test_ignores_test_and_internal_messages(self):
        runtime = self.make_runtime()
        runtime.connected.set()
        runtime.stream_live.set()
        runtime._generate_and_send = Mock()
        for data in (
            {"isTest": True, "user": {"login": "viewer"}, "text": "@saint_prototype_nr5"},
            {"meta": {"internal": True}, "user": {"login": "viewer"}, "text": "@saint_prototype_nr5"},
        ):
            runtime._handle_event({"source": "Twitch", "type": "ChatMessage", "data": data}, 0)
        runtime._generate_and_send.assert_not_called()

    def test_stream_boundaries_invalidate_pending_session_generation(self):
        runtime = self.make_runtime()
        runtime._handle_event({"source": "Twitch", "type": "StreamOnline", "data": {}}, 0)
        self.assertTrue(runtime.stream_live.is_set())
        generation = runtime.session_generation
        runtime._handle_event({"source": "Twitch", "type": "StreamOffline", "data": {}}, generation)
        self.assertFalse(runtime.stream_live.is_set())
        self.assertGreater(runtime.session_generation, generation)

    def test_actions_require_global_switch_allowlist_confirmation_and_cooldown(self):
        runtime = self.make_runtime()
        settings = {
            "action_execution_enabled": True,
            "action_allowlist_json": '["safe-action-id"]',
            "action_cooldown_seconds": 60,
        }
        runtime.settings_provider = lambda: settings
        runtime.capabilities = {
            "GetActions": {"status": "ok", "actions": [
                {"id": "safe-action-id", "name": "Harmless test", "enabled": True},
            ]},
        }
        runtime.connection = Mock()
        runtime.connection.connected = __import__("threading").Event()
        runtime.connection.connected.set()
        runtime.connection.request.return_value = {"status": "ok"}
        with self.assertRaises(PermissionError):
            runtime.execute_allowed_action("safe-action-id", "wrong")
        response = runtime.execute_allowed_action("safe-action-id", "RUN safe-action-id")
        self.assertEqual(response["status"], "ok")
        runtime.connection.request.assert_called_once_with(
            "DoAction", timeout=15, action={"id": "safe-action-id"}, args={},
        )
        with self.assertRaises(PermissionError):
            runtime.execute_allowed_action("safe-action-id", "RUN safe-action-id")

    def test_actions_reject_unallowlisted_or_disabled_execution(self):
        runtime = self.make_runtime()
        runtime.settings_provider = lambda: {
            "action_execution_enabled": False,
            "action_allowlist_json": '["other-id"]',
            "action_cooldown_seconds": 60,
        }
        with self.assertRaises(PermissionError):
            runtime.execute_allowed_action("safe-action-id", "RUN safe-action-id")
        runtime.settings_provider = lambda: {
            "action_execution_enabled": True,
            "action_allowlist_json": '["other-id"]',
            "action_cooldown_seconds": 60,
        }
        with self.assertRaises(PermissionError):
            runtime.execute_allowed_action("safe-action-id", "RUN safe-action-id")

    def test_viewer_notes_are_included_only_for_matching_stable_id(self):
        runtime = self.make_runtime()
        runtime.connected.set()
        runtime.stream_live.set()
        runtime.connection = Mock()
        with tempfile.TemporaryDirectory() as directory:
            runtime.viewer_memory_file = Path(directory) / "viewer_memory.json"
            runtime.viewer_memory_file.write_text(
                '{"123456":{"preferred_name":"Ada","interests":["robotics"]}}',
                encoding="utf-8",
            )
            settings = {"viewer_memory_enabled": True}
            with patch("headless_runtime.llama_chat_completion", return_value={"choices": [{"message": {"content": "Hello"}}]}) as completion, \
                 patch("headless_runtime.llama_response_text", return_value="Hello"), \
                 patch.object(runtime, "_model_id", return_value="nr5-model"):
                runtime._generate_and_send_inner("Ada", "hello", settings, 0, "123456")
                matching_prompt = completion.call_args.args[2][0]["content"]
                self.assertIn('"preferred_name": "Ada"', matching_prompt)
                runtime._generate_and_send_inner("Other", "hello", settings, 0, "999999")
                unrelated_prompt = completion.call_args.args[2][0]["content"]
                self.assertNotIn('"preferred_name": "Ada"', unrelated_prompt)

    def test_generation_status_is_cleared_even_when_inference_fails(self):
        runtime = self.make_runtime()
        with patch.object(runtime, "_generate_and_send_inner", side_effect=RuntimeError("offline")):
            with self.assertRaises(RuntimeError):
                runtime._generate_and_send("Viewer", "hello", {}, 0)
        snapshot = runtime.snapshot()
        self.assertFalse(snapshot["generation_active"])
        self.assertEqual(snapshot["current_viewer"], "")

    def test_generation_is_discarded_after_session_changes(self):
        runtime = self.make_runtime()
        runtime.connected.set()
        runtime.stream_live.set()
        runtime.connection = Mock()
        runtime._generate_and_send = HeadlessChatbotRuntime._generate_and_send.__get__(runtime)
        with patch("headless_runtime.llama_chat_completion", return_value={"choices": [{"message": {"content": "Hello"}}]}), \
             patch("headless_runtime.llama_response_text", return_value="Hello"), \
             patch.object(runtime, "_model_id", return_value="nr5-model"), \
             patch.object(runtime.connection, "request") as send:
            runtime.session_generation = 2
            runtime._generate_and_send("Viewer", "@saint_prototype_nr5 hi", {
                "bot_login": "saint_prototype_nr5",
            }, generation=1)
        send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
