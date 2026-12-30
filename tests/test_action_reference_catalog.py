import json
import tempfile
import unittest
from pathlib import Path

from action_reference_catalog import (
    load_core_subaction_reference_catalog,
    search_core_subaction_reference_catalog,
)


class CoreSubactionReferenceCatalogTests(unittest.TestCase):
    def test_loads_documentation_entries_as_reference_only(self):
        records = load_core_subaction_reference_catalog()
        self.assertEqual(len(records), 82)
        self.assertTrue(all(item["execution_status"] == "reference_only" for item in records))
        self.assertEqual(search_core_subaction_reference_catalog("run action", records=records)[0]["key"],
                         "core/actions/run-action")

    def test_search_filters_by_category_and_is_case_insensitive(self):
        records = load_core_subaction_reference_catalog()
        result = search_core_subaction_reference_catalog("GLOBAL", category="globals", records=records)
        self.assertTrue(result)
        self.assertTrue(all(item["category"] == "globals" for item in result))

    def test_accepts_documented_core_keys_with_one_or_three_path_segments(self):
        document = {"schemaVersion": 1, "kind": "documentation-reference-index",
                    "sourcePageCount": 2, "records": [
                        {"key": "core/delay", "title": "Delay", "category": "delay"},
                        {"key": "core/points/admin/get-points-definition",
                         "title": "Get Points Definition", "category": "points"}]}
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "index.json"
            path.write_text(json.dumps(document), encoding="utf-8")
            records = load_core_subaction_reference_catalog(path)
        self.assertEqual([item["key"] for item in records],
                         ["core/delay", "core/points/admin/get-points-definition"])
        self.assertTrue(all(item["execution_status"] == "reference_only" for item in records))

    def test_rejects_duplicate_documentation_keys(self):
        document = {"schemaVersion": 1, "kind": "documentation-reference-index",
                    "sourcePageCount": 2, "records": [
                        {"key": "core/actions/run-action", "title": "Run Action", "category": "actions"},
                        {"key": "core/actions/run-action", "title": "Run Action Again", "category": "actions"}]}
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "index.json"
            path.write_text(json.dumps(document), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_core_subaction_reference_catalog(path)

    def test_rejects_unexpected_record_fields_and_boolean_version(self):
        base = {"schemaVersion": True, "kind": "documentation-reference-index",
                "sourcePageCount": 1, "records": [
                    {"key": "core/actions/run-action", "title": "Run Action",
                     "category": "actions", "executable": True}]}
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "index.json"
            path.write_text(json.dumps(base), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_core_subaction_reference_catalog(path)

    def test_rejects_invalid_search_bounds_and_types(self):
        for kwargs in ({"query": []}, {"query": "x" * 161}, {"limit": 0}, {"limit": True},
                       {"category": []}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                search_core_subaction_reference_catalog(**kwargs)


    def test_dashboard_catalogue_endpoint_uses_validated_search_and_reference_only_loader(self):
        webapp = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        self.assertIn("load_core_subaction_reference_catalog", webapp)
        self.assertIn("search_core_subaction_reference_catalog", webapp)
        self.assertIn('urlsplit(self.path).path == "/api/v1/actions/catalogue/core"', webapp)
        self.assertIn('"query", "category", "limit"', webapp)
        self.assertIn('"Core reference catalogue query is invalid."', webapp)


if __name__ == "__main__":
    unittest.main()
