"""Regression tests for the UI-independent llama.cpp runtime helpers."""

import tempfile
import unittest

import requests
from pathlib import Path
from unittest.mock import Mock, patch

from llama_runtime import (
    build_model_evaluation_command, llama_chat_completion, llama_response_text,
    select_loaded_model_id,
)


class LlamaRuntimeTests(unittest.TestCase):
    def test_model_selection_uses_only_ids_advertised_by_loaded_server(self):
        loaded = ["/models/Qwen3.5-9B-Q4_K_M.gguf"]
        self.assertEqual(select_loaded_model_id(loaded), loaded[0])
        self.assertEqual(
            select_loaded_model_id(loaded, fallback_hint=loaded[0]),
            loaded[0],
        )
        # A legacy GGUF filename is not the same thing as llama.cpp's API model ID.
        self.assertEqual(
            select_loaded_model_id(loaded, fallback_hint="Qwen3.5-9B-Q4_K_M.gguf"),
            loaded[0],
        )
        with self.assertRaisesRegex(RuntimeError, "not loaded"):
            select_loaded_model_id(loaded, configured_model="missing-model")
        with self.assertRaisesRegex(RuntimeError, "No llama.cpp model"):
            select_loaded_model_id([])

    def test_extracts_assistant_response_text(self):
        self.assertEqual(
            llama_response_text({"choices": [{"message": {"content": "  Hello chat!  "}}]}),
            "Hello chat!",
        )

    def test_rejects_empty_user_facing_content_even_when_reasoning_is_present(self):
        payload = {"choices": [{"finish_reason": "length", "message": {
            "content": "", "reasoning_content": "private reasoning trace"
        }}]}
        with self.assertRaisesRegex(ValueError, "no user-facing assistant text"):
            llama_response_text(payload)

    def test_rejects_malformed_response_envelopes(self):
        for payload in (None, {}, {"choices": []}, {"choices": [{"message": {}}]}):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                llama_response_text(payload)

    @patch("llama_runtime.requests.post")
    def test_completion_uses_loopback_openai_compatible_endpoint(self, post):
        response = Mock()
        response.json.return_value = {"choices": [{"message": {"content": "Ready"}}]}
        post.return_value = response
        result = llama_chat_completion(
            "http://127.0.0.1:8081/v1",
            "nr5-model",
            [{"role": "user", "content": "Hello"}],
            {"temperature": 0.6, "num_predict": 90},
            12,
        )
        self.assertEqual(result["choices"][0]["message"]["content"], "Ready")
        post.assert_called_once()
        args, kwargs = post.call_args
        self.assertEqual(args[0], "http://127.0.0.1:8081/v1/chat/completions")
        self.assertEqual(kwargs["json"]["model"], "nr5-model")
        self.assertEqual(kwargs["json"]["temperature"], 0.6)
        self.assertEqual(kwargs["json"]["reasoning_effort"], "none")
        self.assertEqual(kwargs["json"]["chat_template_kwargs"], {"enable_thinking": False})
        self.assertEqual(kwargs["timeout"], 12)

    @patch("llama_runtime.requests.post")
    def test_completion_closes_successful_response_after_json_decode(self, post):
        response = Mock()
        response.json.return_value = {"choices": [{"message": {"content": "Ready"}}]}
        post.return_value = response

        result = llama_chat_completion(
            "http://127.0.0.1:8081/v1", "nr5-model",
            [{"role": "user", "content": "Hello"}], {}, 5,
        )

        self.assertEqual(result["choices"][0]["message"]["content"], "Ready")
        response.raise_for_status.assert_called_once_with()
        response.json.assert_called_once_with()
        response.close.assert_called_once_with()

    @patch("llama_runtime.requests.post")
    def test_completion_closes_error_response_when_status_check_fails(self, post):
        response = Mock()
        response.raise_for_status.side_effect = requests.HTTPError("server error")
        post.return_value = response

        with self.assertRaises(requests.HTTPError):
            llama_chat_completion(
                "http://127.0.0.1:8081/v1", "nr5-model",
                [{"role": "user", "content": "Hello"}], {}, 5,
            )

        response.close.assert_called_once_with()
        response.json.assert_not_called()

    @patch("llama_runtime.requests.post")
    def test_completion_closes_response_when_json_decode_fails(self, post):
        response = Mock()
        response.json.side_effect = ValueError("invalid JSON")
        post.return_value = response

        with self.assertRaisesRegex(ValueError, "invalid JSON"):
            llama_chat_completion(
                "http://127.0.0.1:8081/v1", "nr5-model",
                [{"role": "user", "content": "Hello"}], {}, 5,
            )

        response.close.assert_called_once_with()

    @patch("llama_runtime.requests.post")
    def test_completion_closes_rejected_response_before_compatibility_retry(self, post):
        rejected = Mock()
        rejected.status_code = 400
        accepted = Mock()
        accepted.status_code = 200
        accepted.json.return_value = {"choices": [{"message": {"content": "Ready"}}]}
        post.side_effect = [rejected, accepted]

        result = llama_chat_completion(
            "http://127.0.0.1:8081/v1",
            "nr5-model",
            [{"role": "user", "content": "Hello"}],
            {},
            5,
        )

        self.assertEqual(result["choices"][0]["message"]["content"], "Ready")
        rejected.close.assert_called_once_with()
        self.assertEqual(post.call_count, 2)
        first_payload = post.call_args_list[0].kwargs["json"]
        retry_payload = post.call_args_list[1].kwargs["json"]
        self.assertIn("reasoning_effort", first_payload)
        self.assertIn("chat_template_kwargs", first_payload)
        self.assertNotIn("reasoning_effort", retry_payload)
        self.assertNotIn("chat_template_kwargs", retry_payload)

    @patch("llama_runtime.requests.post")
    def test_completion_allows_only_explicitly_trusted_internal_host(self, post):
        response = Mock()
        response.json.return_value = {"choices": [{"message": {"content": "Ready"}}]}
        post.return_value = response
        llama_chat_completion(
            "http://llama:8080/v1",
            "nr5-model",
            [{"role": "user", "content": "Hello"}],
            {},
            5,
            allowed_hosts={"llama"},
        )
        self.assertEqual(post.call_args.args[0], "http://llama:8080/v1/chat/completions")
        with self.assertRaises(ValueError):
            llama_chat_completion(
                "http://untrusted-host/v1",
                "nr5-model",
                [{"role": "user", "content": "Hello"}],
                {},
                5,
                allowed_hosts={"llama"},
            )

    def test_evaluation_launcher_uses_the_same_strict_local_v1_url_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "evaluate.py"
            script.write_text("# local test runner\\n", encoding="utf-8")
            command = build_model_evaluation_command(
                str(script), "python", "http://127.0.0.1:8081/v1",
                str(Path(directory) / "report.json"), {},
            )
            self.assertEqual(command[command.index("--url") + 1], "http://127.0.0.1:8081/v1")
            for invalid in (
                "http://127.0.0.1:8081/admin",
                "http://127.0.0.1:8081/v1/extra",
                "http://127.0.0.1:99999/v1",
                "http://127.0.0.1:bad/v1",
                "http://127.0.0.1/v1?x=1",
            ):
                with self.subTest(url=invalid), self.assertRaises(ValueError):
                    build_model_evaluation_command(
                        str(script), "python", invalid,
                        str(Path(directory) / "report.json"), {},
                    )

    @patch("llama_runtime.requests.post")
    def test_completion_rejects_invalid_timeouts_before_network_request(self, post):
        for timeout in (True, False, 0, -1, 601, 10 ** 10000, float("nan"), float("inf"), "5", None):
            with self.subTest(timeout=timeout), self.assertRaisesRegex(ValueError, "timeout"):
                llama_chat_completion(
                    "http://127.0.0.1:8081/v1", "nr5-model",
                    [{"role": "user", "content": "Hello"}], {}, timeout,
                )
        post.assert_not_called()

    @patch("llama_runtime.requests.post")
    def test_completion_accepts_finite_fractional_timeout_within_runtime_bounds(self, post):
        response = Mock()
        response.json.return_value = {"choices": [{"message": {"content": "Ready"}}]}
        post.return_value = response
        llama_chat_completion(
            "http://127.0.0.1:8081/v1", "nr5-model",
            [{"role": "user", "content": "Hello"}], {}, 1.5,
        )
        self.assertEqual(post.call_args.kwargs["timeout"], 1.5)

    def test_completion_rejects_remote_inference_endpoint(self):
        with self.assertRaises(ValueError):
            llama_chat_completion(
                "http://example.com/v1",
                "nr5-model",
                [{"role": "user", "content": "Hello"}],
                {},
                2,
            )


if __name__ == "__main__":
    unittest.main()
