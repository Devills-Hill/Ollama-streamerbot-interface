import json
import tempfile
import unittest
from pathlib import Path

from viewer_memory import (
    extract_explicit_viewer_facts,
    merge_explicit_viewer_facts,
    merge_owner_editable_fields,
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
        raw = json.dumps({"12345": {
            "interests": ["Minecraft", "astronomy"],
            "fact_provenance": [
                {"field": "interests", "value": "Minecraft", "origin": "viewer_explicit",
                 "source_message": "I like Minecraft.", "observed_at": 1000, "confidence": 0.9, "status": "active"},
                {"field": "interests", "value": "astronomy", "origin": "viewer_explicit",
                 "source_message": "I like astronomy.", "observed_at": 1001, "confidence": 0.9, "status": "active"},
            ],
        }})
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

    def test_explicit_facts_record_source_timestamp_and_confidence(self):
        updated = merge_explicit_viewer_facts("{}", "12345", "I love astronomy.")
        fact = updated["12345"]["fact_provenance"][0]
        self.assertEqual(fact["field"], "interests")
        self.assertEqual(fact["value"], "astronomy")
        self.assertEqual(fact["origin"], "viewer_explicit")
        self.assertEqual(fact["source_message"], "I love astronomy.")
        self.assertGreater(fact["observed_at"], 0)
        self.assertEqual(fact["confidence"], 0.9)
        self.assertEqual(fact["status"], "active")

    def test_owner_provenance_is_not_retracted_by_viewer_correction(self):
        raw = json.dumps({"12345": {
            "interests": ["Minecraft"],
            "fact_provenance": [
                {"field": "interests", "value": "Minecraft", "origin": "owner",
                 "source_message": "", "observed_at": 1000, "confidence": 1.0, "status": "active"},
            ],
        }})
        updated = merge_explicit_viewer_facts(raw, "12345", "I don't like Minecraft anymore.")
        self.assertEqual(updated["12345"]["interests"], ["Minecraft"])
        self.assertEqual(updated["12345"]["fact_provenance"][0]["status"], "active")

    def test_partial_explicit_correction_retracts_matching_provenance(self):
        raw = json.dumps({"12345": {
            "interests": ["Minecraft games", "astronomy"],
            "fact_provenance": [
                {"field": "interests", "value": "Minecraft games", "origin": "viewer_explicit",
                 "source_message": "I love Minecraft games.", "observed_at": 1000, "confidence": 0.9, "status": "active"},
                {"field": "interests", "value": "astronomy", "origin": "viewer_explicit",
                 "source_message": "I love astronomy.", "observed_at": 1001, "confidence": 0.9, "status": "active"},
            ],
        }})
        updated = merge_explicit_viewer_facts(raw, "12345", "I don't like Minecraft anymore.")
        self.assertEqual(updated["12345"]["interests"], ["astronomy"])
        self.assertEqual(updated["12345"]["fact_provenance"][0]["status"], "retracted")
        self.assertEqual(updated["12345"]["fact_provenance"][1]["status"], "active")

    def test_owner_profile_edit_supersedes_stale_learned_and_owner_facts(self):
        raw = json.dumps({"12345": {
            "preferred_name": "OldName",
            "interests": ["astronomy", "Minecraft", "chess"],
            "community_jokes": ["old joke"],
            "fact_provenance": [
                {"field": "preferred_name", "value": "OldName", "origin": "viewer_explicit",
                 "source_message": "Call me OldName.", "observed_at": 1000, "confidence": 0.9, "status": "active"},
                {"field": "interests", "value": "astronomy", "origin": "viewer_explicit",
                 "source_message": "I love astronomy.", "observed_at": 1001, "confidence": 0.9, "status": "active"},
                {"field": "interests", "value": "Minecraft", "origin": "viewer_explicit",
                 "source_message": "I love Minecraft.", "observed_at": 1002, "confidence": 0.9, "status": "active"},
                {"field": "interests", "value": "chess", "origin": "owner",
                 "source_message": "", "observed_at": 1003, "confidence": 1.0, "status": "active"},
            ],
        }})
        updated = merge_owner_editable_fields(
            raw, "12345", "Boogaa", ["astronomy"], ["new joke"],
        )
        facts = updated["12345"]["fact_provenance"]
        self.assertEqual([fact["status"] for fact in facts[:4]], ["superseded"] * 4)
        self.assertEqual(
            [(fact["field"], fact["value"], fact["origin"], fact["status"])
             for fact in facts[4:]],
            [
                ("preferred_name", "Boogaa", "owner", "active"),
                ("interests", "astronomy", "owner", "active"),
                ("community_jokes", "new joke", "owner", "active"),
            ],
        )
        self.assertEqual(updated["12345"]["interests"], ["astronomy"])


    def test_owner_can_curate_preferences_with_provenance(self):
        raw = json.dumps({"12345": {
            "preferences": ["tea over coffee"],
            "fact_provenance": [
                {"field": "preferences", "value": "tea over coffee", "origin": "viewer_explicit",
                 "source_message": "I prefer tea over coffee.", "observed_at": 1000,
                 "confidence": 0.9, "status": "active"},
            ],
        }})
        updated = merge_owner_editable_fields(
            raw, "12345", "", [], [], ["coffee over tea", "quiet streams"],
        )
        record = updated["12345"]
        self.assertEqual(record["preferences"], ["coffee over tea", "quiet streams"])
        facts = record["fact_provenance"]
        self.assertEqual(facts[0]["status"], "superseded")
        self.assertEqual(
            [(fact["value"], fact["origin"], fact["status"]) for fact in facts[1:]],
            [("coffee over tea", "owner", "active"), ("quiet streams", "owner", "active")],
        )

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
