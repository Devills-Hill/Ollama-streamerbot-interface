"""Tests for declarative capability contracts and manifest safety."""
import unittest

from capability_contracts import (
    ALLOWED_PERMISSIONS, builtin_capability_manifests, validate_capability_manifest,
)


class CapabilityContractTests(unittest.TestCase):
    def test_builtin_manifests_are_versioned_and_dependencies_resolve(self):
        manifests = builtin_capability_manifests()
        by_id = {item["id"]: item for item in manifests}
        self.assertIn("local-inference", by_id)
        self.assertIn("model-manager", by_id)
        self.assertIn("native-actions", by_id)
        self.assertIn("native-twitch-connection", by_id)
        self.assertFalse(any("streamerbot" in item["id"] for item in manifests))
        self.assertTrue(all(item["schema_version"] == 1 for item in manifests))
        self.assertTrue(all(item["compatibility"]["minimum_app_version"] == "1.0.0" for item in manifests))
        self.assertTrue(all(
            dependency in by_id
            for item in manifests for dependency in item["dependencies"]
        ))
        self.assertTrue(all(
            permission in ALLOWED_PERMISSIONS
            for item in manifests for permission in item["permissions"]
        ))

    def test_manifest_rejects_executable_entrypoints_and_unknown_permissions(self):
        manifest = builtin_capability_manifests()[0]
        with self.assertRaises(ValueError):
            validate_capability_manifest({**manifest, "entrypoint": "os.system"})
        with self.assertRaises(ValueError):
            validate_capability_manifest({**manifest, "permissions": ["host.shell"]})

    def test_manifest_rejects_non_integer_schema_versions(self):
        manifest = builtin_capability_manifests()[0]
        for schema_version in (True, 1.0, "1"):
            with self.subTest(schema_version=schema_version):
                with self.assertRaises(ValueError):
                    validate_capability_manifest({**manifest, "schema_version": schema_version})

    def test_manifest_rejects_self_dependency(self):
        manifest = builtin_capability_manifests()[0]
        with self.assertRaises(ValueError):
            validate_capability_manifest({**manifest, "dependencies": [manifest["id"]]})

    def test_manifest_rejects_reversed_compatibility_range(self):
        manifest = builtin_capability_manifests()[0]
        compatibility = {
            "minimum_app_version": "2.0.0",
            "maximum_app_version": "1.99.99",
        }
        with self.assertRaises(ValueError):
            validate_capability_manifest({**manifest, "compatibility": compatibility})

    def test_manifest_rejects_oversized_compatibility_version(self):
        manifest = builtin_capability_manifests()[0]
        compatibility = {
            "minimum_app_version": "1" * 100 + ".0.0",
            "maximum_app_version": "2.0.0",
        }
        with self.assertRaises(ValueError):
            validate_capability_manifest({**manifest, "compatibility": compatibility})

    def test_manifest_rejects_deep_configuration_schema(self):
        manifest = builtin_capability_manifests()[0]
        schema = {}
        current = schema
        for _ in range(10):
            current["nested"] = {}
            current = current["nested"]
        with self.assertRaises(ValueError):
            validate_capability_manifest({**manifest, "config_schema": schema})

    def test_manifest_rejects_oversized_and_non_json_configuration_schema(self):
        manifest = builtin_capability_manifests()[0]
        invalid_schemas = (
            {"description": "x" * (16 * 1024)},
            {"values": [None] * 129},
            {"value": float("nan")},
            {"value": object()},
            {1: "non-string key"},
        )
        for schema in invalid_schemas:
            with self.subTest(schema_type=type(schema).__name__):
                with self.assertRaises(ValueError):
                    validate_capability_manifest({**manifest, "config_schema": schema})

    def test_manifest_accepts_bounded_nested_json_configuration_schema(self):
        manifest = builtin_capability_manifests()[0]
        schema = {
            "type": "object",
            "properties": {
                "enabled": {"type": "boolean", "default": True},
                "threshold": {"type": "number", "minimum": 0.0, "maximum": 1.0},
            },
        }
        validated = validate_capability_manifest({**manifest, "config_schema": schema})
        self.assertEqual(validated["config_schema"], schema)

    def test_manifest_rejects_invalid_types_and_duplicate_dependencies(self):
        manifest = builtin_capability_manifests()[0]
        with self.assertRaises(ValueError):
            validate_capability_manifest({**manifest, "type": []})
        with self.assertRaises(ValueError):
            validate_capability_manifest({**manifest, "dependencies": ["model-manager", "model-manager"]})


if __name__ == "__main__":
    unittest.main()
