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
3. Create an action named **Ollama Chatbot Reply** (or change the name in the app).
4. Add a Twitch **Send Message** sub-action to that action.
5. Configure it to send the action argument named `message`, using Streamer.bot's argument/variable picker.
6. Set the action name and your bot's Twitch login in the app, save, then connect.

The app subscribes to Twitch ChatMessage, StreamOnline, and StreamOffline events. It ignores messages from the bot account itself. A reply is generated only for a message containing the configured bot login as an @mention or a reply whose parent user login matches the bot.

## Notes

- The app uses models already available to your Ollama server; it does not download models.
- The WebSocket password is stored in your local settings file. Keep that file private.
- Streamer.bot event payloads can vary by version. If reply metadata differs on your installation, inspect the Activity log and adapt the event parser.
- Conversation context is held in memory and cleared on stream online/offline events.

## Troubleshooting

- **No models listed:** confirm Ollama is running and open `http://127.0.0.1:11434/api/tags` locally.
- **Cannot connect:** verify Streamer.bot WebSocket is enabled and host, port, and password are correct.
- **Replies do not appear:** check the action name and ensure its Twitch Send Message sub-action uses the `message` argument.

## License

MIT
