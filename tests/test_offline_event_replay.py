    return json.dumps({"schema_version": 1, "events": events})


def event(delivery_id="delivery-1"):
    return {
        "provider": "twitch",
        "platform": "twitch",
        "account_id": "channel-1",
        "event_type": "channel.chat.message",
        "account_id": "channel-1",
        "channel_id": "channel-1",
        "actor_id": "viewer-1",
        "delivery_id": delivery_id,
        "data": {"text": "!hello"},
    }



def runtime_chat_event(delivery_id="runtime-delivery-1"):
    return {
        "provider": "twitch",
        "platform": "twitch",
        "event_type": "channel.chat.message",
        "channel_id": "channel-1",
        "actor_id": "viewer-1",
        "delivery_id": delivery_id,