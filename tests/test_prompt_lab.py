"""Tests for prompt laboratory draft storage."""
import tempfile
import unittest

import prompt_lab
from pathlib import Path

from prompt_lab import (create_prompt_draft, delete_prompt_draft, list_prompt_drafts,
                         read_prompt_draft, restore_prompt_draft_version, update_prompt_draft)


class PromptDraftTests(unittest.TestCase):
    def test_create_list_read_and_delete_prompt_draft(self):
        with tempfile.TemporaryDirectory() as directory:
            created = create_prompt_draft(Path(directory), "Robot voice", {
                "custom_instructions": "Be curious and concise.",
                "personality_intensity": 70,
            })
            self.assertEqual(read_prompt_draft(Path(directory), created["id"])["name"], "Robot voice")
            self.assertEqual(list_prompt_drafts(Path(directory))[0]["field_count"], 2)
            delete_prompt_draft(Path(directory), created["id"], "DELETE PROMPT " + created["id"])
            self.assertEqual(list_prompt_drafts(Path(directory)), [])

    def test_update_retains_versions_and_restore_creates_a_new_version(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            created = create_prompt_draft(root, "Robot voice", {
                "custom_instructions": "Be curious.",
                "personality_intensity": 70,
            })
            updated = update_prompt_draft(root, created["id"], "Robot voice v2", {
                "custom_instructions": "Be more concise.",
                "personality_intensity": 60,
            })
            self.assertEqual(updated["version"], 2)
            self.assertEqual(updated["history"][0]["version"], 1)
            restored = restore_prompt_draft_version(
                root, created["id"], 1,
                f"RESTORE PROMPT {created['id']} VERSION 1",
            )
            self.assertEqual(restored["version"], 3)
            self.assertEqual(restored["overrides"]["custom_instructions"], "Be curious.")
            self.assertEqual(restored["history"][-1]["version"], 2)
            self.assertEqual(list_prompt_drafts(root)[0]["history_count"], 2)

    def test_draft_limit_counts_existing_valid_draft_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "prompt-drafts"
            root.mkdir()
            for index in range(prompt_lab.MAX_DRAFTS):
                (root / f"{index:012x}.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Prompt draft limit reached"):
                create_prompt_draft(Path(directory), "One too many", {"custom_instructions": "test"})

    def test_prompt_history_is_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            draft = create_prompt_draft(root, "Bounded", {"custom_instructions": "v1"})
            for version in range(2, 15):
                draft = update_prompt_draft(root, draft["id"], "Bounded", {
                    "custom_instructions": f"v{version}",
                })
            self.assertEqual(len(draft["history"]), 10)
            self.assertEqual(draft["history"][0]["version"], 4)

    def test_prompt_draft_rejects_secret_fields_and_oversized_instructions(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                create_prompt_draft(Path(directory), "Unsafe", {"stream_password": "secret"})
            with self.assertRaises(ValueError):
                create_prompt_draft(Path(directory), "Too long", {"custom_instructions": "x" * 4001})


    def test_preview_transcripts_are_not_part_of_persisted_prompt_draft_schema(self):
        self.assertNotIn("preview", prompt_lab.PROMPT_FIELDS)
        self.assertNotIn("transcript", prompt_lab.PROMPT_FIELDS)
        self.assertEqual(prompt_lab.MAX_DRAFTS, 100)
        self.assertEqual(prompt_lab.MAX_HISTORY, 10)


if __name__ == "__main__":
    unittest.main()
