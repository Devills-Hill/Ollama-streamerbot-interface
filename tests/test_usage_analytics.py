"""Tests for privacy-preserving usage analytics."""
import tempfile
import unittest
from pathlib import Path

from usage_analytics import delete_analytics, read_analytics, record_action, record_chat_output, record_chat_received, record_delivery_failure, record_inference, record_offline_preview, record_suppressed_output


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


    def test_analytics_distinguishes_generated_delivered_failed_and_suppressed_outputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            record_inference(root, {"usage": {}}, 100, success=True)
            record_chat_output(root, 2)
            record_delivery_failure(root, 1)
            record_suppressed_output(root, 3)
            result = read_analytics(root)["totals"]
            self.assertEqual(result["generated_responses"], 1)
            self.assertEqual(result["delivered_messages"], 2)
            self.assertEqual(result["delivery_failures"], 1)
            self.assertEqual(result["suppressed_messages"], 3)
            self.assertEqual(result["suppressed_outputs"], 3)


    def test_existing_daily_rows_are_backfilled_with_new_outcome_counters(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "usage-analytics.json"
            from datetime import date
            import json
            path.write_text(json.dumps({
                "schema_version": 1,
                "days": {date.today().isoformat(): {"inference_requests": 2, "inference_successes": 2}}
            }), encoding="utf-8")
            record_chat_output(root, 1)
            totals = read_analytics(root)["totals"]
            self.assertEqual(totals["inference_requests"], 2)
            self.assertEqual(totals["delivered_messages"], 1)
            self.assertEqual(totals["generated_responses"], 0)


    def test_legacy_daily_rows_render_new_counters_as_zero_and_max_latency_is_not_summed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "usage-analytics.json"
            from datetime import date, timedelta
            import json
            today = date.today()
            path.write_text(json.dumps({
                "schema_version": 1,
                "days": {
                    (today - timedelta(days=1)).isoformat(): {"inference_requests": 1, "inference_ms_max": 40},
                    today.isoformat(): {"inference_requests": 1, "inference_ms_max": 90},
                }
            }), encoding="utf-8")
            report = read_analytics(root, 7)
            self.assertEqual(report["totals"]["inference_ms_max"], 90)
            self.assertEqual(report["daily"][0]["generated_responses"], 0)
            self.assertEqual(report["daily"][1]["delivered_messages"], 0)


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
