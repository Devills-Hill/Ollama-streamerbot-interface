"""Regression tests for the current llama.cpp adapter and model selection."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import llama_runtime


class LlamaCppBackendTests(unittest.TestCase):
    def test_docker_compose_enables_gguf_jinja_templates(self):
        compose = Path(__file__).resolve().parents[1] / "docker-compose.yml"
        self.assertRegex(compose.read_text(encoding="utf-8"), r"(?m)^\\s+- --jinja$")

    def test_selects_only_a_model_advertised_by_the_server(self):
        self.assertEqual(
            llama_runtime.select_loaded_model_id(["model-a", "model-b"], "model-b"),
            "model-b",
        )
        self.assertEqual(
            llama_runtime.select_loaded_model_id(["model-a", "model-b"], fallback_hint="model-b"),
            "model-b",
        )
        self.assertEqual(llama_runtime.select_loaded_model_id(["model-a", "model-b"]), "model-a")

    def test_model_selection_rejects_missing_configured_or_empty_inventory(self):
        with self.assertRaisesRegex(RuntimeError, "not loaded"):
            llama_runtime.select_loaded_model_id(["model-a"], "missing")
        with self.assertRaisesRegex(RuntimeError, "No llama.cpp model"):
            llama_runtime.select_loaded_model_id([])
        with self.assertRaisesRegex(RuntimeError, "invalid model list"):
            llama_runtime.select_loaded_model_id({"data": []})

    def test_evaluation_command_uses_local_url_and_persisted_sampling_options(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "evaluate.py"
            script.write_text("# local test runner", encoding="utf-8")
            output = Path(directory) / "report.json"
            command = llama_runtime.build_model_evaluation_command(
                str(script), "/usr/bin/python3", "http://127.0.0.1:8081/v1", str(output),
                {"temperature": 0.6, "top_p": 0.88, "top_k": 32,
                 "repeat_penalty": 1.08, "num_predict": 155},
            )
            self.assertEqual(command[:3], ["/usr/bin/python3", "-u", str(script.resolve())])
            self.assertIn("http://127.0.0.1:8081/v1", command)
            self.assertEqual(command[command.index("--temperature") + 1], "0.6")
            self.assertEqual(command[command.index("--max-tokens") + 1], "155")

    def test_evaluation_command_rejects_nonlocal_and_credentialed_urls(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "evaluate.py"
            script.write_text("# test", encoding="utf-8")
            for url in (
                "http://192.168.1.5:8081/v1",
                "https://127.0.0.1:8081/v1",
                "http://user:pass@localhost:8081/v1",
                "http://localhost:8081/v1?token=x",
            ):
                with self.subTest(url=url), self.assertRaises(ValueError):
                    llama_runtime.build_model_evaluation_command(
                        str(script), "python", url, str(Path(directory) / "report.json"), {}
                    )

    def test_evaluation_command_requires_existing_runner(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError):
                llama_runtime.build_model_evaluation_command(
                    str(Path(directory) / "missing.py"), "python",
                    "http://localhost:8081/v1", str(Path(directory) / "report.json"), {}
                )

    def test_extracts_and_validates_openai_compatible_assistant_text(self):
        payload = {"choices": [{"message": {"role": "assistant", "content": "  Hello!  "}}]}
        self.assertEqual(llama_runtime.llama_response_text(payload), "Hello!")
        for malformed in ({}, {"choices": []}, {"choices": [{"message": {"content": None}}]}):
            with self.subTest(payload=malformed), self.assertRaises(ValueError):
                llama_runtime.llama_response_text(malformed)

    @patch("llama_runtime.llama_chat_completion")
    def test_smoke_test_performs_generation_and_returns_assistant_text(self, completion):
        completion.return_value = {
            "choices": [{"message": {"role": "assistant", "content": "Hello from local inference"}}]
        }
        reply = llama_runtime.llama_smoke_test(
            "http://127.0.0.1:8081/v1", "test.gguf", {"temperature": 0.5}, timeout=12
        )
        self.assertEqual(reply, "Hello from local inference")
        completion.assert_called_once_with(
            "http://127.0.0.1:8081/v1", "test.gguf",
            [{"role": "user", "content": "For a connection check, reply with a short greeting."}],
            {"temperature": 0.5}, 12,
        )

    @patch("llama_runtime.requests.post")
    def test_chat_completion_uses_openai_endpoint_and_maps_generation_options(self, post):
        response = Mock(status_code=200)
        response.json.return_value = {"choices": [{"message": {"content": "ok"}}]}
        post.return_value = response
        result = llama_runtime.llama_chat_completion(
            "http://127.0.0.1:8081/v1/", "number5.gguf",
            [{"role": "user", "content": "hello"}],
            {"temperature": 0.6, "top_p": 0.8, "top_k": 32,
             "repeat_penalty": 1.15, "num_predict": 96, "num_ctx": 4096},
            30,
        )
        self.assertEqual(result["choices"][0]["message"]["content"], "ok")
        args, kwargs = post.call_args
        self.assertEqual(args[0], "http://127.0.0.1:8081/v1/chat/completions")
        self.assertEqual(kwargs["json"]["max_tokens"], 96)
        self.assertEqual(kwargs["json"]["top_k"], 32)
        self.assertNotIn("num_ctx", kwargs["json"])
        self.assertEqual(kwargs["timeout"], 30)

    @patch("llama_runtime.requests.post")
    def test_chat_completion_retries_without_optional_reasoning_extensions_on_400(self, post):
        rejected = Mock(status_code=400)
        accepted = Mock(status_code=200)
        accepted.json.return_value = {"choices": [{"message": {"content": "ok"}}]}
        post.side_effect = [rejected, accepted]
        result = llama_runtime.llama_chat_completion(
            "http://127.0.0.1:8081/v1", "model",
            [{"role": "user", "content": "hello"}], {}, 5,
        )
        self.assertEqual(result["choices"][0]["message"]["content"], "ok")
        self.assertIn("reasoning_effort", post.call_args_list[0].kwargs["json"])
        self.assertNotIn("reasoning_effort", post.call_args_list[1].kwargs["json"])


if __name__ == "__main__":
    unittest.main()
