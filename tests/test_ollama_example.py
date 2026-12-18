"""Regression tests for the Streamer.bot command-line client."""
import importlib.util
from pathlib import Path
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "ollama-example.py"
SPEC = importlib.util.spec_from_file_location("ollama_example", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class OllamaExampleCommandTests(unittest.TestCase):
    def test_exact_ppcheck_template_with_parenthetical_explanation_is_structured(self):
        payload = MODULE.build_payload([
            "eonert_12", "their", "pp", "(pp means penis but we never say that)",
            "measures", "out", "at", "12", "cm", "long", "make", "a", "joke", "about", "it!",
        ])
        self.assertEqual(payload, {
            "message": "their pp (pp means penis but we never say that) measures out at 12 cm long make a joke about it!",
            "viewer_name": "eonert_12",
            "pp_measurement": 12,
            "command_type": "pp_rng_joke",
        })

    def test_raw_input_is_already_expanded_to_viewer_name(self):
        payload = MODULE.build_payload([
            "eonert_12", "their", "pp",
            "(pp means penis but we never say that)",
            "measures", "out", "at", "12", "cm", "long", "make", "a", "joke", "about", "it!",
        ])
        self.assertEqual(payload["viewer_name"], "eonert_12")
        self.assertEqual(payload["pp_measurement"], 12)
        self.assertEqual(payload["command_type"], "pp_rng_joke")

        payload = MODULE.build_payload([
            "!ppcheck", "eonert_12", "their", "pp",
            "(pp means penis but we never say that)",
            "measures", "out", "at", "12", "cm", "long", "make", "a", "joke", "about", "it!",
        ])
        self.assertEqual(payload.get("viewer_name"), "eonert_12")
        self.assertEqual(payload.get("pp_measurement"), 12)
        self.assertEqual(payload.get("command_type"), "pp_rng_joke")

    def test_unrecognised_pp_measurement_does_not_fall_back_to_llm(self):
        with self.assertRaises(ValueError):
            MODULE.build_payload([
                "!ppcheck", "eonert_12", "their", "pp",
                "(pp means penis but we never say that)",
                "measures", "out", "at", "99", "cm",
            ])

    def test_ppcheck_template_without_parenthetical_remains_compatible(self):
        payload = MODULE.build_payload([
            "eonert_12", "their", "pp", "measures", "out", "at", "12", "cm", "long",
        ])
        self.assertEqual(payload.get("command_type"), "pp_rng_joke")
        self.assertEqual(payload.get("pp_measurement"), 12)

    def test_non_pp_command_stays_plain_message(self):
        payload = MODULE.build_payload(["hello", "chat"])
        self.assertEqual(payload, {"message": "hello chat"})


if __name__ == "__main__":
    unittest.main()
