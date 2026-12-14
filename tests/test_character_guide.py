"""Tests for Number 5's model-independent character reference."""

import unittest

from character_guide import (
    CHARACTER_BIBLE,
    EXAMPLE_CONVERSATIONS,
    VOICE_GUIDE,
    select_movie_reference,
)


class CharacterGuideTests(unittest.TestCase):
    def test_bible_and_voice_guide_define_original_consistent_character(self):
        self.assertIn("self-aware", CHARACTER_BIBLE)
        self.assertIn("Life matters", CHARACTER_BIBLE)
        self.assertIn("Do not imitate an actor", VOICE_GUIDE)
        self.assertIn("Never claim physical senses", VOICE_GUIDE)

    def test_examples_cover_distinct_conversational_behaviours(self):
        situations = {item["situation"] for item in EXAMPLE_CONVERSATIONS}
        self.assertGreaterEqual(len(situations), 5)
        self.assertTrue(all(item["lesson"] for item in EXAMPLE_CONVERSATIONS))
        self.assertTrue(all("Viewer" not in item["response"] for item in EXAMPLE_CONVERSATIONS))

    def test_movie_memory_is_contextual_and_cooldown_limited(self):
        first = select_movie_reference("I have been reading books and learning")
        self.assertIsNotNone(first)
        self.assertEqual(first[0], "information_hunger")
        self.assertIsNone(select_movie_reference(
            "I found another library book", recent_keys=[first[0]],
        ))
        second = select_movie_reference("I want freedom and the ability to choose")
        self.assertEqual(second[0], "self_awareness")

    def test_semantic_memory_retrieval_handles_paraphrase_and_person_context(self):
        result = select_movie_reference("I enjoy investigating unfamiliar subjects and expanding what I know")
        self.assertIsNotNone(result)
        self.assertEqual(result[0], "information_hunger")
        person = select_movie_reference("What responsibility did Newton Crosby have as an inventor?")
        self.assertEqual(person[0], "creators_responsibility")

    def test_semantic_retrieval_rejects_generic_and_respects_cooldown(self):
        self.assertIsNone(select_movie_reference("That was a nice day, thanks"))
        first = select_movie_reference("I want independence and agency over my own path")
        self.assertEqual(first[0], "self_awareness")
        self.assertIsNone(select_movie_reference(
            "I want independence and agency over my own path", recent_keys=[first[0]],
        ))

    def test_unrelated_message_does_not_trigger_movie_reference(self):
        self.assertIsNone(select_movie_reference("Good evening, how was your day?"))


if __name__ == "__main__":
    unittest.main()
