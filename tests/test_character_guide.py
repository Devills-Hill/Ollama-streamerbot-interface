"""Tests for LocalCast AI's configurable original companion guidance."""

import unittest

from character_guide import (
    CHARACTER_BIBLE,
    EXAMPLE_CONVERSATIONS,
    VOICE_GUIDE,
    FILM_MEMORY_CARDS,
    select_movie_reference,
)


class CharacterGuideTests(unittest.TestCase):
    def test_default_bible_is_original_and_owner_configurable(self):
        self.assertIn("owner", CHARACTER_BIBLE.lower())
        self.assertIn("original", CHARACTER_BIBLE.lower())
        self.assertIn("privacy", CHARACTER_BIBLE.lower())
        self.assertNotIn("Number 5", CHARACTER_BIBLE)
        self.assertNotIn("S-A-I-N-T", CHARACTER_BIBLE)

    def test_voice_guide_preserves_safety_and_conversation_boundaries(self):
        self.assertIn("Never claim physical senses", VOICE_GUIDE)
        self.assertIn("viewer by name only when it sounds natural", VOICE_GUIDE)

    def test_examples_cover_distinct_conversational_behaviours(self):
        situations = {item["situation"] for item in EXAMPLE_CONVERSATIONS}
        self.assertGreaterEqual(len(situations), 5)
        self.assertTrue(all(item["lesson"] for item in EXAMPLE_CONVERSATIONS))
        self.assertTrue(all("Viewer" not in item["response"] for item in EXAMPLE_CONVERSATIONS))

    def test_franchise_memory_is_retired_and_fails_safe(self):
        self.assertEqual(FILM_MEMORY_CARDS, ())
        self.assertIsNone(select_movie_reference("I have been reading books and learning"))
        self.assertIsNone(select_movie_reference("What responsibility did an inventor have?"))


if __name__ == "__main__":
    unittest.main()
