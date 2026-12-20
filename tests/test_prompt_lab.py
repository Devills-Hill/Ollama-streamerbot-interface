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
            delete_prompt_draft(Path(directory), created["id"], "DELETE PROMPT " + created["id"], expected_version=1)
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
            }, expected_version=1)
            self.assertEqual(updated["version"], 2)
            self.assertEqual(updated["history"][0]["version"], 1)
            restored = restore_prompt_draft_version(
                root, created["id"], 1,
                f"RESTORE PROMPT {created['id']} VERSION 1",
                expected_version=2,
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
                }, expected_version=draft["version"])
            self.assertEqual(len(draft["history"]), 10)
            self.assertEqual(draft["history"][0]["version"], 4)

    def test_prompt_draft_rejects_secret_fields_and_oversized_instructions(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                create_prompt_draft(Path(directory), "Unsafe", {"stream_password": "secret"})
            with self.assertRaises(ValueError):
                create_prompt_draft(Path(directory), "Too long", {"custom_instructions": "x" * 4001})



    def test_concurrent_stale_update_is_rejected_without_losing_first_version(self):
        import threading
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            draft = create_prompt_draft(root, "Concurrent", {"custom_instructions": "v1"})
            first_write_started = threading.Event()
            allow_first_write = threading.Event()
            second_read_started = threading.Event()
            errors = []
            real_write = prompt_lab._write
            real_read = prompt_lab.read_prompt_draft

            def controlled_write(path, payload):
                if payload.get("version") == 2:
                    first_write_started.set()
                    if not allow_first_write.wait(5):
                        raise TimeoutError("Test did not release first draft update.")
                real_write(path, payload)

            def tracked_read(path, draft_id):
                if threading.current_thread().name == "second-draft-update":
                    second_read_started.set()
                return real_read(path, draft_id)

            def update(name, value):
                try:
                    update_prompt_draft(
                        root, draft["id"], name, {"custom_instructions": value},
                        expected_version=1,
                    )
                except Exception as exc:
                    errors.append(exc)

            with patch.object(prompt_lab, "_write", side_effect=controlled_write), \
                 patch.object(prompt_lab, "read_prompt_draft", side_effect=tracked_read):
                first = threading.Thread(target=update, args=("First", "v2"))
                first.start()
                self.assertTrue(first_write_started.wait(2))
                second = threading.Thread(target=update, args=("Second", "v3"), name="second-draft-update")
                second.start()
                self.assertFalse(second_read_started.wait(0.2))
                allow_first_write.set()
                first.join(3)
                second.join(3)

            self.assertFalse(first.is_alive())
            self.assertFalse(second.is_alive())
            self.assertEqual(len(errors), 1)
            self.assertIsInstance(errors[0], prompt_lab.PromptDraftConflict)
            saved = read_prompt_draft(root, draft["id"])
            self.assertEqual(saved["version"], 2)
            self.assertEqual(saved["overrides"]["custom_instructions"], "v2")
            self.assertEqual([item["version"] for item in saved["history"]], [1, 2])

    def test_preview_transcripts_are_not_part_of_persisted_prompt_draft_schema(self):
        self.assertNotIn("preview", prompt_lab.PROMPT_FIELDS)
        self.assertNotIn("transcript", prompt_lab.PROMPT_FIELDS)
        self.assertEqual(prompt_lab.MAX_DRAFTS, 100)
        self.assertEqual(prompt_lab.MAX_HISTORY, 10)


if __name__ == "__main__":
    unittest.main()
