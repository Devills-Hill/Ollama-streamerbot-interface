"""Tests for privacy-preserving usage analytics."""
import tempfile
import unittest
from pathlib import Path

from usage_analytics import delete_analytics, read_analytics, record_action, record_chat_output, record_chat_received, record_inference, record_offline_preview


class UsageAnalyticsTests(unittest.TestCase):
    def test_records_aggregate_usage_without_content(self):
        with tempfile.TemporaryDirectory() as directory:
            record_inference(Path(directory), {"usage": {"prompt_tokens": 12, "completion_tokens": 7}}, 250)
            record_chat_received(Path(directory), 5)
            record_chat_output(Path(directory), 2)
            record_action(Path(directory))
            record_offline_preview(Path(directory))
            result = read_analytics(Path(directory))
            self.assertEqual(result["totals"]["inference_requests"], 1)
            self.assertEqual(result["totals"]["token_count"], 19)
            self.assertEqual(result["totals"]["chat_messages_received"], 5)
            self.assertEqual(result["totals"]["chat_messages_sent"], 2)
            self.assertEqual(result["totals"]["suppressed_outputs"], 1)
            self.assertEqual(result["totals"]["actions_executed"], 1)
            self.assertNotIn("viewer", (Path(directory) / "usage-analytics.json").read_text())

    def test_failed_inference_is_counted_without_response_data(self):
        with tempfile.TemporaryDirectory() as directory:
            record_inference(Path(directory), None, 100, success=False)
            result = read_analytics(Path(directory))
            self.assertEqual(result["totals"]["inference_failures"], 1)
            self.assertEqual(result["totals"]["token_count"], 0)


    def test_analytics_history_can_be_deleted_with_confirmation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            record_offline_preview(root)
            with self.assertRaises(PermissionError):
                delete_analytics(root, "wrong")
            delete_analytics(root, "DELETE ANALYTICS")
            self.assertEqual(read_analytics(root)["totals"]["offline_previews"], 0)


if __name__ == "__main__":
    unittest.main()
