"""Tests for prompt laboratory draft storage."""
import tempfile
import unittest
from pathlib import Path

from prompt_lab import create_prompt_draft, delete_prompt_draft, list_prompt_drafts, read_prompt_draft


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

    def test_prompt_draft_rejects_secret_fields_and_oversized_instructions(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                create_prompt_draft(Path(directory), "Unsafe", {"stream_password": "secret"})
            with self.assertRaises(ValueError):
                create_prompt_draft(Path(directory), "Too long", {"custom_instructions": "x" * 4001})


if __name__ == "__main__":
    unittest.main()
