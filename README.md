# Ollama Streamer.bot Interface

A local Twitch chat assistant built with Python, Tkinter, Ollama, and Streamer.bot.

## Features

- Discovers models already installed in your local Ollama instance.
- Lets you choose the model from the desktop UI.
- Adjustable temperature, top-p, top-k, repeat penalty, context size, and reply length.
- Detailed hover tooltips explain each setting.
- Reads Twitch chat events delivered by Streamer.bot.
- Replies only when someone explicitly mentions `@saint_prototype_nr5` or replies to that account.
- Keeps a rolling conversation context and clears it on stream online/offline events.
- Stores settings locally in `~/.config/ollama-streamerbot-interface/settings.json`.

## Requirements

- Python 3.10+
- Ollama running locally with at least one model pulled
- Streamer.bot with its WebSocket server enabled
- Twitch account/bot configured in Streamer.bot

## Install (Arch Linux)

```bash
sudo pacman -S python python-pip tk
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python streamerbot_ai.py
```

Ollama is expected at `http://127.0.0.1:11434`. Use **Refresh models** to discover locally installed models.

## Streamer.bot setup

1. Enable the Streamer.bot WebSocket server in its Servers/Clients settings.
2. Enter the WebSocket address and port in the app (default: `ws://127.0.0.1:8080/`).
3. Enable WebSocket authentication and set a password. Streamer.bot requires authentication for its `SendMessage` request.
4. Enter that password in the app, along with your bot's Twitch login.
5. Save settings and connect. The app reads the WebSocket Hello handshake, performs challenge-response authentication when the server requests it, and waits for the Subscribe acknowledgement before reporting the connection as ready.

The current default subscription is deliberately limited to Twitch ChatMessage, StreamOnline, and StreamOffline. The app ignores messages from the bot account itself. A reply is generated only for a message containing the configured bot login as an @mention or a reply whose parent user login matches the bot.

After connecting, the app queries the connected instance for GetInfo, GetEvents, GetBroadcaster, GetActions, GetCommands, and GetCodeTriggers. The results are currently summarized in the Activity log. These discovery requests are read-only; merely discovering actions does not execute them. The app uses unique request IDs to match responses to requests, and waits for Streamer.bot to acknowledge SendMessage before logging a reply as sent.

The WebSocket URL accepts both `ws://` and `wss://` endpoints. Streamer.bot's authentication **Enforce** option may be enabled; when enabled, the app authenticates before sending its event subscription.

## Notes

- The app uses models already available to your Ollama server; it does not download models.
- The WebSocket password is stored in your local settings file. Keep that file private.
- The app uses Streamer.bot's SendMessage request to send replies as the connected Twitch bot account. Streamer.bot documents SendMessage as an authenticated/privileged request.
- Capability discovery is read-only. Arbitrary Streamer.bot actions and code triggers are not enabled for model-driven execution; safe allowlisting and permissions are still roadmap work.
- Streamer.bot's chat event contains a user object, message text, and reply thread metadata; the app checks the reply's parent login against your bot login.
- Conversation context is held in memory and cleared on stream online/offline events.

## Troubleshooting

- **No models listed:** confirm Ollama is running and open `http://127.0.0.1:11434/api/tags` locally.
- **Cannot connect:** verify Streamer.bot WebSocket is enabled and host, port, and password are correct.
- **Replies do not appear:** check the action name and ensure its Twitch Send Message sub-action uses the `message` argument.

## License

MIT
