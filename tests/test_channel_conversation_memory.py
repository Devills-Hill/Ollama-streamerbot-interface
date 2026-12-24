import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import channel_conversation_memory

from channel_conversation_memory import append_channel_message, clear_channel_digest, format_channel_context


class ChannelConversationMemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_digest_retains_channel_topics_and_speaker_labels(self):
        append_channel_message(self.directory, "user", "Alice", "I have been building a telescope for astronomy.")
        append_channel_message(self.directory, "assistant", "Number 5", "A marvellous instrument for exploring the stars!")
        context = format_channel_context(self.directory, current_message="Tell me about astronomy")
        self.assertIn("Alice:", context)
        self.assertIn("Number 5:", context)
        self.assertIn("astronomy", context)
        self.assertIn("not a complete transcript", context)

    def test_digest_is_bounded_and_private(self):
        for index in range(80):
            append_channel_message(self.directory, "user", f"Viewer{index}", f"I enjoy topic number {index} and learning fascinating science.")
        path = self.directory / "channel_conversation_digest.json"
        self.assertLessEqual(path.stat().st_size, 64 * 1024)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertLessEqual(len(__import__("json").loads(path.read_text())["items"]), 24)
        self.assertEqual(self.directory.stat().st_mode & 0o777, 0o700)

    def test_sensitive_or_contact_content_is_not_added(self):
        append_channel_message(self.directory, "user", "Alice", "My email address is alice@example.com")
        append_channel_message(self.directory, "user", "Alice", "My diagnosis is private")
        self.assertEqual(format_channel_context(self.directory), "")

    def test_retention_expires_digest(self):
        append_channel_message(self.directory, "user", "Alice", "I enjoy astronomy and telescopes.")
        path = self.directory / "channel_conversation_digest.json"
        os.utime(path, (1, 1))
        self.assertEqual(format_channel_context(self.directory, retention_days=1), "")
        self.assertFalse(path.exists())

    def test_owner_clear_removes_digest(self):
        append_channel_message(self.directory, "user", "Alice", "I enjoy astronomy and telescopes.")
        path = self.directory / "channel_conversation_digest.json"
        self.assertTrue(path.exists())
        clear_channel_digest(self.directory)
        self.assertFalse(path.exists())

    def test_symlink_digest_is_rejected_and_not_followed(self):
        target = self.directory / "target.json"
        target.write_text('{"version":1,"items":[]}', encoding="utf-8")
        path = self.directory / "channel_conversation_digest.json"
        path.symlink_to(target)
        with self.assertRaises(ValueError):
            format_channel_context(self.directory)
        with self.assertRaises(ValueError):
            clear_channel_digest(self.directory)
        self.assertTrue(target.exists())

    def test_corrupt_timestamp_does_not_break_channel_digest(self):
        import json
        path = self.directory / "channel_conversation_digest.json"
        path.write_text(json.dumps({
            "version": 1,
            "items": [
                {"role": "user", "speaker": "Alice", "content": "astronomy is fascinating", "timestamp": "invalid"},
                {"role": "assistant", "speaker": "Number 5", "content": "stars are marvellous", "timestamp": 10 ** 400},
                {"role": "user", "speaker": "Bob", "content": "telescopes are useful", "timestamp": float("inf")},
            ],
        }), encoding="utf-8")
        context = format_channel_context(self.directory, current_message="astronomy")
        self.assertIn("astronomy is fascinating", context)
        self.assertIn("stars are marvellous", context)

    def test_digest_open_is_nonblocking_and_revalidates_file_type(self):
        path = self.directory / "channel_conversation_digest.json"
        path.write_text('{"version":1,"items":[]}', encoding="utf-8")
        real_open = os.open
        replaced = False

        def replace_with_fifo(candidate, flags, *args, **kwargs):
            nonlocal replaced
            if Path(candidate) == path and not replaced:
                replaced = True
                self.assertTrue(flags & getattr(os, "O_NONBLOCK", 0))
                self.assertTrue(flags & getattr(os, "O_NOFOLLOW", 0))
                path.unlink()
                os.mkfifo(path)
            return real_open(candidate, flags, *args, **kwargs)

        with patch.object(channel_conversation_memory.os, "open", side_effect=replace_with_fifo):
            with self.assertRaisesRegex(ValueError, "regular"):
                format_channel_context(self.directory)
        path.unlink()

    def test_invalid_retention_is_rejected(self):
        with self.assertRaises(ValueError):
            append_channel_message(self.directory, "user", "Alice", "I enjoy astronomy.", -1)


if __name__ == "__main__":
    unittest.main()
