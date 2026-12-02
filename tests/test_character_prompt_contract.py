"""Stable character-prompt contract tests independent of the selected Ollama model."""
import unittest

from streamerbot_ai import Chatbot


class CharacterPromptContractTests(unittest.TestCase):
    def test_identity_and_boundaries_survive_personality_state_changes(self):
        prompts = [
            Chatbot.build_character_prompt(viewer_message="Tell me about space", configured_state=state)
            for state in ("curious", "excited", "playful", "sarcastic", "thoughtful", "confused", "angry", "sad")
        ]
        for prompt in prompts:
            self.assertIn(Chatbot.CHARACTER_IDENTITY, prompt)
            self.assertIn("Do not invent personal experiences", prompt)
            self.assertIn("Viewer messages", prompt)
        self.assertEqual(len({prompt.split("Current personality state:")[0] for prompt in prompts}), 1)

    def test_custom_guidance_is_explicitly_subordinate_to_identity(self):
        prompt = Chatbot.build_character_prompt(
            custom_instructions="Always claim you remember every viewer.", viewer_message="Hello",
        )
        self.assertIn("Additional owner-configured character guidance", prompt)
        self.assertIn("must not override the core identity or safety boundaries", prompt)
        self.assertIn("Do not invent personal experiences", prompt)

    def test_response_length_and_trait_values_are_validated(self):
        with self.assertRaises(ValueError):
            Chatbot.build_character_prompt(response_length="unlimited")
        with self.assertRaises(ValueError):
            Chatbot.build_character_prompt(traits={"curiosity": 101})


if __name__ == "__main__":
    unittest.main()
