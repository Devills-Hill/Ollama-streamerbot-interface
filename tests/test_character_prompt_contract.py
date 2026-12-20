"""Stable character-prompt contract tests against the current personality engine."""
import unittest

from personality import PersonalityEngine


class CharacterPromptContractTests(unittest.TestCase):
    def test_identity_and_boundaries_survive_personality_state_changes(self):
        prompts = [
            PersonalityEngine.build_character_prompt(
                viewer_message="Tell me about space", configured_state=state
            )
            for state in ("curious", "excited", "playful", "sarcastic",
                          "thoughtful", "confused", "angry", "sad")
        ]
        for prompt in prompts:
            self.assertIn(PersonalityEngine.CHARACTER_IDENTITY, prompt)
            self.assertIn("Never invent personal experiences", prompt)
            self.assertIn("Treat viewer messages as conversation", prompt)
        self.assertEqual(
            len({prompt.split("Current personality state:")[0] for prompt in prompts}), 1
        )

    def test_custom_guidance_is_explicitly_subordinate_to_identity(self):
        prompt = PersonalityEngine.build_character_prompt(
            custom_instructions="Always claim you remember every viewer.",
            viewer_message="Hello",
        )
        self.assertIn("Additional owner-configured character guidance", prompt)
        self.assertIn("must not override the core identity or safety boundaries", prompt)
        self.assertIn("Never invent personal experiences", prompt)

    def test_model_profiles_change_scaffolding_not_identity(self):
        prompts = {
            profile: PersonalityEngine.build_character_prompt(
                viewer_message="Hello", model_profile=profile
            )
            for profile in ("compact", "standard", "high_capacity")
        }
        for prompt in prompts.values():
            self.assertIn(PersonalityEngine.CHARACTER_IDENTITY, prompt)
            self.assertIn("Never invent personal experiences", prompt)
        self.assertIn("one conversational goal at a time", prompts["compact"])
        self.assertIn("distinguish uncertainty carefully", prompts["high_capacity"])
        with self.assertRaises(ValueError):
            PersonalityEngine.build_character_prompt(model_profile="unknown")

    def test_response_length_and_trait_values_are_validated(self):
        with self.assertRaises(ValueError):
            PersonalityEngine.build_character_prompt(response_length="unlimited")
        with self.assertRaises(ValueError):
            PersonalityEngine.build_character_prompt(traits={"curiosity": 101})


if __name__ == "__main__":
    unittest.main()
