"""Stream lifecycle reset regression tests."""
import threading
import unittest

from streamerbot_ai import Chatbot


class StreamLifecycleTests(unittest.TestCase):
    def make_bot(self):
        bot = object.__new__(Chatbot)
        bot.context_lock = threading.RLock()
        bot.context = [{"role": "user", "content": "old chat"}]
        bot.stream_event_context = ["old event"]
        bot.viewer_event_context = {"123": [{"category": "community", "event_type": "Follow", "seen_at": 1.0}]}
        bot.stream_event_counts = {"community": 1}
        bot.stream_event_type_counts = {"twitch/Follow": 1}
        bot.stream_topic_counts = {"robotics": 2}
        bot.stream_topic_threads = {"robotics": {"mentions": 2, "last_turn": 4}}
        bot.stream_question_threads = {"robotics + sensors": {"occurrences": 1, "last_turn": 4}}
        bot.stream_topic_turn = 4
        bot.current_personality_state = "angry"
        bot.personality_state_remaining_turns = 3
        bot.stream_is_live = True
        bot.stream_session_generation = 0
        import queue
        bot.reply_queue = queue.Queue()
        bot.reply_queue.put(("viewer", "old prompt", "123", "viewer", 0))
        return bot

    def assert_cleared(self, bot):
        self.assertEqual(bot.context, [])
        self.assertEqual(bot.stream_event_context, [])
        self.assertEqual(bot.viewer_event_context, {})
        self.assertEqual(bot.stream_event_counts, {})
        self.assertEqual(bot.stream_event_type_counts, {})
        self.assertEqual(bot.stream_topic_counts, {})
        self.assertEqual(bot.stream_topic_threads, {})
        self.assertEqual(bot.stream_question_threads, {})
        self.assertEqual(bot.stream_topic_turn, 0)
        self.assertEqual(bot.current_personality_state, "thoughtful")
        self.assertEqual(bot.personality_state_remaining_turns, 0)
        self.assertEqual(bot.reply_queue.qsize(), 0)
        self.assertEqual(bot.stream_session_generation, 1)

    def test_stream_start_resets_previous_session_and_marks_live(self):
        bot = self.make_bot()
        bot.reset_stream_session_state(True)
        self.assert_cleared(bot)
        self.assertTrue(bot.stream_is_live)

    def test_stream_end_resets_session_and_marks_offline(self):
        bot = self.make_bot()
        bot.reset_stream_session_state(False)
        self.assert_cleared(bot)
        self.assertFalse(bot.stream_is_live)

    def test_reply_from_prior_session_is_not_current_after_boundary(self):
        self.assertFalse(Chatbot.reply_session_is_current(4, 5, True, True))
        self.assertTrue(Chatbot.reply_session_is_current(5, 5, True, False))
        self.assertFalse(Chatbot.reply_session_is_current(5, 5, False, True))
        self.assertTrue(Chatbot.reply_session_is_current(5, 5, True, True))

    def test_direct_reply_target_does_not_confuse_thread_root(self):
        self.assertEqual(
            Chatbot.reply_target_login({"userLogin": "viewer", "threadUserLogin": "bot"}),
            "viewer",
        )
        self.assertEqual(
            Chatbot.reply_target_login({"threadUserLogin": "bot"}),
            "",
        )

    def test_bot_mention_requires_an_exact_login_boundary(self):
        self.assertTrue(Chatbot.message_mentions_bot("hello @number5!", "number5"))
        self.assertFalse(Chatbot.message_mentions_bot("hello @number50!", "number5"))
        self.assertFalse(Chatbot.message_mentions_bot("hello @my_number5!", "number5"))

    def test_manual_stream_memory_clear_does_not_clear_chat_history(self):
        bot = self.make_bot()
        bot.clear_stream_memory()
        self.assertEqual(bot.context, [{"role": "user", "content": "old chat"}])
        self.assertEqual(bot.stream_event_context, [])
        self.assertEqual(bot.viewer_event_context, {})
        self.assertEqual(bot.stream_topic_threads, {})


if __name__ == "__main__":
    unittest.main()

