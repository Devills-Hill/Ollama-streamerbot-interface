from __future__ import annotations

import unittest

from action_trigger_router import NativeActionTriggerRouter
from provider_contracts import NormalizedEvent
from twitch_provider_adapter import normalized_twitch_event_to_runtime


class TwitchAutoModActionPipelineTests(unittest.TestCase):
    def test_eventsub_hold_and_decision_reach_their_native_action_triggers(self):
        common = {
            "broadcaster_user_id": "100",
            "moderator_user_id": "200",
            "moderator_user_login": "mod",
            "moderator_user_name": "Moderator",
            "user_id": "300",
            "user_login": "viewer",
            "user_name": "Viewer",
            "message_id": "held-1",
            "message": {"text": "untrusted held text"},
            "category": "aggressive",
            "level": 3,
        }
        cases = (
            ("automod.message.hold", "AutoModMessageHold",
             {"held_at": "2026-12-27T02:00:00Z"},
             "twitch.automod.message.hold", {}),
            ("automod.message.update", "AutoModMessageUpdate",
             {"status": "denied"},
             "twitch.automod.message.update", {"status": "denied"}),
        )
        router = NativeActionTriggerRouter()
        for index, (event_type, runtime_type, extra, trigger_type, filters) in enumerate(cases):
            with self.subTest(event_type=event_type):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type=event_type,
                    channel_id="100", account_id="100", actor_id="300",
                    occurred_at="2026-12-27T02:00:00Z",
                    delivery_id=f"automod-pipeline-{index}",
                    data={**common, **extra},
                )
                envelope = normalized_twitch_event_to_runtime(event)
                self.assertEqual(envelope["type"], runtime_type)
                self.assertEqual(envelope["data"]["meta"]["provider"], "twitch")

                # Mirror the runtime's reviewed envelope-to-NormalizedEvent handoff.
                routed_event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type=event_type,
                    channel_id="100", account_id="100", actor_id="300",
                    occurred_at=envelope["timestamp"],
                    delivery_id=envelope["delivery_id"],
                    data=envelope["data"]["automod"],
                )
                action = {
                    "id": f"action-{index}", "enabled": True,
                    "options": {"enabled": True},
                    "triggers": [{"id": f"trigger-{index}", "type": trigger_type,
                                  "enabled": True, "config": filters}],
                }
                matches = router.route(routed_event, [action])
                self.assertEqual(len(matches), 1)
                context = matches[0][1].arguments
                self.assertEqual(context["event"]["message"]["text"], "untrusted held text")
                if event_type.endswith(".update"):
                    self.assertEqual(context["event"]["status"], "denied")


if __name__ == "__main__":
    unittest.main()
