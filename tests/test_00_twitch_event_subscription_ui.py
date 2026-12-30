"""Focused regression checks for the native Twitch event subscription editor."""
from pathlib import Path
import json
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
EVENTS = ["AdBreakStarting","AutoModMessageHeld","AutoModMessageModerationUpdated","Ban","ChannelUpdate","ChannelWarningAcknowledged","ChannelWarningSent","CharityCampaign","CharityDonation","ChatCleared","ChatMessage","ChatMessageDeleted","ChatMessageHeld","ChatMessageModerationUpdated","ChatMessagesCleared","ChatNotification","ChatSettings","Cheer","Follow","Goal","GuestStarGuestUpdated","GuestStarSessionEnded","GuestStarSessionStarted","GuestStarSettingsUpdated","HypeTrain","ModeratorAdded","ModeratorRemoved","Poll","Prediction","Raid","RewardRedemption","SharedChatParticipantsUpdated","SharedChatSessionEnded","SharedChatSessionStarted","ShieldModeBegin","ShieldModeEnd","Shoutout","StreamMarker","StreamOffline","StreamOnline","Subscription","SuspiciousUserMessage","SuspiciousUserUpdate","Unban","UnbanRequestCreated","UnbanRequestResolved","VIPAdded","VIPRemoved"]

class NativeTwitchEventSubscriptionUITests(unittest.TestCase):
    def setUp(self):
        self.editor = (ROOT / "web/assets/js/event-subscriptions.js").read_text(encoding="utf-8")
        self.index = (ROOT / "web/index.html").read_text(encoding="utf-8")
        self.guidance = (ROOT / "web/assets/js/event-guidance.js").read_text(encoding="utf-8")
        self.settings = (ROOT / "runtime_settings.py").read_text(encoding="utf-8")
        self.runtime = (ROOT / "headless_runtime.py").read_text(encoding="utf-8")

    def test_native_twitch_inventory_is_explicit_and_not_external_catalogue_driven(self):
        match = re.search(r"const NATIVE_TWITCH_EVENTS = Object\.freeze\((\[[^;]+\])\);", self.editor)
        self.assertIsNotNone(match)
        self.assertEqual(json.loads(match.group(1)), EVENTS)
        self.assertIn("const NATIVE_TWITCH_EVENTS", self.editor)
        self.assertNotIn("Streamer.bot returned", self.editor)
        self.assertNotIn("streamerBotEventCatalog", self.editor)

    def test_scheduled_ad_warning_is_a_separate_runtime_event(self):
        self.assertIn('const RUNTIME_TWITCH_EVENTS = Object.freeze(["AdBreakUpcoming"])', self.editor)
        self.assertIn('const TWITCH_EVENT_CATALOG = Object.freeze([...NATIVE_TWITCH_EVENTS, ...RUNTIME_TWITCH_EVENTS])', self.editor)
        self.assertIn('"UpcomingAd":"AdBreakUpcoming"', self.editor)
        self.assertIn('AdBreakUpcoming:"Twitch reports a scheduled ad break approximately five minutes ahead', self.guidance)
        self.assertIn('AdBreakStarting:"Twitch reports that an ad break has actually started."', self.guidance)
        self.assertIn('"Twitch", "AdBreakUpcoming"', self.runtime)
        self.assertIn('"AdBreakStarting"', self.runtime)

    def test_listen_and_react_are_independent_and_react_defaults_off(self):
        self.assertIn('data-control="subscription"', self.editor)
        self.assertIn('data-control="response"', self.editor)
        self.assertIn("react.disabled=!listen.checked", self.editor)
        self.assertNotIn("REQUIRED_TWITCH_EVENTS", self.editor)
        self.assertIn("listen.checked=listening.has(name)", self.editor)
        self.assertIn("own(next,key,names)", self.editor)
        self.assertNotIn("if(names.length)own(next,key,names)", self.editor)
        self.assertIn('id="native-twitch-event-subscriptions-heading"', self.index)
        self.assertIn("Native Twitch event handling", self.index)
        self.assertIn('"Twitch":' + json.dumps(EVENTS, separators=(",", ":")), self.index)

    def test_event_reactions_auto_save_without_manual_save_button(self):
        app = (ROOT / "web/assets/js/app.js").read_text(encoding="utf-8")
        self.assertNotIn('id="save-native-twitch-event-settings"', self.index)
        self.assertIn('Changes save automatically.', self.index)
        self.assertIn("function scheduleStreamEventAutoSave()", app)
        self.assertIn("setTimeout(()=>", app)
        self.assertIn("void saveStreamEventSettings()", app)
        self.assertIn('document.addEventListener("localcast-event-settings-changed"', app)
        self.assertIn('cooldown.addEventListener("change"', self.editor)
        self.assertIn('guidance.addEventListener("input"', self.editor)
        self.assertIn('listen.addEventListener("change"', self.editor)
        self.assertIn('react.addEventListener("change"', self.editor)
        self.assertIn("Newer edits remain unsaved", app)
        self.assertIn("scheduleStreamEventAutoSave()", app)

    def test_event_json_backing_textareas_remain_hidden_and_advanced_inventory_masks_them(self):
        app = (ROOT / "web/assets/js/app.js").read_text(encoding="utf-8")
        css = (ROOT / "web/assets/css/app.css").read_text(encoding="utf-8")
        self.assertIn("[hidden]{display:none!important}", css)
        managed_keys = ["stream_events_json", "event_response_events_json", "event_reaction_guidance_json", "event_reaction_cooldowns_json"]
        for key in managed_keys:
            self.assertIn(key, app)
        self.assertIn("managedEventJsonKeys.includes(item.key)", app)
        self.assertIn('control.placeholder="Managed in Stream → Events & reactions"', app)
        self.assertIn('control.value=""', app)


    def test_redundant_event_categories_page_is_retired(self):
        app = (ROOT / "web/assets/js/app.js").read_text(encoding="utf-8")
        self.assertNotIn("system-event-category-visibility", self.index)
        self.assertNotIn("event-category-visibility", self.index)
        self.assertNotIn("renderEventCategoryVisibility", app)
        self.assertNotIn("renderCategoryVisibility", self.editor)
        self.assertIn('id="native-twitch-event-subscriptions-heading"', self.index)
        self.assertIn('id="event-subscription-list"', self.index)

    def test_legacy_external_host_defaults_migrate_to_native_inventory(self):
        self.assertNotIn("STREAMERBOT", self.editor)
        self.assertIn("LEGACY_EVENT_ALIASES", self.editor)
        self.assertIn("LEGACY_EVENT_ALIASES[name]||name", self.editor)
        self.assertNotIn("LEGACY_ALIASES", self.editor)
        self.assertIn("legacyFull", self.editor)
        self.assertIn("saveNames(\"stream-events-json\",TWITCH_EVENT_CATALOG.slice())", self.editor)

    def test_server_and_runtime_defaults_match_native_inventory(self):
        encoded = json.dumps(EVENTS, separators=(",", ":"))
        self.assertIn(encoded, self.settings)
        self.assertIn(encoded, self.runtime)

    def test_guidance_uses_native_twitch_wording(self):
        self.assertIn("function describeNativeTwitchEvent(name)", self.guidance)
        self.assertNotIn("Streamer.bot", self.guidance)
        self.assertNotIn("describeStreamerBotEvent", self.guidance)

if __name__ == "__main__":
    unittest.main()
