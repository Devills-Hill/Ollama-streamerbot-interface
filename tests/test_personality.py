"""Tests for the UI-independent LocalCast AI personality engine."""

import unittest

from personality import PersonalityEngine


class PersonalityEngineTests(unittest.TestCase):
    def test_detects_all_eight_states_and_neutral_default(self):
        cases = {
            "how does a GPU work?": "curious",
            "that's amazing, we did it": "excited",
            "lol that was a good joke": "playful",
            "roast me, kidding": "playful",
            "I don't understand this": "confused",
            "I'm angry about this": "angry",
            "streamerbot-command.py you are enraged that %userName% pressed the button that said please do not press. Now the alarms are going off and it scared you. Yell at him for doing so!": "angry",
            "I'm sad and feeling down": "sad",
            "thanks for the explanation": None,
        }
        for message, expected in cases.items():
            with self.subTest(message=message):
                self.assertEqual(PersonalityEngine.detect_personality_state(message), expected)

    def test_scored_emotion_matching_handles_roleplay_and_competing_style_cues(self):
        cases = {
            "Pretend you're furious and yell when the alarm starts": "angry",
            "You are startled and scared because he pressed the button; shout at him": "angry",
            "You are enraged by the button and make a joke about it": "angry",
            "Make a joke about this silly button": "playful",
            "Don't be angry; calmly explain the button": None,
            "I'm not furious, just curious how the alarm works": "curious",
            "Act thrilled about the big win": "excited",
            "Use dry sarcasm in your reply": "sarcastic",
        }
        for message, expected in cases.items():
            with self.subTest(message=message):
                self.assertEqual(PersonalityEngine.detect_personality_state(message), expected)

    def test_all_eight_states_are_available_even_when_not_auto_detected(self):
        self.assertEqual(len(PersonalityEngine.PERSONALITY_STATES), 8)
        self.assertEqual(PersonalityEngine.choose_personality_state("neutral message", "sarcastic"), "sarcastic")

    def test_explicit_state_overrides_automatic_detection(self):
        self.assertEqual(
            PersonalityEngine.choose_personality_state("I'm furious", "thoughtful"),
            "thoughtful",
        )

    def test_personality_momentum_expires(self):
        state, remaining = PersonalityEngine.advance_personality_state(
            "I'm sad", configured="auto"
        )
        self.assertEqual((state, remaining), ("sad", 3))
        state, remaining = PersonalityEngine.advance_personality_state(
            "hello", previous_state=state, remaining_turns=remaining
        )
        self.assertEqual((state, remaining), ("sad", 2))

    def test_prompt_contains_character_and_safety_boundaries(self):
        prompt = PersonalityEngine.build_character_prompt(
            configured_state="angry",
            traits={"friendliness": 100},
            intensity=80,
            response_length="concise",
        )
        self.assertIn("owner-configurable streaming companion", prompt)
        self.assertIn("Current personality state: angry", prompt)
        self.assertIn("never threaten", prompt)
        self.assertIn("Response length:", prompt)
        self.assertIn("Character bible (version", prompt)
        self.assertIn("Voice guide (version", prompt)
        self.assertIn("Original example conversations", prompt)
        self.assertIn("never copy an example verbatim", prompt)
        self.assertIn("respect viewer boundaries", prompt.lower())

    def test_consent_prompts_are_disabled_by_default(self):
        prompt = PersonalityEngine.build_character_prompt()
        self.assertIn("CONSENT PROMPTS: Disabled by the channel owner (default)", prompt)
        self.assertIn("Do not spontaneously ask viewers for consent", prompt)

    def test_consent_prompts_can_be_enabled_explicitly(self):
        prompt = PersonalityEngine.build_character_prompt(consent_prompts_enabled=True)
        self.assertIn("CONSENT PROMPTS: Enabled by the channel owner", prompt)
        self.assertNotIn("CONSENT PROMPTS: Disabled", prompt)

    def test_consent_prompt_setting_rejects_non_boolean_values(self):
        with self.assertRaises(ValueError):
            PersonalityEngine.build_character_prompt(consent_prompts_enabled="false")

    def test_invalid_personality_configuration_is_rejected(self):
        with self.assertRaises(ValueError):
            PersonalityEngine.choose_personality_state("hello", "furious")
        with self.assertRaises(ValueError):
            PersonalityEngine.build_character_prompt(intensity=101)
        with self.assertRaises(ValueError):
            PersonalityEngine.build_character_prompt(traits={"unknown": 10})


if __name__ == "__main__":
    unittest.main()
