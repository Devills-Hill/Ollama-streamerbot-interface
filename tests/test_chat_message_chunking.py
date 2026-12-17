"""Regression tests for Twitch-safe multi-message reply delivery."""

import threading
import unittest
from unittest.mock import Mock, patch

from chat_message_utils import split_chat_message
from streamerbot_ai import Chatbot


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

    def _connected_bot(self):
        bot = Chatbot.__new__(Chatbot)
        bot.connected = threading.Event()
        bot.connected.set()
        bot.stream_session_generation = 0
        bot.stream_is_live = True
        bot.send_message = Mock()
        bot.log = Mock()
        return bot

    def test_reply_sends_every_chunk_in_order_and_spaces_messages(self):
        bot = self._connected_bot()
        message = " ".join(f"word{i}" for i in range(180))
        with patch("streamerbot_ai.time.sleep") as sleep:
            self.assertTrue(bot._send_reply(message))
        sent = [call.args[0] for call in bot.send_message.call_args_list]
        self.assertGreater(len(sent), 1)
        self.assertTrue(all(len(part) <= 450 for part in sent))
        self.assertEqual(" ".join(sent), message)
        self.assertEqual(sleep.call_count, len(sent) - 1)

    def test_reply_stops_after_a_chunk_fails(self):
        bot = self._connected_bot()
        bot.settings = Mock()
        bot.settings.send_platform = "twitch"
        bot.send_message.side_effect = [None, RuntimeError("send failed")]
        with patch("streamerbot_ai.time.sleep"):
            self.assertFalse(bot._send_reply("word " * 300))
        self.assertEqual(bot.send_message.call_count, 2)

    def test_reply_stops_if_connection_drops_between_chunks(self):
        bot = self._connected_bot()

        def send_then_disconnect(_message):
            bot.connected.clear()

        bot.send_message.side_effect = send_then_disconnect
        with patch("streamerbot_ai.time.sleep"):
            self.assertFalse(bot._send_reply("word " * 300))
        self.assertEqual(bot.send_message.call_count, 1)


if __name__ == "__main__":
    unittest.main()
