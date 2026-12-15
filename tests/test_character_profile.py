"""Tests for structured character profile persistence and safety."""
import tempfile
import unittest
from pathlib import Path

from character_profile import (
    build_character_guidance, default_character_profile, list_character_profile_versions,
    read_character_profile, restore_character_profile_version, save_character_profile,
)


class CharacterProfileTests(unittest.TestCase):
    def test_save_profile_builds_supplementary_guidance_and_versions_previous_edits(self):
        with tempfile.TemporaryDirectory() as directory:
            first = default_character_profile()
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
