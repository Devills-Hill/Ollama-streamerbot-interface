"""Tests for the UI-independent privacy-preserving viewer memory helpers."""

import json
import os
import tempfile
import time
import unittest
from pathlib import Path

from viewer_memory import MAX_VIEWER_MEMORY_FILE_BYTES, ViewerMemory, read_viewer_memory_file, save_viewer_memory_file


class ViewerMemoryTests(unittest.TestCase):
    def test_desktop_edit_merge_preserves_pp_and_relationship_history(self):
        raw = json.dumps({
            "1001": {
                "preferred_name": "Ada",
                "interests": ["robotics"],
                "pp_measurements": [4, 12, 27],
                "relationship_context": ["long-time community regular"],
                "shared_moments": ["helped test the bot"],
            }
        })
        updated = ViewerMemory.merge_owner_editable_fields(
            raw, "1001", "Ada Lovelace", ["AI"], ["robot joke"],
        )
        self.assertEqual(updated["1001"]["preferred_name"], "Ada Lovelace")
        self.assertEqual(updated["1001"]["interests"], ["AI"])
        self.assertEqual(updated["1001"]["community_jokes"], ["robot joke"])
        self.assertEqual(updated["1001"]["pp_measurements"], [4, 12, 27])
        self.assertEqual(updated["1001"]["relationship_context"], ["long-time community regular"])
        self.assertEqual(updated["1001"]["shared_moments"], ["helped test the bot"])

    def test_owner_confirmed_relationship_notes_are_validated_and_scoped(self):
        raw = json.dumps({
            "1001": {"preferred_name": "Ada", "relationship_context": ["Regular robotics collaborator"],
                    "shared_moments": ["Celebrated the stream's first robot build"]},
            "1002": {"preferred_name": "Grace"},
        })
        context = ViewerMemory.format_viewer_memory_context(
            raw, "1001", "Let us talk about robotics and the first robot build."
        )
        self.assertIn("Regular robotics collaborator", context)
        self.assertIn("first robot build", context)
        self.assertNotIn("Regular robotics collaborator", ViewerMemory.format_viewer_memory_context(raw, "1002"))
        with self.assertRaises(ValueError):
            ViewerMemory.parse_viewer_memory(json.dumps({
                "1001": {"relationship_context": ["email me at viewer@example.com"]}
            }))

    def test_records_are_isolated_by_numeric_platform_user_id(self):
        raw = json.dumps({
            "1001": {"preferred_name": "Ada", "interests": ["robotics"]},
            "1002": {"preferred_name": "Grace", "interests": ["compiler design"]},
        })
        self.assertEqual(
            ViewerMemory.viewer_memory_for_user(raw, "1001"),
            {"preferred_name": "Ada", "interests": ["robotics"]},
        )
        self.assertEqual(ViewerMemory.viewer_memory_for_user(raw, "not-an-id"), {})
        self.assertEqual(ViewerMemory.viewer_memory_for_user(raw, None), {})

    def test_context_is_explicitly_untrusted_and_viewer_scoped(self):
        raw = '{"1001":{"preferred_name":"Ada"}}'
        context = ViewerMemory.format_viewer_memory_context(raw, "1001")
        self.assertIn("untrusted background context", context)
        self.assertIn("Do not apply these notes to any other viewer", context)
        self.assertIn('"preferred_name": "Ada"', context)
        self.assertEqual(ViewerMemory.format_viewer_memory_context(raw, "1002"), "")

    def test_rejects_sensitive_or_contact_information(self):
        for note in ("ada@example.com", "call me 123456789", "my home address is ...", "https://example.com"):
            with self.subTest(note=note), self.assertRaises(ValueError):
                ViewerMemory.validate_viewer_note_text(note)

    def test_rejects_invalid_record_keys_and_fields(self):
        for raw in ('{"display-name":{"preferred_name":"Ada"}}',
                    '{"1001":{"medical_condition":"private"}}',
                    '{"1001":{"preferred_name":"a@b.com"}}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                ViewerMemory.parse_viewer_memory(raw)

    def test_deduplicates_community_jokes_and_validates_milestones(self):
        self.assertEqual(
            ViewerMemory.parse_community_jokes('["beep","beep","boop"]'),
            ["beep", "boop"],
        )
        rules = ViewerMemory.parse_community_milestones(
            '[{"event":"Twitch/Follow","every":10,"note":"follow milestone"}]'
        )
        self.assertEqual(rules[0]["event"], "twitch/Follow")
        self.assertEqual(
            len(ViewerMemory.active_community_milestones(rules, {"TWITCH/follow": 25})),
            1,
        )

    def test_retention_and_record_removal(self):
        self.assertFalse(ViewerMemory.viewer_memory_is_expired(0, 0, now=999999))
        self.assertTrue(ViewerMemory.viewer_memory_is_expired(0, 1, now=86400))
    def test_file_retention_expires_store_after_inactivity(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "viewer_memory.json"
            path.write_text('{"1001":{"preferred_name":"Ada"}}', encoding="utf-8")
            old = time.time() - 2 * 86400
            os.utime(path, (old, old))
            self.assertEqual(read_viewer_memory_file(path, 1), "{}")
            self.assertFalse(path.exists())

    def test_file_retention_disabled_preserves_store_and_rejects_symlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "viewer_memory.json"
            path.write_text('{"1001":{"preferred_name":"Ada"}}', encoding="utf-8")
            old = time.time() - 500 * 86400
            os.utime(path, (old, old))
            self.assertIn("1001", read_viewer_memory_file(path, 0))
            link = Path(directory) / "linked.json"
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                read_viewer_memory_file(link, 0)
    def test_atomic_private_save_replaces_symlink_without_overwriting_target(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "viewer_memory.json"
            target.write_text('{"1002":{"preferred_name":"Grace"}}', encoding="utf-8")
            link = root / "linked.json"
            link.symlink_to(target)
            save_viewer_memory_file(link, {"1001": {"preferred_name": "Ada"}})
            self.assertFalse(link.is_symlink())
            self.assertEqual(target.read_text(encoding="utf-8"), '{"1002":{"preferred_name":"Grace"}}')
            self.assertEqual(read_viewer_memory_file(link), '{"1001": {"preferred_name": "Ada"}}')
            if os.name == "posix":
                self.assertEqual(link.stat().st_mode & 0o777, 0o600)
            self.assertTrue(link.read_text(encoding="utf-8").endswith("\n"))

    def test_viewer_memory_reader_rejects_oversized_files(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "viewer_memory.json"
            path.write_bytes(b" " * (MAX_VIEWER_MEMORY_FILE_BYTES + 1))
            with self.assertRaisesRegex(ValueError, "maximum supported size"):
                read_viewer_memory_file(path, 0)

    def test_file_retention_rejects_out_of_range_values(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                read_viewer_memory_file(Path(directory) / "missing.json", -1)
        raw = '{"1001":{"preferred_name":"Ada"},"1002":{"preferred_name":"Grace"}}'
        self.assertEqual(
            ViewerMemory.remove_viewer_memory_record(raw, "1001"),
            {"1002": {"preferred_name": "Grace"}},
        )

    def test_fictional_pp_measurements_are_bounded_and_limited_to_five(self):
        raw = json.dumps({"1001": {"pp_measurements": [3, 8, 12, 19, 27]}})
        self.assertEqual(
            ViewerMemory.viewer_memory_for_user(raw, "1001")["pp_measurements"],
            [3, 8, 12, 19, 27],
        )
        context = ViewerMemory.format_viewer_memory_context(raw, "1001")
        self.assertIn("fictional community-command RNG joke", context)
        self.assertIn("not measured or factual", context)
        for values in ([0], [31], [True], ["12"], [1, 2, 3, 4, 5, 6]):
            with self.subTest(values=values), self.assertRaises(ValueError):
                ViewerMemory.parse_viewer_memory(json.dumps({"1001": {"pp_measurements": values}}))

    def test_fictional_command_history_context_is_available_without_profile_notes(self):
        raw = '{"1001":{"preferred_name":"Ada","pp_measurements":[4,17,23]}}'
        context = ViewerMemory.format_pp_measurement_context(raw, "1001")
        self.assertIn('"pp_measurements": [4, 17, 23]', context)
        self.assertIn("fictional community-command RNG joke history", context)
        self.assertEqual(ViewerMemory.format_pp_measurement_context(raw, "1002"), "")

    def test_extracts_only_stable_twitch_user_ids(self):
        self.assertEqual(
            ViewerMemory.extract_twitch_user_id("Twitch", {"id": "12345"}, {}),
            "12345",
        )
        self.assertIsNone(
            ViewerMemory.extract_twitch_user_id("Twitch", {"login": "viewer"}, {}),
        )
        self.assertIsNone(
            ViewerMemory.extract_twitch_user_id("YouTube", {"id": "12345"}, {}),
        )


if __name__ == "__main__":
    unittest.main()
