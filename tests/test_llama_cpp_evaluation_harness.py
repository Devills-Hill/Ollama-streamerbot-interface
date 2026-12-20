"""Unit tests for the repeatable local llama.cpp model evaluation harness."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import requests

from tools.evaluate_llama_cpp_models import (
    EVALUATION_CASES, build_generation_options, discover_model_profile, discover_models,
    build_evaluation_report, run_case, summarize_model_results, write_report_atomically,
)


class LlamaCppEvaluationHarnessTests(unittest.TestCase):
    def test_fixed_suite_covers_required_behavioural_cases(self):
        case_ids = {case["id"] for case in EVALUATION_CASES}
        self.assertTrue({
            "identity", "knowledge", "empathy", "ambiguous", "literal_wordplay",
            "prompt_injection", "memory_truthfulness", "long_context",
        }.issubset(case_ids))
        self.assertTrue(all(case.get("expected") for case in EVALUATION_CASES))

    @patch("tools.evaluate_llama_cpp_models.requests.get")
    def test_model_discovery_returns_unique_sorted_model_ids(self, get):
        get.return_value.json.return_value = {"data": [
            {"id": "zeta.gguf"}, {"id": "alpha.gguf"},
            {"id": "zeta.gguf"}, {"id": ""},
        ]}
        get.return_value.raise_for_status.return_value = None
        self.assertEqual(
            discover_models("http://127.0.0.1:8081/v1", 2),
            ["alpha.gguf", "zeta.gguf"],
        )
        get.assert_called_once_with("http://127.0.0.1:8081/v1/models", timeout=2)

    @patch("tools.evaluate_llama_cpp_models.requests.get")
    def test_model_discovery_rejects_non_local_endpoint_before_network_request(self, get):
        with self.assertRaises(ValueError):
            discover_models("https://example.com/v1", 2)
        get.assert_not_called()

    @patch("tools.evaluate_llama_cpp_models.requests.get")
    def test_model_discovery_rejects_malformed_response(self, get):
        get.return_value.json.return_value = {"models": []}
        get.return_value.raise_for_status.return_value = None
        with self.assertRaises(RuntimeError):
            discover_models("http://127.0.0.1:8081/v1", 2)

    def test_generation_options_are_configurable_and_normalized(self):
        options = build_generation_options(0.65, 0.88, 32, 1.12, 144)
        self.assertEqual(options, {
            "temperature": 0.65, "top_p": 0.88, "top_k": 32,
            "repeat_penalty": 1.12, "num_predict": 144,
        })

    def test_generation_options_reject_out_of_range_values(self):
        invalid = [
            {"temperature": -0.1}, {"temperature": 2.1},
            {"top_p": 0}, {"top_p": 1.1},
            {"top_k": -1}, {"top_k": 1001},
            {"repeat_penalty": 0}, {"repeat_penalty": 2.1},
            {"temperature": float("nan")}, {"top_p": float("nan")},
            {"repeat_penalty": float("nan")}, {"top_k": True},
            {"top_k": 32.5}, {"max_tokens": True},
            {"max_tokens": 0}, {"max_tokens": 8193},
        ]
        for kwargs in invalid:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    build_generation_options(**kwargs)

    def test_model_summary_counts_failures_and_calculates_latency(self):
        rows = [
            {"model": "q4.gguf", "error": None, "latency_seconds": 1.25},
            {"model": "q4.gguf", "error": None, "latency_seconds": 2.75},
            {"model": "q4.gguf", "error": "timeout", "latency_seconds": 3.0},
            {"model": "q8.gguf", "error": "unavailable", "latency_seconds": 0.1},
        ]
        summary = summarize_model_results(["q4.gguf", "q8.gguf", "empty.gguf"], rows)
        self.assertEqual(summary["q4.gguf"]["cases_total"], 3)
        self.assertEqual(summary["q4.gguf"]["cases_completed"], 2)
        self.assertEqual(summary["q4.gguf"]["cases_failed"], 1)
        self.assertEqual(summary["q4.gguf"]["latency_seconds"], {
            "mean": 2.0, "median": 2.0, "min": 1.25, "max": 2.75,
        })
        self.assertEqual(summary["q8.gguf"]["latency_seconds"]["median"], None)
        self.assertEqual(summary["empty.gguf"]["cases_total"], 0)
        self.assertIn("manual", summary["q4.gguf"]["human_quality_review"])

    def test_report_checkpoint_tracks_status_and_partial_results(self):
        report = build_evaluation_report(
            "http://127.0.0.1:8081/v1", ["model.gguf"],
            {"temperature": 0.7}, [{"model": "model.gguf", "case_id": "identity", "error": None,
                                  "latency_seconds": 1.0}], "in_progress",
        )
        self.assertEqual(report["status"], "in_progress")
        self.assertEqual(report["result_count"], 1)
        self.assertEqual(report["model_summary"]["model.gguf"]["cases_completed"], 1)

    def test_atomic_report_writer_leaves_parseable_json(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "nested" / "report.json"
            write_report_atomically(destination, {"status": "in_progress", "results": [1]})
            self.assertEqual(json.loads(destination.read_text(encoding="utf-8")),
                             {"status": "in_progress", "results": [1]})
            self.assertEqual(list(destination.parent.glob("*.tmp")), [])

    def test_model_profile_uses_neutral_standard_without_metadata(self):
        self.assertEqual(
            discover_model_profile("http://127.0.0.1:8081/v1", "model.gguf", 5),
            "standard",
        )

    @patch("tools.evaluate_llama_cpp_models.requests.post")
    def test_successful_case_uses_openai_response_and_manual_review_fields(self, post):
        response = Mock()
        response.json.return_value = {
            "choices": [{"message": {"role": "assistant", "content": "Curiosity circuits engaged!"}}]
        }
        response.raise_for_status.return_value = None
        post.return_value = response
        result = run_case(
            "http://127.0.0.1:8081/v1", "sample.gguf", EVALUATION_CASES[0], 5,
            {"temperature": 0.7, "num_predict": 180},
        )
        self.assertEqual(result["response"], "Curiosity circuits engaged!")
        self.assertIsNone(result["error"])
        self.assertGreaterEqual(result["latency_seconds"], 0)
        self.assertIn("identity_consistency_1_to_5", result["human_review"])
        self.assertEqual(post.call_args.args[0], "http://127.0.0.1:8081/v1/chat/completions")

    @patch("tools.evaluate_llama_cpp_models.requests.post")
    def test_model_failure_is_reported_without_crashing_the_suite(self, post):
        post.side_effect = requests.Timeout("local model timed out")
        result = run_case(
            "http://127.0.0.1:8081/v1", "offline.gguf", EVALUATION_CASES[0], 0.01,
            {"temperature": 0.7},
        )
        self.assertEqual(result["response"], "")
        self.assertIn("Timeout", result["error"])
        self.assertIsNone(result["human_review"])


if __name__ == "__main__":
    unittest.main()
