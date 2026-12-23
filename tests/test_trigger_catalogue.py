from __future__ import annotations

import unittest

from trigger_catalogue import get_trigger_catalogue


class NativeTriggerCatalogueTests(unittest.TestCase):
    def test_catalogue_is_categorized_searchable_and_reports_runtime_status(self):
        items = get_trigger_catalogue()
        by_type = {item["type"]: item for item in items}
        self.assertEqual(len(items), 10)
        self.assertEqual(by_type["chat.command"]["category"], "Chat")
        self.assertEqual(by_type["channel.raid"]["category"], "Channel")
        self.assertEqual(by_type["stream.offline"]["status"], "supported_with_safety_gate")
        self.assertEqual(by_type["timer.interval"]["status"], "configuration_only")
        self.assertEqual(by_type["manual"]["status"], "configuration_only")
        self.assertTrue(all(item["description"] and isinstance(item["fields"], list) for item in items))

    def test_catalogue_returns_detached_field_schemas(self):
        first = get_trigger_catalogue()
        first[0]["fields"][0]["label"] = "mutated"
        second = get_trigger_catalogue()
        self.assertNotEqual(second[0]["fields"][0]["label"], "mutated")


if __name__ == "__main__":
    unittest.main()
