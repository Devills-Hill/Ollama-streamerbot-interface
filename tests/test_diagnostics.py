"""Privacy and status-shape tests for read-only diagnostics."""
import json
import tempfile
import unittest
from pathlib import Path

from diagnostics import build_diagnostics, _recent_audit_events, _memory_pressure_exceeded


class DiagnosticsTests(unittest.TestCase):
    def test_native_provider_reconnecting_and_handoff_states_are_visible(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = build_diagnostics(
                runtime={"running": True, "connected": False, "provider_registry": [
                    {"provider": "twitch", "platform": "twitch", "state": "reconnecting", "last_operation": "connect"},
                    {"provider": "youtube", "platform": "youtube", "state": "handoff", "last_operation": "disconnect"},
                    {"provider": "kick", "platform": "kick", "state": "registered", "last_operation": {"unexpected": "object"}},
                ]},
                llama={"connected": False, "reachable": False, "state": "unavailable", "models": []},
                streamerbot={"connected": False},
                capabilities={"status": "unknown", "capabilities": {}},
                data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
            )
            providers = result["native_providers"]
            self.assertEqual(
                [(item["provider"], item["state"]) for item in providers["providers"]],
                [("twitch", "reconnecting"), ("youtube", "handoff"), ("kick", "registered")],
            )
            self.assertEqual([item["last_operation"] for item in providers["providers"]], ["connect", "disconnect", "unknown"])
            self.assertEqual(providers["state"], "degraded")
            self.assertEqual(providers["failures"]["count"], 0)

    def test_memory_pressure_threshold_uses_exact_integer_arithmetic(self):
        self.assertFalse(_memory_pressure_exceeded(9, 10))
        self.assertTrue(_memory_pressure_exceeded(10, 10))
        self.assertFalse(_memory_pressure_exceeded(9, 0))
        self.assertFalse(_memory_pressure_exceeded(True, 10))
        self.assertTrue(_memory_pressure_exceeded(10 ** 1000, 10 ** 1000))
        self.assertFalse(_memory_pressure_exceeded(9 * (10 ** 999), 10 ** 1000))

    def test_diagnostics_omit_private_runtime_fields_and_raw_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            audit = root / "audit.jsonl"
            audit.write_text(json.dumps({
                "timestamp": "2026-12-15T12:00:00Z",
                "event": "runtime_started",
                "metadata": {"viewer_id": "123456", "message": "private text"},
            }) + "\n", encoding="utf-8")
            result = build_diagnostics(
                runtime={
                    "running": True, "connected": False, "last_error": "RuntimeError: token=secret",
                    "recent_logs": ["private chat message"], "current_viewer": "123456",
                    "last_error_at": "2026-12-15T12:34:56+00:00",
                    "handled_events": 3, "replies_sent": 1,
                },
                llama={"connected": True, "reachable": True, "state": "ready", "models": ["private-model-id"]},
                streamerbot={"connected": False, "target": "host.docker.internal:8080", "error": "secret"},
                capabilities={"status": "failed", "capabilities": {"GetInfo": {"status": "ok", "error": "secret"}}},
                data_dir=root, model_dir=root, audit_file=audit,
            )
            encoded = json.dumps(result)
            self.assertNotIn("123456", encoded)
            self.assertNotIn("private text", encoded)
            self.assertNotIn("private chat message", encoded)
            self.assertNotIn("token=secret", encoded)
            self.assertNotIn("private-model-id", encoded)
            self.assertEqual(result["components"]["chatbot_runtime"]["last_error_type"], "RuntimeError")
            self.assertEqual(result["recent_errors"][0]["observed_at"], "2026-12-15T12:34:56+00:00")
            self.assertEqual(result["recent_events"][0]["event"], "runtime_started")
            self.assertTrue(result["read_only"])

    def test_diagnostics_handles_malformed_capability_container(self):
        for malformed in (None, [], "unavailable"):
            with self.subTest(capabilities=malformed), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                result = build_diagnostics(
                    runtime={"running": True, "connected": True},
                    llama={"connected": True, "reachable": True, "state": "ready", "models": []},
                    streamerbot={"connected": True, "target": "host:8080"},
                    capabilities=malformed,
                    data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
                )
                self.assertEqual(result["components"]["streamerbot_capabilities"]["state"], "unknown")
                self.assertEqual(result["components"]["streamerbot_capabilities"]["endpoints"], {})

    def test_diagnostics_gpu_source_rejects_unrecognized_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = build_diagnostics(
                runtime={"running": True, "connected": True},
                llama={"connected": True, "reachable": True, "state": "ready", "models": []},
                streamerbot={"connected": True, "target": "host:8080"},
                capabilities={"status": "ready", "capabilities": {}},
                data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
                hardware={"hardware": {"gpu": {
                    "available": True,
                    "source": "token=private-value",
                }}},
            )
            self.assertEqual(result["hardware"]["gpu_source"], "unknown")
            self.assertNotIn("private-value", json.dumps(result))


    def test_diagnostics_gpu_source_handles_unhashable_runtime_values(self):
        for invalid_source in ([], {}, ["read-only host nvidia-smi inventory"]):
            with self.subTest(source=invalid_source), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                result = build_diagnostics(
                    runtime={"running": True, "connected": True},
                    llama={"connected": True, "reachable": True, "state": "ready", "models": []},
                    streamerbot={"connected": True, "target": "host:8080"},
                    capabilities={"status": "ready", "capabilities": {}},
                    data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
                    hardware={"hardware": {"gpu": {"available": True, "source": invalid_source}}},
                )
                self.assertEqual(result["hardware"]["gpu_source"], "unknown")

    def test_diagnostics_inference_summary_rejects_unrecognized_enum_values(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = build_diagnostics(
                runtime={"running": True, "connected": True},
                llama={"connected": True, "reachable": True, "state": "ready", "models": []},
                streamerbot={"connected": True, "target": "host:8080"},
                capabilities={"status": "ready", "capabilities": {}},
                data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
                hardware={"desired": {
                    "backend_mode": "token=private-value",
                    "tuning_mode": "private-value",
                    "gpu_layers": 12,
                }},
            )
            self.assertEqual(result["hardware"]["desired_inference"], {"gpu_layers": 12})
            self.assertNotIn("private-value", json.dumps(result))


    def test_diagnostics_include_hardware_and_context_without_model_identifiers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = build_diagnostics(
                runtime={"running": True, "connected": True,
                         "conversation_context_messages": 8,
                         "conversation_context_characters": 1200,
                         "stream_memory_topics": 3, "transcript_bytes": 4096},
                llama={"connected": True, "reachable": True, "state": "ready", "models": ["secret-model-name"]},
                streamerbot={"connected": True, "target": "host:8080"},
                capabilities={"status": "ready", "capabilities": {}},
                data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
                hardware={"hardware": {
                    "cpu": {"model": "Example CPU", "logical_cores": 8},
                    "memory": {"total_bytes": 16000000000, "container_limit_bytes": 8000000000},
                    "gpu": {"available": True, "name": "Example GPU", "memory_mb": 8192,
                            "uuid": "private-gpu-uuid", "source": "host preflight"},
                }, "desired": {"backend_mode": "cuda", "gpu_layers": 20,
                    "inference_gpu_uuids": ["private-desired-gpu-uuid"]},
                    "applied": {"backend_mode": "cuda", "gpu_layers": 10,
                    "inference_gpu_uuids": ["private-applied-gpu-uuid"]},
                    "restart_required": True},
            )
            self.assertEqual(result["hardware"]["gpu_memory_mb"], 8192)
            self.assertEqual(result["hardware"]["desired_inference"]["gpu_layers"], 20)
            self.assertEqual(result["hardware"]["applied_inference"]["gpu_layers"], 10)
            self.assertTrue(result["hardware"]["restart_required"])
            self.assertEqual(result["components"]["chatbot_runtime"]["context_messages"], 8)
            encoded = json.dumps(result)
            self.assertNotIn("secret-model-name", encoded)
            self.assertNotIn("private-gpu-uuid", encoded)
            self.assertNotIn("private-desired-gpu-uuid", encoded)
            self.assertNotIn("private-applied-gpu-uuid", encoded)

    def test_diagnostics_include_aggregate_inference_metrics_without_private_data(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = build_diagnostics(
                runtime={"running": True, "connected": True},
                llama={"connected": True, "reachable": True, "state": "ready", "models": ["private-model"]},
                streamerbot={"connected": True, "target": "host:8080"},
                capabilities={"status": "ready", "capabilities": {}},
                data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
                analytics={"period_days": 14, "totals": {
                    "inference_requests": 10, "inference_successes": 8,
                    "inference_failures": 2, "inference_ms_average": 12000,
                    "inference_ms_max": 20000, "prompt_tokens": 400,
                    "completion_tokens": 200, "token_count": 600, "token_reports": 8,
                }},
            )
            metrics = result["inference_metrics"]
            self.assertEqual(metrics["requests"], 10)
            self.assertEqual(metrics["average_latency_ms"], 12000)
            self.assertEqual(metrics["token_count"], 600)
            self.assertTrue(any("10 seconds" in item for item in result["bottlenecks"]))
            self.assertTrue(any("10%" in item for item in result["bottlenecks"]))
            self.assertNotIn("private-model", json.dumps(result))

    def test_diagnostics_suppresses_inconsistent_inference_latency_totals(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = build_diagnostics(
                runtime={"running": True, "connected": True},
                llama={"connected": True, "reachable": True, "state": "ready", "models": []},
                streamerbot={"connected": True, "target": "host:8080"},
                capabilities={"status": "ready", "capabilities": {}},
                data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
                analytics={"totals": {
                    "inference_requests": 10,
                    "inference_ms_average": 15000,
                    "inference_ms_max": 12000,
                }},
            )
            metrics = result["inference_metrics"]
            self.assertEqual(metrics["average_latency_ms"], 0)
            self.assertEqual(metrics["maximum_latency_ms"], 0)
            self.assertFalse(any("10 seconds" in item for item in result["bottlenecks"]))

    def test_diagnostics_suppresses_inconsistent_inference_outcome_totals(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = build_diagnostics(
                runtime={"running": True, "connected": True},
                llama={"connected": True, "reachable": True, "state": "ready", "models": []},
                streamerbot={"connected": True, "target": "host:8080"},
                capabilities={"status": "ready", "capabilities": {}},
                data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
                analytics={"totals": {
                    "inference_requests": 10,
                    "inference_successes": 8,
                    "inference_failures": 5,
                }},
            )
            metrics = result["inference_metrics"]
            self.assertEqual(metrics["requests"], 10)
            self.assertEqual(metrics["successes"], 0)
            self.assertEqual(metrics["failures"], 0)
            self.assertFalse(any("10%" in item for item in result["bottlenecks"]))

    def test_diagnostics_report_ready_components_without_warnings(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = build_diagnostics(
                runtime={"running": True, "connected": True, "offline_mode": False},
                llama={"connected": True, "reachable": True, "state": "ready", "models": ["model"]},
                streamerbot={"connected": True, "target": "host:8080"},
                capabilities={"status": "ready", "capabilities": {}},
                data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
            )
            self.assertEqual(result["overall"], "healthy")
            self.assertEqual(result["warnings"], [])


    def test_native_provider_diagnostics_include_safe_eventsub_shutdown_state(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = build_diagnostics(
                runtime={
                    "running": True,
                    "provider_registry": [{
                        "provider": "twitch", "platform": "twitch",
                        "state": "error", "last_operation": "unregister",
                        "ownership_retained": True,
                        "adapter_diagnostics": {
                            "transport": "eventsub", "state": "stopping",
                            "worker_alive": False, "registered_socket_count": 0,
                            "pending_socket_close_count": 1,
                            "shutdown_detail": "socket_close_pending",
                            "private": "must-not-escape",
                        },
                    }],
                },
                llama={"connected": False}, streamerbot={"connected": False},
                capabilities={"status": "unknown", "capabilities": {}},
                data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
            )
            provider = result["native_providers"]["providers"][0]
            self.assertTrue(provider["ownership_retained"])
            self.assertEqual(provider["transport_diagnostics"], {
                "transport": "eventsub", "state": "stopping",
                "worker_alive": False, "registered_socket_count": 0,
                "pending_socket_close_count": 1,
                "shutdown_detail": "socket_close_pending",
            })
            self.assertNotIn("private", provider["transport_diagnostics"])


    def test_recent_audit_events_reads_only_the_bounded_tail(self):
        with tempfile.TemporaryDirectory() as directory:
            audit = Path(directory) / "audit.jsonl"
            records = [
                json.dumps({"timestamp": f"2026-12-17T00:00:{i:02d}Z", "event": f"event_{i}"})
                for i in range(12)
            ]
            audit.write_text("\n".join(records) + "\n", encoding="utf-8")
            result = _recent_audit_events(audit, limit=20, max_bytes=180)
            self.assertTrue(result)
            self.assertEqual(result[-1]["event"], "event_11")
            self.assertNotIn("event_0", [item["event"] for item in result])

    def test_recent_audit_events_rejects_symlinked_audit_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "private.jsonl"
            target.write_text(json.dumps({"event": "must_not_be_read"}) + "\n", encoding="utf-8")
            link = root / "audit.jsonl"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks are unavailable on this platform")
            self.assertEqual(_recent_audit_events(link), [])


    def test_malformed_runtime_counters_do_not_break_diagnostics(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = build_diagnostics(
                runtime={
                    "running": True, "connected": True,
                    "handled_events": "not-a-number", "replies_sent": True,
                    "dropped_events": -4, "capability_status": "token=private-value",
                    "conversation_context_messages": None,
                    "conversation_context_characters": 12.5,
                    "stream_memory_topics": {"unexpected": "object"},
                    "transcript_bytes": 2048,
                },
                llama={"connected": True, "reachable": True, "state": "ready", "models": []},
                streamerbot={"connected": True, "target": "host:8080"},
                capabilities={"status": "ready", "capabilities": {
                    "GetInfo": {"status": "ok"},
                    "private name with spaces": {"status": "secret-status"},
                    "BadName": {"status": {"unexpected": "object"}},
                }},
                data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
                analytics={"period_days": {"unexpected": "object"}, "totals": {}},
            )
            runtime = result["components"]["chatbot_runtime"]
            self.assertEqual(runtime["handled_events"], 0)
            self.assertEqual(runtime["replies_sent"], 0)
            self.assertEqual(runtime["dropped_events"], 0)
            self.assertEqual(runtime["context_messages"], 0)
            self.assertEqual(runtime["context_characters"], 0)
            self.assertEqual(runtime["stream_memory_topics"], 0)
            self.assertEqual(runtime["transcript_bytes"], 2048)
            self.assertEqual(runtime["capability_status"], "unknown")
            self.assertNotIn("private-value", json.dumps(result))
            self.assertEqual(result["inference_metrics"]["period_days"], 14)
            self.assertEqual(result["components"]["streamerbot_capabilities"]["endpoints"], {"GetInfo": "ok"})



    def test_recent_audit_events_clamps_invalid_read_limits(self):
        with tempfile.TemporaryDirectory() as directory:
            audit = Path(directory) / "audit.jsonl"
            audit.write_text(json.dumps({"event": "latest"}) + "\n", encoding="utf-8")
            self.assertEqual(_recent_audit_events(audit, limit=-1), [])
            self.assertEqual(_recent_audit_events(audit, limit=True)[-1]["event"], "latest")
            self.assertEqual(_recent_audit_events(audit, max_bytes=False)[-1]["event"], "latest")

    def test_diagnostics_failure_rate_handles_arbitrarily_large_counters(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = build_diagnostics(
                runtime={"running": True, "connected": True},
                llama={"connected": True, "reachable": True, "state": "ready", "models": []},
                streamerbot={"connected": True, "target": "host:8080"},
                capabilities={"status": "ready", "capabilities": {}},
                data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
                analytics={"totals": {
                    "inference_requests": 10 ** 1000,
                    "inference_failures": 10 ** 999,
                }},
            )
            self.assertTrue(any("10%" in item for item in result["bottlenecks"]))


    def test_diagnostics_reject_untrusted_runtime_error_timestamps(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = build_diagnostics(
                runtime={"running": True, "connected": True,
                         "last_error": "RuntimeError: failed", "last_error_at": "token=private-value"},
                llama={"connected": True, "reachable": True, "state": "ready", "models": []},
                streamerbot={"connected": True, "target": "host:8080"},
                capabilities={"status": "ready", "capabilities": {}},
                data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
            )
            encoded = json.dumps(result)
            self.assertNotIn("token=private-value", encoded)
            self.assertNotIn("private-value", encoded)
            self.assertEqual(result["recent_errors"][0]["observed_at"], result["generated_at"])
            self.assertEqual(result["issues"][-1]["observed_at"], result["generated_at"])


    def test_hardware_labels_reject_arbitrary_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = build_diagnostics(
                runtime={"running": True, "connected": True},
                llama={"connected": True, "reachable": True, "state": "ready", "models": []},
                streamerbot={"connected": True, "target": "host:8080"},
                capabilities={"status": "ready", "capabilities": {}},
                data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
                hardware={"hardware": {
                    "cpu": {"model": "AMD Ryzen 9 7950X 16-Core Processor"},
                    "gpu": {"name": "api_key=private-value", "available": True},
                }},
            )
            hardware = result["hardware"]
            self.assertEqual(hardware["cpu_model"], "AMD Ryzen 9 7950X 16-Core Processor")
            self.assertEqual(hardware["gpu_name"], "not exposed")
            self.assertNotIn("private-value", json.dumps(result))


    def test_diagnostics_omits_nonfinite_or_negative_load_average(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch("diagnostics.os.getloadavg", return_value=(float("nan"), 0.0, 0.0)):
                result = build_diagnostics(
                    runtime={"running": True, "connected": True},
                    llama={"connected": True, "reachable": True, "state": "ready", "models": []},
                    streamerbot={"connected": True, "target": "host:8080"},
                    capabilities={"status": "ready", "capabilities": {}},
                    data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
                )
            self.assertIsNone(result["resources"]["load_average_1m"])
            self.assertNotIn("NaN", json.dumps(result, allow_nan=False))



    def test_diagnostics_rejects_negative_or_zero_cgroup_memory_counters(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def invalid_counter(path, encoding=None):
                return "-1" if path.name == "memory.current" else "0"
            with patch.object(Path, "read_text", invalid_counter):
                result = build_diagnostics(
                    runtime={"running": True, "connected": True},
                    llama={"connected": True, "reachable": True, "state": "ready", "models": []},
                    streamerbot={"connected": True, "target": "host:8080"},
                    capabilities={"status": "ready", "capabilities": {}},
                    data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
                )
            self.assertIsNone(result["resources"]["container_memory_current_bytes"])
            self.assertIsNone(result["resources"]["container_memory_limit_bytes"])


    def test_diagnostics_rejects_non_decimal_cgroup_memory_counters(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def malformed_counter(path, encoding=None):
                return "+4096" if path.name == "memory.current" else "1_000_000"
            with patch.object(Path, "read_text", malformed_counter):
                result = build_diagnostics(
                    runtime={"running": True, "connected": True},
                    llama={"connected": True, "reachable": True, "state": "ready", "models": []},
                    streamerbot={"connected": True, "target": "host:8080"},
                    capabilities={"status": "ready", "capabilities": {}},
                    data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
                )
            self.assertIsNone(result["resources"]["container_memory_current_bytes"])
            self.assertIsNone(result["resources"]["container_memory_limit_bytes"])


    def test_diagnostics_rejects_oversized_cgroup_memory_counters(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def oversized_counter(path, encoding=None):
                return "9" * 21
            with patch.object(Path, "read_text", oversized_counter):
                result = build_diagnostics(
                    runtime={"running": True, "connected": True},
                    llama={"connected": True, "reachable": True, "state": "ready", "models": []},
                    streamerbot={"connected": True, "target": "host:8080"},
                    capabilities={"status": "ready", "capabilities": {}},
                    data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
                )
            self.assertIsNone(result["resources"]["container_memory_current_bytes"])
            self.assertIsNone(result["resources"]["container_memory_limit_bytes"])


    def test_diagnostics_rejects_cgroup_counter_whitespace_and_extra_lines(self):
        from unittest.mock import patch
        malformed_values = (" 4096", "4096 ", "\t4096", "4096\n\n")
        for malformed in malformed_values:
            with self.subTest(value=repr(malformed)), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                def malformed_counter(path, encoding=None):
                    return malformed
                with patch.object(Path, "read_text", malformed_counter):
                    result = build_diagnostics(
                        runtime={"running": True, "connected": True},
                        llama={"connected": True, "reachable": True, "state": "ready", "models": []},
                        streamerbot={"connected": True, "target": "host:8080"},
                        capabilities={"status": "ready", "capabilities": {}},
                        data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
                    )
                self.assertIsNone(result["resources"]["container_memory_current_bytes"])
                self.assertIsNone(result["resources"]["container_memory_limit_bytes"])

    def test_diagnostics_accepts_single_kernel_counter_newline(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def valid_counter(path, encoding=None):
                return "4096\n" if path.name == "memory.current" else "8192\n"
            with patch.object(Path, "read_text", valid_counter):
                result = build_diagnostics(
                    runtime={"running": True, "connected": True},
                    llama={"connected": True, "reachable": True, "state": "ready", "models": []},
                    streamerbot={"connected": True, "target": "host:8080"},
                    capabilities={"status": "ready", "capabilities": {}},
                    data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
                )
            self.assertEqual(result["resources"]["container_memory_current_bytes"], 4096)
            self.assertEqual(result["resources"]["container_memory_limit_bytes"], 8192)


    def test_native_action_queue_latency_has_actionable_per_queue_issue(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = build_diagnostics(
                runtime={"running": True, "connected": True},
                llama={"connected": True, "reachable": True, "state": "ready"},
                streamerbot={"connected": True},
                capabilities={},
                data_dir=root, model_dir=root,
                action_scheduler={
                    "status": "running",
                    "worker_threads_alive": 2,
                    "worker_threads_expected": 2,
                    "queues": [{
                        "id": "priority",
                        "status": "pending",
                        "pending": 3,
                        "running": 1,
                        "workers": 2,
                        "capacity": 20,
                        "oldest_pending_age_seconds": 145.5,
                        "oldest_running_age_seconds": 310.0,
                    }],
                },
            )
            issue = next(item for item in result["issues"]
                         if item["title"] == "Native Actions queue work is stalled")
            self.assertIn("priority", issue["detail"])
            self.assertIn("145.50s", issue["detail"])
            self.assertIn("310.00s", issue["detail"])
            self.assertIn("worker allocation", issue["remediation"])

    def test_event_intake_issue_reports_queue_pressure_and_tier_utilization(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = build_diagnostics(
                runtime={
                    "running": True, "connected": True,
                    "event_queue_depth": 100, "event_queue_capacity": 100,
                    "event_queue_primary_depth": 80, "event_queue_primary_capacity": 80,
                    "event_queue_overflow_depth": 20, "event_queue_overflow_capacity": 20,
                    "event_queue_pressure": "saturated", "overflow_dropped_events": 7,
                },
                llama={"connected": True, "reachable": True, "state": "ready", "models": []},
                streamerbot={"connected": True, "target": "host:8080"},
                capabilities={"status": "ready", "capabilities": {}},
                data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
            )
            issue = next(item for item in result["issues"]
                         if item["title"] == "Normalized-event queue under pressure")
            self.assertEqual(issue["severity"], "error")
            self.assertIn("saturated", issue["detail"])
            self.assertIn("100/100", issue["detail"])
            self.assertIn("80/80 primary", issue["detail"])
            self.assertIn("20/20 overflow", issue["detail"])
            dropped = next(item for item in result["issues"]
                           if item["title"] == "Events dropped under backpressure")
            self.assertIn("7 event(s)", dropped["detail"])

    def test_event_execution_issue_reports_failure_count_without_raw_error(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = build_diagnostics(
                runtime={"running": True, "connected": True,
                         "event_consumer_errors": 3,
                         "last_error": "RuntimeError: token=private-value"},
                llama={"connected": True, "reachable": True, "state": "ready", "models": []},
                streamerbot={"connected": True, "target": "host:8080"},
                capabilities={"status": "ready", "capabilities": {}},
                data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
            )
            issue = next(item for item in result["issues"]
                         if item["component"] == "Event execution")
            self.assertIn("3 event-consumer handler failure(s)", issue["detail"])
            self.assertNotIn("private-value", json.dumps(issue))


    def test_event_execution_diagnostics_include_bounded_exception_class_counts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = build_diagnostics(
                runtime={
                    "running": True, "connected": True,
                    "event_consumer_errors": 5,
                    "event_consumer_error_types": {
                        "ValueError": 3, "TimeoutError": 2,
                        "token=private": 99, "OtherError": "invalid",
                    },
                },
                llama={"connected": True, "reachable": True, "state": "ready", "models": []},
                streamerbot={"connected": True, "target": "host:8080"},
                capabilities={"status": "ready", "capabilities": {}},
                data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
            )
            execution = result["components"]["chatbot_runtime"]["event_execution"]
            self.assertEqual(execution, {
                "failures": 5,
                "failure_types": {"ValueError": 3, "TimeoutError": 2},
            })
            issue = next(item for item in result["issues"]
                         if item["component"] == "Event execution")
            self.assertIn("ValueError: 3", issue["detail"])
            self.assertIn("TimeoutError: 2", issue["detail"])
            self.assertNotIn("private", json.dumps(result))

if __name__ == "__main__":
    unittest.main()


    def test_output_delivery_diagnostics_explain_safe_failure_reasons_by_kind(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = build_diagnostics(
                runtime={
                    "running": True, "connected": True,
                    "output_diagnostics": [
                        {"status": "sent", "kind": "chat", "reason": "provider_confirmed"},
                        {"status": "retryable_failure", "kind": "action_chat",
                         "reason": "provider_disconnected"},
                        {"status": "rejected", "kind": "moderation",
                         "reason": "authorization_blocked"},
                        {"status": "retryable_failure", "kind": "chat",
                         "reason": "provider_changed_before_delivery"},
                        {"status": "retryable_failure", "kind": "moderation",
                         "reason": "provider_changed_before_moderation"},
                        {"status": "permanent_failure", "kind": "chat",
                         "reason": "token=private-value"},
                        {"status": "unknown", "kind": "private-kind",
                         "reason": ["malformed"]},
                    ],
                },
                llama={"connected": True, "reachable": True, "state": "ready", "models": []},
                streamerbot={"connected": True, "target": "host:8080"},
                capabilities={"status": "ready", "capabilities": {}},
                data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
            )
            delivery = result["components"]["chatbot_runtime"]["output_delivery"]
            self.assertEqual(delivery["observed"], 7)
            self.assertEqual(delivery["sent"], 1)
            self.assertEqual(delivery["retryable_failure"], 3)
            self.assertEqual(delivery["permanent_failure"], 1)
            self.assertEqual(delivery["unknown"], 1)
            self.assertEqual(delivery["rejected"], 1)
            self.assertEqual(delivery["reason_counts"], {
                "provider_confirmed": 1,
                "provider_disconnected": 1,
                "authorization_blocked": 1,
                "provider_changed_before_delivery": 1,
                "provider_changed_before_moderation": 1,
            })
            self.assertEqual(delivery["by_kind"]["chat"]["permanent_failure"], 1)
            self.assertEqual(delivery["by_kind"]["chat"]["retryable_failure"], 1)
            self.assertEqual(delivery["by_kind"]["moderation"]["retryable_failure"], 1)
            self.assertEqual(delivery["by_kind"]["action_chat"]["retryable_failure"], 1)
            self.assertEqual(delivery["by_kind"]["moderation"]["rejected"], 1)
            encoded = json.dumps(delivery)
            self.assertNotIn("private-value", encoded)
            self.assertNotIn("private-kind", encoded)


    def test_output_delivery_issue_includes_safe_reason_and_kind_breakdown(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = build_diagnostics(
                runtime={
                    "running": True, "connected": True,
                    "output_diagnostics": [
                        {"status": "retryable_failure", "kind": "chat",
                         "reason": "provider_disconnected"},
                        {"status": "permanent_failure", "kind": "moderation",
                         "reason": "authorization_blocked"},
                        {"status": "unknown", "kind": "chat",
                         "reason": "private-token=secret"},
                    ],
                },
                llama={"connected": True, "reachable": True, "state": "ready", "models": []},
                streamerbot={"connected": True, "target": "host:8080"},
                capabilities={"status": "ready", "capabilities": {}},
                data_dir=root, model_dir=root, audit_file=root / "audit.jsonl",
            )
            issue = next(item for item in result["issues"]
                         if item["component"] == "Output delivery")
            self.assertIn("provider_disconnected: 1", issue["detail"])
            self.assertIn("authorization_blocked: 1", issue["detail"])
            self.assertIn("chat: 2 failed", issue["detail"])
            self.assertIn("moderation: 1 failed", issue["detail"])
            self.assertNotIn("private-token", issue["detail"])
            self.assertNotIn("secret", issue["detail"])
