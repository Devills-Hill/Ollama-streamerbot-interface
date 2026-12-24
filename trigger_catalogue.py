"""Machine-readable native Actions trigger catalogue.

Entries distinguish implemented event matching from configuration-only trigger types.
"""
from __future__ import annotations

TRIGGER_CATALOGUE = (
    {"type":"chat.message","name":"Chat message","category":"Chat","description":"Match an incoming normalized chat message.","status":"supported","fields":[{"key":"platform","label":"Platform","kind":"text"},{"key":"channel_id","label":"Channel ID","kind":"text"},{"key":"actor_id","label":"Actor ID","kind":"text"},{"key":"message_contains","label":"Message contains","kind":"text"}]},
    {"type":"chat.command","name":"Chat command","category":"Chat","description":"Match the first token of a chat message against a command such as !hello.","status":"supported","fields":[{"key":"platform","label":"Platform","kind":"text"},{"key":"channel_id","label":"Channel ID","kind":"text"},{"key":"actor_id","label":"Actor ID","kind":"text"},{"key":"command","label":"Command","kind":"text","required":True},{"key":"case_sensitive","label":"Case sensitive","kind":"boolean"}]},
    {"type":"channel.follow","name":"Follow","category":"Channel","description":"Match a channel follow event.","status":"supported","fields":[{"key":"platform","label":"Platform","kind":"text"},{"key":"channel_id","label":"Channel ID","kind":"text"},{"key":"actor_id","label":"Follower ID","kind":"text"}]},
    {"type":"channel.subscription","name":"Subscription","category":"Channel","description":"Match a subscription, gift, message or end event; optional tier and gift filters.","status":"supported","fields":[{"key":"platform","label":"Platform","kind":"text"},{"key":"channel_id","label":"Channel ID","kind":"text"},{"key":"actor_id","label":"Subscriber ID","kind":"text"},{"key":"tier","label":"Tier (1000/2000/3000)","kind":"choice","choices":["1000","2000","3000"]},{"key":"is_gift","label":"Gift subscription","kind":"boolean"}]},
    {"type":"channel.raid","name":"Raid","category":"Channel","description":"Match an incoming raid with optional source channel and viewer-count bounds.","status":"supported","fields":[{"key":"platform","label":"Platform","kind":"text"},{"key":"channel_id","label":"Destination channel ID","kind":"text"},{"key":"actor_id","label":"Raider ID","kind":"text"},{"key":"source_channel_id","label":"Source channel ID","kind":"text"},{"key":"minimum_viewers","label":"Minimum viewers","kind":"integer"},{"key":"maximum_viewers","label":"Maximum viewers","kind":"integer"}]},
    {"type":"channel.ad_break.begin","name":"Ad break started","category":"Stream lifecycle","description":"Match the start of a Twitch ad break. Requires an authorized broadcaster EventSub grant with channel:read:ads; events are unavailable until that grant is approved.","status":"supported_with_provider_scope","fields":[{"key":"platform","label":"Platform","kind":"text"},{"key":"channel_id","label":"Broadcaster channel ID","kind":"text"},{"key":"actor_id","label":"Requester ID","kind":"text"}]},
    {"type":"channel.reward_redemption","name":"Reward redemption","category":"Channel","description":"Match a Channel Points redemption with reward, status, cost and user-input filters.","status":"supported","fields":[{"key":"platform","label":"Platform","kind":"text"},{"key":"channel_id","label":"Channel ID","kind":"text"},{"key":"actor_id","label":"Redeemer ID","kind":"text"},{"key":"reward_id","label":"Reward ID","kind":"text"},{"key":"reward_title","label":"Reward title","kind":"text"},{"key":"status","label":"Status","kind":"choice","choices":["unfulfilled","fulfilled","canceled"]},{"key":"minimum_cost","label":"Minimum cost","kind":"integer"},{"key":"maximum_cost","label":"Maximum cost","kind":"integer"},{"key":"user_input_contains","label":"User input contains","kind":"text"}]},
    {"type":"stream.online","name":"Stream online","category":"Stream lifecycle","description":"Match a normalized stream-online lifecycle event.","status":"supported","fields":[{"key":"platform","label":"Platform","kind":"text"},{"key":"channel_id","label":"Channel ID","kind":"text"}]},
    {"type":"stream.offline","name":"Stream offline","category":"Stream lifecycle","description":"Match a normalized stream-offline event; execution remains subject to the dedicated offline-safe policy.","status":"supported_with_safety_gate","fields":[{"key":"platform","label":"Platform","kind":"text"},{"key":"channel_id","label":"Channel ID","kind":"text"}]},
    {"type":"timer.interval","name":"Timer interval","category":"Scheduling","description":"Queues the saved action at a bounded interval while the runtime is connected, the stream is live and all global execution interlocks permit it. First tick occurs after one full interval; missed ticks are not replayed.","status":"supported","fields":[{"key":"interval_seconds","label":"Interval seconds","kind":"integer","required":True}]},
    {"type":"manual","name":"Manual","category":"Execution","description":"Queue the saved action through its enabled manual trigger using the guarded runtime invocation API.","status":"supported","fields":[]},
)


def get_trigger_catalogue() -> list[dict]:
    """Return a detached, JSON-serializable catalogue snapshot."""
    return [
        {**entry, "fields": [dict(field, **({"choices": list(field["choices"])} if "choices" in field else {}))
                            for field in entry["fields"]]}
        for entry in TRIGGER_CATALOGUE
    ]
