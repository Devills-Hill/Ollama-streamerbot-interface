"""Regression tests for Twitch-safe multi-message reply chunking."""

import unittest

from chat_message_utils import split_chat_message


class ChatMessageChunkingTests(unittest.TestCase):
    def test_short_reply_remains_one_message(self):
        self.assertEqual(split_chat_message("  Hello chat!  "), ["Hello chat!"])

    def test_long_reply_splits_at_word_boundaries_under_450_characters(self):
        message = " ".join(f"word{i}" for i in range(180))
        chunks = split_chat_message(message)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(0 < len(chunk) <= 450 for chunk in chunks))
        self.assertEqual(" ".join(chunks), message)

    def test_single_unbroken_token_is_hard_split_without_loss(self):
        message = "x" * 1001
        chunks = split_chat_message(message)
        self.assertEqual([len(chunk) for chunk in chunks], [450, 450, 101])
        self.assertEqual("".join(chunks), message)

    def test_blank_message_and_invalid_chunk_limits(self):
        self.assertEqual(split_chat_message("   "), [])
        for limit in (0, 501, True, 1.5):
            with self.subTest(limit=limit):
                with self.assertRaises(ValueError):
                    split_chat_message("hello", limit)


if __name__ == "__main__":
    unittest.main()
