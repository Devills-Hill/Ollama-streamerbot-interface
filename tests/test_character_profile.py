"""Tests for structured character profile persistence and safety."""
import tempfile
import unittest
from pathlib import Path

from character_profile import (
    build_character_guidance, default_character_profile, list_character_profile_versions,
    read_character_profile, restore_character_profile_version, save_character_profile,
    delete_named_character, export_named_character, import_named_character, list_named_characters, read_named_character, save_named_character,
)


class CharacterProfileTests(unittest.TestCase):
    def test_save_profile_builds_supplementary_guidance_and_versions_previous_edits(self):
        with tempfile.TemporaryDirectory() as directory:
            first = default_character_profile()
            self.assertEqual(first["name"], "Companion")
            first["short_description"] = "A curious robot."
            save_character_profile(Path(directory), first)
            second = default_character_profile()
            second["voice_style"] = "Warm, curious and concise."
            save_character_profile(Path(directory), second)
            self.assertEqual(read_character_profile(Path(directory))["voice_style"], second["voice_style"])
            versions = list_character_profile_versions(Path(directory))
            self.assertEqual(len(versions), 1)
            restored = restore_character_profile_version(
                Path(directory), versions[0]["id"],
                "RESTORE CHARACTER VERSION " + versions[0]["id"],
            )
            self.assertEqual(restored["profile"]["short_description"], "A curious robot.")
            guidance = build_character_guidance(restored["profile"])
            self.assertIn("must never override", guidance)
            self.assertNotIn("Number 5", guidance)

    def test_named_character_library_create_update_load_and_delete(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            profile = default_character_profile(); profile["name"] = "Quiet Observer"
            created = save_named_character(data_dir, profile); character_id = created["id"]
            self.assertEqual(len(list_named_characters(data_dir)), 1)
            self.assertEqual(read_named_character(data_dir, character_id)["name"], "Quiet Observer")
            changed = default_character_profile(); changed["name"] = "Quiet Observer"; changed["voice_style"] = "Calm"
            save_named_character(data_dir, changed, character_id)
            self.assertEqual(read_named_character(data_dir, character_id)["voice_style"], "Calm")
            self.assertEqual(delete_named_character(data_dir, character_id), [])
            with self.assertRaises(ValueError): read_named_character(data_dir, character_id)

    def test_named_character_export_import_round_trip_and_rejects_invalid_files(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            profile = default_character_profile()
            profile["name"] = "Shared Character"
            profile["short_description"] = "Portable profile."
            saved = save_named_character(data_dir, profile)
            document = export_named_character(data_dir, saved["id"])
            self.assertEqual(document["format"], "saint-character-profile")
            self.assertEqual(document["schema_version"], 1)
            with self.assertRaisesRegex(ValueError, "identical character profile"):
                import_named_character(data_dir, document)
            self.assertEqual(len(list_named_characters(data_dir)), 1)
            distinct_profile = dict(profile)
            distinct_profile["voice_style"] = "A genuinely different voice."
            distinct_document = dict(document, profile=distinct_profile)
            imported = import_named_character(data_dir, distinct_document)
            self.assertNotEqual(imported["id"], saved["id"])
            self.assertEqual(read_named_character(data_dir, imported["id"]), distinct_profile)
            with self.assertRaises(ValueError):
                import_named_character(data_dir, {"format": "unknown", "schema_version": 1, "profile": profile})

    def test_profile_rejects_oversized_and_empty_identity(self):
        with self.assertRaises(ValueError):
            payload = default_character_profile()
            payload["name"] = ""
            save_character_profile(Path("/tmp"), payload)
        with self.assertRaises(ValueError):
            payload = default_character_profile()
            payload["backstory"] = "x" * 3001
            save_character_profile(Path("/tmp"), payload)


if __name__ == "__main__":
    unittest.main()
