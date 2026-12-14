import json
import tempfile
import unittest
from pathlib import Path

from viewer_memory import (
    extract_explicit_viewer_facts,
    merge_explicit_viewer_facts,
    read_viewer_memory_file,
    save_viewer_memory_file,
)


class ExplicitViewerProfileExtractionTests(unittest.TestCase):
    def test_extracts_only_direct_self_descriptions(self):
        facts = extract_explicit_viewer_facts(
            "I love astronomy. My favorite game is Minecraft."
        )
        self.assertEqual(facts["interests"], ["astronomy", "Minecraft"])
        self.assertEqual(extract_explicit_viewer_facts("I prefer tea over coffee.")["preferences"], ["tea over coffee"])

    def test_extracts_explicit_preferred_name_and_running_joke(self):
        facts = extract_explicit_viewer_facts(
            "Call me Boogaa. Our running joke is that the toaster is sentient."
        )
        self.assertEqual(facts["preferred_name"], "Boogaa")
        self.assertEqual(facts["community_jokes"], ["that the toaster is sentient"])

    def test_ignores_unstated_inferences_and_sensitive_disclosures(self):
        self.assertEqual(extract_explicit_viewer_facts("I was at work yesterday."), {})
        self.assertEqual(extract_explicit_viewer_facts("I have a medical diagnosis."), {})

    def test_merges_deduplicates_and_preserves_owner_curated_values(self):
        raw = json.dumps({
            "12345": {
                "preferred_name": "OwnerName",
                "interests": ["gaming"],
                "relationship_context": ["Owner confirmed this context"],
            }
        })
        updated = merge_explicit_viewer_facts(raw, "12345", "I love gaming and astronomy.")
        record = updated["12345"]
        self.assertEqual(record["preferred_name"], "OwnerName")
        self.assertEqual(record["interests"], ["gaming", "gaming and astronomy"])
        self.assertEqual(record["relationship_context"], ["Owner confirmed this context"])

    def test_does_not_cross_viewer_boundaries(self):
        raw = json.dumps({"67890": {"interests": ["chess"]}})
        updated = merge_explicit_viewer_facts(raw, "12345", "I enjoy astronomy.")
        self.assertEqual(updated["67890"]["interests"], ["chess"])
        self.assertEqual(updated["12345"]["interests"], ["astronomy"])

    def test_explicit_correction_removes_outdated_learned_interest(self):
        raw = json.dumps({"12345": {"interests": ["Minecraft", "astronomy"]}})
        updated = merge_explicit_viewer_facts(raw, "12345", "I don't like Minecraft anymore.")
        self.assertEqual(updated["12345"]["interests"], ["astronomy"])

    def test_profile_context_only_includes_relevant_facts_and_preferred_name(self):
        raw = json.dumps({"12345": {
            "preferred_name": "Boogaa",
            "interests": ["astronomy", "Minecraft"],
            "preferences": ["tea over coffee"],
            "community_jokes": ["the toaster is sentient"],
        }})
        from viewer_memory import ViewerMemory
        context = ViewerMemory.format_viewer_memory_context(raw, "12345", "I found a new planet in astronomy")
        self.assertIn("Boogaa", context)
        self.assertIn("astronomy", context)
        self.assertNotIn("Minecraft", context)
        self.assertNotIn("toaster", context)

    def test_profile_is_saved_through_private_atomic_store(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "viewer_memory.json"
            records = merge_explicit_viewer_facts("{}", "12345", "I like astronomy.")
            save_viewer_memory_file(path, records)
            loaded = json.loads(read_viewer_memory_file(path))
            self.assertEqual(loaded["12345"]["interests"], ["astronomy"])
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
