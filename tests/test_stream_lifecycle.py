"""Stream lifecycle reset regression tests."""
import threading
import unittest
from collections import deque
from unittest.mock import Mock, patch

from chat_routing import message_mentions_bot, reply_session_is_current, reply_target_login
from runtime_settings import Settings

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
        bot.connected = threading.Event()
        bot.connected.set()
        bot.stop_event = threading.Event()
        bot.lifecycle_lock = threading.Lock()
        bot.ws = None
        bot.status = Mock()
        bot.stream_is_live = True
        bot.stream_session_generation = 0
        bot.chat_activity_lock = threading.Lock()
        bot.chat_activity_times = deque([1.0])
        bot.viewer_reply_times = deque([1.0])
        bot.last_chat_activity = 1.0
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
        self.assertFalse(reply_session_is_current(4, 5, True, True))
        self.assertTrue(Chatbot.reply_session_is_current(5, 5, True, False))
        self.assertFalse(Chatbot.reply_session_is_current(5, 5, False, True))
        self.assertTrue(Chatbot.reply_session_is_current(5, 5, True, True))

    def test_transport_disconnect_invalidates_replies_and_clears_chat_rhythm(self):
        bot = self.make_bot()
        bot._handle_transport_disconnect()
        self.assert_cleared(bot)
        self.assertFalse(bot.stream_is_live)
        self.assertEqual(list(bot.chat_activity_times), [])
        self.assertEqual(list(bot.viewer_reply_times), [])

    def test_stop_resets_session_synchronously(self):
        bot = self.make_bot()
        bot.stop()
        self.assert_cleared(bot)
        bot.status.assert_called_once_with("Disconnected")

    def test_start_waits_for_a_stopping_worker_before_restarting(self):
        bot = self.make_bot()
        bot.stop_event.set()

        class PreviousWorker:
            def __init__(self):
                self.alive = True
                self.joined = False

            def is_alive(self):
                return self.alive

            def join(self, timeout=None):
                self.joined = True
                self.alive = False

        class StubThread:
            def __init__(self, target, **kwargs):
                self.target = target
                self.kwargs = kwargs
                self.started = False

            def start(self):
                self.started = True

            def is_alive(self):
                return self.started

        previous = PreviousWorker()
        bot.worker = previous
        bot.reply_thread = None
        bot.proactive_thread = None
        with patch("streamerbot_ai.threading.Thread", StubThread):
            bot.start()

        self.assertTrue(previous.joined)
        self.assertFalse(bot.stop_event.is_set())
        self.assertIsInstance(bot.worker, StubThread)
        self.assertTrue(bot.worker.started)
        self.assertTrue(bot.reply_thread.started)
        self.assertIsNone(bot.proactive_thread)

    def test_desktop_ignores_test_stream_lifecycle_events(self):
        bot = self.make_bot()
        bot.reset_stream_session_state = Mock()
        bot._remember_stream_event = Mock()
        bot._maybe_react_to_event = Mock()
        with patch.object(Chatbot, "_is_duplicate_event", return_value=False) as deduplicate:
            for event_type in ("StreamOnline", "StreamOffline"):
                with self.subTest(event_type=event_type):
                    bot._handle_event({
                        "event": {"source": "Twitch", "type": event_type},
                        "data": {"isTest": True},
                    })
            deduplicate.assert_not_called()
        self.assertTrue(bot.stream_is_live)
        self.assertEqual(bot.stream_session_generation, 0)
        bot.reset_stream_session_state.assert_not_called()
        bot._remember_stream_event.assert_not_called()
        bot._maybe_react_to_event.assert_not_called()

    def test_event_reactions_are_live_only_and_keep_their_originating_generation(self):
        bot = object.__new__(Chatbot)
        bot.settings = Settings(
            event_reactions_enabled=True,
            event_reaction_categories_json='["community"]',
            event_reaction_cooldown_seconds=1,
            event_reaction_max_per_hour=2,
        )
        bot.connected = threading.Event()
        bot.connected.set()
        bot.stream_is_live = False
        bot.stream_session_generation = 5
        bot.event_reaction_times = []
        bot.event_reaction_lock = threading.Lock()
        bot.log = Mock()
        bot._send_reply = Mock()
        event = bot.normalize_event({
            "event": {"source": "Twitch", "type": "Follow"},
            "data": {},
        })
        with patch("streamerbot_ai.threading.Thread") as thread_factory:
            bot._maybe_react_to_event(event)
            thread_factory.assert_not_called()
            bot.stream_is_live = True
            bot._maybe_react_to_event(event)
            thread_factory.assert_called_once()
            worker = thread_factory.call_args.kwargs["target"]
            bot.stream_session_generation = 6
            worker()
        bot._send_reply.assert_not_called()

    def test_direct_reply_target_does_not_confuse_thread_root(self):
        self.assertEqual(
            reply_target_login({"userLogin": "viewer", "threadUserLogin": "bot"}),
            "viewer",
        )
        self.assertEqual(
            Chatbot.reply_target_login({"threadUserLogin": "bot"}),
            "bot",
        )

    def test_bot_mention_requires_an_exact_login_boundary(self):
        self.assertTrue(message_mentions_bot("hello @localcastbot!", "localcastbot"))
        self.assertFalse(Chatbot.message_mentions_bot("hello @localcastbot0!", "localcastbot"))
        self.assertFalse(Chatbot.message_mentions_bot("hello @my_localcastbot!", "localcastbot"))

    def test_manual_stream_memory_clear_does_not_clear_chat_history(self):
        bot = self.make_bot()
        bot.clear_stream_memory()
        self.assertEqual(bot.context, [{"role": "user", "content": "old chat"}])
        self.assertEqual(bot.stream_event_context, [])
        self.assertEqual(bot.viewer_event_context, {})
        self.assertEqual(bot.stream_topic_threads, {})


if __name__ == "__main__":
    unittest.main()

