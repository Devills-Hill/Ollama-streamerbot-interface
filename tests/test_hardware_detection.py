"""Tests for hardware discovery and llama.cpp configuration validation."""
import json
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path

from hardware_detection import (detect_hardware, detect_host_gpus, hardware_snapshot, read_hardware_settings,
                                 recommend_for_selected_model, read_host_gpu_telemetry, save_hardware_settings)


class HardwareDetectionTests(unittest.TestCase):
    def test_live_gpu_telemetry_is_validated_and_scoped_to_inventory(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "gpu-telemetry.json"
            inventory = [{"uuid": "GPU-known", "name": "Known GPU"}]
            path.write_text(json.dumps({
                "schema_version": 1, "status": "live",
                "captured_at": datetime.now(timezone.utc).isoformat(),
                "gpus": [
                    {"uuid": "GPU-known", "name": "Known GPU", "utilization_gpu_pct": 73,
                     "memory_used_mb": 4096, "memory_total_mb": 8192, "temperature_c": 62,
                     "power_draw_w": 110, "power_limit_w": 200},
                    {"uuid": "GPU-unlisted", "name": "Must not leak", "utilization_gpu_pct": 99},
                ],
            }), encoding="utf-8")
            result = read_host_gpu_telemetry(path, inventory)
            self.assertEqual(result["status"], "live")
            self.assertEqual(len(result["gpus"]), 1)
            self.assertEqual(result["gpus"][0]["uuid"], "GPU-known")
            self.assertEqual(result["gpus"][0]["utilization_gpu_pct"], 73.0)
            self.assertEqual(result["gpus"][0]["memory_used_mb"], 4096.0)

    def test_stale_gpu_telemetry_is_not_reported_as_live(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "gpu-telemetry.json"
            path.write_text(json.dumps({
                "schema_version": 1, "status": "live",
                "captured_at": (datetime.now(timezone.utc) - timedelta(seconds=60)).isoformat(),
                "gpus": [{"uuid": "GPU-known", "utilization_gpu_pct": 10}],
            }), encoding="utf-8")
            result = read_host_gpu_telemetry(path, [{"uuid": "GPU-known"}])
            self.assertEqual(result["status"], "stale")
            self.assertEqual(len(result["gpus"]), 1)
            self.assertEqual(result["gpus"][0]["telemetry_status"], "stale")
            self.assertIsNone(result["gpus"][0]["utilization_gpu_pct"])

    def test_missing_gpu_telemetry_is_unavailable_not_an_error(self):
        with tempfile.TemporaryDirectory() as directory:
            result = read_host_gpu_telemetry(Path(directory) / "missing.json", [])
            self.assertEqual(result["status"], "unavailable")
            self.assertEqual(result["gpus"], [])

    def test_missing_telemetry_keeps_detected_gpus_visible(self):
        with tempfile.TemporaryDirectory() as directory:
            inventory = [{"uuid": "GPU-known", "name": "Known GPU", "memory_mb": 8192}]
            result = read_host_gpu_telemetry(Path(directory) / "missing.json", inventory)
            self.assertEqual(result["status"], "unavailable")
            self.assertEqual(len(result["gpus"]), 1)
            self.assertEqual(result["gpus"][0]["name"], "Known GPU")
            self.assertEqual(result["gpus"][0]["memory_total_mb"], 8192)
            self.assertEqual(result["gpus"][0]["telemetry_status"], "unavailable")
            self.assertIsNone(result["gpus"][0]["memory_used_mb"])

    def test_partial_telemetry_marks_missing_devices_and_bounds_metrics(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "gpu-telemetry.json"
            inventory = [
                {"uuid": "GPU-one", "name": "GPU One", "memory_mb": 8192},
                {"uuid": "GPU-two", "name": "GPU Two", "memory_mb": 4096},
            ]
            path.write_text(json.dumps({
                "schema_version": 1, "status": "live",
                "captured_at": datetime.now(timezone.utc).isoformat(),
                "gpus": [
                    {"uuid": "GPU-one", "name": "Untrusted name", "utilization_gpu_pct": 150,
                     "memory_used_mb": 12000, "memory_total_mb": 16000, "temperature_c": 200,
                     "power_draw_w": True},
                    {"uuid": "GPU-unlisted", "utilization_gpu_pct": 90},
                ],
            }), encoding="utf-8")
            result = read_host_gpu_telemetry(path, inventory)
            self.assertEqual(result["status"], "live")
            self.assertEqual(len(result["gpus"]), 2)
            first, second = result["gpus"]
            self.assertEqual(first["name"], "GPU One")
            self.assertEqual(first["utilization_gpu_pct"], 100)
            self.assertEqual(first["memory_total_mb"], 8192)
            self.assertEqual(first["memory_used_mb"], 8192)
            self.assertIsNone(first["power_draw_w"])
            self.assertEqual(second["telemetry_status"], "missing")
            self.assertIsNone(second["utilization_gpu_pct"])

    def test_host_system_telemetry_is_allowlisted_and_validated(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "gpu-telemetry.json"
            path.write_text(json.dumps({
                "schema_version": 1, "status": "live",
                "captured_at": datetime.now(timezone.utc).isoformat(),
                "gpus": [],
                "system": {
                    "source": "attacker-controlled",
                    "cpu_utilization_pct": 42.5,
                    "memory_utilization_pct": 61,
                    "memory_used_mb": 8192,
                    "memory_total_mb": 16384,
                    "unexpected_secret": "must not pass through",
                    "metrics": {
                        "cpu": {"status": "live", "captured_at": datetime.now(timezone.utc).isoformat(), "age_seconds": 0.1},
                        "memory": {"status": "stale", "age_seconds": 8.5},
                        "unexpected": {"status": "live"},
                    },
                },
            }), encoding="utf-8")
            result = read_host_gpu_telemetry(path, [])
            self.assertEqual(result["system"]["source"], "host /proc")
            self.assertEqual(result["system"]["cpu_utilization_pct"], 42.5)
            self.assertEqual(result["system"]["metrics"]["cpu"]["status"], "live")
            self.assertEqual(result["system"]["metrics"]["memory"]["status"], "stale")
            self.assertNotIn("unexpected_secret", result["system"])
            self.assertNotIn("unexpected", result["system"]["metrics"])

    def test_invalid_host_system_metrics_are_unavailable_not_fabricated(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "gpu-telemetry.json"
            path.write_text(json.dumps({
                "schema_version": 1, "status": "live",
                "captured_at": datetime.now(timezone.utc).isoformat(),
                "gpus": [],
                "system": {
                    "cpu_utilization_pct": True,
                    "memory_utilization_pct": 140,
                    "memory_used_mb": -1,
                    "memory_total_mb": float("inf"),
                    "metrics": {
                        "cpu": {"status": ["live"]},
                        "memory": {"status": "live", "age_seconds": -4},
                    },
                },
            }), encoding="utf-8")
            result = read_host_gpu_telemetry(path, [])
            system = result["system"]
            self.assertIsNone(system["cpu_utilization_pct"])
            self.assertIsNone(system["memory_utilization_pct"])
            self.assertIsNone(system["memory_used_mb"])
            self.assertIsNone(system["memory_total_mb"])
            self.assertEqual(system["metrics"]["cpu"]["status"], "unavailable")
            self.assertEqual(system["metrics"]["memory"]["status"], "unavailable")
            self.assertIsNone(system["metrics"]["memory"]["age_seconds"])

    def test_missing_host_system_telemetry_returns_explicit_unavailable_states(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "gpu-telemetry.json"
            path.write_text(json.dumps({
                "schema_version": 1, "status": "live",
                "captured_at": datetime.now(timezone.utc).isoformat(),
                "gpus": [],
            }), encoding="utf-8")
            result = read_host_gpu_telemetry(path, [])
            self.assertEqual(result["system"]["metrics"]["cpu"]["status"], "unavailable")
            self.assertEqual(result["system"]["metrics"]["memory"]["status"], "unavailable")
            self.assertIsNone(result["system"]["memory_used_mb"])

    def test_host_system_telemetry_buffers_brief_missing_samples_for_five_seconds(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "gpu-telemetry.json"
            inventory = []
            captured = datetime.now(timezone.utc).isoformat()
            payload = {
                "schema_version": 1, "status": "live", "captured_at": captured, "gpus": [],
                "system": {
                    "cpu_utilization_pct": 42.5, "memory_utilization_pct": 61.0,
                    "memory_used_mb": 8192, "memory_total_mb": 16384,
                    "metrics": {
                        "cpu": {"status": "live", "captured_at": captured},
                        "memory": {"status": "live", "captured_at": captured},
                    },
                },
            }
            path.write_text(json.dumps(payload), encoding="utf-8")
            first = read_host_gpu_telemetry(path, inventory)
            self.assertEqual(first["system"]["metrics"]["cpu"]["status"], "live")
            self.assertEqual(first["system"]["metrics"]["memory"]["status"], "live")

            payload["system"]["metrics"] = {
                "cpu": {"status": "unavailable"},
                "memory": {"status": "unavailable"},
            }
            payload["system"].pop("cpu_utilization_pct")
            payload["system"].pop("memory_utilization_pct")
            payload["system"].pop("memory_used_mb")
            payload["system"].pop("memory_total_mb")
            path.write_text(json.dumps(payload), encoding="utf-8")
            buffered = read_host_gpu_telemetry(path, inventory)
            self.assertEqual(buffered["system"]["metrics"]["cpu"]["status"], "stale")
            self.assertEqual(buffered["system"]["metrics"]["memory"]["status"], "stale")
            self.assertEqual(buffered["system"]["cpu_utilization_pct"], 42.5)
            self.assertEqual(buffered["system"]["memory_utilization_pct"], 61.0)
            self.assertEqual(buffered["system"]["memory_used_mb"], 8192.0)
            self.assertEqual(buffered["system"]["memory_total_mb"], 16384.0)
            self.assertLessEqual(buffered["system"]["metrics"]["cpu"]["age_seconds"], 5.0)

    def test_host_system_telemetry_buffers_a_brief_missing_collector_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "gpu-telemetry.json"
            captured = datetime.now(timezone.utc).isoformat()
            payload = {
                "schema_version": 1, "status": "live", "captured_at": captured, "gpus": [],
                "system": {
                    "cpu_utilization_pct": 35.0, "memory_utilization_pct": 54.0,
                    "memory_used_mb": 7000, "memory_total_mb": 16000,
                    "metrics": {
                        "cpu": {"status": "live", "captured_at": captured},
                        "memory": {"status": "live", "captured_at": captured},
                    },
                },
            }
            path.write_text(json.dumps(payload), encoding="utf-8")
            read_host_gpu_telemetry(path, [])
            path.unlink()

            result = read_host_gpu_telemetry(path, [])
            self.assertEqual(result["status"], "unavailable")
            self.assertEqual(result["system"]["metrics"]["cpu"]["status"], "stale")
            self.assertEqual(result["system"]["metrics"]["memory"]["status"], "stale")
            self.assertEqual(result["system"]["cpu_utilization_pct"], 35.0)
            self.assertEqual(result["system"]["memory_utilization_pct"], 54.0)
            self.assertEqual(result["system"]["memory_used_mb"], 7000.0)
            self.assertEqual(result["system"]["memory_total_mb"], 16000.0)

    def test_host_system_telemetry_does_not_buffer_samples_older_than_five_seconds(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "gpu-telemetry.json"
            old_sample = (datetime.now(timezone.utc) - timedelta(seconds=7)).isoformat()
            payload = {
                "schema_version": 1, "status": "live", "captured_at": old_sample, "gpus": [],
                "system": {
                    "cpu_utilization_pct": 42.5, "memory_utilization_pct": 61.0,
                    "memory_used_mb": 8192, "memory_total_mb": 16384,
                    "metrics": {
                        "cpu": {"status": "live", "captured_at": old_sample},
                        "memory": {"status": "live", "captured_at": old_sample},
                    },
                },
            }
            path.write_text(json.dumps(payload), encoding="utf-8")
            # Prime the cache with a valid sample, then mark the source unavailable.
            primed = read_host_gpu_telemetry(path, [])
            self.assertEqual(primed["system"]["cpu_utilization_pct"], 42.5)
            payload["system"]["metrics"] = {
                "cpu": {"status": "unavailable"},
                "memory": {"status": "unavailable"},
            }
            payload["system"].pop("cpu_utilization_pct")
            payload["system"].pop("memory_utilization_pct")
            payload["system"].pop("memory_used_mb")
            payload["system"].pop("memory_total_mb")
            path.write_text(json.dumps(payload), encoding="utf-8")
            result = read_host_gpu_telemetry(path, [])
            self.assertEqual(result["system"]["metrics"]["cpu"]["status"], "unavailable")
            self.assertIsNone(result["system"]["cpu_utilization_pct"])
            self.assertEqual(result["system"]["metrics"]["memory"]["status"], "unavailable")

    def test_detect_hardware_returns_safe_recommendations(self):
        result = detect_hardware()
        self.assertGreaterEqual(result["cpu"]["logical_cores"], 1)
        self.assertGreaterEqual(result["recommendations"]["cpu_threads"], 1)
        self.assertEqual(result["recommendations"]["context_size"], 4096)

    def test_model_aware_recommendation_caps_context_and_gpu_layers(self):
        hardware = {
            "cpu": {"logical_cores": 16},
            "gpu": {"available": True, "memory_mb": 8192},
            "recommendations": {
                "backend_mode": "cuda", "cpu_threads": 8,
                "gpu_layers": 99, "context_size": 4096, "parallel": 1,
                "reason": "generic",
            },
        }
        model = {
            "name": "Example GGUF", "filename": "example.gguf",
            "size_bytes": 8 * 1024**3, "block_count": 32,
            "context_length": 2048,
        }
        result = recommend_for_selected_model(hardware, model)
        self.assertEqual(result["context_size"], 2048)
        self.assertGreaterEqual(result["gpu_layers"], 1)
        self.assertLess(result["gpu_layers"], 32)
        self.assertIn("estimated GPU offload", result["reason"])

    def test_missing_vram_or_model_metadata_never_forces_gpu_offload(self):
        hardware = {
            "gpu": {"available": True, "memory_mb": None},
            "recommendations": {
                "backend_mode": "cuda", "cpu_threads": 4,
                "gpu_layers": 99, "context_size": 4096, "parallel": 1,
                "reason": "generic",
            },
        }
        result = recommend_for_selected_model(hardware, {"context_length": 8192})
        self.assertEqual(result["backend_mode"], "auto")
        self.assertEqual(result["gpu_layers"], 0)

    def test_save_and_read_hardware_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            hardware = detect_hardware()
            settings = {
                "tuning_mode": "manual", "backend_mode": "cpu", "cpu_threads": 1,
                "gpu_layers": 0, "context_size": 4096, "parallel": 1,
            }
            saved = save_hardware_settings(Path(directory), settings)
            self.assertEqual(read_hardware_settings(Path(directory)), saved)
            # No applied snapshot exists yet, so restart state is unknown rather than true/false.
            self.assertIsNone(hardware_snapshot(Path(directory))["restart_required"])

    def test_saved_automatic_model_aware_values_survive_host_apply_reads(self):
        from hardware_detection import mark_hardware_applied, read_applied_hardware_settings

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            model_aware = {
                "cpu": {"logical_cores": 8},
                "gpu": {"available": True, "memory_mb": 8192}, "gpus": [{"uuid": "GPU-test"}],
                "recommendations": {
                    "backend_mode": "cuda", "cpu_threads": 4,
                    "gpu_layers": 20, "context_size": 2048, "parallel": 1,
                    "reason": "selected model",
                },
            }
            generic = {
                "cpu": {"logical_cores": 8},
                "gpu": {"available": True, "memory_mb": 8192}, "gpus": [{"uuid": "GPU-test"}],
                "recommendations": {
                    "backend_mode": "cuda", "cpu_threads": 8,
                    "gpu_layers": 99, "context_size": 4096, "parallel": 1,
                    "reason": "generic",
                },
            }
            settings = save_hardware_settings(root, {
                "tuning_mode": "automatic", "backend_mode": "auto",
                "cpu_threads": 1, "gpu_layers": 0, "context_size": 512, "parallel": 1,
            }, hardware=model_aware)
            self.assertEqual(settings["context_size"], 2048)
            self.assertEqual(read_hardware_settings(root, generic)["context_size"], 2048)
            mark_hardware_applied(root, settings, hardware=generic)
            self.assertEqual(read_applied_hardware_settings(root, generic)["context_size"], 2048)

    def test_applied_parallel_slots_are_persisted_without_fallback(self):
        from hardware_detection import mark_hardware_applied, read_applied_hardware_settings

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            hardware = {
                "cpu": {"logical_cores": 8},
                "gpu": {"available": True, "memory_mb": 8192}, "gpus": [{"uuid": "GPU-test"}],
                "recommendations": {
                    "backend_mode": "cuda", "cpu_threads": 4,
                    "gpu_layers": 20, "context_size": 4096, "parallel": 1,
                    "reason": "test",
                },
            }
            settings = {
                "tuning_mode": "manual", "backend_mode": "cuda",
                "cpu_threads": 4, "gpu_layers": 20, "context_size": 4096,
                "parallel": 3, "inference_gpu_uuids": ["GPU-test"],
            }
            mark_hardware_applied(root, settings, hardware=hardware)
            applied = read_applied_hardware_settings(root, hardware)
            self.assertEqual(applied["parallel"], 3)

    def test_host_inventory_lists_multiple_gpus(self):
        import json
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "gpu-inventory.json"
            path.write_text(json.dumps({"gpus": [
                {"uuid": "GPU-a1", "name": "GPU One", "memory_total_mb": 8192, "memory_free_mb": 7000},
                {"uuid": "GPU-b2", "name": "GPU Two", "memory_total_mb": 4096, "memory_free_mb": 3000},
            ]}), encoding="utf-8")
            self.assertEqual([gpu["uuid"] for gpu in detect_host_gpus(path)], ["GPU-a1", "GPU-b2"])

    def test_gpu_selection_rejects_unknown_and_duplicate_uuids(self):
        from hardware_detection import validate_hardware_settings
        hardware = {"cpu": {"logical_cores": 4}, "gpus": [{"uuid": "GPU-a1"}],
                    "recommendations": {"backend_mode": "cpu", "cpu_threads": 4, "gpu_layers": 0, "context_size": 4096, "parallel": 1}}
        base = {"tuning_mode": "manual", "backend_mode": "cpu", "cpu_threads": 2, "gpu_layers": 0, "context_size": 4096, "parallel": 1}
        with self.assertRaises(ValueError): validate_hardware_settings({**base, "inference_gpu_uuids": ["GPU-missing"]}, hardware)
        with self.assertRaises(ValueError): validate_hardware_settings({**base, "inference_gpu_uuids": ["GPU-a1", "GPU-a1"]}, hardware)

    def test_invalid_cpu_gpu_and_context_combinations_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            hardware = detect_hardware()
            with self.assertRaises(ValueError):
                save_hardware_settings(Path(directory), {
                    "tuning_mode": "manual", "backend_mode": "cpu", "cpu_threads": 1, "gpu_layers": 20, "context_size": 4096, "parallel": 1,
                })
            with self.assertRaises(ValueError):
                save_hardware_settings(Path(directory), {
                    "tuning_mode": "manual", "backend_mode": "auto", "cpu_threads": 1, "gpu_layers": 99, "context_size": 4096, "parallel": 1,
                } if not hardware["gpu"]["available"] else {
                    "tuning_mode": "manual", "backend_mode": "auto", "cpu_threads": 1, "gpu_layers": 99, "context_size": 999999, "parallel": 1,
                })


if __name__ == "__main__":
    unittest.main()
