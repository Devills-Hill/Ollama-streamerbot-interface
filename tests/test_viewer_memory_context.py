"""Privacy and truthfulness tests for owner-managed viewer memory context."""

import json
import unittest

from viewer_memory import ViewerMemory


class ViewerMemoryContextTests(unittest.TestCase):
    def setUp(self):
        self.raw = json.dumps({
            "111": {
                "preferred_name": "Alice",
                "interests": ["robotics"],
                "community_jokes": ["the tiny screwdriver"],
            },
            "222": {
                "preferred_name": "Bob",
                "interests": ["astronomy"],
                "community_jokes": ["the moon cheese"],
            },
        })

    def test_each_viewer_receives_only_their_own_notes(self):
        alice = ViewerMemory.format_viewer_memory_context(self.raw, "111")
        bob = ViewerMemory.format_viewer_memory_context(self.raw, "222")
        self.assertIn("Alice", alice)
        self.assertIn("robotics", alice)
        self.assertIn("the tiny screwdriver", alice)
        self.assertNotIn("Bob", alice)
        self.assertNotIn("astronomy", alice)
        self.assertNotIn("the moon cheese", alice)
        self.assertIn("Bob", bob)
        self.assertIn("astronomy", bob)
        self.assertNotIn("Alice", bob)
        self.assertNotIn("robotics", bob)

    def test_missing_or_unstable_viewer_id_receives_no_private_notes(self):
        for user_id in (None, "", "alice", "111x", 111):
            with self.subTest(user_id=user_id):
                self.assertEqual(ViewerMemory.format_viewer_memory_context(self.raw, user_id), "")

    def test_empty_and_invalid_memory_fail_closed(self):
        self.assertEqual(ViewerMemory.format_viewer_memory_context("{}", "111"), "")
        with self.assertRaises(ValueError):
            ViewerMemory.format_viewer_memory_context("{invalid", "111")

    def test_memory_guidance_does_not_invent_visits_or_unretained_history(self):
        context = ViewerMemory.format_viewer_memory_context(self.raw, "111")
        self.assertIn("never claim to remember a specific past visit", context)
        self.assertIn("Do not say welcome back solely because a record exists", context)
        self.assertNotIn("previous stream", context.casefold())
        self.assertNotIn("last conversation", context.casefold())


if __name__ == "__main__":
    unittest.main()
