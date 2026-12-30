"""Focused regression checks for the built-in Twitch event subscription editor."""
from pathlib import Path
import json
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
EVENTS = ["ChatMessage","Cheer","CoinCheer","Follow","GiftBomb","GiftPaidUpgrade","GiftSub","GoalEnd","HypeChat","HypeChatLevel","HypeTrainEnd","HypeTrainLevelUp","HypeTrainStart","HypeTrainUpdate","ModeratorAdded","ModeratorRemoved","Modiversary","Raid","RaidStart","ReSub","StreamOffline","StreamOnline","Sub","UpcomingAd","UserBanned","UserTimedOut","UserUnbanned","UserUntimedOut","VipAdded","WatchStreak"]


class TwitchEventSubscriptionUITests(unittest.TestCase):
    def setUp(self):
        self.editor = (ROOT / "web/assets/js/event-subscriptions.js").read_text(encoding="utf-8")
        self.index = (ROOT / "web/index.html").read_text(encoding="utf-8")

    def test_all_requested_twitch_events_are_rendered_without_capability_refresh(self):
        match = re.search(r"const BUILTIN_TWITCH_EVENTS = Object\.freeze\((\[[^;]+\])\);", self.editor)
        self.assertIsNotNone(match)
        self.assertEqual(json.loads(match.group(1)), EVENTS)
        self.assertIn("let streamerBotEventCatalog = {Twitch: BUILTIN_TWITCH_EVENTS.slice()};", self.editor)
        self.assertIn("normalizedCatalog[twitchKey] = Array.from(names.values());", self.editor)

    def test_listen_and_react_are_independent_and_react_starts_off(self):
        self.assertIn('data-control="subscription"', self.editor)
        self.assertIn('data-control="response"', self.editor)
        self.assertIn("responseCheckbox.disabled=!checkbox.checked", self.editor)
        self.assertIn('id="event-response-events-json" maxlength="4000" hidden title=', self.index)
        self.assertIn('>{}</textarea>', self.index[self.index.index('id="event-response-events-json"'):])
        self.assertIn("event-subscriptions.js?v=20261230-twitch-event-inventory-1", self.index)

    def test_new_and_legacy_default_listening_select_all_requested_events(self):
        encoded = json.dumps(EVENTS, separators=(",", ":"))
        self.assertIn('"Twitch":' + encoded, self.index)
        self.assertIn("const LEGACY_DEFAULT_TWITCH_EVENTS", self.editor)
        self.assertIn("const legacySaved=", self.editor)
        self.assertIn("setOwnValue(saved,twitchSavedKey,BUILTIN_TWITCH_EVENTS.slice())", self.editor)
        self.assertIn('$("stream-events-json").value=JSON.stringify(saved);notifyEventSettingsChanged();', self.editor)


if __name__ == "__main__":
    unittest.main()
