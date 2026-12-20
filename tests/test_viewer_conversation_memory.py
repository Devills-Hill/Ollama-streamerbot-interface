import json
import os
import time
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import viewer_conversation_memory

from viewer_conversation_memory import (
    append_viewer_message,
    format_viewer_conversation_context,
    delete_viewer_history,
    list_viewer_digests,
    read_viewer_history,
    update_viewer_digest_item,
)


class ViewerConversationMemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_retention_days_validation_accepts_supported_bounds(self):
        append_viewer_message(self.directory, "12345", "user", "Viewer", "retention boundary", retention_days=0)
        append_viewer_message(self.directory, "67890", "user", "Viewer", "maximum retention", retention_days=3650)

    def test_retention_days_validation_rejects_invalid_values_without_recursion(self):
        for value in (-1, 3651, True, 1.5, "30", None):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "retention days"):
                append_viewer_message(self.directory, "12345", "user", "Viewer", "invalid retention", retention_days=value)

    def test_history_is_persistent_and_scoped_to_exact_numeric_id(self):
        append_viewer_message(self.directory, "12345", "user", "Boogaa", "I like astronomy.")
        append_viewer_message(self.directory, "12345", "assistant", "Number 5", "The stars are excellent data!")
        append_viewer_message(self.directory, "67890", "user", "Other", "I like football.")

        first = format_viewer_conversation_context(self.directory, "12345")
        second = format_viewer_conversation_context(self.directory, "67890")
        self.assertIn("I like astronomy.", first)
        self.assertNotIn("I like football.", first)
        self.assertIn("I like football.", second)
        self.assertNotIn("I like astronomy.", second)

    def test_current_message_is_not_duplicated_in_history(self):
        append_viewer_message(self.directory, "12345", "user", "Boogaa", "Earlier topic")
        append_viewer_message(self.directory, "12345", "user", "Boogaa", "Current question")
        context = format_viewer_conversation_context(
            self.directory, "12345", exclude_current_text="Current question",
        )
        self.assertIn("Earlier topic", context)
        self.assertNotIn("Current question", context)

    def test_retrieves_relevant_older_exchange_alongside_recent_context(self):
        append_viewer_message(self.directory, "12345", "user", "Boogaa", "We were discussing astronomy and exoplanets.")
        append_viewer_message(self.directory, "12345", "assistant", "Number 5", "The universe is enormous.")
        for index in range(8):
            append_viewer_message(self.directory, "12345", "user", "Boogaa", f"Unrelated topic {index}")
        context = format_viewer_conversation_context(
            self.directory, "12345", current_message="Any new astronomy discoveries?"
        )
        self.assertIn("astronomy and exoplanets", context)
        self.assertIn("Unrelated topic 7", context)

    def test_long_term_digest_is_created_when_rolling_history_evicts_old_turns(self):
        for index in range(110):
            append_viewer_message(
                self.directory, "12345", "user" if index % 2 == 0 else "assistant",
                "Boogaa" if index % 2 == 0 else "Number 5",
                f"Conversation about astronomy exoplanets and telescope discovery {index}",
            )
        summary_path = self.directory / "12345.summary.json"
        self.assertTrue(summary_path.exists())
        self.assertEqual(summary_path.stat().st_mode & 0o777, 0o600)
        context = format_viewer_conversation_context(
            self.directory, "12345", current_message="Any astronomy exoplanet discoveries?"
        )
        self.assertIn("LONG-TERM VIEWER CONVERSATION DIGEST", context)
        self.assertIn("astronomy", context)
        self.assertIn("Conversation about astronomy", context)

    def test_long_term_digest_is_isolated_and_deleted_with_viewer_history(self):
        for index in range(105):
            append_viewer_message(self.directory, "12345", "user", "Boogaa", f"Viewer-specific robotics memory {index}")
            append_viewer_message(self.directory, "67890", "user", "Other", f"Other viewer football memory {index}")
        first = format_viewer_conversation_context(self.directory, "12345", current_message="robotics")
        second = format_viewer_conversation_context(self.directory, "67890", current_message="football")
        self.assertIn("robotics", first)
        self.assertNotIn("football", first)
        self.assertIn("football", second)
        self.assertNotIn("robotics", second)
        delete_viewer_history(self.directory, "12345")
        self.assertFalse((self.directory / "12345.json").exists())
        self.assertFalse((self.directory / "12345.summary.json").exists())
        self.assertIn("football", format_viewer_conversation_context(self.directory, "67890"))

    def test_long_term_digest_does_not_retain_obvious_sensitive_disclosures(self):
        for index in range(101):
            message = "My email address is viewer@example.com and password is secret" if index == 0 else "A normal astronomy discussion about exoplanets"
            append_viewer_message(self.directory, "12345", "user", "Boogaa", message)
        context = format_viewer_conversation_context(self.directory, "12345")
        self.assertNotIn("viewer@example.com", context)
        self.assertNotIn("password is secret", context)

    def test_long_term_digest_obeys_inactivity_retention(self):
        for index in range(101):
            append_viewer_message(self.directory, "12345", "user", "Boogaa", f"Old retained astronomy turn {index}")
        summary_path = self.directory / "12345.summary.json"
        old = time.time() - 3 * 86400
        os.utime(summary_path, (old, old))
        context = format_viewer_conversation_context(self.directory, "12345", retention_days=1)
        self.assertNotIn("LONG-TERM VIEWER CONVERSATION DIGEST", context)
        self.assertFalse(summary_path.exists())

    def test_history_is_bounded_and_file_permissions_are_private(self):
        for index in range(120):
            append_viewer_message(self.directory, "12345", "user", "Boogaa", f"Message {index}")
        path = self.directory / "12345.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(len(payload["messages"]), 100)
        self.assertIn("Message 119", format_viewer_conversation_context(self.directory, "12345"))
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_delete_removes_only_the_selected_viewer(self):
        append_viewer_message(self.directory, "12345", "user", "Boogaa", "private history")
        append_viewer_message(self.directory, "67890", "user", "Other", "other history")
        delete_viewer_history(self.directory, "12345")
        self.assertEqual(format_viewer_conversation_context(self.directory, "12345"), "")
        self.assertIn("other history", format_viewer_conversation_context(self.directory, "67890"))

    def test_inactivity_retention_expires_only_that_viewers_history(self):
        append_viewer_message(self.directory, "12345", "user", "Boogaa", "old history")
        append_viewer_message(self.directory, "67890", "user", "Other", "recent history")
        old_path = self.directory / "12345.json"
        old_time = time.time() - (3 * 86400)
        os.utime(old_path, (old_time, old_time))
        self.assertEqual(
            format_viewer_conversation_context(self.directory, "12345", retention_days=1), ""
        )
        self.assertFalse(old_path.exists())
        self.assertIn("recent history", format_viewer_conversation_context(self.directory, "67890"))


    def test_owner_can_inspect_pin_and_remove_digest_excerpts(self):
        for index in range(110):
            append_viewer_message(
                self.directory, "12345", "user", "Boogaa",
                f"Distinctive astronomy exoplanet telescope discussion number {index}",
            )
        digests = list_viewer_digests(self.directory)
        self.assertIn("12345", digests)
        self.assertTrue(digests["12345"])
        baseline = digests["12345"][0]
        pinned = update_viewer_digest_item(self.directory, "12345", 0, "pin", baseline)
        self.assertTrue(pinned[0]["pinned"])
        self.assertIn("pinned", json.loads((self.directory / "12345.summary.json").read_text())["items"][0])
        unpinned = update_viewer_digest_item(self.directory, "12345", 0, "unpin", pinned[0])
        self.assertFalse(unpinned[0]["pinned"])
        before = len(unpinned)
        edited = update_viewer_digest_item(
            self.directory, "12345", 0, "edit", unpinned[0],
            "Owner corrected this astronomy excerpt",
        )
        self.assertEqual(edited[0]["content"], "Owner corrected this astronomy excerpt")
        with self.assertRaises(ValueError):
            update_viewer_digest_item(
                self.directory, "12345", 0, "edit", edited[0], "viewer@example.com",
            )
        before = len(edited)
        after = update_viewer_digest_item(self.directory, "12345", 0, "delete", edited[0])
        self.assertEqual(len(after), before - 1)

    def test_digest_edit_obeys_configured_inactivity_retention(self):
        for index in range(110):
            append_viewer_message(
                self.directory, "12345", "user", "Boogaa",
                f"Distinctive astronomy exoplanet telescope discussion number {index}",
            )
        summary_path = self.directory / "12345.summary.json"
        self.assertTrue(summary_path.exists())
        expired_at = time.time() - (3 * 86400)
        baseline = list_viewer_digests(self.directory)["12345"][0]
        os.utime(summary_path, (expired_at, expired_at))
        with self.assertRaisesRegex(ValueError, "no longer exists"):
            update_viewer_digest_item(
                self.directory, "12345", 0, "pin", baseline, retention_days=1,
            )
        self.assertFalse(summary_path.exists())

    def test_digest_management_rejects_bad_identity_and_actions(self):
        self.assertEqual(list_viewer_digests(self.directory / "missing"), {})
        with self.assertRaises(ValueError):
            update_viewer_digest_item(self.directory, "../12345", 0, "delete", {})
        with self.assertRaises(ValueError):
            update_viewer_digest_item(self.directory, "12345", 0, "restore", {})


    def test_owner_timeline_reader_is_scoped_and_retention_aware(self):
        append_viewer_message(self.directory, "12345", "user", "Boogaa", "Astronomy question")
        append_viewer_message(self.directory, "67890", "user", "Other", "Private football question")
        first = read_viewer_history(self.directory, "12345")
        self.assertEqual(len(first), 1)
        self.assertEqual(first[0]["content"], "Astronomy question")
        self.assertNotIn("football", json.dumps(first))
        with self.assertRaises(ValueError):
            read_viewer_history(self.directory, "not-a-numeric-id")

    def test_corrupt_timestamps_do_not_break_viewer_history_or_digest_reads(self):
        history = self.directory / "12345.json"
        history.write_text(json.dumps({
            "user_id": "12345",
            "messages": [
                {"role": "user", "display": "Viewer", "content": "history survives", "timestamp": "invalid"},
                {"role": "assistant", "display": "Number 5", "content": "huge timestamp", "timestamp": 10 ** 400},
                {"role": "user", "display": "Viewer", "content": "non-finite", "timestamp": float("nan")},
            ],
        }), encoding="utf-8")
        records = read_viewer_history(self.directory, "12345")
        self.assertEqual([item["timestamp"] for item in records], [0.0, 0.0, 0.0])
        self.assertIn("history survives", format_viewer_conversation_context(self.directory, "12345"))

        summary = self.directory / "12345.summary.json"
        summary.write_text(json.dumps({
            "user_id": "12345",
            "items": [{"role": "user", "display": "Viewer", "content": "digest survives", "timestamp": "invalid"}],
        }), encoding="utf-8")
        self.assertIn("digest survives", format_viewer_conversation_context(self.directory, "12345"))

    def test_history_and_summary_open_nonblocking_and_revalidate_file_type(self):
        for filename, reader in (
            ("12345.json", lambda path: viewer_conversation_memory._read(path)),
            ("12345.summary.json", lambda path: viewer_conversation_memory._read_summary(path, "12345")),
        ):
            with self.subTest(filename=filename):
                target = self.directory / filename
                target.write_text("{}")
                real_open = os.open
                replaced = False

                def replace_with_fifo(path, flags, *args, **kwargs):
                    nonlocal replaced
                    if Path(path) == target and not replaced:
                        replaced = True
                        self.assertTrue(flags & getattr(os, "O_NONBLOCK", 0))
                        self.assertTrue(flags & getattr(os, "O_NOFOLLOW", 0))
                        target.unlink()
                        os.mkfifo(target)
                    return real_open(path, flags, *args, **kwargs)

                with patch.object(viewer_conversation_memory.os, "open", side_effect=replace_with_fifo):
                    with self.assertRaisesRegex(ValueError, "regular"):
                        reader(target)
                target.unlink()

    def test_rejects_non_numeric_identity(self):
        with self.assertRaises(ValueError):
            append_viewer_message(self.directory, "boogaa", "user", "Boogaa", "hello")


if __name__ == "__main__":
    unittest.main()
