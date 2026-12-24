"""Tests for privacy-preserving usage analytics."""
import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from usage_analytics import delete_analytics, read_analytics, record_action, record_chat_output, record_chat_received, record_delivery_failure, record_inference, record_offline_preview, record_suppressed_output


class UsageAnalyticsTests(unittest.TestCase):
    def test_analytics_rejects_boolean_schema_version(self):
        import json
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "usage-analytics.json"
            path.write_text(json.dumps({"schema_version": True, "days": {}}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "invalid or unsupported"):
                read_analytics(Path(directory))

    def test_analytics_writer_sets_private_mode_before_atomic_publish(self):
        from usage_analytics import _write
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "usage-analytics.json"
            with patch("usage_analytics.os.fchmod", wraps=os.fchmod) as chmod:
                _write(path, {"schema_version": 1, "days": {}})
            chmod.assert_called_once()
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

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


    def test_corrupt_daily_rows_are_sanitized_before_update_and_aggregation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "usage-analytics.json"
            from datetime import date, timedelta
            import json
            today = date.today().isoformat()
            yesterday = (date.today() - timedelta(days=1)).isoformat()
            path.write_text(json.dumps({
                "schema_version": 1,
                "days": {
                    today: None,
                    yesterday: {
                        "inference_requests": -4,
                        "inference_successes": True,
                        "chat_messages_received": "12",
                    },
                },
            }), encoding="utf-8")
            record_chat_received(root, 2)
            totals = read_analytics(root, 7)["totals"]
            self.assertEqual(totals["chat_messages_received"], 2)
            self.assertEqual(totals["inference_requests"], 0)
            self.assertEqual(totals["inference_successes"], 0)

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


    def test_resource_samples_aggregate_load_and_container_memory_without_guessing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            samples = [
                {
                    "resource_samples": 1,
                    "load_average_1m_milli_total": 1250,
                    "load_average_1m_reports": 1,
                    "load_average_1m_milli_max": 1250,
                    "container_memory_current_bytes_max": 1000,
                    "container_memory_percent_milli_total": 25000,
                    "container_memory_percent_reports": 1,
                    "container_memory_percent_milli_max": 25000,
                },
                {
                    "resource_samples": 1,
                    "load_average_1m_milli_total": 2750,
                    "load_average_1m_reports": 1,
                    "load_average_1m_milli_max": 2750,
                    "container_memory_current_bytes_max": 2000,
                    "container_memory_percent_milli_total": 75000,
                    "container_memory_percent_reports": 1,
                    "container_memory_percent_milli_max": 75000,
                },
            ]
            with patch("usage_analytics._resource_sample_changes", side_effect=samples):
                record_inference(root, {"usage": {}}, 100)
                record_inference(root, {"usage": {}}, 100)
            totals = read_analytics(root)["totals"]
            self.assertEqual(totals["resource_samples"], 2)
            self.assertEqual(totals["load_average_1m_average"], 2.0)
            self.assertEqual(totals["container_memory_percent_average"], 50.0)
            self.assertEqual(totals["container_memory_percent_max"], 75.0)
            self.assertEqual(totals["container_memory_current_bytes_max"], 2000)

    def test_resource_sampler_rejects_malformed_cgroup_counters(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            malformed_limits = (" 8192", "8192 ", "+8192", "8192\n\n", "9" * 21, "18446744073709551616")
            for malformed in malformed_limits:
                with self.subTest(limit=repr(malformed)):
                    def read_counter(path, encoding=None):
                        return "4096\n" if path.name == "memory.current" else malformed
                    with patch("pathlib.Path.read_text", side_effect=read_counter, autospec=True):
                        from usage_analytics import _resource_sample_changes
                        changes = _resource_sample_changes(root)
                    self.assertEqual(changes.get("container_memory_current_bytes_max"), 4096)
                    self.assertNotIn("container_memory_percent_reports", changes)
            def malformed_current(path, encoding=None):
                return " 4096" if path.name == "memory.current" else "8192"
            with patch("pathlib.Path.read_text", side_effect=malformed_current, autospec=True):
                from usage_analytics import _resource_sample_changes
                changes = _resource_sample_changes(root)
            self.assertNotIn("container_memory_current_bytes_max", changes)
            self.assertNotIn("container_memory_percent_reports", changes)

    def test_resource_sampler_records_load_when_cgroup_counters_are_unavailable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch("usage_analytics.os.getloadavg", return_value=(1.25, 0.0, 0.0)), patch(
                "pathlib.Path.read_text", side_effect=OSError("unavailable")
            ):
                from usage_analytics import _resource_sample_changes
                changes = _resource_sample_changes(root)
            self.assertEqual(changes["load_average_1m_milli_total"], 1250)
            self.assertEqual(changes["load_average_1m_reports"], 1)
            self.assertNotIn("container_memory_current_bytes_max", changes)

    def test_resource_sampler_accepts_single_kernel_trailing_newline(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def read_counter(path, encoding=None):
                return "4096\n" if path.name == "memory.current" else "8192\n"
            with patch("pathlib.Path.read_text", side_effect=read_counter, autospec=True):
                from usage_analytics import _resource_sample_changes
                changes = _resource_sample_changes(root)
            self.assertEqual(changes["container_memory_current_bytes_max"], 4096)
            self.assertEqual(changes["container_memory_percent_reports"], 1)

    def test_resource_utilisation_is_unavailable_when_container_limit_is_not_exposed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch("usage_analytics._resource_sample_changes", return_value={
                "resource_samples": 1,
                "load_average_1m_milli_total": 1000,
                "load_average_1m_reports": 1,
                "load_average_1m_milli_max": 1000,
            }):
                record_inference(root, {"usage": {}}, 100)
            totals = read_analytics(root)["totals"]
            self.assertIsNone(totals["container_memory_percent_average"])
            self.assertIsNone(totals["container_memory_percent_max"])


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
