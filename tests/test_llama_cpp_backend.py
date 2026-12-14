"""Regression tests for the llama.cpp inference adapter and GPU isolation."""
import unittest
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import streamerbot_ai


class LlamaCppBackendTests(unittest.TestCase):
    def test_docker_compose_enables_gguf_jinja_templates(self):
        compose = Path(__file__).resolve().parents[1] / "docker-compose.yml"
        self.assertRegex(compose.read_text(encoding="utf-8"), r"(?m)^\s+- --jinja$")

    @patch("llama_runtime.llama_chat_completion")
    def test_smoke_test_performs_generation_and_returns_assistant_text(self, completion):
        completion.return_value = {
            "choices": [{"message": {"role": "assistant", "content": "Hello from local inference"}}]
        }
        reply = streamerbot_ai.llama_smoke_test(
            "http://127.0.0.1:8081/v1", "test.gguf",
            {"temperature": 0.5}, timeout=12,
        )
        self.assertEqual(reply, "Hello from local inference")
        completion.assert_called_once_with(
            "http://127.0.0.1:8081/v1", "test.gguf",
            [{"role": "user", "content": "For a connection check, reply with a short greeting."}],
            {"temperature": 0.5}, 12,
        )

    @patch("streamerbot_ai.llama_chat_completion")
    def test_evaluation_command_uses_local_url_and_persisted_sampling_options(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "evaluate.py"
            script.write_text("# local test runner", encoding="utf-8")
            output = Path(directory) / "report.json"
            command = streamerbot_ai.build_model_evaluation_command(
                str(script), "/usr/bin/python3", "http://127.0.0.1:8081/v1", str(output),
                {"temperature": 0.6, "top_p": 0.88, "top_k": 32,
                 "repeat_penalty": 1.08, "num_predict": 155},
            )
            self.assertEqual(command[0], "/usr/bin/python3")
            self.assertEqual(command[1], "-u")
            self.assertEqual(command[2], str(script.resolve()))
            self.assertIn("--url", command)
            self.assertIn("http://127.0.0.1:8081/v1", command)
            self.assertIn("--output", command)
            self.assertIn(str(output.resolve()), command)
            self.assertEqual(command[command.index("--temperature") + 1], "0.6")
            self.assertEqual(command[command.index("--max-tokens") + 1], "155")

    def test_evaluation_command_rejects_nonlocal_and_credentialed_urls(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "evaluate.py"
            script.write_text("# test", encoding="utf-8")
            for url in ("http://192.168.1.5:8081/v1",
                        "https://127.0.0.1:8081/v1",
                        "http://user:pass@localhost:8081/v1",
                        "http://localhost:8081/v1?token=x"):
                with self.subTest(url=url), self.assertRaises(ValueError):
                    streamerbot_ai.build_model_evaluation_command(
                        str(script), "python", url, str(Path(directory) / "report.json"), {}
                    )

    def test_evaluation_command_requires_existing_runner(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError):
                streamerbot_ai.build_model_evaluation_command(
                    str(Path(directory) / "missing.py"), "python",
                    "http://localhost:8081/v1", str(Path(directory) / "report.json"), {}
                )

    @patch("llama_runtime.llama_chat_completion")
    def test_smoke_test_rejects_malformed_model_response(self, completion):
        completion.return_value = {"choices": []}
        with self.assertRaises(ValueError):
            streamerbot_ai.llama_smoke_test("http://127.0.0.1:8081/v1", "model", {}, 5)

    def test_extracts_openai_compatible_assistant_text(self):
        payload = {"choices": [{"message": {"role": "assistant", "content": "  Hello!  "}}]}
        self.assertEqual(streamerbot_ai.llama_response_text(payload), "Hello!")

    def test_rejects_malformed_chat_response(self):
        for payload in ({}, {"choices": []}, {"choices": [{"message": {"content": None}}]}):
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    streamerbot_ai.llama_response_text(payload)

    @patch("streamerbot_ai.requests.post")
    def test_chat_completion_uses_openai_endpoint_and_maps_generation_options(self, post):
        response = Mock()
        response.json.return_value = {"choices": [{"message": {"content": "ok"}}]}
        post.return_value = response
        result = streamerbot_ai.llama_chat_completion(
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

    def test_managed_server_command_pins_gpu_and_uses_loopback(self):
        command = streamerbot_ai.App.build_llama_server_command(
            "llama-server", "/models/number5.Q4_K_M.gguf", "GPU-2070",
            "127.0.0.1", 8081, 4096,
        )
        self.assertEqual(command[0], "llama-server")
        self.assertIn("--model", command)
        self.assertIn("--jinja", command)
        self.assertIn("/models/number5.Q4_K_M.gguf", command)
        self.assertEqual(command[command.index("--device") + 1], "CUDA0")
        self.assertEqual(command[command.index("--ctx-size") + 1], "4096")
        self.assertEqual(command[command.index("--host") + 1], "127.0.0.1")

    def test_managed_server_command_rejects_non_loopback_and_invalid_gpu(self):
        invalid = [
            ("0.0.0.0", "GPU-2070", 8081, 4096),
            ("192.168.1.5", "GPU-2070", 8081, 4096),
            ("127.0.0.1", "GPU-p4000", 8081, 4096),
            ("127.0.0.1", "", 8081, 4096),
            ("127.0.0.1", "GPU-2070", 0, 4096),
            ("127.0.0.1", "GPU-2070", 8081, 128),
        ]
        for host, gpu, port, context in invalid:
            with self.subTest(host=host, gpu=gpu, port=port, context=context):
                with self.assertRaises(ValueError):
                    streamerbot_ai.App.build_llama_server_command(
                        "llama-server", "/models/number5.gguf", gpu, host, port, context
                    )

    def test_managed_server_command_requires_absolute_model_path(self):
        with self.assertRaises(ValueError):
            streamerbot_ai.App.build_llama_server_command(
                "llama-server", "relative/model.gguf", "GPU-2070",
                "127.0.0.1", 8081, 4096,
            )

    @patch("streamerbot_ai.os.access", return_value=True)
    @patch("streamerbot_ai.Path.is_file", return_value=True)
    @patch("streamerbot_ai.shutil.which", return_value="/usr/local/bin/llama-server")
    def test_setup_check_reports_ready_with_executable_model_and_rtx(self, which, is_file, access):
        findings = streamerbot_ai.App.inspect_llama_setup(
            "llama-server", "/models/number5.gguf",
            [{"index": "0", "name": "NVIDIA GeForce RTX 2070 SUPER", "uuid": "GPU-rtx"}],
        )
        self.assertEqual(len(findings), 1)
        self.assertIn("Ready", findings[0])
        which.assert_called_once_with("llama-server")

    @patch("streamerbot_ai.os.access", return_value=True)
    @patch("streamerbot_ai.Path.is_file", return_value=False)
    @patch("streamerbot_ai.shutil.which", return_value=None)
    def test_setup_check_gives_actionable_failures_and_never_uses_p4000(self, which, is_file, access):
        findings = streamerbot_ai.App.inspect_llama_setup(
            "llama-server", "relative/model.bin",
            [{"index": "1", "name": "NVIDIA Quadro P4000", "uuid": "GPU-p4000"}],
        )
        joined = " ".join(findings)
        self.assertIn("executable not found", joined)
        self.assertIn("absolute file path", joined)
        self.assertIn("RTX 2070 SUPER not detected", joined)
        self.assertNotIn("Ready:", joined)

    def test_gpu_selection_returns_only_rtx_2070_super(self):
        devices = [
            {"index": "0", "name": "NVIDIA Quadro P4000", "memory_mib": "8192", "uuid": "GPU-p4000"},
            {"index": "1", "name": "NVIDIA GeForce RTX 2070 SUPER", "memory_mib": "8192", "uuid": "GPU-2070"},
        ]
        self.assertEqual(streamerbot_ai.App.select_inference_gpu(devices)["uuid"], "GPU-2070")

    def test_gpu_selection_never_falls_back_to_p4000(self):
        devices = [
            {"index": "0", "name": "NVIDIA Quadro P4000", "memory_mib": "8192", "uuid": "GPU-p4000"},
        ]
        self.assertIsNone(streamerbot_ai.App.select_inference_gpu(devices))

    def test_gpu_selection_fails_closed_when_no_matching_card(self):
        self.assertIsNone(streamerbot_ai.App.select_inference_gpu([]))
        self.assertIsNone(streamerbot_ai.App.select_inference_gpu([
            {"name": "NVIDIA GeForce RTX 3080", "uuid": "GPU-other"}
        ]))


if __name__ == "__main__":
    unittest.main()
