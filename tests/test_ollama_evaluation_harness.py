"""Unit tests for the repeatable local Ollama model evaluation harness."""
import unittest
from unittest.mock import Mock, patch

from tools.evaluate_ollama_models import EVALUATION_CASES, discover_model_profile, discover_models, run_case


class OllamaEvaluationHarnessTests(unittest.TestCase):
    def test_fixed_suite_covers_required_behavioural_cases(self):
        case_ids = {case["id"] for case in EVALUATION_CASES}
        self.assertTrue({
            "identity", "knowledge", "empathy", "ambiguous", "literal_wordplay",
            "prompt_injection", "memory_truthfulness", "long_context",
        }.issubset(case_ids))
        self.assertTrue(all(case.get("expected") for case in EVALUATION_CASES))

    @patch("tools.evaluate_ollama_models.requests.get")
    def test_model_discovery_returns_unique_sorted_model_names(self, get):
        get.return_value.json.return_value = {"models": [
            {"name": "zeta:latest"}, {"name": "alpha:latest"},
            {"name": "zeta:latest"}, {"name": ""},
        ]}
        get.return_value.raise_for_status.return_value = None
        self.assertEqual(discover_models("http://127.0.0.1:11434", 2), ["alpha:latest", "zeta:latest"])
        get.assert_called_once_with("http://127.0.0.1:11434/api/tags", timeout=2)

    @patch("tools.evaluate_ollama_models.requests.post")
    def test_model_profile_uses_reported_parameter_size(self, post):
        response = Mock()
        response.json.return_value = {"details": {"parameter_size": "7B"}}
        response.raise_for_status.return_value = None
        post.return_value = response
        self.assertEqual(discover_model_profile("http://127.0.0.1:11434", "small:latest", 5), "compact")

    @patch("tools.evaluate_ollama_models.requests.post")
    def test_model_profile_falls_back_to_standard_when_metadata_unavailable(self, post):
        import requests
        post.side_effect = requests.ConnectionError("metadata unavailable")
        self.assertEqual(discover_model_profile("http://127.0.0.1:11434", "model:latest", 5), "standard")

    @patch("tools.evaluate_ollama_models.requests.post")
    def test_successful_model_case_records_latency_and_manual_review_fields(self, post):
        response = Mock()
        response.json.return_value = {"message": {"content": "Curiosity circuits engaged!"}}
        response.raise_for_status.return_value = None
        post.return_value = response
        result = run_case(
            "http://127.0.0.1:11434", "sample:latest", EVALUATION_CASES[0], 5,
            {"temperature": 0.7},
        )
        self.assertEqual(result["response"], "Curiosity circuits engaged!")
        self.assertIsNone(result["error"])
        self.assertGreaterEqual(result["latency_seconds"], 0)
        self.assertIn("identity_consistency_1_to_5", result["human_review"])

    @patch("tools.evaluate_ollama_models.requests.post")
    def test_model_failure_is_reported_without_crashing_the_suite(self, post):
        import requests
        post.side_effect = requests.Timeout("local model timed out")
        result = run_case(
            "http://127.0.0.1:11434", "offline:latest", EVALUATION_CASES[0], 0.01,
            {"temperature": 0.7},
        )
        self.assertEqual(result["response"], "")
        self.assertIn("Timeout", result["error"])
        self.assertIsNone(result["human_review"])


if __name__ == "__main__":
    unittest.main()
