"""Regression checks for native Twitch dashboard action editors."""

from pathlib import Path
import unittest


class TwitchDashboardEditorRegressionTests(unittest.TestCase):
    def test_poll_and_prediction_choices_split_on_real_newlines(self):
        source = (Path(__file__).resolve().parents[1] / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn(r"outcomes.value.split(/\r?\n/)", source)
        self.assertIn(r"outcomes.join(\"\n\")", source)
        self.assertIn(r"choices.value.split(/\r?\n/)", source)
        self.assertNotIn(r"outcomes.value.split(/\\r?\\n/)", source)
        self.assertNotIn(r"choices.value.split(/\\r?\\n/)", source)

    def test_stream_marker_and_raid_have_independent_editor_branches(self):
        source = (Path(__file__).resolve().parents[1] / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('}else if(step.type==="twitch.stream_marker.create"){', source)
        self.assertIn('}else if(step.type==="twitch.raid.create"){', source)
